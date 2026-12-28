"""Driver due-diligence persistence and private evidence workflows."""
import hashlib
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

import requests
from fastapi import APIRouter, File, Header, HTTPException, UploadFile

from app.services.auth import verify_supabase_token

router = APIRouter(prefix="/kyc", tags=["driver-due-diligence"])
BUCKET = "driver-docs"
MAX_UPLOAD = 10 * 1024 * 1024
ALLOWED = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "application/pdf": ".pdf",
}
EVIDENCE_TO_CHECK = {
    "license_front": "driver_license",
    "license_back": "driver_license",
    "nin_slip": "identity",
    "vehicle_registration": "vehicle_registration",
    "insurance_certificate": "insurance",
    "roadworthiness_certificate": "roadworthiness",
    "bank_proof": "bank_account",
    "guarantor_document": "guarantor",
    "profile_photo": "identity",
}


def _config():
    url = os.environ.get("SUPABASE_URL", "").rstrip("/")
    key = os.environ.get("SUPABASE_SERVICE_KEY", "")
    if not url or not key:
        raise HTTPException(503, "Secure verification storage is not configured")
    return url, key


def _headers(key, extra=None):
    result = {"apikey": key, "Authorization": "Bearer " + key}
    if extra:
        result.update(extra)
    return result


def _driver_id(user_id: str) -> str:
    url, key = _config()
    r = requests.get(
        url + "/rest/v1/driver_profiles",
        headers=_headers(key),
        params={"user_id": "eq." + user_id, "select": "user_id", "limit": "1"},
        timeout=8,
    )
    if r.status_code != 200:
        raise HTTPException(503, "Driver profile lookup failed")
    rows = r.json()
    if not rows:
        raise HTTPException(403, "Complete driver registration before submitting verification")
    return rows[0]["user_id"]


def persist_check(
    driver_id: str,
    check_type: str,
    status: str,
    provider: str,
    provider_reference: str | None = None,
    score: float | None = None,
    summary: dict | None = None,
    expires_at: str | None = None,
    created_by: str | None = None,
):
    """Persist a minimized provider result. Never store raw ID numbers or raw payloads."""
    url, key = _config()
    payload = {
        "driver_id": driver_id,
        "check_type": check_type,
        "status": status,
        "provider": provider,
        "provider_reference": provider_reference,
        "score": score,
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "expires_at": expires_at,
        "result_summary": summary or {},
        "created_by": created_by,
    }
    r = requests.post(
        url + "/rest/v1/driver_due_diligence_checks",
        headers=_headers(key, {"Content-Type": "application/json", "Prefer": "return=representation"}),
        json=payload,
        timeout=10,
    )
    if r.status_code not in (200, 201):
        # Fail closed: a verification response without a durable audit record is not success.
        raise HTTPException(503, "Verification result could not be securely recorded")
    rows = r.json()
    return rows[0] if rows else payload


def _authenticate(authorization: str | None):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Bearer token")
    try:
        return verify_supabase_token(authorization.split(" ", 1)[1])
    except Exception:
        raise HTTPException(401, "Invalid token")


@router.post("/driver-evidence", status_code=201)
async def upload_driver_evidence(
    evidence_type: str,
    file: UploadFile = File(...),
    authorization: str = Header(None),
):
    """Upload driver evidence to a private bucket and persist its immutable reference."""
    user = _authenticate(authorization)
    user_id = user.get("sub")
    # Registration uploads happen before register_driver_application creates the
    # driver_profiles row. The user-scoped object path is safe to stage privately.
    driver_id = user_id
    if evidence_type not in {
        "license_front", "license_back", "nin_slip", "vehicle_registration",
        "insurance_certificate", "roadworthiness_certificate", "bank_proof",
        "guarantor_document", "profile_photo", "other",
    }:
        raise HTTPException(422, "Unsupported evidence type")
    mime = (file.content_type or "").lower()
    if mime not in ALLOWED:
        raise HTTPException(415, "Upload a JPEG, PNG, WEBP image or PDF")
    raw = await file.read(MAX_UPLOAD + 1)
    if not raw or len(raw) > MAX_UPLOAD:
        raise HTTPException(413, "File is empty or exceeds the 10 MB limit")
    # Reject MIME spoofing for common formats before storage.
    if mime == "application/pdf" and not raw.startswith(b"%PDF-"):
        raise HTTPException(415, "File contents do not match PDF format")
    if mime == "image/jpeg" and not raw.startswith(b"\xff\xd8\xff"):
        raise HTTPException(415, "File contents do not match JPEG format")
    if mime == "image/png" and not raw.startswith(b"\x89PNG\r\n\x1a\n"):
        raise HTTPException(415, "File contents do not match PNG format")
    if mime == "image/webp" and not (raw.startswith(b"RIFF") and raw[8:12] == b"WEBP"):
        raise HTTPException(415, "File contents do not match WEBP format")

    url, key = _config()
    object_path = f"{driver_id}/{uuid.uuid4().hex}{ALLOWED[mime]}"
    storage = requests.post(
        f"{url}/storage/v1/object/{BUCKET}/{object_path}",
        headers=_headers(key, {"Content-Type": mime, "x-upsert": "false"}),
        data=raw,
        timeout=30,
    )
    if storage.status_code not in (200, 201):
        raise HTTPException(503, "Private evidence upload failed")

    return {
        "ok": True,
        "evidence_type": evidence_type,
        "object_path": object_path,
        "linked": False,
        "message": "Document securely staged in private storage; registration will link its evidence record.",
    }


@router.post("/driver-evidence/finalize", status_code=201)
def finalize_driver_evidence(
    evidence_type: str,
    object_path: str,
    authorization: str = Header(None),
):
    """Link a staged private object to a registered driver and create its audit records."""
    user = _authenticate(authorization)
    user_id = user.get("sub")
    driver_id = _driver_id(user_id)
    allowed_types = {
        "license_front", "license_back", "nin_slip", "vehicle_registration",
        "insurance_certificate", "roadworthiness_certificate", "bank_proof",
        "guarantor_document", "profile_photo", "other",
    }
    if evidence_type not in allowed_types:
        raise HTTPException(422, "Unsupported evidence type")
    if not object_path.startswith(driver_id + "/") or ".." in object_path or object_path.startswith("/"):
        raise HTTPException(403, "Evidence path does not belong to the signed-in driver")

    url, key = _config()
    stored = requests.get(
        f"{url}/storage/v1/object/{BUCKET}/{object_path}",
        headers=_headers(key), timeout=25,
    )
    if stored.status_code != 200:
        raise HTTPException(404, "Staged private document was not found")
    content_type = stored.headers.get("Content-Type", "").split(";")[0].lower()
    if content_type not in ALLOWED:
        raise HTTPException(415, "Stored document has an unsupported content type")
    sha256 = hashlib.sha256(stored.content).hexdigest()

    existing = requests.get(
        url + "/rest/v1/driver_due_diligence_evidence",
        headers=_headers(key),
        params={"storage_bucket": "eq." + BUCKET, "object_path": "eq." + object_path, "select": "id", "limit": "1"},
        timeout=10,
    )
    if existing.status_code != 200:
        raise HTTPException(503, "Evidence reference lookup failed")
    if existing.json():
        return {"ok": True, "evidence_id": existing.json()[0]["id"], "object_path": object_path, "linked": True}

    check_type = EVIDENCE_TO_CHECK.get(evidence_type)
    check_id = None
    if check_type:
        check = persist_check(
            driver_id, check_type, "pending", "document_submission",
            summary={"evidence_submitted": evidence_type, "review_required": True},
            created_by=user_id,
        )
        check_id = check.get("id")

    evidence = {
        "driver_id": driver_id,
        "check_id": check_id,
        "evidence_type": evidence_type,
        "storage_bucket": BUCKET,
        "object_path": object_path,
        "sha256": sha256,
        "content_type": content_type,
        "uploaded_by": user_id,
        "metadata": {"linked_after_registration": True},
    }
    saved = requests.post(
        url + "/rest/v1/driver_due_diligence_evidence",
        headers=_headers(key, {"Content-Type": "application/json", "Prefer": "return=representation"}),
        json=evidence,
        timeout=10,
    )
    if saved.status_code not in (200, 201):
        raise HTTPException(503, "Evidence reference could not be recorded")
    rows = saved.json()
    return {
        "ok": True,
        "evidence_id": rows[0].get("id") if rows else None,
        "evidence_type": evidence_type,
        "object_path": object_path,
        "check_type": check_type,
        "check_status": "pending" if check_type else None,
        "linked": True,
    }


@router.get("/driver-due-diligence")
def get_driver_due_diligence(authorization: str = Header(None)):
    """Return the signed-in driver's own check history; no document URLs are exposed."""
    user = _authenticate(authorization)
    driver_id = _driver_id(user.get("sub"))
    url, key = _config()
    r = requests.get(
        url + "/rest/v1/driver_due_diligence_checks",
        headers=_headers(key),
        params={"driver_id": "eq." + driver_id, "select": "*", "order": "checked_at.desc"},
        timeout=10,
    )
    if r.status_code != 200:
        raise HTTPException(503, "Verification history is temporarily unavailable")
    return {"ok": True, "checks": r.json()}


@router.get("/admin/driver-due-diligence/{driver_id}")
def admin_driver_due_diligence(driver_id: str, authorization: str = Header(None)):
    """Admin-only complete history, with evidence references and reviewer decisions."""
    user = _authenticate(authorization)
    url, key = _config()
    auth_header = {"apikey": key, "Authorization": authorization, "Content-Type": "application/json"}
    admin = requests.post(url + "/rest/v1/rpc/is_admin", headers=auth_header, json={}, timeout=8)
    if admin.status_code != 200 or admin.json() is not True:
        raise HTTPException(403, "Administrator access required")
    result = {}
    for table, order in (
        ("driver_due_diligence_checks", "checked_at.desc"),
        ("driver_due_diligence_evidence", "created_at.desc"),
        ("driver_review_decisions", "decided_at.desc"),
        ("driver_compliance_events", "created_at.desc"),
    ):
        r = requests.get(
            url + "/rest/v1/" + table,
            headers=_headers(key),
            params={"driver_id": "eq." + driver_id, "select": "*", "order": order},
            timeout=10,
        )
        if r.status_code != 200:
            raise HTTPException(503, "Driver review history is temporarily unavailable")
        result[table] = r.json()
    return {"ok": True, "driver_id": driver_id, "history": result}
