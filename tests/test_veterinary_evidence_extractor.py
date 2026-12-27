import unittest
from unittest.mock import Mock

from app.workers.veterinary_evidence_extractor import (
    fetch_page, sentence_candidates, validate_url, normalize,
)


class VeterinaryEvidenceExtractorTests(unittest.TestCase):
    def test_verbatim_persistence_requires_explicit_reuse_permission(self):
        from app.workers.veterinary_evidence_extractor import source_reuse_approved
        base = {"license_name": None, "metadata": {}}
        self.assertFalse(source_reuse_approved(base))
        self.assertFalse(source_reuse_approved({
            "license_name": "Open licence",
            "metadata": {"reuse_permission": "approved"},
        }))
        self.assertTrue(source_reuse_approved({
            "license_name": "CC BY 4.0",
            "metadata": {
                "reuse_permission": "approved",
                "reuse_reviewed_by": "legal-reviewer",
                "reuse_reviewed_at": "2026-12-27T00:00:00Z",
            },
        }))

    def test_url_allowlist_and_https(self):
        validate_url("https://www.woah.org/en/disease/rabies/")
        with self.assertRaises(ValueError):
            validate_url("https://example.org/rabies")
        with self.assertRaises(ValueError):
            validate_url("http://www.woah.org/rabies")

    def test_normalizes_whitespace_and_unicode(self):
        self.assertEqual(normalize("Rabies\u00a0  signs\u2014fever"), "Rabies signs-fever")

    def test_extracts_verbatim_sign_candidates_only_from_relevant_heading(self):
        page = {
            "url": "https://www.woah.org/en/disease/rabies/",
            "retrieved_at": "2026-12-27T00:00:00Z",
            "sections": [
                ("Clinical signs", "Clinical signs may include fever and progressive paralysis. "
                 "The disease can also cause excessive salivation."),
                ("Other information", "Progressive paralysis is mentioned here but must not be extracted."),
            ],
        }
        candidates = sentence_candidates("rabies", page)
        self.assertEqual(len(candidates), 2)
        self.assertTrue(all(x["candidate_type"] == "clinical_sign" for x in candidates))
        self.assertTrue(all(x["claim_text"] == x["evidence_excerpt"] for x in candidates))
        self.assertTrue(all(x["extraction_method"] == "deterministic_rule" for x in candidates))

    def test_diagnostic_extraction_requires_test_terms(self):
        page = {
            "url": "https://www.woah.org/en/disease/asf/",
            "retrieved_at": "2026-12-27T00:00:00Z",
            "sections": [("Diagnosis", "Laboratory confirmation can use PCR testing. "
                         "The animal may show fever and lethargy.")],
        }
        candidates = sentence_candidates("african_swine_fever", page)
        self.assertEqual(len(candidates), 1)
        self.assertEqual(candidates[0]["candidate_type"], "diagnostic_test")

    def test_fetch_rejects_non_html(self):
        response = Mock()
        response.url = "https://www.woah.org/page"
        response.headers = {"content-type": "application/pdf"}
        response.content = b"%PDF"
        response.text = ""
        response.raise_for_status = Mock()
        session = Mock()
        session.get.return_value = response
        with self.assertRaises(ValueError):
            fetch_page("https://www.woah.org/page", session=session)


if __name__ == "__main__":
    unittest.main()
