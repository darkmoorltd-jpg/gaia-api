"""Tests for BioID temporal challenge completion and observation cleanup."""
import asyncio
import base64
import os
import unittest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException

from app.routers.bioid import complete_temporal_challenge
from app.services.bioid_observation_crypto import encrypt_observation


class BioIDTemporalCompletionTests(unittest.TestCase):
    SESSION = "00000000-0000-0000-0000-000000000123"
    CLAIMS = {"sub": "00000000-0000-0000-0000-000000000001"}
    KEY = base64.urlsafe_b64encode(b"z" * 32).decode()

    def _rows(self):
        # First two observations establish neutral/eyes-open calibration.
        signals = [
            (0.01, 0.05),
            (0.02, 0.04),
            (-0.25, 0.05),
            (-0.26, 0.04),
            (-0.24, 0.85),
            (-0.23, 0.10),
        ]
        rows = []
        for i, (yaw, blink) in enumerate(signals):
            stamp = datetime.fromtimestamp(1_798_000_000 + i * 0.2, tz=timezone.utc)
            ciphertext = encrypt_observation({
                "yaw_radians": yaw,
                "blink_score": blink,
                "face_count": 1,
                "model_id": "mediapipe-face-landmarker-float16-v1",
            })
            rows.append({
                "session_id": self.SESSION,
                "challenge_sequence": ["turn_head_left", "blink"],
                "session_status": "issued",
                "session_expires_at": "2026-12-27T15:00:00Z",
                "sequence_no": i,
                "received_at": stamp.isoformat(),
                "observation_ciphertext_hex": ciphertext.hex(),
                "model_id": "mediapipe-face-landmarker-float16-v1",
                "observation_set_digest": "a" * 64,
            })
        return rows

    @patch("app.routers.bioid._authenticate", return_value=CLAIMS)
    def test_valid_motion_only_marks_temporal_challenge(self, _auth):
        with patch.dict(os.environ, {"BIOID_OBSERVATION_ENCRYPTION_KEY": self.KEY}):
            rows = self._rows()
            final = [{
                "session_id": self.SESSION,
                "session_status": "completed",
                "temporal_challenge_verified": True,
                "completed_at": "2026-12-27T14:00:00Z",
            }]
            rpc = AsyncMock(side_effect=[rows, final])
            with patch("app.routers.bioid._bioid_rpc", rpc):
                result = asyncio.run(complete_temporal_challenge(
                    self.SESSION, "n" * 32, "Bearer test"
                ))

        self.assertTrue(result["temporal_challenge_verified"])
        self.assertEqual(result["verified_actions"], ["turn_head_left", "blink"])
        self.assertFalse(result["pad_evaluation_completed"])
        self.assertFalse(result["liveness_verified"])
        self.assertFalse(result["identity_verified"])
        self.assertTrue(result["observations_purged"])
        self.assertEqual(rpc.await_count, 2)
        final_payload = rpc.await_args_list[1].args[1]
        self.assertEqual(final_payload["p_expected_observation_set_digest"], "a" * 64)
        self.assertTrue(final_payload["p_temporal_passed"])

    @patch("app.routers.bioid._authenticate", return_value=CLAIMS)
    def test_invalid_motion_finalizes_failed_and_never_claims_liveness(self, _auth):
        with patch.dict(os.environ, {"BIOID_OBSERVATION_ENCRYPTION_KEY": self.KEY}):
            rows = self._rows()
            for row in rows:
                # Replace the encrypted data with a valid but stationary signal.
                row["observation_ciphertext_hex"] = encrypt_observation({
                    "yaw_radians": 0.01,
                    "blink_score": 0.05,
                    "face_count": 1,
                    "model_id": row["model_id"],
                }).hex()
            final = [{
                "session_id": self.SESSION,
                "session_status": "failed",
                "temporal_challenge_verified": False,
                "completed_at": "2026-12-27T14:00:00Z",
            }]
            rpc = AsyncMock(side_effect=[rows, final])
            with patch("app.routers.bioid._bioid_rpc", rpc):
                result = asyncio.run(complete_temporal_challenge(
                    self.SESSION, "n" * 32, "Bearer test"
                ))

        self.assertFalse(result["temporal_challenge_verified"])
        self.assertFalse(result["liveness_verified"])
        self.assertEqual(rpc.await_args_list[1].args[1]["p_temporal_passed"], False)

    @patch("app.routers.bioid._authenticate", return_value=CLAIMS)
    def test_empty_or_wrong_owner_session_is_rejected(self, _auth):
        with patch("app.routers.bioid._bioid_rpc", new_callable=AsyncMock, return_value=[]):
            with self.assertRaises(HTTPException) as err:
                asyncio.run(complete_temporal_challenge(
                    self.SESSION, "n" * 32, "Bearer test"
                ))
        self.assertEqual(err.exception.status_code, 409)

    @patch("app.routers.bioid._authenticate", return_value=CLAIMS)
    def test_missing_nonce_is_rejected(self, _auth):
        with self.assertRaises(HTTPException) as err:
            asyncio.run(complete_temporal_challenge(self.SESSION, None, "Bearer test"))
        self.assertEqual(err.exception.status_code, 400)


if __name__ == "__main__":
    unittest.main()
