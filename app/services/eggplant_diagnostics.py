"""Eggplant (Solanum melongena) observation capture and quarantined discovery leads."""
from functools import lru_cache
import json
from pathlib import Path

EGGPLANT_VIEW_ORGAN = {
    "eggplant_whole_plant": "whole_plant",
    "eggplant_seedling": "seedling",
    "eggplant_upper_leaf": "leaf",
    "eggplant_lower_leaf": "leaf",
    "eggplant_leaf_underside": "leaf",
    "eggplant_leaf_lesion_closeup": "leaf",
    "eggplant_leaf_curl_detail": "leaf",
    "eggplant_stem_base_external": "stem",
    "eggplant_stem_cross_section": "stem",
    "eggplant_root_washed": "root",
    "eggplant_flower_cluster": "flower",
    "eggplant_fruit_cluster": "fruit",
    "eggplant_green_fruit": "fruit",
    "eggplant_ripe_fruit": "fruit",
    "eggplant_fruit_lesion_closeup": "fruit",
    "eggplant_calyx_attachment": "fruit",
    "eggplant_fruit_cross_section": "fruit_flesh",
    "eggplant_field_pattern": "field",
    "eggplant_transplant_plug": "planting_material"
}
EGGPLANT_CAPTURE_QUALITY_REQUIREMENTS = {
    tag: {"organ": organ, "min_pixels": 400 if organ in ("fruit", "fruit_flesh", "root") else 350,
          "min_sharpness": 45 if ("closeup" in tag or "cross_section" in tag or "lesion" in tag) else (25 if organ == "whole_plant" else 35),
          "max_glare_ratio": 0.08 if ("closeup" in tag or "cross_section" in tag or "lesion" in tag) else (0.15 if organ == "whole_plant" else 0.12)}
    for tag, organ in EGGPLANT_VIEW_ORGAN.items()
}
EGGPLANT_REQUIRED_VIEWS = {
    "whole_plant": ["eggplant_whole_plant", "eggplant_upper_leaf"],
    "seedling": ["eggplant_seedling", "eggplant_transplant_plug"],
    "leaf": ["eggplant_upper_leaf", "eggplant_lower_leaf", "eggplant_leaf_underside"],
    "stem": ["eggplant_stem_base_external", "eggplant_stem_cross_section"],
    "root": ["eggplant_root_washed", "eggplant_stem_base_external"],
    "flower": ["eggplant_flower_cluster", "eggplant_whole_plant"],
    "fruit": ["eggplant_fruit_cluster", "eggplant_ripe_fruit", "eggplant_fruit_lesion_closeup", "eggplant_calyx_attachment"],
    "fruit_flesh": ["eggplant_fruit_lesion_closeup", "eggplant_fruit_cross_section"],
    "field": ["eggplant_field_pattern", "eggplant_whole_plant"],
    "planting_material": ["eggplant_transplant_plug", "eggplant_seedling"],
}
EGGPLANT_DISEASE_VIEWS = {
    "eggplant_whole_plant": ["EGG-DIS-001", "EGG-DIS-003", "EGG-DIS-004", "EGG-DIS-007"],
    "eggplant_seedling": ["EGG-DIS-007"],
    "eggplant_upper_leaf": ["EGG-DIS-006", "EGG-DIS-008"],
    "eggplant_lower_leaf": ["EGG-DIS-004", "EGG-DIS-006", "EGG-DIS-008"],
    "eggplant_leaf_underside": ["EGG-DIS-006", "EGG-DIS-008"],
    "eggplant_leaf_lesion_closeup": ["EGG-DIS-002", "EGG-DIS-006", "EGG-DIS-008"],
    "eggplant_stem_base_external": ["EGG-DIS-001", "EGG-DIS-003", "EGG-DIS-007"],
    "eggplant_stem_cross_section": ["EGG-DIS-001", "EGG-DIS-004"],
    "eggplant_root_washed": ["EGG-DIS-001", "EGG-DIS-003", "EGG-DIS-004", "EGG-DIS-007"],
    "eggplant_fruit_cluster": ["EGG-DIS-005"],
    "eggplant_ripe_fruit": ["EGG-DIS-005"],
    "eggplant_fruit_lesion_closeup": ["EGG-DIS-002", "EGG-DIS-003", "EGG-DIS-005"],
    "eggplant_fruit_cross_section": ["EGG-DIS-002", "EGG-DIS-005"],
    "eggplant_field_pattern": ["EGG-DIS-001", "EGG-DIS-003", "EGG-DIS-004"],
}
@lru_cache(maxsize=1)
def _bundle():
    path = Path(__file__).resolve().parents[2] / "data" / "eggplant" / "mz22_1_eggplant_claim_packet_bundle_v1.0.0-draft.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}

def eggplant_discovery_leads_for_view(view_tag):
    bundle = _bundle()
    wanted = set(EGGPLANT_DISEASE_VIEWS.get(view_tag, []))
    leads = []
    for claim in bundle.get("disease_claim_packets", []):
        if claim.get("claim_id") in wanted:
            leads.append({"card_id": "eggplant:" + claim["claim_id"].lower(), "common_name": claim["name"],
                "label": claim["name"], "category": claim.get("category", "unknown"), "evidence_status": "unreviewed",
                "discovery_status": "draft_quarantined_claim_packet", "visual_assessment_allowed": True,
                "quarantine_flag": True, "discriminators": {"for_traits": [claim["visual_claim"]], "against_traits": [claim["differentials"]]},
                "source_refs": claim["sources"], "source_limitations": claim["limitations"], "required_views": claim["views"]})
    for lead in bundle.get("nutrient_discovery_leads", []):
        if view_tag in lead["views"]:
            leads.append({"card_id": "eggplant:nutrient_def_" + lead["code"], "common_name": "Possible " + lead["name"],
                "category": "nutrient_def", "evidence_status": "draft", "discovery_status": "not_seeded_not_expert_reviewed",
                "visual_assessment_allowed": True, "discriminators": {"for_traits": [lead["visual_lead"]], "against_traits": []},
                "source_refs": [], "source_limitations": "Draft lead only; soil and tissue analysis required.", "required_views": lead["views"]})
    for lead in bundle.get("abiotic_stress_leads", []):
        if view_tag in lead["views"]:
            leads.append({"card_id": "eggplant:abiotic_" + lead["code"], "common_name": "Possible " + lead["name"],
                "category": "abiotic", "evidence_status": "draft", "discovery_status": "not_seeded_not_expert_reviewed",
                "visual_assessment_allowed": True, "discriminators": {"for_traits": [lead["visual_lead"]], "against_traits": []},
                "source_refs": [], "source_limitations": "Draft lead only; verify exposure history and measured conditions.", "required_views": lead["views"]})
    for lead in bundle.get("pest_discovery_leads", []):
        if view_tag in lead["views"]:
            leads.append({"card_id": "eggplant:pest_" + lead["code"], "common_name": "Possible " + lead["name"],
                "label": "Possible " + lead["name"], "category": "pest", "evidence_status": "draft",
                "discovery_status": "draft_quarantined_observation_lead", "visual_assessment_allowed": True,
                "quarantine_flag": True, "discriminators": {"for_traits": [lead["note"]], "against_traits": ["Specimen-based identification and non-pest explanations have not been excluded."]},
                "source_refs": [], "source_limitations": lead["note"], "required_views": lead["views"]})
    return leads
