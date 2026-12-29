"""Bind inference uploads to the owner's private UAIA evidence object."""
import hashlib
import os
from urllib.parse import quote

import requests


MAX_EVIDENCE_BYTES = 15 * 1024 * 1024


class EvidenceBindingError(ValueError):
    """The uploaded inference bytes cannot be bound to the ledger evidence."""


def load_bound_evidence_bytes(
    *,
    case_id: str,
    evidence_id: str,
    user_id: str,
    uploaded_bytes: bytes,
) -> bytes:
    """Fetch the owner-scoped private object and require byte-for-byte equality."""
    base_url = os.environ.get("SUPABASE_URL", "https://pxvtvuwlpzwlkdoxjrep.supabase.co").rstrip("/")
    service_key = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
    if not service_key:
        raise EvidenceBindingError("Private evidence binding is not configured")
    headers = {
        "apikey": service_key,
        "Authorization": "Bearer " + service_key,
    }
    try:
        response = requests.get(
            base_url + "/rest/v1/gaia_field_evidence",
            headers=headers,
            params={
                "id": "eq." + evidence_id,
                "case_id": "eq." + case_id,
                "owner_user_id": "eq." + user_id,
                "select": "bucket_id,object_path,byte_size,sha256_hex",
                "limit": "1",
            },
            timeout=8,
        )
    except requests.RequestException as exc:
        raise EvidenceBindingError("Could not verify the private evidence ledger record") from exc
    if response.status_code != 200:
        raise EvidenceBindingError("Could not verify the private evidence ledger record")
    try:
        rows = response.json()
    except ValueError as exc:
        raise EvidenceBindingError("Private evidence ledger returned invalid JSON") from exc
    if not isinstance(rows, list) or len(rows) != 1:
        raise EvidenceBindingError("Evidence does not belong to this user and field case")
    row = rows[0]
    if not isinstance(row, dict):
        raise EvidenceBindingError("Private evidence ledger record is malformed")
    expected_size = row.get("byte_size")
    try:
        expected_size = int(expected_size)
    except (TypeError, ValueError):
        raise EvidenceBindingError("Private evidence ledger byte size is invalid")
    if expected_size <= 0 or expected_size > MAX_EVIDENCE_BYTES:
        raise EvidenceBindingError("Private evidence ledger byte size is outside the accepted limit")
    bucket = row.get("bucket_id")
    object_path = row.get("object_path")
    if bucket != "gaia-field-evidence" or not isinstance(object_path, str) or not object_path:
        raise EvidenceBindingError("Evidence ledger object reference is invalid")
    expected_prefix = f"{user_id}/{case_id}/{evidence_id}."
    if not object_path.startswith(expected_prefix) or object_path[len(expected_prefix):] not in {"jpg", "png", "webp"}:
        raise EvidenceBindingError("Evidence object path does not match its owner, case and evidence identifiers")
    if not isinstance(uploaded_bytes, bytes) or not uploaded_bytes:
        raise EvidenceBindingError("Inference upload is empty")
    try:
        object_url = (
            base_url + "/storage/v1/object/" + quote(bucket, safe="")
            + "/" + quote(object_path, safe="/")
        )
        stored = requests.get(object_url, headers=headers, timeout=15)
    except requests.RequestException as exc:
        raise EvidenceBindingError("Could not download the private evidence object") from exc
    if stored.status_code != 200:
        raise EvidenceBindingError("Could not download the private evidence object")
    stored_bytes = stored.content
    if len(stored_bytes) != expected_size:
        raise EvidenceBindingError("Private evidence byte size does not match its ledger record")
    if stored_bytes != uploaded_bytes:
        raise EvidenceBindingError("Inference upload does not match the selected private field evidence")
    recorded_digest = row.get("sha256_hex")
    if recorded_digest is not None:
        actual_digest = hashlib.sha256(stored_bytes).hexdigest()
        if (not isinstance(recorded_digest, str)
                or len(recorded_digest) != 64
                or any(ch not in "0123456789abcdef" for ch in recorded_digest)
                or recorded_digest != actual_digest):
            raise EvidenceBindingError("Private evidence SHA-256 does not match its ledger record")
    return stored_bytes


def require_case_evidence_pair(case_id: str | None, evidence_id: str | None) -> bool:
    """Reject partial case bindings; return whether this is a case-bound request."""
    if bool(case_id) != bool(evidence_id):
        raise EvidenceBindingError("case_id and evidence_id must be supplied together")
    return bool(case_id and evidence_id)
