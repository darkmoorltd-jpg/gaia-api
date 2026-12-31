"""Versioned yam taxonomy concepts and farmer-label resolution.

Resolution maps a farmer's declared label to a taxonomic concept. It is not
botanical identification and must never be inferred from diagnostic imagery.
"""
from functools import lru_cache
import json
from pathlib import Path
from typing import Any, Dict, Optional

_REGISTRY = Path(__file__).resolve().parents[2] / "data" / "yam" / "mz19_3_yam_taxonomy_registry_v1.0.0-draft.json"


@lru_cache(maxsize=1)
def load_yam_taxonomy_registry() -> Dict[str, Any]:
    return json.loads(_REGISTRY.read_text(encoding="utf-8"))


def resolve_yam_declaration(declared_name: Optional[str]) -> Optional[Dict[str, Any]]:
    """Resolve exact declared labels only; return None for missing/unmapped labels."""
    if declared_name is None:
        return None
    key = " ".join(declared_name.casefold().split())
    for record in load_yam_taxonomy_registry().get("records", []):
        aliases = [record["concept_id"], *record.get("farmer_labels", [])]
        if any(key == " ".join(alias.casefold().split()) for alias in aliases):
            return {
                "concept_id": record["concept_id"],
                "declared_name": declared_name,
                "accepted_name_by_backbone": record.get("accepted_name_by_backbone", {}),
                "name_status": record.get("name_status", {}),
                "scope_note": record.get("scope_note", ""),
                "source_refs": record.get("source_refs", []),
                "registry_version": load_yam_taxonomy_registry().get("schema_version"),
                "registry_status": load_yam_taxonomy_registry().get("status"),
            }
    return None
