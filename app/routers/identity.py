import os
import re
import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter()

NINJA_SECRET = os.environ.get("NINJA_SECRET_KEY", "")
NINJA_BASE   = os.environ.get("NINJA_BASE_URL", "https://api.ninja.boucloud.io")
NINJA_LEVEL  = os.environ.get("NINJA_LOOKUP_LEVEL", "advanced")


class VerifyNinRequest(BaseModel):
    nin: str


@router.post("/verify-nin")
async def verify_nin(body: VerifyNinRequest):
    """
    Pure identity lookup. No auth required — caller is the GAIA mobile app
    acting on behalf of an agent. Returns full_name + date_of_birth + gender
    from NIMC via Ninja so the frontend can populate the form.
    """
    if not NINJA_SECRET:
        raise HTTPException(500, "NINJA_SECRET_KEY not configured on Render")

    nin = re.sub(r"\D", "", body.nin or "")
    if len(nin) != 11:
        raise HTTPException(400, "NIN must be exactly 11 digits")

    try:
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.post(
                f"{NINJA_BASE}/api/identity/identify",
                headers={
                    "Authorization": f"Bearer {NINJA_SECRET}",
                    "Content-Type": "application/json",
                },
                json={"idType": "nin", "mode": "lookup",
                      "idNumber": nin, "level": NINJA_LEVEL},
            )
    except httpx.TimeoutException:
        raise HTTPException(504, "Ninja API timed out")
    except httpx.RequestError as e:
        raise HTTPException(502, f"Ninja API unreachable: {e}")

    if resp.status_code == 401:
        raise HTTPException(502, "Ninja rejected the secret key — check NINJA_SECRET_KEY")
    if resp.status_code == 402:
        raise HTTPException(402, "Ninja wallet balance too low — top up in dashboard")
    if resp.status_code >= 400:
        raise HTTPException(502, f"Ninja error {resp.status_code}: {resp.text[:200]}")

    data = resp.json()
    status = data.get("status")
    if status == "not_found" or not data.get("data"):
        return {"verified": False, "reason": "not_found", "nin": nin,
                "message": "No NIMC record matches that NIN"}

    record = data["data"]
    first = (record.get("first_name") or "").strip()
    mid   = (record.get("middle_name") or "").strip()
    last  = (record.get("last_name") or "").strip()
    full  = " ".join(p for p in [first, mid, last] if p).strip()
    dob   = (record.get("date_of_birth") or "").strip()
    gender = (record.get("gender") or "").strip()
    redacted = record.get("redacted") or []

    return {
        "verified": True,
        "nin": nin,
        "full_name": full,
        "first_name": first,
        "middle_name": mid,
        "last_name": last,
        "date_of_birth": dob if dob else None,
        "gender": gender,
        "age": record.get("age"),
        "dob_redacted": "date_of_birth" in redacted,
        "level": record.get("level"),
        "photo_url": record.get("image") or None,
        "raw_status": status,
    }
