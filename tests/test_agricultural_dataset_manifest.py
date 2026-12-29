import pytest

from app.services.agricultural_dataset_manifest import (
    AgriculturalDatasetManifestError,
    validate_agricultural_dataset_manifest,
)


def sample(sample_id, split, digest):
    return {
        "sample_id": sample_id,
        "split": split,
        "image_sha256": digest,
        "capture_context": {
            "country": "Nigeria",
            "capture_device_or_source": "field smartphone",
            "capture_date": "2026-10-12",
        },
        "label_status": "expert_verified",
        "labeler": {"role": "plant pathologist", "qualification": "PhD Plant Pathology"},
        "annotations": [
            {"type": "bounding_box", "class_id": 0, "bbox_normalized_xyxy": [0.1, 0.2, 0.5, 0.8]}
        ],
    }


def manifest():
    return {
        "schema_version": "gaia.agri-dataset.v1",
        "dataset_id": "nigeria-maize-field-v1",
        "version": "1.0.0",
        "provenance": {
            "source_description": "Consented field images collected by a documented study protocol",
            "license": "Darkmoor research dataset license; contributor permissions recorded",
            "collection_method": "Field capture with crop, region and growth-stage metadata",
        },
        "classes": [{"class_id": 0, "name": "leaf"}],
        "samples": [
            sample("train-1", "train", "a" * 64),
            sample("val-1", "validation", "b" * 64),
            sample("test-1", "test", "c" * 64),
        ],
    }


def test_validates_manifest_and_reports_limits():
    result = validate_agricultural_dataset_manifest(manifest())
    assert result["sample_count"] == 3
    assert result["split_integrity"] == "no_identical_image_bytes_across_splits"
    assert result["label_quality"] == "declared_not_independently_verified"
    assert result["representativeness"] == "not_established"


def test_rejects_missing_or_unknown_license():
    data = manifest()
    data["provenance"]["license"] = "unknown"
    with pytest.raises(AgriculturalDatasetManifestError, match="license"):
        validate_agricultural_dataset_manifest(data)


def test_rejects_identical_image_bytes_across_splits():
    data = manifest()
    data["samples"][2]["image_sha256"] = data["samples"][0]["image_sha256"]
    with pytest.raises(AgriculturalDatasetManifestError, match="cross dataset splits"):
        validate_agricultural_dataset_manifest(data)


def test_rejects_missing_split_and_duplicate_sample_id():
    data = manifest()
    data["samples"][2]["split"] = "holdout"
    with pytest.raises(AgriculturalDatasetManifestError, match="invalid split"):
        validate_agricultural_dataset_manifest(data)
    data = manifest()
    data["samples"][2]["sample_id"] = data["samples"][0]["sample_id"]
    with pytest.raises(AgriculturalDatasetManifestError, match="unique"):
        validate_agricultural_dataset_manifest(data)


def test_rejects_undeclared_class_and_invalid_box():
    data = manifest()
    data["samples"][0]["annotations"][0]["class_id"] = 99
    with pytest.raises(AgriculturalDatasetManifestError, match="undeclared"):
        validate_agricultural_dataset_manifest(data)
    data = manifest()
    data["samples"][0]["annotations"][0]["bbox_normalized_xyxy"] = [0.7, 0.2, 0.5, 0.8]
    with pytest.raises(AgriculturalDatasetManifestError, match="ordered"):
        validate_agricultural_dataset_manifest(data)


def test_expert_verified_label_requires_qualification():
    data = manifest()
    data["samples"][0]["labeler"].pop("qualification")
    with pytest.raises(AgriculturalDatasetManifestError, match="qualification"):
        validate_agricultural_dataset_manifest(data)


def test_requires_all_three_splits():
    data = manifest()
    data["samples"] = data["samples"][:2]
    with pytest.raises(AgriculturalDatasetManifestError, match="non-empty"):
        validate_agricultural_dataset_manifest(data)
