import os
import re
import logging
import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

log = logging.getLogger(__name__)
router = APIRouter()

NINJA_SECRET = os.environ.get("NINJA_SECRET_KEY", "")
NINJA_BASE   = os.environ.get("NINJA_BASE_URL", "https://api.ninja.boucloud.io")
NINJA_LEVEL  = os.environ.get("NINJA_LOOKUP_LEVEL", "basic")
NINJA_MODE   = os.environ.get("NINJA_MODE", "verify")


class VerifyNinRequest(BaseModel):
    nin: str
    first_name: str | None = None
    middle_name: str | None = None
    last_name: str | None = None
    date_of_birth: str | None = None


def _split_dob(dob: str | None):
    """Accept 2000-09-04, 04/09/2000, 04-09-2000; return ISO or None."""
    if not dob:
        return None
    s = str(dob).strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return s
    m = re.fullmatch(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})", s)
    if m:
        return f"{m.group(3)}-{m.group(2).zfill(2)}-{m.group(1).zfill(2)}"
    return None


def _map_error(status: int, body_text: str) -> str:
    if status == 401:
        return "NINJA_SECRET_KEY rejected — check Render env (must be sk_, not pk_)"
    if status == 402:
        return "Ninja wallet balance too low — top up in dashboard"
    if status == 404:
        return "Ninja endpoint not found — check NINJA_BASE_URL"
    if status == 422:
        return f"Ninja rejected payload format: {body_text[:200]}"
    if status == 429:
        return "Ninja rate limit hit — slow down"
    if status >= 500:
        return f"Ninja server error {status}"
    return f"Ninja HTTP {status}: {body_text[:200]}"


@router.post("/verify-nin")
async def verify_nin(body: VerifyNinRequest):
    if not NINJA_SECRET:
        raise HTTPException(500, "NINJA_SECRET_KEY not configured")

    nin = re.sub(r"\D", "", body.nin or "")
    if len(nin) != 11:
        raise HTTPException(400, "NIN must be exactly 11 digits")

    if NINJA_MODE == "verify":
        if not (body.first_name and body.last_name and body.date_of_birth):
            raise HTTPException(400, "verify mode requires first_name, last_name, and date_of_birth")
        dob_iso = _split_dob(body.date_of_birth)
        if not dob_iso:
            raise HTTPException(400, "date_of_birth must be YYYY-MM-DD or DD-MM-YYYY")

        payload = {
            "idType": "nin",
            "mode": "verify",
            "idNumber": nin,
            "firstName": body.first_name.strip().upper(),
            "lastName": body.last_name.strip().upper(),
            "dateOfBirth": dob_iso,
            "reference": f"gaia-verify-{nin[-4:]}-{int.from_bytes(nin.encode(), 'big') % 100000}",
        }
        if body.middle_name:
            payload["middleName"] = body.middle_name.strip().upper()
    else:
        payload = {
            "idType": "nin",
            "mode": "lookup",
            "idNumber": nin,
            "level": NINJA_LEVEL,
        }

    try:
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.post(
                f"{NINJA_BASE}/api/identity/identify",
                headers={
                    "Authorization": f"Bearer {NINJA_SECRET}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
    except httpx.TimeoutException:
        raise HTTPException(504, "Ninja API timed out — try again")
    except httpx.RequestError as e:
        raise HTTPException(502, f"Ninja unreachable: {e.__class__.__name__}")

    if resp.status_code >= 400:
        msg = _map_error(resp.status_code, resp.text)
        log.warning("ninja error status=%s", resp.status_code)
        raise HTTPException(502, msg)

    data = resp.json()
    status = data.get("status")
    inner = data.get("data") or {}

    if status == "not_found":
        return {
            "verified": False,
            "matched": False,
            "reason": "not_found",
            "nin": nin,
            "message": "No NIMC record found for that NIN",
        }

    if NINJA_MODE == "verify":
        matched = bool(inner.get("matched"))
        return {
            "verified": matched,
            "matched": matched,
            "nin": nin,
            "first_name": body.first_name.upper() if matched else None,
            "middle_name": (body.middle_name or "").upper() if matched else None,
            "last_name": body.last_name.upper() if matched else None,
            "full_name": " ".join(p for p in [
                (body.first_name or "").upper(),
                (body.middle_name or "").upper(),
                (body.last_name or "").upper(),
            ] if p) if matched else None,
            "date_of_birth": dob_iso if matched else None,
            "age": inner.get("age"),
            "gender": (inner.get("gender") or "").lower() or None,
            "photo_url": inner.get("image") or None,
            "mode": "verify",
            "raw_status": status,
        }

    first = (inner.get("first_name") or "").strip()
    mid   = (inner.get("middle_name") or "").strip()
    last  = (inner.get("last_name") or "").strip()
    full  = " ".join(p for p in [first, mid, last] if p).strip()
    dob   = (inner.get("date_of_birth") or "").strip()
    redacted = inner.get("redacted") or []
    return {
        "verified": True,
        "matched": True,
        "nin": nin,
        "first_name": first,
        "middle_name": mid,
        "last_name": last,
        "full_name": full,
        "gender": (inner.get("gender") or "").lower(),
        "age": inner.get("age"),
        "date_of_birth": dob if dob else None,
        "dob_redacted": "date_of_birth" in redacted,
        "level": inner.get("level"),
        "photo_url": inner.get("image") or None,
        "mode": "lookup",
        "raw_status": status,
    }
