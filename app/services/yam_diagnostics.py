"""Yam (Dioscorea spp.) crop-scoped capture and quarantined discovery evidence.

This module supplies capture routing and provisional evidence leads only. It does
not identify pathogens, rank diagnoses, recommend treatment, or grant authority.
"""
from functools import lru_cache
import json
from pathlib import Path

YAM_SPECIES = ("Dioscorea rotundata", "Dioscorea alata", "Dioscorea cayenensis",
               "Dioscorea dumetorum", "Dioscorea bulbifera", "unknown")

YAM_VIEW_ORGAN = {
    "yam_whole_vine": "whole_plant",
    "yam_vine_base": "stem",
    "yam_stem_external": "stem",
    "yam_stem_cross_section": "stem",
    "yam_leaf_upper": "leaf",
    "yam_leaf_lower": "leaf",
    "yam_leaf_lesion_closeup": "leaf",
    "yam_leaf_mosaic_pattern": "leaf",
    "yam_leaf_vein_pattern": "leaf",
    "yam_tendril_and_leaf_node": "vine_node",
    "yam_root_system": "root",
    "yam_tuber_whole": "tuber",
    "yam_tuber_skin_closeup": "tuber",
    "yam_tuber_eye_bud": "tuber",
    "yam_tuber_cut_surface": "tuber_flesh",
    "yam_tuber_rot_margin": "tuber_flesh",
    "yam_tuber_cross_section": "tuber_flesh",
    "yam_field_pattern": "field",
    "yam_storage_conditions": "storage",
}
YAM_CAPTURE_QUALITY_REQUIREMENTS = {
    tag: {"organ": organ, "min_pixels": 400 if organ in ("tuber", "tuber_flesh", "root") else 350,
          "min_sharpness": 45 if "closeup" in tag or "cross_section" in tag or "cut_surface" in tag else 35,
          "max_glare_ratio": 0.08 if "closeup" in tag or "cross_section" in tag or "cut_surface" in tag else 0.12}
    for tag, organ in YAM_VIEW_ORGAN.items()
}
YAM_REQUIRED_VIEWS = {
    "whole_plant": ["yam_whole_vine", "yam_leaf_upper"],
    "leaf": ["yam_leaf_upper", "yam_leaf_lower", "yam_leaf_lesion_closeup"],
    "vine_node": ["yam_tendril_and_leaf_node", "yam_whole_vine"],
    "stem": ["yam_vine_base", "yam_stem_external", "yam_stem_cross_section"],
    "root": ["yam_root_system", "yam_vine_base"],
    "tuber": ["yam_tuber_whole", "yam_tuber_skin_closeup", "yam_tuber_eye_bud"],
    "tuber_flesh": ["yam_tuber_cut_surface", "yam_tuber_rot_margin", "yam_tuber_cross_section"],
    "field": ["yam_field_pattern", "yam_whole_vine"],
    "storage": ["yam_storage_conditions", "yam_tuber_whole"],
}
YAM_DISEASE_VIEWS = {
    "yam_whole_vine": ["YAM-DIS-001", "YAM-DIS-002", "YAM-DIS-006"],
    "yam_leaf_upper": ["YAM-DIS-001", "YAM-DIS-002"],
    "yam_leaf_lower": ["YAM-DIS-001", "YAM-DIS-002"],
    "yam_leaf_lesion_closeup": ["YAM-DIS-001"],
    "yam_leaf_mosaic_pattern": ["YAM-DIS-002"],
    "yam_leaf_vein_pattern": ["YAM-DIS-002"],
    "yam_stem_external": ["YAM-DIS-001", "YAM-DIS-006"],
    "yam_root_system": ["YAM-DIS-003", "YAM-DIS-004", "YAM-DIS-006"],
    "yam_tuber_whole": ["YAM-DIS-003", "YAM-DIS-004", "YAM-DIS-005", "YAM-DIS-006"],
    "yam_tuber_skin_closeup": ["YAM-DIS-003", "YAM-DIS-004", "YAM-DIS-005", "YAM-DIS-006"],
    "yam_tuber_eye_bud": ["YAM-DIS-005", "YAM-DIS-006"],
    "yam_tuber_cut_surface": ["YAM-DIS-003", "YAM-DIS-005"],
    "yam_tuber_rot_margin": ["YAM-DIS-003", "YAM-DIS-005"],
    "yam_tuber_cross_section": ["YAM-DIS-003", "YAM-DIS-004", "YAM-DIS-005"],
    "yam_field_pattern": ["YAM-DIS-001", "YAM-DIS-002", "YAM-DIS-004"],
    "yam_storage_conditions": ["YAM-DIS-003", "YAM-DIS-005", "YAM-DIS-006"],
}

@lru_cache(maxsize=1)
def _bundle():
    path = Path(__file__).resolve().parents[2] / "data" / "yam" / "mz19_1_yam_claim_packet_bundle_v1.0.0-draft.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}

def yam_discovery_leads_for_view(view_tag):
    bundle = _bundle()
    wanted = set(YAM_DISEASE_VIEWS.get(view_tag, []))
    leads = []
    for claim in bundle.get("disease_claim_packets", []):
        if claim.get("claim_id") not in wanted:
            continue
        category = claim.get("category", "fungal")
        leads.append({
            "card_id": "yam:" + claim["claim_id"].lower(),
            "common_name": claim["name"], "label": claim["name"], "category": category,
            "evidence_status": "unreviewed", "discovery_status": "draft_quarantined_claim_packet",
            "visual_assessment_allowed": True, "quarantine_flag": True,
            "discriminators": {"for_traits": [claim["visual_claim"]], "against_traits": claim["differentials"]},
            "source_refs": claim["sources"], "source_limitations": claim["limitations"],
            "required_views": claim["views"],
        })
    for lead in bundle.get("nutrient_discovery_leads", []):
        if view_tag in lead["views"]:
            leads.append({
                "card_id": "yam:nutrient_def_" + lead["code"].lower(),
                "common_name": "Possible " + lead["name"].lower(), "category": "nutrient_def",
                "evidence_status": "draft", "discovery_status": "not_seeded_not_expert_reviewed",
                "visual_assessment_allowed": True,
                "discriminators": {"for_traits": [lead["visual_lead"]], "against_traits": []},
                "source_refs": [], "source_limitations": "Unreviewed lead only. Confirm with representative soil and tissue tests; do not infer nutrient status from images alone.",
                "required_views": lead["views"],
            })
    for lead in bundle.get("abiotic_stress_leads", []):
        if view_tag in lead["views"]:
            leads.append({
                "card_id": "yam:abiotic_" + lead["code"].lower(),
                "common_name": "Possible " + lead["name"].lower(), "category": "abiotic",
                "evidence_status": "draft", "discovery_status": "not_seeded_not_expert_reviewed",
                "visual_assessment_allowed": True,
                "discriminators": {"for_traits": [lead["visual_lead"]], "against_traits": []},
                "source_refs": [], "source_limitations": "Unreviewed lead only. Verify with field history and measured soil/water properties.",
                "required_views": lead["views"],
            })
    return leads
