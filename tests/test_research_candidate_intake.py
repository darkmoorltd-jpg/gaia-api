import pytest

from app.services.research_candidate_intake import (
    ResearchIntakeError,
    validate_ai_preannotation,
    validate_research_candidate,
)


def dataset_candidate():
    return {
        "schema_version": "gaia.research-candidate.v1",
        "candidate_id": "dataset-example",
        "kind": "dataset",
        "name": "Example field dataset",
        "version_or_release": "v1",
        "source_url": "https://example.org/dataset",
        "discovery": {"source": "deepseek", "discovered_at": "2026-12-29T00:00:00Z"},
        "license": {
            "declared_license": "CC BY 4.0",
            "evidence_url": "https://example.org/license",
            "review_status": "unreviewed",
        },
    }


def test_discovered_dataset_is_never_accepted_by_intake():
    result = validate_research_candidate(dataset_candidate())
    assert result["acceptance_status"] == "not_accepted"
    assert result["validation_status"] == "intake_metadata_valid_only"


def test_model_download_requires_sha256():
    candidate = dataset_candidate()
    candidate.update({
        "kind": "model",
        "artifact_format": "onnx",
        "state": "artifact_downloaded",
    })
    with pytest.raises(ResearchIntakeError, match="SHA-256"):
        validate_research_candidate(candidate)


def test_model_hash_is_recorded_but_not_claimed_recomputed():
    candidate = dataset_candidate()
    candidate.update({
        "kind": "model",
        "artifact_format": "onnx",
        "state": "artifact_downloaded",
        "artifact_sha256": "a" * 64,
    })
    result = validate_research_candidate(candidate)
    assert result["artifact_fingerprint_status"] == "sha256_recorded_not_independently_recomputed"
    assert result["admission_status"] == "not_admitted"


def test_ai_cannot_mark_itself_as_expert_verified():
    annotation = {
        "schema_version": "gaia.ai-preannotation.v1",
        "provider": "deepseek",
        "provider_model": "deepseek-flash",
        "source_image_sha256": "b" * 64,
        "review_status": "pending_expert_review",
        "label_status": "expert_verified",
        "proposals": [],
    }
    with pytest.raises(ResearchIntakeError, match="self-certify"):
        validate_ai_preannotation(annotation)


def test_preannotation_must_remain_pending_expert_review():
    annotation = {
        "schema_version": "gaia.ai-preannotation.v1",
        "provider": "deepseek",
        "provider_model": "deepseek-flash",
        "source_image_sha256": "b" * 64,
        "review_status": "pending_expert_review",
        "label_status": "provisional",
        "proposals": [{"class_name": "leaf", "bbox_normalized_xyxy": [0.1, 0.2, 0.8, 0.9]}],
    }
    result = validate_ai_preannotation(annotation)
    assert result["proposal_count"] == 1
    assert result["ground_truth"] is False


def test_invalid_preannotation_geometry_is_rejected():
    annotation = {
        "schema_version": "gaia.ai-preannotation.v1",
        "provider": "deepseek",
        "provider_model": "deepseek-flash",
        "source_image_sha256": "b" * 64,
        "review_status": "pending_expert_review",
        "label_status": "provisional",
        "proposals": [{"class_name": "leaf", "bbox_normalized_xyxy": [0.8, 0.2, 0.1, 0.9]}],
    }
    with pytest.raises(ResearchIntakeError, match="geometry"):
        validate_ai_preannotation(annotation)


def test_intake_cannot_mark_dataset_accepted():
    candidate = dataset_candidate()
    candidate["acceptance_status"] = "accepted"
    with pytest.raises(ResearchIntakeError, match="cannot accept"):
        validate_research_candidate(candidate)
