#!/usr/bin/env python3
"""Verify an already staged GAIA agricultural dataset and emit a JSON report.

Usage:
  python scripts/verify_agricultural_dataset_acquisition.py \
    --root /data/dataset \
    --manifest /data/staging-manifest.json \
    --output /data/acquisition-report.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.services.agricultural_dataset_acquisition import verify_staged_dataset


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, help="Directory containing staged image files")
    parser.add_argument("--manifest", required=True, help="Staging manifest JSON")
    parser.add_argument("--output", required=True, help="Path for audit report JSON")
    args = parser.parse_args()

    staging = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    report = verify_staged_dataset(args.root, staging)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report["audit"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
