# ============================================================
# L4 — VECTOR + GRAPHRAG CANDIDATE PACK
# Reads kb_cards + kb_edges from Supabase.
# Returns top-8 candidates with discriminators + look-alikes.
# ============================================================

import os
import requests
from typing import Optional

SUPABASE_URL = os.environ.get("SUPABASE_URL", "https://pxvtvuwlpzwlkdoxjrep.supabase.co")
SUPABASE_SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")
HEADERS = {
    "apikey": SUPABASE_SERVICE_KEY,
    "Authorization": "Bearer " + SUPABASE_SERVICE_KEY,
    "Content-Type": "application/json",
}


def _fetch_crop_cards(crop_key: str, growth_stage: Optional[str],
                      view_tag: Optional[str]) -> list:
    """Fetch kb_cards for a crop, filtered by stage + view."""
    try:
        r = requests.get(
            SUPABASE_URL + "/rest/v1/kb_cards",
            headers=HEADERS,
            params={
                "crop_key": "eq." + crop_key.lower(),
                "select": "*",
                "limit": "60",
            },
            timeout=5,
        )
        if r.status_code != 200:
            print(f"[l4] kb_cards fetch HTTP {r.status_code}", flush=True)
            return []
        rows = r.json()

        # Filter by growth stage — only cards that explicitly match OR are universal
        if growth_stage:
            rows = [
                c for c in rows
                if not c.get("growth_stages") or growth_stage in c["growth_stages"]
            ]

        # Filter by view — only cards that don't require specific views OR match
        if view_tag:
            rows = [
                c for c in rows
                if not c.get("required_views") or view_tag in c["required_views"]
            ]

        return rows
    except Exception as e:
        print(f"[l4] _fetch_crop_cards failed: {e}", flush=True)
        return []


def _fetch_universal_abiotic(limit: int = 3) -> list:
    """Fetch universal nutrient/abiotic cards (crop_key IS NULL)."""
    try:
        r = requests.get(
            SUPABASE_URL + "/rest/v1/kb_cards",
            headers=HEADERS,
            params={
                "crop_key": "is.null",
                "select": "*",
                "limit": str(limit),
            },
            timeout=5,
        )
        if r.status_code != 200:
            return []
        return r.json()
    except Exception as e:
        print(f"[l4] _fetch_universal_abiotic failed: {e}", flush=True)
        return []


def _fetch_edges(src_ids: list) -> dict:
    """Fetch 1-hop edges from kb_edges for given card_ids."""
    if not src_ids:
        return {}
    try:
        params = {
            "src_card_id": "in.(" + ",".join(src_ids) + ")",
            "select": "*",
            "limit": "100",
        }
        r = requests.get(
            SUPABASE_URL + "/rest/v1/kb_edges",
            headers=HEADERS,
            params=params,
            timeout=5,
        )
        if r.status_code != 200:
            return {}
        edges = r.json()
        by_src = {}
        for e in edges:
            by_src.setdefault(e["src_card_id"], []).append(e)
        return by_src
    except Exception as e:
        print(f"[l4] _fetch_edges failed: {e}", flush=True)
        return {}


def _fetch_card_by_id(card_id: str) -> Optional[dict]:
    try:
        r = requests.get(
            SUPABASE_URL + "/rest/v1/kb_cards",
            headers=HEADERS,
            params={"card_id": "eq." + card_id, "select": "*", "limit": "1"},
            timeout=3,
        )
        if r.status_code == 200 and r.json():
            return r.json()[0]
    except Exception:
        pass
    return None


def _score_card(card: dict) -> float:
    """Simple heuristic — cards with richer discriminators score higher."""
    s = 0.0
    disc = card.get("discriminators") or {}
    if disc.get("for_traits"):
        s += 0.40
    if disc.get("against_traits"):
        s += 0.20
    if disc.get("lab_confirm"):
        s += 0.05
    if card.get("eppo_code"):
        s += 0.10
    if card.get("quarantine_flag"):
        s += 0.15
    if card.get("mycotoxin_risk"):
        s += 0.10
    return s


def build_candidate_pack(
    crop_key: str,
    growth_stage: Optional[str] = None,
    view_tag: Optional[str] = None,
    region_code: Optional[str] = None,
    limit: int = 8,
) -> dict:
    """
    L4 GraphRAG — returns a candidate pack.
    Structure:
    {
      "crop_key": str,
      "growth_stage": str | None,
      "view_tag": str | None,
      "region_code": str | None,
      "candidate_count": int,
      "candidates": [
        {"card_id", "common_name", "category", "eppo_code",
         "discriminators", "quarantine_flag", "mycotoxin_risk",
         "required_views", "growth_stages", "score"}
      ]
    }
    """
    # 1. Crop-specific cards
    cards = _fetch_crop_cards(crop_key, growth_stage, view_tag)

    # 2. Universal nutrient/abiotic mimics — always present (chlorosis guardrail)
    abiotic = _fetch_universal_abiotic(limit=3)

    # 3. Score + sort
    cards.sort(key=_score_card, reverse=True)

    # 4. Take top 6 crop-specific + top 2 abiotic
    selected = cards[:6] + abiotic[:2]

    # 5. Deduplicate
    seen = set()
    unique = []
    for c in selected:
        cid = c.get("card_id")
        if cid and cid not in seen:
            seen.add(cid)
            unique.append(c)

    # 6. Expand 1-hop edges (look-alikes, co-infections, mimics)
    if unique:
        src_ids = [c["card_id"] for c in unique[:6]]
        edges_by_src = _fetch_edges(src_ids)

        for src_id, edges in edges_by_src.items():
            for e in edges:
                if e.get("edge_type") not in (
                    "confusable_with", "mimics_deficiency", "co_occurs_with"
                ):
                    continue
                dst_id = e.get("dst_card_id")
                if dst_id and dst_id not in seen:
                    dst = _fetch_card_by_id(dst_id)
                    if dst:
                        dst["_via_edge"] = {
                            "from": src_id,
                            "type": e.get("edge_type"),
                            "differentiator": e.get("key_differentiator"),
                        }
                        unique.append(dst)
                        seen.add(dst_id)

    # 7. Final sort + cap
    unique.sort(key=_score_card, reverse=True)
    final = unique[:limit]

    return {
        "crop_key": crop_key,
        "growth_stage": growth_stage,
        "view_tag": view_tag,
        "region_code": region_code,
        "candidate_count": len(final),
        "candidates": final,
    }
