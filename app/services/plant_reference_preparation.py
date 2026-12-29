"""Independent plant-reference label intake and benchmark record preparation.

This module validates declared review/provenance metadata and joins it to
recorded hosted-provider outputs. It does not authenticate reviewers, verify
taxonomy claims, fetch provider APIs, or establish dataset representativeness.
"""
from __future__ import annotations

import math
import re
from typing import Any
from urllib.parse import urlparse

SCHEMA = "gaia.plant-reference-label.v1"
SPLITS = {"train", "validation", "test"}
TASKS = {"plant_identification", "crop_identification", "weed_identification"}
REVIEW_STATES = {"expert_adjudicated", "multi_expert_consensus", "reference_taxonomy_verified"}
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
NAME_RE = re.compile(r"^[A-Z][a-z-]+(?: [a-z][a-z-]+){1,3}$")


class PlantReferencePreparationError(ValueError):
    """Reference-label or provider-run preparation failed."""


def _text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise PlantReferencePreparationError(f"{field} is required")
    return value.strip()


def _https(value: Any, field: str) -> str:
    url = _text(value, field)
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise PlantReferencePreparationError(f"{field} must be HTTPS")
    return url


def _taxa(values: Any, field: str) -> list[str]:
    if not isinstance(values, list) or not values:
        raise PlantReferencePreparationError(f"{field} must be a non-empty list")
    result = []
    for value in values:
        name = _text(value, field)
        if not NAME_RE.fullmatch(name):
            raise PlantReferencePreparationError(f"{field} must contain normalized scientific names")
        if name in result:
            raise PlantReferencePreparationError(f"{field} contains duplicate taxa")
        result.append(name)
    return result


def validate_plant_reference_label(label: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(label, dict) or label.get("schema_version") != SCHEMA:
        raise PlantReferencePreparationError("Unsupported plant reference-label schema")
    sample_id = _text(label.get("sample_id"), "sample_id")
    digest = _text(label.get("image_sha256"), "image_sha256")
    if not SHA256_RE.fullmatch(digest):
        raise PlantReferencePreparationError("image_sha256 must be 64 lowercase hexadecimal characters")
    task = label.get("task")
    if task not in TASKS:
        raise PlantReferencePreparationError("Unsupported reference-label task")
    taxa = _taxa(label.get("reference_taxa"), "reference_taxa")
    reference_id = _text(label.get("ground_truth_reference_id"), "ground_truth_reference_id")
    status = label.get("review_status")
    if status not in REVIEW_STATES:
        raise PlantReferencePreparationError("Reference label requires an approved review status")
    reviewers = label.get("reviewers")
    if not isinstance(reviewers, list) or not reviewers:
        raise PlantReferencePreparationError("At least one named reviewer record is required")
    reviewer_ids = set()
    for reviewer in reviewers:
        if not isinstance(reviewer, dict):
            raise PlantReferencePreparationError("Reviewer records must be objects")
        reviewer_id = _text(reviewer.get("reviewer_id"), "reviewer_id")
        if reviewer_id in reviewer_ids:
            raise PlantReferencePreparationError("Reviewer IDs must be unique")
        reviewer_ids.add(reviewer_id)
        _text(reviewer.get("role"), "reviewer.role")
        _text(reviewer.get("qualification"), "reviewer.qualification")
        _text(reviewer.get("reviewed_at"), "reviewer.reviewed_at")
    if status == "multi_expert_consensus" and len(reviewer_ids) < 2:
        raise PlantReferencePreparationError("Multi-expert consensus requires at least two distinct reviewers")
    authority = label.get("taxonomy_authority")
    if not isinstance(authority, dict):
        raise PlantReferencePreparationError("taxonomy_authority is required")
    _text(authority.get("name"), "taxonomy_authority.name")
    _https(authority.get("record_url"), "taxonomy_authority.record_url")
    _text(authority.get("accessed_at"), "taxonomy_authority.accessed_at")
    group_ids = label.get("group_ids")
    if not isinstance(group_ids, list) or not group_ids:
        raise PlantReferencePreparationError("group_ids must include source/farm/plant/session grouping keys")
    groups = sorted({_text(group, "group_ids item") for group in group_ids})
    if task == "weed_identification" and not isinstance(label.get("weed_context"), dict):
        raise PlantReferencePreparationError("Weed labels require crop/field management context")
    return {
        "sample_id": sample_id, "image_sha256": digest, "task": task,
        "reference_taxa": taxa, "ground_truth_reference_id": reference_id,
        "ground_truth_status": status, "reviewers": reviewers,
        "taxonomy_authority": authority, "group_ids": groups,
        "weed_context": label.get("weed_context"),
    }


def prepare_plant_identification_records(
    reference_labels: list[dict[str, Any]],
    provider_runs: list[dict[str, Any]],
    split_assignments: dict[str, str],
) -> dict[str, Any]:
    """Join independent labels to recorded provider outputs using sample ID + SHA-256."""
    if not isinstance(reference_labels, list) or not reference_labels:
        raise PlantReferencePreparationError("reference_labels must be non-empty")
    if not isinstance(provider_runs, list) or not provider_runs:
        raise PlantReferencePreparationError("provider_runs must be non-empty")
    if not isinstance(split_assignments, dict):
        raise PlantReferencePreparationError("split_assignments must be an object")
    labels = [validate_plant_reference_label(item) for item in reference_labels]
    label_by_id = {item["sample_id"]: item for item in labels}
    if len(label_by_id) != len(labels):
        raise PlantReferencePreparationError("Reference sample IDs must be unique")
    if set(split_assignments) != set(label_by_id):
        raise PlantReferencePreparationError("Every reference sample must have exactly one split assignment")
    group_splits: dict[str, str] = {}
    for label in labels:
        split = split_assignments[label["sample_id"]]
        if split not in SPLITS:
            raise PlantReferencePreparationError("Split assignments must be train, validation or test")
        for group in label["group_ids"]:
            previous = group_splits.setdefault(group, split)
            if previous != split:
                raise PlantReferencePreparationError(f"Group leakage across splits: {group}")

    runs_by_id = {}
    for run in provider_runs:
        if not isinstance(run, dict):
            raise PlantReferencePreparationError("Provider runs must be objects")
        sample_id = _text(run.get("sample_id"), "provider_run.sample_id")
        if sample_id in runs_by_id:
            raise PlantReferencePreparationError(f"Duplicate provider run for sample {sample_id}")
        if sample_id not in label_by_id:
            raise PlantReferencePreparationError(f"Provider run has no independent reference label: {sample_id}")
        if run.get("image_sha256") != label_by_id[sample_id]["image_sha256"]:
            raise PlantReferencePreparationError(f"Image hash mismatch for sample {sample_id}")
        provider = _text(run.get("provider"), "provider")
        model_version = _text(run.get("model_version"), "model_version")
        captured_at = _text(run.get("captured_at"), "captured_at")
        response_status = run.get("response_status")
        if response_status not in {"success", "abstained", "error"}:
            raise PlantReferencePreparationError("response_status must be success, abstained or error")
        candidates = run.get("candidates")
        if not isinstance(candidates, list) or len(candidates) > 100:
            raise PlantReferencePreparationError("candidates must be a list of at most 100 entries")
        normalized, seen, previous = [], set(), math.inf
        for candidate in candidates:
            if not isinstance(candidate, dict):
                raise PlantReferencePreparationError("Provider candidates must be objects")
            name = _taxa([candidate.get("scientific_name")], "provider scientific_name")[0]
            score = candidate.get("score")
            if isinstance(score, bool) or not isinstance(score, (int, float)) or not math.isfinite(float(score)) or not 0 <= float(score) <= 1:
                raise PlantReferencePreparationError("Provider scores must be finite values from 0 to 1")
            if name in seen or float(score) > previous:
                raise PlantReferencePreparationError("Provider candidates must be unique and descending by score")
            seen.add(name)
            previous = float(score)
            normalized.append({"scientific_name": name, "score": float(score)})
        if response_status == "success" and not normalized:
            raise PlantReferencePreparationError("Successful provider runs require at least one candidate")
        if response_status != "success" and normalized:
            raise PlantReferencePreparationError("Abstained/error provider runs cannot contain candidates")
        runs_by_id[sample_id] = {
            "provider": provider, "model_version": model_version,
            "captured_at": captured_at, "response_status": response_status,
            "predictions": normalized,
        }
    if set(runs_by_id) != set(label_by_id):
        raise PlantReferencePreparationError("Each reference label requires exactly one recorded provider run")

    records = []
    for sample_id, label in sorted(label_by_id.items()):
        run = runs_by_id[sample_id]
        records.append({
            "case_id": sample_id,
            "split": split_assignments[sample_id],
            "task": label["task"],
            "reference_taxa": label["reference_taxa"],
            "predictions": run["predictions"],
            "ground_truth_reference_id": label["ground_truth_reference_id"],
            "ground_truth_status": label["ground_truth_status"],
            "weed_context": label["weed_context"],
            "image_sha256": label["image_sha256"],
            "reviewers": label["reviewers"],
            "taxonomy_authority": label["taxonomy_authority"],
            "group_ids": label["group_ids"],
            "provider_provenance": {
                "provider": run["provider"], "model_version": run["model_version"],
                "captured_at": run["captured_at"], "response_status": run["response_status"],
            },
        })
    counts = {split: sum(row["split"] == split for row in records) for split in sorted(SPLITS)}
    return {
        "schema_version": "gaia.plant-reference-preparation.v1",
        "records": records,
        "summary": {
            "sample_count": len(records), "split_counts": counts,
            "review_statuses": sorted({row["ground_truth_status"] for row in records}),
            "provider_runs_joined": len(runs_by_id),
            "group_split_leakage": False,
            "reviewer_authentication": "not_performed",
            "taxonomy_truth": "declared_by_reviewers_not_independently_verified_by_this_pipeline",
            "dataset_acceptance": "not_performed",
        },
    }
