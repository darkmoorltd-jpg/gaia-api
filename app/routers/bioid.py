"""DarkmoorAI BioID capture and temporal-challenge pipeline.

Raw images are processed in memory and are never persisted or logged. Derived
facial signals are encrypted before short-lived private-schema storage. This
module does not implement PAD, trusted camera attestation, face recognition,
or identity verification.
"""
import io
import os
import math
import secrets
import hashlib
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

import numpy as np
from PIL import Image, ImageStat, UnidentifiedImageError
from fastapi import APIRouter, File, Form, Header, HTTPException, UploadFile
from pydantic import BaseModel, Field

from app.services.auth import verify_supabase_token
from app.services.bioid_landmarks import extract_landmark_signals, LandmarkUnavailable, LandmarkRejected
from app.services.bioid_observation_crypto import encrypt_observation, decrypt_observation, ObservationEncryptionUnavailable
from app.services.bioid_temporal import FaceObservation, evaluate_temporal_challenge
from app.services.bioid_play_integrity import (\n    build_bioid_request_hash, decode_and_verify_play_integrity,\n    PlayIntegrityUnavailable, PlayIntegrityRejected,\n)

router = APIRouter(prefix="/bioid", tags=["DarkmoorAI BioID"])

SUPABASE_URL = os.environ.get("SUPABASE_URL", "https://pxvtvuwlpzwlkdoxjrep.supabase.co").rstrip("/")
SUPABASE_SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")
BIOID_CONSENT_VERSION = os.environ.get("BIOID_CONSENT_VERSION", "")


class LivenessSessionRequest(BaseModel):
    consent_confirmed: bool
    consent_version: str


class AndroidIntegrityTokenRequest(BaseModel):
    integrity_token: str = Field(min_length=20, max_length=20000)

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
    claims = _authenticate(authorization)
    if body.consent_confirmed is not True:
        raise HTTPException(400, "Explicit BioID processing consent is required.")
    if not BIOID_CONSENT_VERSION:
        raise HTTPException(503, "BioID consent version is not configured; session creation is disabled.")
    if body.consent_version != BIOID_CONSENT_VERSION:
        raise HTTPException(409, "The BioID consent notice has changed. Review the current notice before continuing.")

    user_id = claims["sub"]
    nonce = secrets.token_urlsafe(32)
    nonce_hash = hashlib.sha256(nonce.encode("utf-8")).hexdigest()
    choices = ["turn_head_left", "turn_head_right", "blink"]
    challenge_sequence = secrets.SystemRandom().sample(choices, k=2)
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(seconds=90)
    rows = await _bioid_rpc("bioid_create_liveness_session", {
        "p_farmer_id": user_id,
        "p_challenge_sequence": challenge_sequence,
        "p_nonce_hash_hex": nonce_hash,
        "p_issued_at": now.isoformat(),
        "p_expires_at": expires_at.isoformat(),
        "p_consent_version": BIOID_CONSENT_VERSION,
        "p_consented_at": now.isoformat(),
    })
    if not rows:
        raise HTTPException(503, "Unable to create a BioID liveness session.")
    saved = rows[0]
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


@router.post("/liveness-sessions/{session_id}/frames")
async def submit_live_frame(
    session_id: str,
    sequence_no: int = Form(...),
    frame: UploadFile = File(...),
    x_bioid_nonce: Optional[str] = Header(None, alias="X-BioID-Nonce"),
    authorization: Optional[str] = Header(None),
):
    """Accept one frame and persist only encrypted server-derived observations.

    Raw image bytes are discarded. Ciphertext is stored in the private BioID
    schema. This is not trusted camera attestation, PAD, or liveness verification.
    """
    claims = _authenticate(authorization)
    try:
        parsed_session_id = str(uuid.UUID(session_id))
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(400, "Invalid liveness session identifier.")
    if not x_bioid_nonce or len(x_bioid_nonce) < 20 or len(x_bioid_nonce) > 128:
        raise HTTPException(400, "A valid session nonce is required.")
    if sequence_no < 0 or sequence_no > 59:
        raise HTTPException(422, "Frame sequence must be between 0 and 59.")

    raw = b""
    try:
        raw = await frame.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise HTTPException(413, "Each live frame must be 5 MB or smaller.")
        result = _inspect_capture(raw, (frame.content_type or "").lower())
        try:
            landmark_signals = extract_landmark_signals(raw)
        except LandmarkUnavailable:
            raise HTTPException(503, "BioID landmark intelligence is unavailable.")
        except LandmarkRejected:
            raise HTTPException(422, "The frame did not produce reliable facial landmark signals.")
        if landmark_signals["face_count"] != 1:
            raise HTTPException(422, "Exactly one face is required for landmark analysis.")
        # Derived biometric signals are encrypted before crossing the database boundary.
        # The encryption key is mandatory; fail closed when it is absent or invalid.
        try:
            observation_ciphertext = encrypt_observation({
                "yaw_radians": landmark_signals["yaw_radians"],
                "blink_score": landmark_signals["blink_score"],
                "face_count": landmark_signals["face_count"],
                "model_id": landmark_signals["model_id"],
            })
        except ObservationEncryptionUnavailable:
            raise HTTPException(503, "BioID secure observation storage is not configured.")
        del landmark_signals
        frame_digest = hashlib.sha256(raw).hexdigest()
    finally:
        await frame.close()
        del raw

    nonce_hash = hashlib.sha256(x_bioid_nonce.encode("utf-8")).hexdigest()
    rows = await _bioid_rpc("bioid_record_live_frame", {
        "p_session_id": parsed_session_id,
        "p_farmer_id": claims["sub"],
        "p_nonce_hash_hex": nonce_hash,
        "p_sequence_no": sequence_no,
        "p_frame_digest_hex": frame_digest,
        "p_observation_ciphertext_hex": observation_ciphertext.hex(),
        "p_model_id": "mediapipe-face-landmarker-float16-v1",
    })
    if not rows:
        raise HTTPException(409, "Frame rejected: session, sequence, expiry or replay check failed.")
    receipt = rows[0]
    return {
        "ok": True,
        "session_id": receipt["session_id"],
        "sequence_no": receipt["accepted_sequence_no"],
        "frames_received": receipt["frame_count"],
        "server_received_at": receipt["received_at"],
        "session_expires_at": receipt["session_expires_at"],
        "face_count": result["face_count"],
        "capture_preflight_passed": True,
        "landmark_extraction_completed": True,
        "encrypted_observation_stored": True,
        "observation_encrypted_at_rest": True,
        "observation_retention": "session-scoped; purged on completion or by one-minute expiry sweep",
        "frame_retained": False,
        "pad_evaluation_completed": False,
        "temporal_challenge_verified": False,
        "liveness_verified": False,
        "identity_verified": False,
        "message": "Frame receipt recorded. Camera authenticity, temporal actions and presentation attacks are not yet evaluated.",
    }


@router.post("/liveness-sessions/{session_id}/complete")
async def complete_temporal_challenge(
    session_id: str,
    x_bioid_nonce: Optional[str] = Header(None, alias="X-BioID-Nonce"),
    authorization: Optional[str] = Header(None),
):
    """Evaluate server-derived temporal signals, then atomically finalize and purge them.

    A pass means only that the observed landmark signals matched the issued
    action sequence. It is not PAD, trusted camera capture, liveness proof,
    face recognition, or identity verification.
    """
    claims = _authenticate(authorization)
    try:
        parsed_session_id = str(uuid.UUID(session_id))
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(400, "Invalid liveness session identifier.")
    if not x_bioid_nonce or len(x_bioid_nonce) < 20 or len(x_bioid_nonce) > 128:
        raise HTTPException(400, "A valid session nonce is required.")

    nonce_hash = hashlib.sha256(x_bioid_nonce.encode("utf-8")).hexdigest()
    rows = await _bioid_rpc("bioid_get_temporal_observations", {
        "p_session_id": parsed_session_id,
        "p_farmer_id": claims["sub"],
        "p_nonce_hash_hex": nonce_hash,
    })
    if not rows:
        raise HTTPException(409, "Session is unavailable, expired, or has no usable observations.")

    first = rows[0]
    digest = first["observation_set_digest"]
    challenge = first["challenge_sequence"]
    observations = []
    evaluation_error = None

    try:
        for expected_sequence, row in enumerate(rows):
            if int(row["sequence_no"]) != expected_sequence:
                raise ValueError("frame sequence is not contiguous")
            if row["session_id"] != parsed_session_id:
                raise ValueError("observation session binding mismatch")
            if row["observation_set_digest"] != digest:
                raise ValueError("observation set changed during retrieval")
            if row["challenge_sequence"] != challenge:
                raise ValueError("challenge sequence changed during retrieval")
            if row["model_id"] != "mediapipe-face-landmarker-float16-v1":
                raise ValueError("unexpected landmark model")
            ciphertext = bytes.fromhex(row["observation_ciphertext_hex"])
            signal = decrypt_observation(ciphertext)
            if signal.get("model_id") != row["model_id"] or signal.get("face_count") != 1:
                raise ValueError("observation provenance or face count mismatch")
            received = datetime.fromisoformat(row["received_at"].replace("Z", "+00:00"))
            if received.tzinfo is None:
                raise ValueError("database receipt timestamp has no timezone")
            timestamp_ms = int(round(received.timestamp() * 1000))
            observations.append(FaceObservation(
                timestamp_ms=timestamp_ms,
                face_count=signal["face_count"],
                yaw_delta=signal["yaw_radians"],
                blink_score=signal["blink_score"],
            ))
        evaluation = evaluate_temporal_challenge(observations, challenge)
    except ObservationEncryptionUnavailable:
        # Keep the session fail-closed; the short TTL purge remains the fallback.
        raise HTTPException(503, "BioID observation decryption is unavailable.")
    except Exception:
        evaluation_error = "invalid_or_unreadable_observation"
        from app.services.bioid_temporal import TemporalEvaluation
        evaluation = TemporalEvaluation(False, (), evaluation_error)

    finalized = await _bioid_rpc("bioid_finalize_temporal_challenge", {
        "p_session_id": parsed_session_id,
        "p_farmer_id": claims["sub"],
        "p_nonce_hash_hex": nonce_hash,
        "p_expected_observation_set_digest": digest,
        "p_temporal_passed": evaluation.passed,
        "p_verified_actions": list(evaluation.verified_actions),
    })
    if not finalized:
        raise HTTPException(409, "Session changed during evaluation or could not be finalized.")

    outcome = finalized[0]
    return {
        "ok": True,
        "session_id": outcome["session_id"],
        "session_status": outcome["session_status"],
        "temporal_challenge_verified": bool(outcome["temporal_challenge_verified"]),
        "verified_actions": list(evaluation.verified_actions),
        "evaluation_reason": evaluation.reason,
        "observations_purged": True,
        "pad_evaluation_completed": False,
        "liveness_verified": False,
        "identity_verified": False,
        "message": (
            "The requested motion sequence matched the server-derived facial signals. "
            "Presentation attacks and camera authenticity remain unverified."
            if evaluation.passed else
            "The temporal challenge did not pass. This result does not establish identity."
        ),
    }


@router.post("/liveness-sessions/{session_id}/capture")
async def submit_liveness_capture(
    session_id: str,
    frames: list[UploadFile] = File(...),
    x_bioid_nonce: Optional[str] = Header(None, alias="X-BioID-Nonce"),
    authorization: Optional[str] = Header(None),
):
    """Validate an ephemeral frame batch and atomically consume one attempt.

    This endpoint is deliberately fail-closed: it does not claim that the
    requested head/blink actions occurred and cannot mark liveness as verified.
    Frames are processed in memory and discarded; no PAD model is wired yet.
    """
    claims = _authenticate(authorization)
    try:
        parsed_session_id = str(uuid.UUID(session_id))
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(400, "Invalid liveness session identifier.")

    if not x_bioid_nonce or len(x_bioid_nonce) < 20 or len(x_bioid_nonce) > 128:
        raise HTTPException(400, "A valid session nonce is required.")
    if len(frames) < 2 or len(frames) > 8:
        raise HTTPException(422, "Submit between 2 and 8 ordered capture frames.")

    total_bytes = 0
    exact_digests = set()
    ordered_frame_digests = []
    accepted_frames = []
    try:
        for index, upload in enumerate(frames):
            raw = await upload.read(MAX_BYTES + 1)
            total_bytes += len(raw)
            if total_bytes > 15 * 1024 * 1024:
                raise HTTPException(413, "Capture batch exceeds the 15 MB limit.")
            digest = hashlib.sha256(raw).hexdigest()
            if digest in exact_digests:
                raise HTTPException(422, "Duplicate frame detected. Capture a fresh sequence.")
            exact_digests.add(digest)
            ordered_frame_digests.append(digest)
            result = _inspect_capture(raw, (upload.content_type or "").lower())
            accepted_frames.append({
                "frame_index": index,
                "face_count": result["face_count"],
                "image_width": result["image_width"],
                "image_height": result["image_height"],
                "brightness_score": result["brightness_score"],
                "contrast_score": result["contrast_score"],
            })
            # Do not retain raw image bytes after per-frame inspection.
            del raw
    finally:
        # Close every upload even if a later frame fails validation.
        for upload in frames:
            await upload.close()

    nonce_hash = hashlib.sha256(x_bioid_nonce.encode("utf-8")).hexdigest()
    capture_digest = hashlib.sha256("|".join(ordered_frame_digests).encode("ascii")).hexdigest()
    rows = await _bioid_rpc("bioid_consume_liveness_attempt", {
        "p_session_id": parsed_session_id,
        "p_farmer_id": claims["sub"],
        "p_nonce_hash_hex": nonce_hash,
        "p_capture_digest_hex": capture_digest,
    })
    if not rows:
        raise HTTPException(409, "Capture session is invalid, expired, cancelled or out of attempts.")

    session = rows[0]
    return {
        "ok": True,
        "session_id": session["id"],
        "session_status": session["status"],
        "capture_preflight_passed": True,
        "frames_received": len(accepted_frames),
        "frames": accepted_frames,
        "challenge_sequence": session["challenge_sequence"],
        "attempts_remaining": max(0, session["max_attempts"] - session["attempt_count"]),
        "frames_retained": False,
        "exact_batch_replay_guard": "enabled",
        "pad_evaluation_completed": False,
        "challenge_actions_verified": False,
        "liveness_verified": False,
        "identity_verified": False,
        "next_step": "pad_and_temporal_verification_not_configured",
        "message": "Capture quality passed. Motion, replay resistance and presentation-attack detection have not been verified.",
    }




@router.get("/liveness-sessions/{session_id}/android-attestation/challenge")
async def get_android_attestation_challenge(
    session_id: str,
    x_bioid_nonce: Optional[str] = Header(None, alias="X-BioID-Nonce"),
    authorization: Optional[str] = Header(None),
):
    """Return the Standard Integrity requestHash bound to this user's session."""
    claims = _authenticate(authorization)
    try:
        parsed_session_id = str(uuid.UUID(session_id))
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(400, "Invalid liveness session identifier.")
    if not x_bioid_nonce or not 20 <= len(x_bioid_nonce) <= 128:
        raise HTTPException(400, "A valid session nonce is required.")
    nonce_hash = hashlib.sha256(x_bioid_nonce.encode("utf-8")).hexdigest()
    rows = await _bioid_rpc("bioid_get_android_attestation_context", {
        "p_session_id": parsed_session_id,
        "p_farmer_id": claims["sub"],
        "p_nonce_hash_hex": nonce_hash,
    })
    if not rows:
        raise HTTPException(404, "Active BioID session not found.")
    request_hash = build_bioid_request_hash(
        user_id=claims["sub"],
        session_id=parsed_session_id,
        nonce_hash_hex=nonce_hash,
    )
    return {
        "ok": True,
        "provider": "google_play_integrity_standard",
        "request_hash": request_hash,
        "expires_at": rows[0]["expires_at"],
        "challenge_sequence": rows[0]["challenge_sequence"],
        "liveness_verified": False,
        "identity_verified": False,
        "message": "Use this exact requestHash in the Android Standard Integrity token request. This challenge does not itself verify the device.",
    }


@router.post("/liveness-sessions/{session_id}/android-attestation")
async def verify_android_attestation(
    session_id: str,
    body: AndroidIntegrityTokenRequest,
    x_bioid_nonce: Optional[str] = Header(None, alias="X-BioID-Nonce"),
    authorization: Optional[str] = Header(None),
):
    """Decode and validate the opaque Android Standard Integrity token on server."""
    claims = _authenticate(authorization)
    try:
        parsed_session_id = str(uuid.UUID(session_id))
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(400, "Invalid liveness session identifier.")
    if not x_bioid_nonce or not 20 <= len(x_bioid_nonce) <= 128:
        raise HTTPException(400, "A valid session nonce is required.")
    nonce_hash = hashlib.sha256(x_bioid_nonce.encode("utf-8")).hexdigest()
    rows = await _bioid_rpc("bioid_get_android_attestation_context", {
        "p_session_id": parsed_session_id,
        "p_farmer_id": claims["sub"],
        "p_nonce_hash_hex": nonce_hash,
    })
    if not rows:
        raise HTTPException(404, "Active BioID session not found.")
    expected_hash = build_bioid_request_hash(
        user_id=claims["sub"],
        session_id=parsed_session_id,
        nonce_hash_hex=nonce_hash,
    )
    try:
        result = decode_and_verify_play_integrity(
            body.integrity_token,
            expected_request_hash=expected_hash,
        )
    except PlayIntegrityUnavailable:
        raise HTTPException(503, "Android platform attestation is not configured or temporarily unavailable.")
    except PlayIntegrityRejected as exc:
        raise HTTPException(403, str(exc))

    token_digest = hashlib.sha256(body.integrity_token.encode("utf-8")).hexdigest()
    recorded = await _bioid_rpc("bioid_record_android_attestation", {
        "p_session_id": parsed_session_id,
        "p_farmer_id": claims["sub"],
        "p_nonce_hash_hex": nonce_hash,
        "p_token_digest_hex": token_digest,
        "p_request_hash": result.request_hash,
        "p_package_name": result.package_name,
        "p_certificate_sha256_digest": result.certificate_sha256_digest,
        "p_app_recognition_verdict": result.app_recognition_verdict,
        "p_device_recognition_verdict": list(result.device_recognition_verdict),
        "p_app_licensing_verdict": result.app_licensing_verdict,
        "p_provider_timestamp_ms": result.timestamp_ms,
    })
    if not recorded:
        raise HTTPException(409, "Attestation was already used or the BioID session is no longer valid.")
    return {
        "ok": True,
        "session_id": parsed_session_id,
        "attestation_id": recorded[0]["attestation_id"],
        "provider": "google_play_integrity_standard",
        "platform_integrity_verified": True,
        "app_recognition_verdict": result.app_recognition_verdict,
        "device_recognition_verdict": list(result.device_recognition_verdict),
        "app_licensing_verdict": result.app_licensing_verdict,
        "trusted_camera_capture": False,
        "pad_evaluation_completed": False,
        "liveness_verified": False,
        "identity_verified": False,
        "message": "Android app/device integrity signals were verified and bound to this BioID session. Camera provenance, PAD and identity remain unverified.",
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
