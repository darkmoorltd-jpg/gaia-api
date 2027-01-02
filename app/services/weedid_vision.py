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
from datetime import date, datetime, timedelta, timezone
from typing import Any

import requests

API_URL = "https://api.deepseek.com/chat/completions"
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


def _as_values(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item).strip().lower() for item in value if item is not None and str(item).strip()]
    return [part.strip().lower() for part in re.split(r"[,;|]", str(value)) if part.strip()]


def _is_fresh_date(value: Any, max_age_days: int = 90) -> bool:
    if not value:
        return False
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        age = datetime.now(timezone.utc) - parsed.astimezone(timezone.utc)
        return timedelta(0) <= age <= timedelta(days=max_age_days)
    except (TypeError, ValueError):
        try:
            parsed_date = date.fromisoformat(str(value)[:10])
            age_days = (date.today() - parsed_date).days
            return 0 <= age_days <= max_age_days
        except (TypeError, ValueError):
            return False


def _registered_products(records: list[dict[str, Any]], country_code: str | None) -> list[dict[str, Any]]:
    """Only accept explicit, active, recently verified country-registration records."""
    if not country_code:
        return []
    output = []
    for row in records or []:
        if not isinstance(row, dict):
            continue
        if str(row.get("country_code") or "").upper() != country_code.upper():
            continue
        if str(row.get("registration_status") or "").lower() != "active":
            continue
        if not row.get("registration_number") or not row.get("product_name") or not row.get("active_ingredient"):
            continue
        if not row.get("label_source_url") or not row.get("source_record_url"):
            continue
        if not _is_fresh_date(row.get("verified_at"), 90):
            continue
        expiry = row.get("expiry_date")
        # Do not call a product currently registered if its expiry cannot be checked.
        if not expiry:
            continue
        try:
            if date.fromisoformat(str(expiry)[:10]) < date.today():
                continue
        except ValueError:
            continue
        output.append({
            "id": row.get("id"),
            "country_code": country_code.upper(),
            "authority_name": row.get("authority_name"),
            "registration_number": str(row["registration_number"]),
            "product_name": str(row["product_name"]),
            "active_ingredient": str(row["active_ingredient"]),
            "formulation": row.get("formulation"),
            "registration_status": "active",
            "approved_crops": row.get("approved_crops") or [],
            "target_weeds": row.get("target_weeds") or [],
            "approved_growth_stages": row.get("approved_growth_stages") or [],
            "label_source_url": row.get("label_source_url"),
            "source_record_url": row.get("source_record_url"),
            "verified_at": row.get("verified_at"),
            "expiry_date": row.get("expiry_date"),
        })
    return output[:100]


def _product_scope_matches(
    product: dict[str, Any],
    crop_species: dict[str, Any],
    weed_candidate: dict[str, Any] | str | None,
) -> bool:
    """Require crop, botanical weed and growth-stage coverage on the registered label."""
    crop_terms = _as_values(crop_species.get("common_names"))
    crop_terms.extend(_as_values(crop_species.get("scientific_name")))
    crop_terms.extend(_as_values(crop_species.get("crop_key")))
    weed_terms: list[str] = []
    if isinstance(weed_candidate, dict):
        for key in ("scientific_name", "common_name", "common_names", "weed_key", "key"):
            weed_terms.extend(_as_values(weed_candidate.get(key)))
    else:
        weed_terms.extend(_as_values(weed_candidate))
    label_crops = _as_values(product.get("approved_crops") or product.get("label_crops"))
    target_weeds = _as_values(product.get("target_weeds"))
    if not label_crops or not target_weeds or not weed_terms:
        return False
    crop_match = bool(set(crop_terms) & set(label_crops))
    weed_match = bool(set(weed_terms) & set(target_weeds))
    return crop_match and weed_match


def _normalize_ingredient(value: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value or "").lower())


def _eligible_chemical_products(
    *,
    registration_records: list[dict[str, Any]],
    availability_records: list[dict[str, Any]],
    restrictions: list[dict[str, Any]],
    crop_species: dict[str, Any],
    weed_candidate: dict[str, Any] | None,
    growth_stage: str | None,
    country_code: str | None,
    state_name: str | None,
    lga_name: str | None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], str]:
    registered = _registered_products(registration_records, country_code)
    restricted_ingredients = [
        _normalize_ingredient(row.get("active_ingredient"))
        for row in restrictions or []
        if str(row.get("restriction_status") or "").lower() in {"banned", "suspended", "phase_out", "restricted"}
    ]
    stage = (growth_stage or "").strip().lower()
    registered_options = []
    in_stock_options = []
    for product in registered:
        ingredient = _normalize_ingredient(product["active_ingredient"])
        if any(restricted and (restricted in ingredient or ingredient in restricted) for restricted in restricted_ingredients):
            continue
        if not _product_scope_matches(product, crop_species, weed_candidate):
            continue
        approved_stages = _as_values(product.get("approved_growth_stages"))
        if not stage or not approved_stages or stage not in approved_stages:
            continue
        registered_options.append(product)
        for stock in availability_records or []:
            if str(stock.get("registration_id")) != str(product.get("id")):
                continue
            if str(stock.get("availability_status") or "").lower() != "in_stock":
                continue
            if not state_name or str(stock.get("state_name") or "").strip().lower() != state_name.strip().lower():
                continue
            if lga_name and str(stock.get("lga_name") or "").strip().lower() != lga_name.strip().lower():
                continue
            if not _is_fresh_date(stock.get("checked_at"), 14):
                continue
            in_stock_options.append({
                **product,
                "availability_status": "in_stock",
                "supplier_name": stock.get("supplier_name"),
                "supplier_contact": stock.get("supplier_contact"),
                "availability_checked_at": stock.get("checked_at"),
                "availability_area": stock.get("lga_name") or stock.get("state_name"),
                "availability_source_url": stock.get("source_url"),
            })
            break
    status = (
        "verified_options_available" if in_stock_options
        else "registered_but_stock_unverified" if registered_options
        else "registry_data_unavailable" if country_code and not registration_records
        else "no_verified_registered_product" if country_code
        else "country_unknown"
    )
    return registered_options, in_stock_options, status


def _extract_json(content: Any) -> dict[str, Any] | None:
    if isinstance(content, list):
        content = "\\n".join(str(x.get("text", "")) for x in content if isinstance(x, dict))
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
    pesticide_registration_records: list[dict[str, Any]] | None = None,
    pesticide_availability_records: list[dict[str, Any]] | None = None,
    pesticide_restrictions: list[dict[str, Any]] | None = None,
    weed_candidates: list[dict[str, Any]] | None = None,
    state_name: str | None = None,
    lga_name: str | None = None,
) -> dict[str, Any] | None:
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        return None

    candidates = _plantnet_candidates(plantnet_raw)
    if not candidates:
        return None

    # Pass Pl@ntNet's primary botanical result explicitly to DeepSeek.
    plantnet_top_identification = candidates[0]
    plantnet_identified_weed_name = (plantnet_top_identification.get("scientific_name") or next(iter(plantnet_top_identification.get("common_names") or []), None))
    if not plantnet_identified_weed_name:
        return None

    registered_products = _registered_products(pesticide_registration_records or [], country_code)
    crop_label = crop_species.get("scientific_name") or crop_species.get("crop_key") or "unknown"
    model = os.environ.get("DEEPSEEK_WEED_VISION_MODEL", DEFAULT_MODEL)
    system = (
        "You are GAIA WeedID's multimodal agronomy reasoning engine. Pl@ntNet has already "
        "performed botanical identification and supplied ranked candidates. Do not replace "
        "Pl@ntNet or invent a different botanical identity. Examine the supplied photograph "
        "and assess whether its visible morphology is consistent with those candidates. "
        "Use the retrieved GAIA evidence bundle as the authority for weed biology and control. "
        "Never invent herbicides, brands, registration numbers, application rates or label claims. "
        "Do not choose or name any chemical product. The application backend independently matches "
        "verified national registrations, approved crop/weed/growth-stage labels, regulatory restrictions "
        "and fresh local supplier stock after your visual assessment. Return an empty "
        "chemical_recommendations list. Do not infer local stock from GPS. Do not provide dosage "
        "or mixing instructions. "
        "If image evidence is inadequate, say unknown/uncertain rather than guessing. Return JSON only."
    )
    user_payload = {
        "task": "weed_image_agronomic_assessment",
        "verified_crop": crop_label,
        "farmer_reported_crop_growth_stage": growth_stage,
        "gps_region_code": region_code,
        "country_code": country_code,
        "plantnet_identified_weed_name": plantnet_identified_weed_name,
        "plantnet_top_identification": plantnet_top_identification,
        "plantnet_identification_candidates": candidates,
        "instruction": "Use Pl@ntNet identification as the botanical identity input. Inspect the supplied image for visual consistency and perform the remaining crop-specific agronomic reasoning. Do not invent or substitute a botanical identity.",
        "gaia_weed_knowledge_evidence": rag_bundle,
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
            "chemical_recommendations": "always an empty list; never select, name or rank a chemical product",
            "chemical_status": "backend_determined_only",
            "prevention": ["integrated weed prevention steps"],
            "safety_warnings": ["label, PPE, drift, resistance or crop-safety cautions"]
        }
    }
    image_mime = (
        "image/png" if image_bytes[:8] == bytes([137, 80, 78, 71, 13, 10, 26, 10])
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

    candidate_rows = [row for row in (weed_candidates or []) if isinstance(row, dict)]
    # A final WeedID identity must be one of the Pl@ntNet candidates that GAIA
    # successfully resolved to its canonical weed catalogue. RAG-only records
    # are evidence, not permission to invent an unobserved botanical identity.
    valid_candidate_ids = {
        str(row.get("id")) for row in candidate_rows if row.get("id")
    }
    selected = decision.get("top_species_id")
    selected_candidate = next(
        (row for row in candidate_rows if str(row.get("id")) == str(selected)),
        None,
    )
    status = str(decision.get("identification_status") or "uncertain").strip().lower()
    allowed_statuses = {"confident", "uncertain", "insufficient_data", "no_weed_detected"}
    if status not in allowed_statuses:
        status = "uncertain"
    decision["identification_status"] = status
    if status == "no_weed_detected":
        decision["top_species_id"] = None
        decision["top_species_label"] = None
        selected_candidate = None
    elif selected is None or str(selected) not in valid_candidate_ids:
        decision["top_species_id"] = None
        decision["top_species_label"] = None
        decision["identification_status"] = "insufficient_data"
        selected_candidate = None
    if selected_candidate:
        # Replace model-generated label with the canonical Pl@ntNet-matched GAIA taxonomy.
        decision["top_species_label"] = selected_candidate.get("scientific_name") or next(iter(_as_values(selected_candidate.get("common_names"))), None)

    leaf = decision.get("leaf_morphology") if isinstance(decision.get("leaf_morphology"), dict) else {}
    leaf_class = str(leaf.get("class") or "uncertain").strip().lower().replace(" ", "_").replace("-", "_")
    if leaf_class not in {"broadleaf", "narrow_leaf", "grass", "sedge", "needle_like", "other", "uncertain"}:
        leaf_class = "uncertain"
    leaf_evidence = leaf.get("visual_evidence") if isinstance(leaf.get("visual_evidence"), list) else []
    decision["leaf_morphology"] = {
        "class": leaf_class,
        "description": str(leaf.get("description") or "No reliable leaf morphology description was returned.")[:1200],
        "visual_evidence": [str(x)[:300] for x in leaf_evidence[:8] if isinstance(x, (str, int, float))],
    }
    stage = decision.get("growth_stage_assessment") if isinstance(decision.get("growth_stage_assessment"), dict) else {}
    stage_name = str(stage.get("stage") or "uncertain").strip().lower().replace(" ", "_").replace("-", "_")
    if stage_name not in {"seedling", "early_vegetative", "vegetative", "flowering", "fruiting_or_seeding", "mature", "uncertain"}:
        stage_name = "uncertain"
    try:
        stage_confidence = max(0.0, min(100.0, float(stage.get("confidence", 0))))
    except (TypeError, ValueError):
        stage_confidence = 0.0
    stage_evidence = stage.get("visual_evidence") if isinstance(stage.get("visual_evidence"), list) else []
    decision["growth_stage_assessment"] = {
        "stage": stage_name,
        "confidence": stage_confidence,
        "visual_evidence": [str(x)[:300] for x in stage_evidence[:8] if isinstance(x, (str, int, float))],
    }
    try:
        decision["confidence"] = max(0.0, min(100.0, float(decision.get("confidence", 0))))
    except (TypeError, ValueError):
        decision["confidence"] = 0.0

    registered_options, local_stock_options, chemical_status = _eligible_chemical_products(
        registration_records=pesticide_registration_records or [],
        availability_records=pesticide_availability_records or [],
        restrictions=pesticide_restrictions or [],
        crop_species=crop_species,
        weed_candidate=selected_candidate,
        growth_stage=(decision.get("growth_stage_assessment") or {}).get("stage"),
        country_code=country_code,
        state_name=state_name,
        lga_name=lga_name,
    )
    # Chemical choices are deterministic from the verified registry + exact label scope +
    # fresh local stock. DeepSeek may explain the choices but cannot create or select products.
    decision["registered_product_options"] = registered_options
    decision["chemical_recommendations"] = local_stock_options
    decision["chemical_status"] = chemical_status
    decision.setdefault("leaf_morphology", {
        "class": "uncertain",
        "description": "The image did not support a reliable leaf morphology assessment.",
        "visual_evidence": [],
    })
    decision.setdefault("growth_stage_assessment", {
        "stage": "uncertain",
        "confidence": 0,
        "visual_evidence": [],
    })
    decision.setdefault("prevention", [])
    decision.setdefault("safety_warnings", [])
    decision.setdefault("management", {})
    decision.setdefault("alternatives", [])
    decision["chemical_recommendations"] = local_stock_options
    decision["vision_analysis"] = {
        "provider": "DeepSeek",
        "model": model,
        "image_analyzed": True,
        "plantnet_candidate_count": len(candidates),
        "knowledge_evidence_count": len(rag_bundle),
        "registered_product_records": len(registered_products),
        "local_stock_records": len(pesticide_availability_records or []),
        "country_restriction_records": len(pesticide_restrictions or []),
    }
    return decision
