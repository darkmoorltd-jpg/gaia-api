import asyncio
import io
import uuid
import zipfile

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
        attachments._extract("notes.txt", "text/plain", b"\xff\xfe")
    assert error.value.status_code == 415


def test_malformed_pdf_signature_is_rejected():
    assert not attachments._has_valid_signature(".pdf", b"not-a-pdf")

def test_scanned_pdf_is_deferred_to_deepseek_ocr():
    text, status = attachments._extract("scan.pdf", "application/pdf", b"%PDF-1.7")
    assert text == ""
    assert status == "ready"


def test_docx_archive_is_validated_before_deepseek_parsing():
    document = Document()
    document.add_paragraph("GAIA document body")
    table = document.add_table(rows=1, cols=1)
    table.cell(0, 0).text = "GAIA table value"
    raw = io.BytesIO()
    document.save(raw)
    attachments._validate_office_zip(".docx", raw.getvalue())

def test_malformed_docx_archive_is_rejected():
    with pytest.raises(HTTPException) as error:
        attachments._validate_office_zip(".docx", bytes.fromhex("504b0304"))
    assert error.value.status_code == 415

def test_valid_image_is_marked_ready_for_deepseek_vision():
    raw = io.BytesIO()
    Image.new("RGB", (8, 8)).save(raw, format="JPEG")
    text, status = attachments._extract("leaf.jpg", "image/jpeg", raw.getvalue())
    assert text == ""
    assert status == "ready"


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


def test_owner_deletion_removes_storage_before_metadata(monkeypatch):
    uid, cid, aid = str(uuid.uuid4()), str(uuid.uuid4()), str(uuid.uuid4())
    events = []

    async def owned(conversation_id, user_id):
        assert (conversation_id, user_id) == (cid, uid)
        return {"id": cid, "user_id": uid}

    async def db(method, table, params=None, payload=None, prefer=None):
        events.append(("db", method, table))
        if method == "GET":
            return [{"id": aid, "storage_path": f"{uid}/{cid}/{aid}/note.txt"}]
        if method == "DELETE":
            return None
        raise AssertionError((method, table))

    class Response:
        status_code = 200

    class Client:
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return False
        async def request(self, method, url, **kwargs):
            events.append(("storage", method, kwargs["json"]["prefixes"]))
            return Response()

    monkeypatch.setattr(attachments, "_user", lambda auth: {"id": uid, "token": "test"})
    monkeypatch.setattr(attachments, "_owned_conversation", owned)
    monkeypatch.setattr(attachments, "_db", db)
    monkeypatch.setattr(attachments.httpx, "AsyncClient", lambda **kwargs: Client())

    result = asyncio.run(attachments.delete_attachment(cid, aid, "Bearer test"))
    assert result == {"ok": True}
    assert events[1][0] == "storage"
    assert events[2] == ("db", "DELETE", "gaia_assistant_attachments")


def test_storage_deletion_failure_preserves_attachment_metadata(monkeypatch):
    uid, cid, aid = str(uuid.uuid4()), str(uuid.uuid4()), str(uuid.uuid4())
    deleted_metadata = []

    async def owned(*args):
        return {"id": cid, "user_id": uid}

    async def db(method, table, params=None, payload=None, prefer=None):
        if method == "GET":
            return [{"id": aid, "storage_path": f"{uid}/{cid}/{aid}/note.txt"}]
        if method == "DELETE":
            deleted_metadata.append(True)
        return None

    class Response:
        status_code = 500

    class Client:
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return False
        async def request(self, *args, **kwargs):
            return Response()

    monkeypatch.setattr(attachments, "_user", lambda auth: {"id": uid, "token": "test"})
    monkeypatch.setattr(attachments, "_owned_conversation", owned)
    monkeypatch.setattr(attachments, "_db", db)
    monkeypatch.setattr(attachments.httpx, "AsyncClient", lambda **kwargs: Client())

    with pytest.raises(HTTPException) as error:
        asyncio.run(attachments.delete_attachment(cid, aid, "Bearer test"))
    assert error.value.status_code == 503
    assert deleted_metadata == []



def test_provider_file_reference_is_parsed_without_exposing_raw_document_text():
    stored = attachments.PROVIDER_FILE_PREFIX + '{"file_id":"file-api-test123","purpose":"rich_layout_recognition"}'
    assert attachments._provider_file_id(stored) == "file-api-test123"


def test_invalid_provider_file_reference_is_rejected():
    stored = attachments.PROVIDER_FILE_PREFIX + '{"file_id":"https://example.com/file"}'
    assert attachments._provider_file_id(stored) is None



@pytest.mark.parametrize(
    "extension,valid,invalid",
    [
        (".pptx", bytes.fromhex("504b0304") + b"valid", b"not-a-zip"),
        (".xlsx", bytes.fromhex("504b0304") + b"valid", b"not-a-zip"),
        (".ppt", bytes.fromhex("d0cf11e0a1b11ae1") + b"legacy", b"bad"),
        (".xls", bytes.fromhex("d0cf11e0a1b11ae1") + b"legacy", b"bad"),
        (".pdf", b"%PDF-1.7", b"not-a-pdf"),
    ],
)
def test_office_and_pdf_signatures_are_checked(extension, valid, invalid):
    assert attachments._has_valid_signature(extension, valid)
    assert not attachments._has_valid_signature(extension, invalid)


def test_pptx_archive_must_contain_presentation_manifest():
    raw = io.BytesIO()
    with zipfile.ZipFile(raw, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("ppt/presentation.xml", "<presentation/>")
    attachments._validate_office_zip(".pptx", raw.getvalue())


def test_xlsx_archive_must_contain_workbook_manifest():
    raw = io.BytesIO()
    with zipfile.ZipFile(raw, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("xl/workbook.xml", "<workbook/>")
    attachments._validate_office_zip(".xlsx", raw.getvalue())


def test_invalid_pptx_archive_is_rejected():
    raw = io.BytesIO()
    with zipfile.ZipFile(raw, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("xl/workbook.xml", "<workbook/>")
    with pytest.raises(HTTPException) as error:
        attachments._validate_office_zip(".pptx", raw.getvalue())
    assert error.value.status_code == 415



@pytest.mark.parametrize(
    "filename,mime,expected_purpose",
    [
        ("scan.pdf", "application/pdf", "rich_layout_recognition"),
        ("slides.pptx", attachments.ALLOWED[".pptx"], "rich_layout_recognition"),
        ("ledger.xlsx", attachments.ALLOWED[".xlsx"], "user_data"),
        ("notes.txt", "text/plain", "user_data"),
    ],
)
def test_deepseek_upload_uses_correct_document_parsing_purpose(monkeypatch, filename, mime, expected_purpose):
    calls = []
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-key")

    class Response:
        status_code = 200
        def json(self):
            return {"id": "file-api-test123"}

    class Client:
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return False
        async def post(self, url, headers, files):
            calls.append((url, headers, files))
            return Response()

    monkeypatch.setattr(attachments.httpx, "AsyncClient", lambda **kwargs: Client())
    result = asyncio.run(attachments._deepseek_parse_upload(filename, b"file-bytes", mime))
    assert result == "file-api-test123"
    assert calls[0][2][0][0] == "purpose"
    assert calls[0][2][0][1][1] == expected_purpose
    assert calls[0][2][1][0] == "file"



@pytest.mark.parametrize(
    "filename,mime",
    [
        ("scan.pdf", "application/pdf"),
        ("ledger.xlsx", attachments.ALLOWED[".xlsx"]),
    ],
)
def test_parsed_document_upload_persists_provider_reference(monkeypatch, filename, mime):
    uid, cid = str(uuid.uuid4()), str(uuid.uuid4())
    stored, saved, parsed = [], [], []

    if filename.endswith(".pdf"):
        raw = b"%PDF-1.7 scanned-image-only-pdf"
    else:
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("[Content_Types].xml", "<Types/>")
            archive.writestr("xl/workbook.xml", "<workbook/>")
        raw = buffer.getvalue()

    async def owned(conversation_id, user_id):
        return {"id": cid, "user_id": uid}

    async def parse(name, data, content_type):
        parsed.append((name, data, content_type))
        return "file-api-test123"

    async def storage(path, data, content_type):
        stored.append((path, data, content_type))

    async def db(method, table, params=None, payload=None, prefer=None):
        saved.append(payload)
        return [{"id": payload["id"]}]

    monkeypatch.setattr(attachments, "_user", lambda auth: {"id": uid, "token": "test"})
    monkeypatch.setattr(attachments, "_owned_conversation", owned)
    monkeypatch.setattr(attachments, "_deepseek_parse_upload", parse)
    monkeypatch.setattr(attachments, "_storage_upload", storage)
    monkeypatch.setattr(attachments, "_db", db)

    result = asyncio.run(attachments.upload_attachment(
        cid, make_upload(filename, mime, raw), "Bearer test"
    ))
    assert result["attachment"]["processing_status"] == "ready"
    assert len(parsed) == len(stored) == len(saved) == 1
    assert parsed[0][0] == filename
    assert saved[0]["extracted_text"].startswith(attachments.PROVIDER_FILE_PREFIX)
    assert saved[0]["processing_status"] == "ready"
