"""Deterministic multi-frame aggregation for GAIA visual evidence.

This module summarizes repeated descriptions across frames. It does not perform
object tracking, lesion tracking, disease diagnosis, severity estimation, or
field-prevalence estimation.
"""
import re
from typing import Any

from app.services.visual_evidence import VisionGatewayError

MAX_TEMPORAL_FRAMES = 8


def _key(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().casefold())


def summarize_temporal_evidence(frame_results: list[dict[str, Any]]) -> dict:
    """Aggregate validated frame results with explicit limits on interpretation."""
    if not isinstance(frame_results, list) or not 2 <= len(frame_results) <= MAX_TEMPORAL_FRAMES:
        raise VisionGatewayError(f"Temporal analysis requires 2 to {MAX_TEMPORAL_FRAMES} frames")

    frames = []
    previous_index = -1
    previous_timestamp = -1
    tracks: dict[tuple[str, str, str], dict] = {}

    for result in frame_results:
        if not isinstance(result, dict):
            raise VisionGatewayError("Each frame result must be an object")
        frame = result.get("frame")
        evidence = result.get("evidence")
        if not isinstance(frame, dict) or not isinstance(evidence, dict):
            raise VisionGatewayError("Frame evidence is malformed")
        index = frame.get("frame_index")
        timestamp = frame.get("timestamp_ms")
        view = frame.get("view_tag", "unknown")
        if not isinstance(index, int) or index < 0 or index <= previous_index:
            raise VisionGatewayError("Frame indices must be strictly increasing")
        if timestamp is not None:
            if not isinstance(timestamp, int) or timestamp < 0 or timestamp < previous_timestamp:
                raise VisionGatewayError("Known frame timestamps must be non-negative and non-decreasing")
            previous_timestamp = timestamp
        previous_index = index
        observations = evidence.get("observations")
        if not isinstance(observations, list):
            raise VisionGatewayError("Frame observations are malformed")
        frames.append({
            "frame_index": index,
            "timestamp_ms": timestamp,
            "view_tag": view,
            "sha256": frame.get("sha256"),
            "observation_count": len(observations),
            "abstain": bool(evidence.get("abstain", False)),
        })
        for observation in observations:
            if not isinstance(observation, dict):
                raise VisionGatewayError("Frame observation is malformed")
            organ = observation.get("organ")
            feature = observation.get("feature")
            region = observation.get("image_region", "unspecified")
            if not all(isinstance(v, str) and v.strip() for v in (organ, feature, region)):
                raise VisionGatewayError("Frame observation key fields are invalid")
            key = (_key(organ), _key(feature), _key(region))
            track = tracks.setdefault(key, {
                "organ": organ,
                "feature": feature,
                "image_region_label": region,
                "frame_indices": [],
                "timestamps_ms": [],
                "view_tags": [],
                "descriptions": [],
                "visibility_values": [],
            })
            track["frame_indices"].append(index)
            if timestamp is not None:
                track["timestamps_ms"].append(timestamp)
            if view not in track["view_tags"]:
                track["view_tags"].append(view)
            description = observation.get("description")
            if isinstance(description, str) and description not in track["descriptions"]:
                track["descriptions"].append(description)
            visibility = observation.get("visibility")
            if isinstance(visibility, str) and visibility not in track["visibility_values"]:
                track["visibility_values"].append(visibility)

    repeated = []
    single_frame = []
    for track in tracks.values():
        track["frame_occurrences"] = len(track["frame_indices"])
        track["repeated_description_across_frames"] = track["frame_occurrences"] > 1
        (repeated if track["repeated_description_across_frames"] else single_frame).append(track)

    return {
        "schema_version": "gaia.temporal-evidence.v1",
        "frame_count": len(frames),
        "frames": frames,
        "repeated_descriptions": repeated,
        "single_frame_descriptions": single_frame,
        "interpretation": {
            "temporal_change_established": False,
            "physical_object_or_lesion_tracking_established": False,
            "field_prevalence_established": False,
            "diagnosis_established": False,
            "note": (
                "Repeated descriptions indicate only that similar labels were returned in multiple frames. "
                "They do not prove that the same physical object or lesion was tracked, that a condition "
                "progressed, or that it is prevalent across the farm."
            ),
        },
        "recommended_next_step": (
            "For change assessment, capture repeat observations using the same view, distance, "
            "orientation, lighting and marked plant location at a later inspection."
        ),
    }
