#!/usr/bin/env python3
"""Read-only coverage audit for the 30 Phase 1 L4 crops."""
from __future__ import annotations
import json
import sys
from collections import Counter
from pathlib import Path

PATH = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("scripts/l4_manifests.json")
REQUIRED_DOMAINS = {
    "infectious_pathogen": {"fungal", "viral", "bacterial", "oomycete", "phytoplasma", "protist"},
    "arthropod_pest": {"insect_pest"},
    "nematode": {"nematode"},
    "nutrient_disorder": {"nutrient_def"},
    "abiotic_stress": {"abiotic"},
    "weed": {"weed", "parasitic_weed"},
    "storage_and_food_safety": {"storage_pest", "mycotoxin"},
    "vertebrate_pest": {"vertebrate_pest"},
}

def main() -> int:
    data = json.loads(PATH.read_text(encoding="utf-8"))
    rows_by_crop: dict[str, list] = {}
    for group in data.values():
        for crop, rows in group.items():
            rows_by_crop.setdefault(crop, []).extend(rows)
    print(f"Phase 1 crops: {len(rows_by_crop)}")
    print(f"Total cards: {sum(map(len, rows_by_crop.values()))}")
    all_categories = Counter(row[1] for rows in rows_by_crop.values() for row in rows)
    print("Global category totals:")
    for key, count in sorted(all_categories.items()):
        print(f"  {key}: {count}")
    print("\nPer-crop category gaps (absence is a curation queue, not proof of absence):")
    for crop, rows in sorted(rows_by_crop.items()):
        present = {row[1] for row in rows}
        gaps = [domain for domain, cats in REQUIRED_DOMAINS.items() if not (present & cats)]
        counts = Counter(row[1] for row in rows)
        print(f"  {crop}: {len(rows)} cards; categories={dict(sorted(counts.items()))}; review_gaps={','.join(gaps) or 'none'}")
    print("\nIMPORTANT: this is a manifest inventory, not proof of comprehensive biological coverage.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
