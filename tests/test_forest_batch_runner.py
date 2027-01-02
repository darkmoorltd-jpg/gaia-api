import unittest
from unittest.mock import AsyncMock

from app.workers.run_forest_alert_batch import run_batch
from app.workers.forest_alert_worker import PermanentJobError


class ForestBatchRunnerTests(unittest.IsolatedAsyncioTestCase):
    async def test_empty_queue_exits_without_processing(self):
        worker = type("Worker", (), {})()
        worker.claim = AsyncMock(return_value=[])
        worker.process = AsyncMock()
        totals = await run_batch(worker)
        self.assertEqual(totals, {"claimed": 0, "succeeded": 0, "failed": 0, "deferred": 0})
        worker.process.assert_not_awaited()

    async def test_non_forest_jobs_are_deferred_not_reported_as_success(self):
        worker = type("Worker", (), {})()
        worker.claim = AsyncMock(return_value=[{"id": "satellite", "engine": "satellite"}])
        worker.process = AsyncMock()
        worker.defer = AsyncMock()
        totals = await run_batch(worker)
        self.assertEqual(totals["deferred"], 1)
        self.assertEqual(totals["succeeded"], 0)
        worker.process.assert_not_awaited()
        worker.defer.assert_awaited_once()

    async def test_successful_batch_processes_each_claimed_job(self):
        worker = type("Worker", (), {})()
        worker.claim = AsyncMock(return_value=[{"id": "a", "engine": "forest"}, {"id": "b", "engine": "forest"}])
        worker.process = AsyncMock()
        worker.fail = AsyncMock()
        totals = await run_batch(worker)
        self.assertEqual(totals["claimed"], 2)
        self.assertEqual(totals["succeeded"], 2)
        self.assertEqual(totals["failed"], 0)
        worker.process.assert_awaited()

    async def test_permanent_error_is_recorded_and_batch_continues(self):
        worker = type("Worker", (), {})()
        worker.claim = AsyncMock(return_value=[{"id": "bad", "engine": "forest"}, {"id": "good", "engine": "forest"}])
        worker.process = AsyncMock(side_effect=[PermanentJobError("bad geometry"), None])
        worker.fail = AsyncMock()
        totals = await run_batch(worker)
        self.assertEqual(totals["failed"], 1)
        self.assertEqual(totals["succeeded"], 1)
        worker.fail.assert_awaited_once_with(
            {"id": "bad", "engine": "forest"}, "permanent_input_error", "bad geometry", permanent=True
        )

    async def test_retryable_error_is_recorded_and_batch_continues(self):
        worker = type("Worker", (), {})()
        worker.claim = AsyncMock(return_value=[{"id": "retry", "engine": "forest"}, {"id": "good", "engine": "forest"}])
        worker.process = AsyncMock(side_effect=[RuntimeError("provider timeout"), None])
        worker.fail = AsyncMock()
        totals = await run_batch(worker)
        self.assertEqual(totals["failed"], 1)
        self.assertEqual(totals["succeeded"], 1)
        worker.fail.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
