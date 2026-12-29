"""Canonical international phone-number parsing for GAIA APIs."""
from __future__ import annotations
import re
from typing import Optional
import phonenumbers
from phonenumbers import NumberParseException, PhoneNumberFormat

def normalize_phone_e164(value: str, country_code: Optional[str] = None) -> str:
    """Validate and return E.164; local input requires an ISO region."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Phone number is required")
    raw = value.strip()
    if re.search(r"[^0-9+().\-\s]", raw):
        raise ValueError("Phone number contains unsupported characters")
    if raw.count("+") > 1 or ("+" in raw and not raw.startswith("+")):
        raise ValueError("Phone number has an invalid international prefix")
    region = None if raw.startswith("+") else (country_code or "").strip().upper()
    if not raw.startswith("+") and not re.fullmatch(r"[A-Z]{2}", region):
        raise ValueError("Country code is required for local phone numbers")
    try:
        parsed = phonenumbers.parse(raw, region)
    except NumberParseException as exc:
        raise ValueError("Phone number is not valid for the selected country") from exc
    if not phonenumbers.is_possible_number(parsed) or not phonenumbers.is_valid_number(parsed):
        raise ValueError("Phone number is not valid for the selected country")
    if country_code and raw.startswith("+"):
        expected = country_code.strip().upper()
        actual = phonenumbers.region_code_for_number(parsed)
        if actual and actual != "001" and actual != expected:
            raise ValueError("Phone number does not match the selected country")
    return phonenumbers.format_number(parsed, PhoneNumberFormat.E164)

def phone_region_code(value: str, country_code: Optional[str] = None) -> str:
    """Return the ISO region resolved by libphonenumber for a valid number."""
    region = None if value.strip().startswith("+") else (country_code or "").strip().upper()
    try:
        parsed = phonenumbers.parse(value.strip(), region)
    except NumberParseException as exc:
        raise ValueError("Phone number is not valid for the selected country") from exc
    resolved = phonenumbers.region_code_for_number(parsed)
    if not resolved or resolved == "001":
        raise ValueError("A supported country region is required for this phone number")
    return resolved
