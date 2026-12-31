import json
import re
import unittest
from pathlib import Path

from app.routers import diagnostic_cases
from app.services.capture_quality import CAPTURE_QUALITY_REQUIREMENTS
from app.services.groundnut_diagnostics import (
    GROUNDNUT_VIEW_ORGAN, GROUNDNUT_REQUIRED_VIEWS, groundnut_discovery_leads_for_view,
)
from app.services.diagnostic_differentials import build_structured_differentials, crop_discovery_leads_for_view


class MZ181GroundnutCaptureTests(unittest.TestCase):
    def test_seventeen_namespaced_views_and_crop_isolation(self):
        self.assertEqual(len(GROUNDNUT_VIEW_ORGAN), 17)
        self.assertTrue(all(tag.startswith("groundnut_") for tag in GROUNDNUT_VIEW_ORGAN))
        for other in (diagnostic_cases.VIEW_ORGAN, diagnostic_cases.RICE_VIEW_ORGAN,
                      diagnostic_cases.CASSAVA_VIEW_ORGAN, diagnostic_cases.POTATO_VIEW_ORGAN,
                      diagnostic_cases.SWEETPOTATO_VIEW_ORGAN, diagnostic_cases.CROP_VIEW_ORGAN["soybean"]):
            self.assertTrue(set(GROUNDNUT_VIEW_ORGAN).isdisjoint(other))
        self.assertIs(diagnostic_cases.CROP_VIEW_ORGAN["groundnut"], GROUNDNUT_VIEW_ORGAN)

    def test_each_view_has_quality_profile(self):
        self.assertTrue(set(GROUNDNUT_VIEW_ORGAN).issubset(CAPTURE_QUALITY_REQUIREMENTS))
        for tag, organ in GROUNDNUT_VIEW_ORGAN.items():
            profile = CAPTURE_QUALITY_REQUIREMENTS[tag]
            self.assertEqual(profile["organ"], organ)
            self.assertGreater(profile["min_pixels"], 0)
            self.assertGreater(profile["min_sharpness"], 0)
            self.assertGreater(profile["max_glare_ratio"], 0)
            self.assertLess(profile["max_glare_ratio"], 1)

    def test_required_views_are_organ_scoped(self):
        cases = [
            ("leaf", "groundnut_upper_leaf", {"groundnut_lower_leaf","groundnut_leaf_underside","groundnut_leaf_lesion_closeup"}),
            ("root", "groundnut_root_system", {"groundnut_root_nodules","groundnut_whole_plant"}),
            ("peg", "groundnut_peg_attachment", {"groundnut_peg_closeup","groundnut_pod_cluster"}),
            ("pod", "groundnut_pod_cluster", {"groundnut_pod_shell_closeup"}),
            ("kernel", "groundnut_kernel_closeup", {"groundnut_pod_shell_closeup"}),
        ]
        for organ, tag, expected in cases:
            missing = set(diagnostic_cases._required_views([], [{"view_tag":tag,"organ":organ}], "groundnut"))
            self.assertEqual(missing, expected)

    def test_foreign_crop_tags_are_not_groundnut_tags(self):
        for tag in ("upper_blade","rice_upper_leaf","cassava_upper_leaf","potato_upper_leaf",
                    "sweetpotato_upper_leaf","soybean_upper_leaf"):
            self.assertNotIn(tag, GROUNDNUT_VIEW_ORGAN)

    def test_draft_packets_and_safety_boundaries(self):
        rosette = next(x for x in groundnut_discovery_leads_for_view("groundnut_upper_leaf") if x["card_id"].endswith("dis-001"))
        self.assertEqual(rosette["category"], "viral")
        self.assertIn("multi-agent", rosette["source_limitations"])
        aflatoxin = next(x for x in groundnut_discovery_leads_for_view("groundnut_kernel_closeup") if x["card_id"].endswith("dis-006"))
        self.assertTrue(aflatoxin["mycotoxin_risk"])
        self.assertIn("aflatoxin", aflatoxin["source_limitations"].lower())
        self.assertEqual(aflatoxin["evidence_status"], "unreviewed")

    def test_leaf_spots_and_rust_are_separate_unranked_leads(self):
        leads = groundnut_discovery_leads_for_view("groundnut_leaf_underside")
        ids = {x["card_id"] for x in leads}
        self.assertIn("groundnut:groundnut-dis-002", ids)
        self.assertIn("groundnut:groundnut-dis-003", ids)
        self.assertIn("groundnut:groundnut-dis-004", ids)
        self.assertTrue(all(x["evidence_status"] == "unreviewed" for x in leads if x["card_id"].startswith("groundnut:groundnut-dis-")))

    def test_groundnut_structured_differentials_and_escalations(self):
        self.assertTrue(crop_discovery_leads_for_view("groundnut", "groundnut_peg_attachment"))
        result = build_structured_differentials([], {"growth_stage":"pod_fill"}, "groundnut")
        self.assertEqual(len(result["domains"]["nutrient_deficiency"]), 8)
        self.assertEqual(len(result["domains"]["abiotic_stress"]), 5)
        self.assertTrue(any("aflatoxin quantification" in " ".join(x["recommended_tests"]).lower() for x in result["laboratory_escalations"]))
        self.assertEqual(result["diagnostic_authority"], "none_provisional_differential_only")

    def test_groundnut_claims_never_open_definitive_gate(self):
        packs = [{"diagnostic_release_gate":{"diagnostic_claims_allowed":True}}]
        visual = {"groundnut:groundnut-dis-001":{"evidence_status":"validated"}}
        self.assertFalse(diagnostic_cases._diagnostic_release_allowed("groundnut", packs, visual))


class MZ181GroundnutMigrationTests(unittest.TestCase):
    def test_migration_preserves_existing_tags_and_adds_groundnut(self):
        paths = [
            "supabase/migrations/202612310006_mz12_3_capture_view_constraint_alignment.sql",
            "supabase/migrations/202612310007_mz13_2_rice_capture_view_tags.sql",
            "supabase/migrations/202612310008_mz14_1_cassava_capture_view_tags.sql",
            "supabase/migrations/202612310009_mz15_1_potato_capture_view_tags.sql",
            "supabase/migrations/202612310010_mz16_1_sweetpotato_capture_view_tags.sql",
            "supabase/migrations/202612310011_mz17_1_soybean_capture_view_tags.sql",
            "supabase/migrations/202612310012_mz18_1_groundnut_capture_view_tags.sql",
        ]
        blocks = []
        for path in paths:
            sql = Path(path).read_text()
            matches = re.findall(r"check\\s*\\(\\s*view_tag\\s+in\\s*\\((.*?)\\)\\s*\\)", sql, re.S)
            self.assertEqual(len(matches), 1, path)
            blocks.extend(matches)
        database_views = set().union(*(set(re.findall(r"'([a-z_]+)'", block)) for block in blocks))
        expected = (set(diagnostic_cases.VIEW_ORGAN) | set(diagnostic_cases.RICE_VIEW_ORGAN)
                    | set(diagnostic_cases.CASSAVA_VIEW_ORGAN) | set(diagnostic_cases.POTATO_VIEW_ORGAN)
                    | set(diagnostic_cases.SWEETPOTATO_VIEW_ORGAN)
                    | set(diagnostic_cases.CROP_VIEW_ORGAN["soybean"]) | set(GROUNDNUT_VIEW_ORGAN))
        self.assertEqual(database_views, expected)


if __name__ == "__main__":
    unittest.main()
