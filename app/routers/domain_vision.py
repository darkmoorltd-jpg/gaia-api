"""DeepSeek vision gateway for authenticated AnimalID and AquacultureID images."""
import base64
import io
import json
import os
import uuid
from typing import Any

import requests
from fastapi import APIRouter, Header, HTTPException
from PIL import Image, ImageFilter, ImageStat

from app.services.auth import verify_supabase_token

router = APIRouter(tags=["domain-vision"])
SUPABASE_URL = os.environ.get("SUPABASE_URL", "https://pxvtvuwlpzwlkdoxjrep.supabase.co").rstrip("/")
SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")
DEEPSEEK_KEY = os.environ.get("DEEPSEEK_API_KEY", "")
BUCKET = "gaia-domain-images"
MAX_BYTES = 15 * 1024 * 1024
ALLOWED_MIME = {"image/jpeg": "JPEG", "image/png": "PNG", "image/webp": "WEBP"}


def _owner(authorization: str | None) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Sign in to identify this image.")
    try:
        claims = verify_supabase_token(authorization.split(" ", 1)[1])
        return str(claims["sub"])
    except Exception:
        raise HTTPException(401, "Your session is invalid or expired.")


def _headers():
    if not SERVICE_KEY:
        raise HTTPException(503, "Image storage is not configured.")
    return {"apikey": SERVICE_KEY, "Authorization": f"Bearer {SERVICE_KEY}"}


def _quality_gate(raw: bytes) -> tuple[dict, str, str]:
    if len(raw) > MAX_BYTES:
        raise HTTPException(413, "Image exceeds the 15 MB limit.")
    try:
        im = Image.open(io.BytesIO(raw))
        im.verify()
        im = Image.open(io.BytesIO(raw))
        fmt = (im.format or "").upper()
        if fmt not in {"JPEG", "PNG", "WEBP"}:
            raise HTTPException(415, "Use a JPEG, PNG or WebP photograph.")
        im = im.convert("RGB")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(400, "This image cannot be opened. Please take another photograph.")

    width, height = im.size
    gray = im.copy()
    gray.thumbnail((512, 512))
    edges = gray.convert("L").filter(ImageFilter.FIND_EDGES)
    sharpness = ImageStat.Stat(edges).var[0]
    brightness = ImageStat.Stat(gray.convert("L")).mean[0]
    issues = []
    if min(width, height) < 240:
        issues.append({"code": "low_resolution", "message": "The subject is too small. Move closer and take another photograph."})
    if sharpness < 18:
        issues.append({"code": "blurry_image", "message": "Your image is blurry. Hold the camera steady, focus on the subject and try again."})
    if brightness < 28:
        issues.append({"code": "poor_lighting", "message": "The image is too dark. Move to a well-lit area and try again."})
    elif brightness > 238:
        issues.append({"code": "overexposed", "message": "The image is overexposed. Reduce glare and take another photograph."})
    if width < 320 or height < 320:
        issues.append({"code": "insufficient_resolution", "message": "Image resolution is too low. Please capture a higher-resolution photograph."})
    result = {
        "passed": not issues, "width": width, "height": height,
        "sharpness_score": round(float(sharpness), 2),
        "brightness_mean": round(float(brightness), 2), "issues": issues,
    }
    out = io.BytesIO()
    im.save(out, format="JPEG", quality=88, optimize=True)
    return result, out.getvalue().hex(), "image/jpeg"


def _deepseek_identify(image_bytes: bytes, mime: str, requested_domain: str) -> dict:
    if not DEEPSEEK_KEY:
        raise HTTPException(503, "DarkmoorAI visual identification is temporarily unavailable. Please try again later.")
    data_url = f"data:{mime};base64,{base64.b64encode(image_bytes).decode('ascii')}"
    system = """You are GAIA's visual subject triage classifier, not a disease diagnostician.
Return JSON only with this schema:
{"decision":"accepted|wrong_subject|wrong_domain|uncertain_identification","domain":"animal|aquaculture|other|uncertain","subject_detected":true,"organism_type":"mammal|bird|reptile|amphibian|fish|crustacean|mollusc|other|unknown","common_name":null,"scientific_name":null,"identification_confidence":0.0,"visible_subject":"brief factual description","quality_concerns":[],"recommended_action":"continue_to_animalid|continue_to_aquacultureid|retake_photo|manual_species_selection","user_message":"short actionable message"}.
Only classify what is visibly supported. Do not infer disease, health status, species-level certainty from weak visual cues, or hidden anatomy. Domain animal means non-aquatic animals; aquaculture means aquatic farmed organisms such as fish, crustaceans and molluscs. A person, plant, vehicle, building, landscape or unrelated object is other. If uncertain, abstain. Confidence is an uncalibrated model estimate."""
    prompt = f"""The user is using {'AnimalID' if requested_domain == 'animal' else 'AquacultureID'}.
Inspect this image and return the required JSON decision. First decide whether a visible organism is present, then classify its domain. If the image does not belong to the requested module, set decision=wrong_domain when it belongs to the other module, or wrong_subject for unrelated subjects. Use uncertain_identification if the subject/species cannot be identified reliably. Do not diagnose disease."""
    try:
        r = requests.post(
            "https://api.deepseek.com/chat/completions",
            headers={"Authorization": f"Bearer {DEEPSEEK_KEY}", "Content-Type": "application/json"},
            json={
                "model": "deepseek-flash",
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": data_url, "detail": "original"}},
                    ]},
                ],
                "response_format": {"type": "json_object"},
                "max_tokens": 900,
            },
            timeout=75,
        )
        r.raise_for_status()
        content = r.json()["choices"][0]["message"]["content"]
        parsed = json.loads(content)
    except HTTPException:
        raise
    except Exception as exc:
        print(f"[domain-vision] DeepSeek request failed: {type(exc).__name__}", flush=True)
        raise HTTPException(502, "GAIA could not complete visual identification. Please try again.")

    allowed_decisions = {"accepted", "wrong_subject", "wrong_domain", "uncertain_identification"}
    allowed_domains = {"animal", "aquaculture", "other", "uncertain"}
    if parsed.get("decision") not in allowed_decisions or parsed.get("domain") not in allowed_domains:
        raise HTTPException(502, "Visual identification returned an invalid decision. Please retry.")
    if not isinstance(parsed.get("identification_confidence"), (int, float)):
        parsed["identification_confidence"] = 0.0
    parsed["identification_confidence"] = max(0.0, min(1.0, float(parsed["identification_confidence"])))
    if parsed["decision"] == "accepted" and parsed["domain"] != requested_domain:
        parsed["decision"] = "wrong_domain"
        parsed["recommended_action"] = "continue_to_aquacultureid" if parsed["domain"] == "aquaculture" else "continue_to_animalid" if parsed["domain"] == "animal" else "retake_photo"
    if parsed["decision"] == "accepted" and parsed["identification_confidence"] < 0.60:
        parsed["decision"] = "uncertain_identification"
        parsed["recommended_action"] = "manual_species_selection"
        parsed["user_message"] = "GAIA cannot confidently identify this species. Try another angle or enter the species manually."
    return parsed


@router.post("/domain-vision/identify")
def identify_domain_image(payload: dict, authorization: str = Header(None)):
    owner = _owner(authorization)
    domain = str(payload.get("domain", "")).lower().strip()
    if domain not in {"animal", "aquaculture"}:
        raise HTTPException(422, "Domain must be animal or aquaculture.")
    object_path = str(payload.get("object_path", "")).strip()
    if not object_path or object_path.startswith("/") or ".." in object_path.split("/"):
        raise HTTPException(422, "A valid private image object path is required.")
    if not object_path.startswith(owner + "/"):
        raise HTTPException(403, "You can only identify images uploaded to your own account folder.")

    try:
        response = requests.get(
            f"{SUPABASE_URL}/storage/v1/object/{BUCKET}/{object_path}",
            headers=_headers(), timeout=30,
        )
        if response.status_code == 404:
            raise HTTPException(404, "Uploaded image was not found.")
        response.raise_for_status()
        raw = response.content
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(502, "GAIA could not retrieve your private image.")

    quality, _, mime = _quality_gate(raw)
    if not quality["passed"]:
        first = quality["issues"][0]
        return {
            "decision": "retake_photo", "domain": domain, "quality": quality,
            "message": first["message"], "identification": None,
        }

    # Re-encode to JPEG; strip metadata and normalize content.
    try:
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        out = io.BytesIO()
        im.save(out, format="JPEG", quality=88, optimize=True)
        normalized = out.getvalue()
    except Exception:
        raise HTTPException(400, "The image could not be normalized. Please retake it.")

    identification = _deepseek_identify(normalized, "image/jpeg", domain)
    if identification["decision"] != "accepted":
        identification["recommended_action"] = identification.get("recommended_action") or "retake_photo"
    record = {
        "id": str(uuid.uuid4()), "owner_id": owner, "domain": domain,
        "object_path": object_path, "quality_result": quality,
        "identification_result": identification, "model_name": "deepseek-flash",
    }
    try:
        saved = requests.post(
            f"{SUPABASE_URL}/rest/v1/domain_image_identifications",
            headers={**_headers(), "Content-Type": "application/json", "Prefer": "return=representation"},
            json=record, timeout=20,
        )
        saved.raise_for_status()
        record["id"] = saved.json()[0]["id"]
    except Exception as exc:
        print(f"[domain-vision] identification persistence failed: {type(exc).__name__}", flush=True)
        raise HTTPException(502, "Image was analysed but GAIA could not save its identification record.")
    return {
        "id": record["id"], "decision": identification["decision"],
        "domain": domain, "quality": quality, "identification": identification,
        "message": identification.get("user_message"),
    }
