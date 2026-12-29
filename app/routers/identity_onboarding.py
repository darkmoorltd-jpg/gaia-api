"""Applicant-owned identity onboarding case lifecycle (v1).

This layer records onboarding intent and lifecycle metadata only. Identity
numbers, document bytes, biometrics and provider payloads are never accepted.
"""
from __future__ import annotations

import os
from typing import Literal
from uuid import UUID

import httpx
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.services.auth import verify_supabase_token

router = APIRouter(prefix="/identity/onboarding", tags=["identity-onboarding"])
SUPABASE_URL = os.environ.get("SUPABASE_URL", "https://pxvtvuwlpzwlkdoxjrep.supabase.co").rstrip("/")
SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")

class CreateCase(BaseModel):
    model_config = ConfigDict(extra="forbid")
    subject_role: Literal["individual", "farmer", "agent", "buyer", "seller"]
    residence_country_code: str = Field(pattern=r"^[A-Z]{2}$")
    nationality_country_code: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    operating_country_code: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    idempotency_key: str = Field(min_length=8, max_length=128, pattern=r"^[A-Za-z0-9._:-]+$")
    payload: dict = Field(default_factory=dict)

def _user_id(authorization: str | None) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Bearer token")
    try:
        claims = verify_supabase_token(authorization.split(" ", 1)[1].strip())
        return str(UUID(str(claims["sub"])))
    except Exception:
        raise HTTPException(401, "Invalid or expired access token")

async def _request(method: str, path: str, *, params=None, body=None):
    if not SERVICE_KEY:
        raise HTTPException(503, "Identity onboarding is unavailable")
    async with httpx.AsyncClient(timeout=12) as client:
        response = await client.request(
            method, f"{SUPABASE_URL}/rest/v1/{path}", params=params, json=body,
            headers={"apikey": SERVICE_KEY, "Authorization": f"Bearer {SERVICE_KEY}",
                     "Content-Type": "application/json", "Prefer": "return=representation"},
        )
    if response.status_code not in (200, 201):
        if response.status_code == 409:
            raise HTTPException(409, "Idempotency conflict")
        raise HTTPException(503, "Identity onboarding storage is unavailable")
    return response.json()

@router.post("/cases", status_code=201)
async def create_case(body: CreateCase, authorization: str | None = Header(default=None)):
    user_id = _user_id(authorization)
    # Prevent clients from smuggling sensitive identifiers or arbitrary data into metadata.
    forbidden = {"nin", "bvn", "passport_number", "national_id", "document", "document_url",
                 "biometric", "face_image", "raw_identifier", "provider_payload"}
    if forbidden.intersection(k.lower() for k in body.payload):
        raise HTTPException(422, "Sensitive identity data must use the approved secure capture workflow")
    country_codes = {body.residence_country_code}
    if body.nationality_country_code: country_codes.add(body.nationality_country_code)
    if body.operating_country_code: country_codes.add(body.operating_country_code)
    enabled = await _request("GET", "countries", params={"select":"code", "code":"in.(" + ",".join(sorted(country_codes)) + ")", "enabled":"eq.true"})
    if {row["code"] for row in enabled} != country_codes:
        raise HTTPException(422, "One or more selected countries are unavailable for onboarding")
    profile = await _request("GET", "user_profiles",
        params={"select":"user_id,role", "user_id":f"eq.{user_id}", "limit":"1"})
    if not profile:
        raise HTTPException(403, "A GAIA account profile is required")
    role = str(profile[0].get("role") or "").lower()
    role_map = {"individual": {"individual", "user", "farmer", "agent", "buyer", "seller", "customer"},
                "farmer": {"farmer"}, "agent": {"agent"}, "buyer": {"buyer"},
                "seller": {"seller"}}
    if role not in role_map[body.subject_role]:
        raise HTTPException(403, "Account role is not eligible for this onboarding journey")
    existing = await _request("GET", "identity_onboarding_cases",
        params={"select":"*", "user_id":f"eq.{user_id}",
                "idempotency_key":f"eq.{body.idempotency_key}", "limit":"1"})
    if existing:
        case = existing[0]
        comparable = (case["subject_role"] == body.subject_role
                      and case["residence_country_code"] == body.residence_country_code
                      and case.get("nationality_country_code") == body.nationality_country_code
                      and case.get("operating_country_code") == body.operating_country_code)
        if not comparable:
            raise HTTPException(409, "Idempotency key was already used for a different onboarding request")
        return {"case": case, "idempotent_replay": True}
    try:
        rows = await _request("POST", "identity_onboarding_cases", body={
        "user_id": user_id, "subject_role": body.subject_role,
        "residence_country_code": body.residence_country_code,
        "nationality_country_code": body.nationality_country_code,
        "operating_country_code": body.operating_country_code,
        "idempotency_key": body.idempotency_key, "payload": body.payload,
        })
    except HTTPException as exc:
        if exc.status_code == 409:
            raise HTTPException(409, "An onboarding request with this idempotency key already exists")
        raise
    return {"case": rows[0], "idempotent_replay": False}


@router.get("/cases/{case_id}/evidence-requests")
async def list_my_evidence_requests(case_id: UUID, authorization: str | None = Header(default=None)):
    user_id = _user_id(authorization)
    cases = await _request("GET", "identity_onboarding_cases", params={
        "select": "id,user_id,status", "id": f"eq.{case_id}",
        "user_id": f"eq.{user_id}", "limit": "1",
    })
    if not cases:
        raise HTTPException(404, "Onboarding case not found")
    actions = await _request("GET", "identity_onboarding_review_actions", params={
        "select": "id,actor_role,action_type,reason_code,message,requested_document_types,related_document_ids,created_at",
        "case_id": f"eq.{case_id}", "action_type": "in.(evidence_requested,evidence_response_submitted)",
        "order": "created_at.asc", "limit": "100",
    })
    return {"case_id": str(case_id), "evidence_requests": actions}


@router.get("/cases")
async def list_my_cases(authorization: str | None = Header(default=None)):
    user_id = _user_id(authorization)
    rows = await _request("GET", "identity_onboarding_cases",
        params={"select":"id,subject_role,residence_country_code,nationality_country_code,operating_country_code,status,submitted_at,created_at,updated_at",
                "user_id":f"eq.{user_id}", "order":"updated_at.desc", "limit":"50"})
    return {"cases": rows}
