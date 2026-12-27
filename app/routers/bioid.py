"""DarkmoorAI BioID capture gate.

This module performs face-presence and capture-quality checks only. It does NOT
perform identity recognition, liveness/PAD, or prove that a face belongs to a
person. Images are processed in memory and are never persisted or logged.
"""
import io
import os
import math
import secrets
import hashlib
from datetime import datetime, timedelta, timezone
from typing import Optional

import numpy as np
from PIL import Image, ImageStat, UnidentifiedImageError
from fastapi import APIRouter, File, Header, HTTPException, UploadFile
from pydantic import BaseModel

from app.services.auth import verify_supabase_token

router = APIRouter(prefix="/bioid", tags=["DarkmoorAI BioID"])

SUPABASE_URL = os.environ.get("SUPABASE_URL", "https://pxvtvuwlpzwlkdoxjrep.supabase.co").rstrip("/")
SUPABASE_SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")
BIOID_CONSENT_VERSION = os.environ.get("BIOID_CONSENT_VERSION", "")


class LivenessSessionRequest(BaseModel):
    consent_confirmed: bool

MAX_BYTES = 5 * 1024 * 1024
MIN_SIDE = 320
MAX_SIDE = 6000
ALLOWED_MIME = {"image/jpeg": "JPEG", "image/png": "PNG", "image/webp": "WEBP"}


def _authenticate(authorization: Optional[str]) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "A valid signed-in session is required.")
    try:
        claims = verify_supabase_token(authorization.split(" ", 1)[1])
    except Exception:
        raise HTTPException(401, "Invalid or expired session.")
    user_id = claims.get("sub")
    if not user_id:
        raise HTTPException(401, "Session has no user identity.")
    return claims


def _inspect_capture(raw: bytes, mime: str) -> dict:
    if mime not in ALLOWED_MIME:
        raise HTTPException(415, "Upload a JPEG, PNG or WEBP selfie.")
    if not raw or len(raw) > MAX_BYTES:
        raise HTTPException(413, "Selfie must be between 1 byte and 5 MB.")

    try:
        with Image.open(io.BytesIO(raw)) as source:
            if source.format != ALLOWED_MIME[mime]:
                raise HTTPException(415, "Image content does not match its file type.")
            if getattr(source, "is_animated", False) or getattr(source, "n_frames", 1) != 1:
                raise HTTPException(422, "Animated images are not accepted.")
            width, height = source.size
            if min(width, height) < MIN_SIDE or max(width, height) > MAX_SIDE:
                raise HTTPException(422, "Use a clear selfie of at least 320 pixels on each side.")
            source.verify()
        with Image.open(io.BytesIO(raw)) as source:
            image = source.convert("RGB")
            gray = image.convert("L")
            pixels = np.asarray(gray, dtype=np.uint8)
            brightness = float(pixels.mean())
            contrast = float(pixels.std())
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError, ValueError):
        raise HTTPException(415, "The uploaded file is not a valid image.")

    if brightness < 45:
        raise HTTPException(422, "The selfie is too dark. Face a light source and try again.")
    if brightness > 225:
        raise HTTPException(422, "The selfie is overexposed. Move away from harsh light.")
    if contrast < 18:
        raise HTTPException(422, "The selfie has insufficient visual detail. Retake it in better lighting.")

    # OpenCV is used only for face detection. No embeddings or identity matching here.
    try:
        import cv2
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        detector = cv2.CascadeClassifier(cascade_path)
        if detector.empty():
            raise RuntimeError("Face detector unavailable")
        frame = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2GRAY)
        faces = detector.detectMultiScale(
            frame, scaleFactor=1.1, minNeighbors=5, minSize=(80, 80)
        )
    except ImportError:
        raise HTTPException(503, "BioID face-detection component is not installed.")
    except Exception:
        raise HTTPException(503, "BioID face detection is temporarily unavailable.")

    if len(faces) == 0:
        raise HTTPException(422, "No clear face detected. Position one face inside the frame.")
    if len(faces) > 1:
        raise HTTPException(422, "More than one face detected. Only the farmer should be in frame.")

    x, y, w, h = [int(v) for v in faces[0]]
    face_area_ratio = (w * h) / float(width * height)
    if face_area_ratio < 0.04:
        raise HTTPException(422, "Move closer so your face is clearly visible.")
    if face_area_ratio > 0.75:
        raise HTTPException(422, "Move the camera slightly farther from your face.")

    return {
        "capture_accepted": True,
        "face_count": 1,
        "image_width": width,
        "image_height": height,
        "brightness_score": round(brightness, 1),
        "contrast_score": round(contrast, 1),
        "face_frame_ratio": round(face_area_ratio, 4),
        "image_retained": False,
        "biometric_enrollment_completed": False,
        "liveness_verified": False,
        "identity_verified": False,
        "next_step": "liveness_session",
        "engine": "DarkmoorAI BioID Capture Gate",
    }



@router.post("/liveness-sessions")
async def create_liveness_session(
    body: LivenessSessionRequest,
    authorization: Optional[str] = Header(None),
):
    """Issue a short-lived challenge sequence; issuing it does not verify liveness."""
    import httpx

    claims = _authenticate(authorization)
    if body.consent_confirmed is not True:
        raise HTTPException(400, "Explicit BioID processing consent is required.")
    if not BIOID_CONSENT_VERSION:
        raise HTTPException(503, "BioID consent version is not configured; session creation is disabled.")
    if not SUPABASE_SERVICE_KEY:
        raise HTTPException(503, "BioID session storage is not configured.")

    user_id = claims["sub"]
    nonce = secrets.token_urlsafe(32)
    nonce_hash = hashlib.sha256(nonce.encode("utf-8")).hexdigest()
    choices = ["turn_head_left", "turn_head_right", "blink"]
    challenge_sequence = secrets.SystemRandom().sample(choices, k=2)
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(seconds=90)
    payload = {
        "farmer_id": user_id,
        "status": "issued",
        "challenge_sequence": challenge_sequence,
        "nonce_hash_hex": nonce_hash,
        "attempt_count": 0,
        "max_attempts": 3,
        "issued_at": now.isoformat(),
        "expires_at": expires_at.isoformat(),
    }
    headers = {
        "apikey": SUPABASE_SERVICE_KEY,
        "Authorization": "Bearer " + SUPABASE_SERVICE_KEY,
        "Content-Type": "application/json",
        "Prefer": "return=representation",
    }
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(
                SUPABASE_URL + "/rest/v1/rpc/bioid_create_liveness_session",
                headers=headers,
                json={
                    "p_farmer_id": user_id,
                    "p_challenge_sequence": challenge_sequence,
                    "p_nonce_hash_hex": nonce_hash,
                    "p_issued_at": now.isoformat(),
                    "p_expires_at": expires_at.isoformat(),
                    "p_consent_version": BIOID_CONSENT_VERSION,
                    "p_consented_at": now.isoformat(),
                },
            )
    except httpx.HTTPError:
        raise HTTPException(503, "BioID session storage is temporarily unavailable.")
    if response.status_code != 200 or not response.json():
        raise HTTPException(503, "Unable to create a BioID liveness session.")
    saved = response.json()[0]
    return {
        "ok": True,
        "session_id": saved["id"],
        "challenge_sequence": challenge_sequence,
        "nonce": nonce,
        "expires_at": saved["expires_at"],
        "attempts_remaining": 3,
        "liveness_verified": False,
        "identity_verified": False,
        "message": "Complete the displayed challenge sequence. This session only issues instructions; liveness is not yet verified.",
    }




async def _bioid_rpc(function_name: str, payload: dict):
    import httpx
    if not SUPABASE_SERVICE_KEY:
        raise HTTPException(503, "BioID session storage is not configured.")
    headers = {
        "apikey": SUPABASE_SERVICE_KEY,
        "Authorization": "Bearer " + SUPABASE_SERVICE_KEY,
        "Content-Type": "application/json",
    }
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(
                SUPABASE_URL + "/rest/v1/rpc/" + function_name,
                headers=headers,
                json=payload,
            )
    except httpx.HTTPError:
        raise HTTPException(503, "BioID session storage is temporarily unavailable.")
    if response.status_code != 200:
        raise HTTPException(503, "BioID session storage request failed.")
    try:
        return response.json()
    except ValueError:
        raise HTTPException(503, "BioID session storage returned an invalid response.")


@router.get("/liveness-sessions/{session_id}")
async def get_liveness_session(
    session_id: str,
    authorization: Optional[str] = Header(None),
):
    claims = _authenticate(authorization)
    rows = await _bioid_rpc("bioid_get_liveness_session", {
        "p_session_id": session_id,
        "p_farmer_id": claims["sub"],
    })
    if not rows:
        # Do not disclose whether another user's session exists.
        raise HTTPException(404, "Liveness session not found.")
    session = rows[0]
    return {
        "ok": True,
        "session_id": session["id"],
        "status": session["status"],
        "challenge_sequence": session["challenge_sequence"],
        "expires_at": session["expires_at"],
        "attempts_remaining": max(0, session["max_attempts"] - session["attempt_count"]),
        "liveness_verified": False,
        "identity_verified": False,
    }


@router.post("/liveness-sessions/{session_id}/cancel")
async def cancel_liveness_session(
    session_id: str,
    authorization: Optional[str] = Header(None),
):
    claims = _authenticate(authorization)
    rows = await _bioid_rpc("bioid_cancel_liveness_session", {
        "p_session_id": session_id,
        "p_farmer_id": claims["sub"],
    })
    if not rows:
        raise HTTPException(409, "Session cannot be cancelled; it may be expired, completed or not owned by this account.")
    return {
        "ok": True,
        "session_id": rows[0]["id"],
        "status": rows[0]["status"],
        "liveness_verified": False,
    }


@router.get("/status")
async def bioid_status(authorization: Optional[str] = Header(None)):
    claims = _authenticate(authorization)
    return {
        "ok": True,
        "user_id": claims["sub"],
        "service": "DarkmoorAI BioID",
        "stage": "capture_gate",
        "face_recognition_enabled": False,
        "liveness_enabled": False,
        "template_enrollment_enabled": False,
        "message": "BioID capture validation is available. Biometric identity verification is not yet activated.",
    }


@router.post("/capture-check")
async def bioid_capture_check(
    image: UploadFile = File(...),
    authorization: Optional[str] = Header(None),
):
    _authenticate(authorization)
    # Bounded read prevents unbounded in-memory upload consumption.
    raw = await image.read(MAX_BYTES + 1)
    result = _inspect_capture(raw, (image.content_type or "").lower())
    return {"ok": True, **result}
