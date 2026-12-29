"""Platform-admin control plane for country-scoped identity Admin assignments.

Every privileged RPC receives the caller JWT so auth.uid() and the database's
active super_admin role are evaluated by Postgres, never by client metadata.
"""
from __future__ import annotations

import os
from uuid import UUID

import httpx
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.services.auth import verify_supabase_token

router = APIRouter(prefix="/identity/admin", tags=["identity-admin"])
SUPABASE_URL = os.environ.get("SUPABASE_URL", "https://pxvtvuwlpzwlkdoxjrep.supabase.co").rstrip("/")
SUPABASE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")


class AdminDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    case_id: UUID
    decision: str = Field(pattern=r"^(approved|rejected)$")
    reason_code: str = Field(min_length=3, max_length=64, pattern=r"^[A-Z0-9_.-]+$")
    notes: str | None = Field(default=None, max_length=2000)


class GrantCountryAdmin(BaseModel):
    model_config = ConfigDict(extra="forbid")
    admin_user_id: UUID
    country_code: str = Field(pattern=r"^[A-Z]{2}$")
    reason_code: str = Field(min_length=3, max_length=64, pattern=r"^[A-Z0-9_.-]+$")
    notes: str | None = Field(default=None, max_length=2000)


class RevokeCountryAdmin(BaseModel):
    model_config = ConfigDict(extra="forbid")
    assignment_id: UUID
    reason_code: str = Field(min_length=3, max_length=64, pattern=r"^[A-Z0-9_.-]+$")
    notes: str | None = Field(default=None, max_length=2000)


def _caller_token(authorization: str | None) -> tuple[str, str]:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Bearer token")
    token = authorization.split(" ", 1)[1].strip()
    try:
        claims = verify_supabase_token(token)
        actor_id = str(UUID(str(claims["sub"])))
    except Exception:
        raise HTTPException(401, "Invalid or expired access token")
    if not SUPABASE_KEY:
        raise HTTPException(503, "Identity Admin service is unavailable")
    return actor_id, token


async def _caller_rpc(function_name: str, payload: dict, token: str):
    """Call Postgres with service API key + the real user's bearer JWT."""
    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.post(
            f"{SUPABASE_URL}/rest/v1/rpc/{function_name}",
            headers={
                "apikey": SUPABASE_KEY,
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            json=payload,
        )
    if response.status_code in (401, 403):
        raise HTTPException(403, "Platform super-admin authorization required")
    if response.status_code == 404:
        raise HTTPException(404, "Identity Admin resource not found")
    if response.status_code >= 400:
        # Database error details can contain internal schema or identity data.
        raise HTTPException(409, "Identity Admin operation was rejected by policy")
    try:
        return response.json()
    except ValueError:
        raise HTTPException(503, "Identity Admin service returned an invalid response")


@router.get("/assignments")
async def list_country_admin_assignments(authorization: str | None = Header(default=None)):
    _, token = _caller_token(authorization)
    result = await _caller_rpc("identity_admin_list_assignments", {}, token)
    return {"assignments": result if isinstance(result, list) else []}


@router.get("/assignment-history")
async def list_country_admin_assignment_history(authorization: str | None = Header(default=None)):
    _, token = _caller_token(authorization)
    result = await _caller_rpc("identity_admin_assignment_history", {}, token)
    return {"events": result if isinstance(result, list) else []}


@router.post("/assignments", status_code=201)
async def grant_country_admin(body: GrantCountryAdmin, authorization: str | None = Header(default=None)):
    actor_id, token = _caller_token(authorization)
    result = await _caller_rpc("identity_admin_grant_country_admin", {
        "p_admin_user_id": str(body.admin_user_id),
        "p_country_code": body.country_code,
        "p_reason_code": body.reason_code,
        "p_notes": body.notes,
    }, token)
    if not isinstance(result, dict):
        raise HTTPException(503, "Identity Admin grant returned an invalid response")
    return {"assignment": result, "actor_user_id": actor_id}


@router.post("/assignments/revoke")
async def revoke_country_admin(body: RevokeCountryAdmin, authorization: str | None = Header(default=None)):
    actor_id, token = _caller_token(authorization)
    result = await _caller_rpc("identity_admin_revoke_country_admin", {
        "p_assignment_id": str(body.assignment_id),
        "p_reason_code": body.reason_code,
        "p_notes": body.notes,
    }, token)
    if not isinstance(result, dict):
        raise HTTPException(503, "Identity Admin revocation returned an invalid response")
    return {"assignment": result, "actor_user_id": actor_id}


@router.post("/decisions")
async def decide_identity_case(body: AdminDecision, authorization: str | None = Header(default=None)):
    actor_id, token = _caller_token(authorization)
    result = await _caller_rpc("admin_decide_identity_case", {
        "p_case_id": str(body.case_id),
        "p_decision": body.decision,
        "p_reason_code": body.reason_code,
        "p_notes": body.notes,
    }, token)
    if isinstance(result, list):
        result = result[0] if result else None
    if not isinstance(result, dict):
        raise HTTPException(503, "Identity decision returned an invalid response")
    return {
        "case_id": result.get("id"),
        "status": result.get("status"),
        "decision_by": actor_id,
        "decision_at": result.get("decision_at"),
        "decision_reason_code": result.get("decision_reason_code"),
    }
