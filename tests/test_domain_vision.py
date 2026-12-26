import io
import json
from unittest.mock import Mock

from PIL import Image

from app.routers import domain_vision


def image_bytes(color=(120, 150, 90), size=(800, 800)):
    image = Image.new("RGB", size, color)
    # Add deterministic edges so the quality gate does not reject a synthetic flat image.
    from PIL import ImageDraw
    draw = ImageDraw.Draw(image)
    for x in range(0, size[0], 24):
        draw.line((x, 0, x, size[1]), fill=(20, 20, 20), width=3)
    buf = io.BytesIO()
    image.save(buf, format="JPEG")
    return buf.getvalue()


def test_quality_gate_accepts_supported_clear_image():
    result, _, mime = domain_vision._quality_gate(image_bytes())
    assert mime == "image/jpeg"
    assert result["width"] == 800
    assert result["passed"] is True


def test_quality_gate_rejects_too_small_image():
    result, _, _ = domain_vision._quality_gate(image_bytes(size=(100, 100)))
    assert result["passed"] is False
    assert result["issues"][0]["code"] == "low_resolution"


def test_deepseek_response_wrong_domain_is_not_accepted(monkeypatch):
    class Response:
        def raise_for_status(self): pass
        def json(self):
            return {"choices": [{"message": {"content": json.dumps({
                "decision": "accepted", "domain": "aquaculture",
                "subject_detected": True, "organism_type": "fish",
                "common_name": "Tilapia", "scientific_name": "Oreochromis niloticus",
                "identification_confidence": 0.94,
                "recommended_action": "continue_to_aquacultureid",
                "user_message": "This is a fish."
            })}}]}
    monkeypatch.setattr(domain_vision, "DEEPSEEK_KEY", "test-key")
    monkeypatch.setattr(domain_vision.requests, "post", lambda *a, **k: Response())
    result = domain_vision._deepseek_identify(image_bytes(), "image/jpeg", "animal")
    assert result["decision"] == "wrong_domain"
    assert result["recommended_action"] == "continue_to_aquacultureid"


def test_low_confidence_species_is_abstained(monkeypatch):
    class Response:
        def raise_for_status(self): pass
        def json(self):
            return {"choices": [{"message": {"content": json.dumps({
                "decision": "accepted", "domain": "animal",
                "subject_detected": True, "organism_type": "mammal",
                "common_name": "Unknown mammal", "scientific_name": None,
                "identification_confidence": 0.42,
                "recommended_action": "continue_to_animalid",
                "user_message": "Uncertain."
            })}}]}
    monkeypatch.setattr(domain_vision, "DEEPSEEK_KEY", "test-key")
    monkeypatch.setattr(domain_vision.requests, "post", lambda *a, **k: Response())
    result = domain_vision._deepseek_identify(image_bytes(), "image/jpeg", "animal")
    assert result["decision"] == "uncertain_identification"
    assert result["recommended_action"] == "manual_species_selection"
