"""Background processor for GAIA's GLAD forest-disturbance evidence jobs.

This worker writes only source observations and evidence. It does not label an
alert as confirmed deforestation; the client presents GLAD records as screening
evidence and applies explicit completeness/confidence gates.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import math
import os
import signal
from datetime import date, datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

import httpx

from app.services.earth_geometry import validate_polygon_geometry

log = logging.getLogger("gaia.earth.forest_worker")
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))

DATASET = "umd_glad_dist_alerts"
GFW_BASE = "https://data-api.globalforestwatch.org"
QUERY_LIMIT = 10_000
SAMPLE_LIMIT = 500


class PermanentJobError(RuntimeError):
    """A job error that will not improve by retrying the same payload."""


def canonical_sha256(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def build_gfw_sql(start_date: str, end_date: str, limit: int = QUERY_LIMIT) -> str:
    start = date.fromisoformat(start_date)
    end = date.fromisoformat(end_date)
    if start > end:
        raise ValueError("query start date must not exceed query end date")
    if limit < 1 or limit > QUERY_LIMIT:
        raise ValueError("query limit is outside the supported range")
    return (
        "SELECT longitude, latitude, area__ha, "
        "umd_glad_landsat_alerts__date, "
        "umd_glad_landsat_alerts__confidence, "
        "umd_glad_dist_alerts__intensity "
        "FROM results "
        f"WHERE umd_glad_landsat_alerts__date >= '{start.isoformat()}' "
        f"AND umd_glad_landsat_alerts__date <= '{end.isoformat()}' "
        f"LIMIT {int(limit)}"
    )


def normalize_gfw_alert(row: dict[str, Any]) -> dict[str, Any]:
    """Normalize one source row without silently dropping malformed evidence."""
    try:
        latitude = float(row["latitude"])
        longitude = float(row["longitude"])
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            latitude = longitude = None
    except (KeyError, TypeError, ValueError):
        latitude = longitude = None

    raw_date = row.get("umd_glad_landsat_alerts__date")
    try:
        alert_date = date.fromisoformat(str(raw_date)[:10]).isoformat() if raw_date else None
    except ValueError:
        alert_date = None

    raw_confidence = str(row.get("umd_glad_landsat_alerts__confidence") or "unknown").lower()
    confidence = raw_confidence if raw_confidence in {"high", "nominal", "low"} else "unknown"
    raw_area = row.get("area__ha")
    try:
        area_ha = float(raw_area) if raw_area is not None else None
        if area_ha is not None and (area_ha < 0 or not math.isfinite(area_ha)):
            area_ha = None
    except (TypeError, ValueError):
        area_ha = None

    intensity = row.get("umd_glad_dist_alerts__intensity")
    fingerprint_input = {
        "latitude": round(latitude, 5) if latitude is not None else None,
        "longitude": round(longitude, 5) if longitude is not None else None,
        "alert_date": alert_date,
        "intensity": intensity,
        "source_row": row,
    }
    return {
        "fingerprint": canonical_sha256(fingerprint_input),
        "alert_date": alert_date,
        "latitude": latitude,
        "longitude": longitude,
        "area_ha": area_ha,
        "confidence": confidence,
        "intensity": None if intensity is None else str(intensity),
        "umd_glad_landsat_alerts__date": alert_date,
        "umd_glad_landsat_alerts__confidence": confidence,
        "umd_glad_dist_alerts__intensity": intensity,
        "area__ha": area_ha,
        "source_record": row,
    }


class ForestAlertWorker:
    def __init__(self) -> None:
        self.supabase_url = os.environ["SUPABASE_URL"].rstrip("/")
        self.service_key = os.environ["SUPABASE_SERVICE_KEY"]
        self.gfw_api_key = os.getenv("GFW_API_KEY", "").strip()
        self.worker_id = f"gaia-forest-{uuid4()}"
        self.poll_seconds = max(2, min(60, int(os.getenv("EARTH_INTELLIGENCE_POLL_SECONDS", "5"))))
        self.batch_size = max(1, min(5, int(os.getenv("EARTH_INTELLIGENCE_BATCH_SIZE", "3"))))
        self.client = httpx.AsyncClient(timeout=httpx.Timeout(120.0, connect=15.0))

    async def close(self) -> None:
        await self.client.aclose()

    def _supabase_headers(self, prefer: str | None = None) -> dict[str, str]:
        headers = {
            "apikey": self.service_key,
            "Authorization": f"Bearer {self.service_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if prefer:
            headers["Prefer"] = prefer
        return headers

    async def db(self, method: str, path: str, *, params: dict | None = None,
                 body: Any = None, prefer: str | None = None) -> Any:
        response = await self.client.request(
            method,
            f"{self.supabase_url}/rest/v1/{path}",
            params=params,
            json=body,
            headers=self._supabase_headers(prefer),
        )
        if response.status_code >= 400:
            detail = response.text[:700]
            raise RuntimeError(f"Supabase {method} {path} failed ({response.status_code}): {detail}")
        if not response.content:
            return None
        return response.json()

    async def claim(self) -> list[dict[str, Any]]:
        rows = await self.db(
            "POST",
            "rpc/claim_earth_intelligence_jobs",
            body={"p_worker_id": self.worker_id, "p_batch_size": self.batch_size},
        )
        return rows if isinstance(rows, list) else []

    async def defer(self, job: dict[str, Any], code: str, message: str, seconds: int = 1800) -> None:
        next_attempt = datetime.now(timezone.utc) + timedelta(seconds=seconds)
        await self.db(
            "PATCH",
            "earth_intelligence_jobs",
            params={"id": f"eq.{job['id']}", "locked_by": f"eq.{self.worker_id}", "status": "eq.running"},
            body={
                "status": "queued",
                "attempts": max(0, int(job.get("attempts") or 1) - 1),
                "available_at": next_attempt.isoformat(),
                "locked_at": None,
                "locked_by": None,
                "error_code": code,
                "error_message": message[:500],
                "updated_at": datetime.now(timezone.utc).isoformat(),
            },
            prefer="return=minimal",
        )

    async def fail(self, job: dict[str, Any], code: str, message: str, permanent: bool = False) -> None:
        attempts = int(job.get("attempts") or 1)
        maximum = int(job.get("max_attempts") or 4)
        final = permanent or attempts >= maximum
        backoff = min(900, 30 * (2 ** max(0, attempts - 1)))
        patch = {
            "status": "failed",
            "locked_at": None,
            "locked_by": None,
            "error_code": code[:100],
            "error_message": message[:500],
            "available_at": (datetime.now(timezone.utc) + timedelta(seconds=backoff)).isoformat(),
            "completed_at": datetime.now(timezone.utc).isoformat() if final else None,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        await self.db(
            "PATCH",
            "earth_intelligence_jobs",
            params={"id": f"eq.{job['id']}", "locked_by": f"eq.{self.worker_id}", "status": "eq.running"},
            body=patch,
            prefer="return=minimal",
        )

    async def succeed(self, job: dict[str, Any]) -> None:
        rows = await self.db(
            "PATCH",
            "earth_intelligence_jobs",
            params={"id": f"eq.{job['id']}", "locked_by": f"eq.{self.worker_id}", "status": "eq.running"},
            body={
                "status": "succeeded",
                "completed_at": datetime.now(timezone.utc).isoformat(),
                "locked_at": None,
                "locked_by": None,
                "error_code": None,
                "error_message": None,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            },
            prefer="return=representation",
        )
        if not rows:
            raise RuntimeError("Job lease was lost before completion could be committed.")

    async def get_geometry(self, job: dict[str, Any]) -> dict[str, Any]:
        farms = await self.db(
            "GET",
            "farms",
            params={"id": f"eq.{job['farm_id']}", "select": "id,user_id,boundary", "limit": "1"},
        )
        if not farms:
            raise PermanentJobError("Farm does not exist.")
        farm = farms[0]
        # A queued job is trusted only when its owner still matches the
        # canonical farm owner. This prevents a malformed/stale queue row
        # from reading another farmer's boundary through the service role.
        job_owner = str(job.get("owner_id") or "")
        farm_owner = str(farm.get("user_id") or "")
        if not job_owner or not farm_owner or job_owner != farm_owner:
            raise PermanentJobError("Job owner does not match the canonical farm owner.")
        geometry = farm.get("boundary")
        if job.get("plot_id"):
            plots = await self.db(
                "GET",
                "farm_plots",
                params={
                    "id": f"eq.{job['plot_id']}",
                    "farm_id": f"eq.{job['farm_id']}",
                    "select": "id,farm_id,farmer_id,polygon",
                    "limit": "1",
                },
            )
            if not plots:
                raise PermanentJobError("Plot does not belong to the requested farm.")
            plot = plots[0]
            plot_owner = str(plot.get("farmer_id") or "")
            if plot_owner and plot_owner != farm_owner:
                raise PermanentJobError("Plot owner does not match farm owner.")
            geometry = plot.get("polygon")
        if not isinstance(geometry, dict):
            raise PermanentJobError("A saved GeoJSON Polygon is required.")
        try:
            validate_polygon_geometry(geometry)
        except ValueError as exc:
            raise PermanentJobError(f"Farm geometry failed validation: {exc}") from exc
        return geometry

    async def gfw_dataset_version(self) -> str:
        response = await self.client.get(f"{GFW_BASE}/dataset/{DATASET}")
        if response.status_code >= 400:
            raise RuntimeError(f"GFW dataset metadata failed ({response.status_code}).")
        payload = response.json()
        versions = (payload.get("data") or {}).get("versions") or []
        return str(versions[-1]) if versions else "latest"

    async def query_gfw(self, geometry: dict[str, Any], start: str, end: str,
                        version: str) -> list[dict[str, Any]]:
        sql = build_gfw_sql(start, end)
        response = await self.client.post(
            f"{GFW_BASE}/dataset/{DATASET}/{version}/query/json",
            headers={"x-api-key": self.gfw_api_key, "Content-Type": "application/json"},
            json={"sql": sql, "geometry": geometry},
        )
        if response.status_code in {401, 403}:
            raise RuntimeError("GFW API key was rejected; check GFW_API_KEY.")
        if response.status_code == 429 or response.status_code >= 500:
            raise RuntimeError(f"GFW API temporarily unavailable ({response.status_code}).")
        if response.status_code >= 400:
            raise PermanentJobError(f"GFW query rejected ({response.status_code}): {response.text[:300]}")
        payload = response.json()
        if payload.get("status") != "success" or not isinstance(payload.get("data"), list):
            raise RuntimeError("GFW returned an unexpected dataset response.")
        return payload["data"]

    async def existing_snapshot(self, job_id: str) -> dict[str, Any] | None:
        rows = await self.db(
            "GET",
            "forest_observation_snapshots",
            params={"job_id": f"eq.{job_id}", "select": "id,dataset_version,query_start_date,query_end_date,truncated_at_limit", "limit": "1"},
        )
        return rows[0] if rows else None

    async def alerts_from_snapshot(self, snapshot_id: str) -> list[dict[str, Any]]:
        rows = await self.db(
            "GET",
            "forest_alert_observations",
            params={"snapshot_id": f"eq.{snapshot_id}", "select": "source_record", "limit": str(QUERY_LIMIT)},
        )
        alerts = []
        for item in rows or []:
            source = item.get("source_record") or {}
            normalized = normalize_gfw_alert(source)
            if normalized:
                alerts.append(normalized)
        return alerts

    async def write_snapshot(self, job: dict[str, Any], geometry: dict[str, Any],
                             version: str, start: str, end: str,
                             alerts: list[dict[str, Any]], truncated: bool) -> dict[str, Any]:
        existing = await self.existing_snapshot(str(job["id"]))
        if existing:
            return existing

        payload = {
            "p_job_id": str(job["id"]),
            "p_geometry_sha256": canonical_sha256(geometry),
            "p_dataset_version": version,
            "p_query_start_date": start,
            "p_query_end_date": end,
            "p_truncated": truncated,
            "p_alerts": alerts,
        }
        result = await self.db("POST", "rpc/record_forest_observation_snapshot", body=payload)
        if not isinstance(result, dict) or not result.get("snapshot_id"):
            raise RuntimeError("Forest snapshot RPC did not return a snapshot identifier.")
        snapshot = {"id": result["snapshot_id"], "dataset_version": version,
                    "query_start_date": start, "query_end_date": end,
                    "truncated_at_limit": truncated}
        return snapshot

    async def save_result_and_evidence(self, job: dict[str, Any], version: str,
                                       start: str, end: str, alerts: list[dict[str, Any]],
                                       truncated: bool, invalid_rows: int,
                                       snapshot: dict[str, Any]) -> None:
        counts = {
            "high": sum(1 for a in alerts if a["confidence"] == "high"),
            "nominal": sum(1 for a in alerts if a["confidence"] == "nominal"),
            "low": sum(1 for a in alerts if a["confidence"] == "low"),
            "unknown": sum(1 for a in alerts if a["confidence"] == "unknown"),
        }
        incomplete = truncated or invalid_rows > 0
        ui_alerts = [
            {key: alert.get(key) for key in (
                "latitude", "longitude", "area__ha",
                "umd_glad_landsat_alerts__date",
                "umd_glad_landsat_alerts__confidence",
                "umd_glad_dist_alerts__intensity",
            )}
            for alert in alerts
            if alert.get("latitude") is not None and alert.get("longitude") is not None
        ][:SAMPLE_LIMIT]
        glad = {
            "dataset": DATASET,
            "dataset_version": version,
            "alert_count_returned": len(alerts),
            "returned_alert_count": len(alerts),
            "confidence_counts": counts,
            "truncated_at_limit": truncated,
            "incomplete": incomplete,
            "query_start_date": start,
            "query_end_date": end,
            "snapshot_id": snapshot["id"],
            "alerts": ui_alerts,
            "invalid_source_rows": invalid_rows,
        }
        result_payload = {"glad_disturbance": glad}
        await self.db(
            "POST",
            "earth_intelligence_results",
            params={"on_conflict": "job_id"},
            body={
                "job_id": str(job["id"]),
                "engine": "forest",
                "schema_version": "1.0.0",
                "result_payload": result_payload,
                "confidence": None,
                "quality_status": "valid" if not incomplete else "insufficient_data",
            },
            prefer="resolution=merge-duplicates,return=minimal",
        )

        existing = await self.db(
            "GET",
            "earth_intelligence_evidence",
            params={
                "job_id": f"eq.{job['id']}",
                "evidence_type": "eq.glad_disturbance_query",
                "select": "id",
                "limit": "1",
            },
        )
        if not existing:
            evidence_metadata = {
                **glad,
                "source": "Global Forest Watch Data API",
                "sample_limit": SAMPLE_LIMIT,
                "snapshot_complete": not truncated,
            }
            await self.db(
                "POST",
                "earth_intelligence_evidence",
                body={
                    "job_id": str(job["id"]),
                    "evidence_type": "glad_disturbance_query",
                    "source_name": "Global Forest Watch Data API",
                    "source_record_id": version,
                    "acquisition_at": f"{end}T23:59:59Z",
                    "spatial_resolution_m": None,
                    "valid_pixel_percentage": None,
                    "source_version": version,
                    "content_sha256": canonical_sha256(result_payload),
                    "metadata": evidence_metadata,
                },
                prefer="return=minimal",
            )

    async def process(self, job: dict[str, Any]) -> None:
        engine = str(job.get("engine") or "")
        if engine != "forest":
            await self.defer(job, "worker_engine_not_supported", f"Forest worker cannot process engine '{engine}'.")
            return
        if not self.gfw_api_key:
            await self.defer(job, "gfw_api_key_not_configured", "Configure GFW_API_KEY to process GLAD forest alerts.")
            return

        geometry = await self.get_geometry(job)
        request_payload = job.get("request_payload") or {}
        try:
            days_back = int(request_payload.get("days_back", 365))
        except (TypeError, ValueError):
            days_back = 365
        days_back = max(30, min(730, days_back))
        end_date = date.today()
        start_date = end_date - timedelta(days=days_back)
        start, end = start_date.isoformat(), end_date.isoformat()

        snapshot = await self.existing_snapshot(str(job["id"]))
        version = str(snapshot.get("dataset_version")) if snapshot else await self.gfw_dataset_version()
        if snapshot:
            start = str(snapshot.get("query_start_date") or start)
            end = str(snapshot.get("query_end_date") or end)
        rows = await self.query_gfw(geometry, start, end, version)
        alerts = [normalize_gfw_alert(row) for row in rows]
        invalid_rows = sum(1 for alert in alerts if alert.get("latitude") is None or alert.get("longitude") is None or alert.get("alert_date") is None)
        truncated = len(rows) >= QUERY_LIMIT
        snapshot = await self.write_snapshot(job, geometry, version, start, end, alerts, truncated)
        truncated = bool(snapshot.get("truncated_at_limit")) or truncated
        await self.save_result_and_evidence(job, version, start, end, alerts, truncated, invalid_rows, snapshot)
        await self.succeed(job)
        log.info(
            "Completed forest evidence job %s: %s alerts, version=%s, incomplete=%s",
            job["id"], len(alerts), version, truncated,
        )

    async def run(self) -> None:
        log.info("GAIA forest worker started (%s)", self.worker_id)
        while True:
            try:
                jobs = await self.claim()
                if not jobs:
                    await asyncio.sleep(self.poll_seconds)
                    continue
                for job in jobs:
                    try:
                        await self.process(job)
                    except PermanentJobError as exc:
                        log.warning("Permanent forest job failure %s: %s", job.get("id"), exc)
                        await self.fail(job, "permanent_input_error", str(exc), permanent=True)
                    except Exception as exc:
                        log.exception("Forest job failed: %s", job.get("id"))
                        await self.fail(job, "forest_provider_or_storage_error", str(exc))
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("Forest worker polling cycle failed")
                await asyncio.sleep(self.poll_seconds)


async def main() -> None:
    worker = ForestAlertWorker()
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError:
            pass
    task = asyncio.create_task(worker.run())
    await stop.wait()
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    await worker.close()


if __name__ == "__main__":
    asyncio.run(main())
