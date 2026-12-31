import io
import os
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw
from fastapi import HTTPException, FastAPI
from fastapi.testclient import TestClient

from app.routers import diagnostic_cases
from app.services.capture_quality import CAPTURE_QUALITY_REQUIREMENTS, compute_quality
from app.services.diagnostic_differentials import build_structured_differentials, maize_discovery_leads_for_view, rice_discovery_leads_for_view



class MZ123HttpCaseFlowTests(unittest.TestCase):
    def test_create_upload_retrieve_and_analyze_case_over_http(self):
        app = FastAPI()
        app.include_router(diagnostic_cases.router)
        client = TestClient(app)
        user_id = "11111111-1111-4111-8111-111111111111"
        case_id = "22222222-2222-4222-8222-222222222222"
        case_row = {"id": case_id, "owner_user_id": user_id, "crop_key": "maize", "growth_stage": "V4_V8", "region_code": "NG", "field_context": {}, "status": "open", "created_at": "2026-12-31T00:00:00Z"}
        stored_rows = []
        object_store = {}

        def db_get(path, params):
            if path == "gaia_diagnostic_case_images":
                return list(stored_rows)
            return []

        def db_post(path, payload):
            if path == "gaia_diagnostic_cases":
                return {**case_row, **payload, "created_at": "2026-12-31T00:00:00Z"}
            row = dict(payload)
            stored_rows.append(row)
            return row

        def upload_object(path, contents, mime):
            object_store[path] = contents

        def download_object(path):
            return object_store[path]

        candidates = [{
            "card_id": "maize:gls", "common_name": "Gray leaf spot",
            "category": "fungal", "evidence_status": "unreviewed",
            "source_refs": ["SRC-GLS"],
        }]
        observation = {"observations": [{
            "card_id": "maize:gls", "evidence_for": ["elongated lesions"],
            "evidence_against": [], "insufficient": False,
        }]}

        with patch.object(diagnostic_cases, "_assert_engine_enabled"), \
             patch.object(diagnostic_cases, "_identity", return_value=user_id), \
             patch.object(diagnostic_cases, "_owned_case", return_value=case_row), \
             patch.object(diagnostic_cases, "_db_get", side_effect=db_get), \
             patch.object(diagnostic_cases, "_db_post", side_effect=db_post), \
             patch.object(diagnostic_cases, "_db_patch", return_value=[{"id": case_id}]), \
             patch.object(diagnostic_cases, "_upload_object", side_effect=upload_object), \
             patch.object(diagnostic_cases, "_download_object", side_effect=download_object), \
             patch.object(diagnostic_cases, "compute_quality", return_value={"ok": True}), \
             patch.object(diagnostic_cases, "build_candidate_pack", return_value={"candidates": candidates, "candidate_count": 1, "diagnostic_release_gate": {"diagnostic_claims_allowed": False}}), \
             patch.object(diagnostic_cases, "run_l5_visual_evidence", return_value=observation), \
             patch.object(diagnostic_cases, "deduct_scan", return_value=3):
            created = client.post("/diagnostic-cases", data={"crop_key": "maize"}, headers={"Authorization": "Bearer test"})
            self.assertEqual(created.status_code, 201)
            self.assertEqual(created.json()["case_id"], case_id)

            views = ["upper_blade", "underside_shade", "lower_leaf", "upper_whorl", "whole_plant"]
            for index, view in enumerate(views):
                image = Image.new("RGB", (512, 512), (60 + index * 30, 120, 70))
                buffer = io.BytesIO()
                image.save(buffer, format="JPEG")
                response = client.post(
                    f"/diagnostic-cases/{case_id}/images",
                    data={"view_tag": view},
                    files={"image": (f"{view}.jpg", buffer.getvalue(), "image/jpeg")},
                    headers={"Authorization": "Bearer test"},
                )
                self.assertEqual(response.status_code, 201, response.text)
                self.assertEqual(response.json()["view_tag"], view)

            retrieved = client.get(f"/diagnostic-cases/{case_id}", headers={"Authorization": "Bearer test"})
            self.assertEqual(retrieved.status_code, 200)
            self.assertEqual(len(retrieved.json()["images"]), 5)
            self.assertEqual(len(object_store), 5)

            analyzed = client.post(f"/diagnostic-cases/{case_id}/analyze", headers={"Authorization": "Bearer test"})
            self.assertEqual(analyzed.status_code, 200, analyzed.text)
            payload = analyzed.json()
            self.assertEqual(payload["status"], "completed")
            self.assertEqual(payload["diagnostic_status"], "provisional_triage")
            self.assertEqual(payload["image_count"], 5)
            self.assertEqual(payload["visual_evidence"][0]["source_refs"], ["SRC-GLS"])
            self.assertFalse(payload["release_gate"]["diagnostic_claims_allowed"])
            self.assertTrue(payload["release_gate"]["draft_differential_leads_present"])


    def test_rice_case_rejects_maize_view_tags_at_upload_boundary(self):
        app = FastAPI()
        app.include_router(diagnostic_cases.router)
        client = TestClient(app)
        case = {"id": "22222222-2222-4222-8222-222222222222", "owner_user_id": "11111111-1111-4111-8111-111111111111", "crop_key": "rice", "status": "open"}
        with patch.object(diagnostic_cases, "_assert_engine_enabled"), \
             patch.object(diagnostic_cases, "_identity", return_value=case["owner_user_id"]), \
             patch.object(diagnostic_cases, "_owned_case", return_value=case):
            response = client.post(
                f"/diagnostic-cases/{case['id']}/images",
                data={"view_tag": "upper_blade"},
                files={"image": ("leaf.jpg", b"not-an-image", "image/jpeg")},
                headers={"Authorization": "Bearer test"},
            )
        self.assertEqual(response.status_code, 422)
        self.assertIn("for this crop", response.text)


class MZ123CaptureMatrixTests(unittest.TestCase):
    def test_case_image_database_constraint_covers_every_supported_capture_view(self):
        from pathlib import Path
        import re
        migration = Path("supabase/migrations/202612310006_mz12_3_capture_view_constraint_alignment.sql").read_text()
        rice_migration = Path("supabase/migrations/202612310007_mz13_2_rice_capture_view_tags.sql").read_text()
        cassava_migration = Path("supabase/migrations/202612310008_mz14_1_cassava_capture_view_tags.sql").read_text()
        potato_migration = Path("supabase/migrations/202612310009_mz15_1_potato_capture_view_tags.sql").read_text()
        sweetpotato_migration = Path("supabase/migrations/202612310010_mz16_1_sweetpotato_capture_view_tags.sql").read_text()
        soybean_migration = Path("supabase/migrations/202612310011_mz17_1_soybean_capture_view_tags.sql").read_text()
        groundnut_migration = Path("supabase/migrations/202612310012_mz18_1_groundnut_capture_view_tags.sql").read_text()
        yam_migration = Path("supabase/migrations/202612310013_mz19_1_yam_capture_view_tags.sql").read_text()
        tomato_migration = Path("supabase/migrations/202612310016_mz20_1_tomato_capture_view_tags.sql").read_text()
        pepper_migration = Path("supabase/migrations/202612310017_mz21_1_pepper_capture_view_tags.sql").read_text()
        eggplant_migration = Path("supabase/migrations/202612310023_mz22_1_eggplant_capture_view_tags.sql").read_text()
        mz23_migration = Path("supabase/migrations/202612310024_mz23_cocoa_millet_sorghum_capture_views.sql").read_text()
        matches = re.findall(r"check\s*\(\s*view_tag\s+in\s*\((.*?)\)\s*\)", migration + "\n" + rice_migration + "\n" + cassava_migration + "\n" + potato_migration + "\n" + sweetpotato_migration + "\n" + soybean_migration + "\n" + groundnut_migration + "\n" + yam_migration + "\n" + tomato_migration + "\n" + pepper_migration + "\n" + eggplant_migration + "\n" + mz23_migration, re.S)
        self.assertEqual(len(matches), 12, "Could not locate all twelve crop view_tag constraints")
        database_views = set().union(*(set(re.findall(r"'([a-z_]+)'", match)) for match in matches))
        from app.services.cassava_diagnostics import CASSAVA_VIEW_ORGAN
        from app.services.potato_diagnostics import POTATO_VIEW_ORGAN
        from app.services.sweetpotato_diagnostics import SWEETPOTATO_VIEW_ORGAN
        from app.services.soybean_diagnostics import SOYBEAN_VIEW_ORGAN
        from app.services.groundnut_diagnostics import GROUNDNUT_VIEW_ORGAN
        from app.services.yam_diagnostics import YAM_VIEW_ORGAN
        from app.services.tomato_diagnostics import TOMATO_VIEW_ORGAN
        from app.services.pepper_diagnostics import PEPPER_VIEW_ORGAN
        from app.services.eggplant_diagnostics import EGGPLANT_VIEW_ORGAN
        from app.services.cocoa_diagnostics import CROP_VIEW_ORGAN as COCOA_VIEW_ORGAN
        from app.services.millet_diagnostics import CROP_VIEW_ORGAN as MILLET_VIEW_ORGAN
        from app.services.sorghum_diagnostics import CROP_VIEW_ORGAN as SORGHUM_VIEW_ORGAN
        expected_views = set(diagnostic_cases.VIEW_ORGAN) | set(diagnostic_cases.RICE_VIEW_ORGAN) | set(CASSAVA_VIEW_ORGAN) | set(POTATO_VIEW_ORGAN) | set(SWEETPOTATO_VIEW_ORGAN) | set(SOYBEAN_VIEW_ORGAN) | set(GROUNDNUT_VIEW_ORGAN) | set(YAM_VIEW_ORGAN) | set(TOMATO_VIEW_ORGAN) | set(PEPPER_VIEW_ORGAN) | set(EGGPLANT_VIEW_ORGAN) | set(COCOA_VIEW_ORGAN) | set(MILLET_VIEW_ORGAN) | set(SORGHUM_VIEW_ORGAN)
        self.assertEqual(database_views, expected_views)

    def test_every_capture_view_has_an_organ_and_explicit_thresholds(self):
        from app.services.cassava_diagnostics import CASSAVA_VIEW_ORGAN
        from app.services.potato_diagnostics import POTATO_VIEW_ORGAN
        from app.services.sweetpotato_diagnostics import SWEETPOTATO_VIEW_ORGAN
        from app.services.soybean_diagnostics import SOYBEAN_VIEW_ORGAN
        from app.services.groundnut_diagnostics import GROUNDNUT_VIEW_ORGAN
        from app.services.yam_diagnostics import YAM_VIEW_ORGAN
        from app.services.tomato_diagnostics import TOMATO_VIEW_ORGAN
        from app.services.pepper_diagnostics import PEPPER_VIEW_ORGAN
        from app.services.eggplant_diagnostics import EGGPLANT_VIEW_ORGAN
        from app.services.cocoa_diagnostics import CROP_VIEW_ORGAN as COCOA_VIEW_ORGAN
        from app.services.millet_diagnostics import CROP_VIEW_ORGAN as MILLET_VIEW_ORGAN
        from app.services.sorghum_diagnostics import CROP_VIEW_ORGAN as SORGHUM_VIEW_ORGAN
        expected = {**diagnostic_cases.VIEW_ORGAN, **diagnostic_cases.RICE_VIEW_ORGAN, **CASSAVA_VIEW_ORGAN, **POTATO_VIEW_ORGAN, **SWEETPOTATO_VIEW_ORGAN, **SOYBEAN_VIEW_ORGAN, **GROUNDNUT_VIEW_ORGAN, **YAM_VIEW_ORGAN, **TOMATO_VIEW_ORGAN, **PEPPER_VIEW_ORGAN, **EGGPLANT_VIEW_ORGAN, **COCOA_VIEW_ORGAN, **MILLET_VIEW_ORGAN, **SORGHUM_VIEW_ORGAN}
        self.assertEqual(set(CAPTURE_QUALITY_REQUIREMENTS), set(expected))
        for view, profile in CAPTURE_QUALITY_REQUIREMENTS.items():
            self.assertEqual(profile["organ"], expected[view])
            self.assertGreater(profile["min_pixels"], 0)
            self.assertGreater(profile["min_sharpness"], 0)
            self.assertGreater(profile["max_glare_ratio"], 0)
            self.assertLess(profile["max_glare_ratio"], 1)

    def test_required_capture_matrix_is_organ_specific(self):
        cases = {
            "ear": ["ear_husk_intact", "ear_husk_opened", "ear_kernel_closeup"],
            "tassel": ["tassel_full", "tassel_closeup"],
            "leaf": ["upper_blade", "underside_shade", "lower_leaf", "upper_whorl", "whole_plant"],
            "stalk": ["lower_stalk_external", "stalk_split"],
            "root": ["root_crown", "root_washed"],
        }
        for organ, expected in cases.items():
            images = [{"view_tag": view, "organ": organ} for view in expected[:1]]
            self.assertEqual(
                diagnostic_cases._required_views([], images),
                sorted(set(expected) - {expected[0]}),
            )

    def test_glare_rejection_remains_disabled_by_default(self):
        image = Image.new("RGB", (512, 512), (80, 100, 60))
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, 0, 255, 511), fill=(255, 255, 255))
        for x in range(256, 512, 16):
            for y in range(0, 512, 16):
                shade = 40 if ((x // 16 + y // 16) % 2) else 180
                draw.rectangle((x, y, x + 15, y + 15), fill=(shade, shade, shade))
        with patch.dict("os.environ", {}, clear=True):
            result = compute_quality(image, "ear_kernel_closeup")
        self.assertGreater(result["glare_ratio"], CAPTURE_QUALITY_REQUIREMENTS["ear_kernel_closeup"]["max_glare_ratio"])
        self.assertFalse(result["glare_gate_enabled"])
        self.assertTrue(result["ok"])

    def test_high_glare_capture_is_flagged(self):
        image = Image.new("RGB", (512, 512), (80, 100, 60))
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, 0, 255, 511), fill=(255, 255, 255))
        for x in range(256, 512, 16):
            for y in range(0, 512, 16):
                shade = 40 if ((x // 16 + y // 16) % 2) else 180
                draw.rectangle((x, y, x + 15, y + 15), fill=(shade, shade, shade))
        with patch.dict("os.environ", {"CAPTURE_GLARE_GATE_ENABLED": "true"}):
            result = compute_quality(image, "ear_kernel_closeup")
        self.assertGreater(result["glare_ratio"], CAPTURE_QUALITY_REQUIREMENTS["ear_kernel_closeup"]["max_glare_ratio"])
        self.assertFalse(result["ok"])
        self.assertIn("glare", " ".join(result["issues"]).lower())


class MZ123ViewSpecificDiscoveryLeadTests(unittest.TestCase):
    def test_lower_leaf_view_only_receives_relevant_draft_nutrient_leads(self):
        leads = maize_discovery_leads_for_view("maize", "lower_leaf")
        self.assertTrue(leads)
        self.assertTrue(all(item["category"] == "nutrient_def" for item in leads))
        self.assertTrue(all(item["evidence_status"] == "draft" for item in leads))
        self.assertTrue(all(item["source_refs"] for item in leads))
        self.assertTrue(all(item["visual_assessment_allowed"] for item in leads))

    def test_upper_whorl_view_receives_new_growth_nutrient_leads(self):
        leads = maize_discovery_leads_for_view("maize", "upper_whorl")
        ids = {item["card_id"] for item in leads}
        self.assertIn("maize:nutrient_def_zinc", ids)
        self.assertIn("maize:nutrient_def_sulfur", ids)
        self.assertNotIn("maize:nutrient_def_nitrogen", ids)

    def test_non_maize_crop_does_not_receive_maize_discovery_leads(self):
        self.assertEqual(maize_discovery_leads_for_view("cassava", "lower_leaf"), [])

    def test_rice_upper_leaf_returns_quarantined_disease_leads(self):
        leads=rice_discovery_leads_for_view("rice_upper_leaf")
        self.assertTrue(any(x["card_id"]=="rice:rice-dis-001" for x in leads))
        self.assertTrue(all(x["evidence_status"] in {"unreviewed","draft"} for x in leads))
        self.assertTrue(all(x.get("required_views") for x in leads))

    def test_rice_transmitted_light_targets_bacterial_leaf_streak(self):
        self.assertEqual({x["card_id"] for x in rice_discovery_leads_for_view("rice_leaf_transmitted_light")},{"rice:rice-dis-003"})

    def test_rice_panicle_closeup_includes_false_smut_and_panicle_blight(self):
        ids={x["card_id"] for x in rice_discovery_leads_for_view("rice_panicle_closeup")}
        self.assertIn("rice:rice-dis-009",ids); self.assertIn("rice:rice-dis-012",ids)


class MZ123StructuredDifferentialTests(unittest.TestCase):
    def test_nutrient_and_abiotic_candidates_require_context_and_escalate(self):
        candidates = [
            {"card_id": "maize:nutrient_def_nitrogen", "category": "nutrient_def", "common_name": "Nitrogen deficiency", "evidence_status": "unreviewed"},
            {"card_id": "maize:abiotic_drought_heat", "category": "abiotic", "common_name": "Drought stress", "evidence_status": "unreviewed"},
            {"card_id": "maize:gls", "category": "fungal", "common_name": "Gray leaf spot", "evidence_status": "unreviewed"},
        ]
        result = build_structured_differentials(candidates, {"field_pattern": "patchy"}, "maize")
        self.assertEqual(len(result["domains"]["nutrient_deficiency"]), 8)
        self.assertEqual(len(result["domains"]["abiotic_stress"]), 6)
        self.assertEqual(sum(item["discovery_status"] == "not_seeded_not_expert_reviewed" for item in result["domains"]["abiotic_stress"]), 5)
        self.assertIn("soil_test", result["domains"]["nutrient_deficiency"][0]["missing_context"])
        self.assertTrue(result["laboratory_escalations"])
        discovery_lead = next(item for item in result["domains"]["nutrient_deficiency"] if item["discovery_status"] == "not_seeded_not_expert_reviewed")
        self.assertTrue(discovery_lead["visual_assessment_allowed"])
        self.assertEqual(result["diagnostic_authority"], "none_provisional_differential_only")

    def test_rice_structured_differentials_include_eight_nutrient_and_abiotic_leads(self):
        result=build_structured_differentials([],{"growth_stage":"tillering"},"rice")
        self.assertEqual(len(result["domains"]["nutrient_deficiency"]),8)
        self.assertEqual(len(result["domains"]["abiotic_stress"]),8)
        self.assertTrue(all(x["discovery_status"]=="not_seeded_not_expert_reviewed" for x in result["domains"]["nutrient_deficiency"]))
        self.assertEqual(result["diagnostic_authority"],"none_provisional_differential_only")


class MZ123CaseAnalysisIntegrationTests(unittest.TestCase):
    def test_visual_evidence_is_not_sorted_as_a_diagnostic_ranking(self):
        candidates = [
            {"card_id": "maize:z", "common_name": "Candidate Z", "evidence_status": "draft"},
            {"card_id": "maize:a", "common_name": "Candidate A", "evidence_status": "unreviewed"},
        ]
        per_view = [
            {"view_tag": "upper_blade", "analysis": {"observations": [
                {"card_id": "maize:z", "evidence_for": ["one", "two", "three"], "evidence_against": []},
                {"card_id": "maize:a", "evidence_for": [], "evidence_against": []},
            ]}},
        ]
        merged = diagnostic_cases._merge_visual_evidence(per_view, candidates)
        self.assertEqual([item["card_id"] for item in merged], ["maize:a", "maize:z"])
        self.assertEqual(merged[1]["support_count"], 3)

    def test_stored_multiview_case_runs_through_retrieval_observation_and_differential_pipeline(self):
        buffer = io.BytesIO()
        Image.new("RGB", (512, 512), (90, 140, 70)).save(buffer, format="JPEG")
        image_bytes = buffer.getvalue()
        images = [
            {"id": "img-1", "view_tag": "upper_blade", "organ": "leaf", "object_path": "a/1.jpg", "byte_size": len(image_bytes), "sha256_hex": __import__("hashlib").sha256(image_bytes).hexdigest()},
            {"id": "img-2", "view_tag": "underside_shade", "organ": "leaf", "object_path": "a/2.jpg", "byte_size": len(image_bytes), "sha256_hex": __import__("hashlib").sha256(image_bytes).hexdigest()},
            {"id": "img-3", "view_tag": "lower_leaf", "organ": "leaf", "object_path": "a/3.jpg", "byte_size": len(image_bytes), "sha256_hex": __import__("hashlib").sha256(image_bytes).hexdigest()},
            {"id": "img-4", "view_tag": "upper_whorl", "organ": "leaf", "object_path": "a/4.jpg", "byte_size": len(image_bytes), "sha256_hex": __import__("hashlib").sha256(image_bytes).hexdigest()},
            {"id": "img-5", "view_tag": "whole_plant", "organ": "whole_plant", "object_path": "a/5.jpg", "byte_size": len(image_bytes), "sha256_hex": __import__("hashlib").sha256(image_bytes).hexdigest()},
        ]
        candidates = [
            {"card_id": "maize:gls", "common_name": "Gray leaf spot", "category": "fungal", "evidence_status": "unreviewed", "source_refs": ["SRC-GLS"]},
            {"card_id": "maize:nutrient_def_nitrogen", "common_name": "Nitrogen deficiency", "category": "nutrient_def", "evidence_status": "unreviewed", "source_refs": ["SRC-N"]},
            {"card_id": "maize:abiotic_drought_heat", "common_name": "Drought stress", "category": "abiotic", "evidence_status": "unreviewed", "source_refs": ["SRC-D"]},
        ]
        case = {"id": "case-1", "owner_user_id": "user-1", "crop_key": "maize", "growth_stage": "V4_V8", "region_code": "NG", "status": "open", "field_context": {"field_pattern": "patchy", "weather_history": "dry spell"}}
        pack = {"candidates": candidates, "candidate_count": 3, "diagnostic_release_gate": {"diagnostic_claims_allowed": False}}
        observation = {"observations": [
            {"card_id": "maize:gls", "evidence_for": ["elongated lesions"], "evidence_against": [], "insufficient": False},
            {"card_id": "maize:nutrient_def_nitrogen", "evidence_for": ["older leaf chlorosis"], "evidence_against": [], "insufficient": False},
            {"card_id": "maize:abiotic_drought_heat", "evidence_for": ["leaf rolling"], "evidence_against": [], "insufficient": False},
        ]}
        with patch.object(diagnostic_cases, "_assert_engine_enabled"), \
             patch.object(diagnostic_cases, "_identity", return_value="user-1"), \
             patch.object(diagnostic_cases, "_owned_case", return_value=case), \
             patch.object(diagnostic_cases, "_db_get", return_value=images), \
             patch.object(diagnostic_cases, "_db_patch", return_value=[{"id": "case-1"}]), \
             patch.object(diagnostic_cases, "_download_object", return_value=image_bytes), \
             patch.object(diagnostic_cases, "compute_quality", return_value={"ok": True}), \
             patch.object(diagnostic_cases, "build_candidate_pack", return_value=pack), \
             patch.object(diagnostic_cases, "run_l5_visual_evidence", return_value=observation) as vision, \
             patch.object(diagnostic_cases, "deduct_scan", return_value=4):
            result = diagnostic_cases.analyze_case("case-1", authorization="Bearer test")

        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["diagnostic_status"], "provisional_triage")
        self.assertEqual(result["image_count"], 5)
        self.assertEqual(vision.call_count, 5)
        self.assertEqual(len(result["visual_evidence"]), 3)
        self.assertEqual(len(result["structured_differentials"]["domains"]["nutrient_deficiency"]), 8)
        self.assertEqual(len(result["structured_differentials"]["domains"]["abiotic_stress"]), 6)
        self.assertFalse(result["release_gate"]["diagnostic_claims_allowed"])


class MZ123StartupConfigurationTests(unittest.TestCase):
    def test_logistics_router_import_does_not_require_service_role_secret(self):
        with patch.dict(os.environ, {
            "SUPABASE_URL": "https://ceyngigjjkdpejvqeuzq.supabase.co",
            "SUPABASE_SERVICE_KEY": "",
        }):
            from app.routers import logistics
            with self.assertRaises(HTTPException) as raised:
                logistics._get_supabase_client()
            self.assertEqual(raised.exception.status_code, 503)


if __name__ == "__main__":
    unittest.main()
