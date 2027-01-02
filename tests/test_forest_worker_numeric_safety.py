import unittest

from app.workers.forest_alert_worker import normalize_gfw_alert


class ForestWorkerNumericSafetyTests(unittest.TestCase):
    def test_non_finite_alert_area_is_not_persisted(self):
        alert = normalize_gfw_alert({
            "latitude": 8.9,
            "longitude": 7.1,
            "area__ha": "inf",
            "umd_glad_landsat_alerts__date": "2026-03-01",
            "umd_glad_landsat_alerts__confidence": "high",
        })
        self.assertIsNone(alert["area_ha"])


if __name__ == "__main__":
    unittest.main()
