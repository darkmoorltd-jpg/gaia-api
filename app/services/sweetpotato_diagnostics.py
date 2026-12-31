"""Sweet potato (Ipomoea batatas) crop-scoped capture and draft evidence."""
from functools import lru_cache
import json
from pathlib import Path

SWEETPOTATO_VIEW_ORGAN = {
    "sweetpotato_whole_plant": "whole_plant",
    "sweetpotato_upper_leaf": "leaf",
    "sweetpotato_lower_leaf": "leaf",
    "sweetpotato_leaf_underside": "leaf",
    "sweetpotato_leaf_lesion_closeup": "leaf",
    "sweetpotato_vine_base": "vine",
    "sweetpotato_vine_cross_section": "vine",
    "sweetpotato_petiole_node": "vine",
    "sweetpotato_fibrous_root_system": "root",
    "sweetpotato_storage_root_exterior": "storage_root",
    "sweetpotato_storage_root_cross_section": "storage_root",
    "sweetpotato_root_damage_closeup": "storage_root",
    "sweetpotato_field_pattern": "field",
    "sweetpotato_planting_vine_cutting": "planting_material",
    "sweetpotato_storage_root_storage": "storage",
}
SWEETPOTATO_CAPTURE_QUALITY_REQUIREMENTS = {
    "sweetpotato_whole_plant": {"organ":"whole_plant","min_pixels":400,"min_sharpness":25,"max_glare_ratio":0.15},
    "sweetpotato_upper_leaf": {"organ":"leaf","min_pixels":350,"min_sharpness":35,"max_glare_ratio":0.12},
    "sweetpotato_lower_leaf": {"organ":"leaf","min_pixels":350,"min_sharpness":35,"max_glare_ratio":0.12},
    "sweetpotato_leaf_underside": {"organ":"leaf","min_pixels":350,"min_sharpness":40,"max_glare_ratio":0.10},
    "sweetpotato_leaf_lesion_closeup": {"organ":"leaf","min_pixels":400,"min_sharpness":45,"max_glare_ratio":0.08},
    "sweetpotato_vine_base": {"organ":"vine","min_pixels":350,"min_sharpness":40,"max_glare_ratio":0.10},
    "sweetpotato_vine_cross_section": {"organ":"vine","min_pixels":400,"min_sharpness":45,"max_glare_ratio":0.08},
    "sweetpotato_petiole_node": {"organ":"vine","min_pixels":350,"min_sharpness":40,"max_glare_ratio":0.10},
    "sweetpotato_fibrous_root_system": {"organ":"root","min_pixels":400,"min_sharpness":40,"max_glare_ratio":0.10},
    "sweetpotato_storage_root_exterior": {"organ":"storage_root","min_pixels":400,"min_sharpness":35,"max_glare_ratio":0.12},
    "sweetpotato_storage_root_cross_section": {"organ":"storage_root","min_pixels":400,"min_sharpness":45,"max_glare_ratio":0.08},
    "sweetpotato_root_damage_closeup": {"organ":"storage_root","min_pixels":400,"min_sharpness":45,"max_glare_ratio":0.08},
    "sweetpotato_field_pattern": {"organ":"field","min_pixels":400,"min_sharpness":25,"max_glare_ratio":0.15},
    "sweetpotato_planting_vine_cutting": {"organ":"planting_material","min_pixels":400,"min_sharpness":45,"max_glare_ratio":0.08},
    "sweetpotato_storage_root_storage": {"organ":"storage","min_pixels":400,"min_sharpness":40,"max_glare_ratio":0.10},
}
SWEETPOTATO_REQUIRED_VIEWS = {
    "whole_plant": ["sweetpotato_whole_plant", "sweetpotato_upper_leaf"],
    "leaf": ["sweetpotato_upper_leaf", "sweetpotato_lower_leaf", "sweetpotato_leaf_underside", "sweetpotato_leaf_lesion_closeup"],
    "vine": ["sweetpotato_vine_base", "sweetpotato_vine_cross_section", "sweetpotato_petiole_node"],
    "root": ["sweetpotato_fibrous_root_system", "sweetpotato_whole_plant"],
    "storage_root": ["sweetpotato_storage_root_exterior", "sweetpotato_storage_root_cross_section", "sweetpotato_root_damage_closeup"],
    "field": ["sweetpotato_field_pattern", "sweetpotato_whole_plant"],
    "planting_material": ["sweetpotato_planting_vine_cutting", "sweetpotato_vine_base"],
    "storage": ["sweetpotato_storage_root_storage", "sweetpotato_storage_root_exterior", "sweetpotato_root_damage_closeup"],
}
DISEASE_VIEWS = {
    "sweetpotato_upper_leaf": ["SWEETPOTATO-DIS-001", "SWEETPOTATO-DIS-003"],
    "sweetpotato_lower_leaf": ["SWEETPOTATO-DIS-001", "SWEETPOTATO-DIS-003"],
    "sweetpotato_leaf_underside": ["SWEETPOTATO-DIS-001", "SWEETPOTATO-DIS-003"],
    "sweetpotato_leaf_lesion_closeup": ["SWEETPOTATO-DIS-003"],
    "sweetpotato_whole_plant": ["SWEETPOTATO-DIS-001", "SWEETPOTATO-DIS-003", "SWEETPOTATO-DIS-004"],
    "sweetpotato_planting_vine_cutting": ["SWEETPOTATO-DIS-001"],
    "sweetpotato_vine_base": ["SWEETPOTATO-DIS-002", "SWEETPOTATO-DIS-003"],
    "sweetpotato_vine_cross_section": ["SWEETPOTATO-DIS-002", "SWEETPOTATO-DIS-003"],
    "sweetpotato_petiole_node": ["SWEETPOTATO-DIS-003"],
    "sweetpotato_fibrous_root_system": ["SWEETPOTATO-DIS-004", "SWEETPOTATO-DIS-006"],
    "sweetpotato_storage_root_exterior": ["SWEETPOTATO-DIS-002", "SWEETPOTATO-DIS-004", "SWEETPOTATO-DIS-005", "SWEETPOTATO-DIS-006"],
    "sweetpotato_storage_root_cross_section": ["SWEETPOTATO-DIS-004", "SWEETPOTATO-DIS-005", "SWEETPOTATO-DIS-006"],
    "sweetpotato_root_damage_closeup": ["SWEETPOTATO-DIS-002", "SWEETPOTATO-DIS-004", "SWEETPOTATO-DIS-005", "SWEETPOTATO-DIS-006"],
    "sweetpotato_field_pattern": ["SWEETPOTATO-DIS-001", "SWEETPOTATO-DIS-002", "SWEETPOTATO-DIS-004"],
    "sweetpotato_storage_root_storage": ["SWEETPOTATO-DIS-005"],
}
NUTRIENT_VIEWS = {
    "N": ["sweetpotato_lower_leaf", "sweetpotato_whole_plant"],
    "P": ["sweetpotato_whole_plant", "sweetpotato_lower_leaf"],
    "K": ["sweetpotato_lower_leaf", "sweetpotato_whole_plant"],
    "S": ["sweetpotato_upper_leaf", "sweetpotato_lower_leaf"],
    "Zn": ["sweetpotato_upper_leaf", "sweetpotato_leaf_lesion_closeup"],
    "Fe": ["sweetpotato_upper_leaf", "sweetpotato_leaf_underside"],
    "Mg": ["sweetpotato_lower_leaf", "sweetpotato_leaf_underside"],
    "Ca": ["sweetpotato_upper_leaf", "sweetpotato_whole_plant"],
}
ABIOTIC_VIEWS = {
    "DROUGHT": ["sweetpotato_whole_plant", "sweetpotato_field_pattern", "sweetpotato_upper_leaf"],
    "WATERLOGGING": ["sweetpotato_whole_plant", "sweetpotato_fibrous_root_system", "sweetpotato_field_pattern"],
    "SALINITY": ["sweetpotato_whole_plant", "sweetpotato_leaf_lesion_closeup", "sweetpotato_field_pattern"],
    "HEAT": ["sweetpotato_upper_leaf", "sweetpotato_whole_plant", "sweetpotato_field_pattern"],
    "COMPACTION": ["sweetpotato_fibrous_root_system", "sweetpotato_field_pattern"],
}
@lru_cache(maxsize=1)
def _bundle():
    path = Path(__file__).resolve().parents[2] / "data" / "sweetpotato" / "mz16_1_sweetpotato_claim_packet_bundle_v1.0.0-draft.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}

def sweetpotato_discovery_leads_for_view(view_tag):
    bundle = _bundle()
    leads = []
    wanted = set(DISEASE_VIEWS.get(view_tag, []))
    for claim in bundle.get("disease_claim_packets", []):
        if claim.get("claim_id") not in wanted:
            continue
        leads.append({
            "card_id": "sweetpotato:" + claim["claim_id"].lower(),
            "common_name": claim["name"], "label": claim["name"],
            "category": claim["category"], "evidence_status": "unreviewed",
            "discovery_status": "draft_quarantined_claim_packet",
            "visual_assessment_allowed": True, "quarantine_flag": True,
            "discriminators": {"for_traits": [claim["visual_claim"]], "against_traits": claim["differentials"]},
            "source_refs": claim["sources"], "source_limitations": claim["limitations"],
            "required_views": claim["views"],
        })
    for lead in bundle.get("nutrient_discovery_leads", []):
        if view_tag in lead["views"]:
            leads.append({
                "card_id": "sweetpotato:nutrient_def_" + lead["code"].lower(),
                "common_name": "Possible " + lead["name"].lower(), "category": "nutrient_def",
                "evidence_status": "draft", "discovery_status": "not_seeded_not_expert_reviewed",
                "visual_assessment_allowed": True,
                "discriminators": {"for_traits": [lead["visual_lead"]], "against_traits": []},
                "source_refs": [], "source_limitations": "Unreviewed discovery lead; confirm with soil and tissue analysis.",
                "required_views": lead["views"],
            })
    for lead in bundle.get("abiotic_stress_leads", []):
        if view_tag in lead["views"]:
            leads.append({
                "card_id": "sweetpotato:abiotic_" + lead["code"].lower(),
                "common_name": "Possible " + lead["name"].lower(), "category": "abiotic",
                "evidence_status": "draft", "discovery_status": "not_seeded_not_expert_reviewed",
                "visual_assessment_allowed": True,
                "discriminators": {"for_traits": [lead["visual_lead"]], "against_traits": []},
                "source_refs": [], "source_limitations": "Unreviewed discovery lead; verify with field history and measurements.",
                "required_views": lead["views"],
            })
    return leads
