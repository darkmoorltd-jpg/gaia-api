"""Theobroma cacao crop-scoped capture profile and quarantined discovery leads."""
from functools import lru_cache
import json
from pathlib import Path

CROP_VIEW_ORGAN = {
    "cocoa_whole_tree": "whole_plant",
    "cocoa_canopy": "canopy",
    "cocoa_young_leaf": "leaf",
    "cocoa_mature_leaf": "leaf",
    "cocoa_leaf_underside": "leaf",
    "cocoa_leaf_lesion_closeup": "leaf",
    "cocoa_swollen_shoot": "shoot",
    "cocoa_stem_canker_external": "stem",
    "cocoa_stem_canker_margin": "stem",
    "cocoa_bark_cross_section": "stem",
    "cocoa_flower_cushion": "flower",
    "cocoa_cherelle": "pod",
    "cocoa_immature_pod": "pod",
    "cocoa_mature_pod": "pod",
    "cocoa_pod_lesion_closeup": "pod",
    "cocoa_pod_cross_section": "pod_flesh",
    "cocoa_root_collar": "root",
    "cocoa_root_washed": "root",
    "cocoa_field_pattern": "field"
}
CROP_CAPTURE_QUALITY_REQUIREMENTS = {tag: {"organ": organ, "min_pixels": 400, "min_sharpness": 45 if any(x in tag for x in ("closeup", "cross_section", "split", "lesion")) else (25 if organ == "whole_plant" else 35), "max_glare_ratio": 0.08 if any(x in tag for x in ("closeup", "cross_section", "lesion")) else (0.15 if organ == "whole_plant" else 0.12)} for tag, organ in CROP_VIEW_ORGAN.items()}
CROP_REQUIRED_VIEWS = {
    "whole_plant": [
        "cocoa_whole_tree",
        "cocoa_canopy"
    ],
    "leaf": [
        "cocoa_young_leaf",
        "cocoa_mature_leaf",
        "cocoa_leaf_underside"
    ],
    "shoot": [
        "cocoa_swollen_shoot",
        "cocoa_young_leaf"
    ],
    "stem": [
        "cocoa_stem_canker_external",
        "cocoa_stem_canker_margin",
        "cocoa_bark_cross_section"
    ],
    "flower": [
        "cocoa_flower_cushion",
        "cocoa_cherelle"
    ],
    "pod": [
        "cocoa_immature_pod",
        "cocoa_mature_pod",
        "cocoa_pod_lesion_closeup"
    ],
    "pod_flesh": [
        "cocoa_pod_lesion_closeup",
        "cocoa_pod_cross_section"
    ],
    "root": [
        "cocoa_root_collar",
        "cocoa_root_washed"
    ],
    "field": [
        "cocoa_field_pattern",
        "cocoa_whole_tree"
    ],
    "canopy": [
        "cocoa_canopy",
        "cocoa_whole_tree"
    ]
}
@lru_cache(maxsize=1)
def _bundle():
    path = Path(__file__).resolve().parents[2] / "data" / "cocoa" / "mz23_cocoa_claim_packet_bundle_v1.0.0-draft.json"
    try: return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError): return {}
def cocoa_discovery_leads_for_view(view_tag):
    bundle = _bundle(); leads = []
    for claim in bundle.get("disease_claim_packets", []):
        if view_tag not in claim.get("views", []): continue
        leads.append({"card_id": "cocoa:" + claim["claim_id"].lower(), "common_name": claim["name"], "label": claim["name"], "category": claim["category"], "evidence_status": "unreviewed", "discovery_status": "draft_quarantined_claim_packet", "visual_assessment_allowed": True, "quarantine_flag": True, "discriminators": {"for_traits": [claim["visual_claim"]], "against_traits": claim["differentials"]}, "source_refs": claim["sources"], "source_limitations": claim["limitations"], "required_views": claim["views"]})
    for lead in bundle.get("nutrient_discovery_leads", []):
        if view_tag in lead["views"]: leads.append({"card_id":"cocoa:nutrient_def_"+lead["code"].lower(),"common_name":"Possible "+lead["name"],"category":"nutrient_def","evidence_status":"draft","discovery_status":"not_seeded_not_expert_reviewed","visual_assessment_allowed":True,"discriminators":{"for_traits":[lead["visual_lead"]],"against_traits":[]},"source_refs":[],"source_limitations":"Draft lead only; soil and tissue analysis required.","required_views":lead["views"]})
    for lead in bundle.get("abiotic_stress_leads", []):
        if view_tag in lead["views"]: leads.append({"card_id":"cocoa:abiotic_"+lead["code"].lower(),"common_name":"Possible "+lead["name"],"category":"abiotic","evidence_status":"draft","discovery_status":"not_seeded_not_expert_reviewed","visual_assessment_allowed":True,"discriminators":{"for_traits":[lead["visual_lead"]],"against_traits":[]},"source_refs":[],"source_limitations":"Draft lead only; verify field history and measured soil/water properties.","required_views":lead["views"]})
    return leads
