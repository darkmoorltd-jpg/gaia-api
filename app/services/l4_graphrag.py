"""
L4 GraphRAG — candidate pack builder
Queries kb_cards by crop + stage + view tag, expands via edges
"""
import os, requests, json, hashlib

SUPA_URL = os.environ.get("SUPABASE_URL", "https://pxvtvuwlpzwlkdoxjrep.supabase.co")
SVC_KEY  = os.environ.get("SUPABASE_SERVICE_KEY", "")
HEADERS = {"apikey": SVC_KEY, "Authorization": "Bearer " + SVC_KEY,
           "Content-Type": "application/json"}


def _fetch(path, params):
    try:
        r = requests.get(f"{SUPA_URL}/rest/v1/{path}", headers=HEADERS,
                         params=params, timeout=10)
        if r.status_code == 200:
            return r.json()
    except Exception as e:
        print(f"[l4] fetch {path} failed: {e}")
    return []


def fetch_crop_cards(crop_key: str):
    """All cards for a crop + universal nutrient/abiotic."""
    return _fetch("kb_cards", {
        "or": f"(crop_key.eq.{crop_key},crop_key.is.null)",
        "select": "*",
        "limit": 300,
    })


def fetch_edges_for(card_ids: list):
    """Edges where src is in card_ids."""
    if not card_ids:
        return []
    quoted = ",".join(f'"{c}"' for c in card_ids)
    return _fetch("kb_edges", {
        "src_card_id": f"in.({quoted})",
        "select": "*",
        "limit": 500,
    })


def fetch_cards_by_id(ids: list):
    """Get cards by card_id for edge expansion."""
    if not ids:
        return []
    quoted = ",".join(f'"{c}"' for c in ids)
    return _fetch("kb_cards", {
        "card_id": f"in.({quoted})",
        "select": "*",
        "limit": 100,
    })


def score_card(card, model_top_labels: list, growth_stage: str,
               view_tag: str, region_code: str, region_priors: dict):
    """Score a card against current scan context."""
    score = 0.5  # baseline

    # +0.5 if card name matches a model prediction (loose match)
    card_name_lower = (card.get("common_name") or "").lower()
    for pred in model_top_labels:
        if not pred:
            continue
        pred_lower = pred.lower()
        if pred_lower in card_name_lower or card_name_lower in pred_lower:
            score += 0.5
            break

    # +0.2 if growth stage matches
    stages = card.get("growth_stages") or []
    if growth_stage and growth_stage in stages:
        score += 0.2

    # +0.15 if view tag matches (card requires this view)
    views = card.get("required_views") or []
    if view_tag and view_tag in views:
        score += 0.15

    # +0.1 for region-specific cards
    if region_code and region_priors:
        priors = region_priors.get(region_code, {})
        if card.get("card_id") in priors:
            score += 0.1

    # Category boost for common issues
    if card.get("category") in ("fungal", "bacterial", "viral"):
        score += 0.05

    return round(min(score, 1.0), 3)


def build_l4_candidate_pack(
    crop_key: str,
    growth_stage: str,
    view_tag: str,
    region_code: str,
    model_top_labels: list,
    max_candidates: int = 8,
) -> dict:
    """
    Build the L4 candidate pack:
    - Fetch all cards for this crop + universal nutrients
    - Score against context
    - Take top-K seeds
    - Expand 1-hop via edges
    - Guarantee >= 2 nutrient_def cards included
    """
    if not crop_key:
        return {"crop_key": None, "candidates": [], "candidate_count": 0}

    # Fetch all crop + universal cards
    all_cards = fetch_crop_cards(crop_key)
    if not all_cards:
        return {"crop_key": crop_key, "candidates": [], "candidate_count": 0}

    # Score all cards
    region_priors = {}  # TODO: fetch from kb_crops.region_priors
    for c in all_cards:
        c["_score"] = score_card(
            c, model_top_labels, growth_stage, view_tag, region_code, region_priors
        )

    # Sort by score
    all_cards.sort(key=lambda c: c["_score"], reverse=True)

    # Take top-K seeds
    seeds = all_cards[:max_candidates]
    seed_ids = [c["card_id"] for c in seeds]

    # Expand via edges (1-hop)
    edges = fetch_edges_for(seed_ids)
    expanded_ids = set(seed_ids)
    for e in edges:
        expanded_ids.add(e["dst_card_id"])

    # Fetch cards for the expanded ids
    all_by_id = {c["card_id"]: c for c in all_cards}
    missing_ids = expanded_ids - set(all_by_id.keys())
    if missing_ids:
        extra = fetch_cards_by_id(list(missing_ids))
        for c in extra:
            c["_score"] = 0.3  # lower score for edge-expanded
            all_by_id[c["card_id"]] = c

    # Build final candidate list
    candidates = list(all_by_id.values())
    candidates.sort(key=lambda c: c["_score"], reverse=True)

    # Guarantee at least 2 nutrient_def cards
    nutrient_count = sum(1 for c in candidates if c.get("category") == "nutrient_def")
    if nutrient_count < 2:
        for nut_id in ["abiotic:def_n", "abiotic:def_k"]:
            if nut_id not in all_by_id:
                extra = fetch_cards_by_id([nut_id])
                if extra:
                    extra[0]["_score"] = 0.25
                    candidates.append(extra[0])

    # Trim to max
    candidates = candidates[:max_candidates]

    # Compute hash for audit
    pack_data = json.dumps([c["card_id"] for c in candidates], sort_keys=True)
    pack_hash = hashlib.sha256(pack_data.encode()).hexdigest()[:16]

    # Determine missing views for confidence
    missing_views = sorted({
        v for c in candidates for v in (c.get("required_views") or [])
        if v != view_tag
    })

    return {
        "crop_key": crop_key,
        "growth_stage": growth_stage,
        "view_tag": view_tag,
        "region_code": region_code,
        "candidate_count": len(candidates),
        "candidate_pack_hash": pack_hash,
        "required_followup_views": missing_views,
        "candidates": [{
            "card_id": c["card_id"],
            "common_name": c["common_name"],
            "category": c["category"],
            "eppo_code": c.get("eppo_code"),
            "score": c["_score"],
            "required_views": c.get("required_views") or [],
            "quarantine_flag": bool(c.get("quarantine_flag")),
            "mycotoxin_risk": bool(c.get("mycotoxin_risk")),
            "discriminators": c.get("discriminators") or {},
        } for c in candidates],
    }
