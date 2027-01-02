import unittest

from app.routers.eudr import _eudr_compliance_status, _sentinel_bounds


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


if __name__ == "__main__":
    unittest.main()
