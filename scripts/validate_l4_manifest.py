#!/usr/bin/env python3
"""Validate GAIA L4 crop manifests without writing to Supabase.

Usage:
  python scripts/validate_l4_manifest.py [scripts/l4_manifests.json]
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

EXPECTED_CROPS = {
    "maize", "rice", "wheat", "sorghum", "pearl_millet", "barley",
    "cassava", "potato", "yam", "sweet_potato", "soybean", "cowpea",
    "groundnut", "common_bean", "chickpea", "oil_palm", "rapeseed",
    "sunflower", "cocoa", "coffee_arabica", "sugarcane", "cotton",
    "tomato", "chili_pepper", "onion", "cabbage", "okra",
    "banana_plantain", "mango", "citrus_sweet",
}
ALLOWED_CATEGORIES = {
    "fungal", "viral", "bacterial", "oomycete", "phytoplasma", "protist",
    "insect_pest", "nematode", "parasitic_weed", "storage_pest",
    "vertebrate_pest", "weed", "abiotic", "nutrient_def", "mycotoxin",
}


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("scripts/l4_manifests.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    errors: list[str] = []
    crop_keys: set[str] = set()
    ids: set[str] = set()
    categories: Counter[str] = Counter()
    total = 0

    if set(data) != {"anchor", "starter"}:
        errors.append("Manifest must contain exactly 'anchor' and 'starter' groups.")

    for group, crops in data.items():
        if not isinstance(crops, dict):
            errors.append(f"{group}: expected an object of crop_key -> rows.")
            continue
        crop_keys.update(crops)
        for crop_key, rows in crops.items():
            if not isinstance(rows, list):
                errors.append(f"{crop_key}: expected a list of card rows.")
                continue
            for index, row in enumerate(rows):
                total += 1
                label = f"{crop_key}[{index}]"
                if not isinstance(row, list) or len(row) != 12:
                    errors.append(f"{label}: expected exactly 12 legacy manifest fields.")
                    continue
                suffix, category, name, causal_agent, eppo, quarantine, mycotoxin, stages, views, positive, negative, lab = row
                card_id = f"{crop_key}:{suffix}"
                if not suffix or not name:
                    errors.append(f"{label}: suffix and common name are required.")
                if card_id in ids:
                    errors.append(f"{label}: duplicate card_id {card_id}.")
                ids.add(card_id)
                if category not in ALLOWED_CATEGORIES:
                    errors.append(f"{label}: unsupported category {category!r}.")
                else:
                    categories[category] += 1
                if not isinstance(quarantine, bool) or not isinstance(mycotoxin, bool):
                    errors.append(f"{label}: quarantine and mycotoxin flags must be booleans.")
                if not isinstance(stages, str) or not isinstance(views, str):
                    errors.append(f"{label}: growth stages and required views must be strings.")
                if not isinstance(positive, str) or not positive.strip():
                    errors.append(f"{label}: positive discriminators are empty.")
                if not isinstance(negative, str) or not negative.strip():
                    errors.append(f"{label}: negative discriminators are empty.")
                if not isinstance(lab, str) or not lab.strip():
                    errors.append(f"{label}: confirmation method/limitation is empty.")
                if category in {"fungal", "viral", "bacterial", "oomycete", "phytoplasma", "protist"} and not causal_agent:
                    errors.append(f"{label}: pathogen category has no causal agent or explicit unknown marker.")

    missing = EXPECTED_CROPS - crop_keys
    unexpected = crop_keys - EXPECTED_CROPS
    if missing:
        errors.append("Missing Phase 1 crop keys: " + ", ".join(sorted(missing)))
    if unexpected:
        errors.append("Unexpected crop keys (Phase 1 must stay at 30): " + ", ".join(sorted(unexpected)))

    print(f"Crop keys: {len(crop_keys)}")
    print(f"Cards: {total}")
    print(f"Categories: {dict(sorted(categories.items()))}")
    if errors:
        print(f"Validation errors: {len(errors)}")
        for error in errors:
            print(" - " + error)
        return 1
    print("Manifest structure: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
