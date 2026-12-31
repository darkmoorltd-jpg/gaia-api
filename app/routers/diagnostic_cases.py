"""Persistent, owner-scoped multi-image diagnostic case engine.

All binary evidence stays in a private Supabase Storage bucket. The API derives
ownership from a verified Supabase JWT; clients cannot submit owner_user_id.
"""
from __future__ import annotations

import hashlib
import os
from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID, uuid4
from urllib.parse import quote

import requests
from fastapi import APIRouter, Body, File, Form, Header, HTTPException, UploadFile
from pydantic import BaseModel, Field
from PIL import Image

from app.services.auth import verify_supabase_token
from app.services.capture_quality import compute_quality
from app.services.l4_graphrag import build_candidate_pack
from app.services.deepseek_vision import run_l5_visual_evidence
from app.services.scan_service import deduct_scan
from app.services.diagnostic_differentials import build_structured_differentials, crop_discovery_leads_for_view
from app.services.cassava_diagnostics import CASSAVA_VIEW_ORGAN, CASSAVA_REQUIRED_VIEWS
from app.services.potato_diagnostics import POTATO_VIEW_ORGAN, POTATO_REQUIRED_VIEWS
from app.services.sweetpotato_diagnostics import SWEETPOTATO_VIEW_ORGAN, SWEETPOTATO_REQUIRED_VIEWS
from app.services.soybean_diagnostics import SOYBEAN_VIEW_ORGAN, SOYBEAN_REQUIRED_VIEWS
from app.services.groundnut_diagnostics import GROUNDNUT_VIEW_ORGAN, GROUNDNUT_REQUIRED_VIEWS
from app.services.yam_diagnostics import YAM_SPECIES, YAM_VIEW_ORGAN, YAM_REQUIRED_VIEWS
from app.services.yam_taxonomy import resolve_yam_declaration
from app.services.tomato_diagnostics import TOMATO_VIEW_ORGAN, TOMATO_REQUIRED_VIEWS
from app.services.pepper_diagnostics import PEPPER_VIEW_ORGAN, PEPPER_REQUIRED_VIEWS
from app.services.eggplant_diagnostics import EGGPLANT_VIEW_ORGAN, EGGPLANT_REQUIRED_VIEWS
from app.services.cocoa_diagnostics import CROP_VIEW_ORGAN as COCOA_VIEW_ORGAN, CROP_REQUIRED_VIEWS as COCOA_REQUIRED_VIEWS
from app.services.millet_diagnostics import CROP_VIEW_ORGAN as MILLET_VIEW_ORGAN, CROP_REQUIRED_VIEWS as MILLET_REQUIRED_VIEWS
from app.services.sorghum_diagnostics import CROP_VIEW_ORGAN as SORGHUM_VIEW_ORGAN, CROP_REQUIRED_VIEWS as SORGHUM_REQUIRED_VIEWS

router = APIRouter(prefix="/diagnostic-cases", tags=["diagnostic-cases"])
BUCKET = "gaia-diagnostic-evidence"
MAX_IMAGE_BYTES = 15 * 1024 * 1024
MAX_IMAGES_PER_CASE = 8
ANALYSIS_VERSION = "mz19.1-crop-scoped-multiview-v1"


class FieldContextPayload(BaseModel):
    field_pattern: Optional[str] = Field(default=None, max_length=2000)
    soil_test: Optional[str] = Field(default=None, max_length=4000)
    tissue_test: Optional[str] = Field(default=None, max_length=4000)
    soil_ph: Optional[str] = Field(default=None, max_length=100)
    weather_history: Optional[str] = Field(default=None, max_length=2000)
    irrigation_or_waterlogging_history: Optional[str] = Field(default=None, max_length=2000)
    fertilizer_history: Optional[str] = Field(default=None, max_length=2000)
    herbicide_or_spray_history: Optional[str] = Field(default=None, max_length=2000)
    management_notes: Optional[str] = Field(default=None, max_length=3000)



def _validate_yam_species(crop_key: str, yam_species: Optional[str]) -> Optional[str]:
    crop = (crop_key or "").strip().lower()
    if crop == "yam":
        if yam_species not in YAM_SPECIES:
            raise HTTPException(422, {"code": "yam_species_required", "message": "Select the declared yam species before creating a yam diagnostic case.", "allowed_species": list(YAM_SPECIES)})
        return yam_species
    if yam_species is not None:
        raise HTTPException(422, "yam_species is only valid for yam cases")
    return None


def _assert_engine_enabled() -> None:
    enabled = os.environ.get("DIAGNOSTIC_CASE_ENGINE_ENABLED", "false").lower() == "true"
    project_ref = _base_url().split("://")[-1].split(".", 1)[0]
    allowed_ref = os.environ.get("DIAGNOSTIC_CASE_ENGINE_ALLOWED_PROJECT_REF", "ceyngigjjkdpejvqeuzq")
    if not enabled or project_ref != allowed_ref:
        raise HTTPException(404, "Multi-image diagnostic cases are not enabled in this environment")


VIEW_ORGAN = {
    "ear_husk_intact": "ear", "ear_husk_opened": "ear",
    "ear_kernel_closeup": "ear", "ear_base": "ear", "ear_tip": "ear",
    "tassel_full": "tassel", "tassel_closeup": "tassel",
    "upper_blade": "leaf", "underside_shade": "leaf", "lower_leaf": "leaf", "upper_whorl": "leaf", "whole_plant": "whole_plant",
    "lower_stalk_external": "stalk", "stalk_split": "stalk",
    "root_crown": "root", "root_washed": "root",
}
BASE_REQUIRED_VIEWS = {
    "ear": ["ear_husk_intact", "ear_husk_opened", "ear_kernel_closeup"],
    "tassel": ["tassel_full", "tassel_closeup"],
    "leaf": ["upper_blade", "underside_shade", "lower_leaf", "upper_whorl", "whole_plant"],
    "stalk": ["lower_stalk_external", "stalk_split"],
    "root": ["root_crown", "root_washed"],
    "whole_plant": ["whole_plant", "upper_blade"],
}

RICE_VIEW_ORGAN = {
 "rice_whole_plant":"whole_plant","rice_upper_leaf":"leaf","rice_lower_leaf":"leaf","rice_leaf_upper_surface":"leaf",
 "rice_leaf_underside":"leaf","rice_leaf_transmitted_light":"leaf","rice_lower_sheath_waterline":"sheath",
 "rice_flag_leaf_sheath":"sheath","rice_split_stem":"stem","rice_root_washed":"root",
 "rice_panicle_full":"panicle","rice_panicle_closeup":"panicle","rice_grain_closeup":"grain",
}
RICE_REQUIRED_VIEWS = {
 "whole_plant":["rice_whole_plant","rice_upper_leaf"],"leaf":["rice_upper_leaf","rice_lower_leaf","rice_leaf_upper_surface"],
 "sheath":["rice_lower_sheath_waterline","rice_flag_leaf_sheath"],"stem":["rice_lower_sheath_waterline","rice_split_stem"],
 "root":["rice_whole_plant","rice_root_washed"],"panicle":["rice_panicle_full","rice_panicle_closeup"],
 "grain":["rice_panicle_closeup","rice_grain_closeup"],
}
CROP_VIEW_ORGAN = {"maize":VIEW_ORGAN,"rice":RICE_VIEW_ORGAN,"cassava":CASSAVA_VIEW_ORGAN,"potato":POTATO_VIEW_ORGAN,"sweet_potato":SWEETPOTATO_VIEW_ORGAN,"soybean":SOYBEAN_VIEW_ORGAN,"groundnut":GROUNDNUT_VIEW_ORGAN,"yam":YAM_VIEW_ORGAN,"tomato":TOMATO_VIEW_ORGAN,"pepper":PEPPER_VIEW_ORGAN,"eggplant":EGGPLANT_VIEW_ORGAN,"cocoa":COCOA_VIEW_ORGAN,"millet":MILLET_VIEW_ORGAN,"sorghum":SORGHUM_VIEW_ORGAN}



def _base_url() -> str:
    return os.environ.get("SUPABASE_URL", "https://pxvtvuwlpzwlkdoxjrep.supabase.co").rstrip("/")


def _service_key() -> str:
    value = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
    if not value:
        raise HTTPException(503, "Diagnostic case storage is not configured")
    return value


def _headers(prefer: Optional[str] = None) -> dict:
    h = {
        "apikey": _service_key(),
        "Authorization": "Bearer " + _service_key(),
        "Content-Type": "application/json",
    }
    if prefer:
        h["Prefer"] = prefer
    return h


def _identity(authorization: Optional[str]) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Bearer token required")
    try:
        payload = verify_supabase_token(authorization.split(" ", 1)[1])
        return str(UUID(payload["sub"]))
    except Exception:
        raise HTTPException(401, "Invalid or expired Supabase token")


def _db_get(path: str, params: dict) -> list:
    try:
        r = requests.get(_base_url() + "/rest/v1/" + path, headers=_headers(), params=params, timeout=12)
        r.raise_for_status()
        rows = r.json()
        return rows if isinstance(rows, list) else []
    except requests.RequestException as exc:
        raise HTTPException(503, "Diagnostic case database is unavailable") from exc


def _db_post(path: str, payload: dict) -> dict:
    try:
        r = requests.post(
            _base_url() + "/rest/v1/" + path,
            headers=_headers("return=representation"),
            json=payload,
            timeout=15,
        )
        if r.status_code >= 400:
            raise HTTPException(409 if r.status_code == 409 else 503, "Could not persist diagnostic case record")
        rows = r.json()
        if not isinstance(rows, list) or not rows:
            raise HTTPException(503, "Database did not return the created diagnostic record")
        return rows[0]
    except requests.RequestException as exc:
        raise HTTPException(503, "Diagnostic case database is unavailable") from exc


def _db_patch(path: str, params: dict, payload: dict) -> list:
    try:
        r = requests.patch(
            _base_url() + "/rest/v1/" + path,
            headers=_headers("return=representation"),
            params=params,
            json=payload,
            timeout=15,
        )
        r.raise_for_status()
        rows = r.json()
        return rows if isinstance(rows, list) else []
    except requests.RequestException as exc:
        raise HTTPException(503, "Could not update diagnostic case") from exc


def _owned_case(case_id: str, user_id: str) -> dict:
    try:
        UUID(case_id)
    except ValueError:
        raise HTTPException(404, "Diagnostic case not found")
    rows = _db_get("gaia_diagnostic_cases", {
        "id": "eq." + case_id, "owner_user_id": "eq." + user_id,
        "select": "*", "limit": "1",
    })
    if not rows:
        raise HTTPException(404, "Diagnostic case not found")
    return rows[0]


def _upload_object(path: str, contents: bytes, mime: str) -> None:
    url = _base_url() + "/storage/v1/object/" + quote(BUCKET, safe="") + "/" + quote(path, safe="/")
    try:
        r = requests.post(url, headers={
            "apikey": _service_key(),
            "Authorization": "Bearer " + _service_key(),
            "Content-Type": mime,
            "x-upsert": "false",
        }, data=contents, timeout=30)
        if r.status_code >= 400:
            raise HTTPException(503, "Could not store private diagnostic image")
    except requests.RequestException as exc:
        raise HTTPException(503, "Private diagnostic image storage is unavailable") from exc


def _delete_object(path: str) -> None:
    url = _base_url() + "/storage/v1/object/" + quote(BUCKET, safe="") + "/" + quote(path, safe="/")
    try:
        requests.delete(url, headers=_headers(), timeout=10)
    except requests.RequestException:
        pass


def _download_object(path: str) -> bytes:
    url = _base_url() + "/storage/v1/object/" + quote(BUCKET, safe="") + "/" + quote(path, safe="/")
    try:
        r = requests.get(url, headers={
            "apikey": _service_key(), "Authorization": "Bearer " + _service_key(),
        }, timeout=25)
        r.raise_for_status()
        return r.content
    except requests.RequestException as exc:
        raise HTTPException(503, "Could not retrieve stored diagnostic evidence") from exc


@router.post("", status_code=201)
def create_case(
    crop_key: str = Form(...),
    growth_stage: Optional[str] = Form(None),
    region_code: Optional[str] = Form(None),
    yam_species: Optional[str] = Form(None),
    authorization: Optional[str] = Header(default=None),
):
    _assert_engine_enabled()
    user_id = _identity(authorization)
    crop = crop_key.strip().lower()
    if not crop or len(crop) > 80:
        raise HTTPException(422, "Invalid crop_key")
    # Never let an unregistered crop fall through to the generic maize view map.
    if crop not in CROP_VIEW_ORGAN:
        raise HTTPException(422, {"code": "unsupported_crop", "message": "No crop-scoped diagnostic capture engine is registered for this crop.", "supported_crops": sorted(CROP_VIEW_ORGAN)})
    selected_yam_species = _validate_yam_species(crop, yam_species)
    yam_taxonomy = resolve_yam_declaration(selected_yam_species) if selected_yam_species else None
    if crop == "yam" and not yam_taxonomy:
        raise HTTPException(500, "Yam taxonomy registry could not resolve the declared species")
    row = _db_post("gaia_diagnostic_cases", {
        "owner_user_id": user_id, "crop_key": crop,
        "yam_species": selected_yam_species,
        "yam_taxon_concept_id": yam_taxonomy["concept_id"] if yam_taxonomy else None,
        "growth_stage": growth_stage, "region_code": region_code,
        "status": "open", "analysis_version": ANALYSIS_VERSION,
    })
    return {"case_id": row["id"], "status": row["status"], "crop_key": row["crop_key"], "yam_species": row.get("yam_species"),
            "yam_taxon_concept_id": row.get("yam_taxon_concept_id"),
            "yam_taxonomy": yam_taxonomy, "created_at": row.get("created_at")}


@router.post("/{case_id}/images", status_code=201)
async def add_case_image(
    case_id: str,
    image: UploadFile = File(...),
    view_tag: str = Form(...),
    authorization: Optional[str] = Header(default=None),
):
    _assert_engine_enabled()
    user_id = _identity(authorization)
    case = _owned_case(case_id, user_id)
    if case["status"] in ("analyzing", "completed"):
        raise HTTPException(409, "This case is locked for analysis")
    crop_key = (case.get("crop_key") or "").lower()
    crop_views = CROP_VIEW_ORGAN.get(crop_key)
    if crop_views is None:
        raise HTTPException(422, {"code": "unsupported_crop", "message": "This legacy case has no registered crop-scoped capture engine. Create a new case for a supported crop."})
    if crop_views is not None:
        if view_tag not in crop_views:
            raise HTTPException(422, "Unsupported diagnostic view for this crop")
        organ = crop_views[view_tag]
    else:
        if view_tag not in VIEW_ORGAN:
            raise HTTPException(422, "Unsupported diagnostic view")
        organ = VIEW_ORGAN[view_tag]
    current = _db_get("gaia_diagnostic_case_images", {
        "case_id": "eq." + case_id, "owner_user_id": "eq." + user_id,
        "select": "id,view_tag,sha256_hex", "limit": str(MAX_IMAGES_PER_CASE + 1),
    })
    if len(current) >= MAX_IMAGES_PER_CASE:
        raise HTTPException(422, f"A diagnostic case accepts at most {MAX_IMAGES_PER_CASE} images")
    contents = await image.read()
    if not contents or len(contents) > MAX_IMAGE_BYTES:
        raise HTTPException(413 if contents else 400, "Image must be between 1 byte and 15 MB")
    try:
        source = Image.open(__import__("io").BytesIO(contents))
        source_format = (source.format or "").upper()
        source.verify()
        img = Image.open(__import__("io").BytesIO(contents)).convert("RGB")
    except Exception:
        raise HTTPException(400, "Unsupported or invalid image")
    mime = image.content_type or "image/jpeg"
    expected_format = {"image/jpeg": "JPEG", "image/png": "PNG", "image/webp": "WEBP"}
    if mime not in expected_format:
        raise HTTPException(415, "Only JPEG, PNG and WebP images are accepted")
    if source_format != expected_format[mime]:
        raise HTTPException(415, "Image bytes do not match the declared MIME type")
    fmt_ext = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}[mime]
    quality = compute_quality(img, view_tag)
    if not quality["ok"]:
        raise HTTPException(422, {"stage": "capture_quality_failed", "message": quality.get("reason") or "Retake this image to meet the selected view requirements.", "quality": quality})
    digest = hashlib.sha256(contents).hexdigest()
    if any(x.get("sha256_hex") == digest for x in current):
        raise HTTPException(409, "This exact image is already attached to the diagnostic case")
    image_id = str(uuid4())
    path = f"{user_id}/{case_id}/{image_id}.{fmt_ext}"
    _upload_object(path, contents, mime)
    try:
        row = _db_post("gaia_diagnostic_case_images", {
            "id": image_id, "case_id": case_id, "owner_user_id": user_id,
            "view_tag": view_tag, "organ": organ,
            "bucket_id": BUCKET, "object_path": path, "mime_type": mime,
            "byte_size": len(contents), "sha256_hex": digest,
            "width": img.width, "height": img.height, "quality": quality,
        })
    except Exception:
        _delete_object(path)
        raise
    count = len(current) + 1
    _db_patch("gaia_diagnostic_cases", {"id": "eq." + case_id, "owner_user_id": "eq." + user_id}, {
        "image_count": count, "status": "open", "analysis": None, "analysis_error": None,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    })
    return {"image_id": row["id"], "case_id": case_id, "view_tag": view_tag, "organ": organ, "sha256": digest, "quality": quality}


def _required_views(candidates: list, images: list, crop_key: str = "maize") -> list[str]:
    views = {item["view_tag"] for item in images}
    crop = (crop_key or "maize").lower()
    crop_views = CROP_VIEW_ORGAN.get(crop, VIEW_ORGAN)
    base_required = RICE_REQUIRED_VIEWS if crop == "rice" else (CASSAVA_REQUIRED_VIEWS if crop == "cassava" else (POTATO_REQUIRED_VIEWS if crop == "potato" else (SWEETPOTATO_REQUIRED_VIEWS if crop == "sweet_potato" else (SOYBEAN_REQUIRED_VIEWS if crop == "soybean" else (GROUNDNUT_REQUIRED_VIEWS if crop == "groundnut" else (YAM_REQUIRED_VIEWS if crop == "yam" else (PEPPER_REQUIRED_VIEWS if crop == "pepper" else (TOMATO_REQUIRED_VIEWS if crop == "tomato" else (EGGPLANT_REQUIRED_VIEWS if crop == "eggplant" else (COCOA_REQUIRED_VIEWS if crop == "cocoa" else (MILLET_REQUIRED_VIEWS if crop == "millet" else (SORGHUM_REQUIRED_VIEWS if crop == "sorghum" else BASE_REQUIRED_VIEWS))))))))))))
    organs = {item.get("organ") for item in images if item.get("organ") != "whole_plant"} or {"whole_plant"}
    required = set()
    for organ in organs:
        required.update(base_required.get(organ, []))
    for candidate in candidates:
        required.update(view for view in (candidate.get("required_views") or []) if view in crop_views)
    return sorted(required - views)


def _diagnostic_release_allowed(crop_key: str, packs: list, visual_candidates: dict) -> bool:
    """Fail closed for any crop with draft discovery leads or unvalidated claims."""
    crop = (crop_key or "").lower()
    draft_leads_present = crop in {"maize", "rice", "cassava", "potato", "sweet_potato", "soybean", "groundnut", "yam", "tomato", "pepper", "eggplant", "cocoa", "millet", "sorghum"}
    all_view_gates_open = bool(packs) and all(
        (pack.get("diagnostic_release_gate") or {}).get("diagnostic_claims_allowed") is True
        for pack in packs
    )
    all_candidates_validated = bool(visual_candidates) and all(
        candidate.get("evidence_status") == "validated"
        for candidate in visual_candidates.values()
    ) and not draft_leads_present
    return all_view_gates_open and all_candidates_validated


def _merge_candidates(packs: list) -> list:
    merged: dict[str, dict] = {}
    for pack in packs:
        for card in pack.get("candidates", []):
            card_id = card.get("card_id")
            if not card_id:
                continue
            if card_id not in merged:
                merged[card_id] = {**card, "views_retrieved_for": []}
            view = pack.get("view_tag")
            if view and view not in merged[card_id]["views_retrieved_for"]:
                merged[card_id]["views_retrieved_for"].append(view)
    return list(merged.values())


def _merge_visual_evidence(per_view: list, candidates: list) -> list:
    by_id = {c["card_id"]: c for c in candidates}
    merged: dict[str, dict] = {}
    for item in per_view:
        view = item["view_tag"]
        analysis = item.get("analysis") or {}
        observations = analysis.get("observations") or analysis.get("differential") or []
        for diff in observations:
            card_id = diff.get("card_id")
            if card_id not in by_id:
                continue
            target = merged.setdefault(card_id, {
                "card_id": card_id, "common_name": by_id[card_id].get("common_name"),
                "supporting_evidence": [], "contradicting_evidence": [],
                "views_assessed": [], "view_assessments": [], "source_refs": by_id[card_id].get("source_refs") or by_id[card_id].get("sources") or [],
                "evidence_status": by_id[card_id].get("evidence_status", "unreviewed"),
                "discovery_status": by_id[card_id].get("discovery_status", "retrieved_from_knowledge_base"),
                "visual_assessment_allowed": by_id[card_id].get("visual_assessment_allowed", True),
                "source_limitations": by_id[card_id].get("source_limitations"),
            })
            target["views_assessed"].append(view)
            target["view_assessments"].append({
                "view_tag": view, "insufficient": bool(diff.get("insufficient", False)),
                "reason": str(diff.get("reason") or "")[:1000],
            })
            target["supporting_evidence"].extend(
                {"view_tag": view, "observation": str(x)} for x in (diff.get("evidence_for") or [])
            )
            target["contradicting_evidence"].extend(
                {"view_tag": view, "observation": str(x)} for x in (diff.get("evidence_against") or [])
            )
    for value in merged.values():
        value["support_count"] = len(value["supporting_evidence"])
        value["contradiction_count"] = len(value["contradicting_evidence"])
    return sorted(merged.values(), key=lambda x: x["card_id"])


@router.patch("/{case_id}/context")
def update_case_context(
    case_id: str,
    payload: FieldContextPayload = Body(...),
    authorization: Optional[str] = Header(default=None),
):
    """Attach farmer/field context used to structure nutrient and abiotic differentials."""
    _assert_engine_enabled()
    user_id = _identity(authorization)
    case = _owned_case(case_id, user_id)
    if case["status"] in ("analyzing", "completed"):
        raise HTTPException(409, "Context cannot be changed while analysis is locked or completed")
    context = {key: value.strip() for key, value in payload.model_dump(exclude_none=True).items() if isinstance(value, str) and value.strip()}
    updated = _db_patch(
        "gaia_diagnostic_cases",
        {"id": "eq." + case_id, "owner_user_id": "eq." + user_id, "status": "in.(open,needs_more_evidence,abstained,failed)"},
        {"field_context": context, "status": "open", "analysis": None, "analysis_error": None,
         "updated_at": datetime.now(timezone.utc).isoformat()},
    )
    if not updated:
        raise HTTPException(409, "Case state changed; reload before updating context")
    return {"case_id": case_id, "field_context": context, "status": "open"}


@router.get("/{case_id}")
def get_case(case_id: str, authorization: Optional[str] = Header(default=None)):
    _assert_engine_enabled()
    user_id = _identity(authorization)
    case = _owned_case(case_id, user_id)
    images = _db_get("gaia_diagnostic_case_images", {
        "case_id": "eq." + case_id, "owner_user_id": "eq." + user_id,
        "select": "id,view_tag,organ,byte_size,sha256_hex,width,height,quality,created_at",
        "order": "created_at.asc", "limit": str(MAX_IMAGES_PER_CASE),
    })
    return {"case": case, "images": images}


@router.post("/{case_id}/analyze")
def analyze_case(case_id: str, authorization: Optional[str] = Header(default=None)):
    _assert_engine_enabled()
    user_id = _identity(authorization)
    case = _owned_case(case_id, user_id)
    if (case.get("crop_key") or "").lower() not in CROP_VIEW_ORGAN:
        raise HTTPException(422, {"code": "unsupported_crop", "message": "This case has no registered crop-scoped diagnostic engine. Create a new case for a supported crop."})
    if case["status"] in ("completed", "abstained", "needs_more_evidence") and case.get("analysis"):
        return case["analysis"]
    if case["status"] == "analyzing":
        raise HTTPException(409, "This diagnostic case is already being analyzed")
    images = _db_get("gaia_diagnostic_case_images", {
        "case_id": "eq." + case_id, "owner_user_id": "eq." + user_id,
        "select": "*", "order": "created_at.asc", "limit": str(MAX_IMAGES_PER_CASE),
    })
    distinct_views = sorted({x["view_tag"] for x in images})
    if len(distinct_views) < 2:
        crop_key = case.get("crop_key")
        suggested_views = {
            "rice": ["rice_upper_leaf", "rice_whole_plant"],
            "groundnut": ["groundnut_upper_leaf", "groundnut_whole_plant"],
            "yam": ["yam_leaf_upper", "yam_whole_vine"],
            "eggplant": ["eggplant_upper_leaf", "eggplant_whole_plant"],
        }.get(crop_key, ["upper_blade", "underside_shade"] if "upper_blade" in distinct_views else ["upper_blade", "whole_plant"])
        raise HTTPException(422, {"status": "needs_more_evidence", "message": "At least two distinct crop-specific views are required.", "required_views": suggested_views})
    if len(images) > MAX_IMAGES_PER_CASE:
        raise HTTPException(422, "Too many images in case")

    # Lock case before charging or making expensive model calls.
    locked = _db_patch("gaia_diagnostic_cases", {
        "id": "eq." + case_id, "owner_user_id": "eq." + user_id, "status": "in.(open,needs_more_evidence,abstained,failed)",
    }, {"status": "analyzing", "analysis_error": None, "updated_at": datetime.now(timezone.utc).isoformat()})
    if not locked:
        raise HTTPException(409, "Diagnostic case state changed; reload the case")
    charged = False
    try:
        remaining = None
        packs = []
        per_view = []
        for record in images:
            raw = _download_object(record["object_path"])
            if len(raw) != int(record["byte_size"]) or hashlib.sha256(raw).hexdigest() != record["sha256_hex"]:
                raise HTTPException(409, "Stored image failed byte-integrity verification")
            try:
                pil = Image.open(__import__("io").BytesIO(raw)).convert("RGB")
            except Exception:
                raise HTTPException(422, "Stored image is no longer a valid image")
            quality = compute_quality(pil, record["view_tag"])
            if not quality["ok"]:
                raise HTTPException(422, {"status": "needs_retake", "image_id": record["id"], "view_tag": record["view_tag"], "quality": quality})
            pack = build_candidate_pack(
                crop_key=case["crop_key"], growth_stage=case.get("growth_stage"),
                view_tag=record["view_tag"], region_code=case.get("region_code"), limit=8,
            )
            pack["view_tag"] = record["view_tag"]
            packs.append(pack)
            per_view.append({"image_id": record["id"], "view_tag": record["view_tag"], "analysis": None, "l4_candidate_count": pack.get("candidate_count", 0)})

        candidates = _merge_candidates(packs)
        missing_views = _required_views(candidates, images, case.get("crop_key", "maize"))
        if missing_views:
            result = {
                "case_id": case_id, "status": "needs_more_evidence",
                "crop_key": case.get("crop_key"), "yam_species": case.get("yam_species"),
                "yam_taxon_concept_id": case.get("yam_taxon_concept_id"),
                "diagnostic_status": "provisional_triage",
                "message": "Required diagnostic views are missing. No definitive conclusion was attempted.",
                "required_views": missing_views, "available_views": distinct_views,
                "candidate_count": len(candidates), "score_semantics": "retrieval relevance only; not diagnostic probability",
                "scans_remaining": None, "analysis_version": ANALYSIS_VERSION,
            }
            _db_patch("gaia_diagnostic_cases", {"id": "eq." + case_id, "owner_user_id": "eq." + user_id}, {
                "status": "needs_more_evidence", "analysis": result, "image_count": len(images),
                "updated_at": datetime.now(timezone.utc).isoformat(),
            })
            return result

        # One scan is charged per complete case analysis, never per uploaded image.
        remaining = deduct_scan(user_id, cost=1)
        charged = True
        all_release_gates_open = bool(packs) and all(
            (p.get("diagnostic_release_gate") or {}).get("diagnostic_claims_allowed") is True
            for p in packs
        )
        # Observation extraction is allowed while diagnosis is gated. It receives
        # only the retrieved disease candidates plus source-linked, draft-only
        # nutrient/abiotic leads relevant to this exact capture view.
        case_visual_candidates = {item["card_id"]: item for item in candidates if item.get("card_id")}
        for index, record in enumerate(images):
            raw = _download_object(record["object_path"])
            view_leads = crop_discovery_leads_for_view(case["crop_key"], record["view_tag"])
            for lead in view_leads:
                case_visual_candidates.setdefault(lead["card_id"], lead)
            visual_candidates = candidates[:6] + view_leads[:10]
            per_view[index]["analysis"] = run_l5_visual_evidence(
                image_bytes=raw, crop_key=case["crop_key"],
                growth_stage=case.get("growth_stage"), view_tag=record["view_tag"],
                region_code=case.get("region_code"), candidates=visual_candidates,
                yam_species=case.get("yam_species") if case.get("crop_key") == "yam" else None,
            )

        draft_differential_leads_present = case["crop_key"].lower() in {"maize", "rice", "cassava", "potato", "sweet_potato", "soybean", "groundnut", "yam", "tomato", "pepper", "eggplant"}
        all_cards_validated = bool(case_visual_candidates) and all(
            c.get("evidence_status") == "validated" for c in case_visual_candidates.values()
        ) and not draft_differential_leads_present
        definitive_allowed = _diagnostic_release_allowed(case["crop_key"], packs, case_visual_candidates)
        visual_evidence = _merge_visual_evidence(per_view, list(case_visual_candidates.values()))
        structured_differentials = build_structured_differentials(candidates, case.get("field_context") or {}, case.get("crop_key"))
        any_observations = any(
            any(
                not observation.get("insufficient", False)
                and (observation.get("evidence_for") or observation.get("evidence_against"))
                for observation in ((item.get("analysis") or {}).get("observations") or [])
            )
            for item in per_view
        )
        retake_views = sorted({
            item["view_tag"] for item in per_view
            if item.get("analysis") and (
                not item["analysis"].get("observations")
                or all(
                    observation.get("insufficient", False)
                    for observation in item["analysis"].get("observations", [])
                )
            )
        })
        analysis_unavailable_views = sorted({
            item["view_tag"] for item in per_view if item.get("analysis") is None
        })
        if not any_observations and charged:
            try:
                remaining = deduct_scan(user_id, cost=-1)
                charged = False
            except Exception:
                pass
        status = "needs_more_evidence" if retake_views else ("completed" if any_observations else "abstained")
        result = {
            "case_id": case_id,
            "crop_key": case.get("crop_key"),
            "yam_species": case.get("yam_species"),
            "yam_taxon_concept_id": case.get("yam_taxon_concept_id"),
            "status": status,
            "diagnostic_status": "provisional_triage",
            "message": ("Some submitted views did not yield usable observations. Retake: " + ", ".join(retake_views) + ". Other observations remain provisional and are not a diagnosis.") if retake_views else ("Per-view visual observations were aggregated into one evidence case. GAIA has not issued a diagnosis; case-level diagnostic adjudication remains disabled pending independent review and multi-view benchmark approval." if any_observations else "GAIA abstained: visual evidence extraction was unavailable. Retrieved records remain leads, not diagnoses; no scan was charged where the observation service returned no usable evidence."),
            "crop_key": case["crop_key"], "growth_stage": case.get("growth_stage"),
            "available_views": distinct_views, "image_count": len(images),
            "required_views": sorted(set(retake_views)), "retake_views": retake_views,
            "analysis_unavailable_views": analysis_unavailable_views,
            "candidate_count": len(candidates), "candidates": candidates,
            "visual_evidence": visual_evidence, "per_view_analysis": per_view,
            "structured_differentials": structured_differentials,
            "release_gate": {
                "all_view_gates_open": all_release_gates_open,
                "all_candidates_validated": all_cards_validated,
                "draft_differential_leads_present": draft_differential_leads_present,
                "diagnostic_claims_allowed": definitive_allowed,
            },
            "score_semantics": "Evidence counts describe model-reported observations across views; they are not probabilities or validated accuracy metrics.",
            "scans_remaining": remaining, "analysis_version": ANALYSIS_VERSION,
        }
        _db_patch("gaia_diagnostic_cases", {"id": "eq." + case_id, "owner_user_id": "eq." + user_id}, {
            "status": status, "analysis": result, "analysis_version": ANALYSIS_VERSION,
            "image_count": len(images), "analyzed_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        })
        return result
    except Exception as exc:
        if charged:
            try:
                deduct_scan(user_id, cost=-1)
            except Exception:
                pass
        _db_patch("gaia_diagnostic_cases", {"id": "eq." + case_id, "owner_user_id": "eq." + user_id}, {
            "status": "failed", "analysis_error": str(exc)[:500],
            "updated_at": datetime.now(timezone.utc).isoformat(),
        })
        if isinstance(exc, HTTPException):
            raise exc
        raise HTTPException(500, "Multi-image diagnostic analysis failed")
