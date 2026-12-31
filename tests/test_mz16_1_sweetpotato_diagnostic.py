import re
import unittest
from pathlib import Path

from app.routers import diagnostic_cases
from app.services.capture_quality import CAPTURE_QUALITY_REQUIREMENTS
from app.services.sweetpotato_diagnostics import (
    SWEETPOTATO_VIEW_ORGAN, SWEETPOTATO_REQUIRED_VIEWS, sweetpotato_discovery_leads_for_view,
)
from app.services.diagnostic_differentials import build_structured_differentials, crop_discovery_leads_for_view


class MZ161SweetpotatoCaptureTests(unittest.TestCase):
    def test_fifteen_views_are_namespaced_and_crop_isolated(self):
        self.assertEqual(len(SWEETPOTATO_VIEW_ORGAN), 15)
        self.assertTrue(all(tag.startswith("sweetpotato_") for tag in SWEETPOTATO_VIEW_ORGAN))
        for other in (diagnostic_cases.VIEW_ORGAN, diagnostic_cases.RICE_VIEW_ORGAN,
                      diagnostic_cases.CASSAVA_VIEW_ORGAN, diagnostic_cases.POTATO_VIEW_ORGAN):
            self.assertTrue(set(SWEETPOTATO_VIEW_ORGAN).isdisjoint(other))
        self.assertIs(diagnostic_cases.CROP_VIEW_ORGAN["sweet_potato"], SWEETPOTATO_VIEW_ORGAN)

    def test_each_view_has_explicit_quality_profile(self):
        self.assertTrue(set(SWEETPOTATO_VIEW_ORGAN).issubset(CAPTURE_QUALITY_REQUIREMENTS))
        for tag, organ in SWEETPOTATO_VIEW_ORGAN.items():
            profile = CAPTURE_QUALITY_REQUIREMENTS[tag]
            self.assertEqual(profile["organ"], organ)
            self.assertGreater(profile["min_pixels"], 0)
            self.assertGreater(profile["min_sharpness"], 0)
            self.assertGreater(profile["max_glare_ratio"], 0)
            self.assertLess(profile["max_glare_ratio"], 1)

    def test_required_views_are_organ_specific(self):
        scenarios = [
            ("leaf", "sweetpotato_upper_leaf", {"sweetpotato_lower_leaf", "sweetpotato_leaf_underside", "sweetpotato_leaf_lesion_closeup"}),
            ("vine", "sweetpotato_vine_base", {"sweetpotato_vine_cross_section", "sweetpotato_petiole_node"}),
            ("storage_root", "sweetpotato_storage_root_exterior", {"sweetpotato_storage_root_cross_section", "sweetpotato_root_damage_closeup"}),
            ("planting_material", "sweetpotato_planting_vine_cutting", {"sweetpotato_vine_base"}),
        ]
        for organ, view, expected in scenarios:
            missing = set(diagnostic_cases._required_views([], [{"view_tag": view, "organ": organ}], "sweet_potato"))
            self.assertEqual(missing, expected)

    def test_cross_crop_tags_are_rejected_by_crop_map(self):
        self.assertNotIn("upper_blade", SWEETPOTATO_VIEW_ORGAN)
        self.assertNotIn("rice_upper_leaf", SWEETPOTATO_VIEW_ORGAN)
        self.assertNotIn("cassava_upper_leaf", SWEETPOTATO_VIEW_ORGAN)
        self.assertNotIn("potato_upper_leaf", SWEETPOTATO_VIEW_ORGAN)


class MZ161SweetpotatoEvidenceTests(unittest.TestCase):
    def test_spvd_is_a_virus_complex_and_not_image_confirmable(self):
        leads = sweetpotato_discovery_leads_for_view("sweetpotato_upper_leaf")
        spvd = next(x for x in leads if x["card_id"] == "sweetpotato:sweetpotato-dis-001")
        self.assertEqual(spvd["category"], "viral")
        self.assertIn("SPCSV", spvd["source_limitations"])
        self.assertEqual(spvd["evidence_status"], "unreviewed")
        self.assertTrue(spvd["quarantine_flag"])

    def test_weevil_species_are_not_visually_assigned(self):
        leads = sweetpotato_discovery_leads_for_view("sweetpotato_root_damage_closeup")
        weevil = next(x for x in leads if x["card_id"] == "sweetpotato:sweetpotato-dis-002")
        self.assertEqual(weevil["category"], "pest")
        self.assertIn("species", weevil["source_limitations"].lower())

    def test_storage_rot_is_a_syndrome_with_multiple_views(self):
        leads = sweetpotato_discovery_leads_for_view("sweetpotato_storage_root_cross_section")
        rot = next(x for x in leads if x["card_id"] == "sweetpotato:sweetpotato-dis-005")
        self.assertIn("syndrome", rot["source_limitations"].lower())
        self.assertIn("sweetpotato_storage_root_storage", rot["required_views"])

    def test_crop_router_and_structured_differentials(self):
        self.assertTrue(crop_discovery_leads_for_view("sweet_potato", "sweetpotato_upper_leaf"))
        result = build_structured_differentials([], {"growth_stage": "storage_root_bulking"}, "sweet_potato")
        self.assertEqual(len(result["domains"]["nutrient_deficiency"]), 8)
        self.assertEqual(len(result["domains"]["abiotic_stress"]), 5)
        pest = next(item for item in result["domains"]["biotic_other"] if item["category"] == "pest")
        self.assertIn("species", pest["source_limitations"].lower())
        self.assertTrue(any(item["category"] == "pest" for item in result["laboratory_escalations"]))
        self.assertEqual(result["diagnostic_authority"], "none_provisional_differential_only")

    def test_unreviewed_sweetpotato_claims_never_open_definitive_gate(self):
        packs = [{"diagnostic_release_gate": {"diagnostic_claims_allowed": True}}]
        visual = {"sweetpotato:sweetpotato-dis-001": {"evidence_status": "validated"}}
        self.assertFalse(diagnostic_cases._diagnostic_release_allowed("sweet_potato", packs, visual))


class MZ161SweetpotatoMigrationTests(unittest.TestCase):
    def test_migration_contains_all_existing_and_sweetpotato_views(self):
        paths = [
            "supabase/migrations/202612310006_mz12_3_capture_view_constraint_alignment.sql",
            "supabase/migrations/202612310007_mz13_2_rice_capture_view_tags.sql",
            "supabase/migrations/202612310008_mz14_1_cassava_capture_view_tags.sql",
            "supabase/migrations/202612310009_mz15_1_potato_capture_view_tags.sql",
            "supabase/migrations/202612310010_mz16_1_sweetpotato_capture_view_tags.sql",
            "supabase/migrations/202612310011_mz17_1_soybean_capture_view_tags.sql",
        ]
        blocks = []
        for path in paths:
            sql = Path(path).read_text()
            matches = re.findall(r"check\s*\(\s*view_tag\s+in\s*\((.*?)\)\s*\)", sql, re.S)
            self.assertEqual(len(matches), 1, path)
            blocks.extend(matches)
        database_views = set().union(*(set(re.findall(r"'([a-z_]+)'", block)) for block in blocks))
        expected = (set(diagnostic_cases.VIEW_ORGAN) | set(diagnostic_cases.RICE_VIEW_ORGAN)
                    | set(diagnostic_cases.CASSAVA_VIEW_ORGAN) | set(diagnostic_cases.POTATO_VIEW_ORGAN)
                    | set(SWEETPOTATO_VIEW_ORGAN) | set(diagnostic_cases.CROP_VIEW_ORGAN["soybean"]))
        self.assertEqual(database_views, expected)


if __name__ == "__main__":
    unittest.main()
