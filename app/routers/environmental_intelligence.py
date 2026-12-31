"""ClimateID and SoilID read APIs for GAIA agricultural environmental intelligence.

All requests require an authenticated GAIA user. Database access is performed
server-side with the Supabase service key through narrowly scoped RPC functions.
"""
import os
import logging
from typing import Optional

import httpx
from fastapi import APIRouter, Header, HTTPException, Query

from app.services.auth import verify_supabase_token

log = logging.getLogger("gaia.environmental_intelligence")
router = APIRouter(tags=["ClimateID & SoilID"])

SUPABASE_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
SUPABASE_SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")


def _require_user(authorization: Optional[str]) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing Bearer token")
    token = authorization.split(" ", 1)[1].strip()
    try:
        user = verify_supabase_token(token)
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    if not user.get("sub"):
        raise HTTPException(status_code=401, detail="Token subject is missing")
    return user


async def _rpc(function_name: str, payload: dict):
    if not SUPABASE_URL or not SUPABASE_SERVICE_KEY:
        raise HTTPException(status_code=503, detail="Environmental intelligence database is not configured")
    headers = {
        "apikey": SUPABASE_SERVICE_KEY,
        "Authorization": "Bearer " + SUPABASE_SERVICE_KEY,
        "Content-Type": "application/json",
    }
    try:
        async with httpx.AsyncClient(timeout=12) as client:
            response = await client.post(
                f"{SUPABASE_URL}/rest/v1/rpc/{function_name}",
                headers=headers,
                json=payload,
            )
        if response.status_code >= 400:
            log.error("Environmental RPC %s failed: HTTP %s", function_name, response.status_code)
            raise HTTPException(status_code=503, detail="Environmental intelligence query unavailable")
        return response.json()
    except HTTPException:
        raise
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Environmental intelligence query timed out")
    except Exception:
        log.exception("Environmental RPC %s failed", function_name)
        raise HTTPException(status_code=503, detail="Environmental intelligence query unavailable")


@router.get("/api/v1/climate/resolve")
async def climate_resolve(
    lat: float = Query(..., ge=-90, le=90),
    lon: float = Query(..., ge=-180, le=180),
    max_distance_m: float = Query(25000, ge=0, le=100000),
    authorization: Optional[str] = Header(None),
):
    """Resolve coordinates to the nearest registered ClimateID record.

    A nearest record outside max_distance_m is returned as outside_coverage,
    never represented as a valid local match.
    """
    _require_user(authorization)
    return await _rpc("gaia_climate_resolve", {
        "p_lat": lat, "p_lon": lon, "p_max_distance_m": max_distance_m
    })


@router.get("/api/v1/climate/{climate_id}")
async def climate_profile(
    climate_id: str,
    authorization: Optional[str] = Header(None),
):
    """Return provenance-bearing observations for a ClimateID location."""
    _require_user(authorization)
    if not climate_id.startswith("CID-") or len(climate_id) > 64:
        raise HTTPException(status_code=400, detail="Invalid ClimateID")
    result = await _rpc("gaia_climate_profile", {"p_climate_id": climate_id})
    if not result:
        raise HTTPException(status_code=404, detail="ClimateID not found")
    return result


@router.get("/api/v1/soil/resolve")
async def soil_resolve(
    lat: float = Query(..., ge=-90, le=90),
    lon: float = Query(..., ge=-180, le=180),
    max_distance_m: float = Query(5000, ge=0, le=100000),
    authorization: Optional[str] = Header(None),
):
    """Resolve coordinates to the nearest registered SoilID sampling site."""
    _require_user(authorization)
    return await _rpc("gaia_soil_resolve", {
        "p_lat": lat, "p_lon": lon, "p_max_distance_m": max_distance_m
    })


@router.get("/api/v1/soil/{soil_id}")
async def soil_profile(
    soil_id: str,
    authorization: Optional[str] = Header(None),
):
    """Return soil profiles, horizons, samples and lab results for a SoilID."""
    _require_user(authorization)
    if not soil_id.startswith("SID-") or len(soil_id) > 64:
        raise HTTPException(status_code=400, detail="Invalid SoilID")
    result = await _rpc("gaia_soil_profile", {"p_soil_id": soil_id})
    if not result:
        raise HTTPException(status_code=404, detail="SoilID not found")
    return result
