# ============================================================
# L4 — EVIDENCE-AWARE CROP-CONDITION GRAPH RETRIEVAL
# Retrieval relevance is not diagnostic confidence.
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


def _fetch_cards(params: dict, timeout: int = 8) -> list:
    try:
        response = requests.get(
            SUPABASE_URL + "/rest/v1/kb_cards",
            headers=HEADERS,
            params=params,
            timeout=timeout,
        )
        if response.status_code != 200:
            print(f"[l4] kb_cards fetch HTTP {response.status_code}", flush=True)
            return []
        return [card for card in (response.json() or [])
                if card.get("evidence_status") != "deprecated"]
    except Exception as exc:
        print(f"[l4] card fetch failed: {exc}", flush=True)
        return []


def _fetch_crop_cards(crop_key: str, growth_stage: Optional[str],
                      view_tag: Optional[str]) -> list:
    rows = _fetch_cards({
        "crop_key": "eq." + crop_key.lower(),
        "select": "*",
        "limit": "200",
    })
    return _compatible(rows, growth_stage, view_tag)


def _fetch_universal_abiotic(limit: int = 100) -> list:
    return [card for card in _fetch_cards({
        "crop_key": "is.null", "select": "*", "limit": str(limit)
    }) if card.get("category") in UNIVERSAL_CATEGORIES]


def _fetch_crop_edges(crop_key: str) -> list:
    """Fetch typed links from the canonical crop registry node."""
    try:
        response = requests.get(
            SUPABASE_URL + "/rest/v1/kb_crop_edges",
            headers=HEADERS,
            params={
                "crop_key": "eq." + crop_key,
                "select": "*",
                "limit": "500",
            },
            timeout=8,
        )
        if response.status_code != 200:
            print(f"[l4] kb_crop_edges fetch HTTP {response.status_code}", flush=True)
            return []
        return [edge for edge in (response.json() or [])
                if edge.get("review_status") != "rejected"]
    except Exception as exc:
        print(f"[l4] crop-edge fetch failed: {exc}", flush=True)
        return []


def _fetch_edges(src_ids: list) -> dict:
    """Fetch graph edges for crop nodes and condition-card nodes."""
    if not src_ids:
        return {}
    try:
        response = requests.get(
            SUPABASE_URL + "/rest/v1/kb_edges",
            headers=HEADERS,
            params={
                "src_card_id": "in.(" + ",".join(src_ids) + ")",
                "select": "*",
                "limit": "1000",
            },
            timeout=8,
        )
        if response.status_code != 200:
            print(f"[l4] kb_edges fetch HTTP {response.status_code}", flush=True)
            return {}
        by_src = {}
        for edge in response.json() or []:
            if edge.get("review_status") == "rejected":
                continue
            by_src.setdefault(edge["src_card_id"], []).append(edge)
        return by_src
    except Exception as exc:
        print(f"[l4] edge fetch failed: {exc}", flush=True)
        return {}


def _fetch_card_by_id(card_id: str) -> Optional[dict]:
    rows = _fetch_cards({"card_id": "eq." + card_id, "select": "*", "limit": "1"}, timeout=5)
    return rows[0] if rows else None


def _fetch_sources(card_ids: list[str]) -> dict[str, list[dict]]:
    if not card_ids:
        return {}
    try:
        response = requests.get(
            SUPABASE_URL + "/rest/v1/kb_card_sources",
            headers=HEADERS,
            params={
                "card_id": "in.(" + ",".join(card_ids) + ")",
                "select": "source_id,card_id,source_type,title,publisher,authors,published_at,url,doi,accession,evidence_level,supports,notes,review_status",
                "limit": "500",
            },
            timeout=8,
        )
        if response.status_code != 200:
            print(f"[l4] source fetch HTTP {response.status_code}", flush=True)
            return {}
        by_card = {}
        for source in response.json() or []:
            by_card.setdefault(source["card_id"], []).append({
                key: source.get(key) for key in (
                    "source_id", "source_type", "title", "publisher", "authors",
                    "published_at", "url", "doi", "accession", "evidence_level",
                    "supports", "notes", "review_status",
                )
            })
        return by_card
    except Exception as exc:
        print(f"[l4] source fetch failed: {exc}", flush=True)
        return {}


def _score_card(card: dict, region_code: Optional[str] = None) -> float:
    """Heuristic retrieval relevance only; never diagnostic probability."""
    score = 0.0
    discriminators = card.get("discriminators") or {}
    if discriminators.get("for_traits"):
        score += 0.40
    if discriminators.get("against_traits"):
        score += 0.20
    if discriminators.get("lab_confirm"):
        score += 0.05
    if card.get("eppo_code"):
        score += 0.10
    if card.get("quarantine_flag"):
        score += 0.15
    if card.get("mycotoxin_risk"):
        score += 0.10
    score += {
        "validated": 0.30,
        "expert_reviewed": 0.20,
        "sourced": 0.10,
        "draft": -0.10,
        "unreviewed": -0.20,
        "deprecated": -1.00,
    }.get(card.get("evidence_status") or "unreviewed", -0.20)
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
    if not crop_key or not crop_key.strip():
        raise ValueError("crop_key is required")
    crop_key = crop_key.lower().strip()
    limit = max(1, min(int(limit), 30))

    # Resolve via the canonical crop node first. The card query is retained as a
    # compatibility fallback for legacy rows and for universal diagnostic mimics.
    crop_node = "crop:" + crop_key
    crop_edge_rows = _fetch_crop_edges(crop_key)
    linked_ids = [
        edge.get("dst_card_id") for edge in crop_edge_rows
        if edge.get("edge_type") == "crop_has_condition" and edge.get("dst_card_id")
    ]
    graph_cards = []
    for card_id in linked_ids[:200]:
        card = _fetch_card_by_id(card_id)
        if card:
            graph_cards.append(card)

    # Fallback makes older or newly added cards discoverable before graph re-indexing.
    crop_cards = graph_cards or _fetch_crop_cards(crop_key, growth_stage, view_tag)
    crop_cards = _compatible(crop_cards, growth_stage, view_tag)
    universal = _compatible(_fetch_universal_abiotic(100), growth_stage, view_tag)

    crop_cards.sort(key=lambda card: _score_card(card, region_code), reverse=True)
    pathogen_categories = {"fungal", "bacterial", "viral", "oomycete", "protist", "phytoplasma"}
    pest_categories = {"insect_pest", "nematode", "vertebrate_pest", "storage_pest", "parasitic_weed", "weed"}
    disease_cards = [c for c in crop_cards if c.get("category") in pathogen_categories]
    pest_cards = [c for c in crop_cards if c.get("category") in pest_categories]
    other_crop_cards = [c for c in crop_cards if c.get("category") not in pathogen_categories | pest_categories]

    # Preserve the diagnostic taxonomy in the candidate pack. Disease-only
    # retrieval can miss a visible pest, and pest-only retrieval can miss abiotic
    # or nutrient mimics. Quotas are retrieval coverage, never confidence.
    selected = disease_cards[:min(4, limit)]
    remaining = max(0, limit - len(selected))
    selected += pest_cards[:min(2, remaining)]
    remaining = max(0, limit - len(selected))
    selected += other_crop_cards[:min(2, remaining)]

    # Fill unused quota from the strongest remaining crop-specific candidates.
    selected_ids = {c.get("card_id") for c in selected}
    remaining = max(0, limit - len(selected))
    selected += [c for c in crop_cards if c.get("card_id") not in selected_ids][:remaining]

    nutrient = sorted((c for c in universal if c.get("category") == "nutrient_def"),
                      key=lambda c: _score_card(c, region_code), reverse=True)
    abiotic = sorted((c for c in universal if c.get("category") == "abiotic"),
                     key=lambda c: _score_card(c, region_code), reverse=True)
    # Universal mimics supplement crop-specific coverage only when present.
    selected_ids = {c.get("card_id") for c in selected}
    for mimic in nutrient[:1] + abiotic[:1]:
        if len(selected) >= limit:
            break
        if mimic.get("card_id") not in selected_ids:
            selected.append(mimic)
            selected_ids.add(mimic.get("card_id"))
    seen, unique = set(), []
    for card in selected:
        card_id = card.get("card_id")
        if card_id and card_id not in seen:
            seen.add(card_id)
            unique.append(card)

    # Expand one hop across accepted or pending relationships, but never rejected edges.
    condition_edges = _fetch_edges([card["card_id"] for card in unique if card.get("card_id")])
    relationship_map = []
    for source_id, edges in condition_edges.items():
        for edge in edges:
            edge_type = edge.get("edge_type")
            if edge_type not in {
                "confusable_with", "mimics_deficiency", "co_occurs_with",
                "shares_causal_agent", "vector_of", "symptom_similar_to",
            }:
                continue
            destination_id = edge.get("dst_card_id")
            if not destination_id:
                continue
            relationship_map.append({
                "from": source_id,
                "to": destination_id,
                "type": edge_type,
                "review_status": edge.get("review_status") or "pending_review",
                "relationship_basis": edge.get("relationship_basis") or "legacy_unclassified",
                "differentiator": edge.get("key_differentiator"),
                "weight": edge.get("weight"),
            })
            if destination_id in seen:
                continue
            destination = _fetch_card_by_id(destination_id)
            if destination:
                destination["_via_edge"] = relationship_map[-1]
                unique.append(destination)
                seen.add(destination_id)

    unique.sort(key=lambda card: _score_card(card, region_code), reverse=True)
    final = unique[:limit]
    sources_by_card = _fetch_sources([card["card_id"] for card in final])
    for card in final:
        card["source_refs"] = sources_by_card.get(card["card_id"], [])
        card["retrieval_score"] = round(_score_card(card, region_code), 4)
        card["evidence_status"] = card.get("evidence_status") or "unreviewed"
        card["evidence_verified"] = (
            card["evidence_status"] in {"sourced", "expert_reviewed", "validated"}
            and any(s.get("review_status") == "accepted" for s in card["source_refs"])
        )

    enabled = os.environ.get("L4_DIAGNOSTIC_RELEASE_ENABLED", "false").lower() == "true"
    benchmark = os.environ.get("L4_DIAGNOSTIC_BENCHMARK_APPROVED", "false").lower() == "true"
    all_validated = bool(final) and all(
        c.get("evidence_status") == "validated" and c.get("evidence_verified")
        for c in final
    )
    allowed = enabled and benchmark and all_validated

    category_counts = {}
    for card in final:
        category_counts[card.get("category", "unknown")] = category_counts.get(card.get("category", "unknown"), 0) + 1

    return {
        "crop_key": crop_key,
        "crop_node": crop_node,
        "growth_stage": growth_stage,
        "view_tag": view_tag,
        "region_code": region_code,
        "candidate_count": len(final),
        "candidates": final,
        "relationships": relationship_map,
        "retrieval_path": "crop_node_graph" if crop_edge_rows else "crop_key_compatibility_fallback",
        "category_counts": category_counts,
        "diagnostic_release_gate": {
            "enabled": enabled,
            "benchmark_approved": benchmark,
            "all_candidates_validated": all_validated,
            "diagnostic_claims_allowed": allowed,
            "decision": "allow" if allowed else "abstain_or_report_unverified_candidates",
            "reason": None if allowed else "Requires approved evidence sources for every candidate, validated card status, L4 release enabled, and independent benchmark approval.",
        },
        "score_semantics": "heuristic_retrieval_relevance_not_diagnostic_confidence",
        "evidence_warning": (
            "Legacy/unreviewed cards and pending graph relationships are retrieval leads, not verified diagnostic evidence."
            if any(c.get("evidence_status") == "unreviewed" for c in final) else None
        ),
    }
