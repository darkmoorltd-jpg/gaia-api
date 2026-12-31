#!/usr/bin/env python3
"""Controlled Cohere embedding backfill for L4 cards.

Only sourced, expert_reviewed, or validated cards are embedded by default.
Use --dry-run (default) to inspect scope. --apply performs writes.
"""
from __future__ import annotations
import argparse
import json
import os
import sys
from typing import Any

import requests

from app.services.knowledge_embedder import embed_texts, COHERE_MODEL

BASE_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")
BATCH_SIZE = 48
ELIGIBLE = {"sourced", "expert_reviewed", "validated"}


def headers() -> dict[str, str]:
    if not BASE_URL or not SERVICE_KEY:
        raise RuntimeError("Set SUPABASE_URL and SUPABASE_SERVICE_KEY.")
    return {
        "apikey": SERVICE_KEY,
        "Authorization": f"Bearer {SERVICE_KEY}",
        "Content-Type": "application/json",
    }


def document_text(card: dict[str, Any]) -> str:
    knowledge = card.get("knowledge") or {}
    disc = card.get("discriminators") or {}
    parts = [
        f"Crop: {card.get('crop_key') or 'universal'}",
        f"Category: {card.get('category') or ''}",
        f"Condition: {card.get('common_name') or ''}",
        f"Causal agent: {card.get('causal_agent') or ''}",
        f"Growth stages: {', '.join(card.get('growth_stages') or [])}",
        f"Required views: {', '.join(card.get('required_views') or [])}",
        f"Supporting traits: {'; '.join(disc.get('for_traits') or [])}",
        f"Contradicting traits: {'; '.join(disc.get('against_traits') or [])}",
        f"Confirmation: {disc.get('lab_confirm') or ''}",
        "Structured knowledge: " + json.dumps(knowledge, ensure_ascii=False, sort_keys=True),
    ]
    return "\n".join(p for p in parts if p.strip())


def fetch_cards(limit: int | None) -> list[dict]:
    params = {
        "select": "card_id,crop_key,category,common_name,causal_agent,growth_stages,required_views,discriminators,knowledge,evidence_status,embedding",
        "order": "card_id.asc",
        "limit": str(limit or 10000),
    }
    r = requests.get(f"{BASE_URL}/rest/v1/kb_cards", headers=headers(), params=params, timeout=30)
    r.raise_for_status()
    return r.json()


def patch_embedding(card_id: str, vector: list[float]) -> None:
    r = requests.patch(
        f"{BASE_URL}/rest/v1/kb_cards",
        headers={**headers(), "Prefer": "return=minimal"},
        params={"card_id": f"eq.{card_id}"},
        json={"embedding": vector, "embedding_model": COHERE_MODEL},
        timeout=30,
    )
    r.raise_for_status()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="write embeddings; default is dry-run")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--include-unreviewed", action="store_true",
                        help="exploratory only; embeds unreviewed cards but does not upgrade their evidence status")
    args = parser.parse_args()

    cards = fetch_cards(args.limit)
    eligible = []
    skipped = CounterLike()
    for card in cards:
        status = card.get("evidence_status") or "unreviewed"
        if status in ELIGIBLE or (args.include_unreviewed and status in {"unreviewed", "draft"}):
            if card.get("embedding") is None:
                eligible.append(card)
        else:
            skipped.add(status)
    print(f"Fetched {len(cards)} cards; embedding candidates: {len(eligible)}")
    print(f"Skipped evidence statuses: {skipped.values}")
    print(f"Model: {COHERE_MODEL}; write mode: {'APPLY' if args.apply else 'DRY RUN'}")
    if not args.apply:
        print("No writes performed. Review evidence statuses and schema/vector dimensions before applying.")
        return 0

    for start in range(0, len(eligible), BATCH_SIZE):
        batch = eligible[start:start + BATCH_SIZE]
        vectors = embed_texts([document_text(c) for c in batch], input_type="search_document")
        if len(vectors) != len(batch) or any(len(v) != 1024 for v in vectors):
            raise RuntimeError("Embedding count/dimension mismatch; refusing database writes.")
        for card, vector in zip(batch, vectors):
            patch_embedding(card["card_id"], vector)
        print(f"Embedded {min(start + len(batch), len(eligible))}/{len(eligible)}")

    print("Embedding backfill completed. Evidence status was not changed.")
    return 0


class CounterLike:
    def __init__(self) -> None:
        self.values: dict[str, int] = {}
    def add(self, key: str) -> None:
        self.values[key] = self.values.get(key, 0) + 1


if __name__ == "__main__":
    raise SystemExit(main())
