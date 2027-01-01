import unittest
from datetime import datetime, timezone
from scripts.ingest_ecmwf_forecasts import _normalize_location, _utc_from_grib

class ECMWFForecastNormalizationTests(unittest.TestCase):
    def setUp(self):
        self.issued = datetime(2027, 1, 1, 0, tzinfo=timezone.utc)
        self.location = {
            "climate_id": "CID-TEST", "latitude": 6.5, "longitude": 3.4,
            "_grid_lat": 6.5, "_grid_lon": 3.5, "_grid_distance_km": 11.1,
        }

    def test_grib_issue_timestamp_is_utc(self):
        self.assertEqual(_utc_from_grib(20270101, 1200), datetime(2027, 1, 1, 12, tzinfo=timezone.utc))

    def test_normalizes_temperature_and_humidity(self):
        raw = {24: {"2t": {"value": 300.0}, "2d": {"value": 294.0}}}
        rows = _normalize_location(raw, self.location, self.issued)
        by_code = {row["variable_code"]: row for row in rows}
        self.assertAlmostEqual(by_code["T2M"]["value"], 26.85)
        self.assertEqual(by_code["T2M"]["unit"], "°C")
        self.assertGreater(by_code["RH2M"]["value"], 65.0)\n        self.assertLess(by_code["RH2M"]["value"], 75.0)

    def test_derives_wind_speed_from_u_and_v_components(self):
        raw = {24: {"10u": {"value": 3.0}, "10v": {"value": 4.0}}}
        rows = _normalize_location(raw, self.location, self.issued)
        self.assertEqual(rows[0]["variable_code"], "WS10M")
        self.assertEqual(rows[0]["value"], 5.0)

    def test_accumulated_rain_and_solar_are_differenced_into_intervals(self):
        raw = {
            24: {"tp": {"value": 0.001}, "ssrd": {"value": 3600000.0}},
            48: {"tp": {"value": 0.0025}, "ssrd": {"value": 7200000.0}},
        }
        rows = _normalize_location(raw, self.location, self.issued)
        rain = [r for r in rows if r["variable_code"] == "TP"]
        solar = [r for r in rows if r["variable_code"] == "SSRD"]
        self.assertEqual([r["value"] for r in rain], [1.0, 1.5])
        self.assertEqual([r["value"] for r in solar], [1.0, 1.0])
        self.assertEqual(rain[1]["valid_from"], "2027-01-02T00:00:00+00:00")
        self.assertEqual(rain[1]["valid_to"], "2027-01-03T00:00:00+00:00")

    def test_negative_cumulative_reset_is_not_published_as_negative_rain(self):
        raw = {
            24: {"tp": {"value": 0.004}},
            48: {"tp": {"value": 0.001}},
        }
        rows = _normalize_location(raw, self.location, self.issued)
        self.assertEqual([r["value"] for r in rows if r["variable_code"] == "TP"], [4.0])

    def test_lead_specific_grid_provenance_can_be_carried(self):
        raw = {24: {"2t": {"value": 290.0}}}
        rows = _normalize_location(raw, self.location, self.issued)
        self.assertEqual(rows[0]["lead_hours"], 24)
        self.assertEqual(rows[0]["metadata"]["gridpoint_longitude"], 3.5)

if __name__ == "__main__":
    unittest.main()
