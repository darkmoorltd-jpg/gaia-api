"""BioID capture-integrity contracts.

This module does not trust client booleans or client-supplied device metadata.
Platform attestation must be cryptographically verified by a provider adapter
before a claim can be represented as VerifiedAttestation. Provider adapters are
intentionally disabled until server credentials, app identities and validation
logic are configured and independently tested.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional, Sequence


class AttestationUnavailable(RuntimeError):
    pass


class IntegrityInputRejected(ValueError):
    pass


@dataclass(frozen=True)
class VerifiedAttestation:
    provider: str
    app_identity: str
    platform: str
    user_id: str
    session_id: str
    nonce: str
    issued_at: datetime
    expires_at: datetime
    verified_by_provider: bool


@dataclass(frozen=True)
class FrameReceipt:
    sequence_no: int
    received_at: datetime
    frame_digest: str


@dataclass(frozen=True)
class IntegrityDecision:
    decision: str
    trusted_capture: bool
    reason: str
    provider: Optional[str] = None


def verify_platform_attestation(
    *, platform: str, opaque_token: str, expected_app_identity: str,
    expected_user_id: str, expected_session_id: str, expected_nonce: str,
) -> VerifiedAttestation:
    """Provider verification entry point. No provider adapter is production-enabled."""
    if platform not in {"android", "ios"}:
        raise IntegrityInputRejected("Platform must be android or ios.")
    if not opaque_token or len(opaque_token) > 20000:
        raise IntegrityInputRejected("A bounded opaque attestation token is required.")
    if not all((expected_app_identity, expected_user_id, expected_session_id, expected_nonce)):
        raise IntegrityInputRejected("All server-side attestation bindings are required.")
    # Never parse client JSON as proof. Android requires Google Play Integrity
    # server-side token decoding/verification; iOS requires App Attest assertion
    # verification against a server-held challenge and registered key.
    raise AttestationUnavailable(
        "No Android Play Integrity or Apple App Attest verifier is configured."
    )


def assess_attestation(
    attestation: Optional[VerifiedAttestation], *,
    expected_provider: str, expected_app_identity: str,
    expected_platform: str, expected_user_id: str,
    expected_session_id: str, expected_nonce: str,
    now: Optional[datetime] = None,
    max_age_seconds: int = 120,
) -> IntegrityDecision:
    """Validate server-verified claims and exact session/user/nonce binding."""
    if attestation is None:
        return IntegrityDecision(
            "verification_unavailable", False,
            "No cryptographically verified platform attestation was supplied."
        )
    if not attestation.verified_by_provider:
        return IntegrityDecision(
            "verification_unavailable", False,
            "Provider signature and integrity verdict have not been verified."
        )
    if attestation.provider != expected_provider:
        return IntegrityDecision("rejected", False, "Attestation provider mismatch.")
    if attestation.app_identity != expected_app_identity:
        return IntegrityDecision("rejected", False, "Application identity mismatch.")
    if attestation.platform != expected_platform:
        return IntegrityDecision("rejected", False, "Platform mismatch.")
    if attestation.user_id != expected_user_id or attestation.session_id != expected_session_id:
        return IntegrityDecision("rejected", False, "User or session binding mismatch.")
    if attestation.nonce != expected_nonce:
        return IntegrityDecision("rejected", False, "Attestation challenge nonce mismatch.")

    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None or attestation.issued_at.tzinfo is None or attestation.expires_at.tzinfo is None:
        raise IntegrityInputRejected("Attestation timestamps must be timezone-aware.")
    age = (current - attestation.issued_at).total_seconds()
    if age < -5 or age > max_age_seconds or current > attestation.expires_at:
        return IntegrityDecision("rejected", False, "Attestation is stale or expired.")
    return IntegrityDecision(
        "attestation_verified", True,
        "Platform attestation verified and bound to this user, session and nonce.",
        provider=attestation.provider,
    )


def evaluate_frame_continuity(
    receipts: Sequence[FrameReceipt], *,
    min_frames: int = 6, max_frames: int = 60,
    min_duration_ms: int = 500, max_duration_ms: int = 15000,
    max_gap_ms: int = 1200,
) -> IntegrityDecision:
    """Check server receipt continuity; this is not proof of camera provenance."""
    if not isinstance(receipts, (list, tuple)) or not min_frames <= len(receipts) <= max_frames:
        return IntegrityDecision("rejected", False, "Frame count is outside the accepted range.")
    previous = None
    seen_digests = set()
    for expected, receipt in enumerate(receipts):
        if not isinstance(receipt, FrameReceipt):
            raise IntegrityInputRejected("Every receipt must be a FrameReceipt.")
        if receipt.sequence_no != expected:
            return IntegrityDecision("rejected", False, "Frame sequence is not contiguous.")
        if not isinstance(receipt.frame_digest, str) or len(receipt.frame_digest) != 64:
            raise IntegrityInputRejected("Frame digest must be a SHA-256 hex digest.")
        try:
            int(receipt.frame_digest, 16)
        except ValueError as exc:
            raise IntegrityInputRejected("Frame digest is not valid hexadecimal.") from exc
        if receipt.frame_digest in seen_digests:
            return IntegrityDecision("rejected", False, "Duplicate frame digest detected.")
        seen_digests.add(receipt.frame_digest)
        if receipt.received_at.tzinfo is None:
            raise IntegrityInputRejected("Server receipt timestamps must be timezone-aware.")
        if previous is not None:
            gap = (receipt.received_at - previous).total_seconds() * 1000
            if gap <= 0 or gap > max_gap_ms:
                return IntegrityDecision("rejected", False, "Frame receipt timing is discontinuous.")
        previous = receipt.received_at
    duration_ms = (receipts[-1].received_at - receipts[0].received_at).total_seconds() * 1000
    if duration_ms < min_duration_ms or duration_ms > max_duration_ms:
        return IntegrityDecision("rejected", False, "Capture duration is outside the accepted range.")
    return IntegrityDecision(
        "continuity_checked_not_attested", False,
        "Ordered server receipts are continuous; this does not prove a live camera source."
    )
