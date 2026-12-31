import json
import unittest
from pathlib import Path

from app.routers import diagnostic_cases
from app.services.capture_quality import CAPTURE_QUALITY_REQUIREMENTS
from app.services.diagnostic_differentials import crop_discovery_leads_for_view, build_structured_differentials
from app.services.pepper_diagnostics import PEPPER_VIEW_ORGAN, PEPPER_REQUIRED_VIEWS, pepper_discovery_leads_for_view


class MZ211PepperCaptureTests(unittest.TestCase):
    def test_eighteen_pepper_views_are_namespaced_and_isolated(self):
        self.assertEqual(len(PEPPER_VIEW_ORGAN), 18)
        self.assertTrue(all(tag.startswith("pepper_") for tag in PEPPER_VIEW_ORGAN))
        for crop in ("maize","rice","cassava","potato","sweet_potato","soybean","groundnut","yam","tomato"):
            self.assertTrue(set(PEPPER_VIEW_ORGAN).isdisjoint(diagnostic_cases.CROP_VIEW_ORGAN[crop]))
        self.assertIs(diagnostic_cases.CROP_VIEW_ORGAN["pepper"], PEPPER_VIEW_ORGAN)

    def test_each_view_has_quality_profile(self):
        for tag, organ in PEPPER_VIEW_ORGAN.items():
            profile = CAPTURE_QUALITY_REQUIREMENTS[tag]
            self.assertEqual(profile["organ"], organ)
            self.assertGreater(profile["min_pixels"], 0)
            self.assertGreater(profile["min_sharpness"], 0)
            self.assertGreater(profile["max_glare_ratio"], 0)
            self.assertLess(profile["max_glare_ratio"], 1)

    def test_required_views_only_use_pepper_tags(self):
        for organ, required in PEPPER_REQUIRED_VIEWS.items():
            self.assertTrue(required)
            self.assertTrue(set(required).issubset(PEPPER_VIEW_ORGAN))
        self.assertIn("pepper_calyx_attachment", PEPPER_REQUIRED_VIEWS["fruit"])

    def test_claims_are_quarantined_and_crop_scoped(self):
        leads = pepper_discovery_leads_for_view("pepper_leaf_lesion_closeup")
        self.assertTrue(leads)
        self.assertTrue(all(row["card_id"].startswith("pepper:") for row in leads))
        self.assertTrue(all(row["quarantine_flag"] for row in leads))
        self.assertTrue(crop_discovery_leads_for_view("pepper", "pepper_fruit_lesion_closeup"))
        self.assertFalse(crop_discovery_leads_for_view("tomato", "pepper_fruit_lesion_closeup"))

    def test_bundle_integrity_and_draft_limits(self):
        path = Path("data/pepper/mz21_1_pepper_claim_packet_bundle_v1.0.0-draft.json")
        bundle = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(bundle["status"], "draft_unreviewed_discovery_leads_not_diagnostic_authority")
        self.assertEqual(len(bundle["disease_claim_packets"]), 8)
        self.assertEqual(len(bundle["nutrient_discovery_leads"]), 8)
        self.assertEqual(len(bundle["abiotic_stress_leads"]), 6)
        self.assertEqual(len(bundle["pest_discovery_leads"]), 5)
        self.assertTrue(all(set(row["views"]).issubset(PEPPER_VIEW_ORGAN) for row in bundle["disease_claim_packets"]))
        self.assertIn("species is farmer-declared metadata", bundle["identity_policy"])

    def test_pest_leads_are_quarantined_and_do_not_claim_species(self):
        leads = pepper_discovery_leads_for_view("pepper_flower_cluster")
        self.assertTrue(any(row["category"] == "pest" for row in leads))
        for row in leads:
            if row["category"] == "pest":
                self.assertTrue(row["quarantine_flag"])
                self.assertEqual(row["evidence_status"], "draft")
                self.assertIn("species", row["source_limitations"].lower())

    def test_release_gate_is_not_promoted(self):
        result = build_structured_differentials([], {"growth_stage": "fruiting"}, "pepper")
        self.assertEqual(result["diagnostic_authority"], "none_provisional_differential_only")

    def test_migration_contains_every_pepper_tag(self):
        sql = Path("supabase/migrations/202612310017_mz21_1_pepper_capture_view_tags.sql").read_text(encoding="utf-8")
        import re
        match = re.search(r"check\s*\(\s*view_tag\s+in\s*\((.*?)\)\s*\)", sql, re.S)
        self.assertIsNotNone(match)
        tags = set(re.findall(r"'([a-z_]+)'", match.group(1)))
        self.assertTrue(set(PEPPER_VIEW_ORGAN).issubset(tags))


if __name__ == "__main__":
    unittest.main()
