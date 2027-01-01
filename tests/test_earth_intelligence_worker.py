import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from app.workers import earth_intelligence_worker as worker


class FakeResponse:
    status_code = 200

    def json(self):
        return {
            "data": [{
                "interval": {"from": "2026-12-01T00:00:00Z", "to": "2026-12-05T23:59:59Z"},
                "outputs": {
                    "index": {"bands": {"B0": {"stats": {"mean": 0.63, "min": 0.21, "max": 0.89}}}},
                    "dataMask": {"bands": {"B0": {"stats": {"mean": 0.72}}}},
                },
            }]
        }


class FakeClient:
    async def post(self, *args, **kwargs):
        return FakeResponse()


class EarthWorkerTests(unittest.TestCase):
    def setUp(self):
        self.polygon = {
            "type": "Polygon",
            "coordinates": [[[3.0, 6.0], [3.01, 6.0], [3.01, 6.01], [3.0, 6.01], [3.0, 6.0]]],
        }

    def test_saved_polygon_structure_accepts_closed_wgs84_ring(self):
        worker._validate_polygon_structure(self.polygon)

    def test_saved_polygon_structure_rejects_unclosed_ring(self):
        invalid = {"type": "Polygon", "coordinates": [[[3, 6], [3.1, 6], [3.1, 6.1], [3, 6.1]]]}
        with self.assertRaises(worker.PermanentJobError) as caught:
            worker._validate_polygon_structure(invalid)
        self.assertEqual(caught.exception.code, "invalid_saved_geometry")

    def test_saved_polygon_structure_rejects_out_of_range_coordinate(self):
        invalid = {"type": "Polygon", "coordinates": [[[181, 6], [3, 6], [3, 6.1], [181, 6]]]}
        with self.assertRaises(worker.PermanentJobError):
            worker._validate_polygon_structure(invalid)

    def test_satellite_evalscript_includes_cloud_shadow_mask(self):
        script = worker._satellite_evalscript("NDVI")
        self.assertIn("[3, 8, 9, 10, 11]", script)
        self.assertIn("s.B08 - s.B04", script)

    def test_satellite_evalscript_rejects_unknown_index(self):
        with self.assertRaises(worker.PermanentJobError) as caught:
            worker._satellite_evalscript("NOT_AN_INDEX")
        self.assertEqual(caught.exception.code, "unsupported_index")

    def test_satellite_adapter_extracts_index_and_valid_pixel_coverage(self):
        async def run():
            with patch.object(worker, "_copernicus_token", new=AsyncMock(return_value="test-token")):
                result, evidence = await worker._run_satellite(
                    FakeClient(),
                    {"request_payload": {"index_type": "NDVI", "days_back": 30}},
                    self.polygon,
                )
            self.assertEqual(result["payload"]["mean_index"], 0.63)
            self.assertEqual(result["payload"]["valid_pixel_percentage"], 72.0)
            self.assertEqual(result["quality_status"], "valid")
            self.assertEqual(evidence["source_name"], "Copernicus Data Space Ecosystem - Sentinel-2 L2A")
            self.assertEqual(evidence["spatial_resolution_m"], 10)

        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()
