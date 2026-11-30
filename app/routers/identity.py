import os
import re
import httpx
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

router = APIRouter()

NINJA_SECRET = os.environ.get("NINJA_SECRET_KEY", "")
NINJA_BASE   = os.environ.get("NINJA_BASE_URL", "https://api.ninja.boucloud.io")
NINJA_LEVEL  = os.environ.get("NINJA_LOOKUP_LEVEL", "advanced")  # basic | advanced


class VerifyNinRequest(BaseModel):
    nin: str
    first_name: str | None = None
    last_name: str | None = None


def _split_name(full: str) -> tuple[str, str]:
    parts = (full or "").strip().split()
    if not parts:
        return "", ""
    if len(parts) == 1:
        return parts[0], ""
    return parts[0], " ".join(parts[1:])


@router.post("/verify-nin")
async def verify_nin(body: VerifyNinRequest, authorization: str = Header(None)):
    if not NINJA_SECRET:
        raise HTTPException(500, "NINJA_SECRET_KEY not configured on the server")

    nin = re.sub(r"\D", "", body.nin or "")
    if len(nin) != 11:
        raise HTTPException(400, "NIN must be exactly 11 digits")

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
        raise HTTPException(502, f"Ninja API unreachable: {e}")

    if resp.status_code == 401:
        raise HTTPException(502, "Ninja rejected the secret key — check NINJA_SECRET_KEY on Render")
    if resp.status_code == 402:
        raise HTTPException(402, "Ninja wallet balance too low — top up in the Ninja dashboard")
    if resp.status_code >= 400:
        raise HTTPException(502, f"Ninja error {resp.status_code}: {resp.text[:200]}")

    data = resp.json()
    status = data.get("status")

    if status == "not_found" or not data.get("data"):
        return {
            "verified": False,
            "reason": "not_found",
            "message": "No NIMC record found for that NIN",
            "nin": nin,
        }

    record = data["data"]
    first  = (record.get("first_name") or "").strip()
    middle = (record.get("middle_name") or "").strip()
    last   = (record.get("last_name") or "").strip()
    full   = " ".join(p for p in [first, middle, last] if p).strip()

    dob = (record.get("date_of_birth") or "").strip()
    redacted = record.get("redacted") or []
    dob_redacted = "date_of_birth" in redacted

    return {
        "verified": True,
        "nin": nin,
        "first_name": first,
        "middle_name": middle,
        "last_name": last,
        "full_name": full,
        "gender": record.get("gender") or "",
        "age": record.get("age"),
        "date_of_birth": dob if dob else None,
        "dob_redacted": dob_redacted,
        "level": record.get("level"),
        "photo_url": record.get("image") or None,
        "raw_status": status,
    }
