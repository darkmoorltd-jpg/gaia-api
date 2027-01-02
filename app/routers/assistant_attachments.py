import hashlib
import io
import os
import uuid
import zipfile
import warnings
from pathlib import PurePosixPath
from typing import Optional

import httpx
from docx import Document
from fastapi import APIRouter, File, Form, Header, HTTPException, UploadFile
from pypdf import PdfReader
from PIL import Image, UnidentifiedImageError

from app.routers.assistant_chat import (
    SUPABASE_URL, SUPABASE_SERVICE_KEY, _user, _owned_conversation, _headers, _db, _uuid
)

router = APIRouter(prefix="/assistant", tags=["assistant-attachments"])
BUCKET = "gaia-assistant-private"
MAX_BYTES = 10 * 1024 * 1024
MAX_EXTRACTED_CHARS = 100_000
MAX_DOCX_UNCOMPRESSED = 50 * 1024 * 1024
MAX_DOCX_ENTRIES = 2000
MAX_IMAGE_PIXELS = 40_000_000
ALLOWED = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}


def _extract(filename: str, mime: str, raw: bytes) -> tuple[str, str]:
    ext = PurePosixPath(filename).suffix.lower()
    if ext == ".txt":
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise HTTPException(415, "Text file must use UTF-8 encoding")
        return text[:MAX_EXTRACTED_CHARS], "ready"
    if ext == ".pdf":
        try:
            reader = PdfReader(io.BytesIO(raw), strict=True)
            if reader.is_encrypted:
                raise HTTPException(415, "Encrypted PDFs are not supported")
            if len(reader.pages) > 200:
                raise HTTPException(413, "PDFs are limited to 200 pages")
            parts = []
            for page in reader.pages:
                parts.append(page.extract_text() or "")
            text = "\n".join(parts).strip()
            if not text:
                return "", "unsupported"
            return text[:MAX_EXTRACTED_CHARS], "ready"
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(415, "PDF could not be safely parsed")
    if ext == ".docx":
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                infos = archive.infolist()
                if len(infos) > MAX_DOCX_ENTRIES:
                    raise HTTPException(413, "DOCX contains too many archive entries")
                total_size = sum(item.file_size for item in infos)
                if total_size > MAX_DOCX_UNCOMPRESSED:
                    raise HTTPException(413, "DOCX expands beyond the permitted size")
                if any(item.file_size > 0 and item.file_size / max(item.compress_size, 1) > 100 for item in infos):
                    raise HTTPException(415, "DOCX compression ratio is not accepted")
                names = {item.filename for item in infos}
                if "[Content_Types].xml" not in names or "word/document.xml" not in names:
                    raise HTTPException(415, "Invalid DOCX archive structure")
            doc = Document(io.BytesIO(raw))
            text = "\n".join(p.text for p in doc.paragraphs)
            text += "\n" + "\n".join(
                " | ".join(cell.text for cell in row.cells)
                for table in doc.tables for row in table.rows
            )
            return text[:MAX_EXTRACTED_CHARS], "ready" if text.strip() else "unsupported"
        except HTTPException:
            raise
        except (zipfile.BadZipFile, KeyError, ValueError):
            raise HTTPException(415, "DOCX could not be safely parsed")
        except Exception:
            raise HTTPException(415, "DOCX could not be safely parsed")
    if ext in (".jpg", ".jpeg", ".png", ".webp"):
        expected_format = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP"}[ext]
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                image = Image.open(io.BytesIO(raw))
                if image.format != expected_format:
                    raise HTTPException(415, "Image content does not match its file extension")
                if image.width * image.height > MAX_IMAGE_PIXELS:
                    raise HTTPException(413, "Image dimensions exceed the permitted limit")
                image.verify()
        except HTTPException:
            raise
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError, Image.DecompressionBombWarning):
            raise HTTPException(415, "Image could not be safely decoded")
    # Images are validated here and sent to DeepSeek Vision when referenced in a chat turn.
    return "", "ready"


async def _storage_upload(path: str, raw: bytes, mime: str):
    if not SUPABASE_SERVICE_KEY:
        raise HTTPException(503, "Attachment storage is not configured")
    url = f"{SUPABASE_URL}/storage/v1/object/{BUCKET}/{path}"
    async with httpx.AsyncClient(timeout=45) as client:
        response = await client.post(url, headers={
            "apikey": SUPABASE_SERVICE_KEY,
            "Authorization": "Bearer " + SUPABASE_SERVICE_KEY,
            "Content-Type": mime,
            "x-upsert": "false",
        }, content=raw)
    if response.status_code >= 400:
        raise HTTPException(503, "Private file storage rejected the upload")


@router.post("/conversations/{conversation_id}/attachments")
async def upload_attachment(
    conversation_id: str,
    file: UploadFile = File(...),
    authorization: Optional[str] = Header(None),
):
    user = _user(authorization)
    cid = _uuid(conversation_id)
    await _owned_conversation(cid, user["id"])
    filename = PurePosixPath(file.filename or "upload").name
    ext = PurePosixPath(filename).suffix.lower()
    expected = ALLOWED.get(ext)
    if not expected or file.content_type != expected:
        raise HTTPException(415, "Unsupported file type or MIME type mismatch")
    raw = await file.read(MAX_BYTES + 1)
    if not raw or len(raw) > MAX_BYTES:
        raise HTTPException(413, "File must be between 1 byte and 10 MB")
    # Reject obvious MIME spoofing before storage.
    signatures = {
        ".pdf": raw.startswith(b"%PDF-"),
        ".png": raw.startswith(b"\x89PNG\r\n\x1a\n"),
        ".jpg": raw.startswith(b"\xff\xd8\xff"),
        ".jpeg": raw.startswith(b"\xff\xd8\xff"),
        ".webp": len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP",
        ".docx": raw.startswith(b"PK\x03\x04"),
        ".txt": True,
    }
    if not signatures[ext]:
        raise HTTPException(415, "File signature does not match its declared type")
    extracted, status = _extract(filename, expected, raw)
    attachment_id = str(uuid.uuid4())
    safe_name = "".join(c if c.isalnum() or c in "._-" else "_" for c in filename)[:120]
    path = f"{user['id']}/{cid}/{attachment_id}/{safe_name}"
    await _storage_upload(path, raw, expected)
    record = {
        "id": attachment_id, "user_id": user["id"], "conversation_id": cid,
        "storage_path": path, "file_name": filename, "mime_type": expected,
        "byte_size": len(raw), "sha256_hex": hashlib.sha256(raw).hexdigest(),
        "extracted_text": extracted, "processing_status": status,
    }
    try:
        rows = await _db("POST", "gaia_assistant_attachments", payload=record, prefer="return=representation")
        if not rows:
            raise RuntimeError("metadata insert returned no row")
    except Exception:
        async with httpx.AsyncClient(timeout=20) as client:
            await client.delete(
                f"{SUPABASE_URL}/storage/v1/object/{BUCKET}",
                headers={"apikey": SUPABASE_SERVICE_KEY, "Authorization": "Bearer " + SUPABASE_SERVICE_KEY,
                         "Content-Type": "application/json"},
                json={"prefixes": [path]},
            )
        raise HTTPException(503, "Attachment metadata could not be saved; upload rolled back")
    return {
        "attachment": {
            "id": attachment_id, "file_name": filename, "mime_type": expected,
            "byte_size": len(raw), "processing_status": status,
            "text_extracted": bool(extracted),
        }
    }


@router.get("/conversations/{conversation_id}/attachments")
async def list_attachments(conversation_id: str, authorization: Optional[str] = Header(None)):
    user = _user(authorization)
    cid = _uuid(conversation_id)
    await _owned_conversation(cid, user["id"])
    rows = await _db("GET", "gaia_assistant_attachments", {
        "select": "id,file_name,mime_type,byte_size,processing_status,created_at",
        "conversation_id": "eq." + cid, "user_id": "eq." + user["id"],
        "order": "created_at.asc", "limit": "50",
    })
    return {"attachments": rows or []}


@router.delete("/conversations/{conversation_id}/attachments/{attachment_id}")
async def delete_attachment(conversation_id: str, attachment_id: str, authorization: Optional[str] = Header(None)):
    user = _user(authorization)
    cid = _uuid(conversation_id)
    aid = _uuid(attachment_id)
    await _owned_conversation(cid, user["id"])
    rows = await _db("GET", "gaia_assistant_attachments", {
        "select": "id,storage_path", "id": "eq." + aid,
        "conversation_id": "eq." + cid, "user_id": "eq." + user["id"], "limit": "1",
    })
    if not rows:
        raise HTTPException(404, "Attachment not found")
    path = rows[0]["storage_path"]
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.request(
            "DELETE", f"{SUPABASE_URL}/storage/v1/object/{BUCKET}",
            headers={"apikey": SUPABASE_SERVICE_KEY, "Authorization": "Bearer " + SUPABASE_SERVICE_KEY,
                     "Content-Type": "application/json"},
            json={"prefixes": [path]},
        )
    if response.status_code >= 400:
        raise HTTPException(503, "Stored file could not be deleted")
    await _db("DELETE", "gaia_assistant_attachments", {
        "id": "eq." + aid, "conversation_id": "eq." + cid, "user_id": "eq." + user["id"],
    }, prefer="return=minimal")
    return {"ok": True}
