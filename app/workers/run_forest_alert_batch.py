"""Run one bounded batch of queued forest jobs for scheduled CI workers.

This entry point is intentionally finite: GitHub Actions should claim at most one
batch, process it, release/fail every claimed job, and exit rather than leaving
a hosted runner polling forever.
"""
from __future__ import annotations

import asyncio
import logging
import os
import sys
from typing import Any

from app.workers.forest_alert_worker import ForestAlertWorker, PermanentJobError

log = logging.getLogger("gaia.earth.forest_batch")


async def run_batch(worker: Any) -> dict[str, int]:
    jobs = await worker.claim()
    log.info(
        "Claimed %d Earth Intelligence jobs for bounded processing: %s",
        len(jobs),
        [{"id": str(job.get("id")), "engine": str(job.get("engine") or "unknown")} for job in jobs],
    )
    totals = {"claimed": len(jobs), "succeeded": 0, "failed": 0, "deferred": 0}

    for job in jobs:
        if str(job.get("engine") or "") != "forest":
            await worker.defer(
                job,
                "worker_engine_not_supported",
                f"Forest worker cannot process engine '{job.get('engine') or 'unknown'}'.",
            )
            totals["deferred"] += 1
            continue
        try:
            await worker.process(job)
            totals["succeeded"] += 1
        except PermanentJobError as exc:
            await worker.fail(job, "permanent_input_error", str(exc), permanent=True)
            totals["failed"] += 1
        except Exception as exc:  # provider/database failures use bounded retry policy
            log.exception("Forest batch job failed: %s", job.get("id"))
            await worker.fail(job, "forest_provider_or_storage_error", str(exc))
            totals["failed"] += 1

    return totals


async def main() -> int:
    required = ("SUPABASE_URL", "SUPABASE_SERVICE_KEY", "GFW_API_KEY")
    missing = [name for name in required if not os.getenv(name, "").strip()]
    if missing:
        log.error("Missing required GitHub Actions secrets/environment: %s", ", ".join(missing))
        return 2

    worker = ForestAlertWorker()
    try:
        totals = await run_batch(worker)
        log.info(
            "Forest batch finished: claimed=%d succeeded=%d failed=%d deferred=%d",
            totals["claimed"], totals["succeeded"], totals["failed"], totals["deferred"],
        )
        # A job failure is visible as a failed Actions run; retries remain in the
        # durable Supabase queue according to the worker's existing backoff logic.
        return 1 if totals["failed"] else 0
    finally:
        await worker.close()


if __name__ == "__main__":
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
    sys.exit(asyncio.run(main()))
