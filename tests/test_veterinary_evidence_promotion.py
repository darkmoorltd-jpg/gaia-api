"""Unit tests for reviewer-gated evidence promotion; DB transaction is covered separately."""
import unittest
from unittest.mock import patch, Mock
from fastapi import HTTPException
from app.routers import veterinary_intelligence as vet


class VeterinaryEvidencePromotionTests(unittest.IsolatedAsyncioTestCase):
    async def test_promotion_requires_verified_reviewer(self):
        with patch.object(vet, "_claims", return_value={"sub":"u"}), \
             patch.object(vet, "_verified_reviewer", side_effect=HTTPException(403, "denied")):
            with self.assertRaises(HTTPException) as raised:
                await vet.promote_veterinary_evidence_candidate(
                    "12345678-1234-1234-1234-123456789012",
                    vet.VeterinaryCandidatePromotionRequest(),
                    authorization="Bearer token")
        self.assertEqual(raised.exception.status_code,403)

    async def test_promotion_calls_transactional_rpc_and_keeps_record_pending(self):
        response=Mock(status_code=200)
        response.json.return_value={"ok":True,"canonical_review_status":"pending","promotion_performed":True}
        with patch.object(vet, "_claims", return_value={"sub":"u"}), \
             patch.object(vet, "_verified_reviewer", return_value={"reviewer_id":"r"}), \
             patch.object(vet, "SERVICE_KEY", "service-test"), \
             patch.object(vet.requests, "post", return_value=response) as post:
            result=await vet.promote_veterinary_evidence_candidate(
                "12345678-1234-1234-1234-123456789012",
                vet.VeterinaryCandidatePromotionRequest(guidance_type="biosecurity"),
                authorization="Bearer token")
        self.assertFalse(result["canonical_record_approved"])
        self.assertTrue(result["promotion"]["promotion_performed"])
        self.assertIn("gaia_vet_promote_evidence_candidate",post.call_args.args[0])

    async def test_invalid_candidate_id_rejected(self):
        with patch.object(vet, "_claims", return_value={"sub":"u"}), \
             patch.object(vet, "_verified_reviewer", return_value={"reviewer_id":"r"}):
            with self.assertRaises(HTTPException) as raised:
                await vet.promote_veterinary_evidence_candidate(
                    "invalid",
                    vet.VeterinaryCandidatePromotionRequest(),
                    authorization="Bearer token")
        self.assertEqual(raised.exception.status_code,422)


if __name__ == "__main__":
    unittest.main()
