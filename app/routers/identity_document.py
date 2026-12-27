"""DarkmoorAI Identity Document Intelligence Engine.

Raw OCR text and document numbers are processed in memory only and are never
returned, logged, or persisted. Requires Azure Document Intelligence.
"""
import asyncio
import os
import re
import unicodedata
from datetime import datetime
from typing import Optional

import httpx
from fastapi import APIRouter, File, Form, Header, HTTPException, UploadFile

from app.routers.agent import _get_agent

router = APIRouter(prefix="/identity-document", tags=["Identity Document Intelligence"])
MAX_BYTES = 10 * 1024 * 1024
DOC_TYPES = {"nin_slip", "bvn_document", "voters_card", "international_passport", "drivers_licence"}


def _mask(value: Optional[str], keep: int = 4) -> Optional[str]:
    if not value:
        return None
    compact = re.sub(r"\s+", "", value)
    if len(compact) <= keep:
        return "*" * len(compact)
    return "*" * (len(compact) - keep) + compact[-keep:]


def _norm(value: Optional[str]) -> str:
    value = unicodedata.normalize("NFKD", value or "")
    return re.sub(r"[^A-Z0-9]", "", value.upper())


def _date_key(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    raw = value.strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(raw, fmt).strftime("%Y%m%d")
        except ValueError:
            pass
    return re.sub(r"\D", "", raw) if re.fullmatch(r"\d{8}", raw) else None


def _field(fields: dict, *names: str) -> Optional[str]:
    for name in names:
        item = fields.get(name)
        if isinstance(item, dict):
            value = item.get("valueString") or item.get("valueDate") or item.get("content")
            if value:
                return str(value).strip()
        elif item:
            return str(item).strip()
    return None


def _validate(doc_type: str, number: Optional[str], content: str, fields: dict) -> tuple[bool, str]:
    digits = re.sub(r"\D", "", number or "")
    compact = _norm(number)
    if doc_type in ("nin_slip", "bvn_document"):
        if len(digits) != 11:
            return False, "The extracted identity number is not 11 digits."
        return True, "11-digit identity number format detected."
    if doc_type == "voters_card":
        if len(compact) < 8 or len(compact) > 24:
            return False, "Voter identification number was not detected in an expected format."
        return True, "Voter identification number format detected; electoral-register validation is not performed."
    if doc_type == "international_passport":
        mrz = bool(re.search(r"P<[A-Z]{3}", content.upper())) and bool(re.search(r"[A-Z0-9<]{20,}", content.upper()))
        if not mrz:
            return False, "Passport MRZ could not be confidently detected. Submit a clear biodata page."
        if not number:
            return False, "Passport document number was not detected."
        return True, "Passport number and MRZ structure detected; issuing-authority validation is not performed."
    if doc_type == "drivers_licence":
        if len(compact) < 6 or len(compact) > 24:
            return False, "Driver's licence number was not detected in an expected format."
        return True, "Licence number format detected; licensing-authority validation is not performed."
    return False, "Unsupported document type."


@router.post("/ocr")
async def identity_document_ocr(
    document_type: str = Form(...),
    image: UploadFile = File(...),
    expected_number: Optional[str] = Form(None),
    expected_full_name: Optional[str] = Form(None),
    expected_date_of_birth: Optional[str] = Form(None),
    authorization: str = Header(None),
):
    if document_type not in DOC_TYPES:
        raise HTTPException(422, "Unsupported identity document type.")
    await _get_agent(authorization or "")
    raw = await image.read()
    if not raw or len(raw) > MAX_BYTES:
        raise HTTPException(413, "Document image must be between 1 byte and 10 MB.")
    if image.content_type not in ("image/jpeg", "image/png", "image/webp", "image/tiff", "application/pdf"):
        raise HTTPException(415, "Upload a JPEG, PNG, WEBP, TIFF or PDF document.")

    endpoint = os.environ.get("AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT", "").rstrip("/")
    key = os.environ.get("AZURE_DOCUMENT_INTELLIGENCE_KEY", "")
    if not endpoint or not key:
        raise HTTPException(503, "Identity document OCR is not configured. Contact the platform administrator.")

    headers = {"Ocp-Apim-Subscription-Key": key, "Content-Type": image.content_type}
    model_id = "prebuilt-idDocument" if document_type == "international_passport" else "prebuilt-read"
    analyze_url = endpoint + f"/documentintelligence/documentModels/{model_id}:analyze?api-version=2024-11-30"
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            start = await client.post(analyze_url, headers=headers, content=raw)
            if start.status_code not in (200, 202):
                raise HTTPException(503, "Document OCR provider rejected the image.")
            poll_url = start.headers.get("operation-location")
            if not poll_url:
                raise HTTPException(503, "Document OCR provider returned no operation reference.")
            result = None
            for _ in range(20):
                await asyncio.sleep(1)
                poll = await client.get(poll_url, headers={"Ocp-Apim-Subscription-Key": key})
                if poll.status_code != 200:
                    raise HTTPException(503, "Document OCR processing failed.")
                payload = poll.json()
                status = payload.get("status")
                if status == "succeeded":
                    result = payload.get("analyzeResult", {})
                    break
                if status == "failed":
                    raise HTTPException(422, "The document could not be read. Retake a clear, well-lit image.")
            if result is None:
                raise HTTPException(504, "Document OCR timed out. Please retry.")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(503, "Identity document OCR is temporarily unavailable.")

    documents = result.get("documents") or []
    fields = (documents[0].get("fields") or {}) if documents else {}
    content = result.get("content") or ""
    text_upper = content.upper()
    first_name = _field(fields, "FirstName", "GivenNames")
    last_name = _field(fields, "LastName", "Surname")
    name = _field(fields, "FullName", "Name") or " ".join(x for x in (first_name, last_name) if x) or None
    dob = _field(fields, "DateOfBirth", "BirthDate")
    if not name:
        surname = re.search(r"(?:SURNAME|LAST\s+NAME)\s*[:#-]\s*([A-Z][A-Z '\-]{1,40})", text_upper)
        given = re.search(r"(?:FIRST\s+NAME|GIVEN\s+NAME)\s*[:#-]\s*([A-Z][A-Z '\-]{1,40})", text_upper)
        if surname or given:
            name = " ".join(x.group(1).strip() for x in (given, surname) if x)
    if not dob:
        dob_match = re.search(r"(?:DATE\s+OF\s+BIRTH|BIRTH\s+DATE|DOB)\s*[:#-]\s*(\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{4})", text_upper)
        dob = dob_match.group(1) if dob_match else None
    number = _field(fields, "DocumentNumber", "PersonalNumber", "NationalIdNumber", "IdNumber")
    if document_type in ("nin_slip", "bvn_document") and not number:
        candidates = list(dict.fromkeys(re.findall(r"(?<!\d)\d{11}(?!\d)", content)))
        number = candidates[0] if len(candidates) == 1 else None
    elif document_type == "voters_card" and not number:
        match = re.search(r"(?:VIN|VOTER(?:S)?\s*(?:IDENTIFICATION)?\s*(?:NUMBER|NO\.?))\s*[:#-]?\s*([A-Z0-9]{8,24})", text_upper)
        number = match.group(1) if match else None
    elif document_type == "drivers_licence" and not number:
        match = re.search(r"(?:DRIVER'?S?\s*LICEN[CS]E|LICEN[CS]E)\s*(?:NUMBER|NO\.?|#)\s*[:#-]?\s*([A-Z0-9-]{6,24})", text_upper)
        number = match.group(1) if match else None

    valid, validation_message = _validate(document_type, number, content, fields)
    number_match = None
    if expected_number:
        number_match = bool(re.sub(r"\D", "", number or "") == re.sub(r"\D", "", expected_number))
    name_match = None
    if expected_full_name and name:
        name_match = _norm(name) == _norm(expected_full_name)
    dob_match = None
    if expected_date_of_birth and dob:
        dob_match = _date_key(dob) == _date_key(expected_date_of_birth)

    required_matches = [name_match, dob_match]
    if expected_number:
        required_matches.append(number_match)
    if not valid:
        status = "manual_review"
    elif any(value is False for value in required_matches):
        status = "mismatch"
    elif all(value is True for value in required_matches):
        status = "matched"
    else:
        status = "manual_review"

    return {
        "ok": True,
        "engine": "DarkmoorAI Identity Document Intelligence",
        "document_type": document_type,
        "status": status,
        "document_format_valid": valid,
        "validation_message": validation_message,
        "extracted": {
            "full_name": name,
            "date_of_birth": dob,
            "identity_number_masked": _mask(number),
        },
        "comparison": {
            "number_match": number_match,
            "name_match": name_match,
            "date_of_birth_match": dob_match,
        },
        "sensitive_values_returned": False,
        "official_verification_required": document_type in ("nin_slip", "bvn_document", "voters_card", "international_passport", "drivers_licence"),
        "message": "OCR is document-reading assistance only. It does not authenticate the document or replace NIMC, BVN, INEC, passport or driver-licensing authority verification.",
    }
