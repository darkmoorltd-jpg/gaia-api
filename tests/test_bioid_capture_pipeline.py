"""Tests for the fail-closed BioID capture intake protocol."""
import asyncio
import io
import unittest
from unittest.mock import AsyncMock, patch
from starlette.datastructures import Headers, UploadFile
from fastapi import HTTPException

from app.routers.bioid import submit_liveness_capture


def upload(payload: bytes):
    return UploadFile(
        filename="frame.png",
        file=io.BytesIO(payload),
        headers=Headers({"content-type": "image/png"}),
    )


class BioIDCapturePipelineTests(unittest.TestCase):
    SESSION = "00000000-0000-0000-0000-000000000123"
    CLAIMS = {"sub": "00000000-0000-0000-0000-000000000001"}

    @patch("app.routers.bioid._authenticate", return_value=CLAIMS)
    def test_missing_nonce_rejected(self, _auth):
        with self.assertRaises(HTTPException) as err:
            asyncio.run(submit_liveness_capture(self.SESSION, [upload(b"a"), upload(b"b")], None, "Bearer test"))
        self.assertEqual(err.exception.status_code, 400)

    @patch("app.routers.bioid._bioid_rpc", new_callable=AsyncMock)
    @patch("app.routers.bioid._inspect_capture", return_value={
        "face_count": 1, "image_width": 400, "image_height": 400,
        "brightness_score": 120.0, "contrast_score": 35.0,
    })
    @patch("app.routers.bioid._authenticate", return_value=CLAIMS)
    def test_duplicate_frames_rejected_before_attempt_consumption(self, _auth, _inspect, rpc):
        with self.assertRaises(HTTPException) as err:
            asyncio.run(submit_liveness_capture(self.SESSION, [upload(b"same"), upload(b"same")], "n" * 32, "Bearer test"))
        self.assertEqual(err.exception.status_code, 422)
        rpc.assert_not_awaited()

    @patch("app.routers.bioid._bioid_rpc", new_callable=AsyncMock, return_value=[{
        "id": SESSION, "status": "issued",
        "challenge_sequence": ["turn_head_left", "blink"],
        "attempt_count": 1, "max_attempts": 3,
    }])
    @patch("app.routers.bioid._inspect_capture", return_value={
        "face_count": 1, "image_width": 400, "image_height": 400,
        "brightness_score": 120.0, "contrast_score": 35.0,
    })
    @patch("app.routers.bioid._authenticate", return_value=CLAIMS)
    def test_capture_is_pending_not_liveness_verified(self, _auth, _inspect, rpc):
        result = asyncio.run(submit_liveness_capture(
            self.SESSION, [upload(b"frame-one"), upload(b"frame-two")],
            "n" * 32, "Bearer test",
        ))
        self.assertTrue(result["capture_preflight_passed"])
        self.assertFalse(result["pad_evaluation_completed"])
        self.assertFalse(result["challenge_actions_verified"])
        self.assertFalse(result["liveness_verified"])
        self.assertFalse(result["identity_verified"])
        self.assertEqual(result["next_step"], "pad_and_temporal_verification_not_configured")
        rpc.assert_awaited_once()
        payload = rpc.await_args.args[1]
        self.assertEqual(len(payload["p_capture_digest_hex"]), 64)
        self.assertEqual(len(payload["p_nonce_hash_hex"]), 64)


    @patch("app.routers.bioid._bioid_rpc", new_callable=AsyncMock, return_value=[])
    @patch("app.routers.bioid._inspect_capture", return_value={
        "face_count": 1, "image_width": 400, "image_height": 400,
        "brightness_score": 120.0, "contrast_score": 35.0,
    })
    @patch("app.routers.bioid._authenticate", return_value=CLAIMS)
    def test_replayed_batch_is_rejected_by_database_guard(self, _auth, _inspect, rpc):
        with self.assertRaises(HTTPException) as err:
            asyncio.run(submit_liveness_capture(
                self.SESSION, [upload(b"fresh-one"), upload(b"fresh-two")],
                "n" * 32, "Bearer test",
            ))
        self.assertEqual(err.exception.status_code, 409)
        rpc.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
