"""Pinned MediaPipe Face Landmarker adapter.

Extracts per-frame geometry signals only. This module does not perform PAD,
camera attestation, face recognition, or identity verification. Signals are
returned to the caller for immediate processing and must not be logged.
"""
import math
import os
import threading
from pathlib import Path

import numpy as np
from PIL import Image, UnidentifiedImageError

MODEL_PATH = os.getenv("BIOID_LANDMARK_MODEL_PATH", "/opt/darkmoorai/models/face_landmarker.task")
MODEL_SHA256 = "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff"
MODEL_ID = "mediapipe-face-landmarker-float16-v1"
_lock = threading.Lock()
_detector = None


class LandmarkUnavailable(RuntimeError):
    pass


class LandmarkRejected(ValueError):
    pass


def _load_detector():
    global _detector
    if _detector is not None:
        return _detector
    with _lock:
        if _detector is not None:
            return _detector
        path = Path(MODEL_PATH)
        if not path.is_file():
            raise LandmarkUnavailable("BioID landmark model is not installed.")
        import hashlib
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != MODEL_SHA256:
            raise LandmarkUnavailable("BioID landmark model checksum mismatch.")
        try:
            import mediapipe as mp
            from mediapipe.tasks import python
            from mediapipe.tasks.python import vision
            options = vision.FaceLandmarkerOptions(
                base_options=python.BaseOptions(model_asset_path=str(path)),
                running_mode=vision.RunningMode.IMAGE,
                num_faces=2,
                output_face_blendshapes=True,
                output_facial_transformation_matrixes=True,
            )
            _detector = (vision.FaceLandmarker.create_from_options(options), mp)
        except Exception as exc:
            raise LandmarkUnavailable("BioID landmark runtime failed to initialize.") from exc
    return _detector


def _read_blendshape_scores(categories):
    scores = {}
    for category in categories or []:
        name = getattr(category, "category_name", None)
        score = getattr(category, "score", None)
        if name and isinstance(score, (int, float)) and math.isfinite(score):
            scores[name] = float(score)
    left = scores.get("eyeBlinkLeft")
    right = scores.get("eyeBlinkRight")
    if left is None or right is None:
        raise LandmarkRejected("Required eye blendshape signals are missing.")
    return (left + right) / 2.0


def _yaw_from_matrix(matrix):
    values = np.asarray(matrix, dtype=np.float64)
    if values.shape != (4, 4) or not np.isfinite(values).all():
        raise LandmarkRejected("Invalid facial transformation matrix.")
    rotation = values[:3, :3]
    yaw = math.atan2(
        -float(rotation[2, 0]),
        math.sqrt(float(rotation[0, 0]) ** 2 + float(rotation[1, 0]) ** 2),
    )
    if not math.isfinite(yaw) or abs(yaw) > math.pi:
        raise LandmarkRejected("Invalid head-pose estimate.")
    return yaw


def extract_landmark_signals(raw_image: bytes) -> dict:
    """Run server-side inference on one image; never persists the input or output."""
    if not raw_image:
        raise LandmarkRejected("Empty frame.")
    detector, mp = _load_detector()
    try:
        with Image.open(__import__("io").BytesIO(raw_image)) as source:
            rgb = np.asarray(source.convert("RGB"), dtype=np.uint8)
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise LandmarkRejected("Frame cannot be decoded.") from exc

    try:
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        result = detector.detect(image)
    except Exception as exc:
        raise LandmarkUnavailable("BioID landmark inference failed.") from exc

    faces = getattr(result, "face_landmarks", None) or []
    if len(faces) != 1:
        raise LandmarkRejected("Landmarker did not detect exactly one face.")
    matrices = getattr(result, "facial_transformation_matrixes", None) or []
    if len(matrices) != 1:
        raise LandmarkRejected("Head-pose matrix is unavailable.")
    blendshape_sets = getattr(result, "face_blendshapes", None) or []
    if len(blendshape_sets) != 1:
        raise LandmarkRejected("Eye blendshape output is unavailable.")

    return {
        "face_count": 1,
        "yaw_radians": _yaw_from_matrix(matrices[0]),
        "blink_score": _read_blendshape_scores(blendshape_sets[0]),
        "landmark_count": len(faces[0]),
        "model_id": MODEL_ID,
    }
