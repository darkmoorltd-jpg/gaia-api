import unittest
import re
import json
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException
from app.routers import diagnostic_cases
from app.services.capture_quality import CAPTURE_QUALITY_REQUIREMENTS
from app.services.diagnostic_differentials import build_structured_differentials, crop_discovery_leads_for_view
from app.services.deepseek_vision import run_l5_visual_evidence
from app.services.yam_taxonomy import load_yam_taxonomy_registry, resolve_yam_declaration
from app.services.yam_morphology import load_yam_morphology_reference
from app.services.yam_diagnostics import (
    YAM_SPECIES, YAM_VIEW_ORGAN, YAM_REQUIRED_VIEWS, yam_discovery_leads_for_view,
)


class MZ191YamCaptureTests(unittest.TestCase):
    def test_species_scope_is_explicit_and_includes_unknown(self):
        self.assertIn("Dioscorea rotundata", YAM_SPECIES)
        self.assertIn("Dioscorea alata", YAM_SPECIES)
        self.assertIn("unknown", YAM_SPECIES)

    def test_nineteen_namespaced_views_and_crop_isolation(self):
        self.assertEqual(len(YAM_VIEW_ORGAN), 19)
        self.assertTrue(all(tag.startswith("yam_") for tag in YAM_VIEW_ORGAN))
        for crop in ("maize", "rice", "cassava", "potato", "sweet_potato", "soybean", "groundnut"):
            self.assertTrue(set(YAM_VIEW_ORGAN).isdisjoint(diagnostic_cases.CROP_VIEW_ORGAN[crop]))
        self.assertIs(diagnostic_cases.CROP_VIEW_ORGAN["yam"], YAM_VIEW_ORGAN)

    def test_every_view_has_quality_profile(self):
        self.assertTrue(set(YAM_VIEW_ORGAN).issubset(CAPTURE_QUALITY_REQUIREMENTS))
        for tag, organ in YAM_VIEW_ORGAN.items():
            profile = CAPTURE_QUALITY_REQUIREMENTS[tag]
            self.assertEqual(profile["organ"], organ)
            self.assertGreater(profile["min_pixels"], 0)
            self.assertGreater(profile["min_sharpness"], 0)
            self.assertGreater(profile["max_glare_ratio"], 0)
            self.assertLess(profile["max_glare_ratio"], 1)

    def test_required_views_are_organ_scoped(self):
        expected = {
            "leaf": {"yam_leaf_lower", "yam_leaf_lower", "yam_leaf_lesion_closeup"},
            "tuber": {"yam_tuber_skin_closeup", "yam_tuber_eye_bud"},
            "tuber_flesh": {"yam_tuber_rot_margin", "yam_tuber_cross_section"},
            "root": {"yam_vine_base"},
        }
        for organ, tag in (("leaf","yam_leaf_upper"),("tuber","yam_tuber_whole"),
                           ("tuber_flesh","yam_tuber_cut_surface"),("root","yam_root_system")):
            missing = set(diagnostic_cases._required_views([], [{"view_tag":tag,"organ":organ}], "yam"))
            self.assertEqual(missing, expected[organ])

    def test_draft_claims_are_quarantined_and_species_not_inferred(self):
        leads = yam_discovery_leads_for_view("yam_leaf_upper")
        anthracnose = next(x for x in leads if x["card_id"].endswith("dis-001"))
        virus = next(x for x in leads if x["card_id"].endswith("dis-002"))
        self.assertEqual(anthracnose["evidence_status"], "unreviewed")
        self.assertTrue(anthracnose["quarantine_flag"])
        self.assertIn("species", anthracnose["source_limitations"].lower())
        self.assertEqual(virus["category"], "viral")
        self.assertIn("validated", virus["source_limitations"].lower())

    def test_tuber_rot_and_nematode_claims_are_separate_syndromes(self):
        leads = yam_discovery_leads_for_view("yam_tuber_cross_section")
        ids = {x["card_id"] for x in leads}
        self.assertIn("yam:yam-dis-003", ids)
        self.assertIn("yam:yam-dis-005", ids)
        self.assertIn("yam:yam-dis-004", ids)

    def test_structured_differentials_have_lab_escalations_and_no_authority(self):
        self.assertTrue(crop_discovery_leads_for_view("yam", "yam_tuber_whole"))
        self.assertGreaterEqual(len(yam_discovery_leads_for_view("yam_leaf_upper")), 2)
        result = build_structured_differentials([], {"growth_stage":"tuber_bulking"}, "yam")
        self.assertEqual(len(result["domains"]["nutrient_deficiency"]), 8)
        self.assertEqual(len(result["domains"]["abiotic_stress"]), 5)
        self.assertTrue(any("nematode" in " ".join(x["recommended_tests"]).lower()
                            for x in result["laboratory_escalations"]))
        self.assertEqual(result["diagnostic_authority"], "none_provisional_differential_only")


    def test_migration_contains_all_yam_view_tags(self):
        path = Path("supabase/migrations/202612310013_mz19_1_yam_capture_view_tags.sql")
        sql = path.read_text(encoding="utf-8")
        matches = re.findall(r"check\s*\(\s*view_tag\s+in\s*\((.*?)\)\s*\)", sql, re.S)
        self.assertEqual(len(matches), 1)
        migration_tags = set(re.findall(r"'([a-z_]+)'", matches[0]))
        self.assertTrue(set(YAM_VIEW_ORGAN).issubset(migration_tags))




    def test_morphology_reference_covers_all_required_organs_and_stages(self):
        reference = load_yam_morphology_reference()
        self.assertEqual(reference["milestone"], "MZ-19.4")
        self.assertEqual(reference["status"], "draft_reference_not_taxonomic_identification_or_diagnostic_authority")
        self.assertEqual(
            {x["organ_id"] for x in reference["organs"]},
            {"leaf", "vine_stem", "tuber", "tuber_flesh", "aerial_bulbil", "root_system"},
        )
        self.assertGreaterEqual(len(reference["stages"]), 4)
        for organ in reference["organs"]:
            self.assertGreaterEqual(len(organ["fields"]), 4)
            self.assertGreaterEqual(len(organ["capture"]), 2)
        self.assertIn("single morphological trait", reference["quality_and_interpretation"]["single_trait_rule"])

    def test_morphology_reference_never_claims_species_or_diagnosis(self):
        reference = load_yam_morphology_reference()
        self.assertIn("automatic species identification", reference["policy"]["not_for"])
        self.assertIn("disease diagnosis", reference["policy"]["not_for"])
        self.assertEqual(reference["quality_and_interpretation"]["allowed_output"],
                         "structured observations, missing-view prompts, and curator review queue")
        self.assertEqual(reference["quality_and_interpretation"]["disallowed_output"],
                         "species prediction, disease prediction, or treatment recommendation")
        self.assertTrue(reference["capture_protocol"]["metadata_required"])

    def test_morphology_reference_source_integrity(self):
        reference = load_yam_morphology_reference()
        source_ids = {source["source_id"] for source in reference["sources"]}
        for item in reference["comparative_notes"]:
            self.assertTrue(set(item["source_refs"]).issubset(source_ids))
        self.assertTrue(all(source["url"].startswith("https://") for source in reference["sources"]))

    def test_morphology_reference_endpoint_is_registered(self):
        from app.routers.yam_morphology import router
        routes = {route.path for route in router.routes}
        self.assertIn("/yam/morphology/reference", routes)

    def test_taxonomy_registry_captures_competing_rotundata_treatments(self):
        resolved = resolve_yam_declaration("Dioscorea rotundata")
        self.assertEqual(resolved["concept_id"], "yam.guinea_yam.rotundata_group")
        self.assertEqual(
            resolved["accepted_name_by_backbone"]["powo_kew"],
            "Dioscorea cayenensis subsp. rotundata",
        )
        self.assertEqual(
            resolved["accepted_name_by_backbone"]["eppo"],
            "Dioscorea rotundata",
        )
        self.assertIn("competing", resolved["scope_note"].lower())

    def test_taxonomy_registry_resolves_all_farmer_options_without_image_claim(self):
        registry = load_yam_taxonomy_registry()
        self.assertEqual(registry["status"], "draft_taxonomy_registry_not_expert_approved")
        for declared in YAM_SPECIES:
            result = resolve_yam_declaration(declared)
            self.assertIsNotNone(result, declared)
            self.assertEqual(result["declared_name"], declared)
            self.assertTrue(result["concept_id"].startswith("yam."))
            self.assertIn("source_refs", result)
        self.assertEqual(resolve_yam_declaration("Dioscorea alata")["concept_id"], "yam.water_yam.alata")
        self.assertEqual(resolve_yam_declaration("unknown")["concept_id"], "yam.unresolved.dioscorea")
        self.assertIsNone(resolve_yam_declaration("yam"))

    def test_taxonomy_registry_sources_are_resolvable_and_versioned(self):
        registry = load_yam_taxonomy_registry()
        source_ids = {source["source_id"] for source in registry["sources"]}
        for record in registry["records"]:
            self.assertTrue(set(record["source_refs"]).issubset(source_ids))
            self.assertIn("accepted_name_by_backbone", record)
            self.assertIn("scope_note", record)
        self.assertTrue(all(source["url"].startswith("https://") for source in registry["sources"]))

    def test_species_registration_requires_a_declared_value_for_yam(self):
        for species in YAM_SPECIES:
            self.assertEqual(diagnostic_cases._validate_yam_species("yam", species), species)
        with self.assertRaises(HTTPException) as missing:
            diagnostic_cases._validate_yam_species("yam", None)
        self.assertEqual(missing.exception.status_code, 422)
        with self.assertRaises(HTTPException):
            diagnostic_cases._validate_yam_species("yam", "Dioscorea fictionalensis")
        self.assertIsNone(diagnostic_cases._validate_yam_species("maize", None))
        with self.assertRaises(HTTPException):
            diagnostic_cases._validate_yam_species("maize", "Dioscorea alata")

    def test_species_migration_has_nullable_legacy_compatibility_and_allowlist(self):
        path = Path("supabase/migrations/202612310014_mz19_2_yam_species_case_metadata.sql")
        sql = path.read_text(encoding="utf-8")
        self.assertIn("add column if not exists yam_species text", sql.lower())
        self.assertIn("yam_species is null", sql.lower())
        for species in YAM_SPECIES:
            self.assertIn(species, sql)


    def test_declared_species_is_context_only_for_visual_evidence(self):
        class Response:
            def raise_for_status(self):
                return None
            def json(self):
                return {"usage": {}, "choices": [{"message": {"content": json.dumps({"observations": [{
                    "card_id": "yam:test", "evidence_for": ["Visible leaf mottling"],
                    "evidence_against": [], "insufficient": False, "reason": "Visible pattern only"
                }]})}}]}
        candidate = {"card_id": "yam:test", "common_name": "draft yam syndrome",
                     "category": "viral", "discriminators": {"for_traits": ["mosaic"]}}
        with patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test-key"}), patch(
            "app.services.deepseek_vision.requests.post", return_value=Response()
        ) as post:
            result = run_l5_visual_evidence(
                image_bytes=b"fake-image", crop_key="yam", growth_stage="TUBER_BULKING",
                view_tag="yam_leaf_upper", region_code="NG", candidates=[candidate],
                yam_species="Dioscorea rotundata",
            )
        self.assertEqual(result["observations"][0]["card_id"], "yam:test")
        prompt = post.call_args.kwargs["json"]["messages"][1]["content"][1]["text"]
        self.assertIn("Dioscorea rotundata", prompt)
        self.assertIn("Farmer-declared metadata only", prompt)
        self.assertIn("Do not identify, verify, or infer species", prompt)

    def test_yam_can_never_open_definitive_diagnostic_gate(self):
        packs = [{"diagnostic_release_gate":{"diagnostic_claims_allowed":True}}]
        visual = {"yam:yam-dis-001":{"evidence_status":"validated"}}
        self.assertFalse(diagnostic_cases._diagnostic_release_allowed("yam", packs, visual))


if __name__ == "__main__":
    unittest.main()
