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


if __name__ == "__main__":
    unittest.main()
