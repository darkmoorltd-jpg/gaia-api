import unittest

from app.workers.scientific_evidence_worker import (
    normalize_for_match, verify_quote, validate_and_map_claims
)


class ScientificEvidenceWorkerTests(unittest.TestCase):
    def test_quote_match_normalizes_whitespace(self):
        self.assertTrue(verify_quote("The assay detected viral RNA in samples.",
                                     "The assay detected\nviral RNA   in samples."))

    def test_quote_must_be_verbatim_and_minimum_length(self):
        text = "The assay detected viral RNA in samples collected from fish."
        self.assertTrue(verify_quote(text, text))
        self.assertFalse(verify_quote("viral RNA", text))
        self.assertFalse(verify_quote("The assay detected viral DNA in samples collected from fish.", text))

    def test_claim_without_exact_quote_is_rejected(self):
        section = {"text": "RT-qPCR detected TiLV RNA in liver tissue samples.",
                   "page_or_section": "PDF page 2"}
        claims = [
            {"claim_type": "diagnostic_method", "claim_text": "RT-qPCR detects TiLV.",
             "exact_passage": "RT-qPCR is 99% sensitive.", "page_or_section": "PDF page 2"},
            {"claim_type": "diagnostic_method", "claim_text": "RT-qPCR detected TiLV RNA.",
             "exact_passage": "RT-qPCR detected TiLV RNA in liver tissue samples.",
             "page_or_section": "PDF page 2"},
        ]
        rows = validate_and_map_claims("source", "job", claims, [section])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["verification_status"], "needs_review")
        self.assertEqual(rows[0]["evidence_strength"], "unassessed")

    def test_missing_performance_values_are_not_invented(self):
        quote = "The assay was evaluated using tissue samples from experimentally challenged fish."
        section = {"text": quote, "page_or_section": "Methods"}
        claims = [{"claim_type": "diagnostic_performance", "claim_text": "Assay evaluation.",
                   "exact_passage": quote, "page_or_section": "Methods"}]
        row = validate_and_map_claims("s", "j", claims, [section])[0]
        self.assertIsNone(row["estimate_value"])
        self.assertIsNone(row["estimate_unit"])
        self.assertIsNone(row["sample_size"])

    def test_unknown_section_not_fabricated(self):
        quote = "The study reported detection in clinically affected fish samples."
        section = {"text": quote, "page_or_section": "PDF page 4"}
        claims = [{"claim_type": "diagnostic_method", "claim_text": "Detection in fish.",
                   "exact_passage": quote, "page_or_section": "Results section"}]
        row = validate_and_map_claims("s", "j", claims, [section])[0]
        self.assertEqual(row["page_or_section"], "PDF page 4")

    def test_quote_must_be_found_on_a_single_page(self):
        page_one = {"text": "This is a different passage on the first page with enough words.",
                    "page_or_section": "PDF page 1"}
        page_two = {"text": "The assay detected viral RNA in clinical samples from poultry.",
                    "page_or_section": "PDF page 2"}
        claims = [{"claim_type": "diagnostic_method",
                   "claim_text": "Assay detects viral RNA in poultry samples.",
                   "exact_passage": "The assay detected viral RNA in clinical samples from poultry.",
                   "page_or_section": "PDF page 1"}]
        rows = validate_and_map_claims("s", "j", claims, [page_one, page_two])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["page_or_section"], "PDF page 2")

    def test_duplicate_quote_across_pages_has_no_guessed_page(self):
        quote = "The pathogen was detected in samples collected from affected poultry."
        sections = [{"text": quote, "page_or_section": "PDF page 3"},
                    {"text": quote, "page_or_section": "PDF page 8"}]
        claims = [{"claim_type": "diagnostic_method", "claim_text": "Pathogen detection.",
                   "exact_passage": quote, "page_or_section": "PDF page 3"}]
        rows = validate_and_map_claims("s", "j", claims, sections)
        self.assertEqual(len(rows), 1)
        self.assertIsNone(rows[0]["page_or_section"])


if __name__ == "__main__":
    unittest.main()
