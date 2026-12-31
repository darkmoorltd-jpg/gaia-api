"""Pennisetum glaucum (syn. Cenchrus americanus) crop-scoped capture profile and quarantined discovery leads."""
from functools import lru_cache
import json
from pathlib import Path

CROP_VIEW_ORGAN = {
    "millet_whole_plant": "whole_plant",
    "millet_seedling": "seedling",
    "millet_upper_leaf": "leaf",
    "millet_lower_leaf": "leaf",
    "millet_leaf_underside": "leaf",
    "millet_leaf_lesion_closeup": "leaf",
    "millet_stem_base": "stem",
    "millet_stem_cross_section": "stem",
    "millet_root_washed": "root",
    "millet_tiller_cluster": "tiller",
    "millet_boot_stage": "panicle",
    "millet_panicle_full": "panicle",
    "millet_panicle_closeup": "panicle",
    "millet_floret_closeup": "floret",
    "millet_grain_closeup": "grain",
    "millet_field_pattern": "field",
    "millet_seed_lot": "seed"
}
CROP_CAPTURE_QUALITY_REQUIREMENTS = {tag: {"organ": organ, "min_pixels": 400, "min_sharpness": 45 if any(x in tag for x in ("closeup", "cross_section", "split", "lesion")) else (25 if organ == "whole_plant" else 35), "max_glare_ratio": 0.08 if any(x in tag for x in ("closeup", "cross_section", "lesion")) else (0.15 if organ == "whole_plant" else 0.12)} for tag, organ in CROP_VIEW_ORGAN.items()}
CROP_REQUIRED_VIEWS = {
    "whole_plant": [
        "millet_whole_plant",
        "millet_upper_leaf"
    ],
    "seedling": [
        "millet_seedling",
        "millet_whole_plant"
    ],
    "leaf": [
        "millet_upper_leaf",
        "millet_lower_leaf",
        "millet_leaf_underside",
        "millet_leaf_lesion_closeup"
    ],
    "stem": [
        "millet_stem_base",
        "millet_stem_cross_section"
    ],
    "root": [
        "millet_root_washed",
        "millet_stem_base"
    ],
    "tiller": [
        "millet_tiller_cluster",
        "millet_whole_plant"
    ],
    "panicle": [
        "millet_boot_stage",
        "millet_panicle_full",
        "millet_panicle_closeup"
    ],
    "floret": [
        "millet_panicle_closeup",
        "millet_floret_closeup"
    ],
    "grain": [
        "millet_panicle_closeup",
        "millet_grain_closeup"
    ],
    "field": [
        "millet_field_pattern",
        "millet_whole_plant"
    ],
    "seed": [
        "millet_seed_lot",
        "millet_grain_closeup"
    ]
}
@lru_cache(maxsize=1)
def _bundle():
    path = Path(__file__).resolve().parents[2] / "data" / "millet" / "mz23_millet_claim_packet_bundle_v1.0.0-draft.json"
    try: return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError): return {}
def millet_discovery_leads_for_view(view_tag):
    bundle = _bundle(); leads = []
    for claim in bundle.get("disease_claim_packets", []):
        if view_tag not in claim.get("views", []): continue
        leads.append({"card_id": "millet:" + claim["claim_id"].lower(), "common_name": claim["name"], "label": claim["name"], "category": claim["category"], "evidence_status": "unreviewed", "discovery_status": "draft_quarantined_claim_packet", "visual_assessment_allowed": True, "quarantine_flag": True, "discriminators": {"for_traits": [claim["visual_claim"]], "against_traits": claim["differentials"]}, "source_refs": claim["sources"], "source_limitations": claim["limitations"], "required_views": claim["views"]})
    for lead in bundle.get("nutrient_discovery_leads", []):
        if view_tag in lead["views"]: leads.append({"card_id":"millet:nutrient_def_"+lead["code"].lower(),"common_name":"Possible "+lead["name"],"category":"nutrient_def","evidence_status":"draft","discovery_status":"not_seeded_not_expert_reviewed","visual_assessment_allowed":True,"discriminators":{"for_traits":[lead["visual_lead"]],"against_traits":[]},"source_refs":[],"source_limitations":"Draft lead only; soil and tissue analysis required.","required_views":lead["views"]})
    for lead in bundle.get("abiotic_stress_leads", []):
        if view_tag in lead["views"]: leads.append({"card_id":"millet:abiotic_"+lead["code"].lower(),"common_name":"Possible "+lead["name"],"category":"abiotic","evidence_status":"draft","discovery_status":"not_seeded_not_expert_reviewed","visual_assessment_allowed":True,"discriminators":{"for_traits":[lead["visual_lead"]],"against_traits":[]},"source_refs":[],"source_limitations":"Draft lead only; verify field history and measured soil/water properties.","required_views":lead["views"]})
    return leads
