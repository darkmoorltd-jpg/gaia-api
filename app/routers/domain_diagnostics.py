"""Authenticated AnimalID and AquacultureID case workflows.

The caller identity is derived exclusively from a verified Supabase access token.
Service-role access is confined to this server-side module and its SQL RPCs.
"""
import os
import requests
from fastapi import APIRouter, Header, HTTPException, Request

from app.services.auth import verify_supabase_token

router = APIRouter()
SUPABASE_URL = os.environ.get("SUPABASE_URL", "https://pxvtvuwlpzwlkdoxjrep.supabase.co").rstrip("/")
SUPABASE_SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")


def _user_id(authorization: str | None) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing Supabase access token")
    try:
        claims = verify_supabase_token(authorization.split(" ", 1)[1])
        user_id = claims.get("sub")
        if not user_id:
            raise ValueError("Token subject missing")
        return str(user_id)
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired Supabase access token")


def _rpc(name: str, payload: dict):
    if not SUPABASE_SERVICE_KEY:
        raise HTTPException(status_code=503, detail="Case storage is not configured")
    headers = {
        "apikey": SUPABASE_SERVICE_KEY,
        "Authorization": f"Bearer {SUPABASE_SERVICE_KEY}",
        "Content-Type": "application/json",
    }
    try:
        response = requests.post(
            f"{SUPABASE_URL}/rest/v1/rpc/{name}",
            headers=headers,
            json=payload,
            timeout=25,
        )
    except requests.RequestException:
        raise HTTPException(status_code=503, detail="GAIA case database is temporarily unavailable")
    if response.status_code >= 400:
        # Keep database internals and SQL details out of the client response.
        print(f"[domain-diagnostics] RPC {name} failed: {response.status_code} {response.text[:500]}", flush=True)
        raise HTTPException(status_code=502, detail="GAIA could not complete the case operation")
    return response.json() if response.content else None


def _validate_payload(body: dict, domain: str) -> dict:
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="A JSON object is required")
    species = str(body.get("species") or "").strip()
    symptoms = body.get("symptoms", [])
    if isinstance(symptoms, str):
        symptoms = [part.strip() for part in symptoms.replace(";", ",").split(",") if part.strip()]
    if not isinstance(symptoms, list):
        raise HTTPException(status_code=422, detail="Symptoms must be a list or comma-separated text")
    symptoms = [str(s).strip()[:160] for s in symptoms if str(s).strip()][:40]
    if not species:
        raise HTTPException(status_code=422, detail="Enter the animal or aquatic species")
    if not symptoms and not str(body.get("presenting_complaint") or "").strip():
        raise HTTPException(status_code=422, detail="Enter at least one observed symptom or presenting complaint")

    payload = {
        "species": species[:180],
        "species_scientific_name": str(body.get("species_scientific_name") or species)[:180],
        "symptoms": symptoms,
        "absent_symptoms": body.get("absent_symptoms") if isinstance(body.get("absent_symptoms"), list) else [],
        "presenting_complaint": str(body.get("presenting_complaint") or "").strip()[:8000],
        "duration": str(body.get("duration") or "").strip()[:120],
        "age": str(body.get("age") or "").strip()[:120],
        "sex": str(body.get("sex") or "").strip()[:40],
        "life_stage": str(body.get("life_stage") or body.get("age") or "").strip()[:120],
        "location": body.get("location") if isinstance(body.get("location"), dict) else {},
    }
    if domain == "aquaculture":
        payload.update({
            "dead_count": body.get("dead_count"),
            "affected_count": body.get("affected_count"),
            "estimated_population": body.get("estimated_population"),
            "rapid_mortality": bool(body.get("rapid_mortality", False)),
            "water_measurements": body.get("water_measurements") if isinstance(body.get("water_measurements"), dict) else {},
        })
    return payload


@router.post("/animalid/cases")
async def submit_animal_case(request: Request, authorization: str = Header(None)):
    owner_id = _user_id(authorization)
    body = await request.json()
    payload = _validate_payload(body, "veterinary")
    return _rpc("gaia_domain_case_submit", {
        "p_owner": owner_id, "p_domain": "veterinary", "p_payload": payload
    })


@router.post("/aquacultureid/cases")
async def submit_aquaculture_case(request: Request, authorization: str = Header(None)):
    owner_id = _user_id(authorization)
    body = await request.json()
    payload = _validate_payload(body, "aquaculture")
    return _rpc("gaia_domain_case_submit", {
        "p_owner": owner_id, "p_domain": "aquaculture", "p_payload": payload
    })


@router.get("/animalid/history")
async def animal_case_history(authorization: str = Header(None), limit: int = 30):
    owner_id = _user_id(authorization)
    return _rpc("gaia_domain_case_history", {
        "p_owner": owner_id, "p_domain": "veterinary", "p_limit": limit
    })


@router.get("/aquacultureid/history")
async def aquaculture_case_history(authorization: str = Header(None), limit: int = 30):
    owner_id = _user_id(authorization)
    return _rpc("gaia_domain_case_history", {
        "p_owner": owner_id, "p_domain": "aquaculture", "p_limit": limit
    })
