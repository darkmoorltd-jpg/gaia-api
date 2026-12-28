"""Four-layer UAIA release manifest.

Hashes runtime inputs, not operator-provided labels. The pipeline fingerprint is
only verified when all four component identities are verified.
"""
import hashlib
from typing import Any, Dict, Mapping

from app.services.inference_receipts import canonical_json
from app.services.model_provenance import provenance_is_verified

SCHEMA_VERSION = "1.0"


def _sha256(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def _component(status: str, identity: Dict[str, Any], limitations=None) -> Dict[str, Any]:
    return {
        "status": status,
        "identity": identity,
        "limitations": list(limitations or []),
    }


def build_release_manifest(
    *,
    specialist_id: str,
    model_provenance: Mapping[str, Any],
    knowledge_snapshot: bytes | None,
    inference_config: Mapping[str, Any] | None,
    evidence_bytes: bytes | None,
) -> Dict[str, Any]:
    """Build a deterministic manifest from the exact inputs supplied by runtime.

    Callers must pass the actual knowledge snapshot bytes, effective inference
    configuration and evidence bytes used by this inference. Never pass a
    filename, environment digest, storage path, or client-asserted content hash.
    """
    if not isinstance(specialist_id, str) or not specialist_id.strip():
        raise ValueError("specialist_id is required")

    model_ok = provenance_is_verified(dict(model_provenance))
    model = _component(
        "verified" if model_ok else "unverifiable",
        {
            "provider": model_provenance.get("provider"),
            "model_id": model_provenance.get("model_id"),
            "artifact_sha256": model_provenance.get("artifact_sha256") if model_ok else None,
            "model_fingerprint": model_provenance.get("fingerprint") if model_ok else None,\n            "config_version": model_provenance.get("config_version") if model_ok else None,
        },
        [] if model_ok else ["Immutable model artifact identity is not verified."],
    )

    knowledge_ok = isinstance(knowledge_snapshot, bytes)
    knowledge = _component(
        "verified" if knowledge_ok else "unverifiable",
        {"snapshot_sha256": _sha256(knowledge_snapshot) if knowledge_ok else None},
        [] if knowledge_ok else ["Exact active knowledge snapshot bytes were not supplied."],
    )

    config_ok = isinstance(inference_config, Mapping) and bool(inference_config)
    config_digest = _sha256(canonical_json(dict(inference_config))) if config_ok else None
    inference = _component(
        "verified" if config_ok else "unverifiable",
        {"effective_config_sha256": config_digest},
        [] if config_ok else ["Effective inference configuration was not supplied."],
    )

    evidence_ok = isinstance(evidence_bytes, bytes) and len(evidence_bytes) > 0
    evidence = _component(
        "verified" if evidence_ok else "unverifiable",
        {"content_sha256": _sha256(evidence_bytes) if evidence_ok else None},
        [] if evidence_ok else ["Server-side evidence bytes were not supplied; evidence ID alone is not a content digest."],
    )

    components = {
        "model": model,
        "knowledge": knowledge,
        "inference": inference,
        "evidence": evidence,
    }
    all_verified = all(item["status"] == "verified" for item in components.values())
    canonical_payload = {
        "schema_version": SCHEMA_VERSION,
        "specialist_id": specialist_id,
        "components": components,
    }
    release_fingerprint = _sha256(canonical_json(canonical_payload)) if all_verified else None
    return {
        **canonical_payload,
        "release_status": "verified" if all_verified else "partial",
        "pipeline_release_fingerprint": release_fingerprint,
        "fingerprint_semantics": "four-layer-pipeline-release-v1",
        "limitations": [] if all_verified else [
            "The pipeline release fingerprint is withheld until model, knowledge, inference and evidence identities are all verified.",
            "A pipeline release fingerprint is not a model-weight fingerprint.",
        ],
    }



def release_manifest_is_valid(value: Any) -> bool:
    """Validate a signed four-layer manifest's structure and composite digest."""
    if not isinstance(value, Mapping):
        return False
    if value.get("schema_version") != SCHEMA_VERSION:
        return False
    specialist_id = value.get("specialist_id")
    components = value.get("components")
    if not isinstance(specialist_id, str) or not specialist_id.strip():
        return False
    if not isinstance(components, Mapping) or set(components.keys()) != {
        "model", "knowledge", "inference", "evidence"
    }:
        return False
    all_verified = True
    for name in ("model", "knowledge", "inference", "evidence"):
        component = components.get(name)
        if not isinstance(component, Mapping):
            return False
        identity = component.get("identity")
        if not isinstance(identity, Mapping):
            return False
        status = component.get("status")
        if status not in ("verified", "unverifiable"):
            return False
        if status != "verified":
            all_verified = False
            continue
        if name == "model":
            digest = identity.get("artifact_sha256")
            fingerprint = identity.get("model_fingerprint")
            config_version = identity.get("config_version")
            provider = identity.get("provider")
            model_id = identity.get("model_id")
            if not (isinstance(digest, str) and len(digest) == 64
                    and all(ch in "0123456789abcdef" for ch in digest)
                    and isinstance(fingerprint, str) and fingerprint.startswith("sha256:")
                    and len(fingerprint) == 71
                    and all(ch in "0123456789abcdef" for ch in fingerprint[7:])
                    and isinstance(config_version, str) and bool(config_version)
                    and isinstance(provider, str) and bool(provider)
                    and isinstance(model_id, str) and bool(model_id)):
                return False
            expected_model = "sha256:" + hashlib.sha256(
                "\\n".join((provider, model_id, digest, config_version)).encode("utf-8")
            ).hexdigest()
            if fingerprint != expected_model:
                return False
        else:
            digest_key = {
                "knowledge": "snapshot_sha256",
                "inference": "effective_config_sha256",
                "evidence": "content_sha256",
            }[name]
            digest = identity.get(digest_key)
            if not (isinstance(digest, str) and digest.startswith("sha256:")
                    and len(digest) == 71
                    and all(ch in "0123456789abcdef" for ch in digest[7:])):
                return False
    expected_status = "verified" if all_verified else "partial"
    if value.get("release_status") != expected_status:
        return False
    fingerprint = value.get("pipeline_release_fingerprint")
    if not all_verified:
        return fingerprint is None
    if not (isinstance(fingerprint, str) and fingerprint.startswith("sha256:")
            and len(fingerprint) == 71
            and all(ch in "0123456789abcdef" for ch in fingerprint[7:])):
        return False
    canonical_payload = {
        "schema_version": SCHEMA_VERSION,
        "specialist_id": specialist_id,
        "components": dict(components),
    }
    return fingerprint == _sha256(canonical_json(canonical_payload))
