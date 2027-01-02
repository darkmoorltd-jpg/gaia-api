import hashlib
import json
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
DEEPSEEK_FILES_URL = "https://api.deepseek.com/files"
PROVIDER_FILE_PREFIX = "GAIA_DEEPSEEK_FILE:"
MAX_EXTRACTED_CHARS = 100_000
MAX_DOCX_UNCOMPRESSED = 50 * 1024 * 1024
MAX_DOCX_ENTRIES = 2000
MAX_IMAGE_PIXELS = 40_000_000
ALLOWED = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".csv": "text/csv",
    ".json": "application/json",
    ".doc": "application/msword",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".ppt": "application/vnd.ms-powerpoint",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".xls": "application/vnd.ms-excel",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}


def _has_valid_signature(ext: str, raw: bytes) -> bool:
    zip_signature = bytes.fromhex("504b0304")
    ole_signature = bytes.fromhex("d0cf11e0a1b11ae1")
    signatures = {
        ".pdf": raw.startswith(b"%PDF-"),
        ".png": raw.startswith(bytes.fromhex("89504e470d0a1a0a")),
        ".jpg": raw.startswith(bytes.fromhex("ffd8ff")),
        ".jpeg": raw.startswith(bytes.fromhex("ffd8ff")),
        ".webp": len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP",
        ".doc": raw.startswith(ole_signature),
        ".ppt": raw.startswith(ole_signature),
        ".xls": raw.startswith(ole_signature),
        ".docx": raw.startswith(zip_signature),
        ".pptx": raw.startswith(zip_signature),
        ".xlsx": raw.startswith(zip_signature),
        ".txt": True,
        ".md": True,
        ".csv": True,
        ".json": True,
    }
    return bool(signatures.get(ext, False))


def _validate_office_zip(ext: str, raw: bytes) -> None:
    expected_member = {
        ".pptx": "ppt/presentation.xml",
        ".xlsx": "xl/workbook.xml",
    }.get(ext)
    if not expected_member:
        return
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            entries = archive.infolist()
            if len(entries) > 5000:
                raise HTTPException(413, "Office document contains too many archive entries")
            if sum(item.file_size for item in entries) > 100 * 1024 * 1024:
                raise HTTPException(413, "Office document expands beyond the permitted size")
            if any(item.file_size > 0 and item.file_size / max(item.compress_size, 1) > 100 for item in entries):
                raise HTTPException(415, "Office document compression ratio is not accepted")
            names = {item.filename for item in entries}
            if "[Content_Types].xml" not in names or expected_member not in names:
                raise HTTPException(415, "Office document archive structure is invalid")
    except HTTPException:
        raise
    except (zipfile.BadZipFile, OSError):
        raise HTTPException(415, "Office document could not be safely inspected")


def _extract(filename: str, mime: str, raw: bytes) -> tuple[str, str]:
    ext = PurePosixPath(filename).suffix.lower()
    if ext in (".txt", ".md", ".csv", ".json"):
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
            if len(reader.pages) > 1000:
                raise HTTPException(413, "PDFs are limited to 1,000 pages")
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


async def _deepseek_parse_upload(filename: str, raw: bytes, mime: str) -> Optional[str]:
    """Upload a document to DeepSeek for OCR/layout parsing and return its durable file ID."""
    key = os.environ.get("DEEPSEEK_API_KEY", "")
    if not key:
        raise HTTPException(503, "DeepSeek document parsing is not configured")
    ext = PurePosixPath(filename).suffix.lower()
    purpose = "user_data" if ext in (".xlsx", ".xls", ".txt", ".md", ".csv", ".json") else "rich_layout_recognition"
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(180.0, connect=20.0)) as client:
            response = await client.post(
                DEEPSEEK_FILES_URL,
                headers={"Authorization": "Bearer " + key},
                files=[("purpose", (None, purpose)), ("file", (filename, raw, mime))],
            )
        if response.status_code >= 400:
            raise HTTPException(502, "DeepSeek could not parse this document; check that it is valid and supported")
        payload = response.json()
        file_id = payload.get("id")
        if not isinstance(file_id, str) or not file_id.startswith("file-api-"):
            raise HTTPException(502, "DeepSeek returned an invalid document reference")
        return file_id
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(502, "Document parsing service is temporarily unavailable")


async def _deepseek_delete_file(file_id: Optional[str]):
    if not file_id:
        return
    key = os.environ.get("DEEPSEEK_API_KEY", "")
    if not key:
        raise HTTPException(503, "Document cleanup is not configured")
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.delete(DEEPSEEK_FILES_URL + "/" + file_id,
            headers={"Authorization": "Bearer " + key})
    if response.status_code >= 400 and response.status_code != 404:
        raise HTTPException(503, "Parsed document could not be deleted from the AI provider")


def _provider_file_id(extracted_text: Optional[str]) -> Optional[str]:
    if not extracted_text or not extracted_text.startswith(PROVIDER_FILE_PREFIX):
        return None
    try:
        value = json.loads(extracted_text[len(PROVIDER_FILE_PREFIX):])
        file_id = value.get("file_id")
        return file_id if isinstance(file_id, str) and file_id.startswith("file-api-") else None
    except (ValueError, AttributeError):
        return None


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
    # Validate actual bytes and container structure before passing files to external parsers.
    if not _has_valid_signature(ext, raw):
        raise HTTPException(415, "File signature does not match its declared type")
    _validate_office_zip(ext, raw)
    extracted, status = _extract(filename, expected, raw)
    provider_file_id = None
    if ext in (".pdf", ".doc", ".docx", ".pptx", ".ppt", ".xlsx", ".xls"):
        provider_file_id = await _deepseek_parse_upload(filename, raw, expected)
        purpose = "user_data" if ext in (".xlsx", ".xls") else "rich_layout_recognition"
        extracted = PROVIDER_FILE_PREFIX + json.dumps({"file_id": provider_file_id, "purpose": purpose})
        status = "ready"
    attachment_id = str(uuid.uuid4())
    safe_name = "".join(c if c.isalnum() or c in "._-" else "_" for c in filename)[:120]
    path = f"{user['id']}/{cid}/{attachment_id}/{safe_name}"
    try:
        await _storage_upload(path, raw, expected)
    except Exception:
        await _deepseek_delete_file(provider_file_id)
        raise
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
        await _deepseek_delete_file(provider_file_id)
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
        "select": "id,storage_path,extracted_text", "id": "eq." + aid,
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
    await _deepseek_delete_file(_provider_file_id(rows[0].get("extracted_text")))
    await _db("DELETE", "gaia_assistant_attachments", {
        "id": "eq." + aid, "conversation_id": "eq." + cid, "user_id": "eq." + user["id"],
    }, prefer="return=minimal")
    return {"ok": True}
