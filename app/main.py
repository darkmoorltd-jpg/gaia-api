import os
import time
from contextlib import asynccontextmanager
from fastapi import FastAPI, File, UploadFile, Form, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from PIL import Image, ImageFilter
import io
import numpy as np
import requests as http_requests
from typing import Optional
from datetime import datetime

from app.services.auth import verify_supabase_token
from app.services.recommendations import get_recommendations
from app.services.model_registry import ModelRegistry
from app.services.scan_service import deduct_scan
from app.services.l4_graphrag import build_l4_candidate_pack
from app.schemas.diagnosis import DiagnosisResponse
from app.routers.voice import router as voice_router
from app.routers.farming_calendar import router as farming_calendar_router
from app.routers.chat import router as chat_router
from app.routers.rag import router as rag_router
from app.routers.tts import router as tts_router
from app.routers.agent import router as agent_router
from app.routers.identity import router as identity_router
from app.routers.eudr import router as eudr_router
from app.routers.logistics import router as logistics_router
from app.routers.clinical import router as clinical_router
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
from app.routers.knowledge import router as knowledge_router
from app.routers.nin import router as nin_router

registry = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global registry
    print("GAIA API starting...", flush=True)
    try:
        registry = ModelRegistry()
        print("Registry ready", flush=True)
    except Exception as e:
        print("Registry failed:", e, flush=True)
        registry = None
    yield
    print("GAIA API shutting down", flush=True)


app = FastAPI(title="GAIA Model API", version="1.0.0", lifespan=lifespan)

app.include_router(identity_router)
app.include_router(agent_router)
app.include_router(voice_router)
app.include_router(nin_router)
app.include_router(farming_calendar_router)
app.include_router(chat_router)
app.include_router(rag_router)
app.include_router(tts_router)
app.include_router(eudr_router)
app.include_router(logistics_router)
app.include_router(clinical_router)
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
app.include_router(knowledge_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# L1 QUALITY GATE — Laplacian variance + exposure
# ============================================================
def compute_quality(img: Image.Image) -> dict:
    work = img.copy()
    work.thumbnail((512, 512))
    gray = work.convert("L")
    arr = np.array(gray, dtype=np.float32)
    edges = gray.filter(ImageFilter.FIND_EDGES)
    edge_arr = np.array(edges, dtype=np.float32)
    sharpness = float(edge_arr.var())
    mean = float(arr.mean())
    std = float(arr.std())
    w, h = img.size
    too_small = min(w, h) < 200
    issues = []
    if sharpness < 30: issues.append("Image is too blurry")
    elif sharpness < 60: issues.append("Image may be slightly soft")
    if mean < 25: issues.append("Image is too dark")
    elif mean > 235: issues.append("Image is overexposed")
    if too_small: issues.append(f"Image resolution too low ({w}x{h})")
    return {
        "ok": len(issues) == 0,
        "sharpness": round(sharpness, 1),
        "exposure_mean": round(mean, 1),
        "exposure_std": round(std, 1),
        "width": w, "height": h,
        "issues": issues,
        "reason": issues[0] if issues else None,
    }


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


def apply_l3_priors(preds, crop_hint: Optional[str], multipliers: dict) -> list:
    adjusted = []
    crop_key = (crop_hint or "").lower()
    for p in preds:
        label = p.label if hasattr(p, "label") else p["label"]
        raw_conf = float(p.confidence if hasattr(p, "confidence") else p["confidence"])
        mult = multipliers.get(crop_key + ":" + label.lower(), 1.0)
        adjusted.append({
            "label": label,
            "confidence": round(min(raw_conf * mult, 99.9), 2),
            "raw_confidence": round(raw_conf, 2),
            "prior_boost": round(mult, 2),
        })
    total = sum(p["confidence"] for p in adjusted)
    if total > 0:
        for p in adjusted:
            p["confidence"] = round(p["confidence"] / total * 100, 2)
    adjusted.sort(key=lambda x: x["confidence"], reverse=True)
    return adjusted



@app.get("/health")
async def health():
    return {
        "ok": True,
        "version": "1.0.0",
        "models_loaded": list(registry.loaded_keys()) if registry else [],
        "env": {
            "SUPABASE_URL": bool(os.environ.get("SUPABASE_URL", "https://pxvtvuwlpzwlkdoxjrep.supabase.co")),
            "SUPABASE_SERVICE_KEY": bool(os.environ.get("SUPABASE_SERVICE_KEY")),
            "GROQ_API_KEY": bool(os.environ.get("GROQ_API_KEY")),
            "SUPABASE_JWT_SECRET": bool(os.environ.get("SUPABASE_JWT_SECRET")),
        },
    }


@app.get("/models")
async def list_models():
    if not registry:
        raise HTTPException(503, "Registry not ready")
    return {"models": registry.list_models()}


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
    """
    VISION-FIRST DIAGNOSIS — L4 RAG + L5 DeepSeek Vision.
    No local PyTorch/ONNX models. All inference happens in DeepSeek.
    """
    # ---- 1. Auth ----
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Bearer token")
    token = authorization.split(" ", 1)[1]
    try:
        user = verify_supabase_token(token)
    except Exception as e:
        raise HTTPException(401, "Invalid token: " + str(e))
    user_id = user["sub"]

    # ---- 2. Load image ----
    contents = await image.read()
    if len(contents) > 15 * 1024 * 1024:
        raise HTTPException(413, "Image too large")
    try:
        img = Image.open(io.BytesIO(contents)).convert("RGB")
    except Exception:
        raise HTTPException(400, "Invalid image")

    # ---- 3. Server-side L1 quality gate (defense in depth) ----
    qc = compute_quality(img)
    if not qc["ok"]:
        raise HTTPException(422, qc.get("reason") or "Image quality too low")

    # ---- 4. Deduct scan (atomic — must succeed before expensive calls) ----
    try:
        remaining = deduct_scan(user_id, cost=1)
    except Exception as e:
        raise HTTPException(402, "Insufficient scans: " + str(e))

    # helper to refund on any downstream failure
    def _refund():
        try:
            deduct_scan(user_id, cost=-1)
        except Exception:
            pass

    # ---- 5. Determine crop key ----
    effective_crop = (crop_hint or model or "").lower().strip()
    if not effective_crop:
        _refund()
        raise HTTPException(400, "crop_hint or model required")

    # ---- 6. L4: RAG candidate retrieval ----
    try:
        from app.services.l4_graphrag import fetch_l4_candidates, candidates_for_l5
        candidates = fetch_l4_candidates(
            crop_key=effective_crop,
            growth_stage=growth_stage,
            view_tag=view_tag,
            region_code=region_code,
            max_candidates=8,
        )
    except Exception as e:
        _refund()
        raise HTTPException(500, "L4 retrieval failed: " + str(e))

    if not candidates:
        _refund()
        raise HTTPException(
            503,
            "No knowledge base cards for crop '" + effective_crop +
            "'. Seed kb_cards for this crop before diagnosing."
        )

    # ---- 7. L5: DeepSeek Vision differential ----
    try:
        from app.services.deepseek_vision import run_l5_differential
        l5_candidates = candidates_for_l5(candidates)
        l5_analysis = run_l5_differential(
            image_bytes=contents,
            crop_key=effective_crop,
            growth_stage=growth_stage,
            view_tag=view_tag,
            region_code=region_code,
            candidates=l5_candidates,
        )
    except Exception as e:
        _refund()
        raise HTTPException(500, "L5 vision failed: " + str(e))

    if not l5_analysis:
        _refund()
        raise HTTPException(
            503,
            "Vision service unavailable. Configure DEEPSEEK_API_KEY on the API, or retry."
        )

    # ---- 8. Convert DeepSeek differential to predictions[] ----
    card_map = {c.get("card_id"): c for c in candidates}
    differential = l5_analysis.get("differential") or []

    predictions = []
    for d in differential:
        card_id = d.get("card_id")
        card = card_map.get(card_id, {})
        label = card.get("common_name") or card_id or "Unknown"
        score = float(d.get("match_score", 0))
        predictions.append({
            "label": label,
            "confidence": round(score, 2),
        })

    predictions.sort(key=lambda p: p["confidence"], reverse=True)

    if not predictions:
        _refund()
        raise HTTPException(503, "DeepSeek returned no candidates")

    # ---- 9. L3: contextual priors (region + season + alerts) ----
    effective_region = None
    try:
        effective_region = lookup_region_code(user_id, region_code)
        if effective_region:
            multipliers = fetch_prior_multipliers(effective_region, effective_crop)
            if multipliers:
                for p in predictions:
                    key = effective_crop + ":" + p["label"].lower()
                    mult = multipliers.get(key, 1.0)
                    p["confidence"] = round(min(p["confidence"] * mult, 99.9), 2)
                total = sum(p["confidence"] for p in predictions)
                if total > 0:
                    for p in predictions:
                        p["confidence"] = round(p["confidence"] / total * 100, 2)
                predictions.sort(key=lambda p: p["confidence"], reverse=True)
    except Exception as e:
        print(f"[l3] priors failed (non-fatal): {e}", flush=True)

    # ---- 10. L2: Pl@ntNet species anchor (optional) ----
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
        except Exception as e:
            print(f"[plantnet] anchor failed (non-fatal): {e}", flush=True)

    # ---- 11. Recommendations from DeepSeek reasoning ----
    recommendations = l5_analysis.get("reasoning") or ""

    # ---- 12. Return (with pydantic fallback) ----
    top_pred = predictions[0]
    try:
        return DiagnosisResponse(
            predictions=predictions,
            top=top_pred,
            model="l4+l5:" + effective_crop,
            processingMs=int(l5_analysis.get("elapsed_ms", 0)),
            scansRemaining=remaining,
            recommendations=recommendations,
            species_anchor=species_anchor,
            l5_analysis=l5_analysis,
        )
    except Exception as e:
        # Fallback if schema lacks some fields
        print(f"[diagnose] pydantic fallback: {e}", flush=True)
        minimal = [{"label": p["label"], "confidence": p["confidence"]} for p in predictions]
        return DiagnosisResponse(
            predictions=minimal,
            top=minimal[0],
            model="l4+l5:" + effective_crop,
            processingMs=int(l5_analysis.get("elapsed_ms", 0)),
            scansRemaining=remaining,
            recommendations=recommendations,
        )



@app.post("/quality-check")
async def quality_check(
    image: UploadFile = File(...),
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
    return compute_quality(img)




# ============================================================
# L2 GATE — /identify-crop
# Runs BEFORE /diagnose. Returns crop_key if confident.
# ============================================================
@app.post("/identify-crop")
async def identify_crop(
    image: UploadFile = File(...),
    organ: str = Form("auto"),
    authorization: str = Header(None),
):
    """
    L2 GATE — called BEFORE /diagnose.
    Checks: is this a plant? Is it a supported crop? Which crop?
    Returns crop_key if confident, suggestions if ambiguous.
    """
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

    api_key = os.environ.get("PLANTNET_API_KEY")
    if not api_key:
        raise HTTPException(503, "PLANTNET_API_KEY not configured")

    # Call Pl@ntNet
    pn = plantnet_identify(contents, organ=organ)

    if pn is None:
        return {
            "ok": False,
            "is_plant": False,
            "reason": "identify_service_failed",
            "message": "Could not reach species ID service. Try again or select crop manually.",
        }

    results = pn.get("results") or []
    if not results:
        return {
            "ok": False,
            "is_plant": False,
            "reason": "not_a_plant",
            "message": "No plant detected. Point the camera at a leaf or stem.",
        }

    # Match each Pl@ntNet result against kb_crops
    suggestions = []
    for r in results[:5]:
        species = r.get("species", {})
        sci = species.get("scientificNameWithoutAuthor", "") or ""
        gbif_id = (species.get("gbif") or {}).get("id")
        common = species.get("commonNames") or []
        score = float(r.get("score") or 0)

        crop = None
        try:
            # GBIF taxon ID match (most reliable)
            if gbif_id:
                resp = http_requests.get(
                    SUPABASE_URL + "/rest/v1/kb_crops",
                    headers=HEADERS,
                    params={"gbif_taxon_id": "eq." + str(gbif_id), "select": "*", "limit": 1},
                    timeout=3,
                )
                if resp.status_code == 200 and resp.json():
                    crop = resp.json()[0]

            # Fallback: scientific name first-word match
            if not crop and sci:
                genus = sci.split(" ")[0]
                resp = http_requests.get(
                    SUPABASE_URL + "/rest/v1/kb_crops",
                    headers=HEADERS,
                    params={"scientific_name": "ilike." + genus + "%", "select": "*", "limit": 1},
                    timeout=3,
                )
                if resp.status_code == 200 and resp.json():
                    crop = resp.json()[0]
        except Exception as e:
            print(f"[identify-crop] kb lookup failed: {e}", flush=True)

        suggestions.append({
            "crop_key": crop["crop_key"] if crop else None,
            "scientific_name": sci,
            "common_names": common[:3],
            "score": round(score, 3),
            "supported": crop is not None,
        })

    top_supported = next((s for s in suggestions if s["supported"]), None)

    if top_supported and top_supported["score"] >= 0.65:
        return {
            "ok": True,
            "is_plant": True,
            "confidence_level": "high",
            "detected_crop_key": top_supported["crop_key"],
            "detected_crop_scientific": top_supported["scientific_name"],
            "detected_crop_score": top_supported["score"],
            "suggestions": suggestions,
        }
    elif top_supported:
        return {
            "ok": True,
            "is_plant": True,
            "confidence_level": "medium",
            "detected_crop_key": top_supported["crop_key"],
            "detected_crop_scientific": top_supported["scientific_name"],
            "detected_crop_score": top_supported["score"],
            "message": "Possible match — please confirm",
            "suggestions": suggestions,
        }
    else:
        # Plant detected but not in our kb_crops catalog
        top_name = suggestions[0]["scientific_name"] if suggestions else "unknown plant"
        return {
            "ok": True,
            "is_plant": True,
            "confidence_level": "low",
            "detected_crop_key": None,
            "message": "Looks like " + top_name + " — not in our supported crop list. Pick a crop manually.",
            "suggestions": suggestions,
        }


@app.exception_handler(HTTPException)
async def http_exc(request, exc):
    return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})