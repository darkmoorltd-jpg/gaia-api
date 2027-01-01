import pytest
from fastapi import HTTPException
from app.routers.assistant_attachments import _extract


def test_utf8_text_is_extracted():
    text, status = _extract("notes.txt", "text/plain", "GAIA document".encode())
    assert text == "GAIA document"
    assert status == "ready"


def test_non_utf8_text_is_rejected():
    with pytest.raises(HTTPException) as error:
        _extract("notes.txt", "text/plain", b"\xff\xfe")
    assert error.value.status_code == 415


def test_images_are_stored_but_not_misrepresented_as_analysed():
    text, status = _extract("leaf.jpg", "image/jpeg", b"\xff\xd8\xff")
    assert text == ""
    assert status == "unsupported"


def test_empty_or_scanned_pdf_without_text_is_not_marked_ready():
    text, status = _extract("scan.pdf", "application/pdf", b"%PDF-1.4")
    assert text == ""
    assert status == "unsupported"
