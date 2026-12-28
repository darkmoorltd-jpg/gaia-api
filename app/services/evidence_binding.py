"""Bind inference uploads to the owner's private UAIA evidence object."""
import hashlib
import os
from urllib.parse import quote

import requests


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
                "select": "bucket_id,object_path,byte_size",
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
    bucket = row.get("bucket_id")
    object_path = row.get("object_path")
    if bucket != "gaia-field-evidence" or not isinstance(object_path, str) or not object_path:
        raise EvidenceBindingError("Evidence ledger object reference is invalid")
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
    if not isinstance(uploaded_bytes, bytes) or not uploaded_bytes:
        raise EvidenceBindingError("Inference upload is empty")
    if stored_bytes != uploaded_bytes:
        raise EvidenceBindingError("Inference upload does not match the selected private field evidence")
    expected_size = row.get("byte_size")
    if expected_size is not None:
        try:
            size_matches = int(expected_size) == len(stored_bytes)
        except (TypeError, ValueError):
            size_matches = False
        if not size_matches:
            raise EvidenceBindingError("Private evidence byte size does not match its ledger record")
    return stored_bytes
