from fastapi import APIRouter, File, UploadFile, Form, Header, HTTPException
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel
from typing import Optional, List
import os, io, time, json, uuid, hashlib
import requests as http_requests
from PIL import Image, ImageFilter
import numpy as np

from app.services.auth import verify_supabase_token
from app.services.model_provenance import model_provenance
from app.services.inference_receipts import issue_receipt, canonical_result_json, canonical_json
from app.services.knowledge_snapshot import attest_knowledge_snapshot
from app.services.release_manifest import build_release_manifest
from app.services.evidence_binding import load_bound_evidence_bytes, EvidenceBindingError, require_case_evidence_pair
from app.services.weedid_vision import analyze_weed_image

router = APIRouter()

SUPABASE_URL = os.environ.get("SUPABASE_URL", "https://pxvtvuwlpzwlkdoxjrep.supabase.co")
SUPABASE_SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")
HEADERS = {
    "apikey": SUPABASE_SERVICE_KEY,
    "Authorization": "Bearer " + SUPABASE_SERVICE_KEY,
    "Content-Type": "application/json",
    "Prefer": "return=representation",
}


# ═══════════════════════════════════════════════════════════════
# L1 — quality gate
# ═══════════════════════════════════════════════════════════════
def compute_quality(img: Image.Image) -> dict:
    work = img.copy()
    work.thumbnail((512, 512))
    gray = work.convert("L")
    arr = np.array(gray, dtype=np.float32)
    edges = gray.filter(ImageFilter.FIND_EDGES)
    sharpness = float(np.array(edges, dtype=np.float32).var())
    mean = float(arr.mean())
    w, h = img.size
    issues, coaching = [], []
    if sharpness < 30:
        issues.append("Image is too blurry")
        coaching.append("Hold steady and tap the screen to focus")
    elif sharpness < 60:
        issues.append("Image may be slightly soft")
    if mean < 25:
        issues.append("Image is too dark")
        coaching.append("Move to shade or wait for daylight")
    elif mean > 235:
        issues.append("Image is overexposed")
        coaching.append("Avoid harsh midday sun")
    if min(w, h) < 200:
        issues.append(f"Resolution too low ({w}x{h})")
    return {
        "ok": len(issues) == 0,
        "sharpness": round(sharpness, 1),
        "exposure_mean": round(mean, 1),
        "width": w, "height": h,
        "issues": issues, "coaching": coaching,
        "reason": issues[0] if issues else None,
    }


# ═══════════════════════════════════════════════════════════════
# Pl@ntNet
# ═══════════════════════════════════════════════════════════════
def plantnet_identify(image_bytes: bytes, organ: str = "auto") -> Optional[dict]:
    api_key = os.environ.get("PLANTNET_API_KEY")
    if not api_key:
        return None
    try:
        r = http_requests.post(
            "https://my-api.plantnet.org/v2/identify/all",
            params={"api-key": api_key, "nb-results": 5},
            files={"images": ("img.jpg", image_bytes, "image/jpeg")},
            data={"organs": organ},
            timeout=15,
        )
        if r.status_code != 200:
            print(f"[weed] plantnet HTTP {r.status_code}: {r.text[:120]}", flush=True)
            return None
        return r.json()
    except Exception as e:
        print(f"[weed] plantnet failed: {e}", flush=True)
        return None


# ═══════════════════════════════════════════════════════════════
# Supabase helpers
# ═══════════════════════════════════════════════════════════════
def supa_get(table: str, params: dict, timeout: int = 10) -> list:
    try:
        r = http_requests.get(f"{SUPABASE_URL}/rest/v1/{table}", headers=HEADERS,
                              params=params, timeout=timeout)
        if r.status_code == 200:
            return r.json()
    except Exception as e:
        print(f"[weed] supabase GET {table} failed: {e}", flush=True)
    return []


def supa_post(table: str, data: dict, timeout: int = 15) -> Optional[dict]:
    try:
        r = http_requests.post(f"{SUPABASE_URL}/rest/v1/{table}",
                               headers=HEADERS, json=data, timeout=timeout)
        if r.status_code in (200, 201) and r.json():
            return r.json()[0] if isinstance(r.json(), list) else r.json()
        print(f"[weed] supabase POST {table} HTTP {r.status_code}: {r.text[:200]}", flush=True)
    except Exception as e:
        print(f"[weed] supabase POST {table} failed: {e}", flush=True)
    return None


class WeedPesticideRegistrationInput(BaseModel):
    country_code: str
    authority_name: str
    registration_number: str
    product_name: str
    active_ingredient: str
    formulation: Optional[str] = None
    registration_status: str = "active"
    approved_crops: List[str]
    target_weeds: List[str]
    approved_growth_stages: List[str]
    label_source_url: str
    source_record_url: str
    approval_date: Optional[str] = None
    expiry_date: Optional[str] = None
    verification_notes: Optional[str] = None


class WeedPesticideAvailabilityInput(BaseModel):
    registration_id: str
    agrodealer_id: Optional[str] = None
    state_name: str
    lga_name: Optional[str] = None
    supplier_name: str
    supplier_contact: Optional[str] = None
    availability_status: str
    source_url: Optional[str] = None


def _require_weed_admin(authorization: Optional[str]) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Bearer token")
    try:
        payload = verify_supabase_token(authorization.split(" ", 1)[1])
    except Exception as exc:
        raise HTTPException(401, "Invalid session") from exc
    if str(payload.get("email") or "").lower() != "darkmoorltd@gmail.com":
        raise HTTPException(403, "WeedID pesticide registry administration is restricted.")
    return payload


def _admin_registry_upsert(table: str, data: dict, conflict: str) -> dict:
    headers = {**HEADERS, "Prefer": "resolution=merge-duplicates,return=representation"}
    try:
        response = http_requests.post(
            f"{SUPABASE_URL}/rest/v1/{table}",
            params={"on_conflict": conflict},
            headers=headers,
            json=data,
            timeout=20,
        )
        if response.status_code not in (200, 201):
            raise HTTPException(502, f"Registry write failed ({response.status_code}).")
        rows = response.json()
        return rows[0] if isinstance(rows, list) and rows else rows
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(502, "Registry write failed.") from exc


@router.post("/admin/pesticide-registration")
async def admin_upsert_pesticide_registration(
    payload: WeedPesticideRegistrationInput,
    authorization: str = Header(None),
):
    admin = _require_weed_admin(authorization)
    country_code = payload.country_code.strip().upper()
    status = payload.registration_status.strip().lower()
    if len(country_code) != 2 or not country_code.isalpha():
        raise HTTPException(422, "country_code must be a two-letter ISO country code.")
    if status not in {"active", "suspended", "cancelled", "expired", "pending_verification"}:
        raise HTTPException(422, "Invalid registration status.")
    if not payload.approved_crops or not payload.target_weeds or not payload.approved_growth_stages:
        raise HTTPException(422, "Crop, target weed and growth-stage label scope are all required.")
    if not (payload.verification_notes or "").strip():
        raise HTTPException(422, "Record the evidence and checks used to verify this registration and label.")
    if not payload.label_source_url.startswith("https://") or not payload.source_record_url.startswith("https://"):
        raise HTTPException(422, "Official label and registration source URLs must use HTTPS.")
    from urllib.parse import urlparse
    source_host = (urlparse(payload.source_record_url).hostname or "").lower()
    if not (source_host == "nafdac.gov.ng" or source_host.endswith(".nafdac.gov.ng")):
        raise HTTPException(422, "Registration evidence must link to an official NAFDAC source.")
    from datetime import datetime, timezone
    row = payload.dict()
    row.update({
        "country_code": country_code,
        "registration_status": status,
        "verified_at": datetime.now(timezone.utc).isoformat(),
        "verified_by": str(admin.get("email") or ""),
    })
    saved = _admin_registry_upsert(
        "weedid_pesticide_registrations", row, "country_code,registration_number"
    )
    return {"ok": True, "registration": saved}


@router.post("/admin/pesticide-availability")
async def admin_record_pesticide_availability(
    payload: WeedPesticideAvailabilityInput,
    authorization: str = Header(None),
):
    _require_weed_admin(authorization)
    status = payload.availability_status.strip().lower()
    if status not in {"in_stock", "out_of_stock", "unknown"}:
        raise HTTPException(422, "availability_status must be in_stock, out_of_stock or unknown.")
    if status == "in_stock" and (not payload.source_url or not payload.supplier_contact or not payload.agrodealer_id):
        raise HTTPException(422, "In-stock claims require a verified agro-dealer record, source URL and supplier contact.")
    if status == "in_stock":
        dealer_rows = supa_get("weedid_agrodealer_directory", {
            "id": f"eq.{payload.agrodealer_id}",
            "select": "id,business_name,state_name,accreditation_status",
            "limit": "1",
        })
        if not dealer_rows or str(dealer_rows[0].get("accreditation_status")) != "verified":
            raise HTTPException(422, "Supplier must be independently verified as an accredited agro-dealer before stock can be listed.")
        if str(dealer_rows[0].get("state_name") or "").strip().lower() != payload.state_name.strip().lower():
            raise HTTPException(422, "Stock location must match the verified agro-dealer's registered state.")
        if str(dealer_rows[0].get("business_name") or "").strip().lower() != payload.supplier_name.strip().lower():
            raise HTTPException(422, "Supplier name must match the verified agro-dealer record.")
    if payload.source_url and not payload.source_url.startswith("https://"):
        raise HTTPException(422, "Supplier verification source must use HTTPS.")
    from datetime import datetime, timezone
    row = payload.dict()
    row.update({
        "availability_status": status,
        "checked_at": datetime.now(timezone.utc).isoformat(),
    })
    saved = supa_post("weedid_pesticide_availability", row)
    if not saved:
        raise HTTPException(502, "Could not save supplier stock verification.")
    return {"ok": True, "availability": saved}


def resolve_crop_alias(name: str) -> list[dict]:
    """Resolve botanical names and crop aliases to GAIA's canonical crop species."""
    try:
        r = http_requests.post(
            f"{SUPABASE_URL}/rest/v1/rpc/gaia_resolve_crop_alias",
            headers=HEADERS,
            json={"p_name": name},
            timeout=8,
        )
        if r.status_code == 200:
            return r.json() or []
        print(f"[weed] crop alias resolver HTTP {r.status_code}: {r.text[:160]}", flush=True)
    except Exception as e:
        print(f"[weed] crop alias resolver failed: {e}", flush=True)
    return []


def match_species_by_scientific_name(table: str, scientific_names: list[str]) -> list[dict]:
    if not scientific_names:
        return []
    if table == "weedid_species":
        resolved = []
        seen = set()
        for name in scientific_names:
            try:
                r = http_requests.post(
                    f"{SUPABASE_URL}/rest/v1/rpc/gaia_resolve_taxon",
                    headers=HEADERS,
                    json={"p_domain": "weed", "p_name": name,
                          "p_language_code": None, "p_country_code": None},
                    timeout=6,
                )
                matches = r.json() if r.status_code == 200 else []
                for match in matches or []:
                    scientific = match.get("scientific_name")
                    if not scientific or scientific.lower() in seen:
                        continue
                    rows = supa_get(table, {
                        "scientific_name": f"eq.{scientific}",
                        "select": "id,scientific_name,common_names,family",
                        "limit": "1",
                    })
                    if rows:
                        rows[0]["identity_match_type"] = match.get("match_type")
                        rows[0]["identity_review_status"] = match.get("review_status")
                        resolved.extend(rows)
                        seen.add(scientific.lower())
            except Exception as e:
                print(f"[weed] universal taxon resolver failed: {e}", flush=True)
        if resolved:
            return resolved
        return []
    if table == "weedid_crop_species":
        resolved = []
        seen = set()
        for name in scientific_names:
            for match in resolve_crop_alias(name):
                key = match.get("crop_key")
                if not key or key in seen:
                    continue
                rows = supa_get(table, {
                    "crop_key": f"eq.{key}",
                    "select": "id,scientific_name,common_names,family,crop_key",
                    "limit": "1",
                })
                if rows:
                    rows[0]["alias_match_type"] = match.get("match_type")
                    rows[0]["alias_review_status"] = match.get("review_status")
                    resolved.extend(rows)
                    seen.add(key)
        if resolved:
            return resolved
    quoted = ",".join('"' + s.replace('"', '\\"') + '"' for s in scientific_names)
    return supa_get(table, {
        "scientific_name": f"in.({quoted})",
        "select": "id,scientific_name,common_names,family",
    })


def get_rag_bundle_with_status(crop_key: Optional[str], region_code: Optional[str],
                                candidate_ids: list[str], max_species: int = 5) -> tuple[list, bool]:
    """Return the exact RAG payload plus whether the RPC completed successfully."""
    try:
        r = http_requests.post(
            f"{SUPABASE_URL}/rest/v1/rpc/weedid_rag_context",
            headers=HEADERS,
            json={
                "p_crop_key": crop_key,
                "p_region_code": region_code,
                "p_candidate_species_ids": candidate_ids if candidate_ids else None,
                "p_max_species": max_species,
            },
            timeout=15,
        )
        if r.status_code == 200:
            payload = r.json()
            if isinstance(payload, list):
                return payload, True
            print("[weed] rag bundle returned a non-list payload", flush=True)
            return [], False
        print(f"[weed] rag bundle HTTP {r.status_code}", flush=True)
    except Exception as e:
        print(f"[weed] rag bundle failed: {e}", flush=True)
    return [], False


def get_rag_bundle(crop_key: Optional[str], region_code: Optional[str],
                    candidate_ids: list[str], max_species: int = 5) -> list:
    """Compatibility wrapper for callers that do not need retrieval status."""
    return get_rag_bundle_with_status(crop_key, region_code, candidate_ids, max_species)[0]


def get_crop_species_by_id(crop_species_id: str) -> Optional[dict]:
    rows = supa_get("weedid_crop_species", {
        "id": f"eq.{crop_species_id}",
        "select": "id,scientific_name,common_names,family,crop_category",
        "limit": "1",
    })
    return rows[0] if rows else None


# ═══════════════════════════════════════════════════════════════
# DeepSeek
# ═══════════════════════════════════════════════════════════════
def serialize_rag_context(rag_bundle: list) -> str:
    """Return the exact bounded knowledge context embedded in the model prompt."""
    return json.dumps(rag_bundle, indent=2)[:14000]


# ═══════════════════════════════════════════════════════════════
# ENDPOINT 1: GET /weed/crops
# Client calls this to populate the manual crop dropdown
# ═══════════════════════════════════════════════════════════════
@router.get("/weed/crops")
async def list_crops(authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Bearer token")
    try:
        verify_supabase_token(authorization.split(" ", 1)[1])
    except Exception as e:
        raise HTTPException(401, f"Invalid token: {e}")

    rows = supa_get("weedid_crop_species", {
        "select": "id,scientific_name,common_names,family,crop_category",
        "order": "scientific_name.asc",
        "limit": "200",
    })
    return {"ok": True, "crops": rows}


# ═══════════════════════════════════════════════════════════════
# ENDPOINT 2: POST /weed/verify-crop
# Image-based OR manual OR both (mismatch detection)
# ═══════════════════════════════════════════════════════════════
@router.post("/weed/verify-crop")
async def verify_crop(
    image: Optional[UploadFile] = File(None),
    declared_crop: Optional[str] = Form(None),
    crop_species_id: Optional[str] = Form(None),
    latitude: Optional[float] = Form(None),
    longitude: Optional[float] = Form(None),
    country: Optional[str] = Form(None),
    state: Optional[str] = Form(None),
    lga: Optional[str] = Form(None),
    community: Optional[str] = Form(None),
    town: Optional[str] = Form(None),
    country_code: Optional[str] = Form(None),
    authorization: str = Header(None),
):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Bearer token")
    try:
        user = verify_supabase_token(authorization.split(" ", 1)[1])
    except Exception as e:
        raise HTTPException(401, f"Invalid token: {e}")
    user_id = user["sub"]

    # Crop identity in WeedID must originate from Pl@ntNet image identification.
    # A farmer declaration may be used as a cross-check, never as an AI identity.
    if not image:
        raise HTTPException(422, "A crop photograph is required. Pl@ntNet must identify the cultivated crop before WeedID can proceed.")

    # Resolve manual crop_species_id if given by name
    manual_species = None
    if crop_species_id:
        manual_species = get_crop_species_by_id(crop_species_id)
    elif declared_crop:
        # Resolve scientific names, common names and curated aliases to one canonical crop.
        alias_matches = resolve_crop_alias(declared_crop)
        for alias_match in alias_matches:
            rows = supa_get("weedid_crop_species", {
                "crop_key": f"eq.{alias_match.get('crop_key')}",
                "select": "id,scientific_name,common_names,family,crop_key",
                "limit": "1",
            })
            if rows:
                manual_species = rows[0]
                break
        if not manual_species:
            rows = supa_get("weedid_crop_species", {
                "or": f"(scientific_name.ilike.%{declared_crop}%,common_names.cs.{{{declared_crop}}})",
                "select": "id,scientific_name,common_names,family",
                "limit": "1",
            })
            if rows:
                manual_species = rows[0]

    # ── Image path: Pl@ntNet ──
    plantnet_raw = None
    pn_species = []
    if image:
        image_bytes = await image.read()
        if len(image_bytes) > 15 * 1024 * 1024:
            raise HTTPException(413, "Image too large")
        try:
            img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        except Exception:
            raise HTTPException(400, "Invalid image")
        quality = compute_quality(img)
        if not quality["ok"]:
            raise HTTPException(422, detail={
                "error": "quality_gate_failed",
                "reason": quality.get("reason"),
                "issues": quality.get("issues"),
                "coaching": quality.get("coaching"),
            })
        if not os.environ.get("PLANTNET_API_KEY"):
            raise HTTPException(503, "DarkmoorAI botanical identification is temporarily unavailable. Please try again later.")
        plantnet_raw = plantnet_identify(image_bytes, organ="auto")
        if not plantnet_raw or not plantnet_raw.get("results"):
            raise HTTPException(502, "DarkmoorAI could not identify this crop photo. Check the image and try again.")
        for r in plantnet_raw["results"][:5]:
            sci = r.get("species", {}).get("scientificNameWithoutAuthor")
            if sci:
                pn_species.append(sci)

    # ── Match only Pl@ntNet's top-ranked species to crop catalogue ──
    pn_matches = match_species_by_scientific_name("weedid_crop_species", pn_species)
    pn_rank = {name.lower(): index for index, name in enumerate(pn_species)}
    pn_matches.sort(key=lambda row: pn_rank.get((row.get("scientific_name") or "").lower(), 999))
    pn_top_scientific = pn_species[0] if pn_species else None
    top_pn_match = next(
        (row for row in pn_matches
         if (row.get("scientific_name") or "").lower() == (pn_top_scientific or "").lower()),
        None,
    )

    # ── Decide verification_status without promoting a lower-ranked alternative ──
    verification_status = "unconfirmed"
    matched_species_id = None
    confidence = None
    if image and plantnet_raw and plantnet_raw.get("results"):
        confidence = plantnet_raw["results"][0].get("score")

    if image:
        if manual_species and pn_top_scientific:
            declared_scientific = (manual_species.get("scientific_name") or "").lower()
            if declared_scientific == pn_top_scientific.lower():
                matched_species_id = manual_species["id"]
                verification_status = "verified"
            else:
                verification_status = "mismatch"
        elif top_pn_match:
            matched_species_id = top_pn_match["id"]
            verification_status = "verified"
        else:
            verification_status = "unconfirmed"

    # ── Save verification row ──
    verification_row = supa_post("weedid_crop_verifications", {
        "user_id": user_id,
        "crop_species_id": matched_species_id,
        "declared_crop": declared_crop or (manual_species or {}).get("scientific_name"),
        "verification_status": verification_status,
        "confidence": confidence,
        "image_path": f"crop_verifications/{user_id}/{uuid.uuid4()}.jpg" if image else None,
        "latitude": latitude,
        "longitude": longitude,
        "verification_metadata": {
            "plantnet_raw": plantnet_raw,
            "plantnet_candidates": pn_species,
            "plantnet_matches": pn_matches[:3],
            "manual_species": manual_species,
            "field_location": {
                "country": country,
                "state": state,
                "lga": lga,
                "community": community,
                "town": town,
                "country_code": country_code,
            },
        },
        "verified_at": "now()",
    })

    if not verification_row or not verification_row.get("id"):
        raise HTTPException(500, "GAIA could not save this crop verification. Please retry; no verification was created.")

    return {
        "ok": True,
        "crop_verification_id": verification_row["id"],
        "verification_status": verification_status,
        "crop_species_id": matched_species_id,
        "declared_crop": declared_crop,
        "top_species": top_pn_match,
        "confidence": confidence,
        "plantnet_candidates": pn_species,
        "alternatives": pn_matches[1:4],
    }


# ═══════════════════════════════════════════════════════════════
# ENDPOINT 3: POST /weed/diagnose
# Full flow: Pl@ntNet → RAG → DeepSeek → save all
# ═══════════════════════════════════════════════════════════════
@router.post("/weed/diagnose")
async def weed_diagnose(
    image: UploadFile = File(...),
    crop_verification_id: Optional[str] = Form(None),
    crop_key: Optional[str] = Form(None),
    region_code: Optional[str] = Form(None),
    country_code: Optional[str] = Form(None),
    state_name: Optional[str] = Form(None),
    lga_name: Optional[str] = Form(None),
    growth_stage: Optional[str] = Form(None),
    latitude: Optional[float] = Form(None),
    longitude: Optional[float] = Form(None),
    idempotency_key: Optional[str] = Form(None),
    case_id: Optional[str] = Form(None),
    evidence_id: Optional[str] = Form(None),
    follow_up_of: Optional[str] = Form(None),
    authorization: str = Header(None),
):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Bearer token")
    try:
        user = verify_supabase_token(authorization.split(" ", 1)[1])
    except Exception as e:
        raise HTTPException(401, f"Invalid token: {e}")
    user_id = user["sub"]
    try:
        case_bound = require_case_evidence_pair(case_id, evidence_id)
    except EvidenceBindingError as exc:
        raise HTTPException(422, str(exc))

    # Resolve crop verification (or auto-create one from crop_key)
    crop_species = None
    if crop_verification_id:
        rows = supa_get("weedid_crop_verifications", {
            "id": f"eq.{crop_verification_id}",
            "user_id": f"eq.{user_id}",
            "select": "*", "limit": "1",
        })
        if not rows:
            raise HTTPException(404, "Crop verification was not found for this account. Verify the crop again.")
        if rows[0].get("verification_status") not in ("verified", "manual"):
            raise HTTPException(422, "The selected crop has not been verified.")
        if rows[0].get("crop_species_id"):
            crop_species = get_crop_species_by_id(rows[0]["crop_species_id"])
        if not crop_species:
            raise HTTPException(422, "The verified crop is missing from GAIA's crop catalogue.")
    elif crop_key:
        # Auto-create a manual verification
        matches = []
        for alias_match in resolve_crop_alias(crop_key):
            canonical_key = alias_match.get("crop_key")
            if not canonical_key:
                continue
            matches = supa_get("weedid_crop_species", {
                "crop_key": f"eq.{canonical_key}",
                "select": "id,scientific_name,common_names,family,crop_key",
                "limit": "1",
            })
            if matches:
                break
        if not matches:
            matches = supa_get("weedid_crop_species", {
                "scientific_name": f"ilike.%{crop_key}%",
                "select": "id,scientific_name,common_names,family,crop_key",
                "limit": "1",
            })
        if matches:
            crop_species = matches[0]
            verification = supa_post("weedid_crop_verifications", {
                "user_id": user_id,
                "crop_species_id": crop_species["id"],
                "declared_crop": crop_key,
                "verification_status": "manual",
                "latitude": latitude,
                "longitude": longitude,
                "verification_metadata": {"auto_created": True},
                "verified_at": "now()",
            })
            if verification:
                crop_verification_id = verification.get("id")

    if not crop_species:
        raise HTTPException(
            422,
            "Verify the cultivated crop before diagnosing weeds. Use the crop photograph or select a confirmed crop first.",
        )

    # ── Image validation + L1 quality ──
    image_bytes = await image.read()
    if len(image_bytes) > 15 * 1024 * 1024:
        raise HTTPException(413, "Image too large")
    bound_evidence_bytes = image_bytes
    if case_bound:
        try:
            bound_evidence_bytes = load_bound_evidence_bytes(
                case_id=case_id, evidence_id=evidence_id,
                user_id=user_id, uploaded_bytes=image_bytes,
            )
        except EvidenceBindingError as exc:
            raise HTTPException(409, str(exc))
    try:
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except Exception:
        raise HTTPException(400, "Invalid image")
    quality = compute_quality(img)
    if not quality["ok"]:
        raise HTTPException(422, detail={
            "error": "quality_gate_failed",
            "reason": quality.get("reason"),
            "issues": quality.get("issues"),
            "coaching": quality.get("coaching"),
        })

    t0 = time.time()
    idem = idempotency_key or str(uuid.uuid4())

    # ── Pl@ntNet on weed photo ──
    if not os.environ.get("PLANTNET_API_KEY"):
        raise HTTPException(503, "DarkmoorAI botanical identification is temporarily unavailable. Please try again later.")
    plantnet_raw = plantnet_identify(image_bytes, organ="auto")
    if not plantnet_raw or not plantnet_raw.get("results"):
        raise HTTPException(502, "DarkmoorAI could not identify a plant in this photo. Retake a clear close-up and retry.")
    pn_species = []
    for r in plantnet_raw["results"][:5]:
        sci = r.get("species", {}).get("scientificNameWithoutAuthor")
        if sci:
            pn_species.append(sci)
    if not pn_species:
        raise HTTPException(502, "DarkmoorAI could not determine a botanical candidate from this image.")

    # ── Match to weedid_species ──
    matched_weeds = match_species_by_scientific_name("weedid_species", pn_species)
    candidate_ids = [m["id"] for m in matched_weeds]

    # ── RAG bundle ──
    crop_label = crop_species.get("scientific_name") if crop_species else None
    rag_bundle, rag_retrieval_succeeded = get_rag_bundle_with_status(
        crop_label, region_code, candidate_ids, max_species=5
    )
    rag_context = serialize_rag_context(rag_bundle)
    knowledge_provenance = attest_knowledge_snapshot(
        source="supabase.rpc:weedid_rag_context",
        query_context={
            "crop_key": crop_label,
            "region_code": region_code,
            "candidate_species_ids": candidate_ids,
            "max_species": 5,
        },
        records=rag_context,
        retrieval_succeeded=rag_retrieval_succeeded,
        record_count=len(rag_bundle),
    )

    # ── DeepSeek Vision: Pl@ntNet identifies; Vision performs agronomic analysis ──
    resolved_country_code = (country_code or "").strip().upper() or None
    region_context = region_code
    if not resolved_country_code and region_code and region_code.upper().startswith("NG-"):
        resolved_country_code = "NG"

    pesticide_registration_records = []
    pesticide_availability_records = []
    pesticide_restrictions = []
    if resolved_country_code:
        pesticide_registration_records = supa_get("weedid_pesticide_registrations", {
            "country_code": f"eq.{resolved_country_code}",
            "registration_status": "eq.active",
            "select": "id,country_code,authority_name,registration_number,product_name,active_ingredient,formulation,registration_status,approved_crops,target_weeds,approved_growth_stages,label_source_url,source_record_url,approval_date,expiry_date,verified_at",
            "limit": "100",
        })
        pesticide_restrictions = supa_get("weedid_pesticide_restrictions", {
            "country_code": f"eq.{resolved_country_code}",
            "select": "active_ingredient,restriction_status,effective_date,authority_name,source_url,verified_at,notes",
            "limit": "100",
        })
        if state_name:
            pesticide_availability_records = supa_get("weedid_pesticide_availability", {
                "state_name": f"ilike.{state_name}",
                "select": "registration_id,state_name,lga_name,supplier_name,supplier_contact,availability_status,checked_at,source_url",
                "order": "checked_at.desc",
                "limit": "200",
            })

    decision_result = await run_in_threadpool(
        analyze_weed_image,
        image_bytes=image_bytes,
        plantnet_raw=plantnet_raw or {},
        rag_bundle=rag_bundle,
        crop_species=crop_species,
        region_code=region_context,
        country_code=resolved_country_code,
        growth_stage=growth_stage,
        pesticide_registration_records=pesticide_registration_records,
        pesticide_availability_records=pesticide_availability_records,
        pesticide_restrictions=pesticide_restrictions,
        weed_candidates=matched_weeds,
        state_name=state_name,
        lga_name=lga_name,
    )
    if not decision_result:
        raise HTTPException(
            503,
            "DeepSeek Vision analysis is temporarily unavailable. Your image was not marked as diagnosed; please retry shortly.",
        )
    decision = decision_result


    elapsed = int((time.time() - t0) * 1000)

    # ── Save scan ──
    top_species_id = decision.get("top_species_id")
    if top_species_id and top_species_id not in candidate_ids:
        top_species_id = None

    scan = supa_post("weedid_scans", {
        "user_id": user_id,
        "crop_verification_id": crop_verification_id,
        "image_path": f"weed_scans/{user_id}/{idem}.jpg",
        "scan_status": "completed",
        "image_quality": quality,
        "latitude": latitude,
        "longitude": longitude,
        "location_metadata": {"region_code": region_code, "country_code": resolved_country_code, "growth_stage": growth_stage},
        "ai_provider": "plantnet+deepseek",
        "ai_model": "plantnet-v2+deepseek-vision",
        "analysis_metadata": {
            "plantnet_raw": plantnet_raw,
            "deepseek_vision": decision.get("vision_analysis"),
            "chemical_status": decision.get("chemical_status"),
            "leaf_morphology": decision.get("leaf_morphology"),
            "growth_stage_assessment": decision.get("growth_stage_assessment"),
            "chemical_recommendations": decision.get("chemical_recommendations"),
            "registered_product_options": decision.get("registered_product_options"),
            "prevention": decision.get("prevention"),
            "rag_species_count": len(rag_bundle) if isinstance(rag_bundle, list) else 0,
            "knowledge_provenance": knowledge_provenance,
            "deepseek_reasoning": decision.get("reasoning"),
            "deepseek_status": decision.get("identification_status"),
            "processing_ms": elapsed,
            "idempotency_key": idem,
        },
        "completed_at": "now()",
    })
    scan_id = scan.get("id") if scan else None
    if not scan_id:
        raise HTTPException(
            500,
            "GAIA identified the plant but could not persist the scan record. No diagnosis report was saved; please retry.",
        )

    # ── Save identifications (one row per candidate) ──
    id_rows = []
    pn_score_by_name = {r.get("species", {}).get("scientificNameWithoutAuthor"): r.get("score")
                        for r in (plantnet_raw or {}).get("results", [])}
    for m in matched_weeds:
        is_top = (m["id"] == top_species_id)
        id_rows.append({
            "scan_id": scan_id,
            "species_id": m["id"],
            "candidate_rank": pn_rank.get(m["scientific_name"], 99) + 1,
            "confidence": (decision.get("confidence") if is_top else
                           max(0, (pn_score_by_name.get(m["scientific_name"]) or 0) * 100)),
            "is_selected": is_top,
            "visual_evidence": {"plantnet_score": pn_score_by_name.get(m["scientific_name"])},
            "botanical_evidence": next(
                (b.get("morphology") for b in rag_bundle if b.get("species_id") == m["id"]),
                None,
            ) if isinstance(rag_bundle, list) else None,
        })
    for row in id_rows:
        supa_post("weedid_identifications", row)

    # ── Save threat assessment only for a knowledge-base-selected weed ──
    threat = decision.get("threat") or {}
    assessment_id = None
    if top_species_id:
        assessment = supa_post("weedid_threat_assessments", {
            "scan_id": scan_id,
            "severity": threat.get("severity", "medium"),
            "infestation_level": threat.get("infestation_level", "moderate"),
            "crop_damage_potential": threat.get("crop_damage_potential"),
            "spread_risk": threat.get("spread_risk"),
            "management_priority": threat.get("management_priority"),
            "threat_score": threat.get("threat_score"),
            "assessment_details": threat,
        })
        assessment_id = assessment.get("id") if assessment else None

    # ── Save recommendations ──
    rec_count = 0
    if assessment_id and isinstance(decision.get("management"), dict):
        for category, actions in decision["management"].items():
            if not isinstance(actions, list):
                continue
            for action in actions[:8]:
                row = {
                    "assessment_id": assessment_id,
                    "management_category": category,
                    "title": (action[:120] if isinstance(action, str) else str(action)[:120]),
                    "description": (action if isinstance(action, str) else str(action)),
                }
                if supa_post("weedid_recommendations", row):
                    rec_count += 1

    if assessment_id:
        for product in decision.get("chemical_recommendations") or []:
            if not isinstance(product, dict):
                continue
            supa_post("weedid_recommendations", {
                "assessment_id": assessment_id,
                "management_category": "chemical",
                "title": str(product.get("product_name") or "Registered herbicide")[:120],
                "description": json.dumps(product, ensure_ascii=False),
            })

    # ── Save occurrence (spatial evidence) ──
    if latitude is not None and longitude is not None and top_species_id:
        supa_post("weedid_occurrences", {
            "scan_id": scan_id,
            "species_id": top_species_id,
            "user_id": user_id,
            "latitude": latitude,
            "longitude": longitude,
            "infestation_severity": threat.get("severity"),
            "density": threat.get("infestation_level"),
            "observation_date": "now()",
            "verification_status": "unverified",
        })

    plantnet_first = (plantnet_raw.get("results") or [{}])[0]
    plantnet_species = plantnet_first.get("species") or {}
    selected_weed = next((m for m in matched_weeds if m.get("id") == top_species_id), None)
    selected_common = ((selected_weed or {}).get("common_names") or [])
    plantnet_common = plantnet_species.get("commonNames") or []
    plantnet_top = {
        "scientific_name": plantnet_species.get("scientificNameWithoutAuthor"),
        "common_name": plantnet_common[0] if plantnet_common else None,
        "common_names": plantnet_common[:5],
        "confidence": plantnet_first.get("score"),
        "source": "DarkmoorAI Botanical Intelligence",
    }
    selected_scientific = (
        (selected_weed or {}).get("scientific_name") or plantnet_top["scientific_name"]
    )
    identification_status = decision.get("identification_status") or "insufficient_data"
    if not top_species_id and identification_status == "confident":
        identification_status = "insufficient_data"

    weed_model_provenance = model_provenance(
        "gaia-weed-composite", "plantnet-v2+deepseek-vision",
        "GAIA_MODEL_ARTIFACT_SHA256_WEED_COMPOSITE",
        "GAIA_MODEL_CONFIG_VERSION_WEED_COMPOSITE",
    )

    response_payload = {
        "ok": True,
        "scan_id": scan_id,
        "crop_verification_id": crop_verification_id,
        "crop_species": crop_species,
        "plantnet_candidates": pn_species,
        "plantnet_top": plantnet_top,
        "matched_species_ids": candidate_ids,
        "identification_status": identification_status,
        "top_species_id": top_species_id,
        "top_species_label": selected_scientific or plantnet_top["scientific_name"],
        "weed_name": selected_common[0] if selected_common else plantnet_top["common_name"],
        "common_name": selected_common[0] if selected_common else plantnet_top["common_name"],
        "scientific_name": selected_scientific or plantnet_top["scientific_name"],
        "confidence": decision.get("confidence") if top_species_id else None,
        "plantnet_botanical_score": plantnet_top.get("confidence"),
        "alternatives": decision.get("alternatives", []),
        "reasoning": decision.get("reasoning"),
        "threat": threat if top_species_id else {},
        "management": decision.get("management", {}) if top_species_id else {},
        "leaf_morphology": decision.get("leaf_morphology", {}),
        "growth_stage_assessment": decision.get("growth_stage_assessment", {}),
        "chemical_recommendations": decision.get("chemical_recommendations", []),
        "registered_product_options": decision.get("registered_product_options", []),
        "chemical_status": decision.get("chemical_status", "not_assessed"),
        "prevention": decision.get("prevention", []),
        "vision_analysis": decision.get("vision_analysis", {}),
        "safety_warnings": decision.get("safety_warnings", []),
        "recommendations_saved": rec_count,
        "rag_species_count": len(rag_bundle) if isinstance(rag_bundle, list) else 0,
        "knowledge_provenance": knowledge_provenance,
        "processing_ms": elapsed,
        "model_provenance": weed_model_provenance,
        "release_manifest": build_release_manifest(
            specialist_id="WeedID",
            model_provenance=weed_model_provenance,
            knowledge_snapshot=rag_context.encode("utf-8") if rag_retrieval_succeeded else None,
            inference_config={
                "pipeline": "plantnet-identify-then-deepseek-vision-analysis-v2",
                "plantnet": {"model_id": "plantnet-v2", "organ": "auto", "requested_candidates": 5},
                "deepseek": {
                    "model_id": (decision.get("vision_analysis") or {}).get("model", "deepseek-flash"),
                    "response_obtained": decision_result is not None,
                    "temperature": 0.1,
                    "max_tokens": 2600,
                    "response_format": "json_object",
                    "system_prompt_sha256": (decision.get("vision_analysis") or {}).get("system_prompt_sha256"),
                },
                "prompt_context": {
                    "crop_scientific_name": crop_label,
                    "region_code": region_code,
                    "country_code": resolved_country_code,
                    "growth_stage": growth_stage,
                    "plantnet_candidates": pn_species,
                    "plantnet_prompt_summary": [
                        {
                            "scientific_name": item.get("species", {}).get("scientificNameWithoutAuthor"),
                            "common_names": (item.get("species", {}).get("commonNames") or [])[:3],
                            "family": (
                                item.get("species", {}).get("family", {}).get("scientificNameWithoutAuthor")
                                if isinstance(item.get("species", {}).get("family"), dict)
                                else item.get("species", {}).get("family")
                            ),
                            "score": item.get("score"),
                        }
                        for item in (plantnet_raw or {}).get("results", [])[:5]
                    ],
                    "user_prompt_sha256": (decision.get("vision_analysis") or {}).get("user_prompt_sha256"),
                    "knowledge_context_sha256": knowledge_provenance.get("snapshot_sha256"),
                },
                "quality_gate": {"sharpness_min": 30, "exposure_mean_min": 25, "exposure_mean_max": 235, "min_dimension": 200},
                "knowledge_serialization": "json-indent-2-truncate-14000-v1",
            },
            evidence_bytes=bound_evidence_bytes,
        ),
        "identification_note": (
            "GAIA matched this species to its weed knowledge base."
            if top_species_id else
            "DarkmoorAI identified a botanical candidate, but GAIA could not confirm it as a crop-specific weed from its current knowledge base. Do not apply a herbicide based on this result."
        ),
    }
    if case_id and evidence_id:
        canonical = canonical_result_json(response_payload)
        response_payload["inference_result_canonical"] = canonical
        try:
            response_payload["inference_receipt"] = issue_receipt(user_id=user_id, case_id=case_id,
                evidence_id=evidence_id, specialist_id="WeedID", result={k: v for k, v in response_payload.items() if k != "inference_result_canonical"})
        except Exception as exc:
            response_payload.pop("inference_result_canonical", None)
            raise HTTPException(503, "Trusted receipt signing is unavailable; the case-bound inference was not accepted.") from exc
    return response_payload
