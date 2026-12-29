"""Pure identity verification and final-approval state machine.

Provider verification is not final case approval. Only a country-assigned
Admin can approve/reject an eligible onboarding case.
"""
from __future__ import annotations

from enum import Enum


class AttemptStatus(str, Enum):
    PENDING = "pending"
    VERIFIED = "verified"
    REJECTED = "rejected"
    MANUAL_REVIEW = "manual_review"
    FAILED = "failed"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class CaseStatus(str, Enum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    DOCUMENTS_PENDING = "documents_pending"
    VERIFICATION_PENDING = "verification_pending"
    VERIFIED = "verified"
    REJECTED = "rejected"
    MANUAL_REVIEW = "manual_review"
    MINISTRY_REVIEW = "ministry_review"
    APPROVED = "approved"
    SUSPENDED = "suspended"


class IdentityTransitionError(ValueError):
    """Raised when a requested lifecycle transition violates policy."""


TERMINAL_ATTEMPTS = frozenset({
    AttemptStatus.VERIFIED, AttemptStatus.REJECTED, AttemptStatus.MANUAL_REVIEW,
    AttemptStatus.FAILED, AttemptStatus.EXPIRED, AttemptStatus.CANCELLED,
})
ADMIN_DECISION_CASE_STATES = frozenset({
    CaseStatus.MANUAL_REVIEW, CaseStatus.MINISTRY_REVIEW,
    CaseStatus.VERIFICATION_PENDING,
})


def transition_attempt(current: str, target: str) -> str:
    try:
        old, new = AttemptStatus(current), AttemptStatus(target)
    except ValueError as exc:
        raise IdentityTransitionError("IDENTITY_ATTEMPT_STATUS_INVALID") from exc
    if old is not AttemptStatus.PENDING or new not in TERMINAL_ATTEMPTS:
        raise IdentityTransitionError("IDENTITY_ATTEMPT_TRANSITION_FORBIDDEN")
    return new.value


def admin_decision(
    current: str,
    decision: str,
    *,
    is_country_admin: bool,
    is_subject: bool,
    verification_passed: bool,
    documents_cleared: bool,
) -> str:
    try:
        old = CaseStatus(current)
    except ValueError as exc:
        raise IdentityTransitionError("IDENTITY_CASE_STATUS_INVALID") from exc
    if not is_country_admin:
        raise IdentityTransitionError("IDENTITY_COUNTRY_ADMIN_REQUIRED")
    if is_subject:
        raise IdentityTransitionError("IDENTITY_ADMIN_SELF_APPROVAL_FORBIDDEN")
    if old not in ADMIN_DECISION_CASE_STATES:
        raise IdentityTransitionError("IDENTITY_CASE_NOT_READY_FOR_ADMIN_DECISION")
    if not documents_cleared:
        raise IdentityTransitionError("IDENTITY_CASE_HAS_UNCLEARED_DOCUMENTS")
    if decision == CaseStatus.APPROVED.value and not verification_passed:
        raise IdentityTransitionError("IDENTITY_VERIFICATION_NOT_PASSED")
    if decision not in (CaseStatus.APPROVED.value, CaseStatus.REJECTED.value):
        raise IdentityTransitionError("IDENTITY_ADMIN_DECISION_INVALID")
    return decision
