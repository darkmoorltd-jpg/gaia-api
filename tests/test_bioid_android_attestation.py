import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException

from app.routers.bioid import (
    AndroidIntegrityTokenRequest,
    get_android_attestation_challenge,
    verify_android_attestation,
)
from app.services.bioid_play_integrity import PlayIntegrityResult


class BioIDAndroidAttestationRouteTests(unittest.TestCase):
    SESSION = "00000000-0000-0000-0000-000000000123"
    CLAIMS = {"sub": "00000000-0000-0000-0000-000000000001"}
    NONCE = "n" * 32

    @patch("app.routers.bioid._authenticate", return_value=CLAIMS)
    def test_challenge_is_bound_to_owned_session(self, _auth):
        rpc = AsyncMock(return_value=[{
            "session_id": self.SESSION,
            "farmer_id": self.CLAIMS["sub"],
            "challenge_sequence": ["blink", "turn_head_left"],
            "expires_at": "2026-12-27T14:01:30Z",
            "status": "issued",
        }])
        with patch("app.routers.bioid._bioid_rpc", rpc):
            result = asyncio.run(get_android_attestation_challenge(
                self.SESSION, self.NONCE, "Bearer test"
            ))
        self.assertEqual(len(result["request_hash"]), 43)
        self.assertEqual(result["provider"], "google_play_integrity_standard")
        self.assertFalse(result["liveness_verified"])
        rpc.assert_awaited_once()
        self.assertEqual(rpc.await_args.args[0], "bioid_get_android_attestation_context")

    @patch("app.routers.bioid._authenticate", return_value=CLAIMS)
    def test_missing_nonce_is_rejected_before_database_lookup(self, _auth):
        rpc = AsyncMock()
        with patch("app.routers.bioid._bioid_rpc", rpc):
            with self.assertRaises(HTTPException) as err:
                asyncio.run(get_android_attestation_challenge(
                    self.SESSION, None, "Bearer test"
                ))
        self.assertEqual(err.exception.status_code, 400)
        rpc.assert_not_awaited()

    @patch("app.routers.bioid._authenticate", return_value=CLAIMS)
    def test_challenge_rejects_missing_session_or_wrong_nonce(self, _auth):
        with patch("app.routers.bioid._bioid_rpc", new_callable=AsyncMock, return_value=[]):
            with self.assertRaises(HTTPException) as err:
                asyncio.run(get_android_attestation_challenge(
                    self.SESSION, self.NONCE, "Bearer test"
                ))
        self.assertEqual(err.exception.status_code, 404)

    @patch("app.routers.bioid._authenticate", return_value=CLAIMS)
    def test_verified_google_payload_is_recorded_once(self, _auth):
        context = [{
            "session_id": self.SESSION,
            "challenge_sequence": ["blink", "turn_head_left"],
            "expires_at": "2026-12-27T14:01:30Z",
            "status": "issued",
        }]
        saved = [{
            "attestation_id": "00000000-0000-0000-0000-000000000777",
            "session_id": self.SESSION,
            "verified_at": "2026-12-27T14:00:00Z",
        }]
        rpc = AsyncMock(side_effect=[context, saved])
        result_obj = PlayIntegrityResult(
            package_name="com.darkmoor.gaia_agent",
            certificate_sha256_digest="cert-digest",
            app_recognition_verdict="PLAY_RECOGNIZED",
            device_recognition_verdict=("MEETS_DEVICE_INTEGRITY",),
            app_licensing_verdict="LICENSED",
            timestamp_ms=1798372800000,
            request_hash="r" * 43,
        )
        with patch("app.routers.bioid._bioid_rpc", rpc), patch(
            "app.routers.bioid.decode_and_verify_play_integrity", return_value=result_obj
        ):
            result = asyncio.run(verify_android_attestation(
                self.SESSION, AndroidIntegrityTokenRequest(integrity_token="t" * 64),
                self.NONCE, "Bearer test"
            ))
        self.assertTrue(result["platform_integrity_verified"])
        self.assertFalse(result["trusted_camera_capture"])
        self.assertFalse(result["pad_evaluation_completed"])
        self.assertFalse(result["liveness_verified"])
        self.assertFalse(result["identity_verified"])
        self.assertEqual(rpc.await_count, 2)
        stored = rpc.await_args_list[1].args[1]
        self.assertEqual(stored["p_app_licensing_verdict"], "LICENSED")
        self.assertEqual(len(stored["p_token_digest_hex"]), 64)

    @patch("app.routers.bioid._authenticate", return_value=CLAIMS)
    def test_provider_unavailable_fails_closed(self, _auth):
        from app.services.bioid_play_integrity import PlayIntegrityUnavailable
        context = [{"session_id": self.SESSION, "challenge_sequence": [], "expires_at": "x"}]
        rpc = AsyncMock(return_value=context)
        with patch("app.routers.bioid._bioid_rpc", rpc), patch(
            "app.routers.bioid.decode_and_verify_play_integrity",
            side_effect=PlayIntegrityUnavailable("not configured"),
        ):
            with self.assertRaises(HTTPException) as err:
                asyncio.run(verify_android_attestation(
                    self.SESSION, AndroidIntegrityTokenRequest(integrity_token="t" * 64),
                    self.NONCE, "Bearer test"
                ))
        self.assertEqual(err.exception.status_code, 503)
        self.assertEqual(rpc.await_count, 1)

    @patch("app.routers.bioid._authenticate", return_value=CLAIMS)
    def test_invalid_google_verdict_is_forbidden_and_not_recorded(self, _auth):
        from app.services.bioid_play_integrity import PlayIntegrityRejected
        context = [{"session_id": self.SESSION, "challenge_sequence": [], "expires_at": "x"}]
        rpc = AsyncMock(return_value=context)
        with patch("app.routers.bioid._bioid_rpc", rpc), patch(
            "app.routers.bioid.decode_and_verify_play_integrity",
            side_effect=PlayIntegrityRejected("invalid token"),
        ):
            with self.assertRaises(HTTPException) as err:
                asyncio.run(verify_android_attestation(
                    self.SESSION, AndroidIntegrityTokenRequest(integrity_token="t" * 64),
                    self.NONCE, "Bearer test"
                ))
        self.assertEqual(err.exception.status_code, 403)
        self.assertEqual(rpc.await_count, 1)

    @patch("app.routers.bioid._authenticate", return_value=CLAIMS)
    def test_google_rejection_does_not_record_attestation(self, _auth):
        context = [{"session_id": self.SESSION, "challenge_sequence": [], "expires_at": "x"}]
        rpc = AsyncMock(return_value=context)
        with patch("app.routers.bioid._bioid_rpc", rpc), patch(
            "app.routers.bioid.decode_and_verify_play_integrity",
            side_effect=ValueError("bad verdict"),
        ):
            with self.assertRaises(ValueError):
                asyncio.run(verify_android_attestation(
                    self.SESSION, AndroidIntegrityTokenRequest(integrity_token="t" * 64),
                    self.NONCE, "Bearer test"
                ))
        self.assertEqual(rpc.await_count, 1)


if __name__ == "__main__":
    unittest.main()
