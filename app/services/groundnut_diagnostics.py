"""Groundnut (Arachis hypogaea) crop-scoped capture and quarantined discovery evidence."""
from functools import lru_cache
import json
from pathlib import Path

GROUNDNUT_VIEW_ORGAN = {
    "groundnut_whole_plant": "whole_plant",
    "groundnut_seedling": "seedling",
    "groundnut_upper_leaf": "leaf",
    "groundnut_lower_leaf": "leaf",
    "groundnut_leaf_underside": "leaf",
    "groundnut_leaf_lesion_closeup": "leaf",
    "groundnut_rust_pustule_closeup": "leaf",
    "groundnut_stem_base": "stem",
    "groundnut_stem_cross_section": "stem",
    "groundnut_root_system": "root",
    "groundnut_root_nodules": "root",
    "groundnut_peg_attachment": "peg",
    "groundnut_peg_closeup": "peg",
    "groundnut_pod_cluster": "pod",
    "groundnut_pod_shell_closeup": "pod",
    "groundnut_kernel_closeup": "kernel",
    "groundnut_field_pattern": "field",
}
GROUNDNUT_CAPTURE_QUALITY_REQUIREMENTS = {
    "groundnut_whole_plant": {"organ":"whole_plant","min_pixels":400,"min_sharpness":25,"max_glare_ratio":0.15},
    "groundnut_seedling": {"organ":"seedling","min_pixels":350,"min_sharpness":35,"max_glare_ratio":0.12},
    "groundnut_upper_leaf": {"organ":"leaf","min_pixels":350,"min_sharpness":35,"max_glare_ratio":0.12},
    "groundnut_lower_leaf": {"organ":"leaf","min_pixels":350,"min_sharpness":35,"max_glare_ratio":0.12},
    "groundnut_leaf_underside": {"organ":"leaf","min_pixels":350,"min_sharpness":40,"max_glare_ratio":0.10},
    "groundnut_leaf_lesion_closeup": {"organ":"leaf","min_pixels":400,"min_sharpness":45,"max_glare_ratio":0.08},
    "groundnut_rust_pustule_closeup": {"organ":"leaf","min_pixels":400,"min_sharpness":45,"max_glare_ratio":0.08},
    "groundnut_stem_base": {"organ":"stem","min_pixels":350,"min_sharpness":40,"max_glare_ratio":0.10},
    "groundnut_stem_cross_section": {"organ":"stem","min_pixels":400,"min_sharpness":45,"max_glare_ratio":0.08},
    "groundnut_root_system": {"organ":"root","min_pixels":400,"min_sharpness":40,"max_glare_ratio":0.10},
    "groundnut_root_nodules": {"organ":"root","min_pixels":400,"min_sharpness":45,"max_glare_ratio":0.08},
    "groundnut_peg_attachment": {"organ":"peg","min_pixels":400,"min_sharpness":40,"max_glare_ratio":0.10},
    "groundnut_peg_closeup": {"organ":"peg","min_pixels":400,"min_sharpness":45,"max_glare_ratio":0.08},
    "groundnut_pod_cluster": {"organ":"pod","min_pixels":400,"min_sharpness":35,"max_glare_ratio":0.12},
    "groundnut_pod_shell_closeup": {"organ":"pod","min_pixels":400,"min_sharpness":45,"max_glare_ratio":0.08},
    "groundnut_kernel_closeup": {"organ":"kernel","min_pixels":400,"min_sharpness":45,"max_glare_ratio":0.08},
    "groundnut_field_pattern": {"organ":"field","min_pixels":400,"min_sharpness":25,"max_glare_ratio":0.15},
}
GROUNDNUT_REQUIRED_VIEWS = {
    "whole_plant":["groundnut_whole_plant","groundnut_upper_leaf"],
    "seedling":["groundnut_seedling","groundnut_stem_base"],
    "leaf":["groundnut_upper_leaf","groundnut_lower_leaf","groundnut_leaf_underside","groundnut_leaf_lesion_closeup"],
    "stem":["groundnut_stem_base","groundnut_stem_cross_section"],
    "root":["groundnut_root_system","groundnut_root_nodules","groundnut_whole_plant"],
    "peg":["groundnut_peg_attachment","groundnut_peg_closeup","groundnut_pod_cluster"],
    "pod":["groundnut_pod_cluster","groundnut_pod_shell_closeup"],
    "kernel":["groundnut_kernel_closeup","groundnut_pod_shell_closeup"],
    "field":["groundnut_field_pattern","groundnut_whole_plant"],
}
DISEASE_VIEWS = {
    "groundnut_whole_plant":["GROUNDNUT-DIS-001","GROUNDNUT-DIS-005","GROUNDNUT-DIS-007"],
    "groundnut_seedling":["GROUNDNUT-DIS-006","GROUNDNUT-DIS-007"],
    "groundnut_upper_leaf":["GROUNDNUT-DIS-001","GROUNDNUT-DIS-002","GROUNDNUT-DIS-003","GROUNDNUT-DIS-004"],
    "groundnut_lower_leaf":["GROUNDNUT-DIS-001","GROUNDNUT-DIS-002","GROUNDNUT-DIS-003","GROUNDNUT-DIS-004"],
    "groundnut_leaf_underside":["GROUNDNUT-DIS-002","GROUNDNUT-DIS-003","GROUNDNUT-DIS-004"],
    "groundnut_leaf_lesion_closeup":["GROUNDNUT-DIS-002","GROUNDNUT-DIS-003"],
    "groundnut_rust_pustule_closeup":["GROUNDNUT-DIS-004"],
    "groundnut_stem_base":["GROUNDNUT-DIS-005","GROUNDNUT-DIS-006","GROUNDNUT-DIS-007"],
    "groundnut_stem_cross_section":["GROUNDNUT-DIS-007"],
    "groundnut_root_system":["GROUNDNUT-DIS-005","GROUNDNUT-DIS-006","GROUNDNUT-DIS-007"],
    "groundnut_peg_attachment":["GROUNDNUT-DIS-005"],
    "groundnut_peg_closeup":["GROUNDNUT-DIS-005"],
    "groundnut_pod_cluster":["GROUNDNUT-DIS-005"],
    "groundnut_pod_shell_closeup":["GROUNDNUT-DIS-005","GROUNDNUT-DIS-006"],
    "groundnut_kernel_closeup":["GROUNDNUT-DIS-006"],
    "groundnut_field_pattern":["GROUNDNUT-DIS-001","GROUNDNUT-DIS-005","GROUNDNUT-DIS-007"],
}
@lru_cache(maxsize=1)
def _bundle():
    path = Path(__file__).resolve().parents[2] / "data" / "groundnut" / "mz18_1_groundnut_claim_packet_bundle_v1.0.0-draft.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}

def groundnut_discovery_leads_for_view(view_tag):
    bundle = _bundle()
    leads = []
    wanted = set(DISEASE_VIEWS.get(view_tag, []))
    for claim in bundle.get("disease_claim_packets", []):
        if claim.get("claim_id") not in wanted:
            continue
        category = "root_rot_syndrome" if claim.get("category") == "root_rot_syndrome" else claim.get("category", "fungal")
        leads.append({
            "card_id": "groundnut:" + claim["claim_id"].lower(),
            "common_name": claim["name"], "label": claim["name"], "category": category,
            "evidence_status": "unreviewed", "discovery_status": "draft_quarantined_claim_packet",
            "visual_assessment_allowed": True, "quarantine_flag": True,
            "mycotoxin_risk": claim["claim_id"] == "GROUNDNUT-DIS-006",
            "discriminators": {"for_traits": [claim["visual_claim"]], "against_traits": claim["differentials"]},
            "source_refs": claim["sources"], "source_limitations": claim["limitations"],
            "required_views": claim["views"],
        })
    for lead in bundle.get("nutrient_discovery_leads", []):
        if view_tag in lead["views"]:
            leads.append({
                "card_id": "groundnut:nutrient_def_" + lead["code"].lower(),
                "common_name": "Possible " + lead["name"].lower(), "category": "nutrient_def",
                "evidence_status": "draft", "discovery_status": "not_seeded_not_expert_reviewed",
                "visual_assessment_allowed": True,
                "discriminators": {"for_traits": [lead["visual_lead"]], "against_traits": []},
                "source_refs": [], "source_limitations": "Unreviewed discovery lead; confirm with representative soil and tissue testing. Calcium/pod concerns require pegging-zone assessment.",
                "required_views": lead["views"],
            })
    for lead in bundle.get("abiotic_stress_leads", []):
        if view_tag in lead["views"]:
            leads.append({
                "card_id": "groundnut:abiotic_" + lead["code"].lower(),
                "common_name": "Possible " + lead["name"].lower(), "category": "abiotic",
                "evidence_status": "draft", "discovery_status": "not_seeded_not_expert_reviewed",
                "visual_assessment_allowed": True,
                "discriminators": {"for_traits": [lead["visual_lead"]], "against_traits": []},
                "source_refs": [], "source_limitations": "Unreviewed discovery lead; verify with field history, pegging-zone soil sampling and measured soil/water properties.",
                "required_views": lead["views"],
            })
    return leads
