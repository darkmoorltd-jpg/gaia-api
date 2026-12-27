import unittest
from unittest.mock import patch, Mock
from fastapi import HTTPException
from app.routers import veterinary_intelligence as vet


class VeterinaryEvidenceCandidateReviewTests(unittest.IsolatedAsyncioTestCase):
    async def test_candidate_queue_requires_verified_reviewer(self):
        with patch.object(vet, "_claims", return_value={"sub":"user-1"}), \
             patch.object(vet, "_verified_reviewer", side_effect=HTTPException(403, "not verified")):
            with self.assertRaises(HTTPException) as raised:
                await vet.veterinary_evidence_candidates(authorization="Bearer token", disease_key=None)
        self.assertEqual(raised.exception.status_code, 403)

    async def test_candidate_queue_attaches_disease_and_source(self):
        candidate={"candidate_id":"c-1","disease_id":"d-1","source_id":"s-1","candidate_type":"clinical_sign","claim_text":"Exact claim"}
        disease={"disease_id":"d-1","canonical_name":"Rabies","disease_key":"rabies"}
        source={"source_id":"s-1","source_name":"WOAH","source_url":"https://www.woah.org"}
        with patch.object(vet, "_claims", return_value={"sub":"user-1"}), \
             patch.object(vet, "_verified_reviewer", return_value={"reviewer_name":"Reviewer","reviewer_role":"veterinarian"}), \
             patch.object(vet, "_get", side_effect=[[candidate],[disease],[source]]):
            result=await vet.veterinary_evidence_candidates(authorization="Bearer token", review_status="pending", candidate_type=None, disease_key=None, limit=50)
        self.assertEqual(result["items"][0]["disease"], disease)
        self.assertEqual(result["items"][0]["source"], source)
        self.assertFalse(result["promotion_enabled"])

    async def test_review_uses_candidate_rpc_and_never_promotes(self):
        response=Mock(status_code=200)
        response.json.return_value={"ok":True,"review_status":"accepted","promotion_performed":False}
        with patch.object(vet, "_claims", return_value={"sub":"user-1"}), \
             patch.object(vet, "_verified_reviewer", return_value={"reviewer_id":"r-1"}), \
             patch.object(vet, "SERVICE_KEY", "test-service-key"), \
             patch.object(vet.requests, "post", return_value=response) as post:
            result=await vet.review_veterinary_evidence_candidate(
                "12345678-1234-1234-1234-123456789012",
                vet.VeterinaryCandidateReviewRequest(decision="accepted",rationale="Source wording and scope independently assessed."),
                authorization="Bearer token")
        self.assertTrue(result["ok"])
        self.assertFalse(result["promotion_performed"])
        self.assertIn("gaia_vet_review_evidence_candidate",post.call_args.args[0])

    async def test_invalid_candidate_id_rejected(self):
        with patch.object(vet, "_claims", return_value={"sub":"user-1"}), \
             patch.object(vet, "_verified_reviewer", return_value={"reviewer_id":"r-1"}):
            with self.assertRaises(HTTPException) as raised:
                await vet.review_veterinary_evidence_candidate(
                    "bad-id",
                    vet.VeterinaryCandidateReviewRequest(decision="accepted",rationale="A sufficiently long review rationale."),
                    authorization="Bearer token")
        self.assertEqual(raised.exception.status_code,422)


if __name__ == "__main__":
    unittest.main()
