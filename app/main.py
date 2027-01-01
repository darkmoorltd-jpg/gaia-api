import os
import time
from contextlib import asynccontextmanager
from fastapi import FastAPI, File, UploadFile, Form, HTTPException, Header, Query, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from PIL import Image, ImageFilter
import io
import numpy as np
import requests as http_requests
from typing import Optional
from datetime import datetime

from app.services.capture_quality import compute_quality, CAPTURE_QUALITY_REQUIREMENTS
from app.routers.diagnostic_cases import router as diagnostic_cases_router
from app.routers.yam_morphology import router as yam_morphology_router

from app.services.auth import verify_supabase_token
from app.services.scan_service import deduct_scan
from app.services.deepseek_vision import run_l5_differential, run_l5_visual_evidence, l5_stats
from app.services.l4_graphrag import build_candidate_pack
from app.schemas.diagnosis import DiagnosisResponse, PredictionItem
from app.services.model_provenance import model_provenance
from app.services.inference_receipts import issue_receipt, canonical_result_json, signing_key_status, canonical_json
from app.services.knowledge_snapshot import attest_knowledge_snapshot
from app.services.release_manifest import build_release_manifest
from app.services.evidence_binding import load_bound_evidence_bytes, EvidenceBindingError, require_case_evidence_pair
from app.routers.uaia_receipts import router as uaia_receipts_router
from app.routers.evidence_governance import router as evidence_governance_router
from app.routers.identity_orchestration import router as identity_orchestration_router
from app.routers.identity_onboarding import router as identity_onboarding_router
from app.routers.identity_verification import router as identity_verification_router
from app.routers.identity_documents import router as identity_documents_router
from app.routers.identity_admin import router as identity_admin_router
from app.routers.identity_country_config import router as identity_country_config_router
from app.routers.identity_global_admin import router as identity_global_admin_router
from app.routers.identity_review import router as identity_review_router
from app.routers.environmental_intelligence import router as environmental_intelligence_router
from app.routers.climate_ingestion import router as climate_ingestion_router
from app.routers.climate_history import router as climate_history_router
from app.routers.climate_forecasts import router as climate_forecasts_router
from app.routers.farm_intelligence import router as farm_intelligence_router
from app.routers.earth_intelligence import router as earth_intelligence_router

# ---- routers (unchanged) ----
from app.routers.voice import router as voice_router
from app.routers.weed import router as weed_router
from app.routers.farming_calendar import router as farming_calendar_router
from app.routers.chat import router as chat_router
from app.routers.assistant_chat import router as assistant_chat_router
from app.routers.assistant_attachments import router as assistant_attachments_router
from app.routers.rag import router as rag_router
from app.routers.tts import router as tts_router
from app.routers.agent import router as agent_router
from app.routers.eudr import router as eudr_router
from app.routers.logistics import router as logistics_router
from app.routers.clinical import router as clinical_router
from app.routers.domain_diagnostics import router as domain_diagnostics_router
from app.routers.veterinary_intelligence import router as veterinary_intelligence_router
from app.routers.domain_vision import router as domain_vision_router
from app.routers.vision_gateway import router as vision_gateway_router
from app.routers.satellite import router as satellite_router
from app.routers.translate import router as translate_router
from app.routers.purchases import router as purchases_router
from app.routers.wallet import router as wallet_router
from app.routers.wallet_pin import router as wallet_pin_router
from app.routers.wallet_pdf import router as wallet_pdf_router
from app.routers.rosca_pdf import router as rosca_pdf_router
from app.routers.marketplace import router as marketplace_router
from app.routers.badge import router as badge_router
from app.routers.notifications import router as notifications_router
from app.routers.payment import router as payment_router
from app.routers.stripe_payments import router as stripe_router
from app.routers.crypto_payments import router as crypto_router
from app.routers.agro_tools import router as agro_router
from app.routers.season import router as season_router
from app.routers.cron import router as cron_router
from app.routers.admin_push import router as admin_push_router
from app.routers.agronomist import router as agronomist_router
from app.routers.ndfr import router as ndfr_router
from app.routers.state_import import router as state_import_router
from app.routers.ndfr_claim import router as ndfr_claim_router
from app.routers.messaging import router as messaging_router
from app.routers.identity_document import router as identity_document_router
from app.routers.bioid import router as bioid_router
from app.routers.ninja_cac import router as ninja_cac_router
from app.routers.driver_verification import router as driver_verification_router
from app.routers.driver_due_diligence import router as driver_due_diligence_router
import re

SUPABASE_URL = os.environ.get("SUPABASE_URL", "https://pxvtvuwlpzwlkdoxjrep.supabase.co")
SUPABASE_SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")
HEADERS = {
    "apikey": SUPABASE_SERVICE_KEY,
    "Authorization": "Bearer " + SUPABASE_SERVICE_KEY,
    "Content-Type": "application/json",
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("GAIA API starting — L4+L5 engine (no local models)", flush=True)
    yield
    print("GAIA API shutting down", flush=True)


app = FastAPI(title="GAIA Model API", version="2.0.0", lifespan=lifespan)

app.include_router(evidence_governance_router)
app.include_router(diagnostic_cases_router)
app.include_router(yam_morphology_router)
app.include_router(voice_router)
app.include_router(weed_router)
app.include_router(farming_calendar_router)
app.include_router(chat_router)
app.include_router(assistant_chat_router)
app.include_router(assistant_attachments_router)
app.include_router(rag_router)
app.include_router(tts_router)
app.include_router(agent_router)
app.include_router(eudr_router)
app.include_router(logistics_router)
app.include_router(clinical_router)
app.include_router(domain_diagnostics_router)
app.include_router(veterinary_intelligence_router)
app.include_router(domain_vision_router)
app.include_router(vision_gateway_router)
app.include_router(satellite_router)
app.include_router(translate_router)
app.include_router(purchases_router)
app.include_router(wallet_router)
app.include_router(wallet_pdf_router)
app.include_router(rosca_pdf_router)
app.include_router(wallet_pin_router)
app.include_router(marketplace_router)
app.include_router(badge_router)
app.include_router(notifications_router)
app.include_router(payment_router)
app.include_router(stripe_router)
app.include_router(crypto_router)
app.include_router(agro_router)
app.include_router(season_router)
app.include_router(cron_router)
app.include_router(admin_push_router)
app.include_router(agronomist_router)
app.include_router(ndfr_router)
app.include_router(state_import_router)
app.include_router(ndfr_claim_router)
app.include_router(messaging_router)
app.include_router(identity_document_router)
app.include_router(bioid_router)
app.include_router(ninja_cac_router)
app.include_router(driver_verification_router)
app.include_router(driver_due_diligence_router)
app.include_router(uaia_receipts_router)
app.include_router(identity_orchestration_router)
app.include_router(identity_onboarding_router)
app.include_router(identity_verification_router)
app.include_router(identity_documents_router)
app.include_router(identity_admin_router)
app.include_router(identity_country_config_router)
app.include_router(identity_global_admin_router)
app.include_router(identity_review_router)
app.include_router(environmental_intelligence_router)
app.include_router(climate_ingestion_router)
app.include_router(climate_history_router)
app.include_router(climate_forecasts_router)
app.include_router(farm_intelligence_router)
app.include_router(earth_intelligence_router)
app.include_router(identity_document_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# L2 PLANTNET SPECIES ANCHOR
# ============================================================
def plantnet_identify(image_bytes: bytes, organ: str = "leaf") -> Optional[dict]:
    api_key = os.environ.get("PLANTNET_API_KEY")
    if not api_key:
        return None
    try:
        r = http_requests.post(
            "https://my-api.plantnet.org/v2/identify/all",
            params={"api-key": api_key, "nb-results": 5},
            files={"images": ("image.jpg", image_bytes, "image/jpeg")},
            data={"organs": organ},
            timeout=10,
        )
        if r.status_code != 200:
            print(f"[plantnet] HTTP {r.status_code}", flush=True)
            return None
        return r.json()
    except Exception as e:
        print(f"[plantnet] failed: {e}", flush=True)
        return None


def resolve_plantnet_crop_anchor(species_anchor: Optional[dict], requested_crop: str) -> dict:
    """Resolve Pl@ntNet's species anchor against canonical CropID; never silently switch crop context."""
    if not species_anchor:
        return {"resolved": False, "reason": "species_anchor_unavailable"}
    score = float(species_anchor.get("score") or 0)
    scientific_name = (species_anchor.get("scientific_name") or "").strip()
    if score < 0.65 or not scientific_name:
        return {"resolved": False, "reason": "below_identity_threshold_or_missing_scientific_name"}
    try:
        response = http_requests.post(
            SUPABASE_URL + "/rest/v1/rpc/gaia_resolve_taxon",
            headers=HEADERS,
            json={
                "p_domain": "crop",
                "p_name": scientific_name,
                "p_language_code": None,
                "p_country_code": None,
            },
            timeout=5,
        )
        if response.status_code != 200:
            return {"resolved": False, "reason": "crop_identity_resolver_unavailable"}
        rows = response.json() or []
        if not rows:
            return {"resolved": False, "reason": "species_not_in_canonical_crop_catalogue"}
        match = rows[0]
        canonical_key = (match.get("canonical_key") or "").lower().strip()
        if not canonical_key:
            return {"resolved": False, "reason": "canonical_crop_key_missing"}
        return {
            "resolved": True,
            "canonical_crop_key": canonical_key,
            "common_name": match.get("common_name"),
            "scientific_name": match.get("scientific_name"),
            "match_type": match.get("match_type"),
            "identity_review_status": match.get("review_status"),
            "plantnet_score": score,
            "requested_crop_key": requested_crop,
            "crop_context_match": canonical_key == requested_crop.lower().strip(),
            "crop_context_conflict": canonical_key != requested_crop.lower().strip(),
            "source": "gaia_resolve_taxon",
        }
    except Exception as exc:
        print(f"[identity] Pl@ntNet crop anchor resolution failed: {exc}", flush=True)
        return {"resolved": False, "reason": "crop_identity_resolution_failed"}


# ============================================================
# L3 CONTEXTUAL PRIORS
# ============================================================
STATE_CODES = {
    "Abia": "NG-AB", "Adamawa": "NG-AD", "Akwa Ibom": "NG-AK",
    "Anambra": "NG-AN", "Bauchi": "NG-BA", "Bayelsa": "NG-BY",
    "Benue": "NG-BE", "Borno": "NG-BO", "Cross River": "NG-CR",
    "Delta": "NG-DE", "Ebonyi": "NG-EB", "Edo": "NG-ED",
    "Ekiti": "NG-EK", "Enugu": "NG-EN", "FCT Abuja": "NG-FC",
    "Gombe": "NG-GO", "Imo": "NG-IM", "Jigawa": "NG-JI",
    "Kaduna": "NG-KD", "Kano": "NG-KN", "Katsina": "NG-KT",
    "Kebbi": "NG-KE", "Kogi": "NG-KO", "Kwara": "NG-KW",
    "Lagos": "NG-LA", "Nasarawa": "NG-NA", "Niger": "NG-NI",
    "Ogun": "NG-OG", "Ondo": "NG-ON", "Osun": "NG-OS",
    "Oyo": "NG-OY", "Plateau": "NG-PL", "Rivers": "NG-RI",
    "Sokoto": "NG-SO", "Taraba": "NG-TA", "Yobe": "NG-YO",
    "Zamfara": "NG-ZA",
}
SEVERITY_WEIGHTS = {"low": 1.1, "medium": 1.2, "high": 1.4, "outbreak": 1.6}


def lookup_region_code(user_id: str, client_region: Optional[str]) -> Optional[str]:
    if client_region:
        return client_region
    try:
        r = http_requests.get(
            SUPABASE_URL + "/rest/v1/user_profiles",
            headers=HEADERS,
            params={"user_id": "eq." + user_id, "select": "state"},
            timeout=3,
        )
        if r.status_code == 200 and r.json():
            state = r.json()[0].get("state")
            if state:
                return STATE_CODES.get(state)
    except Exception as e:
        print(f"[l3] region lookup failed: {e}", flush=True)
    return None


def fetch_prior_multipliers(region_code: Optional[str], crop_hint: Optional[str]) -> dict:
    multipliers = {}
    if not region_code:
        return multipliers
    try:
        r1 = http_requests.get(
            SUPABASE_URL + "/rest/v1/region_disease_priors",
            headers=HEADERS,
            params={"region_code": "eq." + region_code, "select": "*"},
            timeout=5,
        )
        if r1.status_code == 200:
            current_month = datetime.utcnow().month
            for p in r1.json():
                months = p.get("months")
                if months and current_month not in months:
                    continue
                key = (p.get("crop_key") or "").lower() + ":" + (p.get("disease_label") or "").lower()
                multipliers[key] = multipliers.get(key, 1.0) * float(p.get("weight", 1.0))
    except Exception as e:
        print(f"[l3] priors fetch failed: {e}", flush=True)
    try:
        r2 = http_requests.get(
            SUPABASE_URL + "/rest/v1/disease_alerts",
            headers=HEADERS,
            params={"region_code": "eq." + region_code,
                    "valid_until": "gt." + datetime.utcnow().isoformat(),
                    "select": "*"},
            timeout=5,
        )
        if r2.status_code == 200:
            for a in r2.json():
                key = (a.get("crop_key") or "").lower() + ":" + (a.get("disease_label") or "").lower()
                mult = SEVERITY_WEIGHTS.get(a.get("severity"), 1.0)
                multipliers[key] = multipliers.get(key, 1.0) * mult
    except Exception as e:
        print(f"[l3] alerts fetch failed: {e}", flush=True)
    return multipliers


def apply_l3_priors(predictions: list, crop_hint: Optional[str], multipliers: dict) -> list:
    if not multipliers:
        return predictions
    crop_key = (crop_hint or "").lower()
    adjusted = []
    for p in predictions:
        label = p.get("label", "")
        conf = float(p.get("confidence", 0))
        mult = multipliers.get(crop_key + ":" + label.lower(), 1.0)
        adjusted.append({
            "label": label,
            "confidence": round(min(conf * mult, 99.9), 2),
        })
    total = sum(p["confidence"] for p in adjusted)
    if total > 0:
        for p in adjusted:
            p["confidence"] = round(p["confidence"] / total * 100, 2)
    adjusted.sort(key=lambda x: x["confidence"], reverse=True)
    return adjusted


# ============================================================
# HEALTH
# ============================================================
@app.api_route("/health", methods=["GET", "HEAD"])
async def health():
    supabase_url = os.environ.get("SUPABASE_URL", "").rstrip("/")
    project_ref = supabase_url.split("://")[-1].split(".", 1)[0] if supabase_url else None
    diagnostic_allowed_ref = os.environ.get("DIAGNOSTIC_CASE_ENGINE_ALLOWED_PROJECT_REF", "ceyngigjjkdpejvqeuzq")
    diagnostic_engine_enabled = os.environ.get("DIAGNOSTIC_CASE_ENGINE_ENABLED", "false").lower() == "true"
    return {
        "ok": True,
        "version": "2.0.0",
        "engine": "L4-GraphRAG + L5-DeepSeek (no local models)",
        "env": {
            "SUPABASE_URL": bool(supabase_url),
            "SUPABASE_SERVICE_KEY": bool(os.environ.get("SUPABASE_SERVICE_KEY")),
            "DEEPSEEK_API_KEY": bool(os.environ.get("DEEPSEEK_API_KEY")),
            "PLANTNET_API_KEY": bool(os.environ.get("PLANTNET_API_KEY")),
        },
        "diagnostic_case_engine": {
            "enabled": diagnostic_engine_enabled,
            "project_ref": project_ref,
            "project_allowlisted": bool(project_ref and project_ref == diagnostic_allowed_ref),
            "storage_configured": bool(supabase_url and os.environ.get("SUPABASE_SERVICE_KEY")),
            "deepseek_configured": bool(os.environ.get("DEEPSEEK_API_KEY")),
            "definitive_diagnosis_enabled": False,
        },
        "uaia_receipt_signing": signing_key_status(),
        "l5_stats": l5_stats(),
    }


# L1 ENDPOINT
# ============================================================
@app.get("/identity/resolve")
async def resolve_identity(
    domain: str = Query(..., pattern="^(crop|weed|animal|aquatic)$"),
    name: str = Query(..., min_length=1, max_length=200),
    language_code: Optional[str] = Query(None, max_length=12),
    country_code: Optional[str] = Query(None, max_length=2),
    authorization: str = Header(None),
):
    """Resolve a scientific/common/local name to a canonical DarkmoorAI taxon identity."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Bearer token")
    try:
        verify_supabase_token(authorization.split(" ", 1)[1])
    except Exception:
        raise HTTPException(401, "Invalid token")
    try:
        result = http_requests.post(
            SUPABASE_URL + "/rest/v1/rpc/gaia_resolve_taxon",
            headers=HEADERS,
            json={"p_domain": domain, "p_name": name,
                  "p_language_code": language_code, "p_country_code": country_code},
            timeout=6,
        )
        if result.status_code != 200:
            print(f"[identity] resolver HTTP {result.status_code}: {result.text[:160]}", flush=True)
            raise HTTPException(503, "Identity resolver temporarily unavailable")
        matches = result.json() or []
        return {"ok": True, "domain": domain, "query": name,
                "match_count": len(matches), "matches": matches,
                "status": "matched" if matches else "unmatched"}
    except HTTPException:
        raise
    except Exception as exc:
        print(f"[identity] resolver failed: {exc}", flush=True)
        raise HTTPException(503, "Identity resolver temporarily unavailable")


@app.get("/identity/crops")
async def list_identity_crops(
    authorization: str = Header(None),
):
    """Return the canonical CropID picker from the shared identity catalogue."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Bearer token")
    try:
        verify_supabase_token(authorization.split(" ", 1)[1])
    except Exception:
        raise HTTPException(401, "Invalid token")
    try:
        result = http_requests.get(
            SUPABASE_URL + "/rest/v1/kb_crops",
            headers=HEADERS,
            params={"select": "crop_key,common_name,scientific_name,taxon_group",
                    "order": "common_name.asc"},
            timeout=8,
        )
        if result.status_code != 200:
            raise HTTPException(503, "Crop catalogue temporarily unavailable")
        return {"ok": True, "items": result.json() or []}
    except HTTPException:
        raise
    except Exception as exc:
        print(f"[identity] crop catalogue failed: {exc}", flush=True)
        raise HTTPException(503, "Crop catalogue temporarily unavailable")


@app.post("/quality-check")
async def quality_check(
    image: UploadFile = File(...),
    view_tag: Optional[str] = Form("upper_blade"),
    authorization: str = Header(None),
):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Bearer token")
    token = authorization.split(" ", 1)[1]
    try:
        verify_supabase_token(token)
    except Exception as e:
        raise HTTPException(401, "Invalid token: " + str(e))
    contents = await image.read()
    if len(contents) > 15 * 1024 * 1024:
        raise HTTPException(413, "Image too large")
    try:
        img = Image.open(io.BytesIO(contents)).convert("RGB")
    except Exception:
        raise HTTPException(400, "Invalid image")
    return compute_quality(img, view_tag)


# ============================================================
# L2 ENDPOINT
# ============================================================
def result_without_receipt(result):
    return {k: v for k, v in result.items() if k not in ("inference_receipt", "inference_result_canonical")}


def _issue_crop_receipt(result, user_id, case_id, evidence_id, *,
                        evidence_bytes=None, knowledge_snapshot=None,
                        inference_config=None):
    result["release_manifest"] = build_release_manifest(
        specialist_id="CropID",
        model_provenance=result.get("model_provenance") or {},
        knowledge_snapshot=knowledge_snapshot,
        inference_config=inference_config,
        evidence_bytes=evidence_bytes,
    )
    if not case_id or not evidence_id:
        return result
    canonical = canonical_result_json(result)
    result["inference_result_canonical"] = canonical
    try:
        result["inference_receipt"] = issue_receipt(user_id=user_id, case_id=case_id,
            evidence_id=evidence_id, specialist_id="CropID", result=result_without_receipt(result))
    except Exception as exc:
        result.pop("inference_result_canonical", None)
        raise HTTPException(503, "Trusted receipt signing is unavailable; the case-bound inference was not accepted.") from exc
    return result


@app.post("/identify-crop")
async def identify_crop(
    image: UploadFile = File(...),
    organ: str = Form("auto"),
    case_id: Optional[str] = Form(None),
    evidence_id: Optional[str] = Form(None),
    authorization: str = Header(None),
):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Bearer token")
    token = authorization.split(" ", 1)[1]
    try:
        authenticated_user = verify_supabase_token(token)
    except Exception as e:
        raise HTTPException(401, "Invalid token: " + str(e))

    try:
        case_bound = require_case_evidence_pair(case_id, evidence_id)
    except EvidenceBindingError as exc:
        raise HTTPException(422, str(exc))
    contents = await image.read()
    if len(contents) > 15 * 1024 * 1024:
        raise HTTPException(413, "Image too large")
    bound_evidence_bytes = contents
    if case_bound:
        try:
            bound_evidence_bytes = load_bound_evidence_bytes(
                case_id=case_id, evidence_id=evidence_id,
                user_id=authenticated_user["sub"], uploaded_bytes=contents,
            )
        except EvidenceBindingError as exc:
            raise HTTPException(409, str(exc))

    api_key = os.environ.get("PLANTNET_API_KEY")
    if not api_key:
        raise HTTPException(503, "PLANTNET_API_KEY not configured")

    pn = plantnet_identify(contents, organ=organ)
    if pn is None:
        return _issue_crop_receipt({"ok": False, "is_plant": False, "reason": "identify_service_failed", "message": "Could not reach species ID service.", "model_provenance": model_provenance("plantnet", "plantnet-v2", "GAIA_MODEL_ARTIFACT_SHA256_PLANTNET", "GAIA_MODEL_CONFIG_VERSION_PLANTNET")}, authenticated_user["sub"], case_id, evidence_id,
            evidence_bytes=bound_evidence_bytes, inference_config={
        "provider": "plantnet",
        "model_id": "plantnet-v2",
        "endpoint": "identify/all",
        "organ": organ,
        "requested_candidates": 5,
        "crop_mapping_policy": "top-ranked-only-threshold-0.65-v1",
        "knowledge_resolution": "gaia_resolve_taxon_then_kb_crops-v1",
        "image_transport": "original-upload-bytes"
    })

    results = pn.get("results") or []
    if not results:
        return _issue_crop_receipt({"ok": False, "is_plant": False, "reason": "not_a_plant", "message": "No plant detected.", "model_provenance": model_provenance("plantnet", "plantnet-v2", "GAIA_MODEL_ARTIFACT_SHA256_PLANTNET", "GAIA_MODEL_CONFIG_VERSION_PLANTNET")}, authenticated_user["sub"], case_id, evidence_id,
            evidence_bytes=bound_evidence_bytes, inference_config={
        "provider": "plantnet",
        "model_id": "plantnet-v2",
        "endpoint": "identify/all",
        "organ": organ,
        "requested_candidates": 5,
        "crop_mapping_policy": "top-ranked-only-threshold-0.65-v1",
        "knowledge_resolution": "gaia_resolve_taxon_then_kb_crops-v1",
        "image_transport": "original-upload-bytes"
    })

    suggestions = []
    knowledge_records = []
    knowledge_retrieval_succeeded = True
    for r in results[:5]:
        species = r.get("species", {})
        sci = species.get("scientificNameWithoutAuthor", "") or ""
        gbif_id = (species.get("gbif") or {}).get("id")
        common = species.get("commonNames") or []
        score = float(r.get("score") or 0)
        crop = None
        match_meta = None
        try:
            if sci:
                resolver_query = {
                    "p_domain": "crop", "p_name": sci,
                    "p_language_code": None, "p_country_code": None,
                }
                resolved = http_requests.post(
                    SUPABASE_URL + "/rest/v1/rpc/gaia_resolve_taxon",
                    headers=HEADERS,
                    json=resolver_query,
                    timeout=4,
                )
                if resolved.status_code == 200:
                    resolver_rows = resolved.json() or []
                    knowledge_records.append({
                        "source": "supabase.rpc:gaia_resolve_taxon",
                        "query": resolver_query,
                        "records": resolver_rows[:1],
                    })
                    if resolver_rows:
                        match_meta = resolver_rows[0]
                        crop = {
                            "crop_key": match_meta.get("canonical_key"),
                            "common_name": match_meta.get("common_name"),
                            "scientific_name": match_meta.get("scientific_name"),
                        }
                else:
                    knowledge_retrieval_succeeded = False
            if not crop and gbif_id:
                fallback_query = {
                    "gbif_taxon_id": "eq." + str(gbif_id),
                    "select": "crop_key,common_name,scientific_name",
                    "limit": 1,
                }
                resp = http_requests.get(
                    SUPABASE_URL + "/rest/v1/kb_crops", headers=HEADERS,
                    params=fallback_query,
                    timeout=3,
                )
                if resp.status_code == 200:
                    fallback_rows = resp.json() or []
                    knowledge_records.append({
                        "source": "supabase.table:kb_crops",
                        "query": fallback_query,
                        "records": fallback_rows[:1],
                    })
                    if fallback_rows:
                        crop = fallback_rows[0]
                else:
                    knowledge_retrieval_succeeded = False
        except Exception as exc:
            knowledge_retrieval_succeeded = False
            print(f"[identity] crop resolver failed: {exc}", flush=True)
        suggestions.append({
            "crop_key": crop["crop_key"] if crop else None,
            "common_name": crop.get("common_name") if crop else None,
            "scientific_name": sci,
            "common_names": common[:3],
            "score": round(score, 3),
            "supported": crop is not None,
            "identity_match_type": (match_meta or {}).get("match_type"),
            "identity_review_status": (match_meta or {}).get("review_status"),
        })

    knowledge_provenance = attest_knowledge_snapshot(
        source="supabase:gaia_resolve_taxon+kb_crops",
        query_context={"domain": "crop", "candidate_count": min(len(results), 5)},
        records=knowledge_records,
        retrieval_succeeded=knowledge_retrieval_succeeded,
        record_count=sum(len(item.get("records") or []) for item in knowledge_records),
    )

    # Only the top botanical candidate may auto-map to a crop. Never promote
    # a lower-ranked candidate merely because it exists in the crop catalogue.
    top_supported = suggestions[0] if suggestions and suggestions[0]["supported"] else None
    if top_supported and top_supported["score"] >= 0.65:
        return _issue_crop_receipt({"ok": True, "is_plant": True, "confidence_level": "high", "detected_crop_key": top_supported["crop_key"], "detected_crop_scientific": top_supported["scientific_name"], "detected_crop_score": top_supported["score"], "suggestions": suggestions, "knowledge_provenance": knowledge_provenance, "model_provenance": model_provenance("plantnet", "plantnet-v2", "GAIA_MODEL_ARTIFACT_SHA256_PLANTNET", "GAIA_MODEL_CONFIG_VERSION_PLANTNET")}, authenticated_user["sub"], case_id, evidence_id, evidence_bytes=bound_evidence_bytes,
            knowledge_snapshot=canonical_json(knowledge_records) if knowledge_retrieval_succeeded else None,
            inference_config={
        "provider": "plantnet",
        "model_id": "plantnet-v2",
        "endpoint": "identify/all",
        "organ": organ,
        "requested_candidates": 5,
        "crop_mapping_policy": "top-ranked-only-threshold-0.65-v1",
        "knowledge_resolution": "gaia_resolve_taxon_then_kb_crops-v1",
        "image_transport": "original-upload-bytes"
    })
    elif top_supported:
        return _issue_crop_receipt({"ok": True, "is_plant": True, "confidence_level": "medium", "detected_crop_key": top_supported["crop_key"], "detected_crop_scientific": top_supported["scientific_name"], "detected_crop_score": top_supported["score"], "message": "Possible match — please confirm", "suggestions": suggestions, "knowledge_provenance": knowledge_provenance, "model_provenance": model_provenance("plantnet", "plantnet-v2", "GAIA_MODEL_ARTIFACT_SHA256_PLANTNET", "GAIA_MODEL_CONFIG_VERSION_PLANTNET")}, authenticated_user["sub"], case_id, evidence_id, evidence_bytes=bound_evidence_bytes,
            knowledge_snapshot=canonical_json(knowledge_records) if knowledge_retrieval_succeeded else None,
            inference_config={
        "provider": "plantnet",
        "model_id": "plantnet-v2",
        "endpoint": "identify/all",
        "organ": organ,
        "requested_candidates": 5,
        "crop_mapping_policy": "top-ranked-only-threshold-0.65-v1",
        "knowledge_resolution": "gaia_resolve_taxon_then_kb_crops-v1",
        "image_transport": "original-upload-bytes"
    })
    else:
        top_name = suggestions[0]["scientific_name"] if suggestions else "unknown plant"
        return _issue_crop_receipt({"ok": True, "is_plant": True, "confidence_level": "low", "detected_crop_key": None, "message": "Looks like " + top_name + " — not in supported crops.", "suggestions": suggestions, "knowledge_provenance": knowledge_provenance, "model_provenance": model_provenance("plantnet", "plantnet-v2", "GAIA_MODEL_ARTIFACT_SHA256_PLANTNET", "GAIA_MODEL_CONFIG_VERSION_PLANTNET")}, authenticated_user["sub"], case_id, evidence_id, evidence_bytes=bound_evidence_bytes,
            knowledge_snapshot=canonical_json(knowledge_records) if knowledge_retrieval_succeeded else None,
            inference_config={
        "provider": "plantnet",
        "model_id": "plantnet-v2",
        "endpoint": "identify/all",
        "organ": organ,
        "requested_candidates": 5,
        "crop_mapping_policy": "top-ranked-only-threshold-0.65-v1",
        "knowledge_resolution": "gaia_resolve_taxon_then_kb_crops-v1",
        "image_transport": "original-upload-bytes"
    })


# ============================================================
# MAIN DIAGNOSE — L1→L2→L3→L4→L5 (no local model)
# ============================================================
@app.post("/diagnose", response_model=DiagnosisResponse)
async def diagnose(
    image: UploadFile = File(...),
    model: str = Form(...),
    authorization: str = Header(None),
    growth_stage: Optional[str] = Form(None),
    view_tag: Optional[str] = Form(None),
    crop_hint: Optional[str] = Form(None),
    region_code: Optional[str] = Form(None),
):
    start = time.time()

    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Bearer token")
    token = authorization.split(" ", 1)[1]
    try:
        user = verify_supabase_token(token)
    except Exception as e:
        raise HTTPException(401, "Invalid token: " + str(e))
    user_id = user["sub"]

    contents = await image.read()
    if len(contents) > 15 * 1024 * 1024:
        raise HTTPException(413, "Image too large")
    try:
        img = Image.open(io.BytesIO(contents)).convert("RGB")
    except Exception:
        raise HTTPException(400, "Invalid image")

    # Enforce the same view-specific capture gate server-side; client checks are not trusted.
    capture_quality = compute_quality(img, view_tag or "upper_blade")
    if not capture_quality["ok"]:
        raise HTTPException(422, {
            "stage": "capture_quality_failed",
            "quality": capture_quality,
            "message": "Retake this organ view before diagnosis. No scan credit was deducted.",
        })

    # Deduct scan BEFORE diagnosis work — money gate
    try:
        remaining = deduct_scan(user_id, cost=1)
    except Exception as e:
        raise HTTPException(402, "Insufficient scans: " + str(e))

    effective_crop = (crop_hint or model or "maize").lower().strip()

    try:
        # L2: Pl@ntNet species anchor (optional enrichment)
        species_anchor = None
        if os.environ.get("PLANTNET_API_KEY"):
            try:
                organ_map = {"upper_blade": "leaf", "underside_shade": "leaf",
                             "stalk_split": "stem", "root_washed": "root"}
                organ = organ_map.get(view_tag or "upper_blade", "leaf")
                pn = plantnet_identify(contents, organ=organ)
                if pn and pn.get("results"):
                    top_pn = pn["results"][0]
                    species_anchor = {
                        "scientific_name": top_pn.get("species", {}).get("scientificNameWithoutAuthor"),
                        "common_names": (top_pn.get("species", {}).get("commonNames") or [])[:3],
                        "score": top_pn.get("score"),
                    }
                    # Bind the visual species anchor to canonical CropID identity.
                    # A disagreement never silently changes the farmer-selected crop.
                    species_anchor["crop_identity"] = resolve_plantnet_crop_anchor(
                        species_anchor, effective_crop
                    )
            except Exception as e:
                print(f"[l2] failed: {e}", flush=True)

        # L4: Vector + GraphRAG candidate pack
        l4_pack = None
        try:
            l4_pack = build_candidate_pack(
                crop_key=effective_crop,
                growth_stage=growth_stage,
                view_tag=view_tag or "upper_blade",
                region_code=region_code,
                limit=8,
            )
            print(f"[l4] {l4_pack.get('candidate_count', 0)} candidates for {effective_crop}", flush=True)
        except Exception as e:
            print(f"[l4] failed: {e}", flush=True)
            l4_pack = {"candidates": [], "crop_key": effective_crop}

        candidates = l4_pack.get("candidates", [])
        diagnostic_gate = (l4_pack or {}).get("diagnostic_release_gate") or {}
        crop_identity = (species_anchor or {}).get("crop_identity") or {}
        crop_identity_conflict = bool(crop_identity.get("crop_context_conflict"))
        diagnostic_allowed = bool(diagnostic_gate.get("diagnostic_claims_allowed")) and not crop_identity_conflict
        if crop_identity_conflict:
            diagnostic_gate = {
                **diagnostic_gate,
                "diagnostic_claims_allowed": False,
                "decision": "abstain_crop_identity_conflict",
                "reason": "The Pl@ntNet species anchor resolves to a different canonical crop than the selected crop context. Confirm the crop before diagnostic claims.",
                "crop_identity_conflict": {
                    "requested_crop_key": effective_crop,
                    "detected_crop_key": crop_identity.get("canonical_crop_key"),
                },
            }
        if not candidates:
            candidates = [{
                "card_id": f"{effective_crop}:unknown",
                "common_name": "Unknown condition",
                "category": "unknown",
                "discriminators": {"for_traits": [], "against_traits": []},
            }]

        # L5 image analysis is available for provisional farmer-facing assistance
        # even when knowledge cards have not completed expert evidence review.
        # The release gate controls whether GAIA may call a result validated,
        # not whether the image can be analyzed. Crop identity conflicts still abstain.
        l5_analysis = None
        if not crop_identity_conflict:
            try:
                l5_analysis = run_l5_differential(
                    image_bytes=contents,
                    crop_key=effective_crop,
                    growth_stage=growth_stage,
                    view_tag=view_tag or "upper_blade",
                    region_code=region_code,
                    candidates=candidates,
                    species_anchor=species_anchor,
                )
                if l5_analysis:
                    l5_analysis["mode"] = (
                        "validated_differential" if diagnostic_allowed
                        else "provisional_ai_differential_unreviewed_knowledge"
                    )
                    l5_analysis["diagnostic_claims_allowed"] = bool(diagnostic_allowed)
                    l5_analysis["knowledge_review_warning"] = (
                        None if diagnostic_allowed
                        else "AI-generated provisional assessment using knowledge records that have not completed expert evidence review."
                    )
                    print(
                        f"[l5] mode={l5_analysis['mode']} "
                        f"best={l5_analysis.get('best_candidate_id')}",
                        flush=True,
                    )
            except Exception as e:
                print(f"[l5] differential failed: {e}", flush=True)
        else:
            l5_analysis = {
                "mode": "abstain_crop_identity_conflict",
                "diagnostic_claims_allowed": False,
                "reason": "The image species anchor conflicts with the selected crop. Confirm the crop and upload again.",
            }

        if not l5_analysis or not l5_analysis.get("differential"):
            try:
                visual = run_l5_visual_evidence(
                    image_bytes=contents,
                    crop_key=effective_crop,
                    growth_stage=growth_stage,
                    view_tag=view_tag or "upper_blade",
                    region_code=region_code,
                    candidates=candidates,
                ) if not crop_identity_conflict else None
                missing_views = sorted({
                    required_view
                    for card in candidates
                    for required_view in (card.get("required_views") or [])
                    if required_view != (view_tag or "upper_blade")
                })
                follow_up_tests = sorted({
                    str((card.get("discriminators") or {}).get("lab_confirm"))
                    for card in candidates
                    if (card.get("discriminators") or {}).get("lab_confirm")
                })
                l5_analysis = {
                    **(l5_analysis or {}),
                    "mode": "observation_only_no_diagnosis" if not crop_identity_conflict else "abstain_crop_identity_conflict",
                    "visual_evidence": visual,
                    "competing_explanations": [
                        {
                            "card_id": card.get("card_id"),
                            "name": card.get("common_name"),
                            "category": card.get("category"),
                            "evidence_status": card.get("evidence_status") or "unreviewed",
                        }
                        for card in candidates
                    ],
                    "missing_views": missing_views,
                    "follow_up_tests": follow_up_tests,
                    "insufficient_evidence": (
                        visual is None
                        or not (visual.get("observations") if isinstance(visual, dict) else [])
                        or all(item.get("insufficient", True) for item in visual.get("observations", []))
                    ),
                    "diagnostic_claims_allowed": bool(diagnostic_allowed),
                }
            except Exception as e:
                print(f"[l5] visual evidence failed: {e}", flush=True)
                l5_analysis = {
                    "mode": "observation_only_no_diagnosis",
                    "visual_evidence": None,
                    "competing_explanations": [],
                    "missing_views": [],
                    "follow_up_tests": [],
                    "insufficient_evidence": True,
                    "diagnostic_claims_allowed": False,
                    "error": "visual_evidence_unavailable",
                }

        # L5 visual differential is the farmer-facing provisional answer.
        # Retrieval scores are never presented as diagnostic confidence.
        predictions = []
        if crop_identity_conflict:
            predictions = [{"label": "Crop identity mismatch — retake or confirm crop", "confidence": 0.0}]
        elif l5_analysis and l5_analysis.get("differential"):
            card_by_id = {c["card_id"]: c for c in candidates}
            for d in sorted(l5_analysis["differential"], key=lambda x: x.get("match_score", 0), reverse=True):
                card = card_by_id.get(d["card_id"], {})
                predictions.append({
                    "label": card.get("common_name", d["card_id"]),
                    "confidence": float(d.get("match_score", 0)),
                })
        elif candidates:
            predictions = [{
                "label": c.get("common_name", c.get("card_id", "Possible condition")),
                "confidence": 0.0,
            } for c in candidates[:5]]

        if not predictions:
            predictions = [{"label": "Unknown", "confidence": 0}]

        # L3: contextual priors — boost/suppress by region
        try:
            eff_region = lookup_region_code(user_id, region_code)
            l3_mult = fetch_prior_multipliers(eff_region, effective_crop) if eff_region and diagnostic_allowed else {}
            if l3_mult:
                predictions = apply_l3_priors(predictions, effective_crop, l3_mult)
                print(f"[l3] applied {len(l3_mult)} priors for {eff_region}", flush=True)
        except Exception as e:
            print(f"[l3] failed: {e}", flush=True)

        # Recommendations from L5 reasoning (falls back to L4 card info)
        recommendations = None
        if crop_identity_conflict:
            recommendations = "The detected plant identity conflicts with the selected crop. Confirm that this is maize and upload a clear image again."
        elif l5_analysis and l5_analysis.get("reasoning"):
            recommendations = l5_analysis["reasoning"] + (
                "\\n\\nProvisional AI assessment: the knowledge cards used have not completed expert evidence review. Treat this as decision support, not a laboratory-confirmed diagnosis."
                if not diagnostic_allowed else ""
            )
        elif not diagnostic_allowed:
            recommendations = "GAIA could not produce a reliable visual differential from this image. Upload a close-up of the affected leaf, including both upper and lower surfaces. The knowledge records are still awaiting expert review."
        elif candidates:
            top_card = candidates[0]
            parts = []
            if top_card.get("common_name"):
                parts.append(f"**{top_card['common_name']}**")
            if top_card.get("causal_agent"):
                parts.append(f"Caused by: {top_card['causal_agent']}")
            if top_card.get("category"):
                parts.append(f"Category: {top_card['category']}")
            recommendations = "\n\n".join(parts) if parts else None

    except Exception as e:
        # Refund on unexpected error — don't charge for failures
        try:
            deduct_scan(user_id, cost=-1)
        except Exception:
            pass
        raise HTTPException(500, "Diagnosis failed: " + str(e))

    elapsed = int((time.time() - start) * 1000)

    # Assemble response
    try:
        prediction_items = [PredictionItem(**p) for p in predictions]
        response_kwargs = {
            "predictions": prediction_items,
            "top": prediction_items[0],
            "model": f"L4+L5·{effective_crop}" if diagnostic_allowed else f"L4-triage·{effective_crop}",
            "processingMs": elapsed,
            "scansRemaining": remaining,
            "recommendations": recommendations,
            "l4_candidate_pack": l4_pack,
            "diagnostic_status": (
                "crop_identity_conflict" if crop_identity_conflict else
                "diagnostic_allowed" if diagnostic_allowed else
                "provisional_ai_analysis" if l5_analysis and l5_analysis.get("differential") else
                "provisional_triage"
            ),
            "diagnostic_message": (
                "Crop identity conflict: confirm the crop before relying on this result." if crop_identity_conflict else
                None if diagnostic_allowed else
                "Provisional AI assessment is enabled. Knowledge cards have not completed expert review; use the result as decision support and confirm uncertain cases with an agronomist or lab."
            ),
            "diagnostic_release_gate": diagnostic_gate,
            "capture_quality": capture_quality,
            "recommended_capture_views": (
                ["ear_husk_intact", "ear_husk_opened", "ear_kernel_closeup", "ear_base", "ear_tip"]
                if (view_tag or "").startswith("ear_") else
                ["tassel_full", "tassel_closeup", "ear_husk_opened"]
                if (view_tag or "").startswith("tassel_") else
                ["lower_stalk_external", "stalk_split", "root_crown"]
                if (view_tag or "") in ("stalk_split", "lower_stalk_external") else
                ["root_crown", "root_washed", "whole_plant"]
                if (view_tag or "").startswith("root_") else
                ["upper_blade", "underside_shade", "whole_plant"]
            ),
            "model_provenance": model_provenance("gaia-composite", f"L4+L5:{effective_crop}", "GAIA_MODEL_ARTIFACT_SHA256_GAIA_COMPOSITE", "GAIA_MODEL_CONFIG_VERSION_GAIA_COMPOSITE"),
        }
        try:
            return DiagnosisResponse(
                **response_kwargs,
                species_anchor=species_anchor,
                l5_analysis=l5_analysis,
            )
        except TypeError:
            # Schema doesn't have l5_analysis/species_anchor
            return DiagnosisResponse(**response_kwargs)
    except Exception as e:
        raise HTTPException(500, f"Response error: {e}")


# ============================================================
# WEED IDENTIFICATION + ACTION PLAN + REGIONAL PRESSURE
# ============================================================

@app.post("/identify-weed")
async def identify_weed(
    image: UploadFile = File(...),
    crop_key: str = Form(...),
    view_tag: Optional[str] = Form("upper_blade"),
    region_code: Optional[str] = Form(None),
    authorization: str = Header(None),
):
    """L1 quality gate + L2 Pl@ntNet species ID + weed KB match + volunteer check."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Bearer token")
    token = authorization.split(" ", 1)[1]
    try:
        user = verify_supabase_token(token)
    except Exception as e:
        raise HTTPException(401, "Invalid token: " + str(e))
    user_id = user["sub"]

    # L1: quality gate
    contents = await image.read()
    if len(contents) > 15 * 1024 * 1024:
        raise HTTPException(413, "Image too large")
    try:
        img = Image.open(io.BytesIO(contents)).convert("RGB")
    except Exception:
        raise HTTPException(400, "Invalid image")

    quality = compute_quality(img)
    if not quality["ok"]:
        return {
            "ok": False,
            "stage": "L1_quality_failed",
            "quality": quality,
            "reason": quality["reason"],
            "message": "Photo did not pass quality check. Retake in daylight.",
        }

    # Deduct scan on L1 pass (block bad photos from consuming credits)
    try:
        remaining = deduct_scan(user_id, cost=1)
    except Exception as e:
        raise HTTPException(402, "Insufficient scans: " + str(e))

    # L2: Pl@ntNet species anchor
    species_anchor = None
    is_weed = None
    is_volunteer = False
    volunteer_of = None
    weed_match = None
    confidence = 0.0
    message = "Species not recognized — retake photo closer to the leaf"

    if os.environ.get("PLANTNET_API_KEY"):
        organ_map = {"upper_blade": "leaf", "underside_shade": "leaf",
                     "stalk_split": "stem", "root_washed": "root"}
        organ = organ_map.get(view_tag or "upper_blade", "leaf")
        pn = plantnet_identify(contents, organ=organ)
        if pn and pn.get("results"):
            top = pn["results"][0]
            sci = (top.get("species", {}).get("scientificNameWithoutAuthor") or "").strip()
            species_anchor = {
                "scientific_name": sci,
                "common_names": top.get("species", {}).get("commonNames", [])[:3],
                "score": top.get("score"),
            }
            confidence = float(top.get("score") or 0)

            if sci:
                resolved = http_requests.post(
                    SUPABASE_URL + "/rest/v1/rpc/gaia_resolve_taxon",
                    headers=HEADERS,
                    json={"p_domain": "weed", "p_name": sci,
                          "p_language_code": None, "p_country_code": None},
                    timeout=4,
                )
                if resolved.status_code == 200 and resolved.json():
                    identity = resolved.json()[0]
                    r = http_requests.get(
                        f"{SUPABASE_URL}/rest/v1/kb_weeds",
                        headers=HEADERS,
                        params={"weed_key": "eq." + identity["canonical_key"], "select": "*", "limit": 1},
                        timeout=5,
                    )
                    if r.status_code == 200 and r.json():
                        weed_match = r.json()[0]
                        is_weed = True
                        message = "Weed identified: " + weed_match["common_name"]
                # Never infer a weed from genus-only similarity. Unmatched species
                # remain unclassified until a reviewed taxon mapping exists.

            # Volunteer check — is the "weed" actually a crop seedling?
            if not is_weed:
                r2 = http_requests.get(
                    f"{SUPABASE_URL}/rest/v1/kb_crops",
                    headers=HEADERS,
                    params={"crop_key": "eq." + crop_key, "select": "scientific_name,common_name"},
                    timeout=5,
                )
                if r2.status_code == 200 and r2.json():
                    crop_sci = (r2.json()[0].get("scientific_name") or "").lower()
                    if sci and crop_sci and sci.lower().startswith(crop_sci.split(" ")[0]):
                        is_volunteer = True
                        is_weed = False
                        volunteer_of = crop_key
                        message = "This is a " + crop_key + " volunteer — not a weed. Use Crops tab for disease diagnosis."
    else:
        message = "Plant ID not configured — species check unavailable"

    return {
        "ok": True,
        "remaining_scans": remaining,
        "quality": quality,
        "species_anchor": species_anchor,
        "is_weed": is_weed,
        "is_volunteer": is_volunteer,
        "volunteer_of_crop": volunteer_of,
        "weed": weed_match,
        "confidence": round(confidence, 3),
        "message": message,
    }


@app.post("/weed-action-plan")
async def weed_action_plan(
    payload: dict = Body(...),
    authorization: str = Header(None),
):
    """L3+L4 — herbicide recommendation with resistance warnings + seedbank strategy."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Bearer token")
    token = authorization.split(" ", 1)[1]
    try:
        verify_supabase_token(token)
    except Exception as e:
        raise HTTPException(401, "Invalid token: " + str(e))

    weed_key = payload.get("weed_key")
    crop_key = payload.get("crop_key")
    growth_stage = payload.get("growth_stage", "4leaf")
    region_code = payload.get("region_code")
    plot_hectares = float(payload.get("plot_hectares", 0.4))
    density = payload.get("density_plants_m2")

    if not weed_key or not crop_key:
        raise HTTPException(400, "weed_key and crop_key required")

    # Fetch weed
    weed = None
    r = http_requests.get(
        f"{SUPABASE_URL}/rest/v1/kb_weeds",
        headers=HEADERS,
        params={"weed_key": "eq." + weed_key, "select": "*"},
        timeout=5,
    )
    if r.status_code == 200 and r.json():
        weed = r.json()[0]

    # Fetch crop×weed relevance (threshold)
    relevance = None
    r = http_requests.get(
        f"{SUPABASE_URL}/rest/v1/kb_weed_crop_relevance",
        headers=HEADERS,
        params={"weed_key": "eq." + weed_key, "crop_key": "eq." + crop_key, "select": "*"},
        timeout=5,
    )
    if r.status_code == 200 and r.json():
        relevance = r.json()[0]

    # Fetch all herbicides (table is small — filter in Python)
    r = http_requests.get(
        f"{SUPABASE_URL}/rest/v1/kb_herbicides",
        headers=HEADERS,
        params={"select": "*"},
        timeout=5,
    )
    all_herbs = r.json() if r.status_code == 200 else []

    # Parse stage numeric from "4leaf" or "4"
    stage_num = 4
    if isinstance(growth_stage, str):
        m = re.search(r"(\d+)", growth_stage)
        if m:
            stage_num = int(m.group(1))
    elif isinstance(growth_stage, int):
        stage_num = growth_stage

    # Filter: crop-approved AND weed-targeted AND stage-appropriate
    matching = []
    for h in all_herbs:
        crop_ok = (not h.get("crop_approval")) or (crop_key in h.get("crop_approval", []))
        weed_ok = ("*" in h.get("weed_targets", [])) or (weed_key in h.get("weed_targets", []))
        stage_ok = (h.get("stage_min") or 0) <= stage_num <= (h.get("stage_max") or 99)
        if crop_ok and weed_ok and stage_ok:
            matching.append(h)

    # Prefer targeted (in weed_targets) over wildcard '*', cheaper first
    matching.sort(key=lambda h: (weed_key not in h.get("weed_targets", []),
                                 h.get("cost_ngn_per_ha") or 99999))

    # Resistance records for this weed
    resistance = []
    r = http_requests.get(
        f"{SUPABASE_URL}/rest/v1/kb_herbicide_resistance",
        headers=HEADERS,
        params={"weed_key": "eq." + weed_key, "select": "*"},
        timeout=5,
    )
    if r.status_code == 200:
        resistance = r.json()

    # Build recommended list with per-plot cost + region resistance flags
    recommended = []
    for h in matching[:6]:
        moa = h.get("moa_group")
        in_region = any(
            (x.get("moa_group") == moa and x.get("region_code") == region_code
             and x.get("severity") in ("confirmed", "widespread"))
            for x in resistance
        ) if region_code else False
        cost_plot = (h.get("cost_ngn_per_ha") or 0) * plot_hectares
        rate_plot = (h.get("rate_per_ha") or 0) * plot_hectares
        recommended.append({
            "herbicide_key": h["herbicide_key"],
            "active_ingredient": h["active_ingredient"],
            "brand_names": h.get("brand_names", []),
            "moa_group": moa,
            "moa_name": h.get("moa_name"),
            "rate_per_ha": h.get("rate_per_ha"),
            "rate_unit": h.get("rate_unit"),
            "rate_for_plot": round(rate_plot, 3),
            "cost_plot_ngn": round(cost_plot),
            "pre_harvest_interval_days": h.get("pre_harvest_interval_days"),
            "rotation_restriction": h.get("rotation_restriction"),
            "resistance_warning": bool(h.get("resistance_warning") or in_region),
            "resistance_in_region": in_region,
            "notes": h.get("notes"),
        })

    # Region-specific resistance warnings
    resistance_warnings = []
    for x in resistance:
        if region_code and x.get("region_code") == region_code and x.get("severity") in ("confirmed", "widespread"):
            resistance_warnings.append({
                "moa_group": x["moa_group"],
                "region_code": x["region_code"],
                "confirmed_year": x.get("confirmed_year"),
                "severity": x["severity"],
                "message": "Resistance to MOA group " + str(x["moa_group"]) + " confirmed in " + str(x["region_code"]) + " (" + str(x.get("confirmed_year")) + "). Avoid this class.",
            })

    # Action window — days remaining before weed outgrows vulnerability stage
    vuln_stages = (weed or {}).get("growth_stage_vuln", []) or []
    stage_nums = []
    for s in vuln_stages:
        m = re.search(r"(\d+)", str(s))
        if m:
            stage_nums.append(int(m.group(1)))
    max_vuln = max(stage_nums) if stage_nums else 99

    if stage_num > max_vuln:
        action_window_days = 0
        action_status = "too_late"
        action_note = "Weed past optimal stage (" + str(max_vuln) + "-leaf). Consider hand-pulling or next-season planning."
    else:
        stages_left = max_vuln - stage_num
        action_window_days = max(1, stages_left * 7)
        action_status = "urgent" if action_window_days <= 7 else "ok"
        action_note = str(action_window_days) + " days until herbicide window closes"

    # Economic threshold decision
    threshold_info = None
    if relevance:
        threshold_info = {
            "threshold_plants_m2": relevance.get("economic_threshold"),
            "yield_loss_per_plant_pct": relevance.get("yield_loss_per_plant_pct"),
        }
        if density is not None and relevance.get("economic_threshold"):
            thresh = float(relevance["economic_threshold"])
            if density >= thresh:
                threshold_info["action_decision"] = "TREAT NOW — above threshold"
            elif density >= thresh * 0.5:
                threshold_info["action_decision"] = "MONITOR — approaching threshold"
            else:
                threshold_info["action_decision"] = "BELOW THRESHOLD — monitor"

    # Non-chemical alternatives
    if weed and weed.get("habit") == "parasitic":
        alternatives = [
            {"method": "Hand-pulling", "detail": "Pull before flowering. Works for small infestations.", "cost": "Free"},
            {"method": "Crop rotation", "detail": "Rotate to non-host crop (legume) — reduces seedbank.", "cost": "Long-term savings"},
            {"method": "Organic matter", "detail": "Apply compost — parasitic weeds prefer low-fertility soils.", "cost": "Moderate"},
        ]
    else:
        alternatives = [
            {"method": "Hand-weeding", "detail": "Effective at 2-4 leaf stage before weeds compete.", "cost": "Free / labor"},
            {"method": "Mulching", "detail": "Suppresses seed germination — best pre-emergence.", "cost": "Low"},
            {"method": "Crop rotation", "detail": "Breaks weed cycle — rotate with non-host crop.", "cost": "Long-term savings"},
        ]

    # Next-season plan (seedbank strategy)
    next_season = None
    if weed and weed.get("habit") == "parasitic":
        next_season = {
            "title": "Pre-emergence strategy for " + weed["common_name"],
            "steps": [
                "Apply S-metolachlor 1.5 L/ha at planting — controls germinating seeds",
                "Add 2-4 t/ha organic matter before planting — reduces seedbank",
                "Rotate to soybean or cowpea one season — parasite cannot complete cycle",
                "Seedbank reduction after 2 seasons: ~65%",
            ],
        }
    elif recommended:
        top = recommended[0]
        next_season = {
            "title": "Pre-emergence plan for next season",
            "steps": [
                "Apply " + top["active_ingredient"] + " BEFORE weeds emerge",
                "Rotate MOA group (currently " + str(top["moa_group"]) + ") to avoid resistance",
                "Rotation restriction: " + (top.get("rotation_restriction") or "none"),
            ],
        }

    return {
        "ok": True,
        "weed": weed,
        "crop_key": crop_key,
        "growth_stage": growth_stage,
        "region_code": region_code,
        "action_status": action_status,
        "action_window_days": action_window_days,
        "action_note": action_note,
        "recommended": recommended[:3],
        "alternatives": alternatives,
        "resistance_warnings": resistance_warnings,
        "threshold_info": threshold_info,
        "next_season": next_season,
    }


@app.get("/weed-pressure")
async def weed_pressure(
    region_code: str = Query(...),
    crop_key: str = Query(...),
    authorization: str = Header(None),
):
    """L3 — top weeds for this region and crop (filtered to current month)."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Bearer token")
    token = authorization.split(" ", 1)[1]
    try:
        verify_supabase_token(token)
    except Exception as e:
        raise HTTPException(401, "Invalid token: " + str(e))

    r = http_requests.get(
        f"{SUPABASE_URL}/rest/v1/region_weed_priors",
        headers=HEADERS,
        params={"region_code": "eq." + region_code, "crop_key": "eq." + crop_key, "select": "*"},
        timeout=5,
    )
    priors = r.json() if r.status_code == 200 else []

    current_month = datetime.utcnow().month
    active = [p for p in priors if not p.get("months") or current_month in p["months"]]
    active.sort(key=lambda x: x.get("weight", 1.0), reverse=True)

    enriched = []
    for p in active[:10]:
        wk = p["weed_key"]
        r2 = http_requests.get(
            f"{SUPABASE_URL}/rest/v1/kb_weeds",
            headers=HEADERS,
            params={"weed_key": "eq." + wk, "select": "common_name,scientific_name,habit,resistance_risk"},
            timeout=5,
        )
        info = r2.json()[0] if r2.status_code == 200 and r2.json() else {}
        enriched.append({
            **p,
            "common_name": info.get("common_name"),
            "scientific_name": info.get("scientific_name"),
            "habit": info.get("habit"),
            "resistance_risk": info.get("resistance_risk"),
        })

    return {
        "ok": True,
        "region_code": region_code,
        "crop_key": crop_key,
        "current_month": current_month,
        "total_active": len(active),
        "top_weeds": enriched,
    }

@app.exception_handler(HTTPException)
async def http_exc(request, exc):
    return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})
