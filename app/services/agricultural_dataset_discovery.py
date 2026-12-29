"""Validation for the versioned agricultural dataset discovery register.

Discovery records are leads only. This module does not accept datasets, approve
licenses, verify downloaded content, or admit models.
"""
from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

SCHEMA = "gaia.agricultural-dataset-discovery.v1"
LICENSE_STATES = {
    "unclear_conflicting_evidence",
    "restricted_commercial_permission_required",
    "restricted_noncommercial_use",
    "pending_primary_license_review",
    "reported_license_requires_release_file_check",
    "mirror_license_reported_primary_release_check_required",
    "unclear_original_rights_review_required",
    "license_unverified",
    "record_level_license_reported_underlying_rights_pending",
}


class AgriculturalDatasetDiscoveryError(ValueError):
    """Discovery register is malformed or overstates evidence."""


def _https_url(value: Any, field: str) -> None:
    if not isinstance(value, str):
        raise AgriculturalDatasetDiscoveryError(f"{field} must be a URL")
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.netloc:
        raise AgriculturalDatasetDiscoveryError(f"{field} must be HTTPS")


def validate_agricultural_dataset_discovery(register: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(register, dict) or register.get("schema_version") != SCHEMA:
        raise AgriculturalDatasetDiscoveryError("Unsupported discovery register schema")
    candidates = register.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        raise AgriculturalDatasetDiscoveryError("At least one discovery candidate is required")
    seen: set[str] = set()
    category_coverage: set[str] = set()
    for item in candidates:
        if not isinstance(item, dict):
            raise AgriculturalDatasetDiscoveryError("Each candidate must be an object")
        candidate_id = item.get("candidate_id")
        if not isinstance(candidate_id, str) or not candidate_id.strip() or candidate_id in seen:
            raise AgriculturalDatasetDiscoveryError("Candidate IDs must be present and unique")
        seen.add(candidate_id)
        for field in ("name", "publisher", "release", "task", "suitability"):
            if not isinstance(item.get(field), str) or not item[field].strip():
                raise AgriculturalDatasetDiscoveryError(f"{candidate_id}: {field} is required")
        _https_url(item.get("source_url"), f"{candidate_id}.source_url")
        evidence = item.get("evidence_urls")
        if not isinstance(evidence, list) or not evidence:
            raise AgriculturalDatasetDiscoveryError(f"{candidate_id}: evidence_urls are required")
        for index, url in enumerate(evidence):
            _https_url(url, f"{candidate_id}.evidence_urls[{index}]")
        categories = item.get("target_categories")
        if not isinstance(categories, list) or not categories:
            raise AgriculturalDatasetDiscoveryError(f"{candidate_id}: target_categories are required")
        category_coverage.update(categories)
        license_info = item.get("license")
        if not isinstance(license_info, dict):
            raise AgriculturalDatasetDiscoveryError(f"{candidate_id}: license record is required")
        if license_info.get("status") not in LICENSE_STATES:
            raise AgriculturalDatasetDiscoveryError(f"{candidate_id}: unsupported or prematurely cleared license state")
        if license_info.get("commercial_use") != "not_cleared":
            raise AgriculturalDatasetDiscoveryError(f"{candidate_id}: discovery cannot clear commercial use")
        if item.get("acceptance_status") != "not_accepted":
            raise AgriculturalDatasetDiscoveryError(f"{candidate_id}: discovery cannot accept a dataset")
    models = register.get("model_artifacts")
    if not isinstance(models, dict) or models.get("status") != "none_verified" or models.get("candidates") != []:
        raise AgriculturalDatasetDiscoveryError("Unverified model artifacts must remain explicitly empty")
    gaps = register.get("gaps")
    if not isinstance(gaps, list):
        raise AgriculturalDatasetDiscoveryError("Explicit coverage gaps are required")
    return {
        "schema_version": "gaia.agricultural-dataset-discovery-validation.v1",
        "candidate_count": len(candidates),
        "candidate_ids": sorted(seen),
        "covered_categories": sorted(category_coverage),
        "model_artifacts": "none_verified",
        "dataset_acceptance": "not_performed",
        "license_eligibility": "not_adjudicated",
        "validation_status": "discovery_register_structure_valid_only",
    }
