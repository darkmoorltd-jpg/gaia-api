"""Soybean (Glycine max) crop-scoped capture and quarantined discovery evidence."""
from functools import lru_cache
import json
from pathlib import Path

SOYBEAN_VIEW_ORGAN = {
 "soybean_whole_plant":"whole_plant","soybean_seedling":"seedling",
 "soybean_upper_leaf":"leaf","soybean_lower_leaf":"leaf","soybean_leaf_underside":"leaf",
 "soybean_leaf_lesion_closeup":"leaf","soybean_leaf_pustule_closeup":"leaf",
 "soybean_stem_base":"stem","soybean_stem_cross_section":"stem",
 "soybean_root_washed":"root","soybean_root_nodules":"root",
 "soybean_pod_cluster":"pod","soybean_pod_closeup":"pod","soybean_seed_closeup":"seed",
 "soybean_field_pattern":"field",
}
SOYBEAN_CAPTURE_QUALITY_REQUIREMENTS = {
 "soybean_whole_plant":{"organ":"whole_plant","min_pixels":400,"min_sharpness":25,"max_glare_ratio":0.15},
 "soybean_seedling":{"organ":"seedling","min_pixels":350,"min_sharpness":35,"max_glare_ratio":0.12},
 "soybean_upper_leaf":{"organ":"leaf","min_pixels":350,"min_sharpness":35,"max_glare_ratio":0.12},
 "soybean_lower_leaf":{"organ":"leaf","min_pixels":350,"min_sharpness":35,"max_glare_ratio":0.12},
 "soybean_leaf_underside":{"organ":"leaf","min_pixels":350,"min_sharpness":40,"max_glare_ratio":0.10},
 "soybean_leaf_lesion_closeup":{"organ":"leaf","min_pixels":400,"min_sharpness":45,"max_glare_ratio":0.08},
 "soybean_leaf_pustule_closeup":{"organ":"leaf","min_pixels":400,"min_sharpness":45,"max_glare_ratio":0.08},
 "soybean_stem_base":{"organ":"stem","min_pixels":350,"min_sharpness":40,"max_glare_ratio":0.10},
 "soybean_stem_cross_section":{"organ":"stem","min_pixels":400,"min_sharpness":45,"max_glare_ratio":0.08},
 "soybean_root_washed":{"organ":"root","min_pixels":400,"min_sharpness":40,"max_glare_ratio":0.10},
 "soybean_root_nodules":{"organ":"root","min_pixels":400,"min_sharpness":45,"max_glare_ratio":0.08},
 "soybean_pod_cluster":{"organ":"pod","min_pixels":400,"min_sharpness":35,"max_glare_ratio":0.12},
 "soybean_pod_closeup":{"organ":"pod","min_pixels":400,"min_sharpness":45,"max_glare_ratio":0.08},
 "soybean_seed_closeup":{"organ":"seed","min_pixels":400,"min_sharpness":45,"max_glare_ratio":0.08},
 "soybean_field_pattern":{"organ":"field","min_pixels":400,"min_sharpness":25,"max_glare_ratio":0.15},
}
SOYBEAN_REQUIRED_VIEWS = {
 "whole_plant":["soybean_whole_plant","soybean_upper_leaf"],
 "seedling":["soybean_seedling","soybean_stem_base"],
 "leaf":["soybean_upper_leaf","soybean_lower_leaf","soybean_leaf_underside","soybean_leaf_lesion_closeup"],
 "stem":["soybean_stem_base","soybean_stem_cross_section"],
 "root":["soybean_root_washed","soybean_root_nodules","soybean_whole_plant"],
 "pod":["soybean_pod_cluster","soybean_pod_closeup"],
 "seed":["soybean_seed_closeup","soybean_pod_closeup"],
 "field":["soybean_field_pattern","soybean_whole_plant"],
}
DISEASE_VIEWS = {
 "soybean_upper_leaf":["SOYBEAN-DIS-001","SOYBEAN-DIS-002","SOYBEAN-DIS-003","SOYBEAN-DIS-005"],
 "soybean_lower_leaf":["SOYBEAN-DIS-001","SOYBEAN-DIS-003","SOYBEAN-DIS-005"],
 "soybean_leaf_underside":["SOYBEAN-DIS-001","SOYBEAN-DIS-002"],
 "soybean_leaf_lesion_closeup":["SOYBEAN-DIS-001","SOYBEAN-DIS-002","SOYBEAN-DIS-003"],
 "soybean_leaf_pustule_closeup":["SOYBEAN-DIS-001","SOYBEAN-DIS-002"],
 "soybean_whole_plant":["SOYBEAN-DIS-004","SOYBEAN-DIS-005","SOYBEAN-DIS-006"],
 "soybean_seedling":["SOYBEAN-DIS-004","SOYBEAN-DIS-005"],
 "soybean_stem_base":["SOYBEAN-DIS-004"],
 "soybean_stem_cross_section":["SOYBEAN-DIS-004"],
 "soybean_root_washed":["SOYBEAN-DIS-004"],
 "soybean_pod_cluster":["SOYBEAN-DIS-003","SOYBEAN-DIS-006"],
 "soybean_pod_closeup":["SOYBEAN-DIS-003","SOYBEAN-DIS-006"],
 "soybean_seed_closeup":["SOYBEAN-DIS-003"],
 "soybean_field_pattern":["SOYBEAN-DIS-001","SOYBEAN-DIS-004","SOYBEAN-DIS-006"],
}
NUTRIENT_VIEWS = {
 "N":["soybean_lower_leaf","soybean_whole_plant","soybean_root_nodules"],
 "P":["soybean_lower_leaf","soybean_whole_plant"],
 "K":["soybean_lower_leaf","soybean_whole_plant"],
 "S":["soybean_upper_leaf","soybean_lower_leaf"],
 "Fe":["soybean_upper_leaf","soybean_leaf_lesion_closeup"],
 "Zn":["soybean_upper_leaf","soybean_whole_plant"],
 "Mg":["soybean_lower_leaf","soybean_leaf_underside"],
 "B":["soybean_upper_leaf","soybean_whole_plant"],
}
ABIOTIC_VIEWS = {key:["soybean_whole_plant","soybean_field_pattern","soybean_upper_leaf"] for key in ("DROUGHT","WATERLOGGING","COMPACTION","HERBICIDE_INJURY","HEAT")}

@lru_cache(maxsize=1)
def _bundle():
    path=Path(__file__).resolve().parents[2]/"data"/"soybean"/"mz17_1_soybean_claim_packet_bundle_v1.0.0-draft.json"
    try: return json.loads(path.read_text(encoding="utf-8"))
    except (OSError,ValueError): return {}

def soybean_discovery_leads_for_view(view_tag):
    bundle=_bundle()
    leads=[]
    wanted=set(DISEASE_VIEWS.get(view_tag,[]))
    for claim in bundle.get("disease_claim_packets",[]):
        if claim.get("claim_id") not in wanted: continue
        leads.append({"card_id":"soybean:"+claim["claim_id"].lower(),"common_name":claim["name"],
          "label":claim["name"],"category":claim["category"],"evidence_status":"unreviewed",
          "discovery_status":"draft_quarantined_claim_packet","visual_assessment_allowed":True,
          "quarantine_flag":True,"discriminators":{"for_traits":[claim["visual_claim"]],"against_traits":claim["differentials"]},
          "source_refs":claim["sources"],"source_limitations":claim["limitations"],"required_views":claim["views"]})
    for lead in bundle.get("nutrient_discovery_leads",[]):
        if view_tag in lead["views"]:
            leads.append({"card_id":"soybean:nutrient_def_"+lead["code"].lower(),
              "common_name":"Possible "+lead["name"].lower(),"category":"nutrient_def",
              "evidence_status":"draft","discovery_status":"not_seeded_not_expert_reviewed",
              "visual_assessment_allowed":True,"discriminators":{"for_traits":[lead["visual_lead"]],"against_traits":[]},
              "source_refs":[],"source_limitations":"Unreviewed discovery lead; verify with soil and tissue analysis, nodulation status and field history.","required_views":lead["views"]})
    for lead in bundle.get("abiotic_stress_leads",[]):
        if view_tag in lead["views"]:
            leads.append({"card_id":"soybean:abiotic_"+lead["code"].lower(),
              "common_name":"Possible "+lead["name"].lower(),"category":"abiotic",
              "evidence_status":"draft","discovery_status":"not_seeded_not_expert_reviewed",
              "visual_assessment_allowed":True,"discriminators":{"for_traits":[lead["visual_lead"]],"against_traits":[]},
              "source_refs":[],"source_limitations":"Unreviewed discovery lead; verify with field history and measurements.","required_views":lead["views"]})
    return leads
