"""Structured differential evidence and escalation policy for crop diagnostic cases.

This module organizes retrieved evidence. It does not infer diagnoses or issue treatment.
"""
from __future__ import annotations

from typing import Any

DIFFERENTIAL_DOMAINS = {
    "fungal": "infectious_disease",
    "bacterial": "infectious_disease",
    "viral": "infectious_disease",
    "pest": "biotic_other",
    "nutrient_def": "nutrient_deficiency",
    "abiotic": "abiotic_stress",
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
    "fungal": {
        "trigger": "Suspected ear/stalk disease, overlapping lesion patterns, quarantine concern, or no discriminating field evidence.",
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
    "nutrient_def": {
        "trigger": "A nutrient deficiency remains plausible or fertilizer action is being considered.",
        "tests": ["Representative soil analysis including pH and locally relevant available nutrients.", "Plant tissue analysis sampled at the laboratory-recommended growth stage."],
    },
    "abiotic": {
        "trigger": "Symptoms are spatially patterned, follow weather/irrigation/spray events, or overlap infectious disease.",
        "tests": ["Soil pH and electrical conductivity where relevant.", "Soil drainage/compaction assessment and water-quality analysis where indicated.", "Herbicide product, rate, timing and spray-drift investigation where indicated."],
    },
}

def _present(context: dict, key: str) -> bool:
    value = context.get(key)
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, dict)):
        return bool(value)
    return True


def build_structured_differentials(candidates: list[dict], field_context: dict | None = None) -> dict:
    """Return categorized candidates, missing context and conservative escalation rules."""
    context = field_context or {}
    groups: dict[str, list] = {
        "infectious_disease": [], "nutrient_deficiency": [], "abiotic_stress": [], "biotic_other": []
    }
    escalations = []
    for candidate in candidates:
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
        }
        if category in ("nutrient_def", "abiotic"):
            item["field_context"] = {key: context.get(key) for key in required if _present(context, key)}
        groups[domain].append(item)

        rule = LAB_ESCALATION.get(category)
        if rule and (
            category in ("nutrient_def", "abiotic")
            or candidate.get("quarantine_flag")
            or (candidate.get("discriminators") or {}).get("lab_confirm")
            or category in ("bacterial", "viral")
        ):
            escalations.append({
                "card_id": candidate.get("card_id"),
                "category": category,
                "trigger": rule["trigger"],
                "recommended_tests": rule["tests"],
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
