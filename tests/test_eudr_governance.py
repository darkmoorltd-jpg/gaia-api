import io
import os
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from pypdf import PdfReader

from app.routers.eudr import _eudr_compliance_status, _generate_pdf, _resolve_authenticated_user, _sentinel_bounds, process_eudr_forest_baseline


class EudrGovernanceTests(unittest.TestCase):
    def test_high_ndvi_cannot_create_compliant_verdict(self):
        self.assertEqual(_eudr_compliance_status(0.82, 0.80), "NOT_ASSESSED")

    def test_low_or_declining_ndvi_cannot_create_legal_noncompliance_verdict(self):
        self.assertEqual(_eudr_compliance_status(0.75, 0.20), "NOT_ASSESSED")

    def test_missing_satellite_observations_remain_not_assessed(self):
        self.assertEqual(_eudr_compliance_status(None, None), "NOT_ASSESSED")


    def test_sentinel_bounds_include_exact_farm_polygon_and_close_ring(self):
        polygon = [
            {"lat": 6.5, "lon": 3.3},
            {"lat": 6.5, "lon": 3.4},
            {"lat": 6.6, "lon": 3.4},
        ]
        bounds = _sentinel_bounds([3.3, 6.5, 3.4, 6.6], polygon)
        self.assertEqual(bounds["geometry"]["type"], "Polygon")
        ring = bounds["geometry"]["coordinates"][0]
        self.assertEqual(ring[0], ring[-1])
        self.assertEqual(ring[1], [3.4, 6.5])

    def test_sentinel_bounds_reject_invalid_farm_coordinates(self):
        polygon = [
            {"lat": 6.5, "lon": 3.3},
            {"lat": 91, "lon": 3.4},
            {"lat": 6.6, "lon": 3.4},
        ]
        with self.assertRaises(ValueError):
            _sentinel_bounds([3.3, 6.5, 3.4, 6.6], polygon)

    def test_sentinel_bounds_keep_bbox_for_gps_only_batches(self):
        bounds = _sentinel_bounds([3.3, 6.5, 3.4, 6.6])
        self.assertEqual(bounds["bbox"], [3.3, 6.5, 3.4, 6.6])
        self.assertNotIn("geometry", bounds)

    def test_sentinel_bounds_reject_zero_area_polygon(self):
        polygon = [
            {"lat": 6.5, "lon": 3.3},
            {"lat": 6.5, "lon": 3.4},
            {"lat": 6.5, "lon": 3.5},
        ]
        with self.assertRaisesRegex(ValueError, "canonical geometry validation"):
            _sentinel_bounds([3.3, 6.5, 3.5, 6.5], polygon)

    def test_sentinel_bounds_reject_boolean_coordinates(self):
        polygon = [
            {"lat": 6.5, "lon": 3.3},
            {"lat": True, "lon": 3.4},
            {"lat": 6.6, "lon": 3.4},
        ]
        with self.assertRaises(ValueError):
            _sentinel_bounds([3.3, 6.5, 3.4, 6.6], polygon)


    def test_pdf_includes_persisted_jrc_and_glad_evidence_page(self):
        batch = {
            "batch_code": "TEST-EUDR-001", "crop_name": "cocoa", "quantity_kg": 100,
            "quality_grade": "A", "harvest_date": "2026-11-01",
            "farm_polygon": [
                {"lat": 6.5, "lon": 3.3}, {"lat": 6.5, "lon": 3.4},
                {"lat": 6.6, "lon": 3.4}, {"lat": 6.5, "lon": 3.3},
            ],
            "farm_area_hectares": 1.0,
        }
        baseline = {
            "status": "screened", "dataset_version": "V4",
            "source_sha256_hex": "a" * 64, "geometry_sha256_hex": "b" * 64,
            "assessed_at": "2027-01-02T00:00:00Z",
            "result_payload": {
                "forest_pixel_count": 12, "non_forest_pixel_count": 8,
                "nodata_pixel_count": 0, "valid_pixel_coverage_pct": 100.0,
                "forest_area_ha_estimate": 0.6,
            },
        }
        snapshots = [{
            "dataset": "umd_glad_dist_alerts", "dataset_version": "v20261230",
            "query_start_date": "2026-01-01", "query_end_date": "2026-12-31",
            "is_complete": True, "truncated_at_limit": False, "alert_count": 4,
            "high_count": 1, "nominal_count": 2, "low_count": 1, "unknown_count": 0,
            "observed_at": "2027-01-02T00:00:00Z",
        }]
        with patch("app.routers.eudr._google_maps_static", return_value=None), \
             patch("app.routers.eudr._sentinel_image", return_value=None), \
             patch("app.routers.eudr._sentinel_ndvi", return_value=None):
            pdf = _generate_pdf(batch, {}, [], baseline, snapshots)
        reader = PdfReader(io.BytesIO(pdf))
        self.assertEqual(len(reader.pages), 3)
        page_text = reader.pages[2].extract_text()
        self.assertIn("JRC Global Forest Cover 2020", page_text)
        self.assertIn("GLAD post-cutoff disturbance observations", page_text)
        self.assertIn("not a compliance certificate", page_text.lower())

    def test_pdf_without_baseline_keeps_explicit_not_assessed_state(self):
        batch = {
            "batch_code": "TEST-EUDR-002", "crop_name": "cocoa", "quantity_kg": 100,
            "quality_grade": "A", "harvest_date": "2026-11-01",
            "farm_polygon": [
                {"lat": 6.5, "lon": 3.3}, {"lat": 6.5, "lon": 3.4},
                {"lat": 6.6, "lon": 3.4}, {"lat": 6.5, "lon": 3.3},
            ],
            "farm_area_hectares": 1.0,
        }
        with patch("app.routers.eudr._google_maps_static", return_value=None), \
             patch("app.routers.eudr._sentinel_image", return_value=None), \
             patch("app.routers.eudr._sentinel_ndvi", return_value=None):
            pdf = _generate_pdf(batch, {}, [], None, [])
        reader = PdfReader(io.BytesIO(pdf))
        self.assertEqual(len(reader.pages), 3)
        page_text = reader.pages[2].extract_text()
        self.assertIn("No JRC GFC2020 V4 parcel assessment", page_text)
        self.assertIn("NOT_ASSESSED", page_text)

    def test_baseline_processing_rejects_missing_or_invalid_supabase_session(self):
        with self.assertRaises(HTTPException) as missing:
            _resolve_authenticated_user(None)
        self.assertEqual(missing.exception.status_code, 401)
        with patch("app.routers.eudr.SUPABASE_URL", "https://example.supabase.co"), \
             patch("app.routers.eudr.SUPABASE_SERVICE_KEY", "test-service-key"), \
             patch("app.routers.eudr.requests.get") as get:
            get.return_value.status_code = 401
            get.return_value.json.return_value = {}
            with self.assertRaises(HTTPException) as invalid:
                _resolve_authenticated_user("Bearer expired-token")
        self.assertEqual(invalid.exception.status_code, 401)

    def test_baseline_processing_fails_closed_without_verified_jrc_tile_config(self):
        import asyncio
        with patch("app.routers.eudr._resolve_authenticated_user", return_value="owner-id"), patch.dict(
            os.environ,
            {
                "JRC_GFC2020_V4_RASTER_PATH": "",
                "JRC_GFC2020_V4_SOURCE_URI": "",
            },
        ):
            with self.assertRaises(HTTPException) as error:
                asyncio.run(process_eudr_forest_baseline("BATCH-001", "Bearer valid-token"))
        self.assertEqual(error.exception.status_code, 503)


if __name__ == "__main__":
    unittest.main()
