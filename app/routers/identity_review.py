"""Controlled, country-scoped identity review queue.

Reviewers can inspect cleared evidence and submit immutable recommendations.
Only country-assigned Admins can issue final decisions via identity_admin.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from urllib.parse import quote
from uuid import UUID

import httpx
from fastapi import APIRouter, Header, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.services.auth import verify_supabase_token
from app.routers.identity_documents import ALLOWED_DOCUMENT_TYPES

router = APIRouter(prefix="/identity/review", tags=["identity-review"])
SUPABASE_URL = os.environ.get("SUPABASE_URL", "https://pxvtvuwlpzwlkdoxjrep.supabase.co").rstrip("/")
SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")
BUCKET = "identity-onboarding-documents"
ELIGIBLE_CASE_STATES = {"manual_review", "ministry_review", "verification_pending"}
SECURITY_CLEARED_DOCUMENT_STATES = {"scan_clean", "accepted"}


def _actor(authorization: str | None) -> tuple[str, str]:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Bearer token")
    try:
        claims = verify_supabase_token(authorization.split(" ", 1)[1].strip())
        return str(UUID(str(claims["sub"]))), authorization.split(" ", 1)[1].strip()
    except Exception:
        raise HTTPException(401, "Invalid or expired access token")


async def _db(method: str, table: str, *, params=None, body=None):
    if not SERVICE_KEY:
        raise HTTPException(503, "Identity review service is unavailable")
    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.request(
            method, f"{SUPABASE_URL}/rest/v1/{table}", params=params, json=body,
            headers={"apikey": SERVICE_KEY, "Authorization": f"Bearer {SERVICE_KEY}",
                     "Content-Type": "application/json", "Prefer": "return=representation"},
        )
    if response.status_code not in (200, 201, 204):
        raise HTTPException(503, "Identity review data service is unavailable")
    if response.status_code == 204 or not response.content:
        return []
    return response.json()


async def _assignments(actor_id: str, role: str):
    if role == "admin":
        return await _db("GET", "identity_onboarding_admin_assignments", params={
            "select": "country_code", "admin_user_id": f"eq.{actor_id}",
            "active": "eq.true", "revoked_at": "is.null", "limit": "250",
        })
    return await _db("GET", "identity_onboarding_reviewer_assignments", params={
        "select": "country_code,reviewer_role", "reviewer_user_id": f"eq.{actor_id}",
        "active": "eq.true", "revoked_at": "is.null", "limit": "250",
    })


def _case_country(case: dict) -> str:
    return str(case.get("operating_country_code") or case.get("residence_country_code") or "").strip()


class EvidenceRequestInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    case_id: UUID
    reason_code: str = Field(min_length=3, max_length=64, pattern=r"^[A-Z0-9_.-]+$")
    message: str = Field(min_length=3, max_length=2000)
    requested_document_types: list[str] = Field(min_length=1, max_length=20)

    @field_validator("requested_document_types")
    @classmethod
    def validate_document_types(cls, values):
        cleaned = [v.strip().lower() for v in values]
        if any(v not in ALLOWED_DOCUMENT_TYPES for v in cleaned):
            raise ValueError("Requested document type is not supported by the secure upload workflow")
        if len(set(cleaned)) != len(cleaned):
            raise ValueError("Duplicate requested document type")
        return cleaned


class EscalationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    case_id: UUID
    reason_code: str = Field(min_length=3, max_length=64, pattern=r"^[A-Z0-9_.-]+$")
    message: str = Field(min_length=3, max_length=2000)


class RecommendationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    case_id: UUID
    recommendation: str = Field(pattern=r"^(recommend_approval|recommend_rejection)$")
    reason_code: str = Field(min_length=3, max_length=64, pattern=r"^[A-Z0-9_.-]+$")
    notes: str | None = Field(default=None, max_length=2000)
    evidence_document_ids: list[UUID] = Field(default_factory=list, max_length=20)


@router.get("/queue")
async def review_queue(
    role: str = Query("reviewer", pattern=r"^(reviewer|ministry|admin)$"),
    country_code: str | None = Query(default=None, pattern=r"^[A-Z]{2}$"),
    authorization: str | None = Header(default=None),
):
    actor_id, _ = _actor(authorization)
    assignments = await _assignments(actor_id, role)
    allowed = sorted({str(x["country_code"]).strip() for x in assignments
                      if role == "admin" or x.get("reviewer_role") == role})
    if country_code:
        if country_code not in allowed:
            raise HTTPException(403, "No active review assignment for this country")
        allowed = [country_code]
    if not allowed:
        return {"cases": [], "assigned_countries": [], "count": 0}
    rows = await _db("GET", "identity_onboarding_cases", params={
        "select": "id,subject_role,residence_country_code,operating_country_code,status,submitted_at,created_at,updated_at,decision_at,decision_reason_code",
        "status": "in.(manual_review,ministry_review,verification_pending)",
        "order": "updated_at.asc", "limit": "200",
    })
    cases = [r for r in rows if _case_country(r) in allowed]
    return {"cases": cases, "assigned_countries": allowed, "count": len(cases), "queue_role": role}


@router.get("/cases/{case_id}")
async def review_case(case_id: str, role: str = Query("reviewer", pattern=r"^(reviewer|ministry|admin)$"),
                      authorization: str | None = Header(default=None)):
    actor_id, _ = _actor(authorization)
    try:
        case_uuid = str(UUID(case_id))
    except ValueError:
        raise HTTPException(404, "Identity case not found")
    assignments = await _assignments(actor_id, role)
    allowed = {str(x["country_code"]).strip() for x in assignments
               if role == "admin" or x.get("reviewer_role") == role}
    rows = await _db("GET", "identity_onboarding_cases", params={
        "select": "id,subject_role,residence_country_code,nationality_country_code,operating_country_code,status,submitted_at,created_at,updated_at,decision_by,decision_at,decision_reason_code,decision_notes",
        "id": f"eq.{case_uuid}", "limit": "1",
    })
    if not rows or _case_country(rows[0]) not in allowed:
        raise HTTPException(404, "Identity case not found")
    case = rows[0]
    documents = await _db("GET", "identity_onboarding_documents", params={
        "select": "id,document_type,original_filename,mime_type,byte_size,sha256_hex,status,scan_engine,scanned_at,created_at",
        "case_id": f"eq.{case_uuid}", "status": "neq.deleted", "order": "created_at.asc", "limit": "50",
    })
    attempts = await _db("GET", "identity_verification_attempts", params={
        "select": "id,identity_type,provider_key,status,result_code,evidence_digest,created_at,completed_at",
        "case_id": f"eq.{case_uuid}", "order": "created_at.desc", "limit": "50",
    })
    recommendations = await _db("GET", "identity_onboarding_recommendations", params={
        "select": "id,reviewer_user_id,recommendation,reason_code,notes,evidence_document_ids,created_at",
        "case_id": f"eq.{case_uuid}", "order": "created_at.desc", "limit": "100",
    })
    review_actions = await _db("GET", "identity_onboarding_review_actions", params={
        "select": "id,actor_user_id,actor_role,action_type,reason_code,message,requested_document_types,related_document_ids,created_at",
        "case_id": f"eq.{case_uuid}", "order": "created_at.desc", "limit": "100",
    })
    audit = await _db("GET", "identity_onboarding_audit", params={
        "select": "actor_user_id,actor_type,action,from_status,to_status,metadata,created_at",
        "case_id": f"eq.{case_uuid}", "order": "created_at.desc", "limit": "100",
    })
    return {"case": case, "documents": documents, "verification_attempts": attempts,
            "recommendations": recommendations, "review_actions": review_actions, "audit_history": audit}


@router.post("/recommendations", status_code=201)
async def create_recommendation(body: RecommendationInput,
                                authorization: str | None = Header(default=None)):
    actor_id, _ = _actor(authorization)
    case_id = str(body.case_id)
    cases = await _db("GET", "identity_onboarding_cases", params={
        "select": "id,status,residence_country_code,operating_country_code,user_id",
        "id": f"eq.{case_id}", "limit": "1",
    })
    if not cases:
        raise HTTPException(404, "Identity case not found")
    case = cases[0]
    country = _case_country(case)
    assignments = await _assignments(actor_id, "reviewer")
    matching = [x for x in assignments if str(x["country_code"]).strip() == country and x.get("reviewer_role") in ("reviewer", "ministry")]
    if not matching:
        raise HTTPException(403, "No active reviewer assignment for this country")
    actor_role = "ministry" if any(x.get("reviewer_role") == "ministry" for x in matching) else "reviewer"
    if case["user_id"] == actor_id:
        raise HTTPException(403, "Applicants cannot review their own identity case")
    if case["status"] not in ELIGIBLE_CASE_STATES:
        raise HTTPException(409, "Case is not open for review recommendations")
    doc_ids = [str(x) for x in body.evidence_document_ids]
    if doc_ids:
        docs = await _db("GET", "identity_onboarding_documents", params={
            "select": "id,status", "case_id": f"eq.{case_id}",
            "id": "in.(" + ",".join(doc_ids) + ")",
        })
        if len(docs) != len(set(doc_ids)) or any(x["status"] not in SECURITY_CLEARED_DOCUMENT_STATES for x in docs):
            raise HTTPException(422, "Evidence references must belong to this case and be security-cleared")
    rows = await _db("POST", "identity_onboarding_recommendations", body={
        "case_id": case_id, "reviewer_user_id": actor_id, "country_code": country,
        "recommendation": body.recommendation, "reason_code": body.reason_code,
        "notes": body.notes, "evidence_document_ids": doc_ids,
    })
    await _db("POST", "identity_onboarding_audit", body={
        "case_id": case_id, "actor_user_id": actor_id, "actor_type": actor_role,
        "action": "reviewer_recommendation_submitted",
        "from_status": case["status"], "to_status": case["status"],
        "metadata": {"recommendation_id": rows[0]["id"], "recommendation": body.recommendation,
                     "reason_code": body.reason_code},
    })
    return {"recommendation": rows[0], "final_decision_authority": "admin"}



@router.post("/evidence-requests", status_code=201)
async def request_additional_evidence(body: EvidenceRequestInput,
                                      authorization: str | None = Header(default=None)):
    actor_id, _ = _actor(authorization)
    case_id = str(body.case_id)
    cases = await _db("GET", "identity_onboarding_cases", params={
        "select": "id,user_id,status,residence_country_code,operating_country_code",
        "id": f"eq.{case_id}", "limit": "1",
    })
    if not cases:
        raise HTTPException(404, "Identity case not found")
    case = cases[0]
    country = _case_country(case)
    assignments = await _assignments(actor_id, "reviewer")
    matching = [x for x in assignments if str(x["country_code"]).strip() == country and x.get("reviewer_role") in ("reviewer", "ministry")]
    if not matching:
        raise HTTPException(403, "No active reviewer assignment for this country")
    actor_role = "ministry" if any(x.get("reviewer_role") == "ministry" for x in matching) else "reviewer"
    if case["user_id"] == actor_id:
        raise HTTPException(403, "Applicants cannot request evidence on their own case")
    if case["status"] not in ELIGIBLE_CASE_STATES:
        raise HTTPException(409, "Case is not open for evidence requests")
    action = await _db("POST", "identity_onboarding_review_actions", body={
        "case_id": case_id, "actor_user_id": actor_id, "actor_role": actor_role,
        "action_type": "evidence_requested", "reason_code": body.reason_code,
        "message": body.message, "requested_document_types": body.requested_document_types,
    })
    await _db("POST", "identity_onboarding_audit", body={
        "case_id": case_id, "actor_user_id": actor_id, "actor_type": actor_role,
        "action": "identity_evidence_requested", "from_status": case["status"],
        "to_status": case["status"],
        "metadata": {"review_action_id": action[0]["id"],
                     "requested_document_types": body.requested_document_types,
                     "reason_code": body.reason_code},
    })
    return {"action": action[0], "case_status_unchanged": True}


@router.post("/escalations", status_code=201)
async def escalate_case_to_admin(body: EscalationInput,
                                 authorization: str | None = Header(default=None)):
    actor_id, _ = _actor(authorization)
    case_id = str(body.case_id)
    cases = await _db("GET", "identity_onboarding_cases", params={
        "select": "id,user_id,status,residence_country_code,operating_country_code",
        "id": f"eq.{case_id}", "limit": "1",
    })
    if not cases:
        raise HTTPException(404, "Identity case not found")
    case = cases[0]
    country = _case_country(case)
    assignments = await _assignments(actor_id, "reviewer")
    matching = [x for x in assignments if str(x["country_code"]).strip() == country and x.get("reviewer_role") in ("reviewer", "ministry")]
    if not matching:
        raise HTTPException(403, "No active reviewer assignment for this country")
    actor_role = "ministry" if any(x.get("reviewer_role") == "ministry" for x in matching) else "reviewer"
    if case["user_id"] == actor_id:
        raise HTTPException(403, "Applicants cannot escalate their own case")
    if case["status"] not in ELIGIBLE_CASE_STATES:
        raise HTTPException(409, "Case is not open for escalation")
    action = await _db("POST", "identity_onboarding_review_actions", body={
        "case_id": case_id, "actor_user_id": actor_id, "actor_role": actor_role,
        "action_type": "escalated_to_admin", "reason_code": body.reason_code,
        "message": body.message,
    })
    await _db("POST", "identity_onboarding_audit", body={
        "case_id": case_id, "actor_user_id": actor_id, "actor_type": actor_role,
        "action": "identity_case_escalated_to_admin", "from_status": case["status"],
        "to_status": case["status"], "metadata": {"review_action_id": action[0]["id"],
                                                   "reason_code": body.reason_code},
    })
    return {"action": action[0], "final_decision_authority": "country_admin"}


@router.get("/cases/{case_id}/documents/{document_id}/download-url")
async def reviewer_document_url(case_id: str, document_id: str,
                                role: str = Query("reviewer", pattern=r"^(reviewer|ministry|admin)$"),
                                authorization: str | None = Header(default=None)):
    actor_id, _ = _actor(authorization)
    try:
        case_uuid, doc_uuid = str(UUID(case_id)), str(UUID(document_id))
    except ValueError:
        raise HTTPException(404, "Document not found")
    cases = await _db("GET", "identity_onboarding_cases", params={
        "select": "id,residence_country_code,operating_country_code",
        "id": f"eq.{case_uuid}", "limit": "1",
    })
    if not cases:
        raise HTTPException(404, "Document not found")
    assignments = await _assignments(actor_id, role)
    allowed = {str(x["country_code"]).strip() for x in assignments
               if role == "admin" or x.get("reviewer_role") == role}
    if _case_country(cases[0]) not in allowed:
        raise HTTPException(404, "Document not found")
    docs = await _db("GET", "identity_onboarding_documents", params={
        "select": "storage_path,status", "id": f"eq.{doc_uuid}",
        "case_id": f"eq.{case_uuid}", "limit": "1",
    })
    if not docs or docs[0]["status"] not in {"scan_clean", "accepted"}:
        raise HTTPException(423, "Document is unavailable pending security scanning")
    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.post(
            f"{SUPABASE_URL}/storage/v1/object/sign/{BUCKET}/{quote(docs[0]['storage_path'], safe='/')}",
            json={"expiresIn": 180},
            headers={"apikey": SERVICE_KEY, "Authorization": f"Bearer {SERVICE_KEY}"},
        )
    if response.status_code not in (200, 201):
        raise HTTPException(503, "Could not create temporary reviewer document access")
    result = response.json()
    signed = result.get("signedURL") or result.get("signedUrl")
    if not signed:
        raise HTTPException(503, "Storage did not return a temporary access URL")
    if signed.startswith("/"):
        signed = SUPABASE_URL + "/storage/v1" + signed
    return {"url": signed, "expires_in_seconds": 180}
