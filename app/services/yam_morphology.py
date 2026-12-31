"""Read-only, versioned yam morphology reference.

This is a field-observation standard, not a taxonomic classifier or diagnosis.
"""
from functools import lru_cache
import json
from pathlib import Path
from typing import Any, Dict

_REFERENCE = (
    Path(__file__).resolve().parents[2]
    / "data" / "yam" / "mz19_4_yam_morphology_reference_v1.0.0-draft.json"
)


@lru_cache(maxsize=1)
def load_yam_morphology_reference() -> Dict[str, Any]:
    """Load the versioned morphology reference shipped with the application."""
    data = json.loads(_REFERENCE.read_text(encoding="utf-8"))
    if data.get("milestone") != "MZ-19.4":
        raise ValueError("Unexpected yam morphology reference milestone")
    if data.get("status") != "draft_reference_not_taxonomic_identification_or_diagnostic_authority":
        raise ValueError("Yam morphology reference must remain non-diagnostic")
    return data
