import unittest
from datetime import datetime, timedelta, timezone

from app.services.bioid_capture_integrity import (
    AttestationUnavailable,
    FrameReceipt,
    IntegrityInputRejected,
    VerifiedAttestation,
    assess_attestation,
    evaluate_frame_continuity,
    verify_platform_attestation,
)


class BioIDCaptureIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 27, 12, 0, tzinfo=timezone.utc)

    def test_platform_verifier_fails_closed_until_provider_adapter_exists(self):
        with self.assertRaises(AttestationUnavailable):
            verify_platform_attestation(
                platform="android", opaque_token="opaque",
                expected_app_identity="com.darkmoor.gaia",
                expected_user_id="user-1", expected_session_id="session-1",
                expected_nonce="nonce-12345678901234567890",
            )

    def test_unverified_client_claim_never_passes(self):
        claim = VerifiedAttestation(
            "google_play_integrity", "com.darkmoor.gaia", "android",
            "user-1", "session-1", "nonce", self.now, self.now + timedelta(seconds=60),
            False,
        )
        result = assess_attestation(
            claim, expected_provider="google_play_integrity",
            expected_app_identity="com.darkmoor.gaia", expected_platform="android",
            expected_user_id="user-1", expected_session_id="session-1",
            expected_nonce="nonce", now=self.now,
        )
        self.assertFalse(result.trusted_capture)
        self.assertEqual(result.decision, "verification_unavailable")

    def test_verified_attestation_must_match_nonce(self):
        claim = VerifiedAttestation(
            "apple_app_attest", "com.darkmoor.gaia", "ios",
            "user-1", "session-1", "wrong", self.now, self.now + timedelta(seconds=60),
            True,
        )
        result = assess_attestation(
            claim, expected_provider="apple_app_attest",
            expected_app_identity="com.darkmoor.gaia", expected_platform="ios",
            expected_user_id="user-1", expected_session_id="session-1",
            expected_nonce="right", now=self.now,
        )
        self.assertFalse(result.trusted_capture)
        self.assertEqual(result.decision, "rejected")

    def test_expired_attestation_rejected(self):
        claim = VerifiedAttestation(
            "google_play_integrity", "com.darkmoor.gaia", "android",
            "user-1", "session-1", "nonce", self.now - timedelta(minutes=5),
            self.now - timedelta(minutes=4), True,
        )
        result = assess_attestation(
            claim, expected_provider="google_play_integrity",
            expected_app_identity="com.darkmoor.gaia", expected_platform="android",
            expected_user_id="user-1", expected_session_id="session-1",
            expected_nonce="nonce", now=self.now,
        )
        self.assertFalse(result.trusted_capture)

    def test_contiguous_server_receipts_are_not_camera_attestation(self):
        start = self.now
        receipts = [
            FrameReceipt(i, start + timedelta(milliseconds=i * 200), f"{i+1:064x}")
            for i in range(6)
        ]
        result = evaluate_frame_continuity(receipts)
        self.assertEqual(result.decision, "continuity_checked_not_attested")
        self.assertFalse(result.trusted_capture)

    def test_duplicate_digest_rejected(self):
        start = self.now
        receipts = [
            FrameReceipt(i, start + timedelta(milliseconds=i * 200), "a" * 64)
            for i in range(6)
        ]
        result = evaluate_frame_continuity(receipts)
        self.assertEqual(result.decision, "rejected")

    def test_sequence_gap_rejected(self):
        start = self.now
        receipts = [
            FrameReceipt(i + (1 if i >= 3 else 0), start + timedelta(milliseconds=i * 200), f"{i+1:064x}")
            for i in range(6)
        ]
        self.assertEqual(evaluate_frame_continuity(receipts).decision, "rejected")

    def test_invalid_digest_rejected(self):
        start = self.now
        receipts = [
            FrameReceipt(i, start + timedelta(milliseconds=i * 200), "z" * 64)
            for i in range(6)
        ]
        with self.assertRaises(IntegrityInputRejected):
            evaluate_frame_continuity(receipts)


if __name__ == "__main__":
    unittest.main()
