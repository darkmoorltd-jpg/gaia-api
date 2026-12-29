import pytest
from PIL import Image

from app.services.agricultural_dataset_admission import (
    DatasetAdmissionError, build_dataset_admission_report, difference_hash,
    find_near_duplicate_candidates, hamming_distance, parse_coco_annotations,
    parse_yolo_annotations,
)


def test_coco_boxes_and_polygons_are_normalized_and_validated():
    data = {"images": [{"id": 1, "width": 100, "height": 80}],
            "categories": [{"id": 3, "name": "leaf"}],
            "annotations": [{"id": 8, "image_id": 1, "category_id": 3,
                             "bbox": [10, 8, 50, 40], "segmentation": [[10, 8, 60, 8, 60, 48, 10, 48]]}]}
    result = parse_coco_annotations(data, {3: "plant_leaf"})
    assert result["annotations"][0]["bbox_normalized_xyxy"] == [0.1, 0.1, 0.6, 0.6]
    assert result["annotations"][0]["polygons_normalized"][0][0] == [0.1, 0.1]


def test_coco_rejects_out_of_bounds_boxes_and_unmapped_categories():
    base = {"images": [{"id": 1, "width": 10, "height": 10}],
            "categories": [{"id": 1, "name": "leaf"}],
            "annotations": [{"id": 1, "image_id": 1, "category_id": 1, "bbox": [8, 8, 5, 5]}]}
    with pytest.raises(DatasetAdmissionError, match="outside"):
        parse_coco_annotations(base, {1: "leaf"})
    with pytest.raises(DatasetAdmissionError, match="mapped"):
        parse_coco_annotations(base, {})


def test_yolo_validates_normalized_boxes_and_taxonomy():
    result = parse_yolo_annotations("0 0.5 0.5 0.4 0.2\n", 640, 480, {0: "leaf"})
    assert result["annotations"][0]["bbox_normalized_xyxy"] == [0.3, 0.4, 0.7, 0.6]
    with pytest.raises(DatasetAdmissionError, match="invalid"):
        parse_yolo_annotations("0 0.1 0.1 0.5 0.5", 640, 480, {0: "leaf"})


def test_perceptual_duplicate_candidates_are_not_auto_adjudicated(tmp_path):
    Image.new("RGB", (32, 32), "green").save(tmp_path / "a.png")
    Image.new("RGB", (32, 32), "green").save(tmp_path / "b.png")
    a, b = difference_hash(tmp_path / "a.png"), difference_hash(tmp_path / "b.png")
    assert hamming_distance(a, b) == 0
    pairs = find_near_duplicate_candidates([
        {"sample_id": "a", "sha256": "a" * 64, "dhash": a},
        {"sample_id": "b", "sha256": "b" * 64, "dhash": b},
    ])
    assert pairs[0]["review_status"] == "pending_human_adjudication"
    assert pairs[0]["is_duplicate"] is None


def test_admission_fails_closed_until_all_human_gates_pass():
    report = build_dataset_admission_report("demo", [{"status": "valid"}], [], {}, {}, {})
    assert report["decision"] == "blocked_pending_gates"
    assert not all(report["gates"].values())


def test_admission_requires_duplicate_adjudication():
    pair = {"sample_a": "a", "sample_b": "b", "hamming_distance": 1,
            "review_status": "pending_human_adjudication", "is_duplicate": None}
    report = build_dataset_admission_report("demo", [{"status": "valid"}],
        [pair], {"status": "approved_for_intended_use", "reviewer": "R"},
        {"status": "approved", "reviewer": "E", "qualification": "Plant pathologist"},
        {"status": "approved", "reviewer": "S"})
    assert report["decision"] == "blocked_pending_gates"
    assert not report["gates"]["near_duplicate_candidates_adjudicated"]
