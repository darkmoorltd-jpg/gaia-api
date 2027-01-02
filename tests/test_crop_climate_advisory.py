import unittest
from app.services.crop_climate_advisory import build_crop_climate_advisory, AdvisoryInputError
CLIMATE={"engine":"climate","monthly_records":[{"month":"202001","T2M":25}],
 "period":{"start_year":2020,"end_year":2020},"annual_summaries":{"2020":{"precipitation_total_mm":400,"mean_temperature_c":31}},
 "monthly_climatology":{},"spatial_method":"representative_point","quality_status":"valid","source_response_sha256":"a"*64}
class TestCropClimateAdvisory(unittest.TestCase):
 def test_abstains_without_approved_profile(self):
  out=build_crop_climate_advisory(CLIMATE,"maize","flowering",None)
  self.assertEqual(out["recommendation_status"],"abstained_no_approved_crop_profile")
  self.assertEqual(out["recommendations"],[])
 def test_abstains_when_climate_quality_is_partial(self):
  climate=dict(CLIMATE)
  climate["quality_status"]="partial"
  out=build_crop_climate_advisory(climate,"maize","flowering",None)
  self.assertEqual(out["recommendation_status"],"abstained_climate_quality_insufficient")
 def test_abstains_for_uncovered_stage(self):
  p={"crop_key":"maize","review_status":"approved","sources":[{"title":"Guide","url":"https://example.org"}],"growth_stages":{"vegetative":[]}}
  self.assertEqual(build_crop_climate_advisory(CLIMATE,"maize","flowering",p)["recommendation_status"],"abstained_stage_not_covered")
 def test_evaluates_reviewed_traceable_rule(self):
  p={"crop_key":"maize","region_code":"NG-KD","review_status":"approved","profile_version":"1.0","reviewed_at":"2027-01-01",
   "sources":[{"title":"Extension bulletin","url":"https://example.org/bulletin"}],
   "growth_stages":{"flowering":[{"rule_id":"heat-01","metric":"annual_mean_temperature_c","operator":"gt","threshold":30,
    "action":"Consult the local extension officer about heat-stress mitigation.","source_ids":["source-1"]}]}}
  out=build_crop_climate_advisory(CLIMATE,"maize","flowering",p)
  self.assertEqual(out["recommendation_status"],"recommendations_available")
  self.assertEqual(out["recommendations"][0]["rule_id"],"heat-01")
 def test_rejects_wrong_crop_profile(self):
  with self.assertRaises(AdvisoryInputError):
   build_crop_climate_advisory(CLIMATE,"rice","flowering",{"crop_key":"maize","review_status":"approved"})
