"""DarkmoorAI BioID capture gate.

This module performs face-presence and capture-quality checks only. It does NOT
perform identity recognition, liveness/PAD, or prove that a face belongs to a
person. Images are processed in memory and are never persisted or logged.
"""
import io
import math
from typing import Optional

import numpy as np
from PIL import Image, ImageStat, UnidentifiedImageError
from fastapi import APIRouter, File, Header, HTTPException, UploadFile

from app.services.auth import verify_supabase_token

router = APIRouter(prefix="/bioid", tags=["DarkmoorAI BioID"])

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
