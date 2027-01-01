"""NASA POWER daily ingestion adapter.

This adapter intentionally labels NASA POWER values as source-derived estimates,
not ground-station measurements. Invoke only from a trusted scheduled/admin job.
"""
from __future__ import annotations

import os
import hmac
import math
from datetime import date, datetime, timezone
from typing import Any

import httpx
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

router = APIRouter(tags=["ClimateID Ingestion"])
POWER_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"
PARAMETERS = (
    "T2M,T2M_MAX,T2M_MIN,PRECTOTCORR,RH2M,WS2M,ALLSKY_SFC_SW_DWN"
)


class NasaPowerIngestRequest(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    start_date: date
    end_date: date
    country_code: str | None = Field(default="NG", min_length=2, max_length=2)
    admin1_code: str | None = None
    admin2_code: str | None = None


def _validate_date_window(start_date: date, end_date: date, today_utc: date) -> None:
    if start_date > end_date:
        raise HTTPException(422, "start_date must not be after end_date")
    if end_date >= today_utc:
        raise HTTPException(422, "end_date must be before today (UTC)")
    if (end_date - start_date).days > 364:
        raise HTTPException(422, "Maximum ingestion window is 365 calendar days")



def _build_observations(
    parameter_data: Any,
    parameter_meta: Any,
    latitude: float,
    longitude: float,
    start_date: date,
    end_date: date,
) -> list[dict[str, Any]]:
    """Normalize NASA POWER daily values without accepting sentinels or non-finite data."""
    if not isinstance(parameter_data, dict) or not parameter_data:
        raise HTTPException(502, "NASA POWER returned no parameter data")
    if not isinstance(parameter_meta, dict):
        parameter_meta = {}

    observations: list[dict[str, Any]] = []
    allowed_codes = {item.strip() for item in PARAMETERS.split(",")}
    for variable_code, day_values in parameter_data.items():
        if variable_code not in allowed_codes or not isinstance(day_values, dict):
            continue
        meta = parameter_meta.get(variable_code, {})
        if not isinstance(meta, dict):
            meta = {}
        unit = meta.get("units") or meta.get("unit")
        if not isinstance(unit, str) or not unit.strip():
            unit = "unknown"

        for day_key, raw_value in day_values.items():
            try:
                observed_date = datetime.strptime(str(day_key), "%Y%m%d").date()
            except (TypeError, ValueError):
                continue
            if observed_date < start_date or observed_date > end_date:
                continue
            try:
                value = float(raw_value)
            except (TypeError, ValueError):
                continue
            # NASA POWER's missing-data sentinel must never enter climate observations.
            if not math.isfinite(value) or value == -999.0:
                continue

            observed_at = datetime(
                observed_date.year, observed_date.month, observed_date.day,
                tzinfo=timezone.utc,
            )
            observations.append({
                "variable_code": variable_code,
                "value": value,
                "unit": unit.strip(),
                "observed_at": observed_at.isoformat(),
                "source_record_key": f"{latitude:.6f}:{longitude:.6f}:{day_key}",
                "metadata": {
                    "community": "AG",
                    "time_standard": "UTC",
                    "parameter_long_name": meta.get("longname") or meta.get("long_name"),
                    "spatial_resolution": meta.get("spatial_resolution"),
                    "evidence_class": "gridded_source_estimate",
                },
            })

    if not observations:
        raise HTTPException(502, "NASA POWER returned no usable daily observations for the requested period")
    return observations


def _authorize_ingestion(provided_key: str | None) -> None:
    expected = os.environ.get("ENV_INTEL_INGESTION_KEY", "")
    if not expected:
        raise HTTPException(503, "Environmental ingestion is not configured")
    if not provided_key or not hmac.compare_digest(provided_key, expected):
        raise HTTPException(401, "Invalid ingestion credential")


async def _rpc(client: httpx.AsyncClient, supabase_url: str, service_key: str,
               function_name: str, payload: dict[str, Any]):
    response = await client.post(
        f"{supabase_url}/rest/v1/rpc/{function_name}",
        headers={
            "apikey": service_key,
            "Authorization": f"Bearer {service_key}",
            "Content-Type": "application/json",
        },
        json=payload,
    )
    if response.status_code >= 400:
        raise HTTPException(502, f"Environmental database operation failed ({function_name})")
    try:
        return response.json()
    except ValueError:
        raise HTTPException(502, f"Environmental database returned invalid JSON ({function_name})")


@router.post("/internal/environment/climate/nasa-power/ingest")
async def ingest_nasa_power_daily(
    payload: NasaPowerIngestRequest,
    x_environmental_ingestion_key: str | None = Header(default=None),
):
    """Ingest at most 365 days of NASA POWER daily agricultural meteorology."""
    _authorize_ingestion(x_environmental_ingestion_key)

    today_utc = datetime.now(timezone.utc).date()
    _validate_date_window(payload.start_date, payload.end_date, today_utc)

    supabase_url = os.environ.get("SUPABASE_URL", "").rstrip("/")
    service_key = os.environ.get("SUPABASE_SERVICE_KEY", "")
    if not supabase_url or not service_key:
        raise HTTPException(503, "Environmental database is not configured")

    params = {
        "parameters": PARAMETERS,
        "community": "AG",
        "longitude": payload.longitude,
        "latitude": payload.latitude,
        "start": payload.start_date.strftime("%Y%m%d"),
        "end": payload.end_date.strftime("%Y%m%d"),
        "time-standard": "UTC",
        "format": "JSON",
    }

    try:
        async with httpx.AsyncClient(timeout=45) as client:
            nasa_response = await client.get(POWER_URL, params=params)
            nasa_response.raise_for_status()
            nasa_data = nasa_response.json()
            if not isinstance(nasa_data, dict):
                raise HTTPException(502, "NASA POWER returned an invalid response document")
            properties = nasa_data.get("properties")
            parameter_data = properties.get("parameter") if isinstance(properties, dict) else None
            parameter_meta = nasa_data.get("parameters", {})
            observations = _build_observations(
                parameter_data, parameter_meta, payload.latitude, payload.longitude,
                payload.start_date, payload.end_date,
            )

            location = await _rpc(
                client, supabase_url, service_key, "gaia_climate_register_location",
                {
                    "p_lat": payload.latitude,
                    "p_lon": payload.longitude,
                    "p_country_code": payload.country_code,
                    "p_admin1_code": payload.admin1_code,
                    "p_admin2_code": payload.admin2_code,
                },
            )

            ingestion = await _rpc(
                client, supabase_url, service_key, "gaia_climate_ingest_power_batch",
                {
                    "p_climate_location_id": location["location_id"],
                    "p_observations": observations,
                    "p_source_version": nasa_data.get("header", {}).get("api", {}).get("version"),
                },
            )

        return {
            "ok": True,
            "source": "NASA POWER Daily API",
            "climate_id": location["climate_id"],
            "location_id": location["location_id"],
            "requested_period": {
                "start": payload.start_date.isoformat(),
                "end": payload.end_date.isoformat(),
            },
            "ingestion": ingestion,
            "evidence_note": (
                "These are gridded NASA POWER source-derived estimates, not "
                "farm weather-station measurements. Quality status remains unreviewed."
            ),
        }
    except HTTPException:
        raise
    except httpx.HTTPStatusError as exc:
        raise HTTPException(502, f"NASA POWER request failed with HTTP {exc.response.status_code}")
    except httpx.TimeoutException:
        raise HTTPException(504, "NASA POWER request timed out")
    except Exception:
        raise HTTPException(502, "NASA POWER ingestion failed")
