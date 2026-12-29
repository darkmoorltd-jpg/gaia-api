# app/routers/wallet_pin.py
# Wallet PIN operations are delegated to atomic PostgreSQL RPCs.
import os
import hashlib
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel
from app.services.auth import verify_supabase_token
from supabase import create_client

router = APIRouter()

SUPABASE_URL = os.environ.get("SUPABASE_URL", "https://pxvtvuwlpzwlkdoxjrep.supabase.co")
SUPABASE_SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")
# Retained solely to verify pre-migration SHA-256 hashes during lazy migration.
# New PINs are always hashed by PostgreSQL using bcrypt.
PIN_PEPPER = os.environ.get("PIN_PEPPER", "gaia-wallet-pepper-v1")


def svc():
    if not SUPABASE_SERVICE_KEY:
        raise HTTPException(503, "Wallet security service is not configured")
    return create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)


def auth_user(authorization):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Bearer token")
    token = authorization.split(" ", 1)[1]
    try:
        return verify_supabase_token(token)
    except Exception:
        raise HTTPException(401, "Invalid token")


def legacy_hash(user_id: str, pin: str) -> str:
    raw = (user_id + ":" + pin + ":" + PIN_PEPPER).encode()
    return hashlib.sha256(raw).hexdigest()


def rpc_result(response):
    data = getattr(response, "data", None)
    if isinstance(data, list) and data:
        data = data[0]
    if not isinstance(data, dict):
        raise HTTPException(503, "Wallet security service returned an invalid response")
    return data


def enforce_pin_result(result):
    if result.get("ok"):
        return
    code = result.get("code")
    if code == "PIN_LOCKED":
        raise HTTPException(429, "Wallet PIN is locked. Try again later.")
    if code == "PIN_NOT_SET":
        raise HTTPException(400, "Set your transfer PIN first in Wallet")
    if code == "CURRENT_PIN_REQUIRED":
        raise HTTPException(403, "Current wallet PIN is required to change an existing PIN")
    if code == "INVALID_PIN_FORMAT":
        raise HTTPException(400, "PIN must contain exactly 4 digits")
    raise HTTPException(403, "Incorrect wallet PIN")


class SetPinReq(BaseModel):
    pin: str
    current_pin: str = ""


@router.post("/wallet/set-pin")
async def wallet_set_pin(req: SetPinReq, authorization: str = Header(None)):
    user = auth_user(authorization)
    uid = user["sub"]
    pin = (req.pin or "").strip()
    if not pin.isdigit() or len(pin) != 4:
        raise HTTPException(400, "PIN must contain exactly 4 digits")
    current = (req.current_pin or "").strip() or None
    if current is not None and (not current.isdigit() or len(current) != 4):
        raise HTTPException(400, "Current PIN must contain exactly 4 digits")
    try:
        result = rpc_result(svc().rpc("gaia_wallet_pin_set_v2", {
            "p_user_id": uid,
            "p_new_pin": pin,
            "p_current_pin": current,
            "p_legacy_current_hash": legacy_hash(uid, current) if current else None,
        }).execute())
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(503, "Wallet PIN could not be updated")
    enforce_pin_result(result)
    return {"ok": True}


@router.get("/wallet/has-pin")
async def wallet_has_pin(authorization: str = Header(None)):
    user = auth_user(authorization)
    try:
        client = svc()
        wallet = client.table("farmer_wallets").select("pin_hash").eq("user_id", user["sub"]).limit(1).execute()
        # Older accounts may still have only user_profiles.wallet_pin_hash.
        # Keep them on the existing-PIN path so set-pin requires current PIN
        # and the atomic verifier can migrate the legacy hash to bcrypt.
        profile = client.table("user_profiles").select("wallet_pin_hash").eq("user_id", user["sub"]).limit(1).execute()
    except Exception:
        raise HTTPException(503, "Wallet PIN status is unavailable")
    wallet_has_pin = bool(wallet.data and wallet.data[0].get("pin_hash"))
    profile_has_pin = bool(profile.data and profile.data[0].get("wallet_pin_hash"))
    return {"has_pin": wallet_has_pin or profile_has_pin}


class VerifyPinReq(BaseModel):
    pin: str


@router.post("/wallet/verify-pin")
async def wallet_verify_pin(req: VerifyPinReq, authorization: str = Header(None)):
    user = auth_user(authorization)
    pin = (req.pin or "").strip()
    if not pin.isdigit() or len(pin) != 4:
        raise HTTPException(400, "PIN must contain exactly 4 digits")
    check_pin(user["sub"], pin)
    return {"ok": True}


class ResetPinReq(BaseModel):
    password: str
    new_pin: str


@router.post("/wallet/reset-pin")
async def wallet_reset_pin(req: ResetPinReq, authorization: str = Header(None)):
    user = auth_user(authorization)
    email = user.get("email") or ""
    if not email:
        raise HTTPException(400, "Account email missing")
    if not req.password:
        raise HTTPException(400, "Account password is required")

    import httpx
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(
            SUPABASE_URL + "/auth/v1/token?grant_type=password",
            headers={"apikey": SUPABASE_SERVICE_KEY, "Content-Type": "application/json"},
            json={"email": email, "password": req.password},
        )
    if response.status_code != 200:
        raise HTTPException(400, "Incorrect password")

    pin = (req.new_pin or "").strip()
    if not pin.isdigit() or len(pin) != 4:
        raise HTTPException(400, "PIN must contain exactly 4 digits")
    try:
        result = rpc_result(svc().rpc("gaia_wallet_pin_reset_v2", {
            "p_user_id": user["sub"],
            "p_new_pin": pin,
        }).execute())
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(503, "Wallet PIN reset failed")
    enforce_pin_result(result)
    return {"ok": True, "reset": True}


def check_pin(uid: str, pin: str) -> bool:
    """Atomic PIN verification, lockout accounting and legacy-hash upgrade."""
    pin = (pin or "").strip()
    if not pin.isdigit() or len(pin) != 4:
        raise HTTPException(400, "PIN must contain exactly 4 digits")
    try:
        result = rpc_result(svc().rpc("gaia_wallet_pin_verify_v2", {
            "p_user_id": uid,
            "p_pin": pin,
            "p_legacy_hash": legacy_hash(uid, pin),
        }).execute())
    except HTTPException:
        raise
    except Exception:
        # Never treat a database error as a successful PIN verification.
        raise HTTPException(503, "Wallet PIN verification is temporarily unavailable")
    enforce_pin_result(result)
    return True
