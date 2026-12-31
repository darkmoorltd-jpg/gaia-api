import json
import unittest
from pathlib import Path

from app.routers import diagnostic_cases
from app.services.capture_quality import CAPTURE_QUALITY_REQUIREMENTS
from app.services.diagnostic_differentials import crop_discovery_leads_for_view, build_structured_differentials
from app.services.cocoa_diagnostics import CROP_VIEW_ORGAN as COCOA, CROP_REQUIRED_VIEWS as COCOA_REQUIRED
from app.services.millet_diagnostics import CROP_VIEW_ORGAN as MILLET, CROP_REQUIRED_VIEWS as MILLET_REQUIRED
from app.services.sorghum_diagnostics import CROP_VIEW_ORGAN as SORGHUM, CROP_REQUIRED_VIEWS as SORGHUM_REQUIRED

class MZ23CropCaptureTests(unittest.TestCase):
    def test_crop_engines_are_registered_and_isolated(self):
        for crop, views in (("cocoa", COCOA), ("millet", MILLET), ("sorghum", SORGHUM)):
            self.assertIs(diagnostic_cases.CROP_VIEW_ORGAN[crop], views)
            self.assertTrue(views)
            self.assertTrue(all(tag.startswith(crop + "_") for tag in views))
        self.assertTrue(set(COCOA).isdisjoint(MILLET))
        self.assertTrue(set(COCOA).isdisjoint(SORGHUM))
        self.assertTrue(set(MILLET).isdisjoint(SORGHUM))

    def test_each_view_has_quality_profile(self):
        for tag, organ in {**COCOA, **MILLET, **SORGHUM}.items():
            profile = CAPTURE_QUALITY_REQUIREMENTS[tag]
            self.assertEqual(profile["organ"], organ)
            self.assertGreater(profile["min_pixels"], 0)
            self.assertGreater(profile["min_sharpness"], 0)
            self.assertGreater(profile["max_glare_ratio"], 0)
            self.assertLess(profile["max_glare_ratio"], 1)

    def test_required_views_are_crop_scoped(self):
        for views, required in ((COCOA, COCOA_REQUIRED), (MILLET, MILLET_REQUIRED), (SORGHUM, SORGHUM_REQUIRED)):
            for organ, tags in required.items():
                self.assertTrue(tags, organ)
                self.assertTrue(set(tags).issubset(views), organ)

    def test_discovery_leads_are_quarantined_and_crop_isolated(self):
        for crop, view in (("cocoa", "cocoa_pod_lesion_closeup"), ("millet", "millet_floret_closeup"), ("sorghum", "sorghum_grain_closeup")):
            leads = crop_discovery_leads_for_view(crop, view)
            self.assertTrue(leads, (crop, view))
            self.assertTrue(all(row["card_id"].startswith(crop + ":") for row in leads))
            self.assertTrue(all(row.get("quarantine_flag") for row in leads if row.get("category") not in ("nutrient_def", "abiotic")))
            self.assertEqual(crop_discovery_leads_for_view("maize", view), [])

    def test_bundles_remain_draft_and_diagnostic_gate_closed(self):
        for crop in ("cocoa", "millet", "sorghum"):
            bundle = json.loads(Path(f"data/{crop}/mz23_{crop}_claim_packet_bundle_v1.0.0-draft.json").read_text())
            self.assertEqual(bundle["status"], "draft_unreviewed_discovery_leads_not_diagnostic_authority")
            self.assertFalse(bundle["release_policy"]["diagnostic_claims_allowed"])
            self.assertFalse(bundle["release_policy"]["treatment_authority"])
            self.assertFalse(diagnostic_cases._diagnostic_release_allowed(crop, [{"diagnostic_release_gate":{"diagnostic_claims_allowed":True}}], {"x":{"evidence_status":"validated"}}))
            self.assertEqual(build_structured_differentials([], {}, crop)["diagnostic_authority"], "none_provisional_differential_only")

    def test_migration_preserves_prior_tags_and_adds_new_views(self):
        sql = Path("supabase/migrations/202612310024_mz23_cocoa_millet_sorghum_capture_views.sql").read_text()
        for tag in [*COCOA, *MILLET, *SORGHUM]: self.assertIn("'" + tag + "'", sql)
        self.assertIn("pepper_whole_plant", sql)
        self.assertIn("eggplant_whole_plant", sql)

if __name__ == "__main__": unittest.main()
