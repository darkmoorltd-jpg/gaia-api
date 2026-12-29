import json
from unittest.mock import Mock

import pytest

from app.services import visual_evidence


def valid_payload():
    return {
        "schema_version": "gaia.visual-evidence.v1",
        "scene": {
            "summary": "A maize plant with visible leaves.",
            "visible_subject": "maize plant",
            "plant_present": True,
            "multiple_plants_visible": False,
        },
        "observations": [{
            "organ": "leaf",
            "feature": "discoloration",
            "description": "Irregular pale areas are visible on the upper leaf surface.",
            "visibility": "visible",
            "image_region": "upper centre",
        }],
        "follow_up_views": ["leaf underside"],
        "abstain": False,
    }


def test_visual_evidence_schema_accepts_neutral_observations():
    result = visual_evidence.validate_visual_evidence(valid_payload())
    assert result["schema_version"] == "gaia.visual-evidence.v1"
    assert result["observations"][0]["organ"] == "leaf"
    assert "A single frame cannot establish temporal progression or field prevalence." in result["limitations"]


def test_visual_evidence_rejects_unapproved_schema():
    payload = valid_payload()
    payload["schema_version"] = "v0"
    with pytest.raises(visual_evidence.VisionGatewayError):
        visual_evidence.validate_visual_evidence(payload)


def test_visual_evidence_rejects_invalid_organ():
    payload = valid_payload()
    payload["observations"][0]["organ"] = "soil_chemistry"
    with pytest.raises(visual_evidence.VisionGatewayError):
        visual_evidence.validate_visual_evidence(payload)


def test_visual_evidence_rejects_non_object_json():
    with pytest.raises(visual_evidence.VisionGatewayError):
        visual_evidence._json_object(json.dumps(["not", "an", "object"]))


def test_extract_visual_evidence_hashes_exact_frame_and_validates_provider(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-key")
    class Response:
        def raise_for_status(self):
            pass
        def json(self):
            return {"choices": [{"message": {"content": json.dumps(valid_payload())}}]}
    monkeypatch.setattr(visual_evidence.requests, "post", lambda *args, **kwargs: Response())
    frame = b"exact-frame-bytes"
    result = visual_evidence.extract_visual_evidence(
        frame, mime_type="image/jpeg", view_tag="upper_leaf",
        frame_index=3, timestamp_ms=4200, crop_hint="maize",
    )
    assert result["frame"]["sha256"] == __import__("hashlib").sha256(frame).hexdigest()
    assert result["frame"]["frame_index"] == 3
    assert result["provider"]["model"] == "deepseek-flash"


def test_extract_visual_evidence_rejects_invalid_view_before_provider_call(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-key")
    with pytest.raises(visual_evidence.VisionGatewayError):
        visual_evidence.extract_visual_evidence(
            b"frame", mime_type="image/jpeg", view_tag="diagnose_everything"
        )
