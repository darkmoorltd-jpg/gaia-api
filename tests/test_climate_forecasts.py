import unittest
from datetime import datetime, timezone, timedelta
from fastapi import HTTPException
from app.routers.climate_forecasts import _period, _variables, VARIABLES

class ClimateForecastValidationTests(unittest.TestCase):
    def test_forecast_variable_families(self):
        self.assertEqual({v["category"] for v in VARIABLES.values()},
                         {"temperature", "rainfall", "humidity", "wind", "solar_radiation"})

    def test_default_variables(self):
        self.assertEqual(set(_variables(None)), set(VARIABLES))

    def test_variable_normalization_and_deduplication(self):
        self.assertEqual(_variables(" t2m,tp,T2M "), ["T2M", "TP"])

    def test_unknown_variable_rejected(self):
        with self.assertRaises(HTTPException):
            _variables("T2M,NOT_REAL")

    def test_timezone_is_required(self):
        now = datetime.now(timezone.utc)
        with self.assertRaises(HTTPException):
            _period(now.replace(tzinfo=None), now.replace(tzinfo=None), now)

    def test_reversed_period_rejected(self):
        now = datetime.now(timezone.utc)
        with self.assertRaises(HTTPException):
            _period(now + timedelta(hours=2), now, now)

    def test_horizon_over_10_days_rejected(self):
        now = datetime.now(timezone.utc)
        with self.assertRaises(HTTPException):
            _period(now, now + timedelta(days=11), now)

    def test_old_start_rejected(self):
        now = datetime.now(timezone.utc)
        with self.assertRaises(HTTPException):
            _period(now - timedelta(days=3), now, now)

if __name__ == "__main__":
    unittest.main()
