"""Per-inference knowledge snapshot attestation for runtime RAG context."""
import hashlib
from typing import Any, Mapping

from app.services.inference_receipts import canonical_json


def attest_knowledge_snapshot(
    *,
    source: str,
    query_context: Mapping[str, Any],
    records: Any,
    retrieval_succeeded: bool,
    record_count: int | None = None,
) -> dict:
    """Hash the exact canonical records supplied to the reasoning layer.

    This attests the retrieved response payload for one inference, not the
    complete database, source-document correctness, or the entire knowledge base.
    """
    if not isinstance(source, str) or not source.strip():
        raise ValueError("Knowledge source is required")
    if not isinstance(query_context, Mapping):
        raise ValueError("Knowledge query context must be a mapping")
    if record_count is not None and (isinstance(record_count, bool) or not isinstance(record_count, int) or record_count < 0):
        raise ValueError("record_count must be a non-negative integer")

    try:
        payload = records.encode("utf-8") if isinstance(records, str) else canonical_json(records)
    except (TypeError, ValueError):
        return {
            "schema_version": "1.0",
            "status": "unverifiable",
            "source": source,
            "record_count": None,
            "snapshot_sha256": None,
            "limitations": ["Retrieved knowledge payload could not be canonically serialized."],
        }

    digest = hashlib.sha256(payload).hexdigest()
    if not retrieval_succeeded:
        return {
            "schema_version": "1.0",
            "status": "unverifiable",
            "source": source,
            "record_count": record_count if record_count is not None else (len(records) if isinstance(records, (list, dict)) else None),
            "snapshot_sha256": None,
            "limitations": ["Knowledge retrieval did not complete successfully."],
        }

    return {
        "schema_version": "1.0",
        "status": "verified",
        "source": source,
        "query_context": dict(query_context),
        "record_count": record_count if record_count is not None else (len(records) if isinstance(records, (list, dict)) else None),
        "snapshot_sha256": "sha256:" + digest,
        "serialization": "exact UTF-8 runtime prompt bytes" if isinstance(records, str) else "GAIA canonical JSON",
        "limitations": [
            "Attests only the exact retrieved payload for this inference, not the complete database.",
            "Does not independently validate scientific correctness, source authority, or database completeness.",
        ],
    }
