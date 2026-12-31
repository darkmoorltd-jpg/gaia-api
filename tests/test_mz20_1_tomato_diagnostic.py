import json
import unittest
from pathlib import Path

from app.routers import diagnostic_cases
from app.services.capture_quality import CAPTURE_QUALITY_REQUIREMENTS
from app.services.diagnostic_differentials import build_structured_differentials, crop_discovery_leads_for_view
from app.services.tomato_diagnostics import (
    TOMATO_VIEW_ORGAN, TOMATO_REQUIRED_VIEWS, TOMATO_DISEASE_VIEWS,
    tomato_discovery_leads_for_view,
)


class MZ201TomatoCaptureTests(unittest.TestCase):
    def test_eighteen_tomato_views_are_namespaced_and_isolated(self):
        self.assertEqual(len(TOMATO_VIEW_ORGAN), 18)
        self.assertTrue(all(tag.startswith("tomato_") for tag in TOMATO_VIEW_ORGAN))
        for crop in ("maize","rice","cassava","potato","sweet_potato","soybean","groundnut","yam"):
            self.assertTrue(set(TOMATO_VIEW_ORGAN).isdisjoint(diagnostic_cases.CROP_VIEW_ORGAN[crop]))
        self.assertIs(diagnostic_cases.CROP_VIEW_ORGAN["tomato"], TOMATO_VIEW_ORGAN)

    def test_every_tomato_view_has_quality_profile(self):
        for tag, organ in TOMATO_VIEW_ORGAN.items():
            profile=CAPTURE_QUALITY_REQUIREMENTS[tag]
            self.assertEqual(profile["organ"],organ)
            self.assertGreater(profile["min_pixels"],0)
            self.assertGreater(profile["min_sharpness"],0)
            self.assertGreater(profile["max_glare_ratio"],0)
            self.assertLess(profile["max_glare_ratio"],1)

    def test_required_views_are_organ_scoped(self):
        expected={
            "leaf":{"tomato_upper_leaf","tomato_lower_leaf","tomato_leaf_underside"},
            "fruit":{"tomato_green_fruit_cluster","tomato_ripe_fruit","tomato_fruit_lesion_closeup"},
            "stem":{"tomato_stem_base_external","tomato_stem_cross_section"},
            "root":{"tomato_root_washed","tomato_stem_base_external"},
        }
        for organ,tag in (("leaf","tomato_upper_leaf"),("fruit","tomato_green_fruit_cluster"),
                          ("stem","tomato_stem_base_external"),("root","tomato_root_washed")):
            self.assertEqual(set(diagnostic_cases._required_views([], [{"view_tag":tag,"organ":organ}], "tomato")), expected[organ])

    def test_disease_leads_are_quarantined_and_crop_scoped(self):
        leads=tomato_discovery_leads_for_view("tomato_leaf_lesion_closeup")
        self.assertTrue(leads)
        self.assertTrue(all(x["card_id"].startswith("tomato:") for x in leads))
        self.assertTrue(all(x["evidence_status"]=="unreviewed" and x["quarantine_flag"] for x in leads if "TOM-DIS" in x["card_id"]))
        self.assertTrue(any("bacterial" in x["common_name"].lower() for x in tomato_discovery_leads_for_view("tomato_stem_base_external")))
        self.assertTrue(crop_discovery_leads_for_view("tomato","tomato_fruit_lesion_closeup"))

    def test_bundle_sources_and_claim_views_are_integral(self):
        path=Path("data/tomato/mz20_1_tomato_claim_packet_bundle_v1.0.0-draft.json")
        bundle=json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(bundle["status"],"draft_unreviewed_discovery_leads_not_diagnostic_authority")
        source_ids={x["source_id"] for x in bundle["sources"]}
        for claim in bundle["disease_claim_packets"]:
            self.assertTrue(set(claim["sources"]).issubset(source_ids))
            self.assertTrue(set(claim["views"]).issubset(TOMATO_VIEW_ORGAN))
        self.assertEqual(len(bundle["disease_claim_packets"]),10)
        self.assertEqual(len(bundle["nutrient_discovery_leads"]),8)
        self.assertEqual(len(bundle["abiotic_stress_leads"]),5)

    def test_release_gate_remains_closed_for_tomato(self):
        self.assertFalse(diagnostic_cases._diagnostic_release_allowed("tomato", [{"diagnostic_release_gate":{"diagnostic_claims_allowed":True}}], {"x":{"evidence_status":"validated"}}))
        result=build_structured_differentials([],{"growth_stage":"fruiting"},"tomato")
        self.assertEqual(result["diagnostic_authority"],"none_provisional_differential_only")
        escalation_text=" ".join(" ".join(x.get("recommended_tests",[])) for x in result["laboratory_escalations"]).lower()
        self.assertIn("ralstonia",escalation_text)
        self.assertIn("nematology",escalation_text)

    def test_migration_contains_all_tomato_tags(self):
        sql=Path("supabase/migrations/202612310016_mz20_1_tomato_capture_view_tags.sql").read_text(encoding="utf-8")
        import re
        matches=re.findall(r"check\s*\(\s*view_tag\s+in\s*\((.*?)\)\s*\)",sql,re.S)
        self.assertEqual(len(matches),1)
        tags=set(re.findall(r"'([a-z_]+)'",matches[0]))
        self.assertTrue(set(TOMATO_VIEW_ORGAN).issubset(tags))


if __name__ == "__main__":
    unittest.main()
