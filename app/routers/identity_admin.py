"""Country-scoped Admin final decision endpoint for identity onboarding."""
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


@router.post("/decisions")
async def decide_identity_case(
    body: AdminDecision,
    authorization: str | None = Header(default=None),
):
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

    # The caller's JWT, not the service-role JWT, is forwarded so auth.uid()
    # inside the database decision function resolves the real Admin identity.
    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.post(
            f"{SUPABASE_URL}/rest/v1/rpc/admin_decide_identity_case",
            headers={
                "apikey": SUPABASE_KEY,
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            json={
                "p_case_id": str(body.case_id),
                "p_decision": body.decision,
                "p_reason_code": body.reason_code,
                "p_notes": body.notes,
            },
        )
    if response.status_code in (401, 403):
        raise HTTPException(403, "Admin is not authorised for this country or case")
    if response.status_code == 404:
        raise HTTPException(404, "Identity case not found")
    if response.status_code >= 400:
        # Do not return raw database errors or potentially sensitive payloads.
        raise HTTPException(409, "Identity case is not eligible for this Admin decision")
    result = response.json()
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
