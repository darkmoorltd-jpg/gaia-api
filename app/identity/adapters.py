"""Country-aware identity verification contracts.

Provider adapters must keep raw identity data in memory only for the duration
of a request. Do not log request objects or provider payloads.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Mapping, Protocol
import re


class VerificationStatus(str, Enum):
    VERIFIED = "verified"
    REJECTED = "rejected"
    MANUAL_REVIEW = "manual_review"
    FAILED = "failed"


class IdentityAdapterError(RuntimeError):
    """Safe, non-PII adapter failure."""


@dataclass(frozen=True)
class IdentityVerificationRequest:
    country_code: str
    identity_type: str
    subject_user_id: str
    correlation_id: str
    idempotency_key: str
    # Ephemeral provider input. Never persist, log, or include in exceptions.
    identifier: str = field(repr=False, compare=False)
    claims: Mapping[str, str] = field(default_factory=dict, repr=False, compare=False)

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[A-Z]{2}", self.country_code):
            raise ValueError("country_code must be ISO alpha-2 uppercase")
        if not re.fullmatch(r"[a-z][a-z0-9_]{1,49}", self.identity_type):
            raise ValueError("identity_type is invalid")
        if not self.identifier or not self.identifier.strip():
            raise ValueError("identity identifier is required")
        if not re.fullmatch(r"[A-Za-z0-9._:-]{16,128}", self.idempotency_key):
            raise ValueError("idempotency_key must be 16-128 safe characters")


@dataclass(frozen=True)
class IdentityVerificationResult:
    status: VerificationStatus
    provider_key: str
    provider_reference: str | None = None
    result_code: str | None = None
    evidence_digest: str | None = None

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[a-z][a-z0-9_]{1,79}", self.provider_key):
            raise ValueError("provider_key is invalid")
        if self.provider_reference and len(self.provider_reference) > 200:
            raise ValueError("provider_reference is too long")
        if self.result_code and not re.fullmatch(r"[A-Z0-9_.-]{1,64}", self.result_code):
            raise ValueError("result_code must be a safe provider-neutral code")
        if self.evidence_digest and not re.fullmatch(r"[a-f0-9]{64}", self.evidence_digest):
            raise ValueError("evidence_digest must be a SHA-256 hex digest")


class IdentityProviderAdapter(Protocol):
    provider_key: str
    country_code: str
    identity_types: frozenset[str]

    async def verify(
        self, request: IdentityVerificationRequest
    ) -> IdentityVerificationResult:
        """Verify one identity and return a minimized, normalized outcome."""
        ...


class IdentityAdapterRegistry:
    """Explicit allowlist. Missing adapters fail closed; no provider guessing."""

    def __init__(self) -> None:
        self._adapters: dict[tuple[str, str, str], IdentityProviderAdapter] = {}

    def register(self, adapter: IdentityProviderAdapter) -> None:
        key = (adapter.country_code, adapter.provider_key)
        if key in self._adapters:
            raise ValueError("identity provider adapter is already registered")
        if not re.fullmatch(r"[A-Z]{2}", adapter.country_code):
            raise ValueError("adapter country_code must be ISO alpha-2 uppercase")
        self._adapters[key] = adapter

    def resolve(
        self, country_code: str, provider_key: str, identity_type: str
    ) -> IdentityProviderAdapter:
        adapter = self._adapters.get((country_code, provider_key))
        if adapter is None or identity_type not in adapter.identity_types:
            raise IdentityAdapterError("IDENTITY_PROVIDER_NOT_CONFIGURED")
        return adapter
