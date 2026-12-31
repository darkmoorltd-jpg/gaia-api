"""Tomato (Solanum lycopersicum) crop-scoped capture and quarantined evidence leads.

All disease, nutrient and abiotic entries are provisional discovery leads only.
This module does not identify pathogens, rank diagnoses, or recommend treatment.
"""
from functools import lru_cache
import json
from pathlib import Path

TOMATO_VIEW_ORGAN = {
    "tomato_whole_plant": "whole_plant",
    "tomato_seedling": "seedling",
    "tomato_upper_leaf": "leaf",
    "tomato_lower_leaf": "leaf",
    "tomato_leaf_underside": "leaf",
    "tomato_leaf_lesion_closeup": "leaf",
    "tomato_leaf_curl_detail": "leaf",
    "tomato_stem_base_external": "stem",
    "tomato_stem_cross_section": "stem",
    "tomato_root_washed": "root",
    "tomato_flower_cluster": "flower",
    "tomato_green_fruit_cluster": "fruit",
    "tomato_ripe_fruit": "fruit",
    "tomato_fruit_lesion_closeup": "fruit",
    "tomato_calyx_attachment": "fruit",
    "tomato_fruit_cross_section": "fruit_flesh",
    "tomato_field_pattern": "field",
    "tomato_transplant_plug": "planting_material"
}
TOMATO_CAPTURE_QUALITY_REQUIREMENTS = {
    tag: {"organ": organ, "min_pixels": 400 if organ in ("fruit", "fruit_flesh", "root") else 350,
          "min_sharpness": 45 if "closeup" in tag or "cross_section" in tag or "lesion" in tag else (25 if organ == "whole_plant" else 35),
          "max_glare_ratio": 0.08 if "closeup" in tag or "cross_section" in tag or "lesion" in tag else (0.15 if organ == "whole_plant" else 0.12)}
    for tag, organ in TOMATO_VIEW_ORGAN.items()
}
TOMATO_REQUIRED_VIEWS = {
    "whole_plant": [
        "tomato_whole_plant",
        "tomato_upper_leaf"
    ],
    "seedling": [
        "tomato_seedling",
        "tomato_transplant_plug"
    ],
    "leaf": [
        "tomato_upper_leaf",
        "tomato_lower_leaf",
        "tomato_leaf_underside"
    ],
    "stem": [
        "tomato_stem_base_external",
        "tomato_stem_cross_section"
    ],
    "root": [
        "tomato_root_washed",
        "tomato_stem_base_external"
    ],
    "flower": [
        "tomato_flower_cluster",
        "tomato_whole_plant"
    ],
    "fruit": [
        "tomato_green_fruit_cluster",
        "tomato_ripe_fruit",
        "tomato_fruit_lesion_closeup"
    ],
    "fruit_flesh": [
        "tomato_fruit_lesion_closeup",
        "tomato_fruit_cross_section"
    ],
    "field": [
        "tomato_field_pattern",
        "tomato_whole_plant"
    ],
    "planting_material": [
        "tomato_transplant_plug",
        "tomato_seedling"
    ]
}
TOMATO_DISEASE_VIEWS = {
    "tomato_whole_plant": ["TOM-DIS-003", "TOM-DIS-004", "TOM-DIS-007", "TOM-DIS-010"],
    "tomato_lower_leaf": ["TOM-DIS-001", "TOM-DIS-004", "TOM-DIS-006"],
    "tomato_leaf_lesion_closeup": ["TOM-DIS-001", "TOM-DIS-002", "TOM-DIS-005", "TOM-DIS-006"],
    "tomato_leaf_underside": ["TOM-DIS-002", "TOM-DIS-005"],
    "tomato_leaf_curl_detail": ["TOM-DIS-007"],
    "tomato_stem_base_external": ["TOM-DIS-003", "TOM-DIS-004", "TOM-DIS-005", "TOM-DIS-009"],
    "tomato_stem_cross_section": ["TOM-DIS-003", "TOM-DIS-004", "TOM-DIS-009"],
    "tomato_root_washed": ["TOM-DIS-003", "TOM-DIS-010"],
    "tomato_green_fruit_cluster": ["TOM-DIS-002", "TOM-DIS-005"],
    "tomato_ripe_fruit": ["TOM-DIS-008"],
    "tomato_fruit_lesion_closeup": ["TOM-DIS-002", "TOM-DIS-008"],
    "tomato_fruit_cross_section": ["TOM-DIS-008"],
    "tomato_field_pattern": ["TOM-DIS-003", "TOM-DIS-007", "TOM-DIS-010"],
}
@lru_cache(maxsize=1)
def _bundle():
    path = Path(__file__).resolve().parents[2] / "data" / "tomato" / "mz20_1_tomato_claim_packet_bundle_v1.0.0-draft.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}

def tomato_discovery_leads_for_view(view_tag):
    bundle = _bundle()
    wanted = set(TOMATO_DISEASE_VIEWS.get(view_tag, []))
    leads = []
    for claim in bundle.get("disease_claim_packets", []):
        if claim.get("claim_id") in wanted:
            leads.append({
                "card_id": "tomato:" + claim["claim_id"].lower(),
                "common_name": claim["name"], "label": claim["name"],
                "category": claim.get("category", "fungal"),
                "evidence_status": "unreviewed", "discovery_status": "draft_quarantined_claim_packet",
                "visual_assessment_allowed": True, "quarantine_flag": True,
                "discriminators": {"for_traits": [claim["visual_claim"]], "against_traits": claim["differentials"]},
                "source_refs": claim["sources"], "source_limitations": claim["limitations"],
                "required_views": claim["views"],
            })
    for lead in bundle.get("nutrient_discovery_leads", []):
        if view_tag in lead["views"]:
            leads.append({"card_id":"tomato:nutrient_def_"+lead["code"],"common_name":"Possible "+lead["name"].lower(),
                "category":"nutrient_def","evidence_status":"draft","discovery_status":"not_seeded_not_expert_reviewed",
                "visual_assessment_allowed":True,"discriminators":{"for_traits":[lead["visual_lead"]],"against_traits":[]},
                "source_refs":[],"source_limitations":"Draft lead only. Confirm with representative soil and tissue tests.","required_views":lead["views"]})
    for lead in bundle.get("abiotic_stress_leads", []):
        if view_tag in lead["views"]:
            leads.append({"card_id":"tomato:abiotic_"+lead["code"],"common_name":"Possible "+lead["name"],
                "category":"abiotic","evidence_status":"draft","discovery_status":"not_seeded_not_expert_reviewed",
                "visual_assessment_allowed":True,"discriminators":{"for_traits":[lead["visual_lead"]],"against_traits":[]},
                "source_refs":[],"source_limitations":"Draft lead only. Verify exposure history and measured soil/water properties.","required_views":lead["views"]})
    return leads
