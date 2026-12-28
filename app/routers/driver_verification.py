import os
import re
import uuid
from datetime import date

import requests
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

from app.services.auth import verify_supabase_token
from app.routers.driver_due_diligence import _driver_id, persist_check

router = APIRouter(prefix="/kyc", tags=["driver-verification"])


class DriverLicenseVerifyRequest(BaseModel):
    license_number: str = Field(..., min_length=5, max_length=40)
    first_name: str = Field(..., min_length=1, max_length=80)
    last_name: str = Field(..., min_length=1, max_length=80)
    date_of_birth: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")


@router.post("/driver-license/verify")
async def verify_driver_license(
    payload: DriverLicenseVerifyRequest,
    authorization: str = Header(None),
):
    """Verify a Nigerian driver's licence against its issuing authority through Ninja."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Bearer token")

    try:
        user = verify_supabase_token(authorization.split(" ", 1)[1])
    except Exception:
        raise HTTPException(401, "Invalid token")

    secret = os.environ.get("NINJA_SECRET_KEY")
    if not secret:
        raise HTTPException(503, "Driver licence verification is not configured")

    driver_id = _driver_id(user.get("sub"))

    license_number = re.sub(r"\s+", "", payload.license_number).upper()
    if not re.fullmatch(r"[A-Z0-9/-]{5,40}", license_number):
        raise HTTPException(422, "Enter a valid driver's licence number")

    if payload.date_of_birth:
        try:
            date.fromisoformat(payload.date_of_birth)
        except ValueError:
            raise HTTPException(422, "Date of birth must be a real date in YYYY-MM-DD format")

    first_name = payload.first_name.strip()
    last_name = payload.last_name.strip()
    if not first_name or not last_name:
        raise HTTPException(422, "First name and last name are required")

    first_name = payload.first_name.strip()
    last_name = payload.last_name.strip()
    if not first_name or not last_name:
        raise HTTPException(422, "First name and last name are required")

    reference = "gaia-driver-" + str(user.get("sub", ""))[:8] + "-" + uuid.uuid4().hex[:16]
    body = {
        "idType": "ndl",
        "mode": "verify",
        "idNumber": license_number,
        "firstName": first_name,
        "lastName": last_name,
        "reference": reference,
    }
    if payload.date_of_birth:
        body["dateOfBirth"] = payload.date_of_birth

    try:
        response = requests.post(
            os.environ.get("NINJA_BASE_URL", "https://api.ninja.boucloud.io").rstrip("/")
            + "/api/identity/identify",
            headers={
                "Authorization": "Bearer " + secret,
                "Content-Type": "application/json",
            },
            json=body,
            timeout=25,
        )
    except requests.RequestException:
        persist_check(driver_id, "driver_license", "unavailable", "ninja", provider_reference=reference, summary={"reason": "provider_unavailable"}, created_by=user.get("sub"))
        raise HTTPException(503, "Driver licence registry is temporarily unavailable")

    if response.status_code in (401, 403):
        persist_check(driver_id, "driver_license", "unavailable", "ninja", provider_reference=reference, summary={"reason": "provider_configuration_error"}, created_by=user.get("sub"))
        raise HTTPException(503, "Ninja credentials or account permissions are not configured")
    if response.status_code == 429:
        persist_check(driver_id, "driver_license", "unavailable", "ninja", provider_reference=reference, summary={"reason": "provider_rate_limited"}, created_by=user.get("sub"))
        raise HTTPException(503, "Verification service is busy; retry shortly")
    if response.status_code >= 500:
        persist_check(driver_id, "driver_license", "unavailable", "ninja", provider_reference=reference, summary={"reason": "provider_server_error"}, created_by=user.get("sub"))
        raise HTTPException(503, "Driver licence registry is temporarily unavailable")
    if response.status_code != 200:
        persist_check(driver_id, "driver_license", "unavailable", "ninja", provider_reference=reference, summary={"reason": "provider_request_rejected"}, created_by=user.get("sub"))
        raise HTTPException(502, "Driver licence verification request was rejected")

    try:
        result = response.json()
    except ValueError:
        persist_check(driver_id, "driver_license", "unavailable", "ninja", provider_reference=reference, summary={"reason": "invalid_provider_json"}, created_by=user.get("sub"))
        raise HTTPException(502, "Ninja returned an invalid response")

    if not isinstance(result, dict):
        persist_check(driver_id, "driver_license", "unavailable", "ninja", provider_reference=reference, summary={"reason": "unexpected_provider_response"}, created_by=user.get("sub"))
        raise HTTPException(502, "Ninja returned an unexpected response")

    # Ninja's documented verify response uses verified, recommendation, score and fields.
    verified = result.get("verified") is True
    recommendation = result.get("recommendation")
    verdict = (
        "verified"
        if verified and recommendation == "accept"
        else recommendation
        if recommendation in ("review", "reject")
        else "review"
    )

    fields = result.get("fields")
    if not isinstance(fields, (list, dict)):
        fields = []

    # Persist a minimized, append-only audit record before reporting success.
    raw_score = result.get("score")
    try:
        score = float(raw_score) if raw_score is not None else None
        if score is not None and not 0 <= score <= 100:
            score = None
    except (TypeError, ValueError):
        score = None
    status = "verified" if verified and recommendation == "accept" else (
        "rejected" if recommendation == "reject" else "review"
    )
    provider_reference = response.headers.get("X-Reference", reference)
    persist_check(
        driver_id, "driver_license", status, "ninja",
        provider_reference=provider_reference, score=score,
        summary={
            "verified": status == "verified",
            "recommendation": recommendation if recommendation in ("accept", "review", "reject") else "review",
            "field_count": len(fields),
        },
        created_by=user.get("sub"),
    )
    # Do not echo the submitted licence number or raw provider response to the client.
    return {
        "ok": True, "verified": status == "verified", "verdict": verdict,
        "score": score, "fields": fields, "reference": provider_reference,
        "provider": "ninja", "persisted": True,
    }
