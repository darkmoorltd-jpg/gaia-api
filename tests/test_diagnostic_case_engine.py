import unittest

from app.routers.diagnostic_cases import (
    _merge_candidates,
    _merge_visual_evidence,
    _required_views,
)


class MultiImageDiagnosticCaseTests(unittest.TestCase):
    def test_candidates_are_merged_across_views_without_losing_view_provenance(self):
        packs = [
            {"view_tag": "upper_blade", "candidates": [
                {"card_id": "maize:gls", "common_name": "Gray leaf spot", "evidence_status": "unreviewed"}
            ]},
            {"view_tag": "underside_shade", "candidates": [
                {"card_id": "maize:gls", "common_name": "Gray leaf spot", "evidence_status": "unreviewed"},
                {"card_id": "maize:nclb", "common_name": "Northern leaf blight", "evidence_status": "unreviewed"},
            ]},
        ]
        merged = {item["card_id"]: item for item in _merge_candidates(packs)}
        self.assertEqual(merged["maize:gls"]["views_retrieved_for"], ["upper_blade", "underside_shade"])
        self.assertIn("maize:nclb", merged)

    def test_visual_evidence_retains_view_for_each_support_and_contradiction(self):
        candidates = [{
            "card_id": "maize:gls", "common_name": "Gray leaf spot",
            "evidence_status": "unreviewed", "source_refs": ["SRC-001"],
        }]
        per_view = [
            {"view_tag": "upper_blade", "analysis": {"observations": [{
                "card_id": "maize:gls", "evidence_for": ["rectangular lesions"],
                "evidence_against": [], "insufficient": False,
            }]}},
            {"view_tag": "underside_shade", "analysis": {"observations": [{
                "card_id": "maize:gls", "evidence_for": [],
                "evidence_against": ["no visible sporulation"], "insufficient": False,
            }]}},
        ]
        result = _merge_visual_evidence(per_view, candidates)[0]
        self.assertEqual(result["supporting_evidence"][0]["view_tag"], "upper_blade")
        self.assertEqual(result["contradicting_evidence"][0]["view_tag"], "underside_shade")
        self.assertEqual(result["source_refs"], ["SRC-001"])
        self.assertEqual(result["view_assessments"][0]["view_tag"], "upper_blade")
        self.assertEqual(result["view_assessments"][1]["view_tag"], "underside_shade")
        self.assertNotIn("confidence", result)
        self.assertNotIn("probability", result)

    def test_leaf_case_requests_leaf_surface_and_whole_plant_views(self):
        images = [
            {"view_tag": "upper_blade", "organ": "leaf"},
            {"view_tag": "underside_shade", "organ": "leaf"},
        ]
        self.assertEqual(_required_views([], images), ["whole_plant"])

    def test_whole_plant_context_does_not_force_unrelated_organ_capture(self):
        images = [
            {"view_tag": "ear_husk_opened", "organ": "ear"},
            {"view_tag": "whole_plant", "organ": "whole_plant"},
        ]
        self.assertEqual(_required_views([], images), ["ear_kernel_closeup"])

    def test_no_cross_organ_requirements_when_case_has_leaf_views(self):
        images = [
            {"view_tag": "upper_blade", "organ": "leaf"},
            {"view_tag": "underside_shade", "organ": "leaf"},
            {"view_tag": "whole_plant", "organ": "whole_plant"},
        ]
        self.assertEqual(_required_views([], images), [])


if __name__ == "__main__":
    unittest.main()
