"""Tests for BioID capture gate; no real faces or biometric data are used."""
import io
import asyncio
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image
from fastapi import HTTPException

from app.routers.bioid import _inspect_capture, create_liveness_session, LivenessSessionRequest


def synthetic_png():
    # High-detail synthetic texture, not a human face.
    rng = np.random.default_rng(42)
    pixels = rng.integers(30, 220, size=(480, 480, 3), dtype=np.uint8)
    image = Image.fromarray(pixels, "RGB")
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()


class BioIDCaptureGateTests(unittest.TestCase):
    def test_wrong_mime_rejected(self):
        with self.assertRaises(HTTPException) as err:
            _inspect_capture(synthetic_png(), "image/jpeg")
        self.assertEqual(err.exception.status_code, 415)

    def test_too_small_image_rejected(self):
        buf = io.BytesIO()
        Image.new("RGB", (100, 100), "white").save(buf, format="PNG")
        with self.assertRaises(HTTPException) as err:
            _inspect_capture(buf.getvalue(), "image/png")
        self.assertEqual(err.exception.status_code, 422)

    def test_non_image_rejected(self):
        with self.assertRaises(HTTPException):
            _inspect_capture(b"not an image", "image/png")


    def test_liveness_session_requires_explicit_consent(self):
        from unittest.mock import patch
        with patch("app.routers.bioid._authenticate", return_value={"sub": "00000000-0000-0000-0000-000000000001"}):
            with self.assertRaises(HTTPException) as err:
                asyncio.run(create_liveness_session(LivenessSessionRequest(consent_confirmed=False, consent_version="test-v1"), "Bearer test"))
        self.assertEqual(err.exception.status_code, 400)

    @patch("cv2.CascadeClassifier")
    def test_no_face_rejected(self, detector):
        import cv2
        detector.return_value.empty.return_value = False
        detector.return_value.detectMultiScale.return_value = ()
        with self.assertRaises(HTTPException) as err:
            _inspect_capture(synthetic_png(), "image/png")
        self.assertEqual(err.exception.status_code, 422)

    @patch("cv2.CascadeClassifier")
    def test_multiple_faces_rejected(self, detector):
        detector.return_value.empty.return_value = False
        detector.return_value.detectMultiScale.return_value = (
            (100, 100, 120, 120), (250, 100, 120, 120)
        )
        with self.assertRaises(HTTPException) as err:
            _inspect_capture(synthetic_png(), "image/png")
        self.assertEqual(err.exception.status_code, 422)

    @patch("cv2.CascadeClassifier")
    def test_single_face_capture_passes_but_is_not_identity_verified(self, detector):
        detector.return_value.empty.return_value = False
        detector.return_value.detectMultiScale.return_value = ((150, 100, 180, 180),)
        result = _inspect_capture(synthetic_png(), "image/png")
        self.assertTrue(result["capture_accepted"])
        self.assertFalse(result["liveness_verified"])
        self.assertFalse(result["identity_verified"])
        self.assertFalse(result["biometric_enrollment_completed"])
        self.assertFalse(result["image_retained"])


if __name__ == "__main__":
    unittest.main()
