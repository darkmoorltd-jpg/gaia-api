import unittest
from pathlib import Path
import re

from app.routers import diagnostic_cases
from app.services.capture_quality import CAPTURE_QUALITY_REQUIREMENTS
from app.services.cassava_diagnostics import (
    CASSAVA_VIEW_ORGAN, CASSAVA_REQUIRED_VIEWS, cassava_discovery_leads_for_view,
)
from app.services.diagnostic_differentials import build_structured_differentials


class MZ141CassavaCaptureTests(unittest.TestCase):
    def test_cassava_capture_tags_are_namespaced_and_isolated(self):
        self.assertEqual(len(CASSAVA_VIEW_ORGAN), 13)
        self.assertTrue(all(tag.startswith("cassava_") for tag in CASSAVA_VIEW_ORGAN))
        self.assertTrue(set(CASSAVA_VIEW_ORGAN).isdisjoint(diagnostic_cases.VIEW_ORGAN))
        self.assertTrue(set(CASSAVA_VIEW_ORGAN).isdisjoint(diagnostic_cases.RICE_VIEW_ORGAN))
        self.assertIs(diagnostic_cases.CROP_VIEW_ORGAN["cassava"], CASSAVA_VIEW_ORGAN)

    def test_all_cassava_views_have_explicit_quality_thresholds(self):
        self.assertTrue(set(CASSAVA_VIEW_ORGAN).issubset(CAPTURE_QUALITY_REQUIREMENTS))
        for tag, organ in CASSAVA_VIEW_ORGAN.items():
            profile = CAPTURE_QUALITY_REQUIREMENTS[tag]
            self.assertEqual(profile["organ"], organ)
            self.assertGreater(profile["min_pixels"], 0)
            self.assertGreater(profile["min_sharpness"], 0)
            self.assertGreater(profile["max_glare_ratio"], 0)
            self.assertLess(profile["max_glare_ratio"], 1)

    def test_required_views_are_specific_to_cassava_organs(self):
        tests = [
            ("leaf", "cassava_upper_leaf", {"cassava_lower_leaf", "cassava_leaf_closeup"}),
            ("stem", "cassava_green_stem_external", {"cassava_woody_stem_canker"}),
            ("storage_root", "cassava_storage_root_exterior", {"cassava_storage_root_cross_section", "cassava_root_rot_closeup"}),
            ("planting_material", "cassava_stem_cutting_buds", {"cassava_green_stem_external"}),
        ]
        for organ, view, expected_missing in tests:
            missing = set(diagnostic_cases._required_views(
                [], [{"view_tag": view, "organ": organ}], "cassava"
            ))
            self.assertEqual(missing, expected_missing)

    def test_cassava_tags_reject_maize_and_rice_tags(self):
        self.assertNotIn("upper_blade", CASSAVA_VIEW_ORGAN)
        self.assertNotIn("rice_upper_leaf", CASSAVA_VIEW_ORGAN)
        self.assertNotIn("cassava_upper_leaf", diagnostic_cases.VIEW_ORGAN)
        self.assertNotIn("cassava_upper_leaf", diagnostic_cases.RICE_VIEW_ORGAN)

    def test_database_constraint_contains_all_cassava_views(self):
        migration = Path("supabase/migrations/202612310008_mz14_1_cassava_capture_view_tags.sql").read_text()
        match = re.search(r"check\s*\(view_tag\s+in\s*\((.*?)\)\s*\)", migration, re.S)
        self.assertIsNotNone(match)
        allowed = set(re.findall(r"'([a-z_]+)'", match.group(1)))
        self.assertEqual(allowed, set(diagnostic_cases.VIEW_ORGAN) | set(diagnostic_cases.RICE_VIEW_ORGAN) | set(CASSAVA_VIEW_ORGAN))


class MZ141CassavaEvidenceTests(unittest.TestCase):
    def test_leaf_views_only_receive_relevant_quarantined_claims(self):
        leads = cassava_discovery_leads_for_view("cassava_leaf_closeup")
        ids = {lead["card_id"] for lead in leads}
        self.assertIn("cassava:cassava-dis-001", ids)
        self.assertIn("cassava:cassava-dis-002", ids)
        self.assertTrue(all(lead["evidence_status"] in {"unreviewed", "draft"} for lead in leads))
        self.assertTrue(all(lead.get("quarantine_flag") or lead["category"] in {"nutrient_def", "abiotic"} for lead in leads))

    def test_root_rot_is_a_syndrome_and_not_a_single_pathogen_claim(self):
        leads = cassava_discovery_leads_for_view("cassava_storage_root_cross_section")
        root_rot = next(lead for lead in leads if lead["card_id"] == "cassava:cassava-dis-004")
        self.assertEqual(root_rot["category"], "root_rot_syndrome")
        self.assertIn("syndrome", root_rot["source_limitations"].lower())
        self.assertIn("laboratory", root_rot["source_limitations"].lower())

    def test_stem_cutting_view_includes_bud_necrosis_only(self):
        leads = cassava_discovery_leads_for_view("cassava_stem_cutting_buds")
        self.assertIn("cassava:cassava-dis-005", {lead["card_id"] for lead in leads})
        self.assertNotIn("cassava:cassava-dis-001", {lead["card_id"] for lead in leads})

    def test_structured_differentials_include_eight_nutrient_and_five_abiotic_leads(self):
        result = build_structured_differentials([], {"growth_stage": "root_bulking"}, "cassava")
        self.assertEqual(len(result["domains"]["nutrient_deficiency"]), 8)
        self.assertEqual(len(result["domains"]["abiotic_stress"]), 5)
        self.assertTrue(all(item["discovery_status"] == "not_seeded_not_expert_reviewed" for item in result["domains"]["nutrient_deficiency"]))
        self.assertEqual(result["diagnostic_authority"], "none_provisional_differential_only")

    def test_unreviewed_cassava_claims_can_never_open_definitive_gate(self):
        packs = [{"diagnostic_release_gate": {"diagnostic_claims_allowed": True}}]
        visual_candidates = {"cassava:cassava-dis-001": {"evidence_status": "validated"}}
        self.assertFalse(diagnostic_cases._diagnostic_release_allowed("cassava", packs, visual_candidates))
        visual_candidates["cassava:cassava-dis-001"]["evidence_status"] = "unreviewed"
        self.assertFalse(diagnostic_cases._diagnostic_release_allowed("cassava", packs, visual_candidates))


if __name__ == "__main__":
    unittest.main()
