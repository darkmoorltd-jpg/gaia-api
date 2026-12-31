"""Sorghum bicolor crop-scoped capture profile and quarantined discovery leads."""
from functools import lru_cache
import json
from pathlib import Path

CROP_VIEW_ORGAN = {
    "sorghum_whole_plant": "whole_plant",
    "sorghum_seedling": "seedling",
    "sorghum_upper_leaf": "leaf",
    "sorghum_lower_leaf": "leaf",
    "sorghum_leaf_underside": "leaf",
    "sorghum_leaf_lesion_closeup": "leaf",
    "sorghum_stem_base": "stem",
    "sorghum_stem_split": "stem",
    "sorghum_root_washed": "root",
    "sorghum_tiller_cluster": "tiller",
    "sorghum_boot_stage": "panicle",
    "sorghum_panicle_full": "panicle",
    "sorghum_panicle_closeup": "panicle",
    "sorghum_floret_closeup": "floret",
    "sorghum_grain_closeup": "grain",
    "sorghum_field_pattern": "field",
    "sorghum_seed_lot": "seed"
}
CROP_CAPTURE_QUALITY_REQUIREMENTS = {tag: {"organ": organ, "min_pixels": 400, "min_sharpness": 45 if any(x in tag for x in ("closeup", "cross_section", "split", "lesion")) else (25 if organ == "whole_plant" else 35), "max_glare_ratio": 0.08 if any(x in tag for x in ("closeup", "cross_section", "lesion")) else (0.15 if organ == "whole_plant" else 0.12)} for tag, organ in CROP_VIEW_ORGAN.items()}
CROP_REQUIRED_VIEWS = {
    "whole_plant": [
        "sorghum_whole_plant",
        "sorghum_upper_leaf"
    ],
    "seedling": [
        "sorghum_seedling",
        "sorghum_whole_plant"
    ],
    "leaf": [
        "sorghum_upper_leaf",
        "sorghum_lower_leaf",
        "sorghum_leaf_underside",
        "sorghum_leaf_lesion_closeup"
    ],
    "stem": [
        "sorghum_stem_base",
        "sorghum_stem_split"
    ],
    "root": [
        "sorghum_root_washed",
        "sorghum_stem_base"
    ],
    "tiller": [
        "sorghum_tiller_cluster",
        "sorghum_whole_plant"
    ],
    "panicle": [
        "sorghum_boot_stage",
        "sorghum_panicle_full",
        "sorghum_panicle_closeup"
    ],
    "floret": [
        "sorghum_panicle_closeup",
        "sorghum_floret_closeup"
    ],
    "grain": [
        "sorghum_panicle_closeup",
        "sorghum_grain_closeup"
    ],
    "field": [
        "sorghum_field_pattern",
        "sorghum_whole_plant"
    ],
    "seed": [
        "sorghum_seed_lot",
        "sorghum_grain_closeup"
    ]
}
@lru_cache(maxsize=1)
def _bundle():
    path = Path(__file__).resolve().parents[2] / "data" / "sorghum" / "mz23_sorghum_claim_packet_bundle_v1.0.0-draft.json"
    try: return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError): return {}
def sorghum_discovery_leads_for_view(view_tag):
    bundle = _bundle(); leads = []
    for claim in bundle.get("disease_claim_packets", []):
        if view_tag not in claim.get("views", []): continue
        leads.append({"card_id": "sorghum:" + claim["claim_id"].lower(), "common_name": claim["name"], "label": claim["name"], "category": claim["category"], "evidence_status": "unreviewed", "discovery_status": "draft_quarantined_claim_packet", "visual_assessment_allowed": True, "quarantine_flag": True, "discriminators": {"for_traits": [claim["visual_claim"]], "against_traits": claim["differentials"]}, "source_refs": claim["sources"], "source_limitations": claim["limitations"], "required_views": claim["views"]})
    for lead in bundle.get("nutrient_discovery_leads", []):
        if view_tag in lead["views"]: leads.append({"card_id":"sorghum:nutrient_def_"+lead["code"].lower(),"common_name":"Possible "+lead["name"],"category":"nutrient_def","evidence_status":"draft","discovery_status":"not_seeded_not_expert_reviewed","visual_assessment_allowed":True,"discriminators":{"for_traits":[lead["visual_lead"]],"against_traits":[]},"source_refs":[],"source_limitations":"Draft lead only; soil and tissue analysis required.","required_views":lead["views"]})
    for lead in bundle.get("abiotic_stress_leads", []):
        if view_tag in lead["views"]: leads.append({"card_id":"sorghum:abiotic_"+lead["code"].lower(),"common_name":"Possible "+lead["name"],"category":"abiotic","evidence_status":"draft","discovery_status":"not_seeded_not_expert_reviewed","visual_assessment_allowed":True,"discriminators":{"for_traits":[lead["visual_lead"]],"against_traits":[]},"source_refs":[],"source_limitations":"Draft lead only; verify field history and measured soil/water properties.","required_views":lead["views"]})
    return leads
