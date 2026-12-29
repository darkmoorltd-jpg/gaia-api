"""Governed intake for AI-assisted agricultural dataset and model discovery.

DeepSeek or another research assistant may propose candidates and draft labels.
This module records provenance but never accepts a dataset, certifies a label,
or admits a detector. Those decisions remain independent human/engineering gates.
"""
from __future__ import annotations

import re
from typing import Any

SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
CANDIDATE_KINDS = {"dataset", "model"}
DISCOVERY_SOURCES = {"deepseek", "human", "other"}
CANDIDATE_STATES = {"discovered", "artifact_downloaded", "under_review", "rejected"}
AI_LABEL_REVIEW_STATES = {"pending_expert_review", "rejected", "adjudicated"}


class ResearchIntakeError(ValueError):
    """A research candidate or pre-annotation violates the intake contract."""


def validate_research_candidate(candidate: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(candidate, dict) or candidate.get("schema_version") != "gaia.research-candidate.v1":
        raise ResearchIntakeError("Unsupported research candidate schema")
    kind = candidate.get("kind")
    if kind not in CANDIDATE_KINDS:
        raise ResearchIntakeError("Candidate kind must be dataset or model")
    for field in ("candidate_id", "name", "version_or_release", "source_url"):
        value = candidate.get(field)
        if not isinstance(value, str) or not value.strip() or len(value) > 2000:
            raise ResearchIntakeError(f"{field} is required")
    if not candidate["source_url"].startswith(("https://", "http://")):
        raise ResearchIntakeError("source_url must be an explicit HTTP(S) source")
    source = candidate.get("discovery")
    if not isinstance(source, dict) or source.get("source") not in DISCOVERY_SOURCES:
        raise ResearchIntakeError("Discovery source provenance is required")
    if not isinstance(source.get("discovered_at"), str) or not source["discovered_at"].strip():
        raise ResearchIntakeError("discovery.discovered_at is required")
    state = candidate.get("state", "discovered")
    if state not in CANDIDATE_STATES:
        raise ResearchIntakeError("Unsupported candidate state")
    license_info = candidate.get("license")
    if not isinstance(license_info, dict):
        raise ResearchIntakeError("License evidence record is required")
    for field in ("declared_license", "evidence_url", "review_status"):
        value = license_info.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ResearchIntakeError(f"license.{field} is required")
    if license_info["review_status"] not in {"unreviewed", "reviewed_eligible", "reviewed_ineligible", "unclear"}:
        raise ResearchIntakeError("Unsupported license review status")
    if license_info["review_status"] == "reviewed_eligible" and not (
        isinstance(license_info.get("reviewer"), str) and license_info["reviewer"].strip()
        and isinstance(license_info.get("reviewed_at"), str) and license_info["reviewed_at"].strip()
    ):
        raise ResearchIntakeError("Eligibility requires a named reviewer and review timestamp")
    if kind == "model":
        digest = candidate.get("artifact_sha256")
        if state == "artifact_downloaded":
            if not isinstance(digest, str) or not SHA256_RE.fullmatch(digest):
                raise ResearchIntakeError("Downloaded model artifacts require lowercase SHA-256")
        elif digest is not None and (not isinstance(digest, str) or not SHA256_RE.fullmatch(digest)):
            raise ResearchIntakeError("artifact_sha256 must be a lowercase SHA-256 when present")
        if not isinstance(candidate.get("artifact_format"), str) or not candidate["artifact_format"].strip():
            raise ResearchIntakeError("Model artifact_format is required")
    if candidate.get("admission_status") not in (None, "not_admitted"):
        raise ResearchIntakeError("Research intake cannot admit or certify a model")
    if candidate.get("acceptance_status") not in (None, "not_accepted"):
        raise ResearchIntakeError("Research intake cannot accept a dataset")
    return {
        "schema_version": "gaia.research-candidate-validation.v1",
        "candidate_id": candidate["candidate_id"],
        "kind": kind,
        "state": state,
        "discovery_source": source["source"],
        "license_review_status": license_info["review_status"],
        "artifact_fingerprint_status": (
            "sha256_recorded_not_independently_recomputed"
            if kind == "model" and candidate.get("artifact_sha256")
            else "pending_download_and_hash" if kind == "model" else "not_applicable"
        ),
        "acceptance_status": "not_accepted",
        "admission_status": "not_admitted",
        "validation_status": "intake_metadata_valid_only",
    }


def validate_ai_preannotation(annotation: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(annotation, dict) or annotation.get("schema_version") != "gaia.ai-preannotation.v1":
        raise ResearchIntakeError("Unsupported AI pre-annotation schema")
    if annotation.get("provider") not in {"deepseek", "other_ai"}:
        raise ResearchIntakeError("AI provider provenance is required")
    if not isinstance(annotation.get("provider_model"), str) or not annotation["provider_model"].strip():
        raise ResearchIntakeError("provider_model is required")
    if not isinstance(annotation.get("source_image_sha256"), str) or not SHA256_RE.fullmatch(annotation["source_image_sha256"]):
        raise ResearchIntakeError("Exact source image SHA-256 is required")
    if annotation.get("review_status") != "pending_expert_review":
        raise ResearchIntakeError("AI pre-annotations must remain pending expert review")
    if annotation.get("label_status") == "expert_verified" or annotation.get("ground_truth") is True:
        raise ResearchIntakeError("AI output cannot self-certify ground truth or expert verification")
    boxes = annotation.get("proposals")
    if not isinstance(boxes, list):
        raise ResearchIntakeError("proposals must be a list")
    for index, proposal in enumerate(boxes):
        if not isinstance(proposal, dict) or not isinstance(proposal.get("class_name"), str):
            raise ResearchIntakeError(f"Proposal {index} requires a class_name")
        box = proposal.get("bbox_normalized_xyxy")
        if not isinstance(box, list) or len(box) != 4:
            raise ResearchIntakeError(f"Proposal {index} requires normalized xyxy geometry")
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in box):
            raise ResearchIntakeError(f"Proposal {index} coordinates must be numeric")
        x1, y1, x2, y2 = map(float, box)
        if not (0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1):
            raise ResearchIntakeError(f"Proposal {index} geometry is invalid")
    return {
        "schema_version": "gaia.ai-preannotation-validation.v1",
        "provider": annotation["provider"],
        "provider_model": annotation["provider_model"],
        "proposal_count": len(boxes),
        "review_status": "pending_expert_review",
        "ground_truth": False,
        "validation_status": "preannotation_metadata_valid_only",
    }
