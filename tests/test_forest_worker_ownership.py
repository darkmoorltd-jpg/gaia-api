import unittest
from unittest.mock import AsyncMock

from app.workers.forest_alert_worker import ForestAlertWorker, PermanentJobError


VALID_POLYGON = {
    "type": "Polygon",
    "coordinates": [[[7.0, 9.0], [7.01, 9.0], [7.01, 9.01], [7.0, 9.01], [7.0, 9.0]]],
}


class ForestWorkerOwnershipTests(unittest.IsolatedAsyncioTestCase):
    def worker(self, farms, plots=None):
        worker = ForestAlertWorker.__new__(ForestAlertWorker)
        worker.db = AsyncMock()
        worker.db.side_effect = [
            farms,
            *([plots] if plots is not None else []),
        ]
        return worker

    async def test_rejects_job_when_owner_does_not_match_farm_owner(self):
        worker = self.worker([{"id": "farm-1", "user_id": "owner-a", "boundary": VALID_POLYGON}])
        with self.assertRaisesRegex(PermanentJobError, "owner does not match"):
            await worker.get_geometry({
                "farm_id": "farm-1", "owner_id": "owner-b", "plot_id": None
            })

    async def test_accepts_matching_farm_owner_and_valid_geometry(self):
        worker = self.worker([{"id": "farm-1", "user_id": "owner-a", "boundary": VALID_POLYGON}])
        geometry = await worker.get_geometry({
            "farm_id": "farm-1", "owner_id": "owner-a", "plot_id": None
        })
        self.assertEqual(geometry, VALID_POLYGON)

    async def test_rejects_plot_owned_by_different_farmer(self):
        worker = self.worker(
            [{"id": "farm-1", "user_id": "owner-a", "boundary": VALID_POLYGON}],
            [{"id": "plot-1", "farm_id": "farm-1", "farmer_id": "owner-b", "polygon": VALID_POLYGON}],
        )
        with self.assertRaisesRegex(PermanentJobError, "Plot owner"):
            await worker.get_geometry({
                "farm_id": "farm-1", "owner_id": "owner-a", "plot_id": "plot-1"
            })


if __name__ == "__main__":
    unittest.main()
