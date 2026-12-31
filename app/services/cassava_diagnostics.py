"""Cassava-specific capture and quarantined discovery evidence.

All claims are provisional. Root rot is represented as a syndrome, not a single
pathogen; species-level attribution requires laboratory evidence.
"""
from functools import lru_cache
import json
from pathlib import Path

CASSAVA_VIEW_ORGAN = {
    "cassava_whole_plant": "whole_plant",
    "cassava_upper_leaf": "leaf",
    "cassava_lower_leaf": "leaf",
    "cassava_leaf_closeup": "leaf",
    "cassava_petiole_axil": "petiole",
    "cassava_green_stem_external": "stem",
    "cassava_woody_stem_canker": "stem",
    "cassava_stem_cutting_buds": "planting_material",
    "cassava_root_system": "root",
    "cassava_storage_root_exterior": "storage_root",
    "cassava_storage_root_cross_section": "storage_root",
    "cassava_root_rot_closeup": "storage_root",
    "cassava_field_pattern": "field",
}
CASSAVA_CAPTURE_QUALITY_REQUIREMENTS = {
    "cassava_whole_plant":{"organ":"whole_plant","min_pixels":400,"min_sharpness":25,"max_glare_ratio":0.15},
    "cassava_upper_leaf":{"organ":"leaf","min_pixels":350,"min_sharpness":35,"max_glare_ratio":0.12},
    "cassava_lower_leaf":{"organ":"leaf","min_pixels":350,"min_sharpness":35,"max_glare_ratio":0.12},
    "cassava_leaf_closeup":{"organ":"leaf","min_pixels":400,"min_sharpness":45,"max_glare_ratio":0.08},
    "cassava_petiole_axil":{"organ":"petiole","min_pixels":350,"min_sharpness":40,"max_glare_ratio":0.10},
    "cassava_green_stem_external":{"organ":"stem","min_pixels":350,"min_sharpness":35,"max_glare_ratio":0.12},
    "cassava_woody_stem_canker":{"organ":"stem","min_pixels":400,"min_sharpness":45,"max_glare_ratio":0.08},
    "cassava_stem_cutting_buds":{"organ":"planting_material","min_pixels":400,"min_sharpness":45,"max_glare_ratio":0.08},
    "cassava_root_system":{"organ":"root","min_pixels":400,"min_sharpness":35,"max_glare_ratio":0.12},
    "cassava_storage_root_exterior":{"organ":"storage_root","min_pixels":400,"min_sharpness":40,"max_glare_ratio":0.10},
    "cassava_storage_root_cross_section":{"organ":"storage_root","min_pixels":400,"min_sharpness":45,"max_glare_ratio":0.08},
    "cassava_root_rot_closeup":{"organ":"storage_root","min_pixels":400,"min_sharpness":45,"max_glare_ratio":0.08},
    "cassava_field_pattern":{"organ":"field","min_pixels":400,"min_sharpness":25,"max_glare_ratio":0.15},
}
CASSAVA_REQUIRED_VIEWS = {
    "whole_plant": ["cassava_whole_plant", "cassava_upper_leaf"],
    "leaf": ["cassava_upper_leaf", "cassava_lower_leaf", "cassava_leaf_closeup"],
    "petiole": ["cassava_petiole_axil", "cassava_upper_leaf"],
    "stem": ["cassava_green_stem_external", "cassava_woody_stem_canker"],
    "planting_material": ["cassava_stem_cutting_buds", "cassava_green_stem_external"],
    "root": ["cassava_root_system", "cassava_storage_root_exterior"],
    "storage_root": ["cassava_storage_root_exterior", "cassava_storage_root_cross_section", "cassava_root_rot_closeup"],
    "field": ["cassava_field_pattern", "cassava_whole_plant"],
}
CASSAVA_NUTRIENT_VIEWS = {
    "N": ["cassava_lower_leaf", "cassava_whole_plant"],
    "P": ["cassava_whole_plant", "cassava_root_system"],
    "K": ["cassava_lower_leaf", "cassava_whole_plant"],
    "S": ["cassava_upper_leaf", "cassava_lower_leaf"],
    "Zn": ["cassava_upper_leaf", "cassava_leaf_closeup"],
    "Fe": ["cassava_upper_leaf", "cassava_leaf_closeup"],
    "Mg": ["cassava_lower_leaf", "cassava_leaf_closeup"],
    "Ca": ["cassava_upper_leaf", "cassava_whole_plant"],
}
CASSAVA_ABIOTIC_VIEWS = {
    "DROUGHT": ["cassava_whole_plant", "cassava_upper_leaf", "cassava_field_pattern"],
    "WATERLOGGING": ["cassava_whole_plant", "cassava_root_system", "cassava_field_pattern"],
    "SALINITY": ["cassava_whole_plant", "cassava_leaf_closeup", "cassava_field_pattern"],
    "ACIDITY": ["cassava_root_system", "cassava_whole_plant"],
    "COMPACTION": ["cassava_root_system", "cassava_field_pattern"],
}
DISEASE_CLAIMS = [
    {"claim_id":"CASSAVA-DIS-001","name":"Cassava mosaic disease","category":"viral",
     "visual_claim":"Mosaic chlorosis with leaflet distortion, narrowing or reduced leaf size may be observed; severity varies by cultivar and plant age.",
     "views":["cassava_upper_leaf","cassava_lower_leaf","cassava_leaf_closeup","cassava_whole_plant"],
     "differentials":["nutrient disorder","mite injury","herbicide injury"],
     "sources":["IITA-CASSAVA-MANUAL","IITA-NIGERIA-GUIDE","IITA-CASSAVA-EVALUATION"],
     "limitations":"Visual symptoms do not identify the virus species or confirm infection; use an appropriate validated assay where confirmation matters."},
    {"claim_id":"CASSAVA-DIS-002","name":"Cassava bacterial blight","category":"bacterial",
     "visual_claim":"Angular, sometimes water-soaked leaf lesions may coalesce into blight; wilting, defoliation, stem/petiole gum exudation and shoot dieback may occur.",
     "views":["cassava_lower_leaf","cassava_leaf_closeup","cassava_petiole_axil","cassava_green_stem_external","cassava_whole_plant"],
     "differentials":["other leaf spots","anthracnose","water stress"],
     "sources":["IITA-CASSAVA-MANUAL","IITA-NIGERIA-GUIDE","NAERLS-CASSAVA"],
     "limitations":"Do not infer Xanthomonas species/pathovar from appearance alone; bacterial isolation or validated molecular testing may be required."},
    {"claim_id":"CASSAVA-DIS-003","name":"Cassava anthracnose disease","category":"fungal",
     "visual_claim":"Canker-like lesions may occur on green or woody stems and around petiole attachment points; petiole distortion, wilting and defoliation may accompany severe damage.",
     "views":["cassava_green_stem_external","cassava_woody_stem_canker","cassava_petiole_axil","cassava_whole_plant"],
     "differentials":["mechanical injury","other stem cankers","insect damage"],
     "sources":["IITA-CASSAVA-MANUAL","IITA-NIGERIA-GUIDE"],
     "limitations":"Canker morphology is not species confirmation; isolate or use a validated assay for pathogen attribution."},
    {"claim_id":"CASSAVA-DIS-004","name":"Cassava root rot syndrome","category":"fungal",
     "visual_claim":"Storage-root tissue breakdown, discoloration, softening or dry/corky decay may be visible after lifting and cutting roots; above-ground symptoms can be absent or nonspecific.",
     "views":["cassava_storage_root_exterior","cassava_storage_root_cross_section","cassava_root_rot_closeup","cassava_root_system","cassava_whole_plant"],
     "differentials":["post-harvest deterioration","mechanical damage","waterlogging or other root-zone stress"],
     "sources":["IITA-ROOT-ROT-REVIEW","NAERLS-CASSAVA"],
     "limitations":"Root rot is a syndrome with multiple possible causes. Do not name a causal organism from a photograph; collect representative tissue for laboratory investigation."},
    {"claim_id":"CASSAVA-DIS-005","name":"Cassava bud necrosis / planting-material bud damage","category":"fungal",
     "visual_claim":"Necrotic or fungal-looking patches around axillary buds on stem cuttings may be associated with reduced bud viability.",
     "views":["cassava_stem_cutting_buds","cassava_green_stem_external"],
     "differentials":["desiccation","mechanical damage","insect injury"],
     "sources":["IITA-STARTING-CASSAVA-FARM"],
     "limitations":"A visual patch does not establish fungal identity or cutting viability; inspect multiple buds and assess sprouting under controlled conditions."},
]
@lru_cache(maxsize=1)
def _bundle():
    p=Path(__file__).resolve().parents[2]/"data"/"cassava"/"mz14_1_cassava_claim_packet_bundle_v1.0.0-draft.json"
    try: return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError): return {}

def cassava_discovery_leads_for_view(view_tag: str) -> list[dict]:
    bundle=_bundle(); leads=[]
    for claim in bundle.get("disease_claim_packets", []):
        if view_tag not in claim.get("views", []): continue
        leads.append({
            "card_id":"cassava:"+claim["claim_id"].lower(),
            "common_name":claim["name"],"label":claim["name"],"category":claim["category"],
            "evidence_status":"unreviewed","discovery_status":"draft_quarantined_claim_packet",
            "visual_assessment_allowed":True,"quarantine_flag":True,
            "discriminators":{"for_traits":[claim["visual_claim"]],"against_traits":claim["differentials"]},
            "source_refs":claim["sources"],"source_limitations":claim["limitations"],
            "required_views":claim["views"],
        })
    for lead in bundle.get("nutrient_discovery_leads", []):
        if view_tag in lead.get("views", []):
            leads.append({"card_id":"cassava:nutrient_def_"+lead["code"].lower(),
                "common_name":"Possible "+lead["name"].lower(),"category":"nutrient_def",
                "evidence_status":"draft","discovery_status":"not_seeded_not_expert_reviewed",
                "visual_assessment_allowed":True,"discriminators":{"for_traits":[lead["visual_lead"]],"against_traits":[]},
                "source_refs":[],"source_limitations":"Unreviewed discovery lead; soil/tissue analysis and local agronomic interpretation are required.",
                "required_views":lead["views"]})
    for lead in bundle.get("abiotic_stress_leads", []):
        if view_tag in lead.get("views", []):
            leads.append({"card_id":"cassava:abiotic_"+lead["code"].lower(),
                "common_name":"Possible "+lead["name"].lower(),"category":"abiotic",
                "evidence_status":"draft","discovery_status":"not_seeded_not_expert_reviewed",
                "visual_assessment_allowed":True,"discriminators":{"for_traits":[lead["visual_lead"]],"against_traits":[]},
                "source_refs":[],"source_limitations":"Unreviewed discovery lead; verify with field history and soil/water measurements.",
                "required_views":lead["views"]})
    return leads
