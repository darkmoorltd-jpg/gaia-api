import math

import pytest

from scripts.benchmark_agricultural_detector import BenchmarkError, evaluate


def fixture():
    return (
        {
            "info": {"dataset_id": "ng-field-pilot", "version": "1.0.0", "license": "CC-BY-4.0", "split": "test"},
            "images": [{"id": 1, "width": 100, "height": 100}, {"id": 2, "width": 100, "height": 100}],
            "categories": [{"id": 1, "name": "leaf"}, {"id": 2, "name": "weed"}],
            "annotations": [
                {"id": 1, "image_id": 1, "category_id": 1, "bbox": [10, 10, 20, 20]},
                {"id": 2, "image_id": 2, "category_id": 1, "bbox": [40, 40, 20, 20]},
                {"id": 3, "image_id": 2, "category_id": 2, "bbox": [5, 5, 10, 10]},
            ],
        },
        {
            "metadata": {
                "model_id": "fixture-detector", "model_version": "0.1.0",
                "artifact_sha256": "a" * 64, "adapter_id": "fixture-adapter", "adapter_version": "1",
            },
            "predictions": [
                {"image_id": 1, "category_id": 1, "bbox": [10, 10, 20, 20], "score": 0.99},
                {"image_id": 2, "category_id": 1, "bbox": [40, 40, 20, 20], "score": 0.95},
                {"image_id": 2, "category_id": 2, "bbox": [5, 5, 10, 10], "score": 0.90},
                {"image_id": 2, "category_id": 2, "bbox": [70, 70, 5, 5], "score": 0.80},
            ],
            "runtime": {"latency_ms": {"p50": 12.0, "p95": 18.0}, "model_size_bytes": 12345, "peak_memory_mb": 64.0},
        },
    )


def test_perfect_boxes_get_ap_one_and_false_positive_is_counted():
    gt, pred = fixture()
    report = evaluate(gt, pred, score_threshold=0.5)
    assert report["evaluation"]["macro_ap50"] == 1.0
    assert report["per_class"]["1"]["precision_at_score_threshold_iou50"] == 1.0
    assert report["per_class"]["2"]["false_positives"] == 1
    assert report["per_class"]["2"]["recall_at_score_threshold_iou50"] == 1.0


def test_non_test_split_is_rejected():
    gt, pred = fixture()
    gt["info"]["split"] = "validation"
    with pytest.raises(BenchmarkError, match="split must be 'test'"):
        evaluate(gt, pred)


def test_unknown_category_is_rejected():
    gt, pred = fixture()
    pred["predictions"][0]["category_id"] = 99
    with pytest.raises(BenchmarkError, match="unknown image/category"):
        evaluate(gt, pred)


def test_bad_bbox_is_rejected():
    gt, pred = fixture()
    pred["predictions"][0]["bbox"] = [1, 1, -2, 4]
    with pytest.raises(BenchmarkError, match="invalid COCO"):
        evaluate(gt, pred)


def test_missing_artifact_digest_is_rejected():
    gt, pred = fixture()
    pred["metadata"]["artifact_sha256"] = "not-a-digest"
    with pytest.raises(BenchmarkError, match="lowercase SHA-256"):
        evaluate(gt, pred)


def test_classes_without_positive_instances_are_marked_unevaluated():
    gt, pred = fixture()
    gt["annotations"] = [x for x in gt["annotations"] if x["category_id"] == 1]
    report = evaluate(gt, pred)
    assert report["per_class"]["2"]["status"] == "unevaluated_no_positive_instances"
    assert report["per_class"]["2"]["ap50"] is None
