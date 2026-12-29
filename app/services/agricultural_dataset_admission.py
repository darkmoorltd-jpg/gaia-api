"""Annotation validation, perceptual duplicate intelligence and dataset admission.

This gate validates annotation structure and produces reviewable duplicate candidates.
It never treats automated checks or AI-generated labels as expert ground truth.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from PIL import Image, UnidentifiedImageError

SCHEMA = "gaia.dataset-admission-input.v1"
REPORT_SCHEMA = "gaia.dataset-admission-report.v1"
SUPPORTED_FORMATS = {"coco", "yolo"}
MAX_ANNOTATIONS = 2_000_000


class DatasetAdmissionError(ValueError):
    """Annotation or admission input violates the dataset contract."""


def _integer(value: Any, field: str, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise DatasetAdmissionError(f"{field} must be an integer >= {minimum}")
    return value


def _number(value: Any, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise DatasetAdmissionError(f"{field} must be numeric")
    result = float(value)
    if not (result == result and abs(result) != float("inf")):
        raise DatasetAdmissionError(f"{field} must be finite")
    return result


def _box_xywh(box: Any, width: int, height: int, field: str) -> list[float]:
    if not isinstance(box, list) or len(box) != 4:
        raise DatasetAdmissionError(f"{field} must contain [x, y, width, height]")
    x, y, w, h = [_number(v, field) for v in box]
    if w <= 0 or h <= 0 or x < 0 or y < 0 or x + w > width or y + h > height:
        raise DatasetAdmissionError(f"{field} is outside image bounds or has non-positive area")
    return [x / width, y / height, (x + w) / width, (y + h) / height]


def _polygon(points: Any, width: int, height: int, field: str) -> list[list[float]]:
    if not isinstance(points, list) or len(points) < 6 or len(points) % 2:
        raise DatasetAdmissionError(f"{field} must contain at least three XY points")
    coords = [_number(v, field) for v in points]
    pairs = [[coords[i] / width, coords[i + 1] / height] for i in range(0, len(coords), 2)]
    if any(x < 0 or x > 1 or y < 0 or y > 1 for x, y in pairs):
        raise DatasetAdmissionError(f"{field} has points outside image bounds")
    # Reject degenerate polygons using the shoelace area.
    area = abs(sum(pairs[i][0] * pairs[(i + 1) % len(pairs)][1] -
                   pairs[(i + 1) % len(pairs)][0] * pairs[i][1]
                   for i in range(len(pairs))) / 2)
    if area <= 1e-12:
        raise DatasetAdmissionError(f"{field} polygon area must be positive")
    return pairs


def parse_coco_annotations(payload: dict[str, Any], taxonomy: dict[int, str]) -> dict[str, Any]:
    """Validate COCO images/categories/annotations and normalize geometry."""
    if not isinstance(payload, dict):
        raise DatasetAdmissionError("COCO payload must be an object")
    images, categories, annotations = payload.get("images"), payload.get("categories"), payload.get("annotations")
    if not all(isinstance(x, list) for x in (images, categories, annotations)):
        raise DatasetAdmissionError("COCO requires images, categories and annotations arrays")
    if len(annotations) > MAX_ANNOTATIONS:
        raise DatasetAdmissionError("COCO annotation count exceeds safety limit")
    image_map: dict[int, tuple[int, int]] = {}
    for image in images:
        if not isinstance(image, dict):
            raise DatasetAdmissionError("COCO image entry must be an object")
        image_id = _integer(image.get("id"), "image.id")
        width, height = _integer(image.get("width"), "image.width", 1), _integer(image.get("height"), "image.height", 1)
        if image_id in image_map:
            raise DatasetAdmissionError("COCO image IDs must be unique")
        image_map[image_id] = (width, height)
    category_ids = set()
    for category in categories:
        cid = _integer(category.get("id"), "category.id")
        if cid in category_ids or cid not in taxonomy:
            raise DatasetAdmissionError("COCO category IDs must be unique and mapped to canonical taxonomy")
        category_ids.add(cid)
    if not category_ids:
        raise DatasetAdmissionError("COCO categories are required")
    seen = set()
    normalized = []
    for ann in annotations:
        if not isinstance(ann, dict):
            raise DatasetAdmissionError("COCO annotation entry must be an object")
        aid = _integer(ann.get("id"), "annotation.id")
        if aid in seen:
            raise DatasetAdmissionError("COCO annotation IDs must be unique")
        seen.add(aid)
        image_id = _integer(ann.get("image_id"), "annotation.image_id")
        cid = _integer(ann.get("category_id"), "annotation.category_id")
        if image_id not in image_map or cid not in category_ids:
            raise DatasetAdmissionError("COCO annotation references unknown image/category")
        width, height = image_map[image_id]
        item = {"annotation_id": aid, "image_id": image_id, "class_id": cid,
                "canonical_class": taxonomy[cid], "bbox_normalized_xyxy": _box_xywh(
                    ann.get("bbox"), width, height, "annotation.bbox")}
        segmentation = ann.get("segmentation")
        if segmentation is not None:
            if not isinstance(segmentation, list) or not segmentation:
                raise DatasetAdmissionError("COCO segmentation must be a non-empty polygon list")
            item["polygons_normalized"] = [
                _polygon(poly, width, height, "annotation.segmentation") for poly in segmentation
            ]
        normalized.append(item)
    return {"format": "coco", "image_count": len(images), "annotation_count": len(normalized),
            "class_count": len(category_ids), "annotations": normalized}


def parse_yolo_annotations(text: str, image_width: int, image_height: int,
                           taxonomy: dict[int, str]) -> dict[str, Any]:
    """Validate YOLO detection rows: class x_center y_center width height, normalized."""
    width = _integer(image_width, "image_width", 1)
    height = _integer(image_height, "image_height", 1)
    if not isinstance(text, str):
        raise DatasetAdmissionError("YOLO annotation content must be text")
    normalized = []
    for line_no, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        parts = line.split()
        if len(parts) != 5:
            raise DatasetAdmissionError(f"YOLO line {line_no} must have five fields")
        try:
            raw_class = float(parts[0])
            if not raw_class.is_integer():
                raise ValueError()
            cid = int(raw_class)
            xc, yc, bw, bh = [float(v) for v in parts[1:]]
        except ValueError as exc:
            raise DatasetAdmissionError(f"YOLO line {line_no} contains invalid numeric values") from exc
        if cid not in taxonomy:
            raise DatasetAdmissionError(f"YOLO line {line_no} class is not mapped to canonical taxonomy")
        if not all(v == v and abs(v) != float("inf") for v in (xc, yc, bw, bh)):
            raise DatasetAdmissionError(f"YOLO line {line_no} values must be finite")
        if bw <= 0 or bh <= 0 or xc - bw / 2 < 0 or yc - bh / 2 < 0 or xc + bw / 2 > 1 or yc + bh / 2 > 1:
            raise DatasetAdmissionError(f"YOLO line {line_no} box is invalid or outside normalized bounds")
        normalized.append({"class_id": cid, "canonical_class": taxonomy[cid],
                           "bbox_normalized_xyxy": [xc - bw/2, yc - bh/2, xc + bw/2, yc + bh/2]})
    return {"format": "yolo", "annotation_count": len(normalized),
            "class_count": len({x["class_id"] for x in normalized}), "annotations": normalized}


def difference_hash(path: str | Path) -> str:
    """Return a 64-bit horizontal difference hash for a decoded image."""
    try:
        with Image.open(path) as image:
            image = image.convert("L").resize((9, 8))
            pixels = list(image.getdata())
    except (UnidentifiedImageError, OSError) as exc:
        raise DatasetAdmissionError("Cannot compute perceptual hash for undecodable image") from exc
    bits = []
    for row in range(8):
        for col in range(8):
            bits.append("1" if pixels[row * 9 + col] > pixels[row * 9 + col + 1] else "0")
    return f"{int(''.join(bits), 2):016x}"


def hamming_distance(left: str, right: str) -> int:
    try:
        if not isinstance(left, str) or not isinstance(right, str) or len(left) != 16 or len(right) != 16:
            raise ValueError()
        return (int(left, 16) ^ int(right, 16)).bit_count()
    except (TypeError, ValueError) as exc:
        raise DatasetAdmissionError("Perceptual hashes must be 16-character hexadecimal strings") from exc


def find_near_duplicate_candidates(records: list[dict[str, Any]], threshold: int = 4) -> list[dict[str, Any]]:
    """Return review candidates only; dHash similarity is not proof of duplication."""
    threshold = _integer(threshold, "threshold")
    if threshold > 16:
        raise DatasetAdmissionError("threshold must be <= 16")
    if not isinstance(records, list):
        raise DatasetAdmissionError("records must be a list")
    output = []
    for i, left in enumerate(records):
        for right in records[i + 1:]:
            if left.get("sha256") == right.get("sha256"):
                continue  # exact duplicates are handled by V3.4.3
            distance = hamming_distance(left.get("dhash", ""), right.get("dhash", ""))
            if distance <= threshold:
                output.append({"sample_a": left.get("sample_id"), "sample_b": right.get("sample_id"),
                               "hamming_distance": distance, "review_status": "pending_human_adjudication",
                               "is_duplicate": None})
    return output


def build_dataset_admission_report(
    dataset_id: str,
    annotation_results: list[dict[str, Any]],
    duplicate_candidates: list[dict[str, Any]],
    rights_review: dict[str, Any],
    expert_review: dict[str, Any],
    split_review: dict[str, Any],
) -> dict[str, Any]:
    """Apply fail-closed admission gates; never auto-accept from machine checks."""
    if not isinstance(dataset_id, str) or not dataset_id.strip():
        raise DatasetAdmissionError("dataset_id is required")
    if not all(isinstance(x, dict) for x in (rights_review, expert_review, split_review)):
        raise DatasetAdmissionError("rights, expert and split reviews must be objects")
    if not isinstance(annotation_results, list) or not isinstance(duplicate_candidates, list):
        raise DatasetAdmissionError("annotation_results and duplicate_candidates must be lists")
    rights_ok = rights_review.get("status") == "approved_for_intended_use" and bool(rights_review.get("reviewer"))
    expert_ok = expert_review.get("status") == "approved" and bool(expert_review.get("reviewer")) and bool(expert_review.get("qualification"))
    split_ok = split_review.get("status") == "approved" and bool(split_review.get("reviewer"))
    annotations_ok = bool(annotation_results) and all(x.get("status") == "valid" for x in annotation_results)
    duplicates_resolved = all(x.get("review_status") == "adjudicated" and x.get("is_duplicate") in (True, False)
                              for x in duplicate_candidates)
    gates = {
        "rights_approved_for_intended_use": rights_ok,
        "annotation_structure_valid": annotations_ok,
        "expert_label_review_approved": expert_ok,
        "near_duplicate_candidates_adjudicated": duplicates_resolved,
        "group_safe_split_review_approved": split_ok,
    }
    accepted = all(gates.values())
    return {
        "schema_version": REPORT_SCHEMA,
        "dataset_id": dataset_id,
        "decision": "accepted_for_declared_evaluation_scope" if accepted else "blocked_pending_gates",
        "gates": gates,
        "annotation_results": annotation_results,
        "near_duplicate_candidates": duplicate_candidates,
        "reviews": {"rights": rights_review, "expert": expert_review, "split": split_review},
        "limitations": [
            "Structural annotation validity does not establish that labels match the image.",
            "Perceptual hash matches are candidates for human review, not proof of duplicate content.",
            "Admission is limited to the exact declared evaluation scope and does not establish geographic representativeness.",
            "Model training or commercial redistribution may require a separate rights decision.",
        ],
    }
