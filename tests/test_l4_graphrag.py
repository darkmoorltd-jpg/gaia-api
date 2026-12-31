import unittest
from unittest.mock import patch

from app.services import l4_graphrag as l4


class L4RetrievalTests(unittest.TestCase):
    def test_evidence_status_changes_retrieval_priority_not_probability(self):
        base = {"discriminators": {"for_traits": ["lesions"], "against_traits": ["no pustules"]}}
        unreviewed = {**base, "evidence_status": "unreviewed"}
        validated = {**base, "evidence_status": "validated"}
        self.assertGreater(l4._score_card(validated), l4._score_card(unreviewed))

    def test_region_match_is_a_retrieval_prior(self):
        match = {"region_codes": ["NG-RI"], "evidence_status": "sourced"}
        mismatch = {"region_codes": ["KE-01"], "evidence_status": "sourced"}
        self.assertGreater(l4._score_card(match, "NG-RI"), l4._score_card(mismatch, "NG-RI"))

    @patch("app.services.l4_graphrag._fetch_card_by_id", return_value=None)
    @patch("app.services.l4_graphrag._fetch_edges", return_value={})
    @patch("app.services.l4_graphrag._fetch_universal_abiotic")
    @patch("app.services.l4_graphrag._fetch_crop_cards")
    def test_candidate_pack_reserves_universal_mimics(self, fetch_crop, fetch_universal, _, __):
        fetch_crop.return_value = [
            {"card_id": f"maize:disease_{i}", "category": "fungal",
             "common_name": f"Disease {i}", "evidence_status": "sourced",
             "discriminators": {"for_traits": ["lesion"], "against_traits": ["no sign"]}}
            for i in range(6)
        ]
        fetch_universal.return_value = [
            {"card_id": "universal:n_def", "category": "nutrient_def",
             "common_name": "Nitrogen deficiency", "evidence_status": "sourced"},
            {"card_id": "universal:drought", "category": "abiotic",
             "common_name": "Drought stress", "evidence_status": "sourced"},
        ]
        pack = l4.build_candidate_pack("maize", limit=8)
        categories = {card["category"] for card in pack["candidates"]}
        self.assertIn("nutrient_def", categories)
        self.assertIn("abiotic", categories)
        self.assertEqual(pack["score_semantics"], "heuristic_retrieval_relevance_not_diagnostic_confidence")

    def test_crop_key_is_required(self):
        with self.assertRaises(ValueError):
            l4.build_candidate_pack(" ")


    @patch.dict("os.environ", {"L4_DIAGNOSTIC_RELEASE_ENABLED": "false"})
    @patch("app.services.l4_graphrag._fetch_card_by_id", return_value=None)
    @patch("app.services.l4_graphrag._fetch_edges", return_value={})
    @patch("app.services.l4_graphrag._fetch_universal_abiotic", return_value=[])
    @patch("app.services.l4_graphrag._fetch_crop_cards")
    def test_unreviewed_candidates_cannot_authorize_diagnosis(self, fetch_crop, *_):
        fetch_crop.return_value = [
            {"card_id": "maize:legacy", "category": "fungal",
             "common_name": "Legacy disease", "evidence_status": "unreviewed",
             "discriminators": {"for_traits": ["lesion"]}}
        ]
        pack = l4.build_candidate_pack("maize", limit=4)
        self.assertFalse(pack["diagnostic_release_gate"]["diagnostic_claims_allowed"])
        self.assertEqual(pack["diagnostic_release_gate"]["decision"],
                         "abstain_or_report_unverified_candidates")

    @patch.dict("os.environ", {"L4_DIAGNOSTIC_RELEASE_ENABLED": "true", "L4_DIAGNOSTIC_BENCHMARK_APPROVED": "true"})
    @patch("app.services.l4_graphrag._fetch_card_by_id", return_value=None)
    @patch("app.services.l4_graphrag._fetch_edges", return_value={})
    @patch("app.services.l4_graphrag._fetch_universal_abiotic", return_value=[])
    @patch("app.services.l4_graphrag._fetch_crop_cards")
    def test_release_gate_requires_every_candidate_validated(self, fetch_crop, *_):
        fetch_crop.return_value = [
            {"card_id": "maize:validated", "category": "fungal",
             "common_name": "Validated", "evidence_status": "validated"},
            {"card_id": "maize:unreviewed", "category": "fungal",
             "common_name": "Unreviewed", "evidence_status": "unreviewed"}
        ]
        pack = l4.build_candidate_pack("maize", limit=4)
        self.assertFalse(pack["diagnostic_release_gate"]["diagnostic_claims_allowed"])


    @patch.dict("os.environ", {"L4_DIAGNOSTIC_RELEASE_ENABLED": "true", "L4_DIAGNOSTIC_BENCHMARK_APPROVED": "false"})
    @patch("app.services.l4_graphrag._fetch_card_by_id", return_value=None)
    @patch("app.services.l4_graphrag._fetch_edges", return_value={})
    @patch("app.services.l4_graphrag._fetch_universal_abiotic", return_value=[])
    @patch("app.services.l4_graphrag._fetch_crop_cards")
    def test_release_gate_requires_independent_benchmark_approval(self, fetch_crop, *_):
        fetch_crop.return_value = [
            {"card_id": "maize:validated", "category": "fungal",
             "common_name": "Validated", "evidence_status": "validated"}
        ]
        pack = l4.build_candidate_pack("maize", limit=4)
        self.assertTrue(pack["diagnostic_release_gate"]["all_candidates_validated"])
        self.assertFalse(pack["diagnostic_release_gate"]["benchmark_approved"])
        self.assertFalse(pack["diagnostic_release_gate"]["diagnostic_claims_allowed"])


if __name__ == "__main__":
    unittest.main()
