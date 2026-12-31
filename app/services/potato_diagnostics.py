"""Irish potato (Solanum tuberosum) capture and quarantined evidence."""
from functools import lru_cache
import json
from pathlib import Path

POTATO_VIEW_ORGAN = {
 "potato_whole_plant":"whole_plant","potato_upper_leaf":"leaf","potato_lower_leaf":"leaf",
 "potato_leaf_underside":"leaf","potato_lesion_closeup":"leaf",
 "potato_stem_base":"stem","potato_stem_cross_section":"stem",
 "potato_root_system":"root","potato_seed_tuber_sprouts":"seed_tuber",
 "potato_tuber_exterior":"tuber","potato_tuber_eye_closeup":"tuber",
 "potato_tuber_cross_section":"tuber","potato_tuber_rot_closeup":"tuber",
 "potato_field_pattern":"field",
}
POTATO_CAPTURE_QUALITY_REQUIREMENTS = {
 "potato_whole_plant":{"organ":"whole_plant","min_pixels":400,"min_sharpness":25,"max_glare_ratio":0.15},
 "potato_upper_leaf":{"organ":"leaf","min_pixels":350,"min_sharpness":35,"max_glare_ratio":0.12},
 "potato_lower_leaf":{"organ":"leaf","min_pixels":350,"min_sharpness":35,"max_glare_ratio":0.12},
 "potato_leaf_underside":{"organ":"leaf","min_pixels":350,"min_sharpness":40,"max_glare_ratio":0.10},
 "potato_lesion_closeup":{"organ":"leaf","min_pixels":400,"min_sharpness":45,"max_glare_ratio":0.08},
 "potato_stem_base":{"organ":"stem","min_pixels":350,"min_sharpness":40,"max_glare_ratio":0.10},
 "potato_stem_cross_section":{"organ":"stem","min_pixels":400,"min_sharpness":45,"max_glare_ratio":0.08},
 "potato_root_system":{"organ":"root","min_pixels":400,"min_sharpness":35,"max_glare_ratio":0.12},
 "potato_seed_tuber_sprouts":{"organ":"seed_tuber","min_pixels":400,"min_sharpness":40,"max_glare_ratio":0.10},
 "potato_tuber_exterior":{"organ":"tuber","min_pixels":400,"min_sharpness":35,"max_glare_ratio":0.12},
 "potato_tuber_eye_closeup":{"organ":"tuber","min_pixels":400,"min_sharpness":45,"max_glare_ratio":0.08},
 "potato_tuber_cross_section":{"organ":"tuber","min_pixels":400,"min_sharpness":45,"max_glare_ratio":0.08},
 "potato_tuber_rot_closeup":{"organ":"tuber","min_pixels":400,"min_sharpness":45,"max_glare_ratio":0.08},
 "potato_field_pattern":{"organ":"field","min_pixels":400,"min_sharpness":25,"max_glare_ratio":0.15},
}
POTATO_REQUIRED_VIEWS = {
 "whole_plant":["potato_whole_plant","potato_upper_leaf"],
 "leaf":["potato_upper_leaf","potato_lower_leaf","potato_leaf_underside","potato_lesion_closeup"],
 "stem":["potato_stem_base","potato_stem_cross_section"],
 "root":["potato_root_system","potato_whole_plant"],
 "seed_tuber":["potato_seed_tuber_sprouts","potato_tuber_exterior"],
 "tuber":["potato_tuber_exterior","potato_tuber_cross_section","potato_tuber_rot_closeup"],
 "field":["potato_field_pattern","potato_whole_plant"],
}
DISEASE_VIEWS = {
 "potato_upper_leaf":["POTATO-DIS-001","POTATO-DIS-002","POTATO-DIS-003"],
 "potato_lower_leaf":["POTATO-DIS-001","POTATO-DIS-002","POTATO-DIS-003"],
 "potato_leaf_underside":["POTATO-DIS-001"],
 "potato_lesion_closeup":["POTATO-DIS-001","POTATO-DIS-002"],
 "potato_stem_base":["POTATO-DIS-001","POTATO-DIS-003","POTATO-DIS-004"],
 "potato_stem_cross_section":["POTATO-DIS-003","POTATO-DIS-004"],
 "potato_root_system":["POTATO-DIS-004"],
 "potato_tuber_exterior":["POTATO-DIS-001","POTATO-DIS-003","POTATO-DIS-004","POTATO-DIS-005"],
 "potato_tuber_eye_closeup":["POTATO-DIS-003","POTATO-DIS-004"],
 "potato_tuber_cross_section":["POTATO-DIS-001","POTATO-DIS-003","POTATO-DIS-004","POTATO-DIS-005"],
 "potato_tuber_rot_closeup":["POTATO-DIS-003","POTATO-DIS-004","POTATO-DIS-005"],
 "potato_whole_plant":["POTATO-DIS-001","POTATO-DIS-002","POTATO-DIS-003","POTATO-DIS-004"],
 "potato_seed_tuber_sprouts":["POTATO-DIS-003"],
}
NUTRIENT_VIEWS = {
 "N":["potato_lower_leaf","potato_whole_plant"],"P":["potato_whole_plant","potato_lower_leaf"],
 "K":["potato_lower_leaf","potato_whole_plant"],"Mg":["potato_lower_leaf","potato_leaf_underside"],
 "Fe":["potato_upper_leaf","potato_leaf_underside"],"Zn":["potato_upper_leaf","potato_whole_plant"],
}
ABIOTIC_VIEWS = {
 "DROUGHT":["potato_whole_plant","potato_field_pattern","potato_upper_leaf"],
 "WATERLOGGING":["potato_whole_plant","potato_root_system","potato_field_pattern"],
 "HEAT":["potato_upper_leaf","potato_whole_plant","potato_field_pattern"],
 "FROST":["potato_upper_leaf","potato_whole_plant","potato_field_pattern"],
 "COMPACTION":["potato_root_system","potato_field_pattern"],
}
@lru_cache(maxsize=1)
def _bundle():
 p=Path(__file__).resolve().parents[2]/"data"/"potato"/"mz15_1_potato_claim_packet_bundle_v1.0.0-draft.json"
 try:return json.loads(p.read_text(encoding="utf-8"))
 except (OSError,ValueError):return {}
def potato_discovery_leads_for_view(view_tag):
 bundle=_bundle(); leads=[]; wanted=set(DISEASE_VIEWS.get(view_tag,[]))
 for claim in bundle.get("disease_claim_packets",[]):
  if claim.get("claim_id") not in wanted:continue
  leads.append({"card_id":"potato:"+claim["claim_id"].lower(),"common_name":claim["name"],"label":claim["name"],
   "category":claim["category"],"evidence_status":"unreviewed","discovery_status":"draft_quarantined_claim_packet",
   "visual_assessment_allowed":True,"quarantine_flag":True,
   "discriminators":{"for_traits":[claim["visual_claim"]],"against_traits":claim["differentials"]},
   "source_refs":claim["sources"],"source_limitations":claim["limitations"],"required_views":claim["views"]})
 for lead in bundle.get("nutrient_discovery_leads",[]):
  if view_tag in lead["views"]:
   leads.append({"card_id":"potato:nutrient_def_"+lead["code"].lower(),"common_name":"Possible "+lead["name"].lower(),
    "category":"nutrient_def","evidence_status":"draft","discovery_status":"not_seeded_not_expert_reviewed",
    "visual_assessment_allowed":True,"discriminators":{"for_traits":[lead["visual_lead"]],"against_traits":[]},
    "source_refs":[],"source_limitations":"Unreviewed discovery lead; confirm with soil/tissue analysis.","required_views":lead["views"]})
 for lead in bundle.get("abiotic_stress_leads",[]):
  if view_tag in lead["views"]:
   leads.append({"card_id":"potato:abiotic_"+lead["code"].lower(),"common_name":"Possible "+lead["name"].lower(),
    "category":"abiotic","evidence_status":"draft","discovery_status":"not_seeded_not_expert_reviewed",
    "visual_assessment_allowed":True,"discriminators":{"for_traits":[lead["visual_lead"]],"against_traits":[]},
    "source_refs":[],"source_limitations":"Unreviewed discovery lead; verify using field history and measurements.","required_views":lead["views"]})
 return leads
