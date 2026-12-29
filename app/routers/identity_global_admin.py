"""Authorised jurisdiction detail, platform readiness and unified identity audit endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Header, HTTPException, Query
from app.routers.identity_admin import _caller_rpc, _caller_token

router = APIRouter(prefix="/identity/admin", tags=["identity-admin"])


@router.get("/jurisdictions/{country_code}")
async def get_jurisdiction_detail(
    country_code: str,
    authorization: str | None = Header(default=None),
):
    if len(country_code) != 2 or not country_code.isalpha() or country_code.upper() != country_code:
        raise HTTPException(422, "country_code must be an uppercase ISO alpha-2 code")
    _, token = _caller_token(authorization)
    result = await _caller_rpc(
        "identity_country_jurisdiction_detail",
        {"p_country_code": country_code},
        token,
    )
    if not isinstance(result, dict):
        raise HTTPException(503, "Jurisdiction detail returned an invalid response")
    return result


@router.get("/platform-readiness")
async def get_platform_readiness(
    country_code: str | None = Query(default=None, min_length=2, max_length=2, pattern=r"^[A-Z]{2}$"),
    authorization: str | None = Header(default=None),
):
    """Return GAIA platform availability separately from legal/provider verification."""
    _, token = _caller_token(authorization)
    result = await _caller_rpc(
        "identity_platform_readiness_list",
        {"p_country_code": country_code},
        token,
    )
    if not isinstance(result, dict):
        raise HTTPException(503, "Platform readiness returned an invalid response")
    return result


@router.get("/audit")
async def get_global_identity_audit(
    country_code: str | None = Query(default=None, min_length=2, max_length=2, pattern=r"^[A-Z]{2}$"),
    limit: int = Query(default=100, ge=1, le=250),
    offset: int = Query(default=0, ge=0),
    authorization: str | None = Header(default=None),
):
    _, token = _caller_token(authorization)
    result = await _caller_rpc(
        "identity_global_audit_feed",
        {"p_country_code": country_code, "p_limit": limit, "p_offset": offset},
        token,
    )
    if not isinstance(result, dict):
        raise HTTPException(503, "Identity audit feed returned an invalid response")
    return result
