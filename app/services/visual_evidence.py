"""Constrained visual evidence extraction for GAIA Vision Gateway.

This module describes visible observations only. It must not issue disease,
pest, severity, prevalence, or treatment conclusions.
"""
import base64
import hashlib
import json
import os
import re
import time
from typing import Any

import requests

MODEL = "deepseek-flash"
API_URL = "https://api.deepseek.com/chat/completions"
MAX_IMAGE_BYTES = 15 * 1024 * 1024
ALLOWED_VIEWS = {
    "whole_plant", "upper_leaf", "leaf_underside", "leaf_surface",
    "stem", "root", "fruit", "flower", "canopy", "unknown",
}
ALLOWED_ORGAN = {
    "leaf", "stem", "root", "fruit", "flower", "seed", "whole_plant",
    "canopy", "unknown",
}


class VisionGatewayError(ValueError):
    """Invalid input or unusable visual-provider response."""


def _json_object(content: Any) -> dict:
    if not isinstance(content, str) or not content.strip():
        raise VisionGatewayError("Visual provider returned empty content")
    candidate = content.strip()
    candidate = re.sub(r"^\`\`\`(?:json)?\s*", "", candidate)
    candidate = re.sub(r"\s*\`\`\`$", "", candidate)
    try:
        value = json.loads(candidate)
    except json.JSONDecodeError as exc:
        raise VisionGatewayError("Visual provider did not return valid JSON") from exc
    if not isinstance(value, dict):
        raise VisionGatewayError("Visual provider response must be a JSON object")
    return value


def validate_visual_evidence(value: dict) -> dict:
    """Validate and normalize evidence; reject diagnostic or unsupported fields."""
    if value.get("schema_version") != "gaia.visual-evidence.v1":
        raise VisionGatewayError("Unsupported visual evidence schema")
    scene = value.get("scene")
    observations = value.get("observations")
    if not isinstance(scene, dict) or not isinstance(observations, list):
        raise VisionGatewayError("Visual evidence scene or observations are malformed")
    if len(observations) > 30:
        raise VisionGatewayError("Too many visual observations")
    normalized = []
    for item in observations:
        if not isinstance(item, dict):
            raise VisionGatewayError("Observation must be an object")
        organ = item.get("organ")
        feature = item.get("feature")
        description = item.get("description")
        visibility = item.get("visibility", "visible")
        if organ not in ALLOWED_ORGAN:
            raise VisionGatewayError("Observation contains an unsupported plant organ")
        if not isinstance(feature, str) or not feature.strip() or len(feature) > 80:
            raise VisionGatewayError("Observation feature is invalid")
        if not isinstance(description, str) or not description.strip() or len(description) > 500:
            raise VisionGatewayError("Observation description is invalid")
        if visibility not in {"visible", "partially_visible", "uncertain"}:
            raise VisionGatewayError("Observation visibility is invalid")
        normalized.append({
            "organ": organ,
            "feature": feature.strip(),
            "description": description.strip(),
            "visibility": visibility,
            "image_region": str(item.get("image_region") or "unspecified")[:100],
        })
    scene_summary = scene.get("summary", "")
    if not isinstance(scene_summary, str) or len(scene_summary) > 500:
        raise VisionGatewayError("Scene summary is invalid")
    return {
        "schema_version": "gaia.visual-evidence.v1",
        "scene": {
            "summary": scene_summary.strip(),
            "visible_subject": str(scene.get("visible_subject") or "uncertain")[:120],
            "plant_present": scene.get("plant_present") if isinstance(scene.get("plant_present"), bool) else None,
            "multiple_plants_visible": scene.get("multiple_plants_visible") if isinstance(scene.get("multiple_plants_visible"), bool) else None,
        },
        "observations": normalized,
        "limitations": [
            "Visual observations are not a disease or pest diagnosis.",
            "A single frame cannot establish temporal progression or field prevalence.",
            "Non-detection in this frame does not establish absence.",
            "Do not infer soil chemistry, internal tissue condition, or laboratory measurements from RGB imagery.",
        ],
        "follow_up_views": [
            str(v)[:80] for v in (value.get("follow_up_views") or [])[:6]
            if isinstance(v, str)
        ],
        "abstain": bool(value.get("abstain", False)),
    }


def extract_visual_evidence(
    image_bytes: bytes,
    *,
    mime_type: str,
    view_tag: str = "unknown",
    frame_index: int = 0,
    timestamp_ms: int | None = None,
    crop_hint: str | None = None,
) -> dict:
    """Call DeepSeek Vision and return a validated visible-evidence record."""
    if not isinstance(image_bytes, bytes) or not image_bytes:
        raise VisionGatewayError("Image bytes are required")
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise VisionGatewayError("Image exceeds the 15 MB limit")
    if mime_type not in {"image/jpeg", "image/png", "image/webp"}:
        raise VisionGatewayError("Only JPEG, PNG and WebP images are supported")
    if view_tag not in ALLOWED_VIEWS:
        raise VisionGatewayError("Unsupported view tag")
    if not isinstance(frame_index, int) or frame_index < 0 or frame_index > 10000:
        raise VisionGatewayError("Frame index is invalid")
    if timestamp_ms is not None and (not isinstance(timestamp_ms, int) or timestamp_ms < 0):
        raise VisionGatewayError("Timestamp is invalid")

    api_key = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Visual provider is not configured")

    image_url = f"data:{mime_type};base64,{base64.b64encode(image_bytes).decode('ascii')}"
    system = (
        "You are a visual evidence extraction component in an agricultural decision-support system. "
        "Describe only directly visible image evidence. Never diagnose disease, pest, nutrient deficiency, "
        "severity, prevalence, cause, or treatment. Do not infer hidden anatomy, soil chemistry, or temporal "
        "change. If the image is ambiguous, say so and set abstain=true. Return JSON only."
    )
    schema = {
        "schema_version": "gaia.visual-evidence.v1",
        "scene": {
            "summary": "short factual description of the frame",
            "visible_subject": "plant/crop or uncertain",
            "plant_present": True,
            "multiple_plants_visible": False
        },
        "observations": [{
            "organ": "leaf|stem|root|fruit|flower|seed|whole_plant|canopy|unknown",
            "feature": "neutral visible feature, not a diagnosis",
            "description": "specific visible appearance",
            "visibility": "visible|partially_visible|uncertain",
            "image_region": "human-readable region; do not invent pixel coordinates"
        }],
        "follow_up_views": ["specific additional view needed to clarify visibility"],
        "abstain": False
    }
    user = (
        f"Capture view: {view_tag}. Frame index: {frame_index}. "
        f"Timestamp milliseconds: {timestamp_ms if timestamp_ms is not None else 'unknown'}. "
        f"Crop hint (unverified user context): {crop_hint or 'unknown'}. "
        "Treat crop hint as context, not proof. Return the specified schema. "
        "List at most 30 neutral observations. Never provide pixel coordinates."
        f"\nSchema example: {json.dumps(schema)}"
    )
    started = time.monotonic()
    response = requests.post(
        API_URL,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={
            "model": MODEL,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": [
                    {"type": "text", "text": user},
                    {"type": "image_url", "image_url": {"url": image_url, "detail": "original"}},
                ]},
            ],
            "temperature": 0.1,
            "max_tokens": 1800,
            "response_format": {"type": "json_object"},
        },
        timeout=60,
    )
    response.raise_for_status()
    try:
        content = response.json()["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise VisionGatewayError("Visual provider response shape is invalid") from exc
    evidence = validate_visual_evidence(_json_object(content))
    return {
        "evidence": evidence,
        "frame": {
            "frame_index": frame_index,
            "timestamp_ms": timestamp_ms,
            "view_tag": view_tag,
            "mime_type": mime_type,
            "byte_size": len(image_bytes),
            "sha256": hashlib.sha256(image_bytes).hexdigest(),
        },
        "provider": {
            "model": MODEL,
            "elapsed_ms": int((time.monotonic() - started) * 1000),
        },
    }
