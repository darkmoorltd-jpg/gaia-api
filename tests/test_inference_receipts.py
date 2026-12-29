import base64
import json
import os
import time
import unittest
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization

from app.services import inference_receipts
from app.services.inference_receipts import (
    canonical_result_json, issue_receipt, signing_key_status, verify_receipt,
)


def raw_private(key):
    return base64.urlsafe_b64encode(key.private_bytes(
        serialization.Encoding.Raw, serialization.PrivateFormat.Raw,
        serialization.NoEncryption())).decode().rstrip("=")


def raw_public(key):
    return base64.urlsafe_b64encode(key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)).decode().rstrip("=")


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.old_key = Ed25519PrivateKey.generate()
        self.new_key = Ed25519PrivateKey.generate()
        self.env = {
            "GAIA_UAIA_RECEIPT_PRIVATE_KEY": raw_private(self.old_key),
            "GAIA_UAIA_RECEIPT_ACTIVE_KID": "key-old",
        }
        self.result = {"suggestions": [{"scientific_name": "Zea mays", "score": 0.91}]}

    def issue(self):
        return issue_receipt(user_id="u1", case_id="c1", evidence_id="e1",
                             specialist_id="CropID", result=self.result)

    def test_valid_receipt_binds_claims_and_key_id(self):
        with patch.dict(os.environ, self.env, clear=True):
            token = self.issue()
            claims = verify_receipt(token, user_id="u1", result=self.result)
        self.assertEqual(claims["iss"], "gaia-api")
        self.assertEqual(claims["sub"], "u1")
        self.assertEqual(claims["case_id"], "c1")
        self.assertEqual(claims["evidence_id"], "e1")
        self.assertEqual(claims["specialist_id"], "CropID")
        self.assertEqual(claims["kid"], "key-old")
        self.assertEqual(claims["v"], 2)
        self.assertTrue(claims["jti"])
        self.assertLessEqual(claims["exp"] - claims["iat"], 300)

    def test_tampered_result_rejected(self):
        with patch.dict(os.environ, self.env, clear=True):
            token = self.issue()
            with self.assertRaisesRegex(ValueError, "does not match"):
                verify_receipt(token, user_id="u1", result={"suggestions": []})

    def test_tampered_signature_rejected(self):
        with patch.dict(os.environ, self.env, clear=True):
            token = self.issue()
            body, signature = token.split(".", 1)
            replacement = ("A" if signature[0] != "A" else "B") + signature[1:]
            with self.assertRaises(ValueError):
                verify_receipt(body + "." + replacement, user_id="u1", result=self.result)

    def test_wrong_user_rejected(self):
        with patch.dict(os.environ, self.env, clear=True):
            token = self.issue()
            with self.assertRaisesRegex(ValueError, "another user"):
                verify_receipt(token, user_id="u2", result=self.result)

    def test_exact_canonical_bytes_verify(self):
        with patch.dict(os.environ, self.env, clear=True):
            canonical = canonical_result_json(self.result)
            token = self.issue()
            claims = verify_receipt(token, user_id="u1", result=canonical)
        self.assertEqual(claims["sub"], "u1")

    def test_expired_receipt_rejected(self):
        with patch.dict(os.environ, self.env, clear=True):
            with patch.object(inference_receipts.time, "time", return_value=1000):
                token = self.issue()
            with patch.object(inference_receipts.time, "time", return_value=1301):
                with self.assertRaisesRegex(ValueError, "expired"):
                    verify_receipt(token, user_id="u1", result=self.result)

    def test_old_key_verifies_during_rotation_overlap(self):
        with patch.dict(os.environ, self.env, clear=True):
            old_token = self.issue()
        rotation_env = {
            "GAIA_UAIA_RECEIPT_PRIVATE_KEY": raw_private(self.new_key),
            "GAIA_UAIA_RECEIPT_ACTIVE_KID": "key-new",
            "GAIA_UAIA_RECEIPT_PUBLIC_KEYS_JSON": json.dumps({
                "key-old": raw_public(self.old_key),
                "key-new": raw_public(self.new_key),
            }),
        }
        with patch.dict(os.environ, rotation_env, clear=True):
            claims = verify_receipt(old_token, user_id="u1", result=self.result)
            new_token = self.issue()
            new_claims = verify_receipt(new_token, user_id="u1", result=self.result)
        self.assertEqual(claims["kid"], "key-old")
        self.assertEqual(new_claims["kid"], "key-new")

    def test_unknown_kid_rejected(self):
        with patch.dict(os.environ, self.env, clear=True):
            token = self.issue()
        rotation_env = {
            "GAIA_UAIA_RECEIPT_PRIVATE_KEY": raw_private(self.new_key),
            "GAIA_UAIA_RECEIPT_ACTIVE_KID": "key-new",
        }
        with patch.dict(os.environ, rotation_env, clear=True):
            with self.assertRaisesRegex(ValueError, "Unknown"):
                verify_receipt(token, user_id="u1", result=self.result)

    def test_wrong_key_for_known_kid_rejected(self):
        with patch.dict(os.environ, self.env, clear=True):
            token = self.issue()
        rotation_env = {
            "GAIA_UAIA_RECEIPT_PRIVATE_KEY": raw_private(self.new_key),
            "GAIA_UAIA_RECEIPT_ACTIVE_KID": "key-new",
            "GAIA_UAIA_RECEIPT_PUBLIC_KEYS_JSON": json.dumps({"key-old": raw_public(self.new_key)}),
        }
        with patch.dict(os.environ, rotation_env, clear=True):
            with self.assertRaisesRegex(ValueError, "Invalid inference receipt signature"):
                verify_receipt(token, user_id="u1", result=self.result)

    def test_malformed_keyring_fails_closed(self):
        env = {**self.env, "GAIA_UAIA_RECEIPT_PUBLIC_KEYS_JSON": "{broken"}
        with patch.dict(os.environ, env, clear=True):
            with self.assertRaisesRegex(ValueError, "Invalid inference receipt signature"):
                verify_receipt(self.issue(), user_id="u1", result=self.result)

    def test_active_kid_conflict_fails_closed(self):
        env = {**self.env, "GAIA_UAIA_RECEIPT_PUBLIC_KEYS_JSON":
               json.dumps({"key-old": raw_public(self.new_key)})}
        with patch.dict(os.environ, env, clear=True):
            with self.assertRaisesRegex(ValueError, "Invalid inference receipt signature"):
                verify_receipt(self.issue(), user_id="u1", result=self.result)

    def test_legacy_receipt_verifies_with_explicit_legacy_public_key(self):
        # Reproduce the v1 claim shape and signing procedure used before Gate 3.5.12.
        import hashlib
        import uuid
        from app.services.inference_receipts import canonical_json, _b64
        claims = {"v": 1, "iss": "gaia-api", "jti": str(uuid.uuid4()),
                  "sub": "u1", "case_id": "c1", "evidence_id": "e1",
                  "specialist_id": "CropID", "iat": int(time.time()),
                  "exp": int(time.time()) + 300,
                  "result_sha256": hashlib.sha256(canonical_json(self.result)).hexdigest()}
        body = _b64(canonical_json(claims))
        token = body + "." + _b64(self.old_key.sign(body.encode("ascii")))
        env = {
            "GAIA_UAIA_RECEIPT_PRIVATE_KEY": raw_private(self.new_key),
            "GAIA_UAIA_RECEIPT_ACTIVE_KID": "key-new",
            "GAIA_UAIA_RECEIPT_LEGACY_PUBLIC_KEY": raw_public(self.old_key),
        }
        with patch.dict(os.environ, env, clear=True):
            verified = verify_receipt(token, user_id="u1", result=self.result)
        self.assertEqual(verified["v"], 1)

    def test_legacy_receipt_fails_without_legacy_key_after_rotation(self):
        import hashlib
        import uuid
        from app.services.inference_receipts import canonical_json, _b64
        claims = {"v": 1, "iss": "gaia-api", "jti": str(uuid.uuid4()),
                  "sub": "u1", "case_id": "c1", "evidence_id": "e1",
                  "specialist_id": "CropID", "iat": int(time.time()),
                  "exp": int(time.time()) + 300,
                  "result_sha256": hashlib.sha256(canonical_json(self.result)).hexdigest()}
        body = _b64(canonical_json(claims))
        token = body + "." + _b64(self.old_key.sign(body.encode("ascii")))
        env = {"GAIA_UAIA_RECEIPT_PRIVATE_KEY": raw_private(self.new_key),
               "GAIA_UAIA_RECEIPT_ACTIVE_KID": "key-new"}
        with patch.dict(os.environ, env, clear=True):
            with self.assertRaisesRegex(ValueError, "Invalid inference receipt signature"):
                verify_receipt(token, user_id="u1", result=self.result)

    def test_missing_and_malformed_signing_key_fail_closed(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "not configured"):
                self.issue()
        with patch.dict(os.environ, {"GAIA_UAIA_RECEIPT_PRIVATE_KEY": "not-a-valid-key"}, clear=True):
            with self.assertRaises(Exception):
                self.issue()

    def test_signing_readiness_is_safe_and_reports_keyring(self):
        with patch.dict(os.environ, self.env, clear=True):
            status = signing_key_status()
        self.assertEqual(status["active_kid"], "key-old")
        self.assertEqual(status["verifier_key_count"], 1)
        self.assertTrue(status["keyring_valid"])
        self.assertNotIn("private_key", status)
        self.assertNotIn("value", status)

    def test_signing_readiness_reports_missing_and_malformed_key(self):
        with patch.dict(os.environ, {}, clear=True):
            missing = signing_key_status()
        with patch.dict(os.environ, {"GAIA_UAIA_RECEIPT_PRIVATE_KEY": "bad"}, clear=True):
            malformed = signing_key_status()
        self.assertFalse(missing["configured"])
        self.assertFalse(missing["valid"])
        self.assertFalse(malformed["valid"])


if __name__ == "__main__":
    unittest.main()
