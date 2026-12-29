"""Governed dataset manifest validation for GAIA agricultural detector evaluation.

This validates dataset metadata and split hygiene. It does not establish that
labels are scientifically correct or that a dataset is representative.
"""
from __future__ import annotations

import re
from typing import Any

SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
SPLITS = {"train", "validation", "test"}
ALLOWED_ANNOTATION_TYPES = {"bounding_box", "polygon", "image_label"}
ALLOWED_LABEL_STATUS = {"expert_verified", "annotator_reviewed", "provisional"}


class AgriculturalDatasetManifestError(ValueError):
    """Dataset manifest violates the minimum governance or evaluation contract."""


def validate_agricultural_dataset_manifest(manifest: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(manifest, dict) or manifest.get("schema_version") != "gaia.agri-dataset.v1":
        raise AgriculturalDatasetManifestError("Unsupported dataset manifest schema")
    dataset_id = manifest.get("dataset_id")
    version = manifest.get("version")
    if not isinstance(dataset_id, str) or not dataset_id.strip() or len(dataset_id) > 120:
        raise AgriculturalDatasetManifestError("dataset_id is required")
    if not isinstance(version, str) or not version.strip() or len(version) > 80:
        raise AgriculturalDatasetManifestError("version is required")

    provenance = manifest.get("provenance")
    if not isinstance(provenance, dict):
        raise AgriculturalDatasetManifestError("Dataset provenance is required")
    for field in ("source_description", "license", "collection_method"):
        value = provenance.get(field)
        if not isinstance(value, str) or not value.strip() or len(value) > 2000:
            raise AgriculturalDatasetManifestError(f"provenance.{field} is required")
    if provenance["license"].strip().lower() in {"unknown", "n/a", "none", "unspecified"}:
        raise AgriculturalDatasetManifestError("Dataset license must be explicit and reviewed")

    classes = manifest.get("classes")
    if not isinstance(classes, list) or not classes:
        raise AgriculturalDatasetManifestError("At least one declared class is required")
    class_ids: set[int] = set()
    class_names: set[str] = set()
    for item in classes:
        if not isinstance(item, dict):
            raise AgriculturalDatasetManifestError("Each class declaration must be an object")
        class_id, name = item.get("class_id"), item.get("name")
        if isinstance(class_id, bool) or not isinstance(class_id, int) or class_id < 0:
            raise AgriculturalDatasetManifestError("Class IDs must be non-negative integers")
        if not isinstance(name, str) or not name.strip():
            raise AgriculturalDatasetManifestError("Class names are required")
        if class_id in class_ids or name in class_names:
            raise AgriculturalDatasetManifestError("Class IDs and names must be unique")
        class_ids.add(class_id)
        class_names.add(name)

    samples = manifest.get("samples")
    if not isinstance(samples, list) or not samples:
        raise AgriculturalDatasetManifestError("Dataset samples are required")
    sample_ids: set[str] = set()
    digest_splits: dict[str, str] = {}
    split_counts = {split: 0 for split in SPLITS}
    annotation_counts = 0
    for index, sample in enumerate(samples):
        if not isinstance(sample, dict):
            raise AgriculturalDatasetManifestError(f"Sample {index} must be an object")
        sample_id = sample.get("sample_id")
        if not isinstance(sample_id, str) or not sample_id.strip() or sample_id in sample_ids:
            raise AgriculturalDatasetManifestError("Sample IDs must be present and unique")
        sample_ids.add(sample_id)

        split = sample.get("split")
        if split not in SPLITS:
            raise AgriculturalDatasetManifestError(f"Sample {sample_id} has an invalid split")
        split_counts[split] += 1

        digest = sample.get("image_sha256")
        if not isinstance(digest, str) or not SHA256_RE.fullmatch(digest):
            raise AgriculturalDatasetManifestError(f"Sample {sample_id} requires a lowercase image SHA-256")
        previous_split = digest_splits.get(digest)
        if previous_split is not None and previous_split != split:
            raise AgriculturalDatasetManifestError("Identical image bytes cannot cross dataset splits")
        digest_splits[digest] = split

        capture = sample.get("capture_context")
        if not isinstance(capture, dict):
            raise AgriculturalDatasetManifestError(f"Sample {sample_id} requires capture context")
        for field in ("country", "capture_device_or_source", "capture_date"):
            value = capture.get(field)
            if not isinstance(value, str) or not value.strip():
                raise AgriculturalDatasetManifestError(f"Sample {sample_id} requires capture_context.{field}")

        label_status = sample.get("label_status")
        if label_status not in ALLOWED_LABEL_STATUS:
            raise AgriculturalDatasetManifestError(f"Sample {sample_id} has an invalid label status")
        labeler = sample.get("labeler")
        if not isinstance(labeler, dict) or not isinstance(labeler.get("role"), str) or not labeler["role"].strip():
            raise AgriculturalDatasetManifestError(f"Sample {sample_id} requires labeler role")
        if label_status == "expert_verified" and not (
            isinstance(labeler.get("qualification"), str) and labeler["qualification"].strip()
        ):
            raise AgriculturalDatasetManifestError("Expert-verified labels require a declared qualification")

        annotations = sample.get("annotations")
        if not isinstance(annotations, list):
            raise AgriculturalDatasetManifestError(f"Sample {sample_id} annotations must be a list")
        for annotation in annotations:
            if not isinstance(annotation, dict) or annotation.get("type") not in ALLOWED_ANNOTATION_TYPES:
                raise AgriculturalDatasetManifestError(f"Sample {sample_id} contains an unsupported annotation")
            if annotation.get("class_id") not in class_ids:
                raise AgriculturalDatasetManifestError(f"Sample {sample_id} references an undeclared class")
            if annotation["type"] == "bounding_box":
                box = annotation.get("bbox_normalized_xyxy")
                if not isinstance(box, list) or len(box) != 4:
                    raise AgriculturalDatasetManifestError("Bounding-box annotations require four normalized coordinates")
                if any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in box):
                    raise AgriculturalDatasetManifestError("Bounding-box coordinates must be numeric")
                x1, y1, x2, y2 = [float(v) for v in box]
                if not (0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1):
                    raise AgriculturalDatasetManifestError("Bounding-box coordinates must be ordered within [0, 1]")
            annotation_counts += 1

    if split_counts["train"] == 0 or split_counts["validation"] == 0 or split_counts["test"] == 0:
        raise AgriculturalDatasetManifestError("Train, validation, and test splits must all be non-empty")

    return {
        "schema_version": "gaia.agri-dataset-validation.v1",
        "dataset_id": dataset_id.strip(),
        "version": version.strip(),
        "sample_count": len(samples),
        "split_counts": split_counts,
        "class_count": len(classes),
        "annotation_count": annotation_counts,
        "unique_image_digest_count": len(digest_splits),
        "split_integrity": "no_identical_image_bytes_across_splits",
        "label_quality": "declared_not_independently_verified",
        "representativeness": "not_established",
        "validation_status": "manifest_valid_only",
    }
