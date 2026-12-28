import unittest
from unittest.mock import patch

from app.services.model_provenance import model_provenance, provenance_is_verified


class ModelProvenanceTests(unittest.TestCase):
    def test_missing_artifact_digest_is_unverifiable(self):
        with patch.dict("os.environ", {}, clear=True):
            result = model_provenance("plantnet", "plantnet-v2",
                                      "GAIA_MODEL_ARTIFACT_SHA256_PLANTNET",
                                      "GAIA_MODEL_CONFIG_VERSION_PLANTNET")
        self.assertEqual(result["status"], "unverifiable")
        self.assertIsNone(result["fingerprint"])
        self.assertIsNone(result["artifact_sha256"])
        self.assertFalse(provenance_is_verified(result))

    def test_verified_fingerprint_is_stable_and_model_specific(self):
        env = {
            "GAIA_MODEL_ARTIFACT_SHA256_PLANTNET": "a" * 64,
            "GAIA_MODEL_CONFIG_VERSION_PLANTNET": "plantnet-contract-v1",
            "RENDER_GIT_COMMIT": "b" * 40,
        }
        with patch.dict("os.environ", env, clear=True):
            first = model_provenance("plantnet", "plantnet-v2",
                                     "GAIA_MODEL_ARTIFACT_SHA256_PLANTNET",
                                     "GAIA_MODEL_CONFIG_VERSION_PLANTNET")
            second = model_provenance("plantnet", "plantnet-v2",
                                      "GAIA_MODEL_ARTIFACT_SHA256_PLANTNET",
                                      "GAIA_MODEL_CONFIG_VERSION_PLANTNET")
            different = model_provenance("plantnet", "plantnet-v3",
                                         "GAIA_MODEL_ARTIFACT_SHA256_PLANTNET",
                                         "GAIA_MODEL_CONFIG_VERSION_PLANTNET")
        self.assertTrue(provenance_is_verified(first))
        self.assertEqual(first["fingerprint"], second["fingerprint"])
        self.assertNotEqual(first["fingerprint"], different["fingerprint"])
        self.assertEqual(first["api_build_sha"], "b" * 40)
        tampered = dict(first)
        tampered["fingerprint"] = "sha256:" + "f" * 64
        self.assertFalse(provenance_is_verified(tampered))

    def test_malformed_digest_and_missing_config_never_verify(self):
        cases = [
            {"GAIA_MODEL_ARTIFACT_SHA256_PLANTNET": "not-a-digest",
             "GAIA_MODEL_CONFIG_VERSION_PLANTNET": "v1"},
            {"GAIA_MODEL_ARTIFACT_SHA256_PLANTNET": "c" * 64},
        ]
        for env in cases:
            with self.subTest(env=env), patch.dict("os.environ", env, clear=True):
                result = model_provenance("plantnet", "plantnet-v2",
                                          "GAIA_MODEL_ARTIFACT_SHA256_PLANTNET",
                                          "GAIA_MODEL_CONFIG_VERSION_PLANTNET")
                self.assertEqual(result["status"], "unverifiable")
                self.assertIsNone(result["fingerprint"])


if __name__ == "__main__":
    unittest.main()
