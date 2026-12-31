import unittest
from unittest.mock import patch

from app.services import l4_graphrag as l4


CROPS = {
    "maize": 29, "rice": 25, "wheat": 26, "cassava": 25, "cocoa": 25,
    "groundnut": 28, "tomato": 30, "potato": 8, "sweet_potato": 6, "yam": 6,
}


class L4CropGraphTests(unittest.TestCase):
    def card(self, crop, suffix, category="fungal", status="unreviewed"):
        return {
            "card_id": f"{crop}:{suffix}", "crop_key": crop, "category": category,
            "common_name": suffix.replace("_", " ").title(),
            "causal_agent": "Example pathogen",
            "discriminators": {"for_traits": ["leaf lesion"], "against_traits": ["no lesion"]},
            "evidence_status": status, "required_views": ["upper_blade"],
        }

    @patch.object(l4, "_fetch_sources", return_value={})
    @patch.object(l4, "_fetch_edges", return_value={})
    @patch.object(l4, "_fetch_card_by_id")
    @patch.object(l4, "_fetch_crop_cards")
    @patch.object(l4, "_fetch_universal_abiotic", return_value=[])
    @patch.object(l4, "_fetch_crop_edges")
    def test_all_ten_crop_nodes_drive_graph_retrieval(
        self, fetch_crop_edges, _, fetch_legacy, fetch_card, __, ___
    ):
        for crop, _count in CROPS.items():
            card = self.card(crop, "leaf_blight")
            fetch_crop_edges.return_value = [{
                "crop_key": crop, "card_id": card["card_id"],
                "edge_type": "crop_has_condition", "review_status": "pending_review",
                "relationship_basis": "canonical_crop_key",
            }]
            fetch_card.return_value = card
            pack = l4.build_candidate_pack(crop, limit=8)
            self.assertEqual(pack["retrieval_path"], "crop_node_graph")
            self.assertEqual(pack["candidates"][0]["card_id"], card["card_id"])
            self.assertFalse(pack["diagnostic_release_gate"]["diagnostic_claims_allowed"])
        fetch_legacy.assert_not_called()

    @patch.object(l4, "_fetch_sources", return_value={})
    @patch.object(l4, "_fetch_edges", return_value={})
    @patch.object(l4, "_fetch_crop_cards")
    @patch.object(l4, "_fetch_universal_abiotic", return_value=[])
    @patch.object(l4, "_fetch_crop_edges", return_value=[])
    def test_legacy_fallback_keeps_pest_and_disease_categories_distinct(
        self, _, __, fetch_cards, ___, ____
    ):
        fetch_cards.return_value = [
            self.card("maize", "blight", "fungal"),
            self.card("maize", "armyworm", "insect_pest"),
            self.card("maize", "striga", "parasitic_weed"),
        ]
        pack = l4.build_candidate_pack("maize", limit=8)
        categories = {item["category"] for item in pack["candidates"]}
        self.assertEqual(categories, {"fungal", "insect_pest", "parasitic_weed"})
        self.assertTrue(all(item["evidence_status"] == "unreviewed" for item in pack["candidates"]))
        self.assertFalse(pack["diagnostic_release_gate"]["diagnostic_claims_allowed"])

    @patch.object(l4, "_fetch_sources", return_value={})
    @patch.object(l4, "_fetch_edges", return_value={})
    @patch.object(l4, "_fetch_crop_cards")
    @patch.object(l4, "_fetch_universal_abiotic", return_value=[])
    @patch.object(l4, "_fetch_crop_edges", return_value=[])
    def test_candidate_pack_reserves_disease_pest_and_other_categories(
        self, _, __, fetch_cards, ___, ____
    ):
        fetch_cards.return_value = (
            [self.card("maize", f"disease_{i}", "fungal") for i in range(6)]
            + [self.card("maize", f"pest_{i}", "insect_pest") for i in range(3)]
            + [self.card("maize", f"stress_{i}", "abiotic") for i in range(2)]
        )
        pack = l4.build_candidate_pack("maize", limit=8)
        categories = {item["category"] for item in pack["candidates"]}
        self.assertEqual(len(pack["candidates"]), 8)
        self.assertTrue({"fungal", "insect_pest", "abiotic"}.issubset(categories))

    @patch.object(l4, "_fetch_edges", return_value={
        "maize:disease_a": [{
            "src_card_id": "maize:disease_a", "dst_card_id": "maize:disease_b",
            "edge_type": "shares_causal_agent", "review_status": "pending_review",
            "relationship_basis": "exact_causal_agent_match", "weight": 0.8,
        }]
    })
    @patch.object(l4, "_fetch_card_by_id")
    @patch.object(l4, "_fetch_sources", return_value={})
    @patch.object(l4, "_fetch_crop_cards")
    @patch.object(l4, "_fetch_universal_abiotic", return_value=[])
    @patch.object(l4, "_fetch_crop_edges", return_value=[])
    def test_condition_relationships_are_exposed_as_graph_edges(
        self, _, __, fetch_cards, ___, fetch_card, ____
    ):
        fetch_cards.return_value = [self.card("maize", "disease_a")]
        fetch_card.return_value = self.card("maize", "disease_b")
        pack = l4.build_candidate_pack("maize", limit=8)
        self.assertTrue(any(edge["type"] == "shares_causal_agent" for edge in pack["relationships"]))

    def test_blank_crop_is_rejected(self):
        with self.assertRaises(ValueError):
            l4.build_candidate_pack(" ")


if __name__ == "__main__":
    unittest.main()
