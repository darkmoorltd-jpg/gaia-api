import re
import unittest
from pathlib import Path

from app.routers import diagnostic_cases
from app.services.capture_quality import CAPTURE_QUALITY_REQUIREMENTS
from app.services.sweetpotato_diagnostics import SWEETPOTATO_VIEW_ORGAN
from app.services.potato_diagnostics import (
    POTATO_VIEW_ORGAN, POTATO_REQUIRED_VIEWS, potato_discovery_leads_for_view,
)
from app.services.diagnostic_differentials import (
    build_structured_differentials, crop_discovery_leads_for_view, LAB_ESCALATION,
)


class MZ151PotatoCaptureTests(unittest.TestCase):
    def test_potato_views_are_namespaced_and_crop_isolated(self):
        self.assertEqual(len(POTATO_VIEW_ORGAN), 14)
        self.assertTrue(all(tag.startswith("potato_") for tag in POTATO_VIEW_ORGAN))
        for other in (diagnostic_cases.VIEW_ORGAN, diagnostic_cases.RICE_VIEW_ORGAN, diagnostic_cases.CASSAVA_VIEW_ORGAN, SWEETPOTATO_VIEW_ORGAN):
            self.assertTrue(set(POTATO_VIEW_ORGAN).isdisjoint(other))
        self.assertIs(diagnostic_cases.CROP_VIEW_ORGAN["potato"], POTATO_VIEW_ORGAN)

    def test_each_potato_view_has_quality_profile(self):
        self.assertTrue(set(POTATO_VIEW_ORGAN).issubset(CAPTURE_QUALITY_REQUIREMENTS))
        for tag, organ in POTATO_VIEW_ORGAN.items():
            profile = CAPTURE_QUALITY_REQUIREMENTS[tag]
            self.assertEqual(profile["organ"], organ)
            self.assertGreater(profile["min_pixels"], 0)
            self.assertGreater(profile["min_sharpness"], 0)
            self.assertGreater(profile["max_glare_ratio"], 0)
            self.assertLess(profile["max_glare_ratio"], 1)

    def test_crop_specific_required_views(self):
        scenarios = [
            ("leaf", "potato_upper_leaf", {"potato_lower_leaf", "potato_leaf_underside", "potato_lesion_closeup"}),
            ("stem", "potato_stem_base", {"potato_stem_cross_section"}),
            ("tuber", "potato_tuber_exterior", {"potato_tuber_cross_section", "potato_tuber_rot_closeup"}),
            ("seed_tuber", "potato_seed_tuber_sprouts", {"potato_tuber_exterior"}),
        ]
        for organ, view, expected in scenarios:
            missing = set(diagnostic_cases._required_views([], [{"view_tag": view, "organ": organ}], "potato"))
            self.assertEqual(missing, expected)

    def test_potato_upload_route_does_not_accept_other_crop_tags(self):
        self.assertNotIn("upper_blade", POTATO_VIEW_ORGAN)
        self.assertNotIn("rice_upper_leaf", POTATO_VIEW_ORGAN)
        self.assertNotIn("cassava_upper_leaf", POTATO_VIEW_ORGAN)
        self.assertNotIn("potato_upper_leaf", diagnostic_cases.VIEW_ORGAN)
        self.assertNotIn("potato_upper_leaf", diagnostic_cases.RICE_VIEW_ORGAN)
        self.assertNotIn("potato_upper_leaf", diagnostic_cases.CASSAVA_VIEW_ORGAN)

    def test_database_constraint_contains_all_crop_views(self):
        paths = [
            "supabase/migrations/202612310006_mz12_3_capture_view_constraint_alignment.sql",
            "supabase/migrations/202612310007_mz13_2_rice_capture_view_tags.sql",
            "supabase/migrations/202612310008_mz14_1_cassava_capture_view_tags.sql",
            "supabase/migrations/202612310009_mz15_1_potato_capture_view_tags.sql",
            "supabase/migrations/202612310010_mz16_1_sweetpotato_capture_view_tags.sql",
        ]
        blocks = []
        for path in paths:
            sql = Path(path).read_text()
            matches = re.findall(r"check\s*\(\s*view_tag\s+in\s*\((.*?)\)\s*\)", sql, re.S)
            self.assertEqual(len(matches), 1, path)
            blocks.extend(matches)
        database_views = set().union(*(set(re.findall(r"'([a-z_]+)'", b)) for b in blocks))
        expected = set(diagnostic_cases.VIEW_ORGAN) | set(diagnostic_cases.RICE_VIEW_ORGAN) | set(diagnostic_cases.CASSAVA_VIEW_ORGAN) | set(POTATO_VIEW_ORGAN) | set(SWEETPOTATO_VIEW_ORGAN)
        self.assertEqual(database_views, expected)


class MZ151PotatoEvidenceTests(unittest.TestCase):
    def test_late_blight_is_oomycete_and_leaf_view_scoped(self):
        leads = potato_discovery_leads_for_view("potato_leaf_underside")
        late = next(x for x in leads if x["card_id"] == "potato:potato-dis-001")
        self.assertEqual(late["category"], "oomycete")
        self.assertIn("humid", late["discriminators"]["for_traits"][0].lower())
        self.assertEqual(late["evidence_status"], "unreviewed")
        self.assertTrue(late["quarantine_flag"])

    def test_blackleg_is_bacterial_complex_not_species_level(self):
        leads = potato_discovery_leads_for_view("potato_stem_base")
        blackleg = next(x for x in leads if x["card_id"] == "potato:potato-dis-003")
        self.assertEqual(blackleg["category"], "bacterial_complex")
        self.assertIn("species", blackleg["source_limitations"].lower())
        self.assertIn("bacterial_complex", LAB_ESCALATION)

    def test_bacterial_wilt_has_tuber_and_vascular_views(self):
        leads = potato_discovery_leads_for_view("potato_tuber_cross_section")
        wilt = next(x for x in leads if x["card_id"] == "potato:potato-dis-004")
        self.assertIn("latent infection", wilt["source_limitations"].lower())
        self.assertIn("potato_stem_cross_section", wilt["required_views"])

    def test_crop_router_and_structured_differentials(self):
        self.assertTrue(crop_discovery_leads_for_view("potato", "potato_upper_leaf"))
        result = build_structured_differentials([], {"growth_stage": "tuber_bulking"}, "potato")
        self.assertEqual(len(result["domains"]["nutrient_deficiency"]), 6)
        self.assertEqual(len(result["domains"]["abiotic_stress"]), 5)
        self.assertEqual(result["diagnostic_authority"], "none_provisional_differential_only")

    def test_unreviewed_potato_claims_never_open_definitive_gate(self):
        packs = [{"diagnostic_release_gate": {"diagnostic_claims_allowed": True}}]
        visual = {"potato:potato-dis-001": {"evidence_status": "validated"}}
        self.assertFalse(diagnostic_cases._diagnostic_release_allowed("potato", packs, visual))
        visual["potato:potato-dis-001"]["evidence_status"] = "unreviewed"
        self.assertFalse(diagnostic_cases._diagnostic_release_allowed("potato", packs, visual))


if __name__ == "__main__":
    unittest.main()
