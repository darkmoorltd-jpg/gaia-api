import json
import re
import unittest
from pathlib import Path

from app.routers import diagnostic_cases
from app.services.capture_quality import CAPTURE_QUALITY_REQUIREMENTS
from app.services.diagnostic_differentials import crop_discovery_leads_for_view, build_structured_differentials
from app.services.eggplant_diagnostics import EGGPLANT_VIEW_ORGAN, EGGPLANT_REQUIRED_VIEWS, eggplant_discovery_leads_for_view


class MZ221EggplantCaptureTests(unittest.TestCase):
    def test_nineteen_views_are_namespaced_and_isolated(self):
        self.assertEqual(len(EGGPLANT_VIEW_ORGAN), 19)
        self.assertTrue(all(tag.startswith("eggplant_") for tag in EGGPLANT_VIEW_ORGAN))
        for crop in ("maize", "rice", "cassava", "potato", "sweet_potato", "soybean", "groundnut", "yam", "tomato", "pepper"):
            self.assertTrue(set(EGGPLANT_VIEW_ORGAN).isdisjoint(diagnostic_cases.CROP_VIEW_ORGAN[crop]))
        self.assertIs(diagnostic_cases.CROP_VIEW_ORGAN["eggplant"], EGGPLANT_VIEW_ORGAN)

    def test_each_view_has_quality_profile(self):
        for tag, organ in EGGPLANT_VIEW_ORGAN.items():
            profile = CAPTURE_QUALITY_REQUIREMENTS[tag]
            self.assertEqual(profile["organ"], organ)
            self.assertGreater(profile["min_pixels"], 0)
            self.assertGreater(profile["min_sharpness"], 0)
            self.assertGreater(profile["max_glare_ratio"], 0)
            self.assertLess(profile["max_glare_ratio"], 1)

    def test_required_views_are_eggplant_scoped(self):
        for required in EGGPLANT_REQUIRED_VIEWS.values():
            self.assertTrue(required)
            self.assertTrue(set(required).issubset(EGGPLANT_VIEW_ORGAN))

    def test_discovery_leads_are_crop_scoped_and_quarantined(self):
        leads = eggplant_discovery_leads_for_view("eggplant_fruit_lesion_closeup")
        self.assertTrue(leads)
        self.assertTrue(all(row["card_id"].startswith("eggplant:") for row in leads))
        self.assertTrue(crop_discovery_leads_for_view("eggplant", "eggplant_fruit_lesion_closeup"))
        self.assertFalse(crop_discovery_leads_for_view("pepper", "eggplant_fruit_lesion_closeup"))
        for lead in leads:
            if lead.get("category") == "pest":
                self.assertTrue(lead["quarantine_flag"])
                self.assertIn("species", lead["source_limitations"].lower())

    def test_bundle_counts_and_draft_release_policy(self):
        bundle = json.loads(Path("data/eggplant/mz22_1_eggplant_claim_packet_bundle_v1.0.0-draft.json").read_text())
        self.assertEqual(bundle["status"], "draft_unreviewed_discovery_leads_not_diagnostic_authority")
        self.assertEqual(len(bundle["disease_claim_packets"]), 8)
        self.assertEqual(len(bundle["nutrient_discovery_leads"]), 8)
        self.assertEqual(len(bundle["abiotic_stress_leads"]), 6)
        self.assertEqual(len(bundle["pest_discovery_leads"]), 6)
        self.assertFalse(bundle["release_policy"]["treatment_authority"])
        self.assertEqual(build_structured_differentials([], {}, "eggplant")["diagnostic_authority"], "none_provisional_differential_only")

    def test_pepper_and_eggplant_discovery_branches_both_remain_active(self):
        for crop, prefix in (("pepper", "pepper:"), ("eggplant", "eggplant:")):
            result = build_structured_differentials([], {}, crop)
            ids = [item["card_id"] for group in result["domains"].values() for item in group]
            self.assertTrue(any(card_id.startswith(prefix) for card_id in ids), crop)

    def test_migration_preserves_existing_and_adds_eggplant_tags(self):
        sql = Path("supabase/migrations/202612310023_mz22_1_eggplant_capture_view_tags.sql").read_text()
        match = re.search(r"check\s*\(\s*view_tag\s+in\s*\((.*?)\)\s*\)", sql, re.S)
        self.assertIsNotNone(match)
        tags = set(re.findall(r"'([a-z_]+)'", match.group(1)))
        self.assertTrue(set(EGGPLANT_VIEW_ORGAN).issubset(tags))
        self.assertIn("pepper_whole_plant", tags)
        self.assertIn("upper_blade", tags)


if __name__ == "__main__":
    unittest.main()
