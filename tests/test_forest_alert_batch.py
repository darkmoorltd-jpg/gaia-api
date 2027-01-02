import unittest
from unittest.mock import AsyncMock

from app.workers.forest_alert_batch import run_batch


class ForestAlertBatchTests(unittest.IsolatedAsyncioTestCase):
    async def test_empty_queue_exits_without_processing(self):
        worker = AsyncMock()
        worker.claim.return_value = []
        totals = await run_batch(worker)
        self.assertEqual(totals, {"claimed": 0, "succeeded": 0, "failed": 0, "deferred": 0})
        worker.process.assert_not_awaited()

    async def test_unsupported_engine_is_deferred_not_processed(self):
        worker = AsyncMock()
        worker.claim.return_value = [{"id": "job-1", "engine": "satellite"}]
        totals = await run_batch(worker)
        self.assertEqual(totals["deferred"], 1)
        worker.defer.assert_awaited_once()
        worker.process.assert_not_awaited()

    async def test_forest_job_is_processed(self):
        worker = AsyncMock()
        worker.claim.return_value = [{"id": "job-2", "engine": "forest"}]
        totals = await run_batch(worker)
        self.assertEqual(totals["succeeded"], 1)
        worker.process.assert_awaited_once_with({"id": "job-2", "engine": "forest"})

    async def test_permanent_input_error_is_failed_permanently(self):
        from app.workers.forest_alert_worker import PermanentJobError

        worker = AsyncMock()
        job = {"id": "job-3", "engine": "forest"}
        worker.claim.return_value = [job]
        worker.process.side_effect = PermanentJobError("invalid geometry")
        totals = await run_batch(worker)
        self.assertEqual(totals["failed"], 1)
        worker.fail.assert_awaited_once_with(job, "permanent_input_error", "invalid geometry", permanent=True)

    async def test_provider_error_uses_retry_path(self):
        worker = AsyncMock()
        job = {"id": "job-4", "engine": "forest"}
        worker.claim.return_value = [job]
        worker.process.side_effect = RuntimeError("provider unavailable")
        totals = await run_batch(worker)
        self.assertEqual(totals["failed"], 1)
        worker.fail.assert_awaited_once_with(job, "forest_provider_or_storage_error", "provider unavailable")


if __name__ == "__main__":
    unittest.main()
