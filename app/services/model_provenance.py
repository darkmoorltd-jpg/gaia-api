"""Auditable specialist model provenance.

An API source revision identifies application code, not model weights.
A model fingerprint is emitted only when an operator supplies a verified
artifact SHA-256 and a versioned inference configuration. Hosted providers
that do not expose an immutable artifact identity remain unverifiable.
"""
import hashlib
import os
import re
from typing import Any, Dict

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _clean(value: str | None) -> str | None:
    value = (value or "").strip()
    return value or None


def model_provenance(
    provider: str,
    model_id: str,
    artifact_env: str,
    config_env: str,
) -> Dict[str, Any]:
    artifact_digest = _clean(os.environ.get(artifact_env))
    config_version = _clean(os.environ.get(config_env))
    if artifact_digest:
        artifact_digest = artifact_digest.lower()
    valid_artifact = bool(artifact_digest and _SHA256_RE.fullmatch(artifact_digest))
    api_build_sha = _clean(os.environ.get("RENDER_GIT_COMMIT"))
    if not api_build_sha:
        api_build_sha = _clean(os.environ.get("GAIA_API_BUILD_SHA"))

    fingerprint = None
    status = "unverifiable"
    if valid_artifact and config_version:
        canonical = "\n".join((provider, model_id, artifact_digest, config_version))
        digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        fingerprint = "sha256:" + digest
        status = "verified"

    return {
        "schema_version": "1.0",
        "status": status,
        "provider": provider,
        "model_id": model_id,
        "api_build_sha": api_build_sha,
        "artifact_sha256": artifact_digest if valid_artifact else None,
        "config_version": config_version,
        "fingerprint": fingerprint,
        "fingerprint_algorithm": "sha256-canonical-lines-v1" if fingerprint else None,
        "limitations": [] if fingerprint else [
            "Immutable model artifact digest and/or versioned inference configuration is unavailable.",
            "API build SHA identifies application code only; it is not proof of model-weight identity.",
            "Do not use this inference in strict cross-version longitudinal comparisons.",
        ],
    }


def provenance_is_verified(value: Dict[str, Any]) -> bool:
    fingerprint = value.get("fingerprint")
    artifact = value.get("artifact_sha256")
    provider = value.get("provider")
    model_id = value.get("model_id")
    config_version = value.get("config_version")
    if not (
        value.get("status") == "verified"
        and isinstance(fingerprint, str)
        and bool(re.fullmatch(r"sha256:[0-9a-f]{64}", fingerprint))
        and isinstance(artifact, str)
        and bool(_SHA256_RE.fullmatch(artifact))
        and isinstance(provider, str) and bool(provider)
        and isinstance(model_id, str) and bool(model_id)
        and isinstance(config_version, str) and bool(config_version)
        and value.get("fingerprint_algorithm") == "sha256-canonical-lines-v1"
    ):
        return False
    canonical = "\\n".join((provider, model_id, artifact, config_version))
    expected = "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return fingerprint == expected
