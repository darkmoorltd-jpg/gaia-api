import pytest

from app.services.temporal_evidence import summarize_temporal_evidence
from app.services.visual_evidence import VisionGatewayError


def frame(index, timestamp, observations, view="upper_leaf"):
    return {
        "frame": {
            "frame_index": index,
            "timestamp_ms": timestamp,
            "view_tag": view,
            "sha256": f"{index:064x}",
        },
        "evidence": {
            "observations": observations,
            "abstain": False,
        },
    }


def observation(region="upper centre", feature="discoloration"):
    return {
        "organ": "leaf",
        "feature": feature,
        "description": "Irregular pale areas are visible.",
        "visibility": "visible",
        "image_region": region,
    }


def test_temporal_summary_groups_repeated_descriptions_without_claiming_progression():
    result = summarize_temporal_evidence([
        frame(0, 1000, [observation()]),
        frame(1, 2000, [observation()]),
        frame(2, 3000, [observation("lower edge", "tearing")], "leaf_underside"),
    ])
    assert result["frame_count"] == 3
    assert len(result["repeated_descriptions"]) == 1
    repeated = result["repeated_descriptions"][0]
    assert repeated["frame_indices"] == [0, 1]
    assert result["interpretation"]["temporal_change_established"] is False
    assert result["interpretation"]["diagnosis_established"] is False
    assert len(result["single_frame_descriptions"]) == 1


def test_temporal_summary_requires_two_to_eight_frames():
    with pytest.raises(VisionGatewayError):
        summarize_temporal_evidence([frame(0, 100, [observation()])])


def test_temporal_summary_rejects_non_monotonic_frame_indices():
    with pytest.raises(VisionGatewayError):
        summarize_temporal_evidence([
            frame(2, 100, [observation()]),
            frame(1, 200, [observation()]),
        ])


def test_temporal_summary_rejects_decreasing_timestamps():
    with pytest.raises(VisionGatewayError):
        summarize_temporal_evidence([
            frame(0, 200, [observation()]),
            frame(1, 100, [observation()]),
        ])


def test_temporal_summary_does_not_merge_different_region_labels():
    result = summarize_temporal_evidence([
        frame(0, 100, [observation("top left")]),
        frame(1, 200, [observation("bottom right")]),
    ])
    assert result["repeated_descriptions"] == []
    assert len(result["single_frame_descriptions"]) == 2
