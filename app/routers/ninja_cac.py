import os
import re
import uuid
import requests
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

from app.services.auth import verify_supabase_token

router = APIRouter(prefix="/kyb", tags=["business-verification"])

class CacLookupRequest(BaseModel):
    registration_number: str = Field(..., min_length=5, max_length=24)
    registration_type: str = Field(default="RC", pattern="^(RC|BN|IT)$")

@router.post("/cac/verify")
async def verify_cac(payload: CacLookupRequest, authorization: str = Header(None)):
    """Verify a Nigerian business directly against the CAC registry through Ninja."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Bearer token")
    try:
        user = verify_supabase_token(authorization.split(" ", 1)[1])
    except Exception:
        raise HTTPException(401, "Invalid token")

    secret = os.environ.get("NINJA_SECRET_KEY")
    if not secret:
        raise HTTPException(503, "CAC verification is not configured")

    raw = payload.registration_number.strip().upper()
    match = re.fullmatch(r"(RC|BN|IT)?[-/ ]?(\d{5,15})", raw)
    if not match:
        raise HTTPException(422, "Enter a valid CAC registration number")
    prefix, digits = match.groups()
    reg_type = prefix or payload.registration_type
    if prefix and prefix != payload.registration_type:
        raise HTTPException(422, "Registration number prefix does not match selected CAC register")

    reference = "gaia-warehouse-" + str(user.get("sub"))[:8] + "-" + uuid.uuid4().hex[:16]
    try:
        response = requests.post(
            "https://api.ninja.boucloud.io/api/company/lookup",
            headers={"Authorization": "Bearer " + secret, "Content-Type": "application/json"},
            json={"reg_number": digits, "reg_type": reg_type, "reference": reference},
            timeout=18,
        )
    except requests.RequestException:
        raise HTTPException(503, "CAC registry verification is temporarily unavailable. Please retry.")

    if response.status_code == 401 or response.status_code == 403:
        print("[ninja-cac] provider credentials rejected", flush=True)
        raise HTTPException(503, "CAC verification service is not configured correctly")
    if response.status_code == 429:
        raise HTTPException(503, "CAC verification is busy. Please retry shortly.")
    if response.status_code >= 500:
        raise HTTPException(503, "CAC registry is temporarily unavailable. No application fee has been charged.")
    if response.status_code != 200:
        raise HTTPException(502, "CAC verification request could not be completed")

    try:
        result = response.json()
    except ValueError:
        raise HTTPException(502, "CAC verification returned an invalid response")

    if result.get("status") != "found" or not isinstance(result.get("data"), dict):
        return {"ok": True, "verified": False, "status": result.get("status", "not_found"),
                "reference": response.headers.get("X-Reference", reference), "company": None}

    company = result["data"]
    return {
        "ok": True,
        "verified": True,
        "status": "found",
        "reference": response.headers.get("X-Reference", reference),
        "company": {
            "registration_number": company.get("reg_number"),
            "registration_type": company.get("reg_type"),
            "registered_name": company.get("name"),
            "registry_status": company.get("status"),
            "company_type": company.get("company_type"),
            "nature_of_business": company.get("nature_of_business"),
            "registered_address": company.get("address"),
            "directors": company.get("directors") or [],
        },
    }
