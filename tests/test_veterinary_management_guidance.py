import unittest
from unittest.mock import patch
from fastapi import HTTPException
from app.routers import veterinary_intelligence as vet


class ApprovedManagementGuidanceTests(unittest.IsolatedAsyncioTestCase):
    async def test_pending_disease_is_not_exposed(self):
        with patch.object(vet, "_claims", return_value={"sub": "u"}), patch.object(vet, "_get", return_value=[]) as get:
            with self.assertRaises(HTTPException) as raised:
                await vet.approved_management_guidance("rabies", authorization="Bearer token")
        self.assertEqual(raised.exception.status_code, 404)
        self.assertEqual(get.call_count, 1)

    async def test_only_approved_guidance_and_source_provenance_returned(self):
        disease={"disease_id":"d-1","disease_key":"rabies","canonical_name":"Rabies","zoonotic_status":"yes"}
        guidance={"guidance_id":"g-1","guidance_type":"public_health","title":"Exposure response",
                  "guidance":{"actions":["Seek urgent medical care"]},"applicable_species_taxon_id":None,
                  "jurisdiction_code":None,"source_id":"s-1","requires_veterinarian":True,"metadata":{}}
        source={"source_id":"s-1","source_name":"WOAH Rabies","publisher":"WOAH",
                "source_url":"https://www.woah.org/","citation":"Rabies page","source_version":None,
                "access_level":"open","license_name":None}
        with patch.object(vet, "_claims", return_value={"sub":"u"}), patch.object(vet, "_get", side_effect=[[disease],[guidance],[source]]) as get:
            result=await vet.approved_management_guidance("rabies",authorization="Bearer token")
        self.assertEqual(result["count"],1)
        self.assertEqual(result["items"][0]["source"],source)
        self.assertEqual(get.call_args_list[1].args[0],"gaia_vet_management_guidance")
        self.assertEqual(get.call_args_list[1].args[1]["review_status"],"eq.approved")

    async def test_invalid_key_rejected(self):
        with patch.object(vet, "_claims", return_value={"sub":"u"}):
            with self.assertRaises(HTTPException) as raised:
                await vet.approved_management_guidance("../rabies",authorization="Bearer token")
        self.assertEqual(raised.exception.status_code,422)


if __name__ == "__main__":
    unittest.main()
