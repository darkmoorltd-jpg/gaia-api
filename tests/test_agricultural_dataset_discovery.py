import json
from pathlib import Path

import pytest

from app.services.agricultural_dataset_discovery import (
    AgriculturalDatasetDiscoveryError,
    validate_agricultural_dataset_discovery,
)


REGISTER = Path("data/research_candidates/agricultural_dataset_candidates.v1.json")


def load_register():
    return json.loads(REGISTER.read_text(encoding="utf-8"))


def test_candidate_register_validates_without_accepting_or_admitting():
    result = validate_agricultural_dataset_discovery(load_register())
    assert result["candidate_count"] >= 5
    assert "visible_lesion_like_regions" in result["covered_categories"]
    assert result["model_artifacts"] == "none_verified"
    assert result["dataset_acceptance"] == "not_performed"


def test_rejects_http_and_missing_evidence_urls():
    data = load_register()
    data["candidates"][0]["source_url"] = "http://example.org/dataset"
    with pytest.raises(AgriculturalDatasetDiscoveryError, match="HTTPS"):
        validate_agricultural_dataset_discovery(data)
    data = load_register()
    data["candidates"][0]["evidence_urls"] = []
    with pytest.raises(AgriculturalDatasetDiscoveryError, match="evidence_urls"):
        validate_agricultural_dataset_discovery(data)


def test_rejects_license_clearance_or_dataset_acceptance_from_discovery():
    data = load_register()
    data["candidates"][0]["license"]["commercial_use"] = "cleared"
    with pytest.raises(AgriculturalDatasetDiscoveryError, match="cannot clear"):
        validate_agricultural_dataset_discovery(data)
    data = load_register()
    data["candidates"][0]["acceptance_status"] = "accepted"
    with pytest.raises(AgriculturalDatasetDiscoveryError, match="cannot accept"):
        validate_agricultural_dataset_discovery(data)


def test_rejects_duplicate_candidate_ids_and_unverified_model_claims():
    data = load_register()
    data["candidates"][1]["candidate_id"] = data["candidates"][0]["candidate_id"]
    with pytest.raises(AgriculturalDatasetDiscoveryError, match="unique"):
        validate_agricultural_dataset_discovery(data)
    data = load_register()
    data["model_artifacts"]["status"] = "verified"
    with pytest.raises(AgriculturalDatasetDiscoveryError, match="model artifacts"):
        validate_agricultural_dataset_discovery(data)


def test_rejects_unknown_license_state():
    data = load_register()
    data["candidates"][0]["license"]["status"] = "approved"
    with pytest.raises(AgriculturalDatasetDiscoveryError, match="license state"):
        validate_agricultural_dataset_discovery(data)
