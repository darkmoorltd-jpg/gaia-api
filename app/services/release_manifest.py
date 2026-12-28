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
            "model_fingerprint": model_provenance.get("fingerprint") if model_ok else None,
        },
        [] if model_ok else ["Immutable model artifact identity is not verified."],
    )

    knowledge_ok = isinstance(knowledge_snapshot, bytes) and len(knowledge_snapshot) > 0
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
