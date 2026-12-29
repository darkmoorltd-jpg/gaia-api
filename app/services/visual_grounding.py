"""Strict spatial-grounding contract for detector-produced GAIA frame annotations.

This module validates geometry from a dedicated detector/segmenter. It does not
run a model, diagnose a condition, or claim that objects are tracked over time.
"""
import math
import re
from typing import Any

MAX_DIMENSION = 16384
MAX_DETECTIONS = 100
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")


class VisualGroundingError(ValueError):
    """A detector annotation is malformed or cannot be grounded safely."""


def _number(value: Any, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise VisualGroundingError(f"{field} must be a finite number")
    result = float(value)
    if not math.isfinite(result):
        raise VisualGroundingError(f"{field} must be a finite number")
    return result


def validate_visual_grounding(payload: dict) -> dict:
    """Validate and normalize detector geometry against the exact source frame."""
    if not isinstance(payload, dict) or payload.get("schema_version") != "gaia.visual-grounding.v1":
        raise VisualGroundingError("Unsupported visual grounding schema")

    width = payload.get("image_width")
    height = payload.get("image_height")
    if (isinstance(width, bool) or not isinstance(width, int) or
            isinstance(height, bool) or not isinstance(height, int) or
            not 1 <= width <= MAX_DIMENSION or not 1 <= height <= MAX_DIMENSION):
        raise VisualGroundingError("Image dimensions are invalid")

    digest = payload.get("source_image_sha256")
    if not isinstance(digest, str) or not SHA256_RE.fullmatch(digest):
        raise VisualGroundingError("Source image SHA-256 is required")

    frame_index = payload.get("frame_index")
    timestamp_ms = payload.get("timestamp_ms")
    if isinstance(frame_index, bool) or not isinstance(frame_index, int) or frame_index < 0:
        raise VisualGroundingError("Frame index is invalid")
    if timestamp_ms is not None and (
        isinstance(timestamp_ms, bool) or not isinstance(timestamp_ms, int) or timestamp_ms < 0
    ):
        raise VisualGroundingError("Frame timestamp is invalid")

    coordinate_space = payload.get("coordinate_space")
    if coordinate_space not in {"pixel_xyxy", "normalized_xyxy"}:
        raise VisualGroundingError("Unsupported coordinate space")

    detections = payload.get("detections")
    if not isinstance(detections, list) or len(detections) > MAX_DETECTIONS:
        raise VisualGroundingError("Detections must be a list of at most 100 items")

    normalized = []
    seen_ids = set()
    for index, item in enumerate(detections):
        if not isinstance(item, dict):
            raise VisualGroundingError(f"Detection {index} must be an object")
        detection_id = item.get("detection_id")
        label = item.get("label")
        if not isinstance(detection_id, str) or not detection_id.strip() or len(detection_id) > 80:
            raise VisualGroundingError(f"Detection {index} ID is invalid")
        if detection_id in seen_ids:
            raise VisualGroundingError("Detection IDs must be unique within a frame")
        seen_ids.add(detection_id)
        if not isinstance(label, str) or not label.strip() or len(label) > 100:
            raise VisualGroundingError(f"Detection {index} label is invalid")

        box = item.get("bbox")
        if not isinstance(box, list) or len(box) != 4:
            raise VisualGroundingError(f"Detection {index} bounding box must contain x1,y1,x2,y2")
        x1, y1, x2, y2 = [_number(v, f"Detection {index} bbox") for v in box]
        if coordinate_space == "pixel_xyxy":
            x1, x2 = x1 / width, x2 / width
            y1, y2 = y1 / height, y2 / height
        if not (0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1):
            raise VisualGroundingError(f"Detection {index} bounding box is outside the source frame")

        confidence = _number(item.get("confidence"), f"Detection {index} confidence")
        if not 0 <= confidence <= 1:
            raise VisualGroundingError(f"Detection {index} confidence must be between 0 and 1")

        polygon = item.get("polygon")
        normalized_polygon = None
        if polygon is not None:
            if not isinstance(polygon, list) or not 3 <= len(polygon) <= 500:
                raise VisualGroundingError(f"Detection {index} polygon must contain 3–500 points")
            normalized_polygon = []
            for point in polygon:
                if not isinstance(point, list) or len(point) != 2:
                    raise VisualGroundingError(f"Detection {index} polygon point is invalid")
                px, py = [_number(v, f"Detection {index} polygon") for v in point]
                if coordinate_space == "pixel_xyxy":
                    px, py = px / width, py / height
                if not (0 <= px <= 1 and 0 <= py <= 1):
                    raise VisualGroundingError(f"Detection {index} polygon is outside the source frame")
                normalized_polygon.append([round(px, 8), round(py, 8)])

        normalized.append({
            "detection_id": detection_id,
            "label": label.strip(),
            "bbox_normalized_xyxy": [round(x1, 8), round(y1, 8), round(x2, 8), round(y2, 8)],
            "polygon_normalized_xy": normalized_polygon,
            "confidence": confidence,
            "confidence_semantics": "detector_score_only_not_diagnostic_probability",
            "track_id": None,
            "tracking_status": "not_established",
        })

    return {
        "schema_version": "gaia.visual-grounding.v1",
        "source_image_sha256": digest,
        "frame": {
            "frame_index": frame_index,
            "timestamp_ms": timestamp_ms,
            "image_width": width,
            "image_height": height,
        },
        "detections": normalized,
        "limitations": [
            "Annotations are detector outputs, not disease or pest diagnoses.",
            "Detector confidence is not diagnostic probability or severity.",
            "Object identity across frames and temporal tracking are not established.",
            "Bounding boxes and polygons are normalized to this exact source frame.",
            "A non-detection does not establish absence.",
        ],
    }
