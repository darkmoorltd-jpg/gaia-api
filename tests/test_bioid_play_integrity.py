import unittest
from app.services.bioid_play_integrity import (
    PlayIntegrityRejected,
    build_bioid_request_hash,
    validate_decoded_payload,
)


class BioIDPlayIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.package = "com.darkmoor.gaia_agent"
        self.cert = "AbCdEf0123456789"
        self.request_hash = build_bioid_request_hash(
            user_id="user-1", session_id="session-1", nonce_hash_hex="a" * 64
        )
        self.payload = {
            "requestDetails": {
                "requestPackageName": self.package,
                "requestHash": self.request_hash,
                "timestampMillis": "1798372800000",
            },
            "appIntegrity": {
                "appRecognitionVerdict": "PLAY_RECOGNIZED",
                "packageName": self.package,
                "certificateSha256Digest": [self.cert],
            },
            "deviceIntegrity": {"deviceRecognitionVerdict": ["MEETS_DEVICE_INTEGRITY"]},
            "accountDetails": {"appLicensingVerdict": "LICENSED"},
        }

    def validate(self, payload=None):
        return validate_decoded_payload(
            payload or self.payload,
            expected_package_name=self.package,
            expected_request_hash=self.request_hash,
            allowed_certificate_digests={self.cert},
            now_ms=1798372800000,
        )

    def test_valid_google_decoded_verdict(self):
        result = self.validate()
        self.assertEqual(result.app_recognition_verdict, "PLAY_RECOGNIZED")
        self.assertIn("MEETS_DEVICE_INTEGRITY", result.device_recognition_verdict)

    def test_request_hash_mismatch_rejected(self):
        p = {**self.payload, "requestDetails": {**self.payload["requestDetails"], "requestHash": "wrong"}}
        with self.assertRaises(PlayIntegrityRejected):
            self.validate(p)

    def test_wrong_package_rejected(self):
        p = {**self.payload, "appIntegrity": {**self.payload["appIntegrity"], "packageName": "evil.app"}}
        with self.assertRaises(PlayIntegrityRejected):
            self.validate(p)

    def test_wrong_signing_certificate_rejected(self):
        p = {**self.payload, "appIntegrity": {**self.payload["appIntegrity"], "certificateSha256Digest": ["wrong"]}}
        with self.assertRaises(PlayIntegrityRejected):
            self.validate(p)

    def test_unrecognized_app_rejected(self):
        p = {**self.payload, "appIntegrity": {**self.payload["appIntegrity"], "appRecognitionVerdict": "UNRECOGNIZED_VERSION"}}
        with self.assertRaises(PlayIntegrityRejected):
            self.validate(p)

    def test_device_integrity_missing_rejected(self):
        p = {**self.payload, "deviceIntegrity": {"deviceRecognitionVerdict": []}}
        with self.assertRaises(PlayIntegrityRejected):
            self.validate(p)

    def test_unlicensed_app_rejected(self):
        p = {**self.payload, "accountDetails": {"appLicensingVerdict": "UNLICENSED"}}
        with self.assertRaises(PlayIntegrityRejected):
            self.validate(p)

    def test_stale_token_rejected(self):
        p = {**self.payload, "requestDetails": {**self.payload["requestDetails"], "timestampMillis": "1798372000000"}}
        with self.assertRaises(PlayIntegrityRejected):
            self.validate(p)

    def test_testing_override_rejected(self):
        p = {**self.payload, "testingDetails": {"isTestingResponse": True}}
        with self.assertRaises(PlayIntegrityRejected):
            self.validate(p)

    def test_hash_is_stable_and_session_bound(self):
        a = build_bioid_request_hash(user_id="u", session_id="s1", nonce_hash_hex="b" * 64)
        b = build_bioid_request_hash(user_id="u", session_id="s2", nonce_hash_hex="b" * 64)
        self.assertEqual(len(a), 43)
        self.assertNotEqual(a, b)


if __name__ == "__main__":
    unittest.main()
