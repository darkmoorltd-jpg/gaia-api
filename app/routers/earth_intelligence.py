"""GAIA Earth Intelligence API: authenticated farm context, job submission and evidence retrieval.

Satellite observations use the existing satellite-stats pipeline. GLAD forest
jobs require the separately deployed forest evidence worker.
"""
from __future__ import annotations

import os
from typing import Any, Optional, Literal
from uuid import UUID

import httpx
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

from app.services.auth import verify_supabase_token
from app.services.earth_geometry import GeometryValidationError, validate_polygon_geometry
from app.services.crop_climate_advisory import build_crop_climate_advisory, AdvisoryInputError

router = APIRouter(prefix="/api/v1/earth-intelligence", tags=["GAIA Earth Intelligence"])
SUPABASE_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
SUPABASE_API_KEY = os.environ.get("SUPABASE_ANON_KEY", "") or os.environ.get("SUPABASE_SERVICE_KEY", "")
SUPABASE_SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")
FOREST_WORKER_ENABLED = os.environ.get("EARTH_INTELLIGENCE_WORKER_ENABLED", "false").lower() == "true"
CLIMATE_WORKER_ENABLED = os.environ.get("CLIMATE_WORKER_ENABLED", "false").lower() == "true"
LAND_USE_WORKER_ENABLED = os.environ.get("LAND_USE_WORKER_ENABLED", "false").lower() == "true"
DYNAMIC_WORLD_WORKER_ENABLED = os.environ.get("DYNAMIC_WORLD_WORKER_ENABLED", "false").lower() == "true"

ENGINES = [
    {"id": "satellite", "name": "Satellite Intelligence", "status": "existing_pipeline_not_queued"},
    {"id": "forest", "name": "Forest Intelligence", "status": "ready" if FOREST_WORKER_ENABLED else "worker_adapter_implemented_not_deployed"},
    {"id": "eudr", "name": "EUDR Evidence", "status": "partial"},
    {"id": "land_use", "name": "Land-Use Intelligence", "status": "worker_ready" if LAND_USE_WORKER_ENABLED else "awaiting_worker_enablement"},
    {"id": "dynamic_world", "name": "Land-Use Annual Time Series", "status": "worker_ready" if DYNAMIC_WORLD_WORKER_ENABLED else "awaiting_earth_engine_credentials"},
    {"id": "climate", "name": "Climate Intelligence", "status": "worker_ready" if CLIMATE_WORKER_ENABLED else "awaiting_worker_enablement"},
    {"id": "agriculture", "name": "Agricultural Monitoring", "status": "partial"},
]


class GeometryValidationRequest(BaseModel):
    farm_id: UUID
    plot_id: Optional[UUID] = None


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
    if not SUPABASE_URL or not SUPABASE_API_KEY:
        raise HTTPException(503, "User-scoped database access is not configured")
    headers = {
        "apikey": SUPABASE_API_KEY,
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
        "shared_foundation": ["authenticated_farm_context", "geojson_structural_validation", "provenance_contract"],
        "engines": ENGINES,
        "processing_jobs": {
            "submission_available": FOREST_WORKER_ENABLED or CLIMATE_WORKER_ENABLED or LAND_USE_WORKER_ENABLED or DYNAMIC_WORLD_WORKER_ENABLED,
            "durable_persistence": True,
            "worker_execution_configured": FOREST_WORKER_ENABLED or CLIMATE_WORKER_ENABLED or LAND_USE_WORKER_ENABLED or DYNAMIC_WORLD_WORKER_ENABLED,
            "worker_engines": (["forest"] if FOREST_WORKER_ENABLED else []) + (["climate"] if CLIMATE_WORKER_ENABLED else []) + (["land_use"] if (LAND_USE_WORKER_ENABLED or DYNAMIC_WORLD_WORKER_ENABLED) else []),
            "reason": None if (FOREST_WORKER_ENABLED or CLIMATE_WORKER_ENABLED or LAND_USE_WORKER_ENABLED or DYNAMIC_WORLD_WORKER_ENABLED) else "Background workers are not enabled; no job will be accepted.",
        },
    }


@router.post("/geometry/validate")
async def validate_farm_geometry(
    payload: GeometryValidationRequest,
    authorization: Optional[str] = Header(default=None),
):
    _user_claims = _user(authorization)
    token = authorization.split(" ", 1)[1].strip()

    farm_id = str(payload.farm_id)
    farms = await _read_as_user(
        "farms", token,
        {"select": "id,user_id,boundary", "id": f"eq.{farm_id}", "limit": "1"},
    )
    if not farms:
        raise HTTPException(404, "Farm not found or access denied")

    canonical_geometry = farms[0].get("boundary")
    plot_id = str(payload.plot_id) if payload.plot_id else None
    if plot_id:
        plots = await _read_as_user(
            "farm_plots", token,
            {"select": "id,farm_id,polygon", "id": f"eq.{plot_id}",
             "farm_id": f"eq.{farm_id}", "limit": "1"},
        )
        if not plots:
            raise HTTPException(404, "Plot not found or access denied")
        canonical_geometry = plots[0].get("polygon")

    if not canonical_geometry:
        raise HTTPException(422, "The selected farm or plot has no saved canonical boundary.")

    try:
        metrics = validate_polygon_geometry(canonical_geometry)
    except GeometryValidationError as exc:
        raise HTTPException(422, str(exc))

    return {
        "ok": True,
        "farm_id": farm_id,
        "plot_id": plot_id,
        "geometry_source": "farms.boundary" if not plot_id else "farm_plots.polygon",
        "validation": metrics,
        "quality_status": "valid_geometry_only",
        "warning": "Geometry validation does not establish Ministry approval, land tenure, EUDR compliance or satellite-data availability.",
    }


class EarthJobRequest(BaseModel):
    farm_id: UUID
    plot_id: Optional[UUID] = None
    engine: Literal["satellite", "forest", "eudr", "land_use", "dynamic_world", "climate", "agriculture"]
    parameters: dict[str, Any] = Field(default_factory=dict)


async def _service_request(method: str, path: str, *, params: Optional[dict] = None,
                           payload: Optional[dict] = None, prefer: Optional[str] = None):
    if not SUPABASE_URL or not SUPABASE_SERVICE_KEY:
        raise HTTPException(503, "Earth Intelligence persistence is not configured")
    headers = {
        "apikey": SUPABASE_SERVICE_KEY,
        "Authorization": f"Bearer {SUPABASE_SERVICE_KEY}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    if prefer:
        headers["Prefer"] = prefer
    try:
        async with httpx.AsyncClient(timeout=12) as client:
            response = await client.request(
                method, f"{SUPABASE_URL}/rest/v1/{path}",
                headers=headers, params=params, json=payload,
            )
        if response.status_code >= 400:
            raise HTTPException(503, "Earth Intelligence persistence operation failed")
        if not response.content:
            return []
        return response.json()
    except HTTPException:
        raise
    except httpx.TimeoutException:
        raise HTTPException(504, "Earth Intelligence persistence timed out")
    except Exception:
        raise HTTPException(503, "Earth Intelligence persistence unavailable")


@router.post("/jobs", status_code=202)
async def create_earth_intelligence_job(
    payload: EarthJobRequest,
    idempotency_key: str = Header(..., alias="Idempotency-Key", min_length=8, max_length=160),
    authorization: Optional[str] = Header(default=None),
):
    claims = _user(authorization)
    token = authorization.split(" ", 1)[1].strip()
    owner_id = claims["sub"]
    # Public contract accepts dynamic_world as a first-class alias while the durable
    # queue continues to use its existing land_use engine discriminator.
    engine = "land_use" if payload.engine == "dynamic_world" else payload.engine
    parameters = dict(payload.parameters)
    if payload.engine == "dynamic_world":
        parameters.setdefault("dataset", "dynamic_world")
    if engine == "satellite":
        raise HTTPException(
            501,
            "Satellite observations use the existing satellite-stats pipeline; queued satellite jobs are not enabled.",
        )
    if engine == "forest" and not FOREST_WORKER_ENABLED:
        raise HTTPException(
            503,
            "Forest processing is unavailable until the GLAD worker is deployed and configured. No job was queued.",
        )
    if engine == "climate" and not CLIMATE_WORKER_ENABLED:
        raise HTTPException(503, "Climate processing is not enabled on the production worker. No job was queued.")
    if engine == "land_use" and parameters.get("dataset") == "dynamic_world" and not DYNAMIC_WORLD_WORKER_ENABLED:
        raise HTTPException(503, "Dynamic World annual processing is disabled until Earth Engine credentials and smoke tests are verified. No job was queued.")
    if engine == "land_use" and parameters.get("dataset") != "dynamic_world" and not LAND_USE_WORKER_ENABLED:
        raise HTTPException(503, "CGLS land-use processing is not enabled on the production worker. No job was queued.")
    if engine not in ("forest", "climate", "land_use"):
        raise HTTPException(501, f"The {engine} engine is not yet executable. No job was queued.")
    farm_id = str(payload.farm_id)
    farms = await _read_as_user(
        "farms", token,
        {"select": "id", "id": f"eq.{farm_id}", "limit": "1"},
    )
    if not farms:
        raise HTTPException(404, "Farm not found or access denied")

    plot_id = str(payload.plot_id) if payload.plot_id else None
    if plot_id:
        plots = await _read_as_user(
            "farm_plots", token,
            {"select": "id", "id": f"eq.{plot_id}", "farm_id": f"eq.{farm_id}", "limit": "1"},
        )
        if not plots:
            raise HTTPException(404, "Plot not found or access denied")

    job = {
        "owner_id": owner_id,
        "farm_id": farm_id,
        "plot_id": plot_id,
        "engine": engine,
        "request_payload": parameters,
        "idempotency_key": idempotency_key,
    }
    rows = await _service_request(
        "POST", "earth_intelligence_jobs",
        params={"on_conflict": "owner_id,idempotency_key"},
        payload=job,
        prefer="resolution=ignore-duplicates,return=representation",
    )
    created_now = bool(rows)
    if not rows:
        rows = await _service_request(
            "GET", "earth_intelligence_jobs",
            params={
                "select": "id,owner_id,farm_id,plot_id,engine,request_payload,status,attempts,max_attempts,created_at,updated_at",
                "owner_id": f"eq.{owner_id}",
                "idempotency_key": f"eq.{idempotency_key}",
                "limit": "1",
            },
        )
    if not rows:
        raise HTTPException(503, "Earth Intelligence job could not be created or recovered")

    # An idempotency key identifies one immutable request. Reusing it for a
    # different farm, plot, engine, or parameter set must not silently return
    # the earlier job.
    existing = rows[0]
    same_request = (
        str(existing.get("farm_id")) == farm_id
        and (str(existing.get("plot_id")) if existing.get("plot_id") else None) == plot_id
        and existing.get("engine") == engine
        and (existing.get("request_payload") or {}) == parameters
    )
    if not same_request:
        raise HTTPException(
            409,
            "Idempotency-Key was already used for a different Earth Intelligence request",
        )

    safe = {k: rows[0].get(k) for k in (
        "id", "farm_id", "plot_id", "engine", "status", "attempts",
        "max_attempts", "created_at", "updated_at"
    )}
    return {"ok": True, "job": safe, "idempotent_replay": not created_now}


@router.get("/jobs")
async def list_earth_intelligence_jobs(
    limit: int = 20,
    authorization: Optional[str] = Header(default=None),
):
    claims = _user(authorization)
    rows = await _service_request(
        "GET", "earth_intelligence_jobs",
        params={
            "select": "id,farm_id,plot_id,engine,status,attempts,max_attempts,error_code,created_at,updated_at,started_at,completed_at",
            "owner_id": f"eq.{claims['sub']}",
            "order": "created_at.desc",
            "limit": str(max(1, min(limit, 100))),
        },
    )
    return {"jobs": rows}


@router.get("/jobs/{job_id}")
async def get_earth_intelligence_job(
    job_id: UUID,
    authorization: Optional[str] = Header(default=None),
):
    claims = _user(authorization)
    owner_id = claims["sub"]
    rows = await _service_request(
        "GET", "earth_intelligence_jobs",
        params={
            "select": "id,farm_id,plot_id,engine,status,attempts,max_attempts,error_code,error_message,created_at,updated_at,started_at,completed_at",
            "id": f"eq.{job_id}", "owner_id": f"eq.{owner_id}", "limit": "1",
        },
    )
    if not rows:
        raise HTTPException(404, "Earth Intelligence job not found")
    job = rows[0]
    results = await _service_request(
        "GET", "earth_intelligence_results",
        params={"select": "engine,schema_version,result_payload,confidence,quality_status,created_at",
                "job_id": f"eq.{job_id}", "limit": "1"},
    )
    evidence = await _service_request(
        "GET", "earth_intelligence_evidence",
        params={"select": "evidence_type,source_name,source_record_id,acquisition_at,processed_at,spatial_resolution_m,valid_pixel_percentage,source_version,content_sha256,metadata",
                "job_id": f"eq.{job_id}", "order": "created_at.asc", "limit": "500"},
    )
    return {"job": job, "result": results[0] if results else None, "evidence": evidence}


class CropClimateAdvisoryRequest(BaseModel):
    climate_job_id: UUID
    crop_key: str = Field(min_length=2, max_length=80)
    growth_stage: str = Field(min_length=2, max_length=80)
    region_code: str = Field(min_length=2, max_length=20)


@router.post("/farms/{farm_id}/crop-climate-advisory")
async def create_crop_climate_advisory(
    farm_id: UUID,
    payload: CropClimateAdvisoryRequest,
    authorization: Optional[str] = Header(default=None),
):
    """Evaluate a farm-owned climate result against an approved crop-region profile."""
    claims = _user(authorization)
    token = authorization.split(" ", 1)[1].strip()
    farm_rows = await _read_as_user("farms", token,
        {"select":"id","id":f"eq.{farm_id}","limit":"1"})
    if not farm_rows:
        raise HTTPException(404, "Farm not found or access denied")
    jobs = await _service_request("GET", "earth_intelligence_jobs", params={
        "select":"id,farm_id,owner_id,engine,status",
        "id":f"eq.{payload.climate_job_id}","owner_id":f"eq.{claims['sub']}",
        "farm_id":f"eq.{farm_id}","engine":"eq.climate","status":"eq.succeeded","limit":"1"})
    if not jobs:
        raise HTTPException(404, "A completed climate job for this farm was not found")
    results = await _service_request("GET", "earth_intelligence_results", params={
        "select":"result_payload,quality_status","job_id":f"eq.{payload.climate_job_id}","limit":"1"})
    if not results:
        raise HTTPException(404, "Climate result is unavailable")
    profiles = await _service_request("GET", "crop_climate_profiles", params={
        "select":"crop_key,region_code,profile_version,review_status,growth_stages,sources,reviewed_at",
        "crop_key":f"eq.{payload.crop_key.lower()}","region_code":f"eq.{payload.region_code}",
        "review_status":"eq.approved","order":"reviewed_at.desc","limit":"1"})
    try:
        advisory = build_crop_climate_advisory(results[0]["result_payload"], payload.crop_key,
            payload.growth_stage, profiles[0] if profiles else None)
    except AdvisoryInputError as exc:
        raise HTTPException(422, str(exc))
    advisory["farm_id"] = str(farm_id)
    advisory["climate_job_id"] = str(payload.climate_job_id)
    advisory["climate_result_quality_status"] = results[0].get("quality_status")
    return advisory


@router.get("/farms/{farm_id}/forest-timeline")
async def get_forest_observation_timeline(
    farm_id: UUID,
    limit: int = 30,
    authorization: Optional[str] = Header(default=None),
):
    """Return owner-scoped immutable GLAD observation snapshots and alert transitions."""
    claims = _user(authorization)
    owner_id = str(claims["sub"])
    token = authorization.split(" ", 1)[1].strip()
    # Re-check farm visibility through the caller's Supabase JWT/RLS before
    # using the service role to read durable timeline records.
    visible_farms = await _read_as_user(
        "farms", token,
        {"select": "id", "id": f"eq.{str(farm_id)}", "limit": "1"},
    )
    if not visible_farms:
        raise HTTPException(404, "Farm not found or access denied")

    snapshots = await _service_request(
        "GET", "forest_observation_snapshots",
        params={
            "select": "id,job_id,farm_id,plot_id,dataset,dataset_version,query_start_date,query_end_date,observed_at,is_complete,truncated_at_limit,alert_count,high_count,nominal_count,low_count,unknown_count,returned_area_ha,compared_to_snapshot_id,comparison_status",
            "owner_id": f"eq.{owner_id}",
            "farm_id": f"eq.{str(farm_id)}",
            "order": "observed_at.desc",
            "limit": str(max(1, min(limit, 100))),
        },
    )
    if not snapshots:
        return {"farm_id": str(farm_id), "snapshots": [], "alerts": []}

    snapshot_ids = [str(row["id"]) for row in snapshots]
    alerts = await _service_request(
        "GET", "forest_alert_observations",
        params={
            "select": "id,snapshot_id,alert_fingerprint,alert_date,latitude,longitude,area_ha,confidence,intensity,observation_status,first_seen_snapshot_id,last_seen_snapshot_id,source_record",
            "snapshot_id": "in.(" + ",".join(snapshot_ids) + ")",
            "order": "alert_date.desc.nullslast",
            "limit": "5000",
        },
    )
    return {"farm_id": str(farm_id), "snapshots": snapshots, "alerts": alerts}
