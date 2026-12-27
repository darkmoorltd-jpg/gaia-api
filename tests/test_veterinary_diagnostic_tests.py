import unittest
from unittest.mock import patch

from fastapi import HTTPException
from app.routers import veterinary_intelligence as vet


class ApprovedDiagnosticTestsEndpointTests(unittest.IsolatedAsyncioTestCase):
    async def test_pending_disease_is_not_exposed(self):
        with patch.object(vet, "_claims", return_value={"sub": "user-1"}), \
             patch.object(vet, "_get", return_value=[]) as get:
            with self.assertRaises(HTTPException) as raised:
                await vet.approved_diagnostic_tests("rabies", authorization="Bearer token")
        self.assertEqual(raised.exception.status_code, 404)
        self.assertEqual(get.call_count, 1)

    async def test_only_approved_tests_are_requested_and_sources_attached(self):
        disease = {"disease_id": "d-1", "disease_key": "rabies", "canonical_name": "Rabies"}
        test = {
            "test_id": "t-1", "test_key": "rabies_dfa", "test_name": "DFA",
            "specimen_type": "CNS tissue", "method": "antigen detection",
            "interpretation": {}, "sensitivity": None, "specificity": None,
            "source_id": "s-1", "notes": None, "metadata": {},
        }
        source = {"source_id": "s-1", "source_name": "WOAH Terrestrial Manual",
                  "publisher": "WOAH", "source_url": "https://www.woah.org/",
                  "citation": "Chapter 3.1.19", "source_version": "2023",
                  "access_level": "open_full_text", "license_name": None}
        with patch.object(vet, "_claims", return_value={"sub": "user-1"}), \
             patch.object(vet, "_get", side_effect=[[disease], [test], [source]]) as get:
            result = await vet.approved_diagnostic_tests("rabies", authorization="Bearer token")
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["items"][0]["source"], source)
        self.assertFalse(result["items"][0]["performance_metrics_available"])
        self.assertEqual(get.call_args_list[1].args[0], "gaia_vet_diagnostic_tests")
        self.assertEqual(get.call_args_list[1].args[1]["review_status"], "eq.approved")

    async def test_invalid_disease_key_rejected(self):
        with patch.object(vet, "_claims", return_value={"sub": "user-1"}):
            with self.assertRaises(HTTPException) as raised:
                await vet.approved_diagnostic_tests("../rabies", authorization="Bearer token")
        self.assertEqual(raised.exception.status_code, 422)


if __name__ == "__main__":
    unittest.main()
