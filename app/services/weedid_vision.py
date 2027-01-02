"""Multimodal WeedID reasoning.

Pl@ntNet supplies botanical identification candidates. DeepSeek Vision analyses the
same photograph for morphology, leaf class, growth stage and crop-specific management.
Chemical recommendations are returned only when the retrieved evidence contains a
country-specific pesticide registration record; model-generated product names are
never accepted on their own.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
from datetime import date
from typing import Any

import requests

API_URL = "https://api.deepseek.com/v1/chat/completions"
DEFAULT_MODEL = "deepseek-flash"
TIMEOUT_SECONDS = 60


def _plantnet_candidates(raw: dict[str, Any]) -> list[dict[str, Any]]:
    output = []
    for item in (raw or {}).get("results", [])[:5]:
        species = item.get("species") or {}
        family = species.get("family")
        output.append({
            "scientific_name": species.get("scientificNameWithoutAuthor"),
            "common_names": (species.get("commonNames") or [])[:5],
            "family": family.get("scientificNameWithoutAuthor") if isinstance(family, dict) else family,
            "plantnet_score": item.get("score"),
        })
    return output


def _registered_products(bundle: list[dict[str, Any]], country_code: str | None) -> list[dict[str, Any]]:
    """Extract only explicit, jurisdiction-tagged registration records from evidence."""
    found: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            keys = {str(k).lower() for k in value}
            product_name = value.get("product_name") or value.get("commercial_name")
            registration = value.get("registration_number") or value.get("registration_no")
            jurisdiction = (value.get("country_code") or value.get("jurisdiction_code") or "").upper()
            if product_name and registration and jurisdiction and jurisdiction == (country_code or "").upper():
                key = (str(product_name).strip().lower(), str(registration).strip().lower())
                if key not in seen:
                    found.append({
                        "product_name": str(product_name),
                        "active_ingredient": value.get("active_ingredient"),
                        "registration_number": str(registration),
                        "country_code": jurisdiction,
                        "registered_status": value.get("registration_status") or value.get("status"),
                        "label_crops": value.get("label_crops") or value.get("approved_crops"),
                        "target_weeds": value.get("target_weeds") or value.get("approved_targets"),
                        "label_source": value.get("label_source") or value.get("source"),
                        "label_url": value.get("label_url"),
                        "verified_at": value.get("verified_at") or value.get("last_verified_at"),
                        "stock_status": value.get("stock_status"),
                        "supplier": value.get("supplier"),
                    })
                    seen.add(key)
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(bundle)
    return found[:100]


def _as_values(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item).strip().lower() for item in value if item is not None and str(item).strip()]
    return [part.strip().lower() for part in re.split(r"[,;|]", str(value)) if part.strip()]


def _product_scope_matches(
    product: dict[str, Any],
    crop_species: dict[str, Any],
    weed_label: str | None,
) -> bool:
    """Require explicit crop and weed scope on the pesticide label record."""
    crop_terms = _as_values(crop_species.get("common_names"))
    crop_terms.extend(_as_values(crop_species.get("scientific_name")))
    crop_terms.extend(_as_values(crop_species.get("crop_key")))
    label_crops = _as_values(product.get("label_crops"))
    target_weeds = _as_values(product.get("target_weeds"))
    weed_terms = _as_values(weed_label)
    if not label_crops or not target_weeds or not weed_terms:
        return False
    crop_match = any(
        term == label or term in label or label in term
        for term in crop_terms for label in label_crops
    )
    weed_match = any(
        term == label or term in label or label in term
        for term in weed_terms for label in target_weeds
    )
    if not crop_match or not weed_match:
        return False
    verified_at = product.get("verified_at")
    if not verified_at:
        return False
    try:
        verified_date = date.fromisoformat(str(verified_at)[:10])
        if verified_date > date.today():
            return False
    except (TypeError, ValueError):
        return False
    return True


def _extract_json(content: Any) -> dict[str, Any] | None:
    if isinstance(content, list):
        content = "\n".join(str(x.get("text", "")) for x in content if isinstance(x, dict))
    if not isinstance(content, str):
        return None
    text = content.strip()
    text = re.sub(r"^\x60{3}(?:json)?\s*", "", text)
    text = re.sub(r"\s*\x60{3}$", "", text)
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        left, right = text.find("{"), text.rfind("}")
        if left >= 0 and right > left:
            try:
                parsed = json.loads(text[left:right + 1])
                return parsed if isinstance(parsed, dict) else None
            except json.JSONDecodeError:
                return None
    return None


def analyze_weed_image(
    *,
    image_bytes: bytes,
    plantnet_raw: dict[str, Any],
    rag_bundle: list[dict[str, Any]],
    crop_species: dict[str, Any],
    region_code: str | None,
    country_code: str | None,
    growth_stage: str | None,
) -> dict[str, Any] | None:
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        return None

    candidates = _plantnet_candidates(plantnet_raw)
    if not candidates:
        return None

    registered_products = _registered_products(rag_bundle, country_code)
    crop_label = crop_species.get("scientific_name") or crop_species.get("crop_key") or "unknown"
    model = os.environ.get("DEEPSEEK_WEED_VISION_MODEL", DEFAULT_MODEL)
    system = (
        "You are GAIA WeedID's multimodal agronomy reasoning engine. Pl@ntNet has already "
        "performed botanical identification and supplied ranked candidates. Do not replace "
        "Pl@ntNet or invent a different botanical identity. Examine the supplied photograph "
        "and assess whether its visible morphology is consistent with those candidates. "
        "Use the retrieved GAIA evidence bundle as the authority for weed biology and control. "
        "Never invent herbicides, brands, registration numbers, application rates or label claims. "
        "Only recommend a chemical product if the exact product and registration number appear "
        "in the supplied country-specific registered_products list AND its crop/weed label scope "
        "matches. If no verified product is supplied, return an empty chemical_recommendations list. "
        "Do not infer local stock from GPS. Do not provide dosage or mixing instructions. "
        "If image evidence is inadequate, say unknown/uncertain rather than guessing. Return JSON only."
    )
    user_payload = {
        "task": "weed_image_agronomic_assessment",
        "verified_crop": crop_label,
        "farmer_reported_crop_growth_stage": growth_stage,
        "gps_region_code": region_code,
        "country_code": country_code,
        "plantnet_identification_candidates": candidates,
        "gaia_weed_knowledge_evidence": rag_bundle,
        "registered_products_allowlist": registered_products,
        "required_output": {
            "top_species_id": "UUID from GAIA evidence bundle or null",
            "top_species_label": "scientific name or null",
            "confidence": "0-100; do not equate Pl@ntNet score with weed probability",
            "identification_status": "confident|uncertain|insufficient_data|no_weed_detected",
            "alternatives": [{"species_id": "UUID or null", "label": "name", "confidence": 0}],
            "reasoning": "brief explanation using visible features and candidate evidence",
            "leaf_morphology": {
                "class": "broadleaf|narrow_leaf|grass|sedge|needle_like|other|uncertain",
                "description": "visible leaf shape, venation, arrangement and margins",
                "visual_evidence": ["only directly visible features"]
            },
            "growth_stage_assessment": {
                "stage": "seedling|early_vegetative|vegetative|flowering|fruiting_or_seeding|mature|uncertain",
                "confidence": 0,
                "visual_evidence": ["visible features supporting stage"]
            },
            "threat": {
                "severity": "low|medium|high|critical|uncertain",
                "infestation_level": "sparse|moderate|dense|dominant|uncertain",
                "crop_damage_potential": "crop-specific explanation",
                "spread_risk": "low|medium|high|uncertain",
                "management_priority": "monitor|act_soon|urgent|needs_field_assessment",
                "threat_score": 0
            },
            "management": {
                "cultural": ["evidence-supported actions"],
                "mechanical": ["evidence-supported actions"],
                "biological": ["evidence-supported actions"]
            },
            "chemical_recommendations": [{
                "product_name": "exact registered product name",
                "active_ingredient": "as recorded",
                "registration_number": "exact registration number",
                "country_code": "matching country code",
                "label_source": "source",
                "verified_at": "date",
                "label_match_explanation": "why the recorded label covers this crop and weed"
            }],
            "chemical_status": "verified_options_available|no_verified_registered_product|country_unknown|crop_or_weed_label_not_confirmed",
            "prevention": ["integrated weed prevention steps"],
            "safety_warnings": ["label, PPE, drift, resistance or crop-safety cautions"]
        }
    }
    image_mime = (
        "image/png" if image_bytes.startswith(b"\x89PNG\r\n\x1a\n")
        else "image/webp" if image_bytes.startswith(b"RIFF") and image_bytes[8:12] == b"WEBP"
        else "image/jpeg"
    )
    image_url = "data:" + image_mime + ";base64," + base64.b64encode(image_bytes).decode("ascii")
    system_prompt_sha256 = "sha256:" + hashlib.sha256(system.encode("utf-8")).hexdigest()
    user_prompt_sha256 = "sha256:" + hashlib.sha256(
        json.dumps(user_payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": image_url}},
                {"type": "text", "text": json.dumps(user_payload, ensure_ascii=False)}
            ]}
        ],
        "temperature": 0.1,
        "max_tokens": 2600,
        "response_format": {"type": "json_object"}
    }
    try:
        response = requests.post(
            API_URL,
            headers={"Authorization": "Bearer " + api_key, "Content-Type": "application/json"},
            json=payload,
            timeout=TIMEOUT_SECONDS,
        )
        if response.status_code != 200:
            print(f"[weed-vision] DeepSeek HTTP {response.status_code}: {response.text[:300]}", flush=True)
            return None
        body = response.json()
        content = body.get("choices", [{}])[0].get("message", {}).get("content")
        decision = _extract_json(content)
        if not decision:
            print("[weed-vision] DeepSeek returned invalid JSON", flush=True)
            return None
    except Exception as exc:
        print(f"[weed-vision] DeepSeek request failed: {exc}", flush=True)
        return None

    valid_ids = {str(row.get("species_id")) for row in rag_bundle if isinstance(row, dict) and row.get("species_id")}
    selected = decision.get("top_species_id")
    if selected is not None and str(selected) not in valid_ids:
        decision["top_species_id"] = None
        decision["identification_status"] = "insufficient_data"

    # Hard allow-list chemical recommendations. A model-generated product that is not
    # present in a current country-specific registration record is discarded.
    allowed = {
        (p["product_name"].strip().lower(), p["registration_number"].strip().lower()): p
        for p in registered_products
    }
    accepted = []
    for item in decision.get("chemical_recommendations") or []:
        if not isinstance(item, dict):
            continue
        key = (str(item.get("product_name") or "").strip().lower(),
               str(item.get("registration_number") or "").strip().lower())
        record = allowed.get(key)
        if not record:
            continue
        if str(record.get("registered_status") or "").lower() not in {"registered", "active", "approved"}:
            continue
        if not _product_scope_matches(record, crop_species, decision.get("top_species_label")):
            continue
        accepted.append({
            "product_name": record["product_name"],
            "active_ingredient": record.get("active_ingredient"),
            "registration_number": record["registration_number"],
            "country_code": record["country_code"],
            "label_source": record.get("label_source"),
            "label_url": record.get("label_url"),
            "verified_at": record.get("verified_at"),
            "stock_status": record.get("stock_status") or "unknown",
            "supplier": record.get("supplier"),
        })
    decision["chemical_recommendations"] = accepted
    decision["chemical_status"] = (
        "verified_options_available" if accepted
        else "no_verified_registered_product" if country_code
        else "country_unknown"
    )
    decision["vision_analysis"] = {
        "provider": "DeepSeek",
        "model": model,
        "image_analyzed": True,
        "plantnet_candidate_count": len(candidates),
        "knowledge_evidence_count": len(rag_bundle),
        "registered_product_records": len(registered_products),
    }
    return decision
