import json
import unittest
from unittest.mock import patch, Mock

from app.routers import uaia_receipts
from app.routers.uaia_receipts import InferenceIngest, ingest_signed_observation


class TrustedIngestionProvenanceTests(unittest.TestCase):
    def _invoke(self, provenance, knowledge_provenance=None):
        result = {
            "ok": True,
            "is_plant": True,
            "confidence_level": "high",
            "suggestions": [{"common_name": "maize", "scientific_name": "Zea mays", "score": 0.9}],
            "model_provenance": provenance,
        }
        if knowledge_provenance is not None:
            result["knowledge_provenance"] = knowledge_provenance
        payload = InferenceIngest(receipt="signed-receipt-placeholder",
                                  result_canonical=json.dumps(result, separators=(",", ":")))
        response = Mock()
        response.status_code = 200
        response.json.return_value = {"id": "observation-1"}
        with patch.object(uaia_receipts, "SERVICE_KEY", "service-key"), \
             patch.object(uaia_receipts, "verify_supabase_token", return_value={"sub": "user-1"}), \
             patch.object(uaia_receipts, "verify_receipt", return_value={
                 "case_id": "case-1", "evidence_id": "evidence-1",
                 "specialist_id": "CropID", "jti": "receipt-1", "exp": 2000000000
             }), \
             patch.object(uaia_receipts, "_get_case_and_evidence"), \
             patch.object(uaia_receipts.requests, "post", return_value=response) as post:
            ingest_signed_observation(payload, authorization="Bearer test-token")
        observation = post.call_args.kwargs["json"]["p_observation"]
        return observation["model_provenance"], observation

    def test_forged_verified_flag_and_fingerprint_are_downgraded(self):
        provenance = {
            "status": "verified",
            "provider": "plantnet",
            "model_id": "plantnet-v2",
            "artifact_sha256": "a" * 64,
            "artifact_integrity": "verified",
            "config_version": "config-v1",
            "fingerprint": "sha256:" + "f" * 64,
            "fingerprint_algorithm": "sha256-canonical-lines-v1",
        }
        stored, observation = self._invoke(provenance)
        self.assertEqual(stored["status"], "unverifiable")
        self.assertIsNone(stored["fingerprint"])
        self.assertIsNone(observation["specialist_version"])
        self.assertIn("Provenance fingerprint failed server-side verification.", stored["limitations"])


    def test_signed_knowledge_provenance_is_persisted(self):
        knowledge = {
            "schema_version": "1.0",
            "status": "verified",
            "source": "supabase.rpc:weedid_rag_context",
            "snapshot_sha256": "sha256:" + "a" * 64,
            "record_count": 3,
            "limitations": [],
        }
        _, observation = self._invoke({}, knowledge)
        stored = observation["provider_metadata"]["knowledge_provenance"]
        self.assertEqual(stored["snapshot_sha256"], knowledge["snapshot_sha256"])
        self.assertEqual(stored["status"], "verified")

    def test_malformed_knowledge_digest_is_downgraded(self):
        knowledge = {
            "schema_version": "1.0",
            "status": "verified",
            "source": "supabase.rpc:weedid_rag_context",
            "snapshot_sha256": "sha256:not-a-real-digest",
            "record_count": 3,
            "limitations": [],
        }
        _, observation = self._invoke({}, knowledge)
        stored = observation["provider_metadata"]["knowledge_provenance"]
        self.assertEqual(stored["status"], "unverifiable")
        self.assertIsNone(stored["snapshot_sha256"])

    def test_canonical_valid_fingerprint_is_preserved(self):
        import hashlib
        provider, model_id, artifact, config = "plantnet", "plantnet-v2", "a" * 64, "config-v1"
        canonical = "\n".join((provider, model_id, artifact, config))
        provenance = {
            "status": "verified",
            "provider": provider,
            "model_id": model_id,
            "artifact_sha256": artifact,
            "artifact_integrity": "verified",
            "config_version": config,
            "fingerprint": "sha256:" + hashlib.sha256(canonical.encode()).hexdigest(),
            "fingerprint_algorithm": "sha256-canonical-lines-v1",
        }
        stored, observation = self._invoke(provenance)
        self.assertEqual(stored["status"], "verified")
        self.assertEqual(observation["specialist_version"], provenance["fingerprint"])


if __name__ == "__main__":
    unittest.main()
