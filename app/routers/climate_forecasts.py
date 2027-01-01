"""Authenticated CLIMATE-3 forecast API backed by production ECMWF forecast RPC."""
from __future__ import annotations
import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Optional

import httpx
from fastapi import APIRouter, Header, HTTPException, Query

from app.services.auth import verify_supabase_token

log = logging.getLogger("gaia.climate_forecasts")
router = APIRouter(tags=["Climate Intelligence"])

VARIABLES = {
    "T2M": {"name": "2-metre air temperature", "category": "temperature", "unit": "°C"},
    "TP": {"name": "Interval precipitation", "category": "rainfall", "unit": "mm"},
    "RH2M": {"name": "2-metre relative humidity", "category": "humidity", "unit": "%"},
    "WS10M": {"name": "10-metre wind speed", "category": "wind", "unit": "m/s"},
    "SSRD": {"name": "Interval surface solar radiation", "category": "solar_radiation", "unit": "kWh/m²"},
}
MAX_FORECAST_WINDOW = timedelta(days=10)


def _auth(value: Optional[str]) -> None:
    if not value or not value.startswith("Bearer "):
        raise HTTPException(401, "Missing Bearer token")
    try:
        user = verify_supabase_token(value.split(" ", 1)[1].strip())
    except Exception:
        raise HTTPException(401, "Invalid or expired token")
    if not user or not user.get("sub"):
        raise HTTPException(401, "Token subject is missing")


def _variables(raw: Optional[str]) -> list[str]:
    if not raw:
        return list(VARIABLES)
    values = list(dict.fromkeys(item.strip().upper() for item in raw.split(",") if item.strip()))
    unknown = sorted(set(values) - set(VARIABLES))
    if unknown:
        raise HTTPException(422, "Unsupported forecast variable code(s): " + ", ".join(unknown))
    if not values:
        raise HTTPException(422, "At least one forecast variable is required")
    return values


def _period(start: datetime, end: datetime, now: Optional[datetime] = None) -> None:
    now = now or datetime.now(timezone.utc)
    if start.tzinfo is None or end.tzinfo is None:
        raise HTTPException(422, "Forecast timestamps must include a timezone")
    if start > end:
        raise HTTPException(422, "start must not be after end")
    if start < now - timedelta(days=2):
        raise HTTPException(422, "Forecast start cannot be more than 48 hours in the past")
    if end > now + MAX_FORECAST_WINDOW:
        raise HTTPException(422, "Forecast end exceeds the 10-day IFS supported horizon")
    if end - start > MAX_FORECAST_WINDOW:
        raise HTTPException(422, "Maximum forecast query window is 16 days")


async def _fetch(climate_id: str, start: datetime, end: datetime, codes: list[str]) -> dict:
    url = os.environ.get("SUPABASE_URL", "").rstrip("/")
    key = os.environ.get("SUPABASE_SERVICE_KEY", "")
    if not url or not key:
        raise HTTPException(503, "Climate forecast database is not configured")
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(
                url + "/rest/v1/rpc/gaia_climate_get_forecasts",
                headers={"apikey": key, "Authorization": "Bearer " + key, "Content-Type": "application/json"},
                json={
                    "p_climate_id": climate_id,
                    "p_start": start.astimezone(timezone.utc).isoformat(),
                    "p_end": end.astimezone(timezone.utc).isoformat(),
                    "p_variable_codes": codes,
                },
            )
        if response.status_code == 404:
            raise HTTPException(503, "Production climate forecast RPC is unavailable")
        if response.status_code >= 400:
            log.error("Climate forecast RPC HTTP %s", response.status_code)
            if response.status_code == 400:
                raise HTTPException(422, "Invalid climate forecast request")
            raise HTTPException(503, "Climate forecast query unavailable")
        data = response.json()
        if not isinstance(data, dict):
            raise HTTPException(502, "Invalid climate forecast response")
        if data.get("error") == "climate_id_not_found":
            raise HTTPException(404, "ClimateID not found")
        rows = data.get("forecasts")
        if data.get("ok") is not True or not isinstance(rows, list) or len(rows) > 5000:
            raise HTTPException(502, "Climate forecast response failed integrity validation")
        return data
    except HTTPException:
        raise
    except httpx.TimeoutException:
        raise HTTPException(504, "Climate forecast query timed out")
    except Exception:
        log.exception("Climate forecast RPC request failed")
        raise HTTPException(503, "Climate forecast query unavailable")


@router.get("/api/v1/climate/{climate_id}/forecasts")
async def climate_forecasts(
    climate_id: str,
    start: datetime = Query(...),
    end: datetime = Query(...),
    variables: Optional[str] = Query(None),
    authorization: Optional[str] = Header(None),
):
    _auth(authorization)
    _period(start, end)
    codes = _variables(variables)
    data = await _fetch(climate_id, start, end, codes)
    rows = [
        {**row, "variable": VARIABLES[row["variable_code"]], "evidence_class": "numerical_weather_prediction"}
        for row in data["forecasts"]
        if row.get("variable_code") in VARIABLES
    ]
    return {
        "ok": True,
        "climate_id": climate_id,
        "location": data["location"],
        "period": {"start": start.isoformat(), "end": end.isoformat()},
        "variables": codes,
        "count": len(rows),
        "forecasts": rows,
        "model": "ECMWF Integrated Forecasting System (IFS)",
        "forecast_note": "These are model forecasts, not observed weather or farm weather-station measurements. Each record retains its issue time, valid period, lead time, source and quality status.",
        "ecmwf_service_notice": "This service is based on data and products of the European Centre for Medium-Range Weather Forecasts (ECMWF).",\n        "attribution": (f"ECMWF IFS Forecast data, accessed from ECMWF Open Data, © European Centre for Medium-Range Weather Forecasts (ECMWF), {datetime.now(timezone.utc).year}. Licensed under CC BY 4.0. Adapted for GAIA; forecast fields are sampled at registered climate points, converted to GAIA units, 2-m relative humidity is derived from temperature/dewpoint, and cumulative precipitation/solar radiation are differenced into intervals. Source: https://data.ecmwf.int/forecasts/. Licence: https://creativecommons.org/licenses/by/4.0/."),
        "ecmwf_disclaimer": "ECMWF does not accept any liability whatsoever for any error or omission in the data, their availability, or for any loss or damage arising from their use.",
    }
