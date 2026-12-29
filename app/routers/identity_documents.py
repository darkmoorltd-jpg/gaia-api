"""Private, case-bound identity document upload and retrieval."""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
import os
import re
from pathlib import PurePath
from urllib.parse import quote
from uuid import UUID, uuid4

import httpx
from fastapi import APIRouter, File, Header, HTTPException, UploadFile
from pydantic import BaseModel, ConfigDict, Field

from app.services.auth import verify_supabase_token

router = APIRouter(prefix="/identity/onboarding", tags=["identity-onboarding-documents"])
SUPABASE_URL = os.environ.get("SUPABASE_URL", "https://pxvtvuwlpzwlkdoxjrep.supabase.co").rstrip("/")
SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")
BUCKET = "identity-onboarding-documents"
MAX_BYTES = 10 * 1024 * 1024
ALLOWED_TYPES = {
    "application/pdf": ".pdf",
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}
ALLOWED_DOCUMENT_TYPES = {
    "government_id_front", "government_id_back", "proof_of_address",
    "business_registration", "farmer_evidence", "agent_credential", "other",
}


class DocumentMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")
    document_type: str = Field(min_length=2, max_length=40)


def _user_id(authorization: str | None) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Bearer token")
    try:
        claims = verify_supabase_token(authorization.split(" ", 1)[1].strip())
        return str(UUID(str(claims["sub"])))
    except Exception:
        raise HTTPException(401, "Invalid or expired access token")


async def _db(method: str, table: str, *, params=None, body=None):
    if not SERVICE_KEY:
        raise HTTPException(503, "Secure document service is unavailable")
    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.request(
            method, f"{SUPABASE_URL}/rest/v1/{table}", params=params, json=body,
            headers={"apikey": SERVICE_KEY, "Authorization": f"Bearer {SERVICE_KEY}",
                     "Content-Type": "application/json", "Prefer": "return=representation"},
        )
    if response.status_code not in (200, 201):
        raise HTTPException(503, "Document metadata service is unavailable")
    return response.json()


def _sniff(content: bytes) -> str | None:
    if content.startswith(b"%PDF-"):
        return "application/pdf"
    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return "image/webp"
    return None


async def _storage(method: str, path: str, *, content: bytes | None = None, mime: str | None = None):
    if not SERVICE_KEY:
        raise HTTPException(503, "Secure document service is unavailable")
    url = f"{SUPABASE_URL}/storage/v1/object/{BUCKET}/{quote(path, safe='/')}"
    headers = {"apikey": SERVICE_KEY, "Authorization": f"Bearer {SERVICE_KEY}"}
    if mime:
        headers["Content-Type"] = mime
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.request(method, url, content=content, headers=headers)
    if response.status_code not in (200, 201, 204) and not (method == "DELETE" and response.status_code == 404):
        raise HTTPException(503, "Private document storage operation failed")
    return response


@router.post("/cases/{case_id}/documents", status_code=201)
async def upload_document(
    case_id: str,
    document_type: str,
    file: UploadFile = File(...),
    authorization: str | None = Header(default=None),
):
    user_id = _user_id(authorization)
    try:
        case_uuid = str(UUID(case_id))
    except ValueError:
        raise HTTPException(404, "Onboarding case not found")
    if document_type not in ALLOWED_DOCUMENT_TYPES:
        raise HTTPException(422, "Unsupported document type")
    cases = await _db("GET", "identity_onboarding_cases", params={
        "select": "id,user_id,status", "id": f"eq.{case_uuid}", "user_id": f"eq.{user_id}", "limit": "1"
    })
    if not cases:
        raise HTTPException(404, "Onboarding case not found")
    if cases[0]["status"] not in {"draft", "submitted", "documents_pending"}:
        raise HTTPException(409, "Documents cannot be added at this case stage")

    content = await file.read(MAX_BYTES + 1)
    await file.close()
    if not content or len(content) > MAX_BYTES:
        raise HTTPException(413, "Document must be between 1 byte and 10 MB")
    mime = _sniff(content)
    if not mime:
        raise HTTPException(415, "Only genuine PDF, JPEG, PNG and WebP files are accepted")
    declared = (file.content_type or "").lower().split(";", 1)[0].strip()
    if declared and declared != mime:
        raise HTTPException(415, "Declared file type does not match file contents")

    raw_name = PurePath((file.filename or "document").replace("\\", "/")).name
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", raw_name)[:180] or "document"
    ext = ALLOWED_TYPES[mime]
    storage_path = f"{user_id}/{case_uuid}/{uuid4().hex}{ext}"
    digest = hashlib.sha256(content).hexdigest()

    await _storage("POST", storage_path, content=content, mime=mime)
    try:
        rows = await _db("POST", "identity_onboarding_documents", body={
            "case_id": case_uuid, "user_id": user_id, "document_type": document_type,
            "storage_bucket": BUCKET, "storage_path": storage_path,
            "original_filename": safe_name, "mime_type": mime,
            "byte_size": len(content), "sha256_hex": digest,
        })
    except Exception:
        # Compensating delete: never leave an untracked uploaded object.
        try:
            await _storage("DELETE", storage_path)
        except Exception:
            pass
        raise
    return {"document": rows[0]}


@router.get("/cases/{case_id}/documents")
async def list_documents(case_id: str, authorization: str | None = Header(default=None)):
    user_id = _user_id(authorization)
    try:
        case_uuid = str(UUID(case_id))
    except ValueError:
        raise HTTPException(404, "Onboarding case not found")
    cases = await _db("GET", "identity_onboarding_cases", params={
        "select": "id", "id": f"eq.{case_uuid}", "user_id": f"eq.{user_id}", "limit": "1"
    })
    if not cases:
        raise HTTPException(404, "Onboarding case not found")
    rows = await _db("GET", "identity_onboarding_documents", params={
        "select": "id,document_type,original_filename,mime_type,byte_size,status,created_at,updated_at",
        "case_id": f"eq.{case_uuid}", "user_id": f"eq.{user_id}",
        "status": "neq.deleted", "order": "created_at.desc", "limit": "50",
    })
    return {"documents": rows}


@router.post("/documents/{document_id}/download-url")
async def create_download_url(document_id: str, authorization: str | None = Header(default=None)):
    user_id = _user_id(authorization)
    try:
        doc_uuid = str(UUID(document_id))
    except ValueError:
        raise HTTPException(404, "Document not found")
    rows = await _db("GET", "identity_onboarding_documents", params={
        "select": "storage_path,status", "id": f"eq.{doc_uuid}",
        "user_id": f"eq.{user_id}", "limit": "1",
    })
    if not rows or rows[0]["status"] == "deleted":
        raise HTTPException(404, "Document not found")
    if rows[0]["status"] not in {"scan_clean", "under_review", "accepted", "rejected"}:
        raise HTTPException(423, "Document is quarantined pending security scanning")
    path = rows[0]["storage_path"]
    if not SERVICE_KEY:
        raise HTTPException(503, "Secure document service is unavailable")
    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.post(
            f"{SUPABASE_URL}/storage/v1/object/sign/{BUCKET}/{quote(path, safe='/')}",
            json={"expiresIn": 300},
            headers={"apikey": SERVICE_KEY, "Authorization": f"Bearer {SERVICE_KEY}"},
        )
    if response.status_code not in (200, 201):
        raise HTTPException(503, "Could not create temporary document access")
    result = response.json()
    signed = result.get("signedURL") or result.get("signedUrl")
    if not signed:
        raise HTTPException(503, "Storage did not return a temporary access URL")
    if signed.startswith("/"):
        signed = SUPABASE_URL + "/storage/v1" + signed
    return {"url": signed, "expires_in_seconds": 300}


@router.delete("/documents/{document_id}")
async def delete_document(document_id: str, authorization: str | None = Header(default=None)):
    """Applicant-initiated deletion with retryable physical object cleanup."""
    user_id = _user_id(authorization)
    try:
        doc_uuid = str(UUID(document_id))
    except ValueError:
        raise HTTPException(404, "Document not found")
    rows = await _db("GET", "identity_onboarding_documents", params={
        "select": "id,case_id,storage_path,status", "id": f"eq.{doc_uuid}",
        "user_id": f"eq.{user_id}", "limit": "1",
    })
    if not rows:
        raise HTTPException(404, "Document not found")
    doc = rows[0]
    if doc["status"] == "deleted":
        return {"document_id": doc_uuid, "status": "deleted", "idempotent_replay": True}
    if doc["status"] != "deletion_pending":
        await _db("PATCH", "identity_onboarding_documents", params={"id": f"eq.{doc_uuid}", "user_id": f"eq.{user_id}"}, body={
            "status": "deletion_pending"
        })
        await _db("POST", "identity_onboarding_audit", body={
            "case_id": doc["case_id"], "actor_user_id": user_id, "actor_type": "applicant",
            "action": "document_deletion_requested", "metadata": {"document_id": doc_uuid}
        })
    try:
        await _storage("DELETE", doc["storage_path"])
    except HTTPException:
        return {"document_id": doc_uuid, "status": "deletion_pending",
                "message": "Deletion was recorded; secure storage cleanup will need retry"}
    deleted_at = datetime.now(timezone.utc).isoformat()
    await _db("PATCH", "identity_onboarding_documents",
              params={"id": f"eq.{doc_uuid}", "user_id": f"eq.{user_id}"},
              body={"status": "deleted", "deleted_at": deleted_at})
    await _db("POST", "identity_onboarding_audit", body={
        "case_id": doc["case_id"], "actor_user_id": user_id, "actor_type": "applicant",
        "action": "document_deleted", "metadata": {"document_id": doc_uuid}
    })
    return {"document_id": doc_uuid, "status": "deleted", "idempotent_replay": False}
