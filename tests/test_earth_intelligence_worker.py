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


    def test_glad_adapter_extracts_disturbance_alerts_and_confidence(self):
        class GladClient:
            async def get(self, *args, **kwargs):
                class MetadataResponse:
                    status_code = 200
                    def json(self):
                        return {"data": {"versions": ["v20261220", "v20261227"]}}
                return MetadataResponse()

            async def post(self, *args, **kwargs):
                self.request = (args, kwargs)
                class Response:
                    status_code = 200
                    def json(self):
                        return {
                            "status": "success",
                            "data": [
                                {"longitude": 3.01, "latitude": 6.01, "area__ha": 0.09,
                                 "umd_glad_landsat_alerts__date": "2026-12-20",
                                 "umd_glad_landsat_alerts__confidence": "high",
                                 "umd_glad_dist_alerts__intensity": 65},
                                {"longitude": 3.02, "latitude": 6.02, "area__ha": 0.09,
                                 "umd_glad_landsat_alerts__date": "2026-12-21",
                                 "umd_glad_landsat_alerts__confidence": "nominal",
                                 "umd_glad_dist_alerts__intensity": 52},
                            ],
                        }
                return Response()

        async def run():
            client = GladClient()
            with patch.object(worker, "GLOBAL_FOREST_WATCH_API_KEY", "test-api-key"):
                result = await worker._run_glad_disturbance(
                    client, self.polygon, worker.datetime(2026, 1, 1, tzinfo=worker.timezone.utc)
                )
            self.assertEqual(result["dataset_version"], "v20261227")
            self.assertEqual(result["alert_count_returned"], 2)
            self.assertAlmostEqual(result["alert_area_ha_returned"], 0.18)
            self.assertEqual(result["confidence_counts"]["high"], 1)
            self.assertEqual(result["confidence_counts"]["nominal"], 1)
            self.assertFalse(result["truncated_at_limit"])
            self.assertIn("/v20261227/query/json", client.request[0][0])

        asyncio.run(run())

    def test_forest_alert_fingerprint_is_stable_across_mutable_attributes(self):
        first = {
            "umd_glad_landsat_alerts__date": "2026-12-20",
            "latitude": 6.012345, "longitude": 3.012345,
            "area__ha": 0.09, "umd_glad_landsat_alerts__confidence": "high",
        }
        second = {**first, "area__ha": 0.11, "umd_glad_landsat_alerts__confidence": "nominal"}
        self.assertEqual(worker._forest_alert_fingerprint(first), worker._forest_alert_fingerprint(second))

    def test_forest_alert_fingerprint_rejects_missing_coordinates(self):
        with self.assertRaises(worker.PermanentJobError) as caught:
            worker._forest_alert_fingerprint({"umd_glad_landsat_alerts__date": "2026-12-20"})
        self.assertEqual(caught.exception.code, "glad_alert_identity_missing")

    def test_forest_engine_compares_ndvi_windows_and_marks_signal_limit(self):
        async def glad(*args, **kwargs):
            return {
                "dataset": "umd_glad_dist_alerts", "dataset_version": "latest",
                "alert_count_returned": 3, "alert_area_ha_returned": 0.27,
                "confidence_counts": {"high": 2, "nominal": 1, "low": 0, "unknown": 0},
                "truncated_at_limit": False, "alerts": [],
                "source_note": "disturbance only",
            }

        ndvi_call_count = {"value": 0}

        async def ndvi(_client, _geometry, start, end):
            ndvi_call_count["value"] += 1
            is_recent = ndvi_call_count["value"] == 1
            return {
                "mean_ndvi": 0.61 if is_recent else 0.72,
                "valid_pixel_percentage": 82.0,
                "interval_count": 6,
                "date_from": start.date().isoformat(),
                "date_to": end.date().isoformat(),
                "intervals": [],
            }

        async def run():
            with (
                patch.object(worker, "GLOBAL_FOREST_WATCH_API_KEY", "test-api-key"),
                patch.object(worker, "_run_glad_disturbance", new=AsyncMock(side_effect=glad)),
                patch.object(worker, "_run_sentinel_ndvi_period", new=AsyncMock(side_effect=ndvi)),
            ):
                result, evidence = await worker._run_forest(
                    FakeClient(),
                    {"request_payload": {"days_back": 365}},
                    self.polygon,
                )
            self.assertEqual(result["payload"]["engine"], "forest")
            self.assertEqual(result["payload"]["sentinel2_ndvi"]["mean_ndvi_change"], -0.11)
            self.assertEqual(result["quality_status"], "valid")
            self.assertEqual(len(evidence), 2)
            self.assertIn("not a validated tree-cover-loss", result["payload"]["sentinel2_ndvi"]["interpretation"])

        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()
