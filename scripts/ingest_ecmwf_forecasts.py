"""Production ECMWF IFS Open Data forecast ingestion worker.

Run as a private Render Cron Job with SUPABASE_URL and SUPABASE_SERVICE_KEY.
It downloads one global GRIB2 bundle per run, samples every registered GAIA
climate point, normalizes physical units, and writes immutable forecast cycles.
"""
from __future__ import annotations

import json
import math
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from typing import Any

PARAMETERS = ("2t", "2d", "tp", "10u", "10v", "ssrd")
STEPS = (24, 48, 72, 96, 120, 144, 168, 192, 216, 240)
MAX_LOCATIONS = 500


def _utc_from_grib(date_value: int, time_value: int) -> datetime:
    text = f"{int(date_value):08d}{int(time_value):04d}"
    return datetime.strptime(text, "%Y%m%d%H%M").replace(tzinfo=timezone.utc)


def _finite(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _normalize_location(raw: dict[int, dict[str, dict[str, Any]]],
                         location: dict[str, Any],
                         issued_at: datetime) -> list[dict[str, Any]]:
    """Convert sampled IFS fields into GAIA standard units and interval semantics."""
    output: list[dict[str, Any]] = []
    previous_accum: dict[str, tuple[int, float]] = {}

    for step in STEPS:
        fields = raw.get(step, {})
        valid_at = issued_at + timedelta(hours=step)
        meta_base = {
            "model": "IFS",
            "resolution": "0p25",
            "gridpoint_latitude": location.get("_grid_lat"),
            "gridpoint_longitude": location.get("_grid_lon"),
            "grid_distance_km": location.get("_grid_distance_km"),
            "evidence_class": "numerical_weather_prediction",
        }

        temperature = _finite(fields.get("2t", {}).get("value"))
        if temperature is not None:
            output.append({
                "variable_code": "T2M",
                "value": round(temperature - 273.15, 4),
                "unit": "°C",
                "issued_at": issued_at.isoformat(),
                "valid_from": valid_at.isoformat(),
                "valid_to": valid_at.isoformat(),
                "lead_hours": step,
                "forecast_method": "ECMWF IFS deterministic forecast",
                "metadata": {**meta_base, "grib_parameter": "2t",\n                            "grib_step_range": fields.get("2t", {}).get("step_range")},
            })

        dewpoint_kelvin = _finite(fields.get("2d", {}).get("value"))
        if temperature is not None and dewpoint_kelvin is not None:
            temperature_c = temperature - 273.15
            dewpoint_c = dewpoint_kelvin - 273.15
            # Magnus-Tetens saturation-vapour-pressure ratio; dewpoint is
            # converted to a 2-m relative-humidity estimate and capped physically.
            exponent = (
                17.625 * dewpoint_c / (243.04 + dewpoint_c)
                - 17.625 * temperature_c / (243.04 + temperature_c)
            )
            humidity = min(100.0, max(0.0, 100.0 * math.exp(exponent)))
            output.append({
                "variable_code": "RH2M", "value": round(humidity, 3),
                "unit": "%", "issued_at": issued_at.isoformat(),
                "valid_from": valid_at.isoformat(), "valid_to": valid_at.isoformat(),
                "lead_hours": step,
                "forecast_method": "ECMWF IFS deterministic forecast",
                "metadata": {
                    **meta_base, "components": ["2t", "2d"],
                    "derivation": "Magnus-Tetens saturation-vapour-pressure ratio",\n                    "grib_step_ranges": {\n                        "2t": fields.get("2t", {}).get("step_range"),\n                        "2d": fields.get("2d", {}).get("step_range"),\n                    },
                },
            })

        u10 = _finite(fields.get("10u", {}).get("value"))
        v10 = _finite(fields.get("10v", {}).get("value"))
        if u10 is not None and v10 is not None:
            output.append({
                "variable_code": "WS10M",
                "value": round(math.hypot(u10, v10), 4),
                "unit": "m/s", "issued_at": issued_at.isoformat(),
                "valid_from": valid_at.isoformat(), "valid_to": valid_at.isoformat(),
                "lead_hours": step,
                "forecast_method": "ECMWF IFS deterministic forecast",
                "metadata": {**meta_base, "components": ["10u", "10v"],\n                            "grib_step_ranges": {\n                                "10u": fields.get("10u", {}).get("step_range"),\n                                "10v": fields.get("10v", {}).get("step_range"),\n                            }},
            })

        for grib_code, gaia_code, unit, multiplier, divisor in (
            ("tp", "TP", "mm", 1000.0, 1.0),
            ("ssrd", "SSRD", "kWh/m²", 1.0, 3600000.0),
        ):
            cumulative = _finite(fields.get(grib_code, {}).get("value"))
            if cumulative is None or cumulative < 0:
                continue
            previous = previous_accum.get(grib_code)
            prior_step, prior_value = previous if previous else (0, 0.0)
            interval_value = cumulative - prior_value
            if interval_value < -1e-6:
                # Do not turn an inconsistent cumulative series into negative rain/radiation.
                previous_accum[grib_code] = (step, cumulative)
                continue
            interval_value = max(0.0, interval_value)
            previous_accum[grib_code] = (step, cumulative)
            output.append({
                "variable_code": gaia_code,
                "value": round(interval_value * multiplier / divisor, 6),
                "unit": unit, "issued_at": issued_at.isoformat(),
                "valid_from": (issued_at + timedelta(hours=prior_step)).isoformat(),
                "valid_to": valid_at.isoformat(),
                "lead_hours": step,
                "forecast_method": "ECMWF IFS deterministic forecast",
                "metadata": {
                    **meta_base, "grib_parameter": grib_code,
                    "accumulation_semantics": "difference_of_forecast_cycle_cumulative",
                    "cumulative_step_hours": step,\n                    "grib_step_range": fields.get(grib_code, {}).get("step_range"),
                },
            })
    return output


def _download_and_sample(locations: list[dict[str, Any]]) -> tuple[datetime, dict[str, list[dict[str, Any]]]]:
    try:
        from ecmwf.opendata import Client
        from eccodes import (
            codes_grib_new_from_file, codes_get, codes_grib_find_nearest, codes_release
        )
    except ImportError as exc:
        raise RuntimeError("Install ecmwf-opendata and eccodes before running the forecast worker") from exc

    client = Client(
        source="ecmwf", model="ifs", resol="0p25",
        maximum_retries=3, retry_after=15,
    )
    with tempfile.TemporaryDirectory(prefix="gaia-ecmwf-") as temp_dir:
        grib_path = os.path.join(temp_dir, "ifs-oper.grib2")
        result = client.retrieve(
            stream="oper", type="fc", step=list(STEPS),
            param=list(PARAMETERS), target=grib_path,
        )
        if not os.path.isfile(grib_path) or os.path.getsize(grib_path) == 0:
            raise RuntimeError("ECMWF returned an empty GRIB2 file")
        if os.path.getsize(grib_path) > 750 * 1024 * 1024:
            raise RuntimeError("ECMWF GRIB2 bundle exceeds the 750 MB safety limit")

        sampled: dict[str, dict[int, dict[str, dict[str, Any]]]] = {
            str(item["climate_id"]): {} for item in locations
        }
        issued_at: datetime | None = None
        with open(grib_path, "rb") as stream:
            while True:
                gid = codes_grib_new_from_file(stream)
                if gid is None:
                    break
                try:
                    parameter = str(codes_get(gid, "shortName")).lower()
                    if parameter not in PARAMETERS:
                        continue
                    end_step = int(codes_get(gid, "endStep"))
                    if end_step not in STEPS:
                        continue
                    if issued_at is None:
                        issued_at = _utc_from_grib(
                            codes_get(gid, "dataDate"), codes_get(gid, "dataTime")
                        )
                    start_step = int(codes_get(gid, "startStep"))
                    step_range = str(codes_get(gid, "stepRange"))
                    for location in locations:
                        nearest = codes_grib_find_nearest(
                            gid, float(location["latitude"]), float(location["longitude"])
                        )[0]
                        value = _finite(nearest.value)
                        if value is None:
                            continue
                        location_id = str(location["climate_id"])
                        sampled[location_id].setdefault(end_step, {})[parameter] = {
                            "value": value,
                            "start_step": start_step,
                            "step_range": step_range,
                            "grid_lat": float(nearest.lat),
                            "grid_lon": float(nearest.lon),
                            "distance_km": float(nearest.distance),
                        }
                finally:
                    codes_release(gid)

        if issued_at is None:
            raise RuntimeError("ECMWF GRIB2 contained no supported forecast fields")
        normalized: dict[str, list[dict[str, Any]]] = {}
        for location in locations:
            location_id = str(location["climate_id"])
            raw = sampled.get(location_id, {})
            enriched_location = dict(location)
            # Preserve the sampled grid provenance for each field using the nearest
            # point from the first available field; individual message metadata is
            # also retained below in the raw values.
            first = next((v for fields in raw.values() for v in fields.values()), {})
            enriched_location["_grid_lat"] = first.get("grid_lat")
            enriched_location["_grid_lon"] = first.get("grid_lon")
            enriched_location["_grid_distance_km"] = first.get("distance_km")
            rows = _normalize_location(raw, enriched_location, issued_at)
            # Bind spatial provenance to the exact forecast lead and parameter.
            for row in rows:
                step_fields = raw.get(int(row["lead_hours"]), {})
                code = row["metadata"].get("grib_parameter")
                if code:
                    field = step_fields.get(code)
                elif row["variable_code"] == "WS10M":
                    field = step_fields.get("10u")
                else:
                    field = None
                if field:
                    row["metadata"].update({
                        "gridpoint_latitude": field["grid_lat"],
                        "gridpoint_longitude": field["grid_lon"],
                        "grid_distance_km": field["distance_km"],
                    })
            normalized[location_id] = rows
        return issued_at, normalized


def _rpc(url: str, key: str, function: str, payload: dict[str, Any]) -> Any:
    import requests
    response = requests.post(
        f"{url.rstrip('/')}/rest/v1/rpc/{function}",
        headers={"apikey": key, "Authorization": f"Bearer {key}",
                 "Content-Type": "application/json"},
        json=payload, timeout=90,
    )
    if response.status_code >= 400:
        raise RuntimeError(f"Supabase RPC {function} failed: HTTP {response.status_code}")
    return response.json()


def run_ingestion() -> dict[str, Any]:
    url = os.environ.get("SUPABASE_URL", "")
    key = os.environ.get("SUPABASE_SERVICE_KEY", "")
    if not url or not key:
        raise RuntimeError("SUPABASE_URL and SUPABASE_SERVICE_KEY are required")
    listed = _rpc(url, key, "gaia_climate_list_locations", {})
    locations = listed.get("locations") if isinstance(listed, dict) else None
    if not isinstance(locations, list) or not locations:
        raise RuntimeError("No production climate locations are registered; refusing to fabricate a forecast location")
    if len(locations) > MAX_LOCATIONS:
        raise RuntimeError(f"Refusing to process {len(locations)} locations; limit is {MAX_LOCATIONS}")

    issued_at, batches = _download_and_sample(locations)
    summary = {"ok": True, "source": "ECMWF IFS Open Data",
               "issued_at": issued_at.isoformat(), "locations": 0,
               "records_upserted": 0, "results": []}
    for location in locations:
        climate_id = str(location["climate_id"])
        records = batches.get(climate_id, [])
        if not records:
            summary["results"].append({"climate_id": climate_id, "status": "no_supported_fields"})
            continue
        result = _rpc(url, key, "gaia_climate_ingest_forecast_batch", {
            "p_climate_id": climate_id,
            "p_forecasts": records,
            "p_source_version": f"IFS-{issued_at.strftime('%Y%m%dT%H%MZ')}",
            "p_resolution": "0p25",
        })
        if not isinstance(result, dict) or result.get("ok") is not True:
            raise RuntimeError(f"Forecast batch rejected for climate_id {climate_id}")
        summary["locations"] += 1
        summary["records_upserted"] += int(result.get("records_upserted", 0))
        summary["results"].append({"climate_id": climate_id, **result})
    if summary["locations"] == 0 or summary["records_upserted"] == 0:
        raise RuntimeError("ECMWF run completed without persisting any forecast records")
    return summary


if __name__ == "__main__":
    try:
        print(json.dumps(run_ingestion(), indent=2))
    except Exception as exc:
        print(f"ECMWF forecast ingestion failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
