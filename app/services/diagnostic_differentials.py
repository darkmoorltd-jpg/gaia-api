"""Structured differential evidence and escalation policy for crop diagnostic cases.

This module organizes retrieved evidence. It does not infer diagnoses or issue treatment.
"""
from __future__ import annotations

from typing import Any
from functools import lru_cache
from app.services.cassava_diagnostics import cassava_discovery_leads_for_view
from app.services.potato_diagnostics import potato_discovery_leads_for_view
from app.services.sweetpotato_diagnostics import sweetpotato_discovery_leads_for_view
from app.services.soybean_diagnostics import soybean_discovery_leads_for_view
from app.services.groundnut_diagnostics import groundnut_discovery_leads_for_view
from app.services.yam_diagnostics import YAM_VIEW_ORGAN, yam_discovery_leads_for_view
from app.services.tomato_diagnostics import tomato_discovery_leads_for_view
from app.services.pepper_diagnostics import pepper_discovery_leads_for_view
from app.services.eggplant_diagnostics import eggplant_discovery_leads_for_view
from app.services.cocoa_diagnostics import cocoa_discovery_leads_for_view
from app.services.millet_diagnostics import millet_discovery_leads_for_view
from app.services.sorghum_diagnostics import sorghum_discovery_leads_for_view

DIFFERENTIAL_DOMAINS = {
    "fungal": "infectious_disease",
    "fungal_complex": "infectious_disease",
    "mixed_soilborne_complex": "infectious_disease",
    "oomycete": "infectious_disease",
    "bacterial_complex": "infectious_disease",
    "bacterial": "infectious_disease",
    "viral": "infectious_disease",
    "pest": "biotic_other",
    "nutrient_def": "nutrient_deficiency",
    "abiotic": "abiotic_stress",
    "root_rot_syndrome": "infectious_disease",
}

CONTEXT_REQUIREMENTS = {
    "nutrient_def": [
        "growth_stage", "soil_test", "tissue_test", "soil_ph",
        "field_pattern", "fertilizer_history",
    ],
    "abiotic": [
        "growth_stage", "field_pattern", "weather_history",
        "irrigation_or_waterlogging_history", "soil_test", "herbicide_or_spray_history",
    ],
}

LAB_ESCALATION = {
    "oomycete": {
        "trigger": "Suspected potato late blight with expanding water-soaked lesions, humid-weather sporulation or tuber involvement.",
        "tests": ["Submit representative lesion margins to a qualified plant diagnostic laboratory for microscopy and a validated Phytophthora infestans assay selected by the laboratory."],
    },
    "bacterial_complex": {
        "trigger": "Potato blackleg or soft-rot symptoms where species attribution or seed-tuber movement decisions matter.",
        "tests": ["Bacterial isolation and validated molecular identification for Pectobacterium and Dickeya species selected by a qualified laboratory; do not infer species from visual symptoms."],
    },
    "fungal": {
        "trigger": "Suspected fungal disease with overlapping lesion patterns, quarantine concern, or no discriminating field evidence.",
        "tests": ["Microscopy and pathogen isolation or validated molecular assay selected by a qualified plant diagnostic laboratory."],
    },
    "bacterial": {
        "trigger": "Suspected bacterial wilt/stalk rot, wet or rapidly advancing tissue decay, or species-level identity affects control.",
        "tests": ["Bacterial isolation and validated species/pathovar-specific molecular confirmation."],
    },
    "viral": {
        "trigger": "Suspected viral mosaic/stripe/stunting or mixed-virus syndrome; symptoms overlap nutrient and herbicide injury.",
        "tests": ["Validated ELISA or RT-PCR panel selected for the crop, region and suspected virus complex."],
    },
    "pest": {
        "trigger": "Suspected insect or nematode damage where pest identity affects management or planting-material decisions.",
        "tests": ["Collect representative insects, damaged vines and root samples for qualified morphological identification; use nematode extraction or validated molecular identification where indicated. Do not assign pest species from image appearance alone."],
    },
    "root_rot_syndrome": {
        "trigger": "Cassava storage-root decay with uncertain cause; field appearance cannot distinguish the causal organism or exclude noninfectious injury.",
        "tests": ["Submit representative advancing lesion margins and unaffected comparison tissue to a qualified plant diagnostic laboratory for microscopy, isolation and/or a validated molecular panel selected by the laboratory; consider oomycete and bacterial causes as well as fungi."],
    },
    "nutrient_def": {
        "trigger": "A nutrient deficiency remains plausible or fertilizer action is being considered.",
        "tests": ["Representative soil analysis including pH and locally relevant available nutrients.", "Plant tissue analysis sampled at the laboratory-recommended growth stage."],
    },
    "abiotic": {
        "trigger": "Symptoms are spatially patterned, follow weather/irrigation/spray events, or overlap infectious disease.",
        "tests": ["Soil pH and electrical conductivity where relevant.", "Soil drainage/compaction assessment and water-quality analysis where indicated.", "Herbicide product, rate, timing and spray-drift investigation where indicated."],
    },
}


MAIZE_DISCOVERY_LEADS = [
    {
        "card_id": "maize:nutrient_def_nitrogen", "label": "Possible nitrogen deficiency", "category": "nutrient_def",
        "required_views": ["lower_leaf", "whole_plant"],
        "discriminators": {
            "for_traits": ["older lower leaves yellow first", "yellowing begins at leaf tip and follows the midrib in an inverted V pattern", "spindly or stunted plant"],
            "against_traits": ["symptoms confined to newest whorl leaves", "discrete lesions with defined margins or visible pathogen structures"],
        },
        "source_refs": [{"source_id": "NAERLS_SAMMAZ63", "title": "NAERLS National Farmers Help Line — SAMMAZ 63 nutrient deficiency symptoms", "url": "https://nfhl.naerls.gov.ng/index.php?action=faq&artlang=en&cat=140&id=7", "supports": ["maize N deficiency field symptoms"], "limitation": "Variety-linked Nigerian extension material; visual signs are not a nutrient assay."}, {"source_id": "SDSU_CORN_NUTRIENTS", "title": "South Dakota State University Extension — Monitoring Corn Nutrient Deficiencies", "url": "https://extension.sdstate.edu/monitoring-corn-nutrient-deficiencies-traditional-and-precision-ag-approach", "supports": ["older-leaf V-shaped N chlorosis"], "limitation": "US extension; local soil and tissue interpretation still required."}],
    },
    {
        "card_id": "maize:nutrient_def_phosphorus", "label": "Possible phosphorus deficiency", "category": "nutrient_def",
        "required_views": ["lower_leaf", "whole_plant"],
        "discriminators": {
            "for_traits": ["older leaves or leaf margins show reddish to purplish coloration", "young plants appear dark green and stunted"],
            "against_traits": ["only newest leaves show interveinal chlorosis", "distinct expanding necrotic lesions or sporulation"],
        },
        "source_refs": [{"source_id": "NAERLS_SAMMAZ63", "title": "NAERLS National Farmers Help Line — SAMMAZ 63 nutrient deficiency symptoms", "url": "https://nfhl.naerls.gov.ng/index.php?action=faq&artlang=en&cat=140&id=7", "supports": ["early maize P purpling"], "limitation": "Purpling is nonspecific and can follow cool, wet, dry or root-restricting conditions."}, {"source_id": "FAO_LADA_CROP_STRESS", "title": "FAO LADA Manual — field indicators and nutrient deficiencies", "url": "https://www.fao.org/fileadmin/templates/nr/kagera/Documents/LADA_manuals/MANUAL2_final_draft.pdf#page=74", "supports": ["visual symptoms overlap with other stressors"], "limitation": "General field assessment guidance, not a maize nutrient assay."}],
    },
    {
        "card_id": "maize:nutrient_def_potassium", "label": "Possible potassium deficiency", "category": "nutrient_def",
        "required_views": ["lower_leaf", "whole_plant"],
        "discriminators": {
            "for_traits": ["older lower leaves show yellowing and necrosis along tips and outer margins", "marginal scorch progresses upward from older to younger leaves"],
            "against_traits": ["youngest leaves alone show uniform chlorosis", "lesions are discrete and bounded rather than marginal"],
        },
        "source_refs": [{"source_id": "NAERLS_SAMMAZ63", "title": "NAERLS National Farmers Help Line — SAMMAZ 63 nutrient deficiency symptoms", "url": "https://nfhl.naerls.gov.ng/index.php?action=faq&artlang=en&cat=140&id=7", "supports": ["lower-leaf K streaking and marginal scorch"], "limitation": "Visual signs are not a substitute for soil/tissue testing."}, {"source_id": "SDSU_CORN_NUTRIENTS", "title": "South Dakota State University Extension — Monitoring Corn Nutrient Deficiencies", "url": "https://extension.sdstate.edu/monitoring-corn-nutrient-deficiencies-traditional-and-precision-ag-approach", "supports": ["older-leaf K marginal necrosis"], "limitation": "US extension; local thresholds are not inferred."}],
    },
    {
        "card_id": "maize:nutrient_def_sulfur", "label": "Possible sulfur deficiency", "category": "nutrient_def",
        "required_views": ["upper_whorl", "lower_leaf", "whole_plant"],
        "discriminators": {
            "for_traits": ["newer leaves appear uniformly pale green or yellow", "young leaves show pale interveinal striping", "stunted or slender growth"],
            "against_traits": ["older leaves are affected first with a strong inverted V pattern", "only old leaf margins show necrosis"],
        },
        "source_refs": [{"source_id": "NAERLS_SAMMAZ63", "title": "NAERLS National Farmers Help Line — SAMMAZ 63 nutrient deficiency symptoms", "url": "https://nfhl.naerls.gov.ng/index.php?action=faq&artlang=en&cat=140&id=7", "supports": ["young-leaf sulfur paling and light veins"], "limitation": "Symptoms overlap with N deficiency and other stress."}, {"source_id": "SDSU_CORN_NUTRIENTS", "title": "South Dakota State University Extension — Monitoring Corn Nutrient Deficiencies", "url": "https://extension.sdstate.edu/monitoring-corn-nutrient-deficiencies-traditional-and-precision-ag-approach", "supports": ["S deficiency in newest leaves"], "limitation": "US extension; requires local soil/tissue interpretation."}],
    },
    {
        "card_id": "maize:nutrient_def_zinc", "label": "Possible zinc deficiency", "category": "nutrient_def",
        "required_views": ["upper_whorl", "whole_plant"],
        "discriminators": {
            "for_traits": ["newer upper leaves show broad pale or white bands on both sides of the midrib", "interveinal striping begins near the leaf base", "shortened internodes and stunting"],
            "against_traits": ["only older lower leaves show V-shaped yellowing", "uniform damage limited to spray-exposed leaf surfaces"],
        },
        "source_refs": [{"source_id": "NAERLS_SAMMAZ63", "title": "NAERLS National Farmers Help Line — SAMMAZ 63 nutrient deficiency symptoms", "url": "https://nfhl.naerls.gov.ng/index.php?action=faq&artlang=en&cat=140&id=7", "supports": ["pale leaf base and interveinal zinc streaks"], "limitation": "Visual signs are not proof of zinc deficiency."}, {"source_id": "SDSU_CORN_NUTRIENTS", "title": "South Dakota State University Extension — Monitoring Corn Nutrient Deficiencies", "url": "https://extension.sdstate.edu/monitoring-corn-nutrient-deficiencies-traditional-and-precision-ag-approach", "supports": ["upper-canopy zinc striping"], "limitation": "US extension; confirm with locally interpreted tissue and soil tests."}],
    },
    {
        "card_id": "maize:nutrient_def_magnesium", "label": "Possible magnesium deficiency", "category": "nutrient_def",
        "required_views": ["lower_leaf", "whole_plant"],
        "discriminators": {
            "for_traits": ["older lower leaves show interveinal yellow or white streaking with greener veins", "severe symptoms progress to reddish-purple tissue or marginal necrosis"],
            "against_traits": ["youngest leaves are uniformly pale while older leaves remain green", "lesions have discrete pathogen-like margins"],
        },
        "source_refs": [{"source_id": "NAERLS_SAMMAZ63", "title": "NAERLS National Farmers Help Line — SAMMAZ 63 nutrient deficiency symptoms", "url": "https://nfhl.naerls.gov.ng/index.php?action=faq&artlang=en&cat=140&id=7", "supports": ["older-leaf magnesium chlorosis with green veins"], "limitation": "Visual signs overlap with other nutrient and abiotic disorders."}, {"source_id": "SDSU_CORN_NUTRIENTS", "title": "South Dakota State University Extension — Monitoring Corn Nutrient Deficiencies", "url": "https://extension.sdstate.edu/monitoring-corn-nutrient-deficiencies-traditional-and-precision-ag-approach", "supports": ["lower-leaf Mg interveinal striping"], "limitation": "US extension; no local tissue threshold is asserted."}],
    },
    {
        "card_id": "maize:nutrient_def_iron", "label": "Possible iron deficiency", "category": "nutrient_def",
        "required_views": ["upper_whorl", "whole_plant"],
        "discriminators": {
            "for_traits": ["newest leaves show interveinal chlorosis with veins remaining greener", "young leaf tissue becomes pale green to yellow"],
            "against_traits": ["older leaves show the earliest V-shaped midrib chlorosis", "marginal necrosis begins on older leaves"],
        },
        "source_refs": [{"source_id": "SDSU_CORN_NUTRIENTS", "title": "South Dakota State University Extension — Monitoring Corn Nutrient Deficiencies", "url": "https://extension.sdstate.edu/monitoring-corn-nutrient-deficiencies-traditional-and-precision-ag-approach", "supports": ["young-leaf iron chlorosis"], "limitation": "Iron deficiency requires soil/tissue context; high-pH and other root-zone factors matter."}, {"source_id": "UGA_CORN_DIAGNOSTIC", "title": "University of Georgia — Georgia Corn Diagnostic Guide", "url": "https://fieldreport.caes.uga.edu/publications/B1221/georgia-corn-diagnostic-guide/", "supports": ["upper-leaf iron interveinal chlorosis"], "limitation": "US regional guide; not a Nigerian prevalence claim."}],
    },
    {
        "card_id": "maize:nutrient_def_calcium", "label": "Possible calcium deficiency", "category": "nutrient_def",
        "required_views": ["upper_whorl", "whole_plant"],
        "discriminators": {
            "for_traits": ["newest leaves show pale or whitish tip injury or spots", "emerging leaves are distorted, curled or stick together near the whorl", "growth point appears stunted"],
            "against_traits": ["older leaves alone show marginal scorch", "lesions are discrete and expanding with pathogen signs"],
        },
        "source_refs": [{"source_id": "SDSU_CORN_NUTRIENTS", "title": "South Dakota State University Extension — Monitoring Corn Nutrient Deficiencies", "url": "https://extension.sdstate.edu/monitoring-corn-nutrient-deficiencies-traditional-and-precision-ag-approach", "supports": ["young-leaf calcium symptom descriptions"], "limitation": "Visual symptoms are not a tissue diagnosis."}, {"source_id": "UGA_CORN_DIAGNOSTIC", "title": "University of Georgia — Georgia Corn Diagnostic Guide", "url": "https://fieldreport.caes.uga.edu/publications/B1221/georgia-corn-diagnostic-guide/", "supports": ["young-leaf calcium injury"], "limitation": "US regional guide; confirm locally."}],
    },
    {
        "card_id": "maize:abiotic_drought_heat", "label": "Drought / heat stress", "category": "abiotic",
        "required_views": ["whole_plant", "upper_blade"],
        "discriminators": {
            "for_traits": ["leaves roll tightly or wilt during hot periods", "foliage appears grey-green or desiccated", "symptoms track dry or exposed field zones"],
            "against_traits": ["soil is saturated and plants show waterlogging context", "discrete lesions or pathogen structures explain the pattern"],
        },
        "source_refs": [{"source_id": "SDSU_CORN_NUTRIENTS", "title": "South Dakota State University Extension — Monitoring Corn Nutrient Deficiencies", "url": "https://extension.sdstate.edu/monitoring-corn-nutrient-deficiencies-traditional-and-precision-ag-approach", "supports": ["corn drought rolling and grey-green foliage"], "limitation": "US extension; confirm with soil moisture and weather records."}, {"source_id": "NAADS_MAIZE_GUIDE", "title": "Uganda NAADS — Maize Growers Guide", "url": "https://www.naads.or.ug/wp-content/uploads/2021/02/maize-growers-guide-zas.pdf#page=4", "supports": ["maize drought and heat sensitivity around flowering"], "limitation": "Regional agronomy guide; not an image-only diagnosis."}],
    },
    {
        "card_id": "maize:abiotic_waterlogging_flooding", "label": "Waterlogging / flooding stress", "category": "abiotic",
        "required_views": ["whole_plant", "root_crown"],
        "discriminators": {
            "for_traits": ["stunting or chlorosis in low-lying or poorly drained zones", "wilting despite visibly wet or ponded soil", "root-zone discoloration or decay requires direct root inspection"],
            "against_traits": ["dry soil and persistent midday leaf rolling", "symptoms are limited to isolated leaf lesions"],
        },
        "source_refs": [{"source_id": "CGIAR_MAIZE_WATERLOGGING", "title": "Phenotyping for Abiotic Stress Tolerance in Maize — Waterlogging Stress", "url": "https://excellenceinbreeding.org/sites/default/files/manual/57827.pdf#page=7", "supports": ["maize root-zone oxygen stress under waterlogging"], "limitation": "Research/phenotyping manual; field diagnosis also requires drainage and duration context."}, {"source_id": "NAADS_MAIZE_GUIDE", "title": "Uganda NAADS — Maize Growers Guide", "url": "https://www.naads.or.ug/wp-content/uploads/2021/02/maize-growers-guide-zas.pdf#page=4", "supports": ["maize susceptibility to waterlogging"], "limitation": "Regional agronomy guidance."}],
    },
    {
        "card_id": "maize:abiotic_soil_acidity", "label": "Soil acidity / pH-related nutrient unavailability", "category": "abiotic",
        "required_views": ["whole_plant", "root_crown", "root_washed"],
        "discriminators": {
            "for_traits": ["patchy stunting or chlorosis associated with soil zones", "restricted or poorly developed root system may be visible"],
            "against_traits": ["normal soil pH and no soil-zone association", "a specific pathogen sign is independently confirmed"],
        },
        "source_refs": [{"source_id": "IITA_NIGERIA_MAIZE_GUIDE", "title": "IITA — Guide to Maize Production in Northern Nigeria", "url": "https://biblio.iita.org/documents/U20BkKamaraMaizeNothomNodev.pdf-0fe7595936d0dfc6f3535474610e8cbe.pdf#page=19", "supports": ["soil pH outside crop range can alter nutrient availability and toxicity"], "limitation": "Regional guide; the visual phenotype is nonspecific and requires soil pH analysis."}],
    },
    {
        "card_id": "maize:abiotic_salinity", "label": "Soil salinity stress", "category": "abiotic",
        "required_views": ["whole_plant", "upper_blade", "root_washed"],
        "discriminators": {
            "for_traits": ["uneven stunting or poor establishment associated with soil zones", "leaf-tip or marginal necrosis may occur under salt stress"],
            "against_traits": ["normal soil electrical conductivity and no spatial soil pattern", "a specific pathogen sign is independently confirmed"],
        },
        "source_refs": [{"source_id": "FAO_LADA_CROP_STRESS", "title": "FAO LADA Manual — field indicators and nutrient deficiencies", "url": "https://www.fao.org/fileadmin/templates/nr/kagera/Documents/LADA_manuals/MANUAL2_final_draft.pdf#page=74", "supports": ["soil and root-zone stress can mimic nutrient disorders"], "limitation": "General field indicators; no maize-specific salinity visual claim is asserted."}],
    },
    {
        "card_id": "maize:abiotic_compaction_poor_aeration", "label": "Soil compaction / poor aeration", "category": "abiotic",
        "required_views": ["whole_plant", "root_crown", "root_washed"],
        "discriminators": {
            "for_traits": ["shallow, restricted or deformed root architecture", "uneven stunting aligned with traffic or compacted field zones", "purpling or wilting may accompany root restriction"],
            "against_traits": ["well-developed unrestricted root system", "uniform symptoms unrelated to soil or traffic zones"],
        },
        "source_refs": [{"source_id": "FAO_LADA_CROP_STRESS", "title": "FAO LADA Manual — field indicators and nutrient deficiencies", "url": "https://www.fao.org/fileadmin/templates/nr/kagera/Documents/LADA_manuals/MANUAL2_final_draft.pdf#page=74", "supports": ["compaction and poor aeration can restrict roots and mimic other stress"], "limitation": "General field assessment; requires physical soil measurements."}],
    },
    {
        "card_id": "maize:abiotic_herbicide_phytotoxicity", "label": "Herbicide phytotoxicity / spray drift", "category": "abiotic",
        "required_views": ["whole_plant", "upper_blade", "upper_whorl"],
        "discriminators": {
            "for_traits": ["twisted, cupped or distorted newest growth", "chlorosis, bleaching or necrotic spots on exposed tissue", "injury follows field edge, spray swath or boom overlap pattern"],
            "against_traits": ["symptoms progressively spread from plant to plant without a spray or management pattern", "independent pathogen structures or laboratory confirmation explain the symptoms"],
        },
        "source_refs": [{"source_id": "UGA_CORN_DIAGNOSTIC", "title": "University of Georgia — Georgia Corn Diagnostic Guide", "url": "https://fieldreport.caes.uga.edu/publications/B1221/georgia-corn-diagnostic-guide/", "supports": ["herbicide injury in corn differential"], "limitation": "US regional guide; product, rate, timing and local registration must be checked."}, {"source_id": "MU_FIELD_CROP_TROUBLESHOOTING", "title": "University of Missouri Extension — Troubleshooting Field Crop Problems", "url": "https://extension.missouri.edu/publications/g4050", "supports": ["field distribution and spray pattern help differentiate herbicide injury"], "limitation": "General field-crop extension; requires spray records and field inspection."}],
    },
]


def maize_discovery_leads_for_view(crop_key: str, view_tag: str) -> list[dict]:
    """Return only draft discovery leads relevant to this capture view."""
    if (crop_key or "").lower() != "maize":
        return []
    return [
        {
            **lead,
            "common_name": lead["label"],
            "evidence_status": "draft",
            "discriminators": lead["discriminators"],
            "discovery_status": "not_seeded_not_expert_reviewed",
            "visual_assessment_allowed": True,
            "source_limitations": "Draft discovery lead only; source scope is not a local diagnostic validation. AI observations are provisional and cannot establish a deficiency or abiotic cause.",
            "retrieval_score": None,
        }
        for lead in MAIZE_DISCOVERY_LEADS
        if view_tag in lead.get("required_views", [])
    ]



RICE_NUTRIENT_VIEWS={"N":["rice_lower_leaf","rice_whole_plant"],"P":["rice_whole_plant","rice_lower_leaf"],"K":["rice_lower_leaf"],"S":["rice_upper_leaf","rice_whole_plant"],"Zn":["rice_upper_leaf","rice_whole_plant"],"Fe":["rice_upper_leaf","rice_whole_plant"],"Mg":["rice_lower_leaf"],"Ca":["rice_upper_leaf","rice_root_washed"]}
RICE_ABIOTIC_VIEWS={"DROUGHT":["rice_whole_plant","rice_lower_leaf"],"WATERLOGGING":["rice_whole_plant","rice_root_washed"],"SALINITY":["rice_whole_plant","rice_lower_leaf"],"ACIDITY":["rice_whole_plant","rice_root_washed"],"IRON_TOXICITY":["rice_lower_leaf","rice_whole_plant"],"HERBICIDE":["rice_upper_leaf","rice_whole_plant"],"HEAT":["rice_panicle_full","rice_panicle_closeup"],"COLD":["rice_whole_plant","rice_panicle_full"]}
RICE_DISEASE_VIEWS={
"rice_upper_leaf":["RICE-DIS-001","RICE-DIS-002","RICE-DIS-003","RICE-DIS-005","RICE-DIS-006","RICE-DIS-007","RICE-DIS-013"],
"rice_lower_leaf":["RICE-DIS-001","RICE-DIS-002","RICE-DIS-003","RICE-DIS-005","RICE-DIS-006","RICE-DIS-007","RICE-DIS-013"],
"rice_leaf_upper_surface":["RICE-DIS-001","RICE-DIS-005","RICE-DIS-013"],"rice_leaf_underside":["RICE-DIS-001","RICE-DIS-003","RICE-DIS-005","RICE-DIS-013"],
"rice_leaf_transmitted_light":["RICE-DIS-003"],"rice_lower_sheath_waterline":["RICE-DIS-004","RICE-DIS-010"],
"rice_flag_leaf_sheath":["RICE-DIS-008"],"rice_split_stem":["RICE-DIS-010"],
"rice_panicle_full":["RICE-DIS-001","RICE-DIS-006","RICE-DIS-007","RICE-DIS-009","RICE-DIS-012"],
"rice_panicle_closeup":["RICE-DIS-001","RICE-DIS-009","RICE-DIS-012"],"rice_grain_closeup":["RICE-DIS-005","RICE-DIS-009","RICE-DIS-012"],
"rice_whole_plant":["RICE-DIS-001","RICE-DIS-002","RICE-DIS-004","RICE-DIS-006","RICE-DIS-007","RICE-DIS-011"]}
@lru_cache(maxsize=1)
def _rice_bundle():
    import json
    from pathlib import Path
    p=Path(__file__).resolve().parents[2]/"data"/"rice"/"mz13_1_rice_claim_packet_bundle_v1.0.0-draft.json"
    try: return json.loads(p.read_text(encoding="utf-8"))
    except (OSError,ValueError): return {}
def rice_discovery_leads_for_view(view_tag):
    bundle=_rice_bundle(); leads=[]; wanted=set(RICE_DISEASE_VIEWS.get(view_tag,[]))
    for claim in bundle.get("disease_claim_packets",[]):
        if claim.get("claim_id") not in wanted: continue
        e=claim.get("etiology","")
        cat="viral" if e in {"viral","viral_complex"} else ("bacterial" if e in {"bacterial","bacterial_complex"} else "fungal")
        leads.append({"card_id":"rice:"+claim["claim_id"].lower(),"common_name":claim.get("name"),"label":claim.get("name"),"category":cat,
          "evidence_status":"unreviewed","discovery_status":"draft_quarantined_claim_packet","visual_assessment_allowed":True,
          "discriminators":{"for_traits":[claim.get("bounded_visual_claim","")],"against_traits":claim.get("differential_leads","").split("; ")},
          "source_refs":claim.get("source_refs",[]),"source_limitations":claim.get("limitations"),"required_views":[view_tag],"quarantine_flag":True})
    for lead in bundle.get("nutrient_discovery_leads",[]):
        views=RICE_NUTRIENT_VIEWS.get(lead.get("nutrient_code"),[])
        if view_tag in views:
            leads.append({"card_id":"rice:nutrient_def_"+lead["nutrient_code"].lower(),"common_name":"Possible "+lead.get("name","nutrient deficiency").lower(),
              "category":"nutrient_def","evidence_status":"draft","discovery_status":"not_seeded_not_expert_reviewed","visual_assessment_allowed":True,
              "discriminators":{"for_traits":[lead.get("draft_visual_lead","")],"against_traits":["A discrete pathogen-like lesion or laboratory-confirmed infectious cause."]},
              "source_refs":[],"source_limitations":"Unreviewed discovery lead; visual signs cannot establish nutrient status. Soil/tissue analysis required.","required_views":views})
    for lead in bundle.get("abiotic_stress_leads",[]):
        views=RICE_ABIOTIC_VIEWS.get(lead.get("stress_code"),[])
        if view_tag in views:
            leads.append({"card_id":"rice:abiotic_"+lead["stress_code"].lower(),"common_name":"Possible "+lead.get("name","abiotic stress").lower(),
              "category":"abiotic","evidence_status":"draft","discovery_status":"not_seeded_not_expert_reviewed","visual_assessment_allowed":True,
              "discriminators":{"for_traits":[lead.get("draft_visual_lead","")],"against_traits":["A competing infectious cause or contradictory field measurements."]},
              "source_refs":[],"source_limitations":"Unreviewed discovery lead; confirm with field history and soil/water/tissue measurements.","required_views":views})
    return leads
def crop_discovery_leads_for_view(crop_key,view_tag):
    crop=(crop_key or "").lower()
    if crop=="maize": return maize_discovery_leads_for_view(crop,view_tag)
    if crop=="rice": return rice_discovery_leads_for_view(view_tag)
    if crop=="cassava": return cassava_discovery_leads_for_view(view_tag)
    if crop=="potato": return potato_discovery_leads_for_view(view_tag)
    if crop=="sweet_potato": return sweetpotato_discovery_leads_for_view(view_tag)
    if crop=="soybean": return soybean_discovery_leads_for_view(view_tag)
    if crop=="groundnut": return groundnut_discovery_leads_for_view(view_tag)
    if crop=="yam": return yam_discovery_leads_for_view(view_tag)
    if crop=="tomato": return tomato_discovery_leads_for_view(view_tag)
    if crop=="pepper": return pepper_discovery_leads_for_view(view_tag)
    if crop=="eggplant": return eggplant_discovery_leads_for_view(view_tag)
    if crop=="cocoa": return cocoa_discovery_leads_for_view(view_tag)
    if crop=="millet": return millet_discovery_leads_for_view(view_tag)
    if crop=="sorghum": return sorghum_discovery_leads_for_view(view_tag)
    return []

def _present(context: dict, key: str) -> bool:
    value = context.get(key)
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, dict)):
        return bool(value)
    return True


def build_structured_differentials(candidates: list[dict], field_context: dict | None = None, crop_key: str | None = None) -> dict:
    """Return categorized candidates, missing context and conservative escalation rules."""
    context = field_context or {}
    candidate_rows = list(candidates)
    existing_ids = {item.get("card_id") for item in candidate_rows}
    if (crop_key or "").lower() == "maize":
        for lead in MAIZE_DISCOVERY_LEADS:
            if lead["card_id"] not in existing_ids:
                candidate_rows.append({
                    **lead, "common_name": lead["label"], "evidence_status": "draft",
                    "discriminators": lead.get("discriminators") or {}, "discovery_status": "not_seeded_not_expert_reviewed",
                    "visual_assessment_allowed": True,
                })
    elif (crop_key or "").lower() == "rice":
        for view in ["rice_whole_plant","rice_upper_leaf","rice_lower_leaf","rice_root_washed","rice_panicle_full","rice_lower_sheath_waterline"]:
            for lead in rice_discovery_leads_for_view(view):
                if lead["card_id"] not in existing_ids:
                    candidate_rows.append(lead)
                    existing_ids.add(lead["card_id"])
    elif (crop_key or "").lower() == "cassava":
        for view in ["cassava_whole_plant","cassava_upper_leaf","cassava_lower_leaf","cassava_green_stem_external","cassava_storage_root_exterior","cassava_storage_root_cross_section","cassava_stem_cutting_buds","cassava_root_system","cassava_field_pattern"]:
            for lead in cassava_discovery_leads_for_view(view):
                if lead["card_id"] not in existing_ids:
                    candidate_rows.append(lead)
                    existing_ids.add(lead["card_id"])
    elif (crop_key or "").lower() == "potato":
        for view in ["potato_whole_plant","potato_upper_leaf","potato_lower_leaf","potato_stem_base","potato_tuber_exterior","potato_tuber_cross_section","potato_seed_tuber_sprouts","potato_root_system","potato_field_pattern"]:
            for lead in potato_discovery_leads_for_view(view):
                if lead["card_id"] not in existing_ids:
                    candidate_rows.append(lead)
                    existing_ids.add(lead["card_id"])
    elif (crop_key or "").lower() == "sweet_potato":
        for view in ["sweetpotato_whole_plant","sweetpotato_upper_leaf","sweetpotato_lower_leaf","sweetpotato_vine_base","sweetpotato_fibrous_root_system","sweetpotato_storage_root_exterior","sweetpotato_storage_root_cross_section","sweetpotato_field_pattern","sweetpotato_planting_vine_cutting","sweetpotato_storage_root_storage"]:
            for lead in sweetpotato_discovery_leads_for_view(view):
                if lead["card_id"] not in existing_ids:
                    candidate_rows.append(lead)
                    existing_ids.add(lead["card_id"])
    elif (crop_key or "").lower() == "soybean":
        for view in ["soybean_whole_plant","soybean_seedling","soybean_upper_leaf","soybean_lower_leaf","soybean_leaf_underside","soybean_leaf_lesion_closeup","soybean_leaf_pustule_closeup","soybean_stem_base","soybean_stem_cross_section","soybean_root_washed","soybean_root_nodules","soybean_pod_cluster","soybean_pod_closeup","soybean_seed_closeup","soybean_field_pattern"]:
            for lead in soybean_discovery_leads_for_view(view):
                if lead["card_id"] not in existing_ids:
                    candidate_rows.append(lead)
                    existing_ids.add(lead["card_id"])
    elif (crop_key or "").lower() == "groundnut":
        for view in ["groundnut_whole_plant","groundnut_seedling","groundnut_upper_leaf","groundnut_lower_leaf","groundnut_leaf_underside","groundnut_leaf_lesion_closeup","groundnut_rust_pustule_closeup","groundnut_stem_base","groundnut_stem_cross_section","groundnut_root_system","groundnut_root_nodules","groundnut_peg_attachment","groundnut_peg_closeup","groundnut_pod_cluster","groundnut_pod_shell_closeup","groundnut_kernel_closeup","groundnut_field_pattern"]:
            for lead in groundnut_discovery_leads_for_view(view):
                if lead["card_id"] not in existing_ids:
                    candidate_rows.append(lead)
                    existing_ids.add(lead["card_id"])
    elif (crop_key or "").lower() == "tomato":
        for view in ["tomato_whole_plant","tomato_lower_leaf","tomato_leaf_lesion_closeup","tomato_stem_base_external","tomato_root_washed","tomato_green_fruit_cluster","tomato_ripe_fruit","tomato_field_pattern"]:
            for lead in tomato_discovery_leads_for_view(view):
                if lead["card_id"] not in existing_ids:
                    candidate_rows.append(lead)
                    existing_ids.add(lead["card_id"])
    elif (crop_key or "").lower() == "pepper":
        for view in ["pepper_whole_plant","pepper_upper_leaf","pepper_lower_leaf","pepper_leaf_lesion_closeup","pepper_leaf_curl_detail","pepper_flower_cluster","pepper_stem_base_external","pepper_root_washed","pepper_green_fruit_cluster","pepper_ripe_fruit","pepper_fruit_lesion_closeup","pepper_field_pattern"]:
            for lead in pepper_discovery_leads_for_view(view):
                if lead["card_id"] not in existing_ids:
                    candidate_rows.append(lead)
                    existing_ids.add(lead["card_id"])
    elif (crop_key or "").lower() == "eggplant":
        from app.services.eggplant_diagnostics import EGGPLANT_VIEW_ORGAN, eggplant_discovery_leads_for_view
        for view in EGGPLANT_VIEW_ORGAN:
            for lead in eggplant_discovery_leads_for_view(view):
                if lead["card_id"] not in existing_ids:
                    candidate_rows.append(lead)
                    existing_ids.add(lead["card_id"])
    elif (crop_key or "").lower() == "yam":
        for view in YAM_VIEW_ORGAN:
            for lead in yam_discovery_leads_for_view(view):
                if lead["card_id"] not in existing_ids:
                    candidate_rows.append(lead)
                    existing_ids.add(lead["card_id"])
    groups: dict[str, list] = {
        "infectious_disease": [], "nutrient_deficiency": [], "abiotic_stress": [], "biotic_other": []
    }
    escalations = []
    for candidate in candidate_rows:
        category = str(candidate.get("category") or "unknown")
        domain = DIFFERENTIAL_DOMAINS.get(category, "biotic_other")
        required = CONTEXT_REQUIREMENTS.get(category, [])
        gaps = [key for key in required if not _present(context, key)]
        item = {
            "card_id": candidate.get("card_id"),
            "label": candidate.get("common_name") or candidate.get("card_id"),
            "category": category,
            "domain": domain,
            "evidence_status": candidate.get("evidence_status", "unreviewed"),
            "retrieval_score": candidate.get("retrieval_score"),
            "visual_evidence": candidate.get("discriminators") or {},
            "required_context": required,
            "missing_context": gaps,
            "source_refs": candidate.get("source_refs") or candidate.get("sources") or [],
            "interpretation": "candidate_only_not_a_diagnosis",
            "discovery_status": candidate.get("discovery_status", "retrieved_from_knowledge_base"),
            "visual_assessment_allowed": candidate.get("visual_assessment_allowed", True),
        }
        if category in ("nutrient_def", "abiotic"):
            item["field_context"] = {key: context.get(key) for key in required if _present(context, key)}
        if candidate.get("discovery_status") == "not_seeded_not_expert_reviewed":
            item["source_limitations"] = (
                "Draft discovery lead only; source scope is not a local diagnostic validation. "
                "AI visual observations are provisional and cannot establish a deficiency or abiotic cause."
            )
        if candidate.get("source_limitations"):
            item["source_limitations"] = candidate["source_limitations"]
        groups[domain].append(item)

        rule = LAB_ESCALATION.get(category)
        if (crop_key or "").lower() == "soybean" and category == "oomycete":
            rule = {"trigger":"Soybean seedling blight or root/stem rot with wilt, basal discoloration, or poorly drained field pattern; visual signs are nonspecific.", "tests":["Submit seedling, root and basal stem samples to a qualified plant diagnostic laboratory for isolation and a validated Phytophthora sojae assay selected by the laboratory; distinguish oomycete disease from waterlogging and other root pathogens."]}
        if (crop_key or "").lower() == "yam" and category == "root_rot_syndrome":
            rule = {"trigger":"Yam tuber dry/wet rot, internal browning or deterioration with uncertain cause; appearance cannot distinguish nematodes, fungi, bacteria or physiological injury.", "tests":["Submit representative tuber lesion margins and adjacent unaffected tissue for microscopy, isolation and validated molecular testing selected by a qualified plant diagnostic laboratory; collect associated soil and roots for nematode extraction and identification where indicated."]}
        if (crop_key or "").lower() == "yam" and category == "viral":
            rule = {"trigger":"Yam mosaic, leaf distortion, stunting or suspected virus-associated symptoms where planting-material decisions matter.", "tests":["Submit symptomatic and asymptomatic leaf samples to a qualified laboratory for validated ELISA/PCR/RT-PCR assays selected for the species, region and suspected yam virus complex; do not infer component virus from photographs."]}
        if ((crop_key or "").lower() == "tomato" and category == "bacterial_complex"):
            rule = {"trigger":"Tomato vascular wilt, bacterial-like leaf lesions, stem canker or green-fruit spotting where pathogen identity changes field or seed decisions.", "tests":["For wilt, submit lower stem and roots to a qualified plant diagnostic laboratory for bacterial isolation and validated Ralstonia solanacearum species-complex testing selected by the laboratory.", "For leaf/fruit lesions, submit lesion margins for bacterial isolation and validated identification of relevant Xanthomonas or Pseudomonas groups; do not infer species or pathovar visually."]}
        if (crop_key or "").lower() == "tomato" and category == "oomycete":
            rule = {"trigger":"Rapidly expanding water-soaked tomato leaf, stem or fruit lesions with wet-weather association.", "tests":["Submit fresh lesion margins to a qualified plant diagnostic laboratory for microscopy/isolation and a validated Phytophthora infestans assay selected by the laboratory; distinguish from bacterial and fungal blights."]}
        if (crop_key or "").lower() == "tomato" and category == "viral":
            rule = {"trigger":"Tomato leaf curling, yellowing, distortion or stunting where virus identity affects vector and planting-material decisions.", "tests":["Submit young symptomatic leaves and appropriate controls for a validated PCR/RT-PCR or ELISA panel selected by a qualified laboratory for the local tomato virus complex; photographs cannot identify the virus or strain."]}
        if (crop_key or "").lower() == "tomato" and category == "pest":
            rule = {"trigger":"Tomato root galling, patchy stunting or suspected nematode injury.", "tests":["Submit representative roots and associated soil to a qualified nematology laboratory for nematode extraction, counting and morphological or validated molecular identification."]}
        if (crop_key or "").lower() == "yam" and category == "pest":
            rule = {"trigger":"Yam tuber galling, cracking, galleries or other suspected pest injury where species identity affects seed-tuber or field decisions.", "tests":["Submit representative tubers, roots, associated soil and any insects to qualified nematology/entomology laboratories for extraction and morphological or molecular identification."]}
        if (crop_key or "").lower() == "groundnut" and category == "root_rot_syndrome":
            rule = {"trigger":"Groundnut stem, root, peg or pod rot with uncertain cause; visual appearance cannot establish the pathogen.", "tests":["Submit advancing stem/root/pod lesion margins and unaffected comparison tissue for microscopy, isolation and validated molecular identification selected by a qualified plant diagnostic laboratory; consider Athelia rolfsii and alternative fungal, bacterial and abiotic causes."]}
        if (crop_key or "").lower() == "groundnut" and category == "fungal" and candidate.get("mycotoxin_risk"):
            rule = {"trigger":"Groundnut seed/kernel discoloration, mould-like growth, drought/insect injury or storage conditions raise aflatoxin concern.", "tests":["Submit a representative, properly sampled groundnut lot to an accredited laboratory for validated aflatoxin quantification (for example HPLC or LC-MS/MS); visual inspection cannot establish aflatoxin presence or concentration.", "Use separate fungal identification testing where species attribution is needed; do not infer Aspergillus species from image appearance."]}
        if rule and (
            category in ("nutrient_def", "abiotic")
            or candidate.get("quarantine_flag")
            or (candidate.get("discriminators") or {}).get("lab_confirm")
            or category in ("bacterial", "viral")
        ):
            recommended_tests = list(rule["tests"])
            if category == "fungal" and candidate.get("mycotoxin_risk"):
                recommended_tests.append("For potentially toxigenic ear moulds, submit a representative grain sample for the relevant mycotoxin assay (for example aflatoxins or fumonisins); visual appearance cannot quantify toxin concentration.")
            escalations.append({
                "card_id": candidate.get("card_id"),
                "category": category,
                "trigger": rule["trigger"],
                "recommended_tests": recommended_tests,
                "status": "recommend_laboratory_or_field_verification",
                "not_a_test_order": True,
            })
    return {
        "domains": groups,
        "field_context": context,
        "context_completeness": {
            "nutrient_deficiency_missing": sorted({x for item in groups["nutrient_deficiency"] for x in item["missing_context"]}),
            "abiotic_stress_missing": sorted({x for item in groups["abiotic_stress"] for x in item["missing_context"]}),
        },
        "laboratory_escalations": escalations,
        "safety_message": "Do not apply fertilizer, pesticide or other corrective treatment solely from image-based candidate ranking. Confirm with appropriate field measurements or a qualified laboratory.",
        "diagnostic_authority": "none_provisional_differential_only",
    }
