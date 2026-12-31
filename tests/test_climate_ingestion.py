"""Unit tests for ClimateID NASA POWER ingestion guards."""
import os
import unittest
from datetime import date
from unittest.mock import patch

from fastapi import HTTPException
from pydantic import ValidationError

from app.routers.climate_ingestion import (
    NasaPowerIngestRequest,
    _authorize_ingestion,
    _validate_date_window,
)


class NasaPowerRequestValidationTests(unittest.TestCase):
    def test_accepts_valid_nigeria_point_and_past_window(self):
        request = NasaPowerIngestRequest(
            latitude=9.0765,
            longitude=8.6753,
            start_date=date(2025, 1, 1),
            end_date=date(2025, 12, 31),
        )
        self.assertEqual(request.country_code, "NG")

    def test_rejects_out_of_range_coordinates(self):
        with self.assertRaises(ValidationError):
            NasaPowerIngestRequest(
                latitude=91,
                longitude=8.0,
                start_date=date(2025, 1, 1),
                end_date=date(2025, 1, 2),
            )

    def test_rejects_reversed_dates(self):
        with self.assertRaises(HTTPException) as ctx:
            _validate_date_window(date(2025, 2, 1), date(2025, 1, 1), date(2026, 1, 1))
        self.assertEqual(ctx.exception.status_code, 422)

    def test_rejects_today_or_future_end_date(self):
        with self.assertRaises(HTTPException) as ctx:
            _validate_date_window(date(2025, 1, 1), date(2026, 1, 1), date(2026, 1, 1))
        self.assertEqual(ctx.exception.status_code, 422)

    def test_rejects_windows_longer_than_365_calendar_days(self):
        with self.assertRaises(HTTPException) as ctx:
            _validate_date_window(date(2024, 1, 1), date(2025, 1, 1), date(2026, 1, 1))
        self.assertEqual(ctx.exception.status_code, 422)

    def test_accepts_exactly_365_calendar_days(self):
        _validate_date_window(date(2025, 1, 1), date(2025, 12, 31), date(2026, 1, 1))

    def test_ingestion_auth_fails_closed_when_secret_missing(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(HTTPException) as ctx:
                _authorize_ingestion("anything")
        self.assertEqual(ctx.exception.status_code, 503)

    def test_ingestion_auth_rejects_wrong_secret(self):
        with patch.dict(os.environ, {"ENV_INTEL_INGESTION_KEY": "expected-secret"}):
            with self.assertRaises(HTTPException) as ctx:
                _authorize_ingestion("wrong-secret")
        self.assertEqual(ctx.exception.status_code, 401)

    def test_ingestion_auth_accepts_correct_secret(self):
        with patch.dict(os.environ, {"ENV_INTEL_INGESTION_KEY": "expected-secret"}):
            _authorize_ingestion("expected-secret")


if __name__ == "__main__":
    unittest.main()
