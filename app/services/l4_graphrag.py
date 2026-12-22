# ============================================================
# L4 — STRUCTURED CANDIDATE RETRIEVAL
# Fetches diagnosis cards from kb_cards filtered by crop.
# This is the "RAG" feeding L5 DeepSeek Vision.
# ============================================================

import os
import requests
from typing import Optional, List, Dict, Any

SUPABASE_URL = os.environ.get("SUPABASE_URL", "https://pxvtvuwlpzwlkdoxjrep.supabase.co")
SUPABASE_SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")
HEADERS = {
    "apikey": SUPABASE_SERVICE_KEY,
    "Authorization": "Bearer " + SUPABASE_SERVICE_KEY,
    "Content-Type": "application/json",
}


def fetch_l4_candidates(
    crop_key: str,
    growth_stage: Optional[str] = None,
    view_tag: Optional[str] = None,
    region_code: Optional[str] = None,
    max_candidates: int = 8,
) -> List[Dict[str, Any]]:
    """
    L4: Retrieve candidate diagnosis cards for this crop.

    Strategy:
    1. Fetch crop-specific cards (fungal, bacterial, viral, pest, mycotoxin)
    2. Fetch universal nutrient/abiotic cards (crop_key IS NULL)
    3. Score by growth_stage + view_tag + safety flag match
    4. Optionally expand via kb_edges (confusable_with) 1-hop
    5. Return top-N candidate pack

    No vector search here — vision-first flow has no text query to embed.
    Vector search would apply to text Q&A (AskGaiaPanel), not image diagnosis.
    """
    crop_key = (crop_key or "").lower().strip()
    if not crop_key:
        return []

    all_cards: List[Dict[str, Any]] = []

    # 1. Crop-specific cards
    try:
        r = requests.get(
            SUPABASE_URL + "/rest/v1/kb_cards",
            headers=HEADERS,
            params={
                "crop_key": "eq." + crop_key,
                "select": "*",
                "limit": 100,
            },
            timeout=5,
        )
        if r.status_code == 200:
            all_cards.extend(r.json())
        else:
            print(f"[l4] crop fetch HTTP {r.status_code}", flush=True)
    except Exception as e:
        print(f"[l4] crop fetch failed: {e}", flush=True)

    # 2. Universal nutrient/abiotic cards
    try:
        r = requests.get(
            SUPABASE_URL + "/rest/v1/kb_cards",
            headers=HEADERS,
            params={
                "crop_key": "is.null",
                "select": "*",
                "limit": 30,
            },
            timeout=5,
        )
        if r.status_code == 200:
            all_cards.extend(r.json())
    except Exception as e:
        print(f"[l4] nutrient fetch failed: {e}", flush=True)

    if not all_cards:
        print(f"[l4] no cards found for crop={crop_key}", flush=True)
        return []

    # 3. Score each card
    for c in all_cards:
        score = 1.0
        stages = c.get("growth_stages") or []
        if growth_stage and growth_stage in stages:
            score += 0.4
        elif growth_stage and stages and growth_stage not in stages:
            score -= 0.2
        views = c.get("required_views") or []
        if view_tag and view_tag in views:
            score += 0.3
        elif view_tag and views and view_tag not in views:
            score -= 0.1
        if c.get("quarantine_flag"):
            score += 0.1
        if c.get("mycotoxin_risk"):
            score += 0.1
        c["_l4_score"] = score

    # 4. Select top crop-specific + 2 nutrient baseline
    crop_specific = sorted(
        [c for c in all_cards if (c.get("crop_key") or "").lower() == crop_key],
        key=lambda c: c.get("_l4_score", 0), reverse=True,
    )
    nutrient = sorted(
        [c for c in all_cards if not c.get("crop_key")],
        key=lambda c: c.get("_l4_score", 0), reverse=True,
    )

    selected = crop_specific[:max(1, max_candidates - 2)] + nutrient[:2]

    # 5. Optional: expand confusable_with 1-hop
    try:
        card_ids = [c.get("card_id") for c in selected if c.get("card_id")]
        if card_ids:
            r = requests.get(
                SUPABASE_URL + "/rest/v1/kb_edges",
                headers=HEADERS,
                params={
                    "src_card_id": "in.(" + ",".join(card_ids) + ")",
                    "edge_type": "in.(confusable_with,mimics_deficiency)",
                    "select": "*",
                    "limit": 30,
                },
                timeout=5,
            )
            if r.status_code == 200:
                edges = r.json()
                existing_ids = {c.get("card_id") for c in selected}
                new_ids = [
                    e.get("dst_card_id") for e in edges
                    if e.get("dst_card_id") and e.get("dst_card_id") not in existing_ids
                ]
                if new_ids:
                    r2 = requests.get(
                        SUPABASE_URL + "/rest/v1/kb_cards",
                        headers=HEADERS,
                        params={
                            "card_id": "in.(" + ",".join(list(set(new_ids))[:3]) + ")",
                            "select": "*",
                            "limit": 3,
                        },
                        timeout=5,
                    )
                    if r2.status_code == 200:
                        for c in r2.json():
                            c["_l4_score"] = 0.5
                            c["_via_edge"] = True
                            selected.append(c)
    except Exception as e:
        print(f"[l4] edge expansion failed: {e}", flush=True)

    # 6. Final sort and trim
    selected.sort(key=lambda c: c.get("_l4_score", 0), reverse=True)
    return selected[:max_candidates]


def candidates_for_l5(candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Format L4 candidates into the shape L5 DeepSeek expects."""
    out = []
    for c in candidates:
        out.append({
            "card_id": c.get("card_id"),
            "common_name": c.get("common_name"),
            "category": c.get("category"),
            "eppo_code": c.get("eppo_code"),
            "causal_agent": c.get("causal_agent"),
            "discriminators": c.get("discriminators") or {"for_traits": [], "against_traits": []},
            "required_views": c.get("required_views") or [],
            "quarantine_flag": bool(c.get("quarantine_flag", False)),
            "mycotoxin_risk": bool(c.get("mycotoxin_risk", False)),
        })
    return out
