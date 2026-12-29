"""Case-bound identity verification orchestration.

Sensitive identifiers are passed to an explicitly registered, country-scoped
adapter in memory only. They are never written to the database or audit log.
Provider outcomes are evidence, not final identity approval.
"""
from __future__ import annotations

import os
import re
import uuid
from datetime import date, datetime, timezone
from typing import Mapping
from uuid import UUID

import httpx
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from app.identity.adapters import (
    IdentityAdapterError,
    IdentityVerificationRequest,
    VerificationStatus,
)
from app.routers.identity_orchestration import IDENTITY_ADAPTERS
from app.services.auth import verify_supabase_token

router = APIRouter(prefix="/identity/onboarding", tags=["identity-verification"])
SUPABASE_URL = os.environ.get("SUPABASE_URL", "https://pxvtvuwlpzwlkdoxjrep.supabase.co").rstrip("/")
SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")


class StartVerification(BaseModel):
    model_config = ConfigDict(extra="forbid")
    identity_type: str = Field(min_length=2, max_length=50, pattern=r"^[a-z][a-z0-9_]+$")
    identifier: SecretStr
    claims: dict[str, str] = Field(default_factory=dict, max_length=20)
    idempotency_key: str = Field(min_length=16, max_length=128, pattern=r"^[A-Za-z0-9._:-]+$")


def _actor(authorization: str | None) -> tuple[str, str]:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Bearer token")
    token = authorization.split(" ", 1)[1].strip()
    try:
        claims = verify_supabase_token(token)
        return str(UUID(str(claims["sub"]))), token
    except Exception:
        raise HTTPException(401, "Invalid or expired access token")


async def _db(method: str, table: str, *, params=None, body=None):
    if not SERVICE_KEY:
        raise HTTPException(503, "Identity verification is unavailable")
    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.request(
            method, f"{SUPABASE_URL}/rest/v1/{table}", params=params, json=body,
            headers={"apikey": SERVICE_KEY, "Authorization": f"Bearer {SERVICE_KEY}",
                     "Content-Type": "application/json", "Prefer": "return=representation"},
        )
    if response.status_code not in (200, 201, 204):
        if response.status_code == 409:
            raise HTTPException(409, "Verification idempotency conflict")
        raise HTTPException(503, "Identity verification data service is unavailable")
    if response.status_code == 204 or not response.content:
        return []
    return response.json()


def _effective(row: dict) -> bool:
    try:
        start = date.fromisoformat(row["effective_from"]) if row.get("effective_from") else None
        end = date.fromisoformat(row["effective_to"]) if row.get("effective_to") else None
    except (TypeError, ValueError):
        return False
    today = date.today()
    return (start is None or start <= today) and (end is None or end >= today)


@router.post("/cases/{case_id}/verification-attempts", status_code=201)
async def start_case_verification(
    case_id: UUID,
    body: StartVerification,
    authorization: str | None = Header(default=None),
):
    """Run only a verified, explicitly registered adapter for this case's country."""
    actor, _ = _actor(authorization)
    cases = await _db("GET", "identity_onboarding_cases", params={
        "select": "id,user_id,subject_role,residence_country_code,operating_country_code,status",
        "id": f"eq.{case_id}", "limit": "1",
    })
    if not cases or str(cases[0]["user_id"]) != actor:
        raise HTTPException(404, "Identity case not found")
    case = cases[0]
    if case["status"] in {"approved", "rejected", "deleted"}:
        raise HTTPException(409, "Identity case is closed")
    country = str(case.get("operating_country_code") or case["residence_country_code"]).strip()
    existing = await _db("GET", "identity_verification_attempts", params={
        "select": "id,case_id,status,provider_key,result_code,requested_at,completed_at",
        "initiated_by": f"eq.{actor}", "idempotency_key": f"eq.{body.idempotency_key}",
        "limit": "1",
    })
    if existing:
        attempt = existing[0]
        if str(attempt.get("case_id")) != str(case_id):
            raise HTTPException(409, "Idempotency key was already used for another case")
        return {"attempt": attempt, "idempotent_replay": True,
                "final_approval_authority": "country_admin"}

    jurisdiction = await _db("GET", "country_jurisdiction_profiles", params={
        "select": "review_status,identity_rules_status,legal_evidence_reference,reviewed_at",
        "country_code": f"eq.{country}", "limit": "1",
    })
    if (not jurisdiction or jurisdiction[0].get("review_status") != "approved"
        or jurisdiction[0].get("identity_rules_status") != "approved"
        or not jurisdiction[0].get("legal_evidence_reference")
        or not jurisdiction[0].get("reviewed_at")):
        raise HTTPException(409, "Jurisdiction identity rules are not approved")

    policies = await _db("GET", "country_identity_policies", params={
        "select": "identity_type,requirement,effective_from,effective_to,status,legal_basis_reference,reviewed_at",
        "country_code": f"eq.{country}",
        "subject_type": f"eq.{case['subject_role']}",
        "identity_type": f"eq.{body.identity_type}",
        "status": "eq.approved", "reviewed_at": "not.is.null", "limit": "5",
    })
    valid_policy = next((p for p in policies if p.get("legal_basis_reference") and _effective(p)), None)
    if not valid_policy:
        raise HTTPException(409, "No approved, effective identity policy exists for this case")

    capability = await _db("GET", "country_operational_capabilities", params={
        "select": "id", "country_code": f"eq.{country}",
        "capability_key": "eq.personal_identity", "status": "eq.verified", "limit": "1",
    })
    providers = await _db("GET", "identity_provider_capabilities", params={
        "select": "provider_key,identity_type,status",
        "country_code": f"eq.{country}", "identity_type": f"eq.{body.identity_type}",
        "status": "eq.verified", "limit": "20",
    })
    if not capability:
        raise HTTPException(409, "Personal identity capability is not verified")
    adapter = None
    for provider in providers:
        try:
            adapter = IDENTITY_ADAPTERS.resolve(country, provider["provider_key"], body.identity_type)
            break
        except IdentityAdapterError:
            continue
    if adapter is None:
        raise HTTPException(409, "No verified provider has a registered runtime adapter")

    attempt_id = str(uuid.uuid4())
    correlation_id = str(uuid.uuid4())
    request_key = body.idempotency_key
    subject_role = case["subject_role"] if case["subject_role"] != "individual" else "other"
    if subject_role not in {"farmer", "agent", "buyer", "seller", "staff", "other"}:
        raise HTTPException(422, "Case subject role is not supported for identity verification")
    # Only safe scalar claim values are accepted. Never persist or log these values.
    if any(len(k) > 40 or not re.fullmatch(r"[a-z][a-z0-9_]{0,39}", k)
           or len(v) > 500 for k, v in body.claims.items()):
        raise HTTPException(422, "Verification claims contain an invalid field")
    await _db("POST", "identity_verification_attempts", body={
        "id": attempt_id, "case_id": str(case_id), "subject_user_id": actor,
        "initiated_by": actor, "subject_role": subject_role, "country_code": country,
        "identity_type": body.identity_type, "provider_key": adapter.provider_key,
        "status": "pending", "idempotency_key": request_key,
        "metadata": {"correlation_id": correlation_id, "adapter_version": "runtime"},
    })
    await _db("POST", "identity_onboarding_audit", body={
        "case_id": str(case_id), "actor_user_id": actor, "actor_type": "applicant",
        "action": "identity_verification_initiated",
        "from_status": case["status"], "to_status": case["status"],
        "metadata": {"attempt_id": attempt_id, "identity_type": body.identity_type,
                     "provider_key": adapter.provider_key},
    })
    try:
        result = await adapter.verify(IdentityVerificationRequest(
            country_code=country, identity_type=body.identity_type,
            subject_user_id=actor, correlation_id=correlation_id,
            idempotency_key=request_key, identifier=body.identifier.get_secret_value(),
            claims=body.claims,
        ))
        if result.provider_key != adapter.provider_key:
            raise IdentityAdapterError("PROVIDER_ADAPTER_IDENTITY_MISMATCH")
        status = result.status.value
        completed_at = datetime.now(timezone.utc).isoformat()
        updated = await _db("PATCH", "identity_verification_attempts",
            params={"id": f"eq.{attempt_id}"}, body={
                "status": status, "provider_reference": result.provider_reference,
                "result_code": result.result_code, "evidence_digest": result.evidence_digest,
                "completed_at": completed_at,
            })
        # Provider output routes the case to human review; it never approves/rejects it.
        if status in {"verified", "rejected", "manual_review"}:
            await _db("PATCH", "identity_onboarding_cases",
                params={"id": f"eq.{case_id}"}, body={"status": "manual_review"})
        await _db("POST", "identity_onboarding_audit", body={
            "case_id": str(case_id), "actor_user_id": None, "actor_type": "system",
            "action": "identity_verification_result_recorded",
            "from_status": "pending", "to_status": status,
            "metadata": {"attempt_id": attempt_id, "provider_key": adapter.provider_key,
                         "result_code": result.result_code,
                         "evidence_digest": result.evidence_digest},
        })
        return {"attempt": (updated[0] if updated else {
            "id": attempt_id, "case_id": str(case_id), "status": status,
            "provider_key": adapter.provider_key, "result_code": result.result_code,
            "completed_at": completed_at,
        }), "final_approval_authority": "country_admin"}
    except Exception:
        # Do not expose or persist provider exception text; fail closed.
        await _db("PATCH", "identity_verification_attempts",
            params={"id": f"eq.{attempt_id}"}, body={
                "status": "failed", "result_code": "PROVIDER_ADAPTER_ERROR",
                "completed_at": datetime.now(timezone.utc).isoformat(),
            })
        await _db("POST", "identity_onboarding_audit", body={
            "case_id": str(case_id), "actor_user_id": None, "actor_type": "system",
            "action": "identity_verification_failed",
            "from_status": "pending", "to_status": "failed",
            "metadata": {"attempt_id": attempt_id, "provider_key": adapter.provider_key,
                         "result_code": "PROVIDER_ADAPTER_ERROR"},
        })
        raise HTTPException(502, "Identity verification provider could not complete the request")
