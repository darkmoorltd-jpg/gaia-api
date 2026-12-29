#!/usr/bin/env python3
"""Reproducible COCO-style evaluation for GAIA agricultural detector predictions.

This evaluator deliberately consumes predictions from a separately pinned model
adapter. It does not pretend to execute arbitrary ONNX graphs or decode unknown
model output tensors. The adapter must emit the documented normalized JSON
contract, and its artifact digest must match the benchmark metadata.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

IOU_THRESHOLDS = [round(0.50 + i * 0.05, 2) for i in range(10)]


class BenchmarkError(ValueError):
    pass


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _number(value: Any, field: str, minimum: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise BenchmarkError(f"{field} must be a finite number")
    result = float(value)
    if minimum is not None and result < minimum:
        raise BenchmarkError(f"{field} must be >= {minimum}")
    return result


def _bbox_xyxy(box: Any, field: str) -> tuple[float, float, float, float]:
    if not isinstance(box, list) or len(box) != 4:
        raise BenchmarkError(f"{field} must be [x, y, width, height]")
    x, y, width, height = [_number(v, field) for v in box]
    if x < 0 or y < 0 or width <= 0 or height <= 0:
        raise BenchmarkError(f"{field} has invalid COCO xywh geometry")
    return x, y, x + width, y + height


def _iou(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    left, top = max(a[0], b[0]), max(a[1], b[1])
    right, bottom = min(a[2], b[2]), min(a[3], b[3])
    intersection = max(0.0, right - left) * max(0.0, bottom - top)
    area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    union = area_a + area_b - intersection
    return intersection / union if union > 0 else 0.0


def _validate_inputs(gt: dict, pred: dict) -> tuple[dict, dict, dict, list]:
    if not isinstance(gt, dict) or not isinstance(pred, dict):
        raise BenchmarkError("Ground truth and predictions must be JSON objects")
    info = gt.get("info", {})
    if not isinstance(info, dict) or info.get("split") != "test":
        raise BenchmarkError("Evaluation is fail-closed: ground-truth info.split must be 'test'")
    for field in ("dataset_id", "version", "license"):
        if not isinstance(info.get(field), str) or not info[field].strip():
            raise BenchmarkError(f"Ground-truth info.{field} is required")
    metadata = pred.get("metadata")
    if not isinstance(metadata, dict):
        raise BenchmarkError("Prediction metadata is required")
    for field in ("model_id", "model_version", "artifact_sha256", "adapter_id", "adapter_version"):
        if not isinstance(metadata.get(field), str) or not metadata[field].strip():
            raise BenchmarkError(f"Prediction metadata.{field} is required")
    digest = metadata["artifact_sha256"]
    if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        raise BenchmarkError("Prediction metadata.artifact_sha256 must be lowercase SHA-256")
    images = gt.get("images")
    categories = gt.get("categories")
    annotations = gt.get("annotations")
    detections = pred.get("predictions")
    if not all(isinstance(v, list) for v in (images, categories, annotations, detections)):
        raise BenchmarkError("COCO images, categories, annotations and predictions arrays are required")
    image_ids = {x.get("id") for x in images if isinstance(x, dict)}
    category_ids = {x.get("id") for x in categories if isinstance(x, dict)}
    if len(image_ids) != len(images) or None in image_ids:
        raise BenchmarkError("Image IDs must be present and unique")
    if len(category_ids) != len(categories) or None in category_ids:
        raise BenchmarkError("Category IDs must be present and unique")
    if not images or not categories:
        raise BenchmarkError("Test split must contain images and categories")
    for i, ann in enumerate(annotations):
        if not isinstance(ann, dict) or ann.get("image_id") not in image_ids or ann.get("category_id") not in category_ids:
            raise BenchmarkError(f"Ground-truth annotation {i} references an unknown image/category")
        _bbox_xyxy(ann.get("bbox"), f"annotations[{i}].bbox")
    for i, det in enumerate(detections):
        if not isinstance(det, dict) or det.get("image_id") not in image_ids or det.get("category_id") not in category_ids:
            raise BenchmarkError(f"Prediction {i} references an unknown image/category")
        _bbox_xyxy(det.get("bbox"), f"predictions[{i}].bbox")
        score = _number(det.get("score"), f"predictions[{i}].score")
        if not 0 <= score <= 1:
            raise BenchmarkError(f"predictions[{i}].score must be between 0 and 1")
    return info, metadata, {x["id"]: x["name"] for x in categories}, detections


def _ap_for_class(image_ids: list, gt_by_image: dict, dets: list, threshold: float) -> tuple[float, int]:
    total_gt = sum(len(gt_by_image.get(image_id, [])) for image_id in image_ids)
    if total_gt == 0:
        return float("nan"), 0
    ordered = sorted(dets, key=lambda x: x["score"], reverse=True)
    matched = {image_id: set() for image_id in image_ids}
    tp, fp = [], []
    for det in ordered:
        candidates = gt_by_image.get(det["image_id"], [])
        best_iou, best_index = 0.0, None
        for index, ann in enumerate(candidates):
            if index in matched[det["image_id"]]:
                continue
            overlap = _iou(det["_xyxy"], ann["_xyxy"])
            if overlap > best_iou:
                best_iou, best_index = overlap, index
        if best_index is not None and best_iou >= threshold:
            matched[det["image_id"]].add(best_index)
            tp.append(1)
            fp.append(0)
        else:
            tp.append(0)
            fp.append(1)
    if not ordered:
        return 0.0, total_gt
    cumulative_tp, cumulative_fp = [], []
    for t, f in zip(tp, fp):
        cumulative_tp.append((cumulative_tp[-1] if cumulative_tp else 0) + t)
        cumulative_fp.append((cumulative_fp[-1] if cumulative_fp else 0) + f)
    recalls = [v / total_gt for v in cumulative_tp]
    precisions = [t / (t + f) if t + f else 0.0 for t, f in zip(cumulative_tp, cumulative_fp)]
    # COCO-style 101-point interpolated precision.
    ap = 0.0
    for recall_level in (i / 100 for i in range(101)):
        eligible = [p for r, p in zip(recalls, precisions) if r >= recall_level]
        ap += (max(eligible) if eligible else 0.0) / 101
    return ap, total_gt


def evaluate(ground_truth: dict, predictions: dict, score_threshold: float = 0.25) -> dict:
    if not 0 <= score_threshold <= 1:
        raise BenchmarkError("score_threshold must be between 0 and 1")
    info, metadata, category_names, raw_dets = _validate_inputs(ground_truth, predictions)
    image_ids = [x["id"] for x in ground_truth["images"]]
    gt_by_class = defaultdict(lambda: defaultdict(list))
    det_by_class = defaultdict(list)
    for ann in ground_truth["annotations"]:
        if ann.get("iscrowd", 0):
            continue
        item = dict(ann)
        item["_xyxy"] = _bbox_xyxy(item["bbox"], "annotation.bbox")
        gt_by_class[item["category_id"]][item["image_id"]].append(item)
    for raw in raw_dets:
        item = dict(raw)
        item["_xyxy"] = _bbox_xyxy(item["bbox"], "prediction.bbox")
        det_by_class[item["category_id"]].append(item)

    per_class = {}
    ap50_values, ap5095_values = [], []
    for category_id, name in category_names.items():
        aps = []
        gt_count = sum(len(gt_by_class[category_id].get(i, [])) for i in image_ids)
        class_dets = det_by_class[category_id]
        for iou_threshold in IOU_THRESHOLDS:
            ap, _ = _ap_for_class(image_ids, gt_by_class[category_id], class_dets, iou_threshold)
            aps.append(ap)
        valid_aps = [v for v in aps if math.isfinite(v)]
        ap50 = aps[0]
        ap5095 = statistics.mean(valid_aps) if valid_aps else float("nan")

        selected = [d for d in class_dets if d["score"] >= score_threshold]
        selected.sort(key=lambda x: x["score"], reverse=True)
        matched = {image_id: set() for image_id in image_ids}
        tp = fp = 0
        for det in selected:
            candidates = gt_by_class[category_id].get(det["image_id"], [])
            best_iou, best_index = 0.0, None
            for index, ann in enumerate(candidates):
                if index in matched[det["image_id"]]:
                    continue
                overlap = _iou(det["_xyxy"], ann["_xyxy"])
                if overlap > best_iou:
                    best_iou, best_index = overlap, index
            if best_index is not None and best_iou >= 0.5:
                matched[det["image_id"]].add(best_index)
                tp += 1
            else:
                fp += 1
        fn = gt_count - tp
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / gt_count if gt_count else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class[str(category_id)] = {
            "class_name": name,
            "ground_truth_instances": gt_count,
            "predictions": len(class_dets),
            "ap50": None if not math.isfinite(ap50) else round(ap50, 6),
            "ap50_95": None if not math.isfinite(ap5095) else round(ap5095, 6),
            "precision_at_score_threshold_iou50": round(precision, 6),
            "recall_at_score_threshold_iou50": round(recall, 6),
            "f1_at_score_threshold_iou50": round(f1, 6),
            "true_positives": tp,
            "false_positives": fp,
            "false_negatives": fn,
            "status": "evaluated" if gt_count else "unevaluated_no_positive_instances",
        }
        if gt_count:
            ap50_values.append(ap50)
            ap5095_values.append(ap5095)

    result = {
        "schema_version": "gaia.agricultural-detector-benchmark.v1",
        "dataset": {
            "dataset_id": info["dataset_id"],
            "version": info["version"],
            "license": info["license"],
            "split": "test",
            "image_count": len(image_ids),
        },
        "model": {k: metadata[k] for k in ("model_id", "model_version", "artifact_sha256", "adapter_id", "adapter_version")},
        "evaluation": {
            "score_threshold": score_threshold,
            "iou_thresholds": IOU_THRESHOLDS,
            "matching": "greedy_per_image_per_class",
            "ap_interpolation": "101_point",
            "macro_ap50": round(statistics.mean(ap50_values), 6) if ap50_values else None,
            "macro_ap50_95": round(statistics.mean(ap5095_values), 6) if ap5095_values else None,
        },
        "per_class": per_class,
        "runtime": {
            "latency_ms": predictions.get("runtime", {}).get("latency_ms") if isinstance(predictions.get("runtime"), dict) else None,
            "model_size_bytes": predictions.get("runtime", {}).get("model_size_bytes") if isinstance(predictions.get("runtime"), dict) else None,
            "peak_memory_mb": predictions.get("runtime", {}).get("peak_memory_mb") if isinstance(predictions.get("runtime"), dict) else None,
            "runtime_measurement_note": "Runtime fields are adapter-reported and must be measured on named target hardware; missing values remain null.",
        },
        "limitations": [
            "This report evaluates detector predictions supplied by a pinned adapter; it does not execute or verify the model runtime.",
            "AP and precision/recall are not disease diagnostic accuracy, severity, prevalence, or agronomic efficacy.",
            "A test split is only as independent and representative as its documented collection and grouping procedure.",
            "Confidence intervals, subgroup generalisation and calibration are not computed by this evaluator.",
        ],
    }
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ground-truth", required=True, type=Path, help="COCO JSON with info.split='test'")
    parser.add_argument("--predictions", required=True, type=Path, help="GAIA prediction JSON with metadata and predictions")
    parser.add_argument("--score-threshold", type=float, default=0.25)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        gt = json.loads(args.ground_truth.read_text(encoding="utf-8"))
        pred = json.loads(args.predictions.read_text(encoding="utf-8"))
        report = evaluate(gt, pred, args.score_threshold)
        report["input_digests"] = {
            "ground_truth_sha256": _sha256(args.ground_truth),
            "predictions_sha256": _sha256(args.predictions),
        }
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    except (OSError, json.JSONDecodeError, BenchmarkError) as exc:
        print(f"benchmark failed: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({"output": str(args.output), "macro_ap50": report["evaluation"]["macro_ap50"], "macro_ap50_95": report["evaluation"]["macro_ap50_95"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
