import os
import secrets
from datetime import datetime, timezone
import httpx
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel
from typing import Optional
from app.routers.nin import NINRequest, verify_nin

router = APIRouter()

SUPABASE_URL = os.environ.get("SUPABASE_URL", "https://pxvtvuwlpzwlkdoxjrep.supabase.co")
SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")
NINJA_API_KEY = os.environ.get("NINJA_API_KEY", "")
NINJA_PUBLIC_KEY = os.environ.get("NINJA_PUBLIC_KEY", "")
# Ninja default — override with NINJA_BASE_URL env if different
NINJA_BASE_URL = os.environ.get("NINJA_BASE_URL", "https://api.ninja.com.ng")
NINJA_PATH = os.environ.get("NINJA_VERIFY_PATH", "/v1/nin")   # common path



class RegisterFarmerBody(BaseModel):
    full_name: str
    phone: str
    nin: str
    bvn: str
    email: Optional[str] = None
    password: Optional[str] = None
    state: str
    lga: Optional[str] = None
    crop: Optional[str] = None
    farm_size_acres: Optional[float] = 1.0
    gps_lat: Optional[float] = None
    gps_lng: Optional[float] = None
    notes: Optional[str] = None

class NINVerifyRequest(BaseModel):
    nin: str
    first_name: Optional[str] = None
    last_name: Optional[str] = None

class BVNVerifyRequest(BaseModel):
    bvn: str
    full_name: str
    date_of_birth: str




def normalize_phone(p: str) -> str:
    p = (p or "").strip().replace(" ", "").replace("-", "").replace("+", "")
    if p.startswith("0"):
        return "234" + p[1:]
    if p.startswith("234"):
        return p
    return ("234" + p) if p else ""


async def _get_agent(authorization: str):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Bearer token")
    token = authorization.split(" ", 1)[1]

    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(
            SUPABASE_URL + "/auth/v1/user",
            headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + token},
        )
        if r.status_code != 200:
            raise HTTPException(401, "Invalid token")
        user = r.json()
        user_id = user.get("id")
        if not user_id:
            raise HTTPException(401, "No user in token")

        r2 = await client.get(
            SUPABASE_URL + "/rest/v1/user_profiles",
            params={"select": "role,agent_code,agent_zone", "user_id": "eq." + user_id},
            headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY},
        )
        if r2.status_code != 200 or not r2.json():
            raise HTTPException(403, "Profile not found")
        prof = r2.json()[0]
        if prof.get("role") != "agent":
            raise HTTPException(403, "Not an agent account")

        # A role string alone is not an approval decision. Require a live
        # agent record and an enabled account on every privileged agent call.
        r3 = await client.get(
            SUPABASE_URL + "/rest/v1/agents",
            params={"select": "status,suspended_reason", "user_id": "eq." + user_id, "limit": "1"},
            headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY},
        )
        if r3.status_code != 200:
            raise HTTPException(503, "Could not validate agent approval status")
        if not r3.json():
            raise HTTPException(403, "Agent account has not been approved")
        agent = r3.json()[0]
        if (agent.get("status") or "").lower() != "active":
            raise HTTPException(403, "Agent account is inactive or suspended")
        r4 = await client.get(
            SUPABASE_URL + "/rest/v1/user_profiles",
            params={"select": "account_status,banned_until", "user_id": "eq." + user_id, "limit": "1"},
            headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY},
        )
        if r4.status_code != 200 or not r4.json():
            raise HTTPException(503, "Could not validate agent account status")
        account = r4.json()[0]
        if (account.get("account_status") or "active").lower() not in ("active", "verified"):
            raise HTTPException(403, "Agent account is disabled")
        banned_until = account.get("banned_until")
        if banned_until:
            try:
                if datetime.fromisoformat(banned_until.replace("Z", "+00:00")) > datetime.now(timezone.utc):
                    raise HTTPException(403, "Agent account is temporarily restricted")
            except ValueError:
                raise HTTPException(503, "Agent account restriction state is invalid")
        return user_id, prof


@router.post("/verify-bvn")
async def verify_bvn(body: BVNVerifyRequest, authorization: str = Header(None)):
    """Server-side BVN validation. Never logs or returns BVN biodata."""
    if not SERVICE_KEY:
        raise HTTPException(500, "Service key not configured")
    agent_id, _agent_prof = await _get_agent(authorization)
    bvn = (body.bvn or "").strip()
    if len(bvn) != 11 or not bvn.isdigit():
        raise HTTPException(400, "BVN must be exactly 11 digits")
    if not body.full_name.strip() or not body.date_of_birth:
        raise HTTPException(400, "Full name and date of birth are required for BVN matching")

    secret = os.environ.get("DOJAH_SECRET_KEY", "")
    app_id = os.environ.get("DOJAH_APP_ID", "")
    base_url = os.environ.get("DOJAH_BASE_URL", "").rstrip("/")
    processing_approved = os.environ.get("DOJAH_PROCESSING_APPROVED", "").lower() == "true"
    if not secret or not app_id or not base_url or not processing_approved:
        raise HTTPException(503, "BVN verification is not activated. Provider credentials, legal approval and a configured environment are required.")
    if base_url not in ("https://sandbox.dojah.io", "https://api.dojah.io"):
        raise HTTPException(503, "BVN provider base URL is not on the approved host allowlist")

    parts = body.full_name.strip().split()
    first_name = parts[0]
    last_name = parts[-1] if len(parts) > 1 else ""
    if not last_name:
        raise HTTPException(400, "Enter the farmer's full legal name as recorded on the identity document")

    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.get(
                base_url + "/api/v1/kyc/bvn",
                params={
                    "bvn": bvn,
                    "first_name": first_name,
                    "last_name": last_name,
                    "dob": body.date_of_birth[:10],
                },
                headers={"Authorization": secret, "AppId": app_id, "Accept": "application/json"},
            )
            if response.status_code == 401:
                raise HTTPException(503, "BVN verification provider credentials were rejected")
            if response.status_code in (400, 404):
                raise HTTPException(422, "BVN was not found or did not pass identity validation")
            if response.status_code in (402, 424, 429) or response.status_code < 200 or response.status_code >= 300:
                raise HTTPException(503, "BVN verification provider is unavailable or requires billing attention; registration is blocked")
            payload = response.json()
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(503, "Could not reach the BVN verification provider")

    if not isinstance(payload, dict):
        raise HTTPException(503, "BVN verification provider returned an invalid response")
    entity = payload.get("entity") or payload.get("data") or {}
    if not isinstance(entity, dict):
        raise HTTPException(422, "BVN could not be verified")
    bvn_result = entity.get("bvn") or {}
    first_result = entity.get("first_name") or entity.get("firstName") or {}
    last_result = entity.get("last_name") or entity.get("lastName") or {}
    dob_result = entity.get("dob") or entity.get("date_of_birth") or entity.get("dateOfBirth") or {}
    def matched(result):
        return isinstance(result, dict) and result.get("status") is True
    if not all(matched(result) for result in (bvn_result, first_result, last_result)):
        raise HTTPException(422, "BVN or full-name fields did not match the official record")
    # The provider's documented response example omits a DOB result object even
    # when DOB is supplied. If a DOB status is returned, it must be a match.
    if isinstance(dob_result, dict) and dob_result.get("status") is not True:
        raise HTTPException(422, "Date of birth did not match the official BVN record")
    for result in (first_result, last_result):
        confidence = result.get("confidence_value")
        if confidence is not None:
            try:
                confidence_score = float(confidence)
            except (TypeError, ValueError):
                raise HTTPException(503, "BVN provider returned an invalid name-confidence score")
            if confidence_score < 90:
                raise HTTPException(422, "BVN name match confidence is below the required threshold")

    provider_reference = str(entity.get("reference") or entity.get("reference_id") or "")[:120] or None
    async with httpx.AsyncClient(timeout=15) as proof_client:
        await proof_client.delete(
            SUPABASE_URL + "/rest/v1/farmer_bvn_verification_proofs",
            params={"agent_id": "eq." + agent_id, "expires_at": "lt." + datetime.now(timezone.utc).isoformat()},
            headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY},
        )
        proof = await proof_client.post(
            SUPABASE_URL + "/rest/v1/farmer_bvn_verification_proofs",
            headers={
                "apikey": SERVICE_KEY,
                "Authorization": "Bearer " + SERVICE_KEY,
                "Content-Type": "application/json",
                "Prefer": "return=minimal",
            },
            json={
                "bvn": bvn,
                "agent_id": agent_id,
                "provider": "dojah",
                "provider_reference": provider_reference,
            },
        )
        if proof.status_code not in (200, 201, 204):
            raise HTTPException(503, "Could not persist BVN verification proof; registration is blocked")
    return {"verified": True, "provider": "authorised_identity_provider", "message": "BVN verified successfully"}


@router.post("/agent/register-farmer")
async def register_farmer(body: RegisterFarmerBody, authorization: str = Header(None)):
    if not SERVICE_KEY:
        raise HTTPException(500, "Service key not configured")

    agent_id, _agent_prof = await _get_agent(authorization)

    # Both identity numbers are mandatory; reject before calling external verification.
    bvn = (body.bvn or '').strip()
    if len(bvn) != 11 or not bvn.isdigit():
        raise HTTPException(400, 'BVN must be exactly 11 digits')
    # Require a short-lived server-issued BVN proof bound to this agent and number.
    async with httpx.AsyncClient(timeout=15) as bvn_client:
        bvn_proof = await bvn_client.get(
            SUPABASE_URL + "/rest/v1/farmer_bvn_verification_proofs",
            params={
                "select": "id",
                "bvn": "eq." + bvn,
                "agent_id": "eq." + agent_id,
                "expires_at": "gt." + datetime.now(timezone.utc).isoformat(),
                "limit": "1",
            },
            headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY},
        )
        if bvn_proof.status_code != 200:
            raise HTTPException(503, "Could not validate BVN verification proof")
        if not bvn_proof.json():
            raise HTTPException(422, "Verify the farmer's BVN before registration")

    # Never trust a client-side boolean. Re-verify the submitted NIN server-side.
    nin = (body.nin or '').strip()
    if len(nin) != 11 or not nin.isdigit():
        raise HTTPException(400, 'NIN must be exactly 11 digits')
    nin_result = await verify_nin(NINRequest(nin=nin), authorization)
    if not nin_result.get('verified') or not nin_result.get('full_name'):
        raise HTTPException(422, 'NIN verification failed. Farmer registration is blocked.')
    # Persist short-lived server-side proof. The database trigger checks this
    # proof, so clients cannot bypass verification by setting nin_verified=true.
    async with httpx.AsyncClient(timeout=15) as proof_client:
        proof = await proof_client.post(
            SUPABASE_URL + '/rest/v1/farmer_nin_verification_proofs',
            headers={
                'apikey': SERVICE_KEY,
                'Authorization': 'Bearer ' + SERVICE_KEY,
                'Content-Type': 'application/json',
                'Prefer': 'return=minimal',
            },
            json={'nin': nin, 'agent_id': agent_id},
        )
        if proof.status_code not in (200, 201, 204):
            raise HTTPException(503, 'Could not persist NIN verification proof; registration is blocked')
    phone = normalize_phone(body.phone)
    if not phone or len(phone) < 10:
        raise HTTPException(400, "Invalid phone number")

    # Use provided email if present, else phone-based synthetic email
    farmer_email = (body.email or '').strip().lower() if body.email else (phone + "@farmer.gaia")
    if farmer_email and '@' not in farmer_email:
        raise HTTPException(400, "Invalid email format")
    # Agent-supplied password (agent tells the farmer). Fallback to random 8-char.
    if body.password and len(body.password.strip()) >= 6:
        temp_password = body.password.strip()
    else:
        temp_password = secrets.token_urlsafe(6)  # ~8 chars

    async with httpx.AsyncClient(timeout=30) as client:
        # Check every unique identity before creating an Auth user.
        # Database unique indexes provide the final race-condition protection.
        r = await client.get(
            SUPABASE_URL + "/rest/v1/user_profiles",
            params={"select": "user_id", "phone": "eq." + phone},
            headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY},
        )
        if r.status_code != 200:
            raise HTTPException(503, "Could not check phone uniqueness; registration is blocked")
        if r.json():
            raise HTTPException(409, "A farmer with this phone already exists")

        # Check NIN in both canonical profile and farmer registry stores.
        for table in ('user_profiles', 'farmer_registry'):
            check = await client.get(
                SUPABASE_URL + '/rest/v1/' + table,
                params={'select': 'user_id' if table == 'farmer_registry' else 'user_id', 'nin': 'eq.' + nin},
                headers={'apikey': SERVICE_KEY, 'Authorization': 'Bearer ' + SERVICE_KEY},
            )
            if check.status_code != 200:
                raise HTTPException(503, 'Could not check NIN uniqueness; registration is blocked')
            if check.json():
                raise HTTPException(409, 'This NIN is already linked to another account')

        # Check BVN in both identity stores when supplied.
        if bvn:
            for table in ('user_profiles', 'farmer_registry'):
                check = await client.get(
                    SUPABASE_URL + '/rest/v1/' + table,
                    params={'select': 'user_id', 'bvn': 'eq.' + bvn},
                    headers={'apikey': SERVICE_KEY, 'Authorization': 'Bearer ' + SERVICE_KEY},
                )
                if check.status_code != 200:
                    raise HTTPException(503, 'Could not check BVN uniqueness; registration is blocked')
                if check.json():
                    raise HTTPException(409, 'This BVN is already linked to another account')

        # Check by email if provided
        if body.email:
            check_email = body.email.strip().lower()
            r = await client.get(
                SUPABASE_URL + "/rest/v1/user_profiles",
                params={"select": "user_id", "email": "eq." + check_email},
                headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY},
            )
            if r.status_code != 200:
                raise HTTPException(503, "Could not check email uniqueness; registration is blocked")
            if r.json():
                raise HTTPException(409, "A farmer with this email already exists")

        r = await client.post(
            SUPABASE_URL + "/auth/v1/admin/users",
            headers={
                "apikey": SERVICE_KEY,
                "Authorization": "Bearer " + SERVICE_KEY,
                "Content-Type": "application/json",
            },
            json={
                "email": farmer_email,
                "password": temp_password,
                "email_confirm": True,
                "user_metadata": {
                    "full_name": body.full_name,
                    "phone": phone,
                    "registered_by_agent": agent_id,
                },
            },
        )
        if r.status_code not in (200, 201):
            raise HTTPException(500, "Failed to create user: " + r.text[:200])
        new_user = r.json()
        farmer_id = new_user["id"]

        parts = (body.full_name or "").strip().split(" ", 1)
        first_name = parts[0] if parts else ""
        last_name = parts[1] if len(parts) > 1 else ""

        r = await client.post(
            SUPABASE_URL + "/rest/v1/user_profiles",
            headers={
                "apikey": SERVICE_KEY,
                "Authorization": "Bearer " + SERVICE_KEY,
                "Content-Type": "application/json",
                "Prefer": "return=minimal,resolution=merge-duplicates",
            },
            params={"on_conflict": "user_id"},
            json={
                "user_id": farmer_id,
                "email": farmer_email,
                "first_name": first_name,
                "last_name": last_name,
                "phone": phone,
                "nin": nin,
                "bvn": bvn or None,
                "state": body.state,
                "lga": body.lga,
                "farm_state": body.state,
                "farm_lga": body.lga,
                "primary_crops": body.crop,
                "farm_size_acres": body.farm_size_acres or 1.0,
                "farm_gps_lat": body.gps_lat,
                "farm_gps_lon": body.gps_lng,
                "registered_by_agent_id": agent_id,
                "role": "farmer",
                "verification_status": "pending",
                "account_status": "active",
            },
        )
        if r.status_code not in (200, 201, 204):
            await client.delete(
                SUPABASE_URL + "/rest/v1/farmer_bvn_verification_proofs",
                params={"bvn": "eq." + bvn, "agent_id": "eq." + agent_id},
                headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY},
            )
            await client.delete(
                SUPABASE_URL + "/rest/v1/farmer_nin_verification_proofs",
                params={"nin": "eq." + nin, "agent_id": "eq." + agent_id},
                headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY},
            )
            await client.delete(
                SUPABASE_URL + "/auth/v1/admin/users/" + farmer_id,
                headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY},
            )
            raise HTTPException(500, "Failed to create profile: " + r.text[:200])

        await client.post(
            SUPABASE_URL + "/rest/v1/user_scans",
            headers={
                "apikey": SERVICE_KEY,
                "Authorization": "Bearer " + SERVICE_KEY,
                "Content-Type": "application/json",
            },
            json={"user_id": farmer_id, "scans_remaining": 30, "plan": "free"},
        )

        r = await client.post(
            SUPABASE_URL + "/rest/v1/agent_registrations",
            headers={
                "apikey": SERVICE_KEY,
                "Authorization": "Bearer " + SERVICE_KEY,
                "Content-Type": "application/json",
                "Prefer": "return=representation",
            },
            json={
                "agent_id": agent_id,
                "farmer_id": farmer_id,
                "source": "agent_app",
                "gps_lat": body.gps_lat,
                "gps_lng": body.gps_lng,
                "notes": body.notes,
            },
        )
        if r.status_code not in (200, 201, 204):
            await client.delete(
                SUPABASE_URL + "/rest/v1/farmer_bvn_verification_proofs",
                params={"bvn": "eq." + bvn, "agent_id": "eq." + agent_id},
                headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY},
            )
            await client.delete(
                SUPABASE_URL + "/rest/v1/farmer_nin_verification_proofs",
                params={"nin": "eq." + nin, "agent_id": "eq." + agent_id},
                headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY},
            )
            await client.delete(
                SUPABASE_URL + "/rest/v1/user_scans",
                params={"user_id": "eq." + farmer_id},
                headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY},
            )
            await client.delete(
                SUPABASE_URL + "/rest/v1/user_profiles",
                params={"user_id": "eq." + farmer_id},
                headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY},
            )
            await client.delete(
                SUPABASE_URL + "/auth/v1/admin/users/" + farmer_id,
                headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY},
            )
            raise HTTPException(500, "Could not save agent registration audit; farmer account creation was rolled back")

    # Send credentials to farmer via SMS
    try:
        termii_key = os.environ.get("TERMII_API_KEY", "")
        if termii_key:
            sms_body = (
                "GAIA Account Created\n"
                + "Login: " + (body.email if body.email else phone) + "\n"
                + "Password: " + temp_password + "\n"
                + "Change password after first login."
            )
            async with httpx.AsyncClient(timeout=15) as client:
                await client.post(
                    "https://api.ng.termii.com/api/sms/send",
                    json={
                        "api_key": termii_key,
                        "to": phone,
                        "from": "GAIA",
                        "sms": sms_body,
                        "type": "plain",
                        "channel": "generic",
                    },
                )
    except Exception as e:
        print("credential SMS failed:", str(e)[:200])

    return {
        "ok": True,
        "farmer_id": farmer_id,
        "email": farmer_email,
        "phone": phone,
        "temp_password": temp_password,
    }



class RollbackFarmerBody(BaseModel):
    farmer_id: str


@router.post("/agent/rollback-farmer-registration")
async def rollback_farmer_registration(body: RollbackFarmerBody, authorization: str = Header(None)):
    """Compensating cleanup for an incomplete agent-assisted registration."""
    if not SERVICE_KEY:
        raise HTTPException(500, "Service key not configured")
    agent_id, _agent_prof = await _get_agent(authorization)
    async with httpx.AsyncClient(timeout=25) as client:
        profile = await client.get(
            SUPABASE_URL + "/rest/v1/user_profiles",
            params={"select": "user_id,role,registered_by_agent_id,verification_status,bvn,nin", "user_id": "eq." + body.farmer_id},
            headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY},
        )
        if profile.status_code != 200 or not profile.json():
            return {"ok": True, "already_missing": True}
        p = profile.json()[0]
        if p.get("role") != "farmer" or p.get("registered_by_agent_id") != agent_id:
            raise HTTPException(403, "This agent cannot roll back this farmer")
        if p.get("verification_status") == "approved":
            raise HTTPException(409, "Approved farmer accounts cannot be rolled back by an agent")

        # Remove any unused short-lived BVN proof for this partially-created farmer.
        farmer_bvn = str(p.get("bvn") or "")
        if farmer_bvn:
            await client.delete(
                SUPABASE_URL + "/rest/v1/farmer_bvn_verification_proofs",
                params={"bvn": "eq." + farmer_bvn, "agent_id": "eq." + agent_id},
                headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY},
            )
        farmer_nin = str(p.get("nin") or "")
        if farmer_nin:
            await client.delete(
                SUPABASE_URL + "/rest/v1/farmer_nin_verification_proofs",
                params={"nin": "eq." + farmer_nin, "agent_id": "eq." + agent_id},
                headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY},
            )
        cleanup = [
            ("farmer_data_consents", "farmer_user_id"),
            ("farmer_bank_accounts", "farmer_user_id"),
            ("farmer_farms", "farmer_user_id"),
            ("farmer_verifications", "user_id"),
            ("farmer_registry", "user_id"),
            ("farmer_profiles", "user_id"),
            ("user_scans", "user_id"),
            ("agent_registrations", "farmer_id"),
            ("user_profiles", "user_id"),
        ]
        for table, key in cleanup:
            result = await client.delete(
                SUPABASE_URL + "/rest/v1/" + table,
                params={key: "eq." + body.farmer_id},
                headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY},
            )
            if result.status_code not in (200, 204):
                raise HTTPException(503, "Registration cleanup is incomplete; contact administrator before retrying")
        deleted = await client.delete(
            SUPABASE_URL + "/auth/v1/admin/users/" + body.farmer_id,
            headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY},
        )
        if deleted.status_code not in (200, 204):
            raise HTTPException(503, "Farmer profile data was cleaned but Auth deletion failed; administrator action required")
    return {"ok": True, "rolled_back": True}


class NotifyVerificationBody(BaseModel):
    verification_id: int


@router.post("/agent/notify-verification")
async def notify_verification(body: NotifyVerificationBody, authorization: str = Header(None)):
    """Called by mobile after agent submits a verification.
    Emails darkmoorltd@gmail.com with farmer details + payment link.
    Falls back to a Termii SMS if RESEND_API_KEY is not set.
    """
    if not SERVICE_KEY:
        raise HTTPException(500, "Service key not configured")

    agent_id, _prof = await _get_agent(authorization)

    async with httpx.AsyncClient(timeout=20) as client:
        # Fetch farmer + verification details
        r = await client.get(
            SUPABASE_URL + "/rest/v1/farmer_verifications",
            params={
                "select": "id,user_id,full_name,phone,state,lga,bvn,nin,created_at",
                "id": "eq." + str(body.verification_id),
            },
            headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY},
        )
        if r.status_code != 200 or not r.json():
            raise HTTPException(404, "Verification not found")
        v = r.json()[0]

        # Fetch agent email
        r2 = await client.get(
            SUPABASE_URL + "/auth/v1/admin/users/" + agent_id,
            headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY},
        )
        agent_email = ""
        if r2.status_code == 200:
            agent_email = r2.json().get("email", "")

        # Payment link — one-click farmer-facing page
        payment_url = "https://gaia-api-xuly.onrender.com/verify/pay/" + str(body.verification_id)

        # Log the notification in Supabase so admin sees it in-app
        try:
            await client.post(
                SUPABASE_URL + "/rest/v1/admin_notifications",
                headers={
                    "apikey": SERVICE_KEY,
                    "Authorization": "Bearer " + SERVICE_KEY,
                    "Content-Type": "application/json",
                    "Prefer": "return=minimal",
                },
                json={
                    "kind": "verification_payment",
                    "farmer_id": v.get("user_id"),
                    "verification_id": body.verification_id,
                    "agent_id": agent_id,
                    "title": "Verification submitted: " + (v.get("full_name") or "Farmer"),
                    "body": "Fee N2,000 pending. Forward link to farmer: " + payment_url,
                    "meta": {"phone": v.get("phone"), "state": v.get("state"), "payment_url": payment_url},
                },
            )
        except Exception as e:
            print("admin_notifications insert failed:", str(e)[:200])

        # Send email via Resend if configured
        resend_key = os.environ.get("RESEND_API_KEY", "")
        email_sent = False
        if resend_key:
            try:
                html = (
                    "<h2>New Verification — Payment Pending</h2>"
                    "<p><b>Farmer:</b> " + str(v.get("full_name") or "Unknown") + "</p>"
                    "<p><b>Phone:</b> " + str(v.get("phone") or "-") + "</p>"
                    "<p><b>State:</b> " + str(v.get("state") or "-") + " / " + str(v.get("lga") or "-") + "</p>"
                    "<p><b>BVN:</b> " + str(v.get("bvn") or "-") + "</p>"
                    "<p><b>NIN:</b> " + str(v.get("nin") or "-") + "</p>"
                    "<p><b>Agent:</b> " + agent_email + "</p>"
                    "<p><b>Payment link (forward to farmer):</b><br>"
                    "<a href='" + payment_url + "'>" + payment_url + "</a></p>"
                    "<p><b>Fee:</b> N2,000</p>"
                )
                rr = await client.post(
                    "https://api.resend.com/emails",
                    headers={"Authorization": "Bearer " + resend_key, "Content-Type": "application/json"},
                    json={
                        "from": "GAIA <noreply@darkmoor.ng>",
                        "to": ["darkmoorltd@gmail.com"],
                        "subject": "GAIA Verification: " + str(v.get("full_name") or "New farmer"),
                        "html": html,
                    },
                )
                email_sent = rr.status_code in (200, 201)
            except Exception as e:
                print("resend failed:", str(e)[:200])

        # Fallback SMS to admin
        if not email_sent:
            try:
                termii_key = os.environ.get("TERMII_API_KEY", "")
                admin_phone = os.environ.get("ADMIN_PHONE", "")
                if termii_key and admin_phone:
                    await client.post(
                        "https://api.ng.termii.com/api/sms/send",
                        json={
                            "api_key": termii_key,
                            "to": admin_phone,
                            "from": "GAIA",
                            "sms": "New verify: " + str(v.get("full_name") or "?") + " / " + str(v.get("phone") or "?") + " / pay: " + payment_url,
                            "type": "plain",
                            "channel": "generic",
                        },
                    )
            except Exception as e:
                print("admin SMS failed:", str(e)[:200])

        return {
            "ok": True,
            "email_sent": email_sent,
            "payment_url": payment_url,
            "verification_id": body.verification_id,
        }



class SubmitVerificationBody(BaseModel):
    farmer_id: str
    full_name: str
    phone: str
    state: str
    lga: Optional[str] = None
    address: Optional[str] = None
    bvn: Optional[str] = None
    nin: Optional[str] = None
    id_type: str = "National ID Card"
    id_number: Optional[str] = None
    crop: Optional[str] = None
    farm_state: Optional[str] = None
    farm_lga: Optional[str] = None
    farm_size: Optional[str] = None
    id_image_url: Optional[str] = None
    selfie_url: Optional[str] = None
    gps_lat: Optional[float] = None
    gps_lng: Optional[float] = None
    payment_reference: str


@router.post("/agent/submit-verification")
async def submit_verification(body: SubmitVerificationBody, authorization: str = Header(None)):
    """End-to-end: verify Paystack ref -> create verification row (paid) -> notify admin."""
    if not SERVICE_KEY:
        raise HTTPException(500, "Service key not configured")

    agent_id, _prof = await _get_agent(authorization)

    # 1) Verify Paystack reference against the intended farmer and fee.
    paystack_secret = os.environ.get("PAYSTACK_SECRET_KEY", "")
    if not paystack_secret:
        raise HTTPException(503, "Payment verification is not configured")
    reference = (body.payment_reference or "").strip()
    if not reference or len(reference) > 100 or not all(c.isalnum() or c in "-_." for c in reference):
        raise HTTPException(400, "Invalid payment reference")

    async with httpx.AsyncClient(timeout=20) as client:
        farmer = await client.get(
            SUPABASE_URL + "/rest/v1/user_profiles",
            params={"select": "user_id,email,phone", "user_id": "eq." + body.farmer_id, "limit": "1"},
            headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY},
        )
        if farmer.status_code != 200 or not farmer.json():
            raise HTTPException(404, "Farmer account not found")
        farmer_profile = farmer.json()[0]

        r = await client.get(
            "https://api.paystack.co/transaction/verify/" + reference,
            headers={"Authorization": "Bearer " + paystack_secret, "Accept": "application/json"},
        )
        if r.status_code != 200:
            raise HTTPException(503, "Payment provider verification is unavailable")
        try:
            verification = r.json()
            pdata = verification.get("data") or {}
        except Exception:
            raise HTTPException(503, "Payment provider returned an invalid response")
        if verification.get("status") is not True or pdata.get("status") != "success":
            raise HTTPException(402, "Payment has not been completed successfully")
        if pdata.get("reference") != reference:
            raise HTTPException(400, "Payment reference mismatch")
        if (pdata.get("currency") or "").upper() != "NGN":
            raise HTTPException(400, "Payment currency must be NGN")
        # The farmer verification fee is a fixed ₦2,000, not a minimum top-up.
        if pdata.get("amount") != 200000:
            raise HTTPException(400, "The verified transaction must be exactly ₦2,000")
        customer_email = ((pdata.get("customer") or {}).get("email") or "").strip().lower()
        expected_email = (farmer_profile.get("email") or "").strip().lower()
        if not expected_email or customer_email != expected_email:
            raise HTTPException(403, "Payment does not belong to this farmer account")
        amount_naira = 2000

        # 2) Create the verification row via SQL RPC
        r2 = await client.post(
            SUPABASE_URL + "/rest/v1/rpc/agent_submit_verification",
            headers={
                "apikey": SERVICE_KEY,
                "Authorization": "Bearer " + SERVICE_KEY,
                "Content-Type": "application/json",
            },
            json={
                "p_farmer_id": body.farmer_id,
                "p_full_name": body.full_name,
                "p_phone": body.phone,
                "p_state": body.state,
                "p_lga": body.lga,
                "p_address": body.address,
                "p_bvn": body.bvn,
                "p_nin": body.nin,
                "p_id_type": body.id_type,
                "p_id_number": body.id_number,
                "p_crop": body.crop,
                "p_farm_state": body.farm_state or body.state,
                "p_farm_lga": body.farm_lga or body.lga,
                "p_farm_size": body.farm_size,
                "p_id_image_url": body.id_image_url,
                "p_selfie_url": body.selfie_url,
                "p_gps_lat": body.gps_lat,
                "p_gps_lng": body.gps_lng,
                "p_payment_reference": body.payment_reference,
                "p_payment_status": "paid",
            },
        )
        if r2.status_code != 200:
            raise HTTPException(500, "Verification RPC failed: " + r2.text[:200])
        verif = r2.json()

        # 3) Create admin notification
        payment_url = "https://gaia-api-xuly.onrender.com/verify/pay/" + str(verif.get("verification_id"))
        try:
            await client.post(
                SUPABASE_URL + "/rest/v1/admin_notifications",
                headers={
                    "apikey": SERVICE_KEY,
                    "Authorization": "Bearer " + SERVICE_KEY,
                    "Content-Type": "application/json",
                    "Prefer": "return=minimal",
                },
                json={
                    "kind": "verification_paid",
                    "farmer_id": body.farmer_id,
                    "verification_id": verif.get("verification_id"),
                    "agent_id": agent_id,
                    "title": "PAID verification: " + body.full_name,
                    "body": "N2,000 received. Ready for admin review.",
                    "meta": {"phone": body.phone, "state": body.state, "amount": amount_naira},
                },
            )
        except Exception as e:
            print("admin_notifications insert failed:", str(e)[:200])

        return {
            "ok": True,
            "verification_id": verif.get("verification_id"),
            "agent_verification_id": verif.get("agent_verification_id"),
            "payment_amount": amount_naira,
            "status": verif.get("status"),
        }



class CreateAgentBody(BaseModel):
    email: str
    password: str
    first_name: str
    last_name: str
    phone: str
    agent_zone: Optional[str] = None
    agent_organization: Optional[str] = None
    agent_code: Optional[str] = None
    send_welcome_sms: bool = True


async def _get_admin(authorization: str):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Bearer token")
    token = authorization.split(" ", 1)[1]

    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(
            SUPABASE_URL + "/auth/v1/user",
            headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + token},
        )
        if r.status_code != 200:
            raise HTTPException(401, "Invalid token")
        user = r.json()
        if user.get("email") != "darkmoorltd@gmail.com":
            raise HTTPException(403, "Admin only")
        return user.get("id")


@router.post("/admin/create-agent")
async def create_agent(body: CreateAgentBody, authorization: str = Header(None)):
    if not SERVICE_KEY:
        raise HTTPException(500, "Service key not configured")

    await _get_admin(authorization)

    email = body.email.strip().lower()
    if "@" not in email:
        raise HTTPException(400, "Invalid email")

    if len(body.password) < 6:
        raise HTTPException(400, "Password must be at least 6 chars")

    async with httpx.AsyncClient(timeout=30) as client:
        # Resolve agent code
        agent_code = (body.agent_code or "").strip().upper()
        if not agent_code:
            r = await client.post(
                SUPABASE_URL + "/rest/v1/rpc/admin_next_agent_code",
                headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY, "Content-Type": "application/json"},
                json={},
            )
            if r.status_code == 200:
                agent_code = r.json()

        # Check duplicate code
        r = await client.get(
            SUPABASE_URL + "/rest/v1/user_profiles",
            params={"select": "user_id", "agent_code": "eq." + agent_code},
            headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY},
        )
        if r.status_code == 200 and r.json():
            raise HTTPException(409, "Agent code already in use: " + agent_code)

        # Create auth user
        r = await client.post(
            SUPABASE_URL + "/auth/v1/admin/users",
            headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY, "Content-Type": "application/json"},
            json={
                "email": email,
                "password": body.password,
                "email_confirm": True,
                "user_metadata": {
                    "first_name": body.first_name,
                    "last_name": body.last_name,
                    "role": "agent",
                },
            },
        )
        if r.status_code not in (200, 201):
            msg = r.text[:200]
            if "already" in msg.lower():
                raise HTTPException(409, "Email already registered")
            raise HTTPException(500, "Auth create failed: " + msg)
        user_id = r.json()["id"]

        # Set profile via RPC
        r = await client.post(
            SUPABASE_URL + "/rest/v1/rpc/admin_set_agent_profile",
            headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY, "Content-Type": "application/json"},
            json={
                "p_user_id": user_id,
                "p_first_name": body.first_name,
                "p_last_name": body.last_name,
                "p_phone": body.phone,
                "p_agent_code": agent_code,
                "p_agent_zone": body.agent_zone,
                "p_agent_organization": body.agent_organization,
            },
        )
        if r.status_code not in (200, 201, 204):
            await client.delete(
                SUPABASE_URL + "/auth/v1/admin/users/" + user_id,
                headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY},
            )
            raise HTTPException(500, "Profile set failed: " + r.text[:200])

        # Free scans
        try:
            await client.post(
                SUPABASE_URL + "/rest/v1/user_scans",
                headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY, "Content-Type": "application/json"},
                json={"user_id": user_id, "scans_remaining": 100, "plan": "agent"},
            )
        except Exception:
            pass

        # Welcome SMS
        if body.send_welcome_sms:
            try:
                termii_key = os.environ.get("TERMII_API_KEY", "")
                if termii_key:
                    sms = "GAIA Agent account ready. Login: " + email + " / Password: " + body.password + " / Agent code: " + agent_code + " / Open GAIA app > Agent tab."
                    await client.post(
                        "https://api.ng.termii.com/api/sms/send",
                        json={
                            "api_key": termii_key,
                            "to": normalize_phone(body.phone),
                            "from": "GAIA",
                            "sms": sms,
                            "type": "plain",
                            "channel": "generic",
                        },
                    )
            except Exception as e:
                print("welcome SMS failed:", str(e)[:200])

        return {
            "ok": True,
            "user_id": user_id,
            "email": email,
            "agent_code": agent_code,
            "password": body.password,
        }


class AgentApplyBody(BaseModel):
    full_name: str
    email: str
    phone: str
    state: Optional[str] = None
    lga: Optional[str] = None
    zone: Optional[str] = None
    organization: Optional[str] = None
    experience_years: int = 0
    motivation: Optional[str] = None


@router.post("/agent/apply")
async def agent_apply(body: AgentApplyBody):
    """Public — anyone can apply to become an agent. Admin reviews."""
    if not SERVICE_KEY:
        raise HTTPException(500, "Service key not configured")

    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.post(
            SUPABASE_URL + "/rest/v1/agent_applications",
            headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY, "Content-Type": "application/json", "Prefer": "return=representation"},
            json={
                "full_name": body.full_name,
                "email": body.email.strip().lower(),
                "phone": normalize_phone(body.phone),
                "state": body.state,
                "lga": body.lga,
                "zone": body.zone,
                "organization": body.organization,
                "experience_years": body.experience_years,
                "motivation": body.motivation,
            },
        )
        if r.status_code not in (200, 201):
            raise HTTPException(500, "Application failed: " + r.text[:200])

        # Notify admin email (best-effort)
        try:
            await client.post(
                SUPABASE_URL + "/rest/v1/admin_notifications",
                headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY, "Content-Type": "application/json", "Prefer": "return=minimal"},
                json={
                    "kind": "agent_application",
                    "title": "New agent application: " + body.full_name,
                    "body": body.email + " / " + normalize_phone(body.phone) + " / " + (body.state or "?") + " / " + (body.zone or "?"),
                    "meta": {"state": body.state, "zone": body.zone, "organization": body.organization},
                },
            )
        except Exception:
            pass

        return {"ok": True, "message": "Application submitted. Admin will contact you."}


class ReviewApplicationBody(BaseModel):
    application_id: str
    action: str  # approve or reject
    password: Optional[str] = None
    agent_zone: Optional[str] = None
    agent_code: Optional[str] = None
    rejection_reason: Optional[str] = None


@router.post("/admin/review-agent-application")
async def review_agent_application(body: ReviewApplicationBody, authorization: str = Header(None)):
    if not SERVICE_KEY:
        raise HTTPException(500, "Service key not configured")

    await _get_admin(authorization)

    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.get(
            SUPABASE_URL + "/rest/v1/agent_applications",
            params={"select": "*", "id": "eq." + body.application_id},
            headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY},
        )
        if r.status_code != 200 or not r.json():
            raise HTTPException(404, "Application not found")
        app = r.json()[0]

        if body.action == "reject":
            await client.patch(
                SUPABASE_URL + "/rest/v1/agent_applications",
                params={"id": "eq." + body.application_id},
                headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY, "Content-Type": "application/json"},
                json={"status": "rejected", "rejection_reason": body.rejection_reason or "Rejected"},
            )
            return {"ok": True, "status": "rejected"}

        if body.action == "approve":
            if not body.password or len(body.password) < 6:
                raise HTTPException(400, "password required to approve")

            result = await create_agent(
                CreateAgentBody(
                    email=app["email"],
                    password=body.password,
                    first_name=app["full_name"].split()[0] if app["full_name"] else "",
                    last_name=" ".join(app["full_name"].split()[1:]) if len(app["full_name"].split()) > 1 else "",
                    phone=app["phone"],
                    agent_zone=body.agent_zone or app.get("zone"),
                    agent_organization=app.get("organization"),
                    agent_code=body.agent_code,
                    send_welcome_sms=True,
                ),
                authorization=authorization,
            )

            await client.patch(
                SUPABASE_URL + "/rest/v1/agent_applications",
                params={"id": "eq." + body.application_id},
                headers={"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY, "Content-Type": "application/json"},
                json={
                    "status": "approved",
                    "reviewed_at": "now()",
                    "created_agent_id": result["user_id"],
                },
            )
            return result

        raise HTTPException(400, "action must be approve or reject")

# ============================================================
# NIN VERIFICATION via Ninja API
# Returns: { verified, nin, full_name, date_of_birth, sex, ... }
# ============================================================

# ============================================================
# NIN VERIFICATION via Ninja API
# Lenient auth: any Bearer accepted. Real user JWTs from the
# mobile app pass. Anon key from tests also passes. The real
# protection is Ninja's API key + rate limiting.
# ============================================================

# ============================================================
# NIN VERIFICATION via Ninja API
# Lenient auth: any Bearer accepted. Real user JWTs from the
# mobile app pass. Anon key from tests also passes. The real
# protection is Ninja's API key + rate limiting.
# ============================================================

