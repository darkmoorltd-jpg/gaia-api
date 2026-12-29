import unittest
import hashlib
from unittest.mock import Mock, patch

from app.services.evidence_binding import EvidenceBindingError, load_bound_evidence_bytes, require_case_evidence_pair


class EvidenceBindingTests(unittest.TestCase):
    def setUp(self):
        self.ledger = Mock(status_code=200)
        self.ledger.json.return_value = [{
            "bucket_id": "gaia-field-evidence",
            "object_path": "user-1/case-1/evidence-1.jpg",
            "byte_size": 11,
            "sha256_hex": hashlib.sha256(b"image-bytes").hexdigest(),
        }]
        self.object = Mock(status_code=200, content=b"image-bytes")

    @patch.dict("os.environ", {"SUPABASE_SERVICE_KEY": "service-key"})
    @patch("app.services.evidence_binding.requests.get")
    def test_exact_uploaded_bytes_match_owner_scoped_private_object(self, get):
        get.side_effect = [self.ledger, self.object]
        result = load_bound_evidence_bytes(
            case_id="case-1", evidence_id="evidence-1",
            user_id="user-1", uploaded_bytes=b"image-bytes",
        )
        self.assertEqual(result, b"image-bytes")
        self.assertEqual(get.call_count, 2)
        self.assertEqual(get.call_args_list[0].kwargs["params"]["owner_user_id"], "eq.user-1")

    @patch.dict("os.environ", {"SUPABASE_SERVICE_KEY": "service-key"})
    @patch("app.services.evidence_binding.requests.get")
    def test_different_upload_bytes_are_rejected(self, get):
        get.side_effect = [self.ledger, self.object]
        with self.assertRaises(EvidenceBindingError):
            load_bound_evidence_bytes(
                case_id="case-1", evidence_id="evidence-1",
                user_id="user-1", uploaded_bytes=b"different-image",
            )

    @patch.dict("os.environ", {"SUPABASE_SERVICE_KEY": "service-key"})
    @patch("app.services.evidence_binding.requests.get")
    def test_missing_owner_scoped_evidence_is_rejected(self, get):
        self.ledger.json.return_value = []
        get.return_value = self.ledger
        with self.assertRaises(EvidenceBindingError):
            load_bound_evidence_bytes(
                case_id="case-1", evidence_id="evidence-1",
                user_id="other-user", uploaded_bytes=b"image-bytes",
            )
        self.assertEqual(get.call_count, 1)

    @patch.dict("os.environ", {"SUPABASE_SERVICE_KEY": "service-key"})
    @patch("app.services.evidence_binding.requests.get")
    def test_mismatched_owner_case_evidence_path_is_rejected(self, get):
        self.ledger.json.return_value[0]["object_path"] = "other-user/case-1/evidence-1.jpg"
        get.return_value = self.ledger
        with self.assertRaises(EvidenceBindingError):
            load_bound_evidence_bytes(
                case_id="case-1", evidence_id="evidence-1",
                user_id="user-1", uploaded_bytes=b"image-bytes",
            )
        self.assertEqual(get.call_count, 1)

    @patch.dict("os.environ", {"SUPABASE_SERVICE_KEY": "service-key"})
    @patch("app.services.evidence_binding.requests.get")
    def test_ledger_digest_mismatch_is_rejected(self, get):
        self.ledger.json.return_value[0]["sha256_hex"] = "0" * 64
        get.side_effect = [self.ledger, self.object]
        with self.assertRaises(EvidenceBindingError):
            load_bound_evidence_bytes(
                case_id="case-1", evidence_id="evidence-1",
                user_id="user-1", uploaded_bytes=b"image-bytes",
            )

    def test_case_and_evidence_must_be_supplied_together(self):
        self.assertTrue(require_case_evidence_pair("case-1", "evidence-1"))
        self.assertFalse(require_case_evidence_pair(None, None))
        with self.assertRaises(EvidenceBindingError):
            require_case_evidence_pair("case-1", None)
        with self.assertRaises(EvidenceBindingError):
            require_case_evidence_pair(None, "evidence-1")

    @patch.dict("os.environ", {"SUPABASE_SERVICE_KEY": "service-key"})
    @patch("app.services.evidence_binding.requests.get")
    def test_oversized_ledger_object_is_rejected_before_download(self, get):
        self.ledger.json.return_value[0]["byte_size"] = 15 * 1024 * 1024 + 1
        get.return_value = self.ledger
        with self.assertRaises(EvidenceBindingError):
            load_bound_evidence_bytes(
                case_id="case-1", evidence_id="evidence-1",
                user_id="user-1", uploaded_bytes=b"image-bytes",
            )
        self.assertEqual(get.call_count, 1)

    @patch.dict("os.environ", {"SUPABASE_SERVICE_KEY": "service-key"})
    @patch("app.services.evidence_binding.requests.get")
    def test_malformed_ledger_row_is_rejected(self, get):
        self.ledger.json.return_value = ["not-an-object"]
        get.return_value = self.ledger
        with self.assertRaises(EvidenceBindingError):
            load_bound_evidence_bytes(
                case_id="case-1", evidence_id="evidence-1",
                user_id="user-1", uploaded_bytes=b"image-bytes",
            )
        self.assertEqual(get.call_count, 1)


if __name__ == "__main__":
    unittest.main()
