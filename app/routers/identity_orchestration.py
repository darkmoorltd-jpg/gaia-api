"""Authenticated country-aware identity requirement discovery.

This endpoint returns only reviewed identity requirements and readiness.
It never accepts identity numbers, document images, biometrics, or provider payloads.
"""
from __future__ import annotations

import os
from datetime import date
from typing import Literal

import httpx
from fastapi import APIRouter, Header, HTTPException, Query

from app.identity.adapters import IdentityAdapterRegistry
from app.services.auth import verify_supabase_token

router = APIRouter(prefix="/identity", tags=["identity"])
SUPABASE_URL = os.environ.get("SUPABASE_URL", "https://pxvtvuwlpzwlkdoxjrep.supabase.co").rstrip("/")
SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")
IDENTITY_ADAPTERS = IdentityAdapterRegistry()
ALLOWED_ROLES = {"farmer", "agent", "buyer", "seller", "staff", "other"}


def _verify_bearer(authorization: str | None) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Bearer token")
    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(401, "Missing Bearer token")
    try:
        claims = verify_supabase_token(token)
    except Exception:
        raise HTTPException(401, "Invalid or expired access token")
    subject = claims.get("sub")
    if not subject:
        raise HTTPException(401, "Access token has no user subject")
    return str(subject)


async def _rest_get(client: httpx.AsyncClient, table: str, params: dict) -> list[dict]:
    response = await client.get(
        f"{SUPABASE_URL}/rest/v1/{table}",
        params=params,
        headers={
            "apikey": SERVICE_KEY,
            "Authorization": "Bearer " + SERVICE_KEY,
            "Accept": "application/json",
        },
    )
    if response.status_code != 200:
        raise HTTPException(503, "Identity configuration is temporarily unavailable")
    data = response.json()
    if not isinstance(data, list):
        raise HTTPException(503, "Identity configuration returned an invalid response")
    return data


def _policy_is_effective(policy: dict, today: date) -> bool:
    try:
        start = date.fromisoformat(policy["effective_from"]) if policy.get("effective_from") else None
        end = date.fromisoformat(policy["effective_to"]) if policy.get("effective_to") else None
    except (TypeError, ValueError):
        return False
    return (start is None or start <= today) and (end is None or end >= today)


def _adapter_is_registered(country_code: str, provider_key: str | None, identity_type: str) -> bool:
    if not provider_key:
        return False
    try:
        IDENTITY_ADAPTERS.resolve(country_code, provider_key, identity_type)
        return True
    except Exception:
        return False


@router.get("/requirements")
async def get_identity_requirements(
    country_code: str = Query(..., min_length=2, max_length=2, pattern="^[A-Z]{2}$"),
    subject_role: Literal["farmer", "agent", "buyer", "seller", "staff", "other"] = Query(...),
    authorization: str | None = Header(default=None),
):
    """Resolve the current user's reviewed identity requirements for one explicit country."""
    if not SERVICE_KEY:
        raise HTTPException(503, "Identity configuration is unavailable")
    user_id = _verify_bearer(authorization)

    async with httpx.AsyncClient(timeout=12) as client:
        profiles = await _rest_get(
            client, "user_profiles",
            {"select": "role", "user_id": "eq." + user_id, "limit": "1"},
        )
        if not profiles:
            raise HTTPException(403, "A GAIA account profile is required")
        actual_role = str(profiles[0].get("role") or "").lower()
        if actual_role not in ALLOWED_ROLES or actual_role != subject_role:
            raise HTTPException(403, "Requested identity subject role does not match the account")

        countries = await _rest_get(
            client, "countries",
            {"select": "code,enabled", "code": "eq." + country_code, "limit": "1"},
        )
        if not countries or countries[0].get("enabled") is not True:
            raise HTTPException(400, "Country is not available in GAIA's country registry")

        jurisdiction_rows = await _rest_get(
            client, "country_jurisdiction_profiles",
            {
                "select": "review_status,identity_rules_status,legal_evidence_reference,reviewed_at",
                "country_code": "eq." + country_code,
                "limit": "1",
            },
        )
        jurisdiction = jurisdiction_rows[0] if jurisdiction_rows else {}
        jurisdiction_approved = (
            jurisdiction.get("review_status") == "approved"
            and jurisdiction.get("identity_rules_status") == "approved"
            and bool(jurisdiction.get("legal_evidence_reference"))
            and bool(jurisdiction.get("reviewed_at"))
        )
        if not jurisdiction_approved:
            return {
                "country_code": country_code,
                "subject_role": subject_role,
                "jurisdiction_review_status": jurisdiction.get("review_status", "not_reviewed"),
                "identity_rules_status": jurisdiction.get("identity_rules_status", "not_reviewed"),
                "requirements": [],
                "verification_available": False,
                "reason_code": "JURISDICTION_RULES_NOT_APPROVED",
            }

        policies = await _rest_get(
            client, "country_identity_policies",
            {
                "select": "identity_type,requirement,legal_basis_reference,effective_from,effective_to,status,reviewed_at",
                "country_code": "eq." + country_code,
                "subject_type": "eq." + subject_role,
                "status": "eq.approved",
                "reviewed_at": "not.is.null",
            },
        )
        policies = [
            p for p in policies
            if p.get("legal_basis_reference") and _policy_is_effective(p, date.today())
        ]

        capability_rows = await _rest_get(
            client, "country_operational_capabilities",
            {
                "select": "status",
                "country_code": "eq." + country_code,
                "capability_key": "eq.personal_identity",
                "status": "eq.verified",
                "limit": "1",
            },
        )
        providers = await _rest_get(
            client, "identity_provider_capabilities",
            {
                "select": "identity_type,provider_key,status",
                "country_code": "eq." + country_code,
                "status": "eq.verified",
            },
        )

    requirements = []
    for policy in policies:
        identity_type = policy["identity_type"]
        adapter_ready = any(
            row.get("identity_type") == identity_type
            and row.get("status") == "verified"
            and _adapter_is_registered(country_code, row.get("provider_key"), identity_type)
            for row in providers
        )
        ready = bool(capability_rows) and adapter_ready
        requirements.append({
            "identity_type": identity_type,
            "requirement": policy["requirement"],
            "verification_available": ready,
            "status": "available" if ready else "not_operational",
        })

    available = any(item["verification_available"] for item in requirements)
    return {
        "country_code": country_code,
        "subject_role": subject_role,
        "jurisdiction_review_status": "approved",
        "identity_rules_status": "approved",
        "requirements": requirements,
        "verification_available": available,
        "reason_code": None if available else "NO_VERIFIED_IDENTITY_ADAPTER",
    }


READINESS_STATUSES = {
    "not_configured", "configuration_in_progress", "manual_review_only",
    "provider_integration_pending", "testing", "operational", "suspended",
}


def _readiness_payload(row: dict) -> dict:
    """Normalize the database readiness projection without upgrading its claims."""
    status = row.get("identity_readiness_status") or "not_configured"
    reason = row.get("readiness_reason_code")
    provider_count = int(row.get("verified_provider_count") or 0)
    policy_count = int(row.get("approved_policy_count") or 0)
    capability_count = int(row.get("verified_personal_identity_count") or 0)
    # Provider metadata can be verified in the database while the running API
    # process has no corresponding adapter. In that case it is not operational.
    if status == "operational" and provider_count > 0 and capability_count > 0:
        status = "provider_integration_pending"
        reason = "VERIFIED_PROVIDER_HAS_NO_RUNTIME_ADAPTER"
    return {
        "country_code": row.get("country_code"),
        "country_name": row.get("country_name"),
        "registration_enabled": bool(row.get("registration_enabled")),
        "jurisdiction_approved": bool(row.get("jurisdiction_approved")),
        "jurisdiction_review_status": row.get("jurisdiction_review_status"),
        "identity_rules_status": row.get("identity_rules_status"),
        "approved_policy_count": policy_count,
        "approved_manual_review_policy_count": int(row.get("approved_manual_review_policy_count") or 0),
        "capability_count": int(row.get("capability_count") or 0),
        "configured_capability_count": int(row.get("configured_capability_count") or 0),
        "verified_personal_identity_count": capability_count,
        "verified_provider_count": provider_count,
        "identity_readiness_status": status,
        "readiness_reason_code": reason,
        "evaluated_at": row.get("evaluated_at"),
    }


@router.get("/countries/readiness")
async def get_global_identity_readiness(
    country_code: str | None = Query(default=None, min_length=2, max_length=2, pattern="^[A-Z]{2}$"),
    authorization: str | None = Header(default=None),
):
    """Return evidence-backed readiness for one or all registered jurisdictions."""
    _verify_bearer(authorization)
    if not SERVICE_KEY:
        raise HTTPException(503, "Identity configuration is unavailable")
    params = {
        "select": "*",
        "order": "country_code.asc",
        "limit": "300",
    }
    if country_code:
        params["country_code"] = "eq." + country_code
    async with httpx.AsyncClient(timeout=20) as client:
        rows = await _rest_get(client, "identity_country_readiness", params)
    countries = [_readiness_payload(row) for row in rows]
    counts: dict[str, int] = {}
    for item in countries:
        state = item["identity_readiness_status"]
        counts[state] = counts.get(state, 0) + 1
    return {
        "total_countries": len(countries),
        "coverage_complete": len(countries) == 249 if country_code is None else len(countries) == 1,
        "readiness_counts": counts,
        "countries": countries,
    }
