"""Pepper (Capsicum spp.) capture and quarantined discovery evidence.

Farmer-declared species is metadata only; this module never infers species.
All claim packets are draft leads, not diagnoses or treatment authority.
"""
from functools import lru_cache
import json
from pathlib import Path

PEPPER_VIEW_ORGAN = {
    "pepper_whole_plant": "whole_plant",
    "pepper_seedling": "seedling",
    "pepper_upper_leaf": "leaf",
    "pepper_lower_leaf": "leaf",
    "pepper_leaf_underside": "leaf",
    "pepper_leaf_lesion_closeup": "leaf",
    "pepper_leaf_curl_detail": "leaf",
    "pepper_stem_base_external": "stem",
    "pepper_stem_cross_section": "stem",
    "pepper_root_washed": "root",
    "pepper_flower_cluster": "flower",
    "pepper_green_fruit_cluster": "fruit",
    "pepper_ripe_fruit": "fruit",
    "pepper_fruit_lesion_closeup": "fruit",
    "pepper_calyx_attachment": "fruit",
    "pepper_fruit_cross_section": "fruit_flesh",
    "pepper_field_pattern": "field",
    "pepper_transplant_plug": "planting_material",
}
PEPPER_CAPTURE_QUALITY_REQUIREMENTS = {
    tag: {
        "organ": organ,
        "min_pixels": 400 if organ in ("fruit", "fruit_flesh", "root") else 350,
        "min_sharpness": 45 if ("closeup" in tag or "cross_section" in tag or "lesion" in tag) else (25 if organ == "whole_plant" else 35),
        "max_glare_ratio": 0.08 if ("closeup" in tag or "cross_section" in tag or "lesion" in tag) else (0.15 if organ == "whole_plant" else 0.12),
    }
    for tag, organ in PEPPER_VIEW_ORGAN.items()
}
PEPPER_REQUIRED_VIEWS = {
    "whole_plant": ["pepper_whole_plant", "pepper_upper_leaf"],
    "seedling": ["pepper_seedling", "pepper_transplant_plug"],
    "leaf": ["pepper_upper_leaf", "pepper_lower_leaf", "pepper_leaf_underside"],
    "stem": ["pepper_stem_base_external", "pepper_stem_cross_section"],
    "root": ["pepper_root_washed", "pepper_stem_base_external"],
    "flower": ["pepper_flower_cluster", "pepper_whole_plant"],
    "fruit": ["pepper_green_fruit_cluster", "pepper_ripe_fruit", "pepper_fruit_lesion_closeup", "pepper_calyx_attachment"],
    "fruit_flesh": ["pepper_fruit_lesion_closeup", "pepper_fruit_cross_section"],
    "field": ["pepper_field_pattern", "pepper_whole_plant"],
    "planting_material": ["pepper_transplant_plug", "pepper_seedling"],
}
PEPPER_DISEASE_VIEWS = {
    "pepper_whole_plant": ["PEP-DIS-003", "PEP-DIS-004", "PEP-DIS-006", "PEP-DIS-008"],
    "pepper_upper_leaf": ["PEP-DIS-001", "PEP-DIS-002", "PEP-DIS-005", "PEP-DIS-007"],
    "pepper_lower_leaf": ["PEP-DIS-001", "PEP-DIS-002", "PEP-DIS-005"],
    "pepper_leaf_underside": ["PEP-DIS-001", "PEP-DIS-002", "PEP-DIS-005"],
    "pepper_leaf_lesion_closeup": ["PEP-DIS-001", "PEP-DIS-002", "PEP-DIS-005"],
    "pepper_leaf_curl_detail": ["PEP-DIS-006", "PEP-DIS-007"],
    "pepper_stem_base_external": ["PEP-DIS-003", "PEP-DIS-004"],
    "pepper_stem_cross_section": ["PEP-DIS-003", "PEP-DIS-004"],
    "pepper_root_washed": ["PEP-DIS-003", "PEP-DIS-004", "PEP-DIS-008"],
    "pepper_green_fruit_cluster": ["PEP-DIS-001", "PEP-DIS-008"],
    "pepper_ripe_fruit": ["PEP-DIS-001", "PEP-DIS-008"],
    "pepper_fruit_lesion_closeup": ["PEP-DIS-001", "PEP-DIS-008"],
    "pepper_fruit_cross_section": ["PEP-DIS-008"],
    "pepper_field_pattern": ["PEP-DIS-003", "PEP-DIS-004", "PEP-DIS-006", "PEP-DIS-007", "PEP-DIS-008"],
}
@lru_cache(maxsize=1)
def _bundle():
    path = Path(__file__).resolve().parents[2] / "data" / "pepper" / "mz21_1_pepper_claim_packet_bundle_v1.0.0-draft.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}

def pepper_discovery_leads_for_view(view_tag):
    bundle = _bundle()
    wanted = set(PEPPER_DISEASE_VIEWS.get(view_tag, []))
    leads = []
    for claim in bundle.get("disease_claim_packets", []):
        if claim.get("claim_id") in wanted:
            leads.append({
                "card_id": "pepper:" + claim["claim_id"].lower(),
                "common_name": claim["name"], "label": claim["name"],
                "category": claim.get("category", "fungal"),
                "evidence_status": "unreviewed",
                "discovery_status": "draft_quarantined_claim_packet",
                "visual_assessment_allowed": True, "quarantine_flag": True,
                "discriminators": {"for_traits": [claim["visual_claim"]], "against_traits": claim["differentials"]},
                "source_refs": claim["sources"], "source_limitations": claim["limitations"],
                "required_views": claim["views"],
            })
    for lead in bundle.get("nutrient_discovery_leads", []):
        if view_tag in lead["views"]:
            leads.append({
                "card_id": "pepper:nutrient_def_" + lead["code"],
                "common_name": "Possible " + lead["name"].lower(),
                "category": "nutrient_def", "evidence_status": "draft",
                "discovery_status": "not_seeded_not_expert_reviewed",
                "visual_assessment_allowed": True,
                "discriminators": {"for_traits": [lead["visual_lead"]], "against_traits": []},
                "source_refs": [], "source_limitations": "Draft lead only; soil and tissue analysis required before nutrient conclusions.",
                "required_views": lead["views"],
            })
    for lead in bundle.get("abiotic_stress_leads", []):
        if view_tag in lead["views"]:
            leads.append({
                "card_id": "pepper:abiotic_" + lead["code"],
                "common_name": "Possible " + lead["name"],
                "category": "abiotic", "evidence_status": "draft",
                "discovery_status": "not_seeded_not_expert_reviewed",
                "visual_assessment_allowed": True,
                "discriminators": {"for_traits": [lead["visual_lead"]], "against_traits": []},
                "source_refs": [], "source_limitations": "Draft lead only; verify exposure history and measured soil/water properties.",
                "required_views": lead["views"],
            })
    for lead in bundle.get("pest_discovery_leads", []):
        if view_tag in lead["views"]:
            leads.append({
                "card_id": "pepper:pest_" + lead["code"],
                "common_name": "Possible " + lead["name"].lower(),
                "label": "Possible " + lead["name"].lower(),
                "category": "pest", "evidence_status": "draft",
                "discovery_status": "draft_quarantined_observation_lead",
                "visual_assessment_allowed": True, "quarantine_flag": True,
                "discriminators": {"for_traits": [lead["note"]], "against_traits": ["A specimen-based identification or alternative abiotic/infectious explanation has not been excluded."]},
                "source_refs": [], "source_limitations": "Unreviewed entomology lead only. Do not infer insect species or prescribe control from an image.",
                "required_views": lead["views"],
            })
    return leads
