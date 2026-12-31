import unittest
from unittest.mock import patch

from fastapi import HTTPException

from app.routers.diagnostic_cases import (
    _merge_candidates,
    _merge_visual_evidence,
    _required_views,
    _assert_engine_enabled,
    VIEW_ORGAN,
    RICE_VIEW_ORGAN,
    _required_views,
)


class MultiImageDiagnosticCaseTests(unittest.TestCase):
    def test_case_engine_is_disabled_by_default(self):
        with patch.dict("os.environ", {"DIAGNOSTIC_CASE_ENGINE_ENABLED": "false", "SUPABASE_URL": "https://ceyngigjjkdpejvqeuzq.supabase.co"}):
            with self.assertRaises(HTTPException) as ctx:
                _assert_engine_enabled()
            self.assertEqual(ctx.exception.status_code, 404)

    def test_case_engine_cannot_be_enabled_against_production_by_default(self):
        with patch.dict("os.environ", {"DIAGNOSTIC_CASE_ENGINE_ENABLED": "true", "SUPABASE_URL": "https://pxvtvuwlpzwlkdoxjrep.supabase.co"}):
            with self.assertRaises(HTTPException) as ctx:
                _assert_engine_enabled()
            self.assertEqual(ctx.exception.status_code, 404)

    def test_case_engine_requires_explicit_staging_enablement(self):
        with patch.dict("os.environ", {"DIAGNOSTIC_CASE_ENGINE_ENABLED": "true", "SUPABASE_URL": "https://ceyngigjjkdpejvqeuzq.supabase.co"}):
            _assert_engine_enabled()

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
        self.assertEqual(_required_views([], images), ["lower_leaf", "upper_whorl", "whole_plant"])

    def test_whole_plant_context_does_not_force_unrelated_organ_capture(self):
        images = [
            {"view_tag": "ear_husk_opened", "organ": "ear"},
            {"view_tag": "whole_plant", "organ": "whole_plant"},
        ]
        self.assertEqual(_required_views([], images), ["ear_husk_intact", "ear_kernel_closeup"])

    def test_rice_capture_views_are_namespaced_and_disjoint(self):
        self.assertEqual(len(RICE_VIEW_ORGAN), 13)
        self.assertTrue(all(v.startswith("rice_") for v in RICE_VIEW_ORGAN))
        self.assertTrue(set(RICE_VIEW_ORGAN).isdisjoint(set(VIEW_ORGAN)))

    def test_rice_leaf_requirements_are_crop_specific(self):
        images=[{"view_tag":"rice_upper_leaf","organ":"leaf"},{"view_tag":"rice_leaf_underside","organ":"leaf"}]
        self.assertEqual(_required_views([],images,"rice"),["rice_leaf_upper_surface","rice_lower_leaf"])

    def test_rice_panicle_requires_closeup(self):
        self.assertEqual(_required_views([],[{"view_tag":"rice_panicle_full","organ":"panicle"}],"rice"),["rice_panicle_closeup"])

    def test_no_cross_organ_requirements_when_case_has_leaf_views(self):
        images = [
            {"view_tag": "upper_blade", "organ": "leaf"},
            {"view_tag": "underside_shade", "organ": "leaf"},
            {"view_tag": "lower_leaf", "organ": "leaf"},
            {"view_tag": "upper_whorl", "organ": "leaf"},
            {"view_tag": "whole_plant", "organ": "whole_plant"},
        ]
        self.assertEqual(_required_views([], images), [])


if __name__ == "__main__":
    unittest.main()
