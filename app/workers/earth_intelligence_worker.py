"""GAIA Earth Intelligence durable queue consumer for Satellite and Forest engines."""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import re
import signal
import socket
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s [earth-worker] %(message)s",
)
log = logging.getLogger("gaia.earth.worker")

SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY", "")
COPERNICUS_CLIENT_ID = os.getenv("COPERNICUS_CLIENT_ID") or os.getenv("SENTINEL_CLIENT_ID", "")
COPERNICUS_CLIENT_SECRET = os.getenv("COPERNICUS_CLIENT_SECRET") or os.getenv("SENTINEL_CLIENT_SECRET", "")
POLL_SECONDS = max(1, min(30, int(os.getenv("EARTH_WORKER_POLL_SECONDS", "4"))))
BATCH_SIZE = max(1, min(10, int(os.getenv("EARTH_WORKER_BATCH_SIZE", "2"))))
WORKER_ID = os.getenv("EARTH_WORKER_ID") or f"{socket.gethostname()}-{os.getpid()}"
CLAIM_RPC = "claim_earth_intelligence_jobs"
TOKEN_URL = "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token"
STATISTICS_URL = "https://sh.dataspace.copernicus.eu/statistics/v1"

shutdown_requested = False
token_cache: dict[str, Any] = {"token": None, "expires_at": 0.0}


class PermanentJobError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


class RetryableJobError(Exception):
    def __init__(self, code: str, message: str, retry_after: int | None = None):
        super().__init__(message)
        self.code = code
        self.retry_after = retry_after


def _headers() -> dict[str, str]:
    if not SUPABASE_URL or not SUPABASE_SERVICE_KEY:
        raise RuntimeError("SUPABASE_URL and SUPABASE_SERVICE_KEY are required")
    return {
        "apikey": SUPABASE_SERVICE_KEY,
        "Authorization": f"Bearer {SUPABASE_SERVICE_KEY}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }


async def _rest(
    client: httpx.AsyncClient,
    method: str,
    path: str,
    *,
    params: dict[str, str] | None = None,
    payload: Any = None,
    prefer: str | None = None,
) -> Any:
    headers = _headers()
    if prefer:
        headers["Prefer"] = prefer
    try:
        response = await client.request(
            method,
            f"{SUPABASE_URL}/rest/v1/{path}",
            headers=headers,
            params=params,
            json=payload,
        )
    except (httpx.TimeoutException, httpx.NetworkError) as exc:
        raise RetryableJobError("database_unavailable", type(exc).__name__) from exc
    if response.status_code >= 500 or response.status_code in (408, 429):
        raise RetryableJobError("database_upstream_error", f"Supabase HTTP {response.status_code}")
    if response.status_code >= 400:
        raise PermanentJobError("database_request_rejected", f"Supabase rejected operation ({response.status_code})")
    if not response.content:
        return []
    try:
        return response.json()
    except ValueError as exc:
        raise RetryableJobError("database_invalid_response", "Supabase returned invalid JSON") from exc


async def _claim(client: httpx.AsyncClient) -> list[dict[str, Any]]:
    rows = await _rest(
        client,
        "POST",
        f"rpc/{CLAIM_RPC}",
        payload={"p_worker_id": WORKER_ID, "p_batch_size": BATCH_SIZE},
    )
    return rows if isinstance(rows, list) else []


async def _farm_geometry(client: httpx.AsyncClient, job: dict[str, Any]) -> dict[str, Any]:
    farm_id = str(job["farm_id"])
    farms = await _rest(
        client, "GET", "farms",
        params={"select": "id,boundary", "id": f"eq.{farm_id}", "limit": "1"},
    )
    if not farms:
        raise PermanentJobError("farm_geometry_missing", "Farm record or canonical boundary is unavailable")
    geometry = farms[0].get("boundary")
    if job.get("plot_id"):
        plots = await _rest(
            client, "GET", "farm_plots",
            params={
                "select": "id,polygon",
                "id": f"eq.{job['plot_id']}",
                "farm_id": f"eq.{farm_id}",
                "limit": "1",
            },
        )
        if not plots:
            raise PermanentJobError("plot_not_found", "The selected plot does not belong to this farm")
        geometry = plots[0].get("polygon")
    if not isinstance(geometry, dict) or geometry.get("type") != "Polygon":
        raise PermanentJobError("invalid_saved_geometry", "Canonical farm/plot Polygon geometry is missing")
    _validate_polygon_structure(geometry)
    return geometry


def _validate_polygon_structure(geometry: dict[str, Any]) -> None:
    rings = geometry.get("coordinates")
    if not isinstance(rings, list) or not rings:
        raise PermanentJobError("invalid_saved_geometry", "Polygon coordinates are missing")
    for ring in rings:
        if not isinstance(ring, list) or len(ring) < 4 or ring[0] != ring[-1]:
            raise PermanentJobError("invalid_saved_geometry", "Polygon ring is not closed or has too few vertices")
        if len(ring) > 5000:
            raise PermanentJobError("geometry_too_complex", "Polygon ring exceeds the 5,000-vertex processing limit")
        for point in ring:
            if not isinstance(point, (list, tuple)) or len(point) < 2:
                raise PermanentJobError("invalid_saved_geometry", "Polygon coordinate is malformed")
            try:
                lon, lat = float(point[0]), float(point[1])
            except (TypeError, ValueError):
                raise PermanentJobError("invalid_saved_geometry", "Polygon coordinate is not numeric")
            if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                raise PermanentJobError("invalid_saved_geometry", "Polygon coordinate is outside WGS84 bounds")


async def _copernicus_token(client: httpx.AsyncClient) -> str:
    if not COPERNICUS_CLIENT_ID or not COPERNICUS_CLIENT_SECRET:
        raise PermanentJobError("satellite_credentials_missing", "Copernicus Data Space credentials are not configured")
    now = time.time()
    if token_cache["token"] and token_cache["expires_at"] > now + 60:
        return str(token_cache["token"])
    try:
        response = await client.post(
            TOKEN_URL,
            data={"grant_type": "client_credentials"},
            auth=(COPERNICUS_CLIENT_ID, COPERNICUS_CLIENT_SECRET),
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
    except (httpx.TimeoutException, httpx.NetworkError) as exc:
        raise RetryableJobError("copernicus_auth_unavailable", type(exc).__name__) from exc
    if response.status_code in (429, 500, 502, 503, 504):
        raise RetryableJobError("copernicus_auth_upstream_error", f"Copernicus auth HTTP {response.status_code}")
    if response.status_code != 200:
        raise PermanentJobError("copernicus_auth_rejected", f"Copernicus authentication rejected ({response.status_code})")
    data = response.json()
    token_cache["token"] = data["access_token"]
    token_cache["expires_at"] = now + int(data.get("expires_in", 3500))
    return str(token_cache["token"])


def _satellite_evalscript(index_type: str) -> str:
    expressions = {
        "NDVI": "(s.B08 - s.B04) / (s.B08 + s.B04 + 0.0001)",
        "NDMI": "(s.B08 - s.B11) / (s.B08 + s.B11 + 0.0001)",
        "NDWI": "(s.B03 - s.B08) / (s.B03 + s.B08 + 0.0001)",
        "SAVI": "1.5 * (s.B08 - s.B04) / (s.B08 + s.B04 + 0.5)",
        "EVI": "2.5 * (s.B08 - s.B04) / (s.B08 + 6.0 * s.B04 - 7.5 * s.B02 + 1.0)",
    }
    expression = expressions.get(index_type)
    if not expression:
        raise PermanentJobError("unsupported_index", f"Unsupported satellite index: {index_type}")
    return f"""//VERSION=3
function setup() {{
  return {{
    input: [{{ bands: ["B02", "B03", "B04", "B08", "B11", "SCL", "dataMask"] }}],
    output: [
      {{ id: "index", bands: 1, sampleType: "FLOAT32" }},
      {{ id: "dataMask", bands: 1, sampleType: "FLOAT32" }}
    ]
  }};
}}
function evaluatePixel(s) {{
  const cloudOrShadow = [3, 8, 9, 10, 11].includes(s.SCL);
  const value = {expression};
  const valid = s.dataMask * (!cloudOrShadow && Number.isFinite(value) ? 1 : 0);
  return {{ index: [valid ? value : NaN], dataMask: [valid] }};
}}"""


async def _run_satellite(
    client: httpx.AsyncClient, job: dict[str, Any], geometry: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]]:
    parameters = job.get("request_payload") or {}
    if not isinstance(parameters, dict):
        raise PermanentJobError("invalid_job_parameters", "Satellite parameters must be an object")
    index_type = str(parameters.get("index_type", "NDVI")).upper()
    try:
        days_back = int(parameters.get("days_back", 30))
    except (TypeError, ValueError):
        raise PermanentJobError("invalid_days_back", "days_back must be an integer")
    if not 5 <= days_back <= 90:
        raise PermanentJobError("invalid_days_back", "days_back must be between 5 and 90")

    token = await _copernicus_token(client)
    date_to = datetime.now(timezone.utc).date()
    date_from = date_to - timedelta(days=days_back)
    body = {
        "input": {
            "bounds": {
                "geometry": geometry,
                "properties": {"crs": "http://www.opengis.net/def/crs/EPSG/0/4326"},
            },
            "data": [{
                "type": "sentinel-2-l2a",
                "dataFilter": {"maxCloudCoverage": 80, "mosaickingOrder": "leastCC"},
            }],
        },
        "aggregation": {
            "timeRange": {
                "from": f"{date_from.isoformat()}T00:00:00Z",
                "to": f"{date_to.isoformat()}T23:59:59Z",
            },
            "aggregationInterval": {"of": "P5D"},
            "lastIntervalBehavior": "SHORTEN",
            "evalscript": _satellite_evalscript(index_type),
            "resx": 10,
            "resy": 10,
        },
        "calculations": {
            "index": {"statistics": {"default": {"percentiles": {"k": [10, 50, 90]}}}},
            "dataMask": {"statistics": {"default": {"percentiles": {"k": [10, 50, 90]}}}},
        },
    }
    try:
        response = await client.post(
            STATISTICS_URL,
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json", "Accept": "application/json"},
            json=body,
            timeout=100,
        )
    except (httpx.TimeoutException, httpx.NetworkError) as exc:
        raise RetryableJobError("satellite_request_unavailable", type(exc).__name__) from exc
    if response.status_code in (429, 500, 502, 503, 504):
        raise RetryableJobError("satellite_upstream_error", f"Copernicus statistics HTTP {response.status_code}")
    if response.status_code != 200:
        raise PermanentJobError("satellite_request_rejected", f"Copernicus statistics rejected ({response.status_code})")

    raw = response.json()
    intervals = raw.get("data") if isinstance(raw, dict) else None
    intervals = intervals if isinstance(intervals, list) else []
    valid_pcts: list[float] = []
    index_means: list[float] = []
    normalized_intervals: list[dict[str, Any]] = []
    for item in intervals:
        outputs = item.get("outputs") or {}
        index_stats = (((outputs.get("index") or {}).get("bands") or {}).get("B0") or {}).get("stats") or {}
        mask_stats = (((outputs.get("dataMask") or {}).get("bands") or {}).get("B0") or {}).get("stats") or {}
        mean = index_stats.get("mean")
        valid_mean = mask_stats.get("mean")
        if isinstance(mean, (int, float)):
            index_means.append(float(mean))
        if isinstance(valid_mean, (int, float)):
            valid_pcts.append(max(0.0, min(100.0, float(valid_mean) * 100.0)))
        normalized_intervals.append({
            "interval": item.get("interval"),
            "index_statistics": index_stats,
            "valid_pixel_fraction": valid_mean,
        })

    valid_pixel_percentage = round(sum(valid_pcts) / len(valid_pcts), 2) if valid_pcts else None
    mean_index = round(sum(index_means) / len(index_means), 5) if index_means else None
    if not intervals or mean_index is None:
        quality_status = "rejected"
        status_reason = "No usable Sentinel-2 observations in the requested window"
    elif valid_pixel_percentage is not None and valid_pixel_percentage < 50:
        quality_status = "partial"
        status_reason = "Less than 50 percent valid pixels on average after cloud and shadow masking"
    elif valid_pixel_percentage is None:
        quality_status = "partial"
        status_reason = "Index statistics returned but valid-pixel coverage could not be calculated"
    else:
        quality_status = "valid"
        status_reason = None

    result_payload = {
        "engine": "satellite",
        "index_type": index_type,
        "mean_index": mean_index,
        "valid_pixel_percentage": valid_pixel_percentage,
        "date_from": date_from.isoformat(),
        "date_to": date_to.isoformat(),
        "spatial_resolution_m": 10,
        "cloud_shadow_mask": "Sentinel-2 SCL classes 3,8,9,10,11 plus dataMask",
        "intervals": normalized_intervals,
        "source_response": raw,
        "quality_reason": status_reason,
    }
    evidence_payload = {
        "evidence_type": "satellite_statistics",
        "source_name": "Copernicus Data Space Ecosystem - Sentinel-2 L2A",
        "source_record_id": None,
        "acquisition_at": None,
        "spatial_resolution_m": 10,
        "valid_pixel_percentage": valid_pixel_percentage,
        "source_version": "Sentinel-2 L2A; GAIA satellite statistics adapter v1",
        "metadata": {
            "index_type": index_type,
            "date_from": date_from.isoformat(),
            "date_to": date_to.isoformat(),
            "aggregation_interval": "P5D",
            "max_cloud_coverage_pct": 80,
            "quality_reason": status_reason,
        },
    }
    return {"payload": result_payload, "quality_status": quality_status, "confidence": None}, evidence_payload



GLOBAL_FOREST_WATCH_API_KEY = os.getenv("GLOBAL_FOREST_WATCH_API_KEY", "")
GFW_DIST_DATASET_URL = "https://data-api.globalforestwatch.org/dataset/umd_glad_dist_alerts"


def _date_parameter(value: Any, name: str) -> datetime:
    try:
        parsed = datetime.strptime(str(value), "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        raise PermanentJobError("invalid_forest_date", f"{name} must use YYYY-MM-DD")
    return parsed


async def _run_sentinel_ndvi_period(
    client: httpx.AsyncClient,
    geometry: dict[str, Any],
    date_from: datetime,
    date_to: datetime,
) -> dict[str, Any]:
    """Return zonal NDVI statistics for one explicit period; no forest classification is inferred."""
    if date_from >= date_to:
        raise PermanentJobError("invalid_forest_date_range", "Forest comparison start must precede end")
    token = await _copernicus_token(client)
    body = {
        "input": {
            "bounds": {
                "geometry": geometry,
                "properties": {"crs": "http://www.opengis.net/def/crs/EPSG/0/4326"},
            },
            "data": [{
                "type": "sentinel-2-l2a",
                "dataFilter": {"maxCloudCoverage": 80, "mosaickingOrder": "leastCC"},
            }],
        },
        "aggregation": {
            "timeRange": {
                "from": f"{date_from.date().isoformat()}T00:00:00Z",
                "to": f"{date_to.date().isoformat()}T23:59:59Z",
            },
            "aggregationInterval": {"of": "P10D"},
            "lastIntervalBehavior": "SHORTEN",
            "evalscript": _satellite_evalscript("NDVI"),
            "resx": 10,
            "resy": 10,
        },
        "calculations": {
            "index": {"statistics": {"default": {"percentiles": {"k": [10, 50, 90]}}}},
            "dataMask": {"statistics": {"default": {"percentiles": {"k": [10, 50, 90]}}}},
        },
    }
    try:
        response = await client.post(
            STATISTICS_URL,
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json", "Accept": "application/json"},
            json=body,
            timeout=100,
        )
    except (httpx.TimeoutException, httpx.NetworkError) as exc:
        raise RetryableJobError("forest_sentinel_unavailable", type(exc).__name__) from exc
    if response.status_code in (408, 429, 500, 502, 503, 504):
        raise RetryableJobError("forest_sentinel_upstream_error", f"Sentinel-2 statistics HTTP {response.status_code}")
    if response.status_code != 200:
        raise PermanentJobError("forest_sentinel_rejected", f"Sentinel-2 statistics rejected ({response.status_code})")
    raw = response.json()
    rows = raw.get("data") if isinstance(raw, dict) else None
    rows = rows if isinstance(rows, list) else []
    means: list[float] = []
    coverage: list[float] = []
    for row in rows:
        outputs = row.get("outputs") or {}
        stats = (((outputs.get("index") or {}).get("bands") or {}).get("B0") or {}).get("stats") or {}
        mask = (((outputs.get("dataMask") or {}).get("bands") or {}).get("B0") or {}).get("stats") or {}
        if isinstance(stats.get("mean"), (int, float)):
            means.append(float(stats["mean"]))
        if isinstance(mask.get("mean"), (int, float)):
            coverage.append(float(mask["mean"]) * 100.0)
    return {
        "mean_ndvi": round(sum(means) / len(means), 5) if means else None,
        "valid_pixel_percentage": round(sum(coverage) / len(coverage), 2) if coverage else None,
        "interval_count": len(rows),
        "date_from": date_from.date().isoformat(),
        "date_to": date_to.date().isoformat(),
        "intervals": rows,
    }


async def _run_glad_disturbance(
    client: httpx.AsyncClient,
    geometry: dict[str, Any],
    date_from: datetime,
) -> dict[str, Any]:
    if not GLOBAL_FOREST_WATCH_API_KEY:
        raise PermanentJobError(
            "global_forest_watch_credentials_missing",
            "GLOBAL_FOREST_WATCH_API_KEY must be configured to query GLAD disturbance data",
        )
    headers = {"x-api-key": GLOBAL_FOREST_WATCH_API_KEY, "Accept": "application/json"}
    try:
        version_response = await client.get(GFW_DIST_DATASET_URL, headers=headers, timeout=30)
    except (httpx.TimeoutException, httpx.NetworkError) as exc:
        raise RetryableJobError("glad_metadata_unavailable", type(exc).__name__) from exc
    if version_response.status_code in (408, 429, 500, 502, 503, 504):
        raise RetryableJobError("glad_metadata_upstream_error", f"Global Forest Watch metadata HTTP {version_response.status_code}")
    if version_response.status_code != 200:
        raise PermanentJobError("glad_metadata_rejected", f"Global Forest Watch metadata rejected ({version_response.status_code})")
    metadata = version_response.json()
    versions = ((metadata.get("data") or {}).get("versions") or []) if isinstance(metadata, dict) else []
    dataset_version = versions[-1] if isinstance(versions, list) and versions else None
    if not isinstance(dataset_version, str) or not re.fullmatch(r"v[0-9]{8}", dataset_version):
        raise RetryableJobError("glad_metadata_invalid", "Global Forest Watch did not provide a recognized immutable dataset version")

    # Date is generated from a validated datetime, not accepted as arbitrary SQL.
    date_literal = date_from.date().isoformat()
    sql = (
        "SELECT longitude, latitude, area__ha, umd_glad_landsat_alerts__date, "
        "umd_glad_landsat_alerts__confidence, umd_glad_dist_alerts__intensity "
        f"FROM results WHERE umd_glad_landsat_alerts__date >= '{date_literal}' LIMIT 1000"
    )
    try:
        response = await client.post(
            f"{GFW_DIST_DATASET_URL}/{dataset_version}/query/json",
            headers={**headers, "Content-Type": "application/json"},
            json={"sql": sql, "geometry": geometry},
            timeout=90,
        )
    except (httpx.TimeoutException, httpx.NetworkError) as exc:
        raise RetryableJobError("glad_api_unavailable", type(exc).__name__) from exc
    if response.status_code in (408, 429, 500, 502, 503, 504):
        raise RetryableJobError("glad_api_upstream_error", f"Global Forest Watch API HTTP {response.status_code}")
    if response.status_code != 200:
        raise PermanentJobError("glad_api_rejected", f"Global Forest Watch API rejected query ({response.status_code})")
    payload = response.json()
    if not isinstance(payload, dict) or payload.get("status") not in (None, "success"):
        raise RetryableJobError("glad_api_invalid_response", "Global Forest Watch returned an unexpected response")
    alerts = payload.get("data")
    if not isinstance(alerts, list):
        raise RetryableJobError("glad_api_invalid_response", "Global Forest Watch response has no data array")
    area_values = [float(row["area__ha"]) for row in alerts if isinstance(row, dict) and isinstance(row.get("area__ha"), (int, float))]
    confidence_counts = {"high": 0, "nominal": 0, "low": 0, "unknown": 0}
    for row in alerts:
        confidence = str(row.get("umd_glad_landsat_alerts__confidence") or "unknown").lower()
        confidence_counts[confidence if confidence in ("high", "nominal", "low") else "unknown"] += 1
    return {
        "dataset": "umd_glad_dist_alerts",
        "dataset_version": dataset_version,
        "alert_count_returned": len(alerts),
        "alert_area_ha_returned": round(sum(area_values), 4) if area_values else None,
        "confidence_counts": confidence_counts,
        "truncated_at_limit": len(alerts) >= 1000,
        "alerts": alerts,
        "source_note": "GLAD DIST alerts indicate vegetation disturbance; they are not, by themselves, confirmed deforestation or legal forest-loss determinations.",
    }


async def _run_forest(client: httpx.AsyncClient, job: dict[str, Any], geometry: dict[str, Any]):
    params = job.get("request_payload") or {}
    if not isinstance(params, dict):
        raise PermanentJobError("invalid_job_parameters", "Forest parameters must be an object")
    if not GLOBAL_FOREST_WATCH_API_KEY:
        raise PermanentJobError(
            "global_forest_watch_credentials_missing",
            "GLOBAL_FOREST_WATCH_API_KEY must be configured to run Forest Intelligence",
        )
    try:
        days_back = int(params.get("days_back", 365))
    except (TypeError, ValueError):
        raise PermanentJobError("invalid_forest_days_back", "days_back must be an integer")
    if not 30 <= days_back <= 730:
        raise PermanentJobError("invalid_forest_days_back", "days_back must be between 30 and 730")
    date_to = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    date_from = date_to - timedelta(days=days_back)
    comparison_days = min(90, max(30, days_back // 3))
    recent_from = date_to - timedelta(days=comparison_days)
    baseline_to = recent_from - timedelta(days=1)
    baseline_from = baseline_to - timedelta(days=comparison_days - 1)

    glad, recent, baseline = await asyncio.gather(
        _run_glad_disturbance(client, geometry, date_from),
        _run_sentinel_ndvi_period(client, geometry, recent_from, date_to),
        _run_sentinel_ndvi_period(client, geometry, baseline_from, baseline_to),
    )
    delta = None
    if recent["mean_ndvi"] is not None and baseline["mean_ndvi"] is not None:
        delta = round(recent["mean_ndvi"] - baseline["mean_ndvi"], 5)
    coverage_values = [
        value for value in (recent["valid_pixel_percentage"], baseline["valid_pixel_percentage"])
        if value is not None
    ]
    coverage = round(sum(coverage_values) / len(coverage_values), 2) if coverage_values else None
    quality = "valid"
    reasons = []
    if not glad["alerts"] and recent["mean_ndvi"] is None and baseline["mean_ndvi"] is None:
        quality = "rejected"
        reasons.append("No GLAD alerts or usable Sentinel-2 observations were returned")
    elif coverage is None or coverage < 50:
        quality = "partial"
        reasons.append("Sentinel-2 valid-pixel coverage is missing or below 50 percent")
    if glad["truncated_at_limit"]:
        quality = "partial"
        reasons.append("GLAD alert response reached the 1,000-record cap; alert totals may be incomplete")
    if recent["mean_ndvi"] is None or baseline["mean_ndvi"] is None:
        quality = "partial" if quality != "rejected" else quality
        reasons.append("NDVI comparison is incomplete because one comparison window has no usable observations")

    result_payload = {
        "engine": "forest",
        "analysis_type": "GLAD disturbance alerts plus Sentinel-2 NDVI period comparison",
        "analysis_window": {"date_from": date_from.date().isoformat(), "date_to": date_to.date().isoformat()},
        "glad_disturbance": {k: v for k, v in glad.items() if k != "alerts"},
        "sentinel2_ndvi": {
            "baseline": {k: v for k, v in baseline.items() if k != "intervals"},
            "recent": {k: v for k, v in recent.items() if k != "intervals"},
            "mean_ndvi_change": delta,
            "interpretation": "A change in NDVI is a vegetation-greenness signal, not a validated tree-cover-loss measurement.",
        },
        "quality_reasons": reasons,
    }
    evidence = [
        {
            "evidence_type": "glad_disturbance_query",
            "source_name": "Global Forest Watch - UMD GLAD DIST Alerts",
            "source_record_id": None,
            "acquisition_at": None,
            "spatial_resolution_m": 30,
            "valid_pixel_percentage": None,
            "source_version": glad["dataset_version"],
            "metadata": {
                "dataset": glad["dataset"],
                "query_start_date": date_from.date().isoformat(),
                "query_end_date": date_to.date().isoformat(),
                "returned_alert_count": glad["alert_count_returned"],
                "returned_alert_area_ha": glad["alert_area_ha_returned"],
                "confidence_counts": glad["confidence_counts"],
                "truncated_at_limit": glad["truncated_at_limit"],
                "alerts": glad["alerts"],
                "interpretation_limit": "Vegetation disturbance alerts are not confirmed deforestation.",
            },
        },
        {
            "evidence_type": "sentinel2_ndvi_comparison",
            "source_name": "Copernicus Data Space Ecosystem - Sentinel-2 L2A",
            "source_record_id": None,
            "acquisition_at": None,
            "spatial_resolution_m": 10,
            "valid_pixel_percentage": coverage,
            "source_version": "Sentinel-2 L2A; GAIA forest comparison adapter v1",
            "metadata": {
                "baseline": baseline,
                "recent": recent,
                "mean_ndvi_change": delta,
                "cloud_shadow_mask": "Sentinel-2 SCL classes 3,8,9,10,11 plus dataMask",
            },
        },
    ]
    return {"payload": result_payload, "quality_status": quality, "confidence": None}, evidence

def _forest_alert_fingerprint(alert: dict[str, Any]) -> str:
    """Stable identity excludes mutable area/confidence/intensity attributes."""
    alert_date = str(alert.get("umd_glad_landsat_alerts__date") or "")[:10]
    try:
        latitude = round(float(alert["latitude"]), 5)
        longitude = round(float(alert["longitude"]), 5)
    except (KeyError, TypeError, ValueError):
        raise PermanentJobError("glad_alert_identity_missing", "GLAD alert lacks valid coordinates")
    if not alert_date:
        raise PermanentJobError("glad_alert_identity_missing", "GLAD alert lacks an event date")
    identity = f"{alert_date}|{latitude:.5f}|{longitude:.5f}"
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()


async def _record_forest_timeline(
    client: httpx.AsyncClient,
    job: dict[str, Any],
    geometry: dict[str, Any],
    forest_evidence: dict[str, Any],
) -> dict[str, Any]:
    existing = await _rest(
        client, "GET", "forest_observation_snapshots",
        params={"select": "id,alert_count", "job_id": f"eq.{job['id']}", "limit": "1"},
    )
    if existing:
        snapshot_id = str(existing[0]["id"])
        prior_rows = await _rest(
            client, "GET", "forest_alert_observations",
            params={"select": "observation_status", "snapshot_id": f"eq.{snapshot_id}", "limit": "5000"},
        )
        counts = {"newly_appearing": 0, "recurring": 0, "no_longer_reported": 0}
        for prior in prior_rows:
            status = prior.get("observation_status")
            if status in counts:
                counts[status] += 1
        return {"snapshot_id": snapshot_id, "alert_count": existing[0].get("alert_count", 0), **counts, "idempotent_replay": True}

    metadata = forest_evidence.get("metadata") or {}
    raw_alerts = metadata.get("alerts") or []
    if not isinstance(raw_alerts, list):
        raise PermanentJobError("forest_timeline_invalid_alerts", "GLAD evidence alerts must be an array")

    normalized_by_fingerprint: dict[str, dict[str, Any]] = {}
    for alert in raw_alerts:
        if not isinstance(alert, dict):
            continue
        try:
            latitude = float(alert["latitude"])
            longitude = float(alert["longitude"])
        except (KeyError, TypeError, ValueError):
            continue
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            continue
        fingerprint = _forest_alert_fingerprint(alert)
        normalized_by_fingerprint[fingerprint] = {
            "fingerprint": fingerprint,
            "alert_date": str(alert.get("umd_glad_landsat_alerts__date") or "")[:10],
            "latitude": latitude,
            "longitude": longitude,
            "area_ha": alert.get("area__ha"),
            "confidence": alert.get("umd_glad_landsat_alerts__confidence") or "unknown",
            "intensity": alert.get("umd_glad_dist_alerts__intensity"),
            "source_record": alert,
        }
    normalized = list(normalized_by_fingerprint.values())

    # The worker's actual validated query window is embedded in the evidence.
    start_date = str(metadata.get("query_start_date") or "")
    end_date = str(metadata.get("query_end_date") or "")
    if not start_date or not end_date:
        raise PermanentJobError("forest_timeline_window_missing", "GLAD query window metadata is missing")

    geometry_digest = hashlib.sha256(
        json.dumps(geometry, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    ).hexdigest()
    rows = await _rest(
        client,
        "POST",
        "rpc/record_forest_observation_snapshot",
        payload={
            "p_job_id": str(job["id"]),
            "p_geometry_sha256": geometry_digest,
            "p_dataset_version": str(forest_evidence.get("source_version") or ""),
            "p_query_start_date": start_date,
            "p_query_end_date": end_date,
            "p_truncated": bool(metadata.get("truncated_at_limit")),
            "p_alerts": normalized,
        },
    )
    return rows if isinstance(rows, dict) else {"result": rows}


async def _process_job(client: httpx.AsyncClient, job: dict[str, Any]) -> None:
    engine = str(job.get("engine") or "")
    if engine not in ("satellite", "forest"):
        raise PermanentJobError(
            "engine_not_ready",
            f"The {engine or 'unknown'} engine is not registered with this worker yet",
        )
    geometry = await _farm_geometry(client, job)
    result, evidence = (
        await _run_forest(client, job, geometry)
        if engine == "forest"
        else await _run_satellite(client, job, geometry)
    )

    if engine == "forest":
        glad_evidence = next(
            (item for item in evidence if item.get("evidence_type") == "glad_disturbance_query"),
            None,
        )
        if glad_evidence is None:
            raise PermanentJobError("forest_timeline_evidence_missing", "GLAD evidence is required for timeline persistence")
        timeline = await _record_forest_timeline(client, job, geometry, glad_evidence)
        result["payload"]["observation_timeline"] = timeline

    # Validate result serialization before persistence; each evidence record
    # receives its own independent hash below.
    json.dumps(result["payload"], sort_keys=True, separators=(",", ":"), allow_nan=False)
    job_id = str(job["id"])

    result_row = {
        "job_id": job_id,
        "engine": engine,
        "schema_version": "1.0.0",
        "result_payload": result["payload"],
        "confidence": result["confidence"],
        "quality_status": result["quality_status"],
    }
    await _rest(
        client, "POST", "earth_intelligence_results",
        params={"on_conflict": "job_id"},
        payload=result_row,
        prefer="resolution=merge-duplicates,return=minimal",
    )

    # Replace evidence for this job on retry; the result row is keyed by job_id.
    evidence_types = (
        ["satellite_statistics"] if isinstance(evidence, dict)
        else ["glad_disturbance_query", "sentinel2_ndvi_comparison"]
    )
    for evidence_type in evidence_types:
        await _rest(
            client, "DELETE", "earth_intelligence_evidence",
            params={"job_id": f"eq.{job_id}", "evidence_type": f"eq.{evidence_type}"},
            prefer="return=minimal",
        )
    evidence_rows = [evidence] if isinstance(evidence, dict) else evidence
    for evidence_item in evidence_rows:
        evidence_serialized = json.dumps(
            evidence_item, sort_keys=True, separators=(",", ":"), allow_nan=False
        )
        evidence_digest = hashlib.sha256(evidence_serialized.encode("utf-8")).hexdigest()
        evidence_row = {
            **evidence_item,
            "job_id": job_id,
            "processed_at": datetime.now(timezone.utc).isoformat(),
            "content_sha256": evidence_digest,
        }
        await _rest(
            client, "POST", "earth_intelligence_evidence",
            payload=evidence_row,
            prefer="return=minimal",
        )

    updated = await _rest(
        client, "PATCH", "earth_intelligence_jobs",
        params={"id": f"eq.{job_id}", "status": "eq.running", "locked_by": f"eq.{WORKER_ID}"},
        payload={
            "status": "succeeded",
            "completed_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "locked_at": None,
            "locked_by": None,
            "error_code": None,
            "error_message": None,
        },
        prefer="return=representation",
    )
    if not updated:
        raise RetryableJobError("job_lease_lost", "Job lease was lost before completion")


async def _record_failure(
    client: httpx.AsyncClient, job: dict[str, Any], code: str, message: str, permanent: bool,
    retry_after: int | None = None,
) -> None:
    attempts = int(job.get("attempts") or 1)
    max_attempts = int(job.get("max_attempts") or 4)
    terminal = permanent or attempts >= max_attempts
    delay = retry_after or min(900, 15 * (2 ** max(0, attempts - 1)))
    payload = {
        "status": "failed",
        "error_code": code[:100],
        "error_message": message[:1000],
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "locked_at": None,
        "locked_by": None,
    }
    if terminal:
        payload["attempts"] = max_attempts
        payload["available_at"] = (datetime.now(timezone.utc) + timedelta(days=3650)).isoformat()
        payload["completed_at"] = datetime.now(timezone.utc).isoformat()
    else:
        payload["available_at"] = (datetime.now(timezone.utc) + timedelta(seconds=delay)).isoformat()
    await _rest(
        client, "PATCH", "earth_intelligence_jobs",
        params={"id": f"eq.{job['id']}", "status": "eq.running", "locked_by": f"eq.{WORKER_ID}"},
        payload=payload,
        prefer="return=minimal",
    )
    log.warning(
        "job=%s engine=%s failure=%s terminal=%s attempts=%s/%s",
        job.get("id"), job.get("engine"), code, terminal, attempts, max_attempts,
    )


async def _handle_job(client: httpx.AsyncClient, job: dict[str, Any]) -> None:
    log.info("claimed job=%s engine=%s attempt=%s", job.get("id"), job.get("engine"), job.get("attempts"))
    try:
        await _process_job(client, job)
        log.info("completed job=%s engine=%s", job.get("id"), job.get("engine"))
    except PermanentJobError as exc:
        await _record_failure(client, job, exc.code, str(exc), permanent=True)
    except RetryableJobError as exc:
        await _record_failure(client, job, exc.code, str(exc), permanent=False, retry_after=exc.retry_after)
    except Exception as exc:
        log.exception("unexpected job failure id=%s", job.get("id"))
        await _record_failure(
            client, job, "unexpected_worker_error", type(exc).__name__, permanent=False
        )


def _request_shutdown(signum: int, _frame: Any) -> None:
    global shutdown_requested
    shutdown_requested = True
    log.info("received signal=%s; stopping new job claims after current job", signum)


async def main() -> None:
    if not SUPABASE_URL or not SUPABASE_SERVICE_KEY:
        raise RuntimeError("SUPABASE_URL and SUPABASE_SERVICE_KEY must be configured")
    signal.signal(signal.SIGTERM, _request_shutdown)
    signal.signal(signal.SIGINT, _request_shutdown)
    timeout = httpx.Timeout(110, connect=15)
    limits = httpx.Limits(max_connections=10, max_keepalive_connections=5)
    async with httpx.AsyncClient(timeout=timeout, limits=limits) as client:
        log.info("worker started id=%s poll=%ss batch=%s", WORKER_ID, POLL_SECONDS, BATCH_SIZE)
        while not shutdown_requested:
            try:
                jobs = await _claim(client)
                if not jobs:
                    await asyncio.sleep(POLL_SECONDS)
                    continue
                for job in jobs:
                    if shutdown_requested:
                        break
                    await _handle_job(client, job)
            except RetryableJobError as exc:
                log.warning("queue polling failed: %s; retrying", exc.code)
                await asyncio.sleep(POLL_SECONDS)
            except Exception:
                log.exception("queue polling failed")
                await asyncio.sleep(POLL_SECONDS)
    log.info("worker stopped cleanly")


if __name__ == "__main__":
    asyncio.run(main())
