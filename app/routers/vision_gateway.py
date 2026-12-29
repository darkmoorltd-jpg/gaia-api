"""Authenticated GAIA Vision Gateway endpoint for one evidence-bound frame."""
import io
import os

from fastapi import APIRouter, File, Form, Header, HTTPException, UploadFile
from PIL import Image

from app.services.auth import verify_supabase_token
from app.services.evidence_binding import load_bound_evidence_bytes, EvidenceBindingError
from app.services.visual_evidence import (
    extract_visual_evidence, VisionGatewayError, MAX_IMAGE_BYTES,
)

router = APIRouter(tags=["vision-gateway"])
ALLOWED_FORMATS = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}


def _user_id(authorization: str | None) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Sign in before analysing field evidence.")
    try:
        claims = verify_supabase_token(authorization.split(" ", 1)[1])
        return str(claims["sub"])
    except Exception:
        raise HTTPException(401, "Your session is invalid or expired.")


@router.post("/vision/evidence/extract")
async def extract_frame_evidence(
    file: UploadFile = File(...),
    case_id: str = Form(...),
    evidence_id: str = Form(...),
    view_tag: str = Form("unknown"),
    frame_index: int = Form(0),
    timestamp_ms: int | None = Form(None),
    crop_hint: str | None = Form(None),
    authorization: str = Header(None),
):
    """Return frame-linked visible observations, never a diagnosis."""
    owner = _user_id(authorization)
    raw = await file.read(MAX_IMAGE_BYTES + 1)
    if not raw or len(raw) > MAX_IMAGE_BYTES:
        raise HTTPException(413, "Evidence image is empty or exceeds the 15 MB limit.")
    try:
        image = Image.open(io.BytesIO(raw))
        image.verify()
        image = Image.open(io.BytesIO(raw))
        mime = ALLOWED_FORMATS.get((image.format or "").upper())
        if not mime:
            raise HTTPException(415, "Use a JPEG, PNG or WebP field image.")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(400, "The selected evidence image is invalid.")

    try:
        bound = load_bound_evidence_bytes(
            case_id=case_id, evidence_id=evidence_id,
            user_id=owner, uploaded_bytes=raw,
        )
    except EvidenceBindingError as exc:
        raise HTTPException(403, str(exc))

    try:
        return extract_visual_evidence(
            bound, mime_type=mime, view_tag=view_tag,
            frame_index=frame_index, timestamp_ms=timestamp_ms,
            crop_hint=crop_hint,
        )
    except VisionGatewayError as exc:
        raise HTTPException(502, str(exc))
    except RuntimeError:
        raise HTTPException(503, "GAIA visual evidence extraction is not configured.")
    except Exception as exc:
        print(f"[vision-gateway] provider failure: {type(exc).__name__}", flush=True)
        raise HTTPException(502, "GAIA could not extract visual evidence. Please try again.")
