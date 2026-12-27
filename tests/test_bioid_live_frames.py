"""Tests for nonce-bound BioID live-frame intake."""
import asyncio
import io
import unittest
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from starlette.datastructures import Headers, UploadFile

from app.routers.bioid import submit_live_frame


def upload(payload=b"frame"):
    return UploadFile(
        filename="frame.png",
        file=io.BytesIO(payload),
        headers=Headers({"content-type": "image/png"}),
    )


class BioIDLiveFrameTests(unittest.TestCase):
    SESSION = "00000000-0000-0000-0000-000000000123"
    CLAIMS = {"sub": "00000000-0000-0000-0000-000000000001"}

    @patch("app.routers.bioid._authenticate", return_value=CLAIMS)
    def test_missing_nonce_rejected(self, _auth):
        with self.assertRaises(HTTPException) as err:
            asyncio.run(submit_live_frame(self.SESSION, 0, upload(), None, "Bearer test"))
        self.assertEqual(err.exception.status_code, 400)

    @patch("app.routers.bioid._authenticate", return_value=CLAIMS)
    def test_sequence_bounds_enforced(self, _auth):
        with self.assertRaises(HTTPException) as err:
            asyncio.run(submit_live_frame(self.SESSION, 60, upload(), "n" * 32, "Bearer test"))
        self.assertEqual(err.exception.status_code, 422)

    @patch("app.routers.bioid.encrypt_observation", return_value=b"x" * 64)
    @patch("app.routers.bioid._bioid_rpc", new_callable=AsyncMock, return_value=[{
        "session_id": SESSION,
        "accepted_sequence_no": 0,
        "received_at": "2026-12-27T13:00:00Z",
        "frame_count": 1,
        "session_expires_at": "2026-12-27T13:01:30Z",
    }])
    @patch("app.routers.bioid.extract_landmark_signals", return_value={"face_count": 1, "yaw_radians": 0.1, "blink_score": 0.0, "landmark_count": 478, "model_id": "test"})
    @patch("app.routers.bioid._inspect_capture", return_value={"face_count": 1})
    @patch("app.routers.bioid._authenticate", return_value=CLAIMS)
    def test_frame_receipt_never_claims_liveness(self, _auth, _inspect, _landmarks, rpc, _encrypt):
        result = asyncio.run(submit_live_frame(
            self.SESSION, 0, upload(b"frame-0"), "n" * 32, "Bearer test"
        ))
        self.assertEqual(result["sequence_no"], 0)
        self.assertEqual(result["frames_received"], 1)
        self.assertTrue(result["landmark_extraction_completed"])
        self.assertTrue(result["encrypted_observation_stored"])
        self.assertTrue(result["observation_encrypted_at_rest"])
        self.assertEqual(result["frame_retained"], False)
        self.assertFalse(result["pad_evaluation_completed"])
        self.assertFalse(result["temporal_challenge_verified"])
        self.assertFalse(result["liveness_verified"])
        self.assertFalse(result["identity_verified"])
        rpc.assert_awaited_once()
        payload = rpc.await_args.args[1]
        self.assertEqual(payload["p_sequence_no"], 0)
        self.assertEqual(len(payload["p_frame_digest_hex"]), 64)
        self.assertEqual(len(payload["p_nonce_hash_hex"]), 64)
        self.assertEqual(payload["p_observation_ciphertext_hex"], (b"x" * 64).hex())
        self.assertEqual(payload["p_model_id"], "mediapipe-face-landmarker-float16-v1")

    @patch("app.routers.bioid._authenticate", return_value=CLAIMS)
    def test_upload_closed_when_validation_fails(self, _auth):
        frame = upload(b"bad")
        with patch("app.routers.bioid._inspect_capture", side_effect=HTTPException(415, "bad image")):
            with self.assertRaises(HTTPException):
                asyncio.run(submit_live_frame(
                    self.SESSION, 0, frame, "n" * 32, "Bearer test"
                ))
        self.assertTrue(frame.file.closed)


if __name__ == "__main__":
    unittest.main()
