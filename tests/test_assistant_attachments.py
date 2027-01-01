import asyncio
import io
import uuid

import pytest
from fastapi import HTTPException
from starlette.datastructures import Headers, UploadFile
from docx import Document
from PIL import Image

from app.routers import assistant_attachments as attachments


def make_upload(name: str, mime: str, raw: bytes) -> UploadFile:
    return UploadFile(
        filename=name,
        file=io.BytesIO(raw),
        headers=Headers({"content-type": mime}),
    )


def test_utf8_text_is_extracted():
    text, status = attachments._extract("notes.txt", "text/plain", "GAIA document".encode())
    assert text == "GAIA document"
    assert status == "ready"


def test_non_utf8_text_is_rejected():
    with pytest.raises(HTTPException) as error:
        attachments._extract("notes.txt", "text/plain", b"\\xff\\xfe")
    assert error.value.status_code == 415


def test_malformed_pdf_is_rejected():
    with pytest.raises(HTTPException) as error:
        attachments._extract("broken.pdf", "application/pdf", b"%PDF-1.4")
    assert error.value.status_code == 415


def test_docx_text_and_table_content_are_extracted():
    document = Document()
    document.add_paragraph("GAIA document body")
    table = document.add_table(rows=1, cols=1)
    table.cell(0, 0).text = "GAIA table value"
    raw = io.BytesIO()
    document.save(raw)
    text, status = attachments._extract("notes.docx", attachments.ALLOWED[".docx"], raw.getvalue())
    assert "GAIA document body" in text
    assert "GAIA table value" in text
    assert status == "ready"


def test_malformed_docx_archive_is_rejected():
    with pytest.raises(HTTPException) as error:
        attachments._extract("broken.docx", attachments.ALLOWED[".docx"], b"PK\\x03\\x04")
    assert error.value.status_code == 415


def test_valid_image_is_stored_but_not_misrepresented_as_analysed():
    raw = io.BytesIO()
    Image.new("RGB", (8, 8)).save(raw, format="JPEG")
    text, status = attachments._extract("leaf.jpg", "image/jpeg", raw.getvalue())
    assert text == ""
    assert status == "unsupported"


def test_image_extension_and_content_must_match():
    raw = io.BytesIO()
    Image.new("RGB", (8, 8)).save(raw, format="PNG")
    with pytest.raises(HTTPException) as error:
        attachments._extract("leaf.jpg", "image/jpeg", raw.getvalue())
    assert error.value.status_code == 415


def test_upload_persists_metadata_only_after_owner_and_storage_checks(monkeypatch):
    uid = str(uuid.uuid4())
    cid = str(uuid.uuid4())
    stored = []
    saved = []

    async def owned(conversation_id, user_id):
        assert conversation_id == cid
        assert user_id == uid
        return {"id": cid, "user_id": uid}

    async def storage(path, raw, mime):
        stored.append((path, raw, mime))

    async def db(method, table, params=None, payload=None, prefer=None):
        if method == "POST" and table == "gaia_assistant_attachments":
            saved.append(payload)
            return [{"id": payload["id"]}]
        raise AssertionError(f"Unexpected database call: {method} {table}")

    monkeypatch.setattr(attachments, "_user", lambda auth: {"id": uid, "token": "test"})
    monkeypatch.setattr(attachments, "_owned_conversation", owned)
    monkeypatch.setattr(attachments, "_storage_upload", storage)
    monkeypatch.setattr(attachments, "_db", db)

    result = asyncio.run(attachments.upload_attachment(
        cid,
        make_upload("notes.txt", "text/plain", b"document evidence"),
        "Bearer test",
    ))
    assert result["attachment"]["processing_status"] == "ready"
    assert len(stored) == 1
    assert len(saved) == 1
    assert saved[0]["user_id"] == uid
    assert saved[0]["conversation_id"] == cid
    assert saved[0]["extracted_text"] == "document evidence"


def test_foreign_conversation_rejected_before_storage(monkeypatch):
    cid = str(uuid.uuid4())
    stored = []

    async def owned(conversation_id, user_id):
        raise HTTPException(404, "Conversation not found")

    async def storage(*args):
        stored.append(args)

    monkeypatch.setattr(attachments, "_user", lambda auth: {"id": str(uuid.uuid4()), "token": "test"})
    monkeypatch.setattr(attachments, "_owned_conversation", owned)
    monkeypatch.setattr(attachments, "_storage_upload", storage)

    with pytest.raises(HTTPException) as error:
        asyncio.run(attachments.upload_attachment(
            cid,
            make_upload("notes.txt", "text/plain", b"private"),
            "Bearer test",
        ))
    assert error.value.status_code == 404
    assert stored == []


def test_mime_mismatch_is_rejected_before_storage(monkeypatch):
    uid = str(uuid.uuid4())
    cid = str(uuid.uuid4())
    stored = []

    async def owned(*args):
        return {"id": cid, "user_id": uid}

    async def storage(*args):
        stored.append(args)

    monkeypatch.setattr(attachments, "_user", lambda auth: {"id": uid, "token": "test"})
    monkeypatch.setattr(attachments, "_owned_conversation", owned)
    monkeypatch.setattr(attachments, "_storage_upload", storage)

    with pytest.raises(HTTPException) as error:
        asyncio.run(attachments.upload_attachment(
            cid,
            make_upload("notes.pdf", "text/plain", b"not a pdf"),
            "Bearer test",
        ))
    assert error.value.status_code == 415
    assert stored == []
