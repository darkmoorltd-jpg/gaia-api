import re
import unittest
from pathlib import Path

from app.routers import diagnostic_cases
from app.services.capture_quality import CAPTURE_QUALITY_REQUIREMENTS
from app.services.soybean_diagnostics import (
    SOYBEAN_VIEW_ORGAN, SOYBEAN_REQUIRED_VIEWS, soybean_discovery_leads_for_view,
)
from app.services.diagnostic_differentials import build_structured_differentials, crop_discovery_leads_for_view


class MZ171SoybeanCaptureTests(unittest.TestCase):
    def test_fifteen_namespaced_views_and_crop_isolation(self):
        self.assertEqual(len(SOYBEAN_VIEW_ORGAN), 15)
        self.assertTrue(all(tag.startswith("soybean_") for tag in SOYBEAN_VIEW_ORGAN))
        for other in (diagnostic_cases.VIEW_ORGAN, diagnostic_cases.RICE_VIEW_ORGAN,
                      diagnostic_cases.CASSAVA_VIEW_ORGAN, diagnostic_cases.POTATO_VIEW_ORGAN,
                      diagnostic_cases.SWEETPOTATO_VIEW_ORGAN):
            self.assertTrue(set(SOYBEAN_VIEW_ORGAN).isdisjoint(other))
        self.assertIs(diagnostic_cases.CROP_VIEW_ORGAN["soybean"], SOYBEAN_VIEW_ORGAN)

    def test_each_view_has_quality_profile(self):
        self.assertTrue(set(SOYBEAN_VIEW_ORGAN).issubset(CAPTURE_QUALITY_REQUIREMENTS))
        for tag, organ in SOYBEAN_VIEW_ORGAN.items():
            profile=CAPTURE_QUALITY_REQUIREMENTS[tag]
            self.assertEqual(profile["organ"],organ)
            self.assertGreater(profile["min_pixels"],0)
            self.assertGreater(profile["min_sharpness"],0)
            self.assertGreater(profile["max_glare_ratio"],0)
            self.assertLess(profile["max_glare_ratio"],1)

    def test_required_views_by_organ(self):
        cases=[
          ("leaf","soybean_upper_leaf",{"soybean_lower_leaf","soybean_leaf_underside","soybean_leaf_lesion_closeup"}),
          ("root","soybean_root_washed",{"soybean_root_nodules","soybean_whole_plant"}),
          ("pod","soybean_pod_cluster",{"soybean_pod_closeup"}),
          ("stem","soybean_stem_base",{"soybean_stem_cross_section"}),
        ]
        for organ,tag,expected in cases:
            missing=set(diagnostic_cases._required_views([], [{"view_tag":tag,"organ":organ}], "soybean"))
            self.assertEqual(missing,expected)

    def test_foreign_crop_tags_not_in_soybean_namespace(self):
        for tag in ("upper_blade","rice_upper_leaf","cassava_upper_leaf","potato_upper_leaf","sweetpotato_upper_leaf"):
            self.assertNotIn(tag,SOYBEAN_VIEW_ORGAN)

    def test_soybean_rust_and_bacterial_pustule_are_distinct_unranked_leads(self):
        rust=next(x for x in soybean_discovery_leads_for_view("soybean_leaf_underside") if x["card_id"].endswith("dis-001"))
        bacterial=next(x for x in soybean_discovery_leads_for_view("soybean_leaf_underside") if x["card_id"].endswith("dis-002"))
        self.assertEqual(rust["category"],"fungal")
        self.assertEqual(bacterial["category"],"bacterial")
        self.assertEqual(rust["evidence_status"],"unreviewed")
        self.assertTrue(rust["quarantine_flag"])

    def test_virus_is_a_complex_not_visual_species_confirmation(self):
        virus=next(x for x in soybean_discovery_leads_for_view("soybean_upper_leaf") if x["card_id"].endswith("dis-005"))
        self.assertIn("mixed infection",virus["source_limitations"])
        self.assertEqual(virus["category"],"viral")

    def test_nodulation_and_root_disease_leads_are_separate(self):
        leads=soybean_discovery_leads_for_view("soybean_root_nodules")
        self.assertTrue(any(x["category"]=="nutrient_def" for x in leads))
        self.assertFalse(any(x.get("category")=="oomycete" for x in leads))

    def test_structured_differentials_include_soybean_and_phytophthora_escalation(self):
        self.assertTrue(crop_discovery_leads_for_view("soybean","soybean_leaf_underside"))
        result=build_structured_differentials([],{"growth_stage":"R1"},"soybean")
        self.assertEqual(len(result["domains"]["nutrient_deficiency"]),8)
        self.assertEqual(len(result["domains"]["abiotic_stress"]),5)
        self.assertTrue(any("Phytophthora sojae" in " ".join(x["recommended_tests"]) for x in result["laboratory_escalations"]))
        self.assertEqual(result["diagnostic_authority"],"none_provisional_differential_only")

    def test_unreviewed_soybean_claims_never_open_definitive_gate(self):
        packs=[{"diagnostic_release_gate":{"diagnostic_claims_allowed":True}}]
        visual={"soybean:soybean-dis-001":{"evidence_status":"validated"}}
        self.assertFalse(diagnostic_cases._diagnostic_release_allowed("soybean",packs,visual))


class MZ171SoybeanMigrationTests(unittest.TestCase):
    def test_migration_contains_prior_and_soybean_tags(self):
        paths=[
          "supabase/migrations/202612310006_mz12_3_capture_view_constraint_alignment.sql",
          "supabase/migrations/202612310007_mz13_2_rice_capture_view_tags.sql",
          "supabase/migrations/202612310008_mz14_1_cassava_capture_view_tags.sql",
          "supabase/migrations/202612310009_mz15_1_potato_capture_view_tags.sql",
          "supabase/migrations/202612310010_mz16_1_sweetpotato_capture_view_tags.sql",
          "supabase/migrations/202612310011_mz17_1_soybean_capture_view_tags.sql",
        ]
        blocks=[]
        for path in paths:
            sql=Path(path).read_text()
            matches=re.findall(r"check\s*\(\s*view_tag\s+in\s*\((.*?)\)\s*\)",sql,re.S)
            self.assertEqual(len(matches),1,path)
            blocks.extend(matches)
        database_views=set().union(*(set(re.findall(r"'([a-z_]+)'",block)) for block in blocks))
        expected=(set(diagnostic_cases.VIEW_ORGAN)|set(diagnostic_cases.RICE_VIEW_ORGAN)|
          set(diagnostic_cases.CASSAVA_VIEW_ORGAN)|set(diagnostic_cases.POTATO_VIEW_ORGAN)|
          set(diagnostic_cases.SWEETPOTATO_VIEW_ORGAN)|set(SOYBEAN_VIEW_ORGAN))
        self.assertEqual(database_views,expected)


if __name__=="__main__":
    unittest.main()
