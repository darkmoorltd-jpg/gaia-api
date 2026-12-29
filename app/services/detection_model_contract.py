"""Fail-closed admission and output validation for GAIA visual detector artifacts.

This module does not load or execute a model. It verifies that an artifact and
its declared preprocessing/class contract are internally consistent before a
runtime adapter is allowed to use them.
"""
from __future__ import annotations

import hashlib
import re
from typing import Any

MAX_ARTIFACT_BYTES = 512 * 1024 * 1024
MAX_INPUT_DIMENSION = 2048
MAX_CLASSES = 256
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
SLUG_RE = re.compile(r"^[a-z][a-z0-9_]{1,63}$")

ALLOWED_TASKS = {"object_detection", "instance_segmentation"}
ALLOWED_FORMATS = {"onnx"}
ALLOWED_LAYOUTS = {"NCHW", "NHWC"}
ALLOWED_COLOR_SPACES = {"RGB", "BGR"}
ALLOWED_DOMAINS = {
    "crop", "plant_structure", "insect", "weed", "plant_surface",
    "soil_surface", "animal", "aquaculture", "farm_structure", "harvest",
}


class DetectionModelContractError(ValueError):
    """Model manifest, artifact, or inference output failed admission."""


def _require_int(value: Any, field: str, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        raise DetectionModelContractError(f"{field} must be an integer between {minimum} and {maximum}")
    return value


def admit_detection_model(manifest: dict, artifact: bytes) -> dict:
    """Validate manifest metadata and verify exact model artifact bytes."""
    if not isinstance(manifest, dict) or manifest.get("schema_version") != "gaia.detection-model.v1":
        raise DetectionModelContractError("Unsupported detector manifest schema")
    if not isinstance(artifact, bytes) or not artifact:
        raise DetectionModelContractError("Model artifact bytes are required")
    if len(artifact) > MAX_ARTIFACT_BYTES:
        raise DetectionModelContractError("Model artifact exceeds the 512 MiB admission limit")

    for field in ("model_id", "model_version"):
        value = manifest.get(field)
        if not isinstance(value, str) or not value.strip() or len(value) > 120:
            raise DetectionModelContractError(f"{field} is required")

    if manifest.get("format") not in ALLOWED_FORMATS:
        raise DetectionModelContractError("Only ONNX detector artifacts are currently admissible")
    if manifest.get("task") not in ALLOWED_TASKS:
        raise DetectionModelContractError("Unsupported detector task")

    declared_digest = manifest.get("artifact_sha256")
    if not isinstance(declared_digest, str) or not SHA256_RE.fullmatch(declared_digest):
        raise DetectionModelContractError("A lowercase SHA-256 artifact digest is required")
    actual_digest = hashlib.sha256(artifact).hexdigest()
    if actual_digest != declared_digest:
        raise DetectionModelContractError("Model artifact digest does not match its manifest")

    input_spec = manifest.get("input")
    if not isinstance(input_spec, dict):
        raise DetectionModelContractError("Input tensor specification is required")
    width = _require_int(input_spec.get("width"), "input.width", 1, MAX_INPUT_DIMENSION)
    height = _require_int(input_spec.get("height"), "input.height", 1, MAX_INPUT_DIMENSION)
    if input_spec.get("layout") not in ALLOWED_LAYOUTS:
        raise DetectionModelContractError("Unsupported input tensor layout")
    if input_spec.get("color_space") not in ALLOWED_COLOR_SPACES:
        raise DetectionModelContractError("Unsupported input color space")
    if input_spec.get("dtype") != "float32":
        raise DetectionModelContractError("Only float32 model inputs are currently supported")

    normalization = input_spec.get("normalization")
    if not isinstance(normalization, dict):
        raise DetectionModelContractError("Input normalization is required")
    mean, std = normalization.get("mean"), normalization.get("std")
    if (not isinstance(mean, list) or not isinstance(std, list) or
            len(mean) != 3 or len(std) != 3):
        raise DetectionModelContractError("Normalization mean and std must each contain three channels")
    for value in mean:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1:
            raise DetectionModelContractError("Normalization means must be finite values between 0 and 1")
    for value in std:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 < value <= 1:
            raise DetectionModelContractError("Normalization std values must be between 0 and 1")

    classes = manifest.get("classes")
    if not isinstance(classes, list) or not 1 <= len(classes) <= MAX_CLASSES:
        raise DetectionModelContractError("Manifest must declare between 1 and 256 classes")
    ids, names = set(), set()
    normalized_classes = []
    for item in classes:
        if not isinstance(item, dict):
            raise DetectionModelContractError("Each detector class must be an object")
        class_id = _require_int(item.get("class_id"), "class_id", 0, 65535)
        name = item.get("name")
        domain = item.get("domain")
        if not isinstance(name, str) or not SLUG_RE.fullmatch(name):
            raise DetectionModelContractError("Class names must be lowercase stable slugs")
        if domain not in ALLOWED_DOMAINS:
            raise DetectionModelContractError("Detector class domain is not supported")
        if class_id in ids or name in names:
            raise DetectionModelContractError("Detector class IDs and names must be unique")
        ids.add(class_id)
        names.add(name)
        normalized_classes.append({"class_id": class_id, "name": name, "domain": domain})

    return {
        "schema_version": "gaia.detection-model.v1",
        "model_id": manifest["model_id"].strip(),
        "model_version": manifest["model_version"].strip(),
        "format": "onnx",
        "task": manifest["task"],
        "artifact_sha256": actual_digest,
        "artifact_size_bytes": len(artifact),
        "input": {
            "width": width,
            "height": height,
            "layout": input_spec["layout"],
            "color_space": input_spec["color_space"],
            "dtype": "float32",
            "normalization": {
                "mean": [float(v) for v in mean],
                "std": [float(v) for v in std],
            },
        },
        "classes": normalized_classes,
        "diagnostic_scope": "visible_object_or_region_only",
        "admission_status": "manifest_and_artifact_verified_runtime_not_verified",
    }


def validate_detector_output(
    admitted_model: dict,
    *,
    source_image_sha256: str,
    image_width: int,
    image_height: int,
    frame_index: int,
    timestamp_ms: int | None,
    detections: list,
) -> dict:
    """Map model class IDs to stable labels and validate normalized boxes."""
    if not isinstance(admitted_model, dict) or admitted_model.get("admission_status") != "manifest_and_artifact_verified_runtime_not_verified":
        raise DetectionModelContractError("A verified admitted model manifest is required")
    if not isinstance(source_image_sha256, str) or not SHA256_RE.fullmatch(source_image_sha256):
        raise DetectionModelContractError("Source image SHA-256 is required")
    _require_int(image_width, "image_width", 1, 16384)
    _require_int(image_height, "image_height", 1, 16384)
    _require_int(frame_index, "frame_index", 0, 2**31 - 1)
    if timestamp_ms is not None:
        _require_int(timestamp_ms, "timestamp_ms", 0, 2**63 - 1)
    if not isinstance(detections, list) or len(detections) > 100:
        raise DetectionModelContractError("Detector output must contain at most 100 detections")

    class_map = {item["class_id"]: item for item in admitted_model["classes"]}
    grounded = []
    for index, item in enumerate(detections):
        if not isinstance(item, dict):
            raise DetectionModelContractError(f"Detection {index} must be an object")
        class_id = _require_int(item.get("class_id"), f"detection[{index}].class_id", 0, 65535)
        model_class = class_map.get(class_id)
        if model_class is None:
            raise DetectionModelContractError(f"Detection {index} references an undeclared class")
        box = item.get("bbox_normalized_xyxy")
        if not isinstance(box, list) or len(box) != 4:
            raise DetectionModelContractError(f"Detection {index} requires a normalized xyxy box")
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in box):
            raise DetectionModelContractError(f"Detection {index} box values must be numeric")
        x1, y1, x2, y2 = [float(v) for v in box]
        if not (0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1):
            raise DetectionModelContractError(f"Detection {index} box is outside the image")
        score = item.get("score")
        if isinstance(score, bool) or not isinstance(score, (int, float)) or not 0 <= score <= 1:
            raise DetectionModelContractError(f"Detection {index} score must be between 0 and 1")
        grounded.append({
            "detection_id": f"frame-{frame_index}-det-{index}",
            "label": model_class["name"],
            "domain": model_class["domain"],
            "bbox_normalized_xyxy": [round(v, 8) for v in (x1, y1, x2, y2)],
            "confidence": float(score),
            "confidence_semantics": "detector_score_only_not_diagnostic_probability",
            "track_id": None,
            "tracking_status": "not_established",
        })

    return {
        "schema_version": "gaia.detector-output.v1",
        "model": {
            "model_id": admitted_model["model_id"],
            "model_version": admitted_model["model_version"],
            "artifact_sha256": admitted_model["artifact_sha256"],
        },
        "source_image_sha256": source_image_sha256,
        "frame": {
            "frame_index": frame_index,
            "timestamp_ms": timestamp_ms,
            "image_width": image_width,
            "image_height": image_height,
        },
        "detections": grounded,
        "limitations": [
            "Detector labels describe visible objects or regions, not confirmed diagnoses.",
            "Detector scores are not diagnostic probabilities, severity, or prevalence.",
            "Cross-frame object identity and tracking are not established.",
            "A non-detection does not establish absence.",
        ],
    }
