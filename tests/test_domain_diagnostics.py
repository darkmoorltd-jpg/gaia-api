import unittest
from fastapi import HTTPException
from app.routers.domain_diagnostics import _validate_payload, _user_id

class DomainDiagnosticsTests(unittest.TestCase):
    def test_veterinary_payload_normalizes_symptoms(self):
        result = _validate_payload({"species":"cattle","symptoms":"fever, nasal discharge","duration":"2 days"}, "veterinary")
        self.assertEqual(result["symptoms"], ["fever", "nasal discharge"])
        self.assertEqual(result["species_scientific_name"], "cattle")

    def test_aquaculture_payload_keeps_water_measurements(self):
        measurements = {"temp_c":{"value":28.5,"unit":"°C"}}
        result = _validate_payload({"species":"Nile tilapia","symptoms":["lethargy"],"water_measurements":measurements}, "aquaculture")
        self.assertEqual(result["water_measurements"], measurements)
        self.assertEqual(result["life_stage"], "")

    def test_missing_species_rejected(self):
        with self.assertRaises(HTTPException) as ctx:
            _validate_payload({"symptoms":["fever"]}, "veterinary")
        self.assertEqual(ctx.exception.status_code, 422)

    def test_missing_symptoms_and_complaint_rejected(self):
        with self.assertRaises(HTTPException) as ctx:
            _validate_payload({"species":"goat"}, "veterinary")
        self.assertEqual(ctx.exception.status_code, 422)

    def test_missing_bearer_token_rejected(self):
        with self.assertRaises(HTTPException) as ctx:
            _user_id(None)
        self.assertEqual(ctx.exception.status_code, 401)

if __name__ == "__main__":
    unittest.main()
