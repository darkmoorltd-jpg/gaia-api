"""Shared GAIA Earth Intelligence API foundation.

This first slice exposes capability discovery and strict farm-boundary validation.
Processing jobs are intentionally not accepted until the durable job/evidence
schema and worker are deployed; no in-memory pseudo-queue is presented as durable.
"""
from __future__ import annotations

import os
from typing import Any, Optional

import httpx
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

from app.services.auth import verify_supabase_token
from app.services.earth_geometry import GeometryValidationError, validate_polygon_geometry

router = APIRouter(prefix="/api/v1/earth-intelligence", tags=["GAIA Earth Intelligence"])
SUPABASE_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
SUPABASE_ANON_KEY = os.environ.get("SUPABASE_ANON_KEY", "")

ENGINES = [
    {"id": "satellite", "name": "Satellite Intelligence", "status": "existing_pipeline"},
    {"id": "forest", "name": "Forest Intelligence", "status": "partial"},
    {"id": "eudr", "name": "EUDR Evidence", "status": "partial"},
    {"id": "land_use", "name": "Land-Use Intelligence", "status": "planned"},
    {"id": "climate", "name": "Climate Intelligence", "status": "partial"},
    {"id": "agriculture", "name": "Agricultural Monitoring", "status": "partial"},
]


class GeometryValidationRequest(BaseModel):
    farm_id: str = Field(min_length=36, max_length=36)
    plot_id: Optional[str] = Field(default=None, min_length=36, max_length=36)
    geometry: dict[str, Any]


def _user(authorization: Optional[str]) -> dict:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Bearer authentication required")
    try:
        claims = verify_supabase_token(authorization.split(" ", 1)[1].strip())
    except Exception:
        raise HTTPException(401, "Invalid or expired access token")
    if not claims.get("sub"):
        raise HTTPException(401, "Authenticated subject missing")
    return claims


async def _read_as_user(path: str, token: str, params: dict[str, str]) -> list[dict]:
    if not SUPABASE_URL or not SUPABASE_ANON_KEY:
        raise HTTPException(503, "User-scoped database access is not configured")
    headers = {
        "apikey": SUPABASE_ANON_KEY,
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
    }
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(f"{SUPABASE_URL}/rest/v1/{path}", headers=headers, params=params)
        if response.status_code in (401, 403):
            raise HTTPException(404, "Farm not found or access denied")
        if response.status_code >= 400:
            raise HTTPException(503, "Farm access check unavailable")
        result = response.json()
        return result if isinstance(result, list) else []
    except HTTPException:
        raise
    except httpx.TimeoutException:
        raise HTTPException(504, "Farm access check timed out")
    except Exception:
        raise HTTPException(503, "Farm access check unavailable")


@router.get("/capabilities")
async def earth_intelligence_capabilities(authorization: Optional[str] = Header(default=None)):
    _user(authorization)
    return {
        "platform": "GAIA Earth Intelligence",
        "contract_version": "1.0.0",
        "shared_foundation": ["authenticated_farm_context", "strict_geojson_validation", "provenance_contract"],
        "engines": ENGINES,
        "processing_jobs": {"available": False, "reason": "Durable job and evidence persistence must be deployed before accepting jobs."},
    }


@router.post("/geometry/validate")
async def validate_farm_geometry(
    payload: GeometryValidationRequest,
    authorization: Optional[str] = Header(default=None),
):
    _user_claims = _user(authorization)
    token = authorization.split(" ", 1)[1].strip()

    farms = await _read_as_user(
        "farms", token,
        {"select": "id,user_id,boundary", "id": f"eq.{payload.farm_id}", "limit": "1"},
    )
    if not farms:
        raise HTTPException(404, "Farm not found or access denied")

    if payload.plot_id:
        plots = await _read_as_user(
            "farm_plots", token,
            {"select": "id,farm_id,polygon", "id": f"eq.{payload.plot_id}",
             "farm_id": f"eq.{payload.farm_id}", "limit": "1"},
        )
        if not plots:
            raise HTTPException(404, "Plot not found or access denied")

    try:
        metrics = validate_polygon_geometry(payload.geometry)
    except GeometryValidationError as exc:
        raise HTTPException(422, str(exc))

    return {
        "ok": True,
        "farm_id": payload.farm_id,
        "plot_id": payload.plot_id,
        "geometry_fingerprint_input": payload.geometry,
        "validation": metrics,
        "quality_status": "valid_geometry_only",
        "warning": "Geometry validation does not establish Ministry approval, land tenure, EUDR compliance or satellite-data availability.",
    }
