# ============================================================
# L4 — EVIDENCE-AWARE GRAPH CANDIDATE RETRIEVAL
# Independent knowledge retrieval. This module does not diagnose.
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
UNIVERSAL_CATEGORIES = {"abiotic", "nutrient_def"}


def _fetch_crop_cards(crop_key: str, growth_stage: Optional[str],
                      view_tag: Optional[str]) -> list:
    """Fetch crop cards, then apply stage/view compatibility filters."""
    try:
        r = requests.get(
            SUPABASE_URL + "/rest/v1/kb_cards",
            headers=HEADERS,
            params={"crop_key": "eq." + crop_key.lower(), "select": "*", "limit": "200"},
            timeout=8,
        )
        if r.status_code != 200:
            print(f"[l4] kb_cards fetch HTTP {r.status_code}", flush=True)
            return []
        rows = [c for c in r.json() if c.get("evidence_status") != "deprecated"]
        if growth_stage:
            rows = [c for c in rows if not c.get("growth_stages") or growth_stage in c["growth_stages"]]
        if view_tag:
            rows = [c for c in rows if not c.get("required_views") or view_tag in c["required_views"]]
        return rows
    except Exception as e:
        print(f"[l4] _fetch_crop_cards failed: {e}", flush=True)
        return []


def _fetch_universal_abiotic(limit: int = 100) -> list:
    """Fetch universal nutrient/abiotic cards; caller chooses balanced coverage."""
    try:
        r = requests.get(
            SUPABASE_URL + "/rest/v1/kb_cards",
            headers=HEADERS,
            params={"crop_key": "is.null", "select": "*", "limit": str(limit)},
            timeout=8,
        )
        if r.status_code != 200:
            return []
        return [c for c in r.json() if c.get("category") in UNIVERSAL_CATEGORIES and c.get("evidence_status") != "deprecated"]
    except Exception as e:
        print(f"[l4] _fetch_universal_abiotic failed: {e}", flush=True)
        return []


def _fetch_edges(src_ids: list) -> dict:
    """Fetch one-hop graph edges from the selected source cards."""
    if not src_ids:
        return {}
    try:
        r = requests.get(
            SUPABASE_URL + "/rest/v1/kb_edges",
            headers=HEADERS,
            params={"src_card_id": "in.(" + ",".join(src_ids) + ")", "select": "*", "limit": "200"},
            timeout=8,
        )
        if r.status_code != 200:
            return {}
        by_src = {}
        for edge in r.json():
            by_src.setdefault(edge["src_card_id"], []).append(edge)
        return by_src
    except Exception as e:
        print(f"[l4] _fetch_edges failed: {e}", flush=True)
        return {}


def _fetch_sources(card_ids: list[str]) -> dict[str, list[dict]]:
    """Fetch source-level provenance for retrieved cards from the governance source table."""
    if not card_ids:
        return {}
    try:
        r = requests.get(
            SUPABASE_URL + "/rest/v1/kb_card_sources",
            headers=HEADERS,
            params={
                "card_id": "in.(" + ",".join(card_ids) + ")",
                "select": "source_id,card_id,source_type,title,publisher,authors,published_at,url,doi,accession,evidence_level,supports,notes",
                "limit": "500",
            },
            timeout=8,
        )
        if r.status_code != 200:
            print(f"[l4] kb_card_sources fetch HTTP {r.status_code}", flush=True)
            return {}
        by_card: dict[str, list[dict]] = {}
        for source in r.json():
            by_card.setdefault(source["card_id"], []).append({
                key: source.get(key) for key in (
                    "source_id", "source_type", "title", "publisher", "authors",
                    "published_at", "url", "doi", "accession", "evidence_level",
                    "supports", "notes",
                )
            })
        return by_card
    except Exception as exc:
        print(f"[l4] _fetch_sources failed: {exc}", flush=True)
        return {}


def _fetch_card_by_id(card_id: str) -> Optional[dict]:
    try:
        r = requests.get(
            SUPABASE_URL + "/rest/v1/kb_cards",
            headers=HEADERS,
            params={"card_id": "eq." + card_id, "select": "*", "limit": "1"},
            timeout=5,
        )
        if r.status_code == 200 and r.json() and r.json()[0].get("evidence_status") != "deprecated":
            return r.json()[0]
    except Exception:
        pass
    return None


def _score_card(card: dict, region_code: Optional[str] = None) -> float:
    """Heuristic retrieval relevance only; never a diagnostic probability."""
    score = 0.0
    disc = card.get("discriminators") or {}
    if disc.get("for_traits"):
        score += 0.40
    if disc.get("against_traits"):
        score += 0.20
    if disc.get("lab_confirm"):
        score += 0.05
    if card.get("eppo_code"):
        score += 0.10
    if card.get("quarantine_flag"):
        score += 0.15
    if card.get("mycotoxin_risk"):
        score += 0.10

    # Evidence status affects retrieval priority, not the truth of a diagnosis.
    status = card.get("evidence_status") or "unreviewed"
    score += {
        "validated": 0.30,
        "expert_reviewed": 0.20,
        "sourced": 0.10,
        "draft": -0.10,
        "unreviewed": -0.20,
        "deprecated": -1.00,
    }.get(status, -0.20)

    regions = card.get("region_codes") or []
    if region_code and regions:
        score += 0.25 if region_code in regions else -0.10
    return score


def _compatible(cards: list, growth_stage: Optional[str], view_tag: Optional[str]) -> list:
    rows = cards
    if growth_stage:
        rows = [c for c in rows if not c.get("growth_stages") or growth_stage in c["growth_stages"]]
    if view_tag:
        rows = [c for c in rows if not c.get("required_views") or view_tag in c["required_views"]]
    return rows


def build_candidate_pack(
    crop_key: str,
    growth_stage: Optional[str] = None,
    view_tag: Optional[str] = None,
    region_code: Optional[str] = None,
    limit: int = 8,
) -> dict:
    """
    Return an evidence-aware candidate pack for downstream diagnostic reasoning.
    The score is a retrieval heuristic, not model confidence or diagnostic accuracy.
    """
    if not crop_key or not crop_key.strip():
        raise ValueError("crop_key is required")
    limit = max(1, min(int(limit), 30))

    crop_cards = _fetch_crop_cards(crop_key, growth_stage, view_tag)
    universal = _compatible(_fetch_universal_abiotic(limit=100), growth_stage, view_tag)

    crop_cards.sort(key=lambda c: _score_card(c, region_code), reverse=True)
    nutrient_cards = [c for c in universal if c.get("category") == "nutrient_def"]
    abiotic_cards = [c for c in universal if c.get("category") == "abiotic"]
    nutrient_cards.sort(key=lambda c: _score_card(c, region_code), reverse=True)
    abiotic_cards.sort(key=lambda c: _score_card(c, region_code), reverse=True)

    # Keep crop-specific coverage while reserving space for non-infectious mimics.
    selected = crop_cards[:max(4, limit - 4)]
    selected += nutrient_cards[:2] + abiotic_cards[:2]

    seen = set()
    unique = []
    for card in selected:
        card_id = card.get("card_id")
        if card_id and card_id not in seen:
            seen.add(card_id)
            unique.append(card)

    # One-hop differential graph expansion. Edges explain why candidates are linked.
    source_ids = [c["card_id"] for c in unique[:max(6, limit - 2)]]
    edges_by_src = _fetch_edges(source_ids)
    for src_id, edges in edges_by_src.items():
        for edge in edges:
            if edge.get("edge_type") not in (
                "confusable_with", "mimics_deficiency", "co_occurs_with"
            ):
                continue
            dst_id = edge.get("dst_card_id")
            if not dst_id or dst_id in seen:
                continue
            destination = _fetch_card_by_id(dst_id)
            if destination:
                destination["_via_edge"] = {
                    "from": src_id,
                    "type": edge.get("edge_type"),
                    "differentiator": edge.get("key_differentiator"),
                    "weight": edge.get("weight"),
                }
                unique.append(destination)
                seen.add(dst_id)

    unique.sort(key=lambda c: _score_card(c, region_code), reverse=True)
    final = unique[:limit]
    sources_by_card = _fetch_sources([card["card_id"] for card in final])
    for card in final:
        card["source_refs"] = sources_by_card.get(card["card_id"], [])
        card["retrieval_score"] = round(_score_card(card, region_code), 4)
        card["evidence_status"] = card.get("evidence_status") or "unreviewed"

    # Explicit release gate: retrieval is not authorization to diagnose.
    release_enabled = os.environ.get("L4_DIAGNOSTIC_RELEASE_ENABLED", "false").lower() == "true"
    benchmark_approved = os.environ.get("L4_DIAGNOSTIC_BENCHMARK_APPROVED", "false").lower() == "true"
    all_candidates_validated = bool(final) and all(
        (c.get("evidence_status") or "unreviewed") == "validated" for c in final
    )
    diagnostic_claims_allowed = release_enabled and benchmark_approved and all_candidates_validated

    return {
        "crop_key": crop_key.lower(),
        "growth_stage": growth_stage,
        "view_tag": view_tag,
        "region_code": region_code,
        "candidate_count": len(final),
        "candidates": final,
        "diagnostic_release_gate": {
            "enabled": release_enabled,
            "benchmark_approved": benchmark_approved,
            "all_candidates_validated": all_candidates_validated,
            "diagnostic_claims_allowed": diagnostic_claims_allowed,
            "decision": "allow" if diagnostic_claims_allowed else "abstain_or_report_unverified_candidates",
            "reason": None if diagnostic_claims_allowed else "Requires L4_DIAGNOSTIC_RELEASE_ENABLED=true, L4_DIAGNOSTIC_BENCHMARK_APPROVED=true, and every returned candidate to have evidence_status=validated.",
        },
        "score_semantics": "heuristic_retrieval_relevance_not_diagnostic_confidence",
        "evidence_warning": (
            "Legacy/unreviewed cards are retrieval leads, not verified diagnostic evidence."
            if any(c.get("evidence_status") == "unreviewed" for c in final) else None
        ),
    }
