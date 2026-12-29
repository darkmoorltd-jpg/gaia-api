import pytest

from app.services.visual_grounding import (
    VisualGroundingError,
    validate_visual_grounding,
)


def payload():
    return {
        "schema_version": "gaia.visual-grounding.v1",
        "source_image_sha256": "a" * 64,
        "frame_index": 4,
        "timestamp_ms": 8200,
        "image_width": 1920,
        "image_height": 1080,
        "coordinate_space": "pixel_xyxy",
        "detections": [{
            "detection_id": "leaf-1",
            "label": "leaf",
            "bbox": [192, 108, 960, 810],
            "polygon": [[192, 108], [960, 108], [900, 810]],
            "confidence": 0.87,
        }],
    }


def test_pixel_geometry_normalizes_against_exact_frame():
    result = validate_visual_grounding(payload())
    detection = result["detections"][0]
    assert detection["bbox_normalized_xyxy"] == [0.1, 0.1, 0.5, 0.75]
    assert detection["polygon_normalized_xy"][0] == [0.1, 0.1]
    assert detection["tracking_status"] == "not_established"
    assert result["frame"]["frame_index"] == 4


def test_normalized_geometry_is_preserved():
    item = payload()
    item["coordinate_space"] = "normalized_xyxy"
    item["detections"][0]["bbox"] = [0.1, 0.2, 0.7, 0.8]
    item["detections"][0]["polygon"] = [[0.1, 0.2], [0.7, 0.2], [0.7, 0.8]]
    result = validate_visual_grounding(item)
    assert result["detections"][0]["bbox_normalized_xyxy"] == [0.1, 0.2, 0.7, 0.8]


@pytest.mark.parametrize("box", [
    [0, 0, 0, 1], [-1, 0, 10, 10], [0, 0, 2000, 10],
    [0, 0, float("nan"), 10], [0, 0, True, 10], [0, 0, 1],
])
def test_rejects_invalid_or_out_of_frame_boxes(box):
    item = payload()
    item["detections"][0]["bbox"] = box
    with pytest.raises(VisualGroundingError):
        validate_visual_grounding(item)


def test_rejects_bad_digest_and_duplicate_detection_ids():
    item = payload()
    item["source_image_sha256"] = "not-a-digest"
    with pytest.raises(VisualGroundingError):
        validate_visual_grounding(item)
    item = payload()
    item["detections"].append(dict(item["detections"][0]))
    with pytest.raises(VisualGroundingError):
        validate_visual_grounding(item)


def test_rejects_invalid_confidence_and_polygon():
    item = payload()
    item["detections"][0]["confidence"] = 1.2
    with pytest.raises(VisualGroundingError):
        validate_visual_grounding(item)
    item = payload()
    item["detections"][0]["polygon"] = [[0, 0], [1, 1]]
    with pytest.raises(VisualGroundingError):
        validate_visual_grounding(item)


def test_never_claims_cross_frame_tracking():
    result = validate_visual_grounding(payload())
    assert result["detections"][0]["track_id"] is None
    assert result["detections"][0]["tracking_status"] == "not_established"
    assert any("tracking are not established" in note for note in result["limitations"])
