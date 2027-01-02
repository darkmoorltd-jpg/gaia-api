import unittest

from app.workers.forest_alert_worker import (
    build_gfw_sql,
    canonical_sha256,
    normalize_gfw_alert,
)


class ForestAlertWorkerPureTests(unittest.TestCase):
    def test_gfw_query_uses_bounded_iso_dates_and_limit(self):
        sql = build_gfw_sql("2026-01-01", "2026-12-31", 500)
        self.assertIn("umd_glad_landsat_alerts__date >= '2026-01-01'", sql)
        self.assertIn("umd_glad_landsat_alerts__date <= '2026-12-31'", sql)
        self.assertTrue(sql.endswith("LIMIT 500"))

    def test_gfw_query_rejects_invalid_dates_and_oversized_limits(self):
        with self.assertRaises(ValueError):
            build_gfw_sql("2026-01-01'; DROP TABLE farms;--", "2026-12-31")
        with self.assertRaises(ValueError):
            build_gfw_sql("2026-01-01", "2026-12-31", 10001)

    def test_alert_normalization_preserves_valid_glad_evidence(self):
        source = {
            "latitude": 8.9,
            "longitude": 7.1,
            "area__ha": 0.4,
            "umd_glad_landsat_alerts__date": "2026-03-01",
            "umd_glad_landsat_alerts__confidence": "high",
            "umd_glad_dist_alerts__intensity": 55,
        }
        alert = normalize_gfw_alert(source)
        self.assertEqual(alert["confidence"], "high")
        self.assertEqual(alert["alert_date"], "2026-03-01")
        self.assertEqual(alert["latitude"], 8.9)
        self.assertEqual(alert["area_ha"], 0.4)
        self.assertEqual(len(alert["fingerprint"]), 64)

    def test_malformed_rows_are_retained_as_unknown_evidence_not_dropped(self):
        alert = normalize_gfw_alert({
            "latitude": "not-a-number",
            "longitude": 7.1,
            "umd_glad_landsat_alerts__date": "bad-date",
            "umd_glad_landsat_alerts__confidence": "unrecognised",
        })
        self.assertIsNone(alert["latitude"])
        self.assertIsNone(alert["alert_date"])
        self.assertEqual(alert["confidence"], "unknown")
        self.assertEqual(len(alert["fingerprint"]), 64)

    def test_fingerprints_are_deterministic(self):
        value = {"b": 2, "a": 1}
        self.assertEqual(canonical_sha256(value), canonical_sha256({"a": 1, "b": 2}))


if __name__ == "__main__":
    unittest.main()
