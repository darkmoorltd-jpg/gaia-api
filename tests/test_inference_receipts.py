import base64
import os
import unittest
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization

from app.services import inference_receipts
from app.services.inference_receipts import (
    canonical_result_json,
    issue_receipt,
    signing_key_status,
    verify_receipt,
)


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        key = Ed25519PrivateKey.generate()
        raw = key.private_bytes(
            serialization.Encoding.Raw,
            serialization.PrivateFormat.Raw,
            serialization.NoEncryption(),
        )
        self.env = {
            "GAIA_UAIA_RECEIPT_PRIVATE_KEY":
                base64.urlsafe_b64encode(raw).decode().rstrip("=")
        }
        self.result = {
            "suggestions": [{"scientific_name": "Zea mays", "score": 0.91}]
        }

    def issue(self):
        return issue_receipt(
            user_id="u1",
            case_id="c1",
            evidence_id="e1",
            specialist_id="CropID",
            result=self.result,
        )

    def test_valid_receipt_binds_all_subject_and_evidence_claims(self):
        with patch.dict(os.environ, self.env, clear=True):
            token = self.issue()
            claims = verify_receipt(token, user_id="u1", result=self.result)

        self.assertEqual(claims["iss"], "gaia-api")
        self.assertEqual(claims["sub"], "u1")
        self.assertEqual(claims["case_id"], "c1")
        self.assertEqual(claims["evidence_id"], "e1")
        self.assertEqual(claims["specialist_id"], "CropID")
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

    def test_receipt_from_different_signing_key_rejected(self):
        with patch.dict(os.environ, self.env, clear=True):
            token = self.issue()
        other_key = Ed25519PrivateKey.generate()
        other_raw = other_key.private_bytes(
            serialization.Encoding.Raw,
            serialization.PrivateFormat.Raw,
            serialization.NoEncryption(),
        )
        other_env = {
            "GAIA_UAIA_RECEIPT_PRIVATE_KEY":
                base64.urlsafe_b64encode(other_raw).decode().rstrip("=")
        }
        with patch.dict(os.environ, other_env, clear=True):
            with self.assertRaisesRegex(ValueError, "Invalid inference receipt signature"):
                verify_receipt(token, user_id="u1", result=self.result)

    def test_missing_signing_key_fails_closed(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "not configured"):
                self.issue()

    def test_malformed_signing_key_fails_closed(self):
        with patch.dict(os.environ, {"GAIA_UAIA_RECEIPT_PRIVATE_KEY": "not-a-valid-key"}, clear=True):
            with self.assertRaises(Exception):
                self.issue()

    def test_signing_readiness_reports_valid_key_without_exposing_it(self):
        with patch.dict(os.environ, self.env, clear=True):
            status = signing_key_status()
        self.assertEqual(status, {
            "configured": True,
            "valid": True,
            "algorithm": "Ed25519",
        })
        self.assertNotIn("private_key", status)
        self.assertNotIn("value", status)

    def test_signing_readiness_reports_missing_and_malformed_key(self):
        with patch.dict(os.environ, {}, clear=True):
            missing = signing_key_status()
        with patch.dict(os.environ, {"GAIA_UAIA_RECEIPT_PRIVATE_KEY": "bad"}, clear=True):
            malformed = signing_key_status()
        self.assertFalse(missing["configured"])
        self.assertFalse(missing["valid"])
        self.assertTrue(malformed["configured"])
        self.assertFalse(malformed["valid"])


if __name__ == "__main__":
    unittest.main()
