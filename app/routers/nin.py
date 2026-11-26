import os
import requests
from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel
from app.services.auth import verify_supabase_token

router = APIRouter()

# ─── Ninja.ng config — adjust to your dashboard ───
NINJA_BASE = os.environ.get("NINJA_API_BASE", "https://api.ninja.ng")
NINJA_PATH = os.environ.get("NINJA_API_PATH", "/api/v1/verify/nin")
NINJA_KEY  = os.environ.get("NINJA_API_KEY", "")


class NINRequest(BaseModel):
    nin: str


def _normalize(d: dict) -> dict:
    """Handle various response shapes Ninja.ng may return."""
    data = d.get("data") or d.get("result") or d
    first = data.get("firstname") or data.get("firstName") or data.get("first_name") or ""
    middle = data.get("middlename") or data.get("middleName") or data.get("middle_name") or ""
    last = data.get("surname") or data.get("lastName") or data.get("last_name") or data.get("lastname") or ""
    full = " ".join(filter(None, [first, middle, last])).strip()
    dob = data.get("birthdate") or data.get("dateOfBirth") or data.get("date_of_birth") or data.get("dob") or ""
    gender = (data.get("gender") or "").upper()
    if gender.startswith("M"):
        gender = "male"
    elif gender.startswith("F"):
        gender = "female"
    else:
        gender = gender.lower()
    return {
        "first_name": first,
        "middle_name": middle,
        "last_name": last,
        "full_name": full,
        "date_of_birth": dob,
        "gender": gender,
        "photo_url": data.get("photo") or data.get("photoUrl") or "",
    }


@router.post("/verify-nin")
async def verify_nin(req: NINRequest, authorization: str = Header(None)):
    # Auth gate
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Bearer token")
    token = authorization.split(" ", 1)[1]
    try:
        verify_supabase_token(token)
    except Exception as e:
        raise HTTPException(401, "Invalid token: " + str(e))

    nin = (req.nin or "").strip()
    if len(nin) != 11 or not nin.isdigit():
        raise HTTPException(400, "NIN must be 11 digits")

    if not NINJA_KEY:
        raise HTTPException(500, "NINJA_API_KEY not configured on Render")

    url = NINJA_BASE.rstrip("/") + NINJA_PATH
    headers = {
        "Authorization": f"Bearer {NINJA_KEY}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    try:
        r = requests.post(url, headers=headers, json={"nin": nin}, timeout=25)
    except requests.Timeout:
        raise HTTPException(504, "Ninja.ng timed out")
    except requests.RequestException as e:
        raise HTTPException(502, f"Ninja.ng unreachable: {e}")

    try:
        payload = r.json()
    except Exception:
        raise HTTPException(502, f"Ninja.ng returned non-JSON: {r.text[:200]}")

    # Detect success across common shapes
    ok = bool(
        payload.get("status") in ("success", "ok", True)
        or payload.get("success") is True
        or r.status_code == 200 and (payload.get("data") or payload.get("result"))
    )

    if not ok:
        msg = payload.get("message") or payload.get("error") or "Verification failed"
        return {"verified": False, "error": msg, "raw_status": r.status_code}

    norm = _normalize(payload)
    if not norm["full_name"]:
        return {"verified": False, "error": "Ninja.ng returned empty name"}

    return {"verified": True, "nin": nin, **norm}
