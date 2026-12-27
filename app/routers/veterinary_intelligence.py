"""Evidence-gated Veterinary Intelligence API.

Only approved disease, host, sign, test and guidance records are exposed.
A differential is a ranked shortlist, never a diagnosis or calibrated probability.
"""
import os
import re
import requests
from fastapi import APIRouter, Header, HTTPException, Query
from pydantic import BaseModel, Field

from app.services.auth import verify_supabase_token

router = APIRouter()
SUPABASE_URL = os.environ.get("SUPABASE_URL", "https://pxvtvuwlpzwlkdoxjrep.supabase.co").rstrip("/")
SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")

SPECIFICITY_WEIGHT = {
    "pathognomonic": 5,
    "high": 3,
    "moderate": 2,
    "non_specific": 1,
    "unknown": 0,
}


def _claims(authorization: str | None) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Supabase access token")
    try:
        claims = verify_supabase_token(authorization.split(" ", 1)[1])
        if not claims.get("sub"):
            raise ValueError("Token subject missing")
        return claims
    except Exception:
        raise HTTPException(401, "Invalid or expired Supabase access token")


def _headers() -> dict:
    if not SERVICE_KEY:
        raise HTTPException(503, "Veterinary knowledge service is not configured")
    return {
        "apikey": SERVICE_KEY,
        "Authorization": f"Bearer {SERVICE_KEY}",
        "Accept": "application/json",
    }


def _get(table: str, params: dict) -> list[dict]:
    try:
        response = requests.get(
            f"{SUPABASE_URL}/rest/v1/{table}",
            headers=_headers(),
            params=params,
            timeout=12,
        )
    except requests.RequestException:
        raise HTTPException(503, "Veterinary knowledge is temporarily unavailable")
    if response.status_code >= 400:
        print(f"[vet-intelligence] {table} read failed: {response.status_code} {response.text[:300]}", flush=True)
        raise HTTPException(502, "Veterinary knowledge query failed")
    return response.json() or []


def _resolve_species(scientific_name: str) -> dict:
    try:
        response = requests.post(
            f"{SUPABASE_URL}/rest/v1/rpc/gaia_resolve_taxon",
            headers={**_headers(), "Content-Type": "application/json"},
            json={
                "p_domain": "animal",
                "p_name": scientific_name,
                "p_language_code": None,
                "p_country_code": None,
            },
            timeout=10,
        )
    except requests.RequestException:
        raise HTTPException(503, "Animal identity resolver is temporarily unavailable")
    if response.status_code >= 400:
        print(f"[vet-intelligence] species resolver failed: {response.status_code} {response.text[:300]}", flush=True)
        raise HTTPException(502, "Animal identity resolution failed")
    matches = response.json() or []
    if not matches:
        raise HTTPException(422, "Species was not resolved to a canonical AnimalID identity")
    # Exact resolver results only. Do not guess from genus or a free-text label.
    return matches[0]


class DifferentialRequest(BaseModel):
    species_scientific_name: str = Field(min_length=3, max_length=180)
    observed_sign_keys: list[str] = Field(min_length=1, max_length=30)
    country_code: str | None = Field(default="NG", min_length=2, max_length=2)


class VeterinaryCandidateReviewRequest(BaseModel):
    decision: str = Field(pattern="^(accepted|rejected|duplicate|needs_clarification)$")
    rationale: str = Field(min_length=20, max_length=4000)


class VeterinaryCandidatePromotionRequest(BaseModel):
    guidance_type: str | None = Field(default=None, pattern="^(treatment|supportive_care|biosecurity|vaccination|prevention|reporting|withdrawal_period|public_health)$")
    species_taxon_id: str | None = Field(default=None, min_length=36, max_length=36)


class VeterinaryReviewRequest(BaseModel):
    entity_table: str = Field(pattern="^(disease|host|sign|diagnostic_test|management_guidance)$")
    entity_id: str = Field(min_length=36, max_length=36)
    decision: str = Field(pattern="^(approved|rejected)$")
    rationale: str = Field(min_length=20, max_length=4000)


def _verified_reviewer(claims: dict) -> dict:
    user_id = claims.get("sub")
    reviewers = _get(
        "gaia_vet_reviewers",
        {
            "select": "reviewer_id,auth_user_id,reviewer_name,reviewer_role,credential_verified,active",
            "auth_user_id": f"eq.{user_id}",
            "active": "eq.true",
            "credential_verified": "eq.true",
            "limit": 1,
        },
    )
    if not reviewers:
        raise HTTPException(403, "Access is restricted to active, credential-verified veterinary reviewers")
    return reviewers[0]


@router.get("/animalid/veterinary/review-queue")
async def veterinary_review_queue(
    authorization: str = Header(None),
    limit: int = Query(50, ge=1, le=100),
):
    """Credential-verified reviewers can inspect pending evidence records."""
    claims = _claims(authorization)
    reviewer = _verified_reviewer(claims)
    queue = []
    sources = [
        ("disease", "gaia_vet_diseases", "disease_id"),
        ("host", "gaia_vet_disease_hosts", "disease_host_id"),
        ("sign", "gaia_vet_disease_signs", "sign_id"),
        ("diagnostic_test", "gaia_vet_diagnostic_tests", "test_id"),
        ("management_guidance", "gaia_vet_management_guidance", "guidance_id"),
    ]
    for entity_type, table, id_column in sources:
        rows = _get(table, {
            "select": "*",
            "review_status": "eq.pending",
            "order": "created_at.asc",
            "limit": limit,
        })
        for row in rows:
            queue.append({"entity_table": entity_type, "entity_id": row.get(id_column), "record": row})
    return {
        "ok": True,
        "reviewer": {"name": reviewer.get("reviewer_name"), "role": reviewer.get("reviewer_role")},
        "count": len(queue),
        "items": queue,
    }


@router.post("/animalid/veterinary/review")
async def submit_veterinary_review(
    body: VeterinaryReviewRequest,
    authorization: str = Header(None),
):
    """Apply a reviewer decision and audit event atomically in Postgres."""
    claims = _claims(authorization)
    reviewer = _verified_reviewer(claims)
    try:
        response = requests.post(
            f"{SUPABASE_URL}/rest/v1/rpc/gaia_vet_review_entity",
            headers={**_headers(), "Content-Type": "application/json"},
            json={
                "p_entity_table": body.entity_table,
                "p_entity_id": body.entity_id,
                "p_decision": body.decision,
                "p_rationale": body.rationale.strip(),
                "p_reviewer_id": reviewer["reviewer_id"],
            },
            timeout=15,
        )
    except requests.RequestException:
        raise HTTPException(503, "Veterinary review service is temporarily unavailable")
    if response.status_code >= 400:
        print(f"[vet-review] RPC failed: {response.status_code} {response.text[:300]}", flush=True)
        if response.status_code in (400, 404, 409, 422):
            raise HTTPException(409, "The record could not be reviewed; it may have changed or no longer be pending.")
        raise HTTPException(502, "Veterinary review could not be recorded")
    return {"ok": True, "review": response.json()}


@router.get("/animalid/veterinary/evidence-candidates")
async def veterinary_evidence_candidates(
    authorization: str = Header(None),
    review_status: str = Query("pending", pattern="^(pending|accepted|rejected|duplicate|needs_clarification)$"),
    candidate_type: str | None = Query(None, pattern="^(clinical_sign|host_relationship|diagnostic_test|management_guidance|epidemiology_fact)$"),
    disease_key: str | None = Query(None, min_length=2, max_length=100),
    limit: int = Query(50, ge=1, le=100),
):
    """List extracted evidence candidates for credential-verified reviewers only."""
    claims = _claims(authorization)
    reviewer = _verified_reviewer(claims)
    params = {
        "select": "*",
        "review_status": f"eq.{review_status}",
        "order": "created_at.asc",
        "limit": limit,
    }
    if candidate_type:
        params["candidate_type"] = f"eq.{candidate_type}"
    if disease_key:
        diseases = _get("gaia_vet_diseases", {
            "select": "disease_id,disease_key,canonical_name",
            "disease_key": f"eq.{disease_key.strip().lower()}",
            "limit": 1,
        })
        if not diseases:
            raise HTTPException(404, "Disease key not found")
        params["disease_id"] = f"eq.{diseases[0]['disease_id']}"
    rows = _get("gaia_vet_evidence_candidates", params)
    disease_ids = sorted({r["disease_id"] for r in rows if r.get("disease_id")})
    source_ids = sorted({r["source_id"] for r in rows if r.get("source_id")})
    diseases = _get("gaia_vet_diseases", {
        "select": "disease_id,disease_key,canonical_name",
        "disease_id": "in.(" + ",".join(disease_ids) + ")",
        "limit": 100,
    }) if disease_ids else []
    sources = _get("gaia_taxon_sources", {
        "select": "source_id,source_key,source_name,publisher,source_url,citation,source_version,access_level,license_name",
        "source_id": "in.(" + ",".join(source_ids) + ")",
        "limit": 100,
    }) if source_ids else []
    disease_map = {d["disease_id"]: d for d in diseases}
    source_map = {s["source_id"]: s for s in sources}
    items = [{
        **row,
        "disease": disease_map.get(row.get("disease_id")),
        "source": source_map.get(row.get("source_id")),
    } for row in rows]
    return {
        "ok": True,
        "reviewer": {"name": reviewer.get("reviewer_name"), "role": reviewer.get("reviewer_role")},
        "count": len(items), "items": items,
        "promotion_enabled": False,
    }


@router.post("/animalid/veterinary/evidence-candidates/{candidate_id}/review")
async def review_veterinary_evidence_candidate(
    candidate_id: str,
    body: VeterinaryCandidateReviewRequest,
    authorization: str = Header(None),
):
    """Record candidate adjudication; acceptance never promotes a claim automatically."""
    claims = _claims(authorization)
    reviewer = _verified_reviewer(claims)
    if not re.fullmatch(r"[0-9a-fA-F-]{36}", candidate_id):
        raise HTTPException(422, "Invalid candidate identifier")
    try:
        response = requests.post(
            f"{SUPABASE_URL}/rest/v1/rpc/gaia_vet_review_evidence_candidate",
            headers={**_headers(), "Content-Type": "application/json"},
            json={
                "p_candidate_id": candidate_id,
                "p_decision": body.decision,
                "p_rationale": body.rationale.strip(),
                "p_reviewer_id": reviewer["reviewer_id"],
            },
            timeout=15,
        )
    except requests.RequestException:
        raise HTTPException(503, "Veterinary candidate review service is temporarily unavailable")
    if response.status_code >= 400:
        print(f"[vet-candidate-review] RPC failed: {response.status_code} {response.text[:300]}", flush=True)
        if response.status_code in (400, 404, 409, 422):
            raise HTTPException(409, "Candidate could not be reviewed; it may have changed or no longer be pending.")
        raise HTTPException(502, "Candidate review could not be recorded")
    return {"ok": True, "review": response.json(), "promotion_performed": False}


@router.post("/animalid/veterinary/evidence-candidates/{candidate_id}/promote")
async def promote_veterinary_evidence_candidate(
    candidate_id: str,
    body: VeterinaryCandidatePromotionRequest,
    authorization: str = Header(None),
):
    """Map an accepted candidate into a pending canonical record; never auto-approve it."""
    claims = _claims(authorization)
    reviewer = _verified_reviewer(claims)
    if not re.fullmatch(r"[0-9a-fA-F-]{36}", candidate_id):
        raise HTTPException(422, "Invalid candidate identifier")
    target_config = body.model_dump(exclude_none=True)
    try:
        response = requests.post(
            f"{SUPABASE_URL}/rest/v1/rpc/gaia_vet_promote_evidence_candidate",
            headers={**_headers(), "Content-Type": "application/json"},
            json={
                "p_candidate_id": candidate_id,
                "p_reviewer_id": reviewer["reviewer_id"],
                "p_target_config": target_config,
            },
            timeout=20,
        )
    except requests.RequestException:
        raise HTTPException(503, "Veterinary evidence promotion service is temporarily unavailable")
    if response.status_code >= 400:
        print(f"[vet-candidate-promotion] RPC failed: {response.status_code} {response.text[:300]}", flush=True)
        if response.status_code in (400, 404, 409, 422):
            raise HTTPException(409, "Candidate cannot be promoted. It may not be accepted, may already be promoted, or may require structured adjudication.")
        raise HTTPException(502, "Evidence candidate promotion failed")
    result = response.json()
    return {
        "ok": True,
        "promotion": result,
        "canonical_record_approved": False,
        "message": "A pending canonical record was created. A separate veterinary expert must review and approve it before use.",
    }


@router.get("/animalid/veterinary/diseases")
async def approved_disease_index(
    authorization: str = Header(None),
    limit: int = Query(100, ge=1, le=250),
):
    """Return only approved veterinary disease index entries."""
    _claims(authorization)
    diseases = _get(
        "gaia_vet_diseases",
        {
            "select": "disease_id,disease_key,canonical_name,pathogen_type,disease_category,woah_listed,zoonotic_status,description,evidence_status",
            "review_status": "eq.approved",
            "order": "canonical_name.asc",
            "limit": limit,
        },
    )
    return {"ok": True, "count": len(diseases), "items": diseases}


@router.get("/animalid/veterinary/diseases/{disease_key}/tests")
async def approved_diagnostic_tests(
    disease_key: str,
    authorization: str = Header(None),
):
    """Return only expert-approved diagnostic test methods for a canonical disease."""
    _claims(authorization)
    key = disease_key.strip().lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9_]{1,99}", key):
        raise HTTPException(422, "Invalid disease key")
    diseases = _get(
        "gaia_vet_diseases",
        {
            "select": "disease_id,disease_key,canonical_name",
            "disease_key": f"eq.{key}",
            "review_status": "eq.approved",
            "limit": 1,
        },
    )
    if not diseases:
        raise HTTPException(404, "Approved disease record not found")
    disease = diseases[0]
    tests = _get(
        "gaia_vet_diagnostic_tests",
        {
            "select": "test_id,test_key,test_name,specimen_type,method,interpretation,sensitivity,specificity,source_id,notes,metadata",
            "disease_id": f"eq.{disease['disease_id']}",
            "review_status": "eq.approved",
            "order": "test_name.asc",
            "limit": 100,
        },
    )
    source_ids = sorted({row["source_id"] for row in tests if row.get("source_id")})
    sources = []
    if source_ids:
        sources = _get(
            "gaia_taxon_sources",
            {
                "select": "source_id,source_name,publisher,source_url,citation,source_version,access_level,license_name",
                "source_id": "in.(" + ",".join(source_ids) + ")",
                "limit": 100,
            },
        )
    source_map = {row["source_id"]: row for row in sources}
    items = []
    for row in tests:
        items.append({
            **row,
            "source": source_map.get(row.get("source_id")),
            "performance_metrics_available": (
                row.get("sensitivity") is not None and row.get("specificity") is not None
            ),
        })
    return {
        "ok": True,
        "disease": disease,
        "count": len(items),
        "items": items,
        "message": "Only expert-approved test records are returned. A listed method is not a substitute for laboratory validation or veterinary interpretation.",
    }


@router.get("/animalid/veterinary/diseases/{disease_key}/guidance")
async def approved_management_guidance(
    disease_key: str,
    authorization: str = Header(None),
):
    """Return only expert-approved veterinary management guidance."""
    _claims(authorization)
    key = disease_key.strip().lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9_]{1,99}", key):
        raise HTTPException(422, "Invalid disease key")
    diseases = _get(
        "gaia_vet_diseases",
        {
            "select": "disease_id,disease_key,canonical_name,zoonotic_status",
            "disease_key": f"eq.{key}",
            "review_status": "eq.approved",
            "limit": 1,
        },
    )
    if not diseases:
        raise HTTPException(404, "Approved disease record not found")
    disease = diseases[0]
    guidance = _get(
        "gaia_vet_management_guidance",
        {
            "select": "guidance_id,guidance_type,title,guidance,applicable_species_taxon_id,jurisdiction_code,source_id,requires_veterinarian,metadata",
            "disease_id": f"eq.{disease['disease_id']}",
            "review_status": "eq.approved",
            "order": "guidance_type.asc,title.asc",
            "limit": 100,
        },
    )
    source_ids = sorted({row["source_id"] for row in guidance if row.get("source_id")})
    sources = []
    if source_ids:
        sources = _get(
            "gaia_taxon_sources",
            {
                "select": "source_id,source_name,publisher,source_url,citation,source_version,access_level,license_name",
                "source_id": "in.(" + ",".join(source_ids) + ")",
                "limit": 100,
            },
        )
    source_map = {row["source_id"]: row for row in sources}
    items = []
    for row in guidance:
        items.append({**row, "source": source_map.get(row.get("source_id"))})
    return {
        "ok": True,
        "disease": disease,
        "count": len(items),
        "items": items,
        "message": "Only expert-approved guidance is returned. Follow applicable Veterinary Authority instructions and local law.",
    }


@router.post("/animalid/veterinary/differential")
async def veterinary_differential(
    body: DifferentialRequest,
    authorization: str = Header(None),
):
    """Rank evidence-backed differentials for an exact canonical animal species."""
    _claims(authorization)

    clean_signs = []
    for raw in body.observed_sign_keys:
        key = raw.strip().lower()
        if not re.fullmatch(r"[a-z0-9][a-z0-9_.-]{1,79}", key):
            raise HTTPException(422, f"Invalid observed sign key: {raw[:80]}")
        if key not in clean_signs:
            clean_signs.append(key)
    if not clean_signs:
        raise HTTPException(422, "At least one valid observed sign key is required")

    species = _resolve_species(body.species_scientific_name.strip())
    species_id = species.get("taxon_id")
    if not species_id:
        raise HTTPException(502, "Canonical species identity returned no taxon identifier")

    # A disease is eligible only when its species-host relationship is approved.
    host_rows = _get(
        "gaia_vet_disease_hosts",
        {
            "select": "disease_id,host_role,source_id",
            "host_taxon_id": f"eq.{species_id}",
            "review_status": "eq.approved",
            "limit": 500,
        },
    )
    if not host_rows:
        return {
            "ok": True,
            "status": "insufficient_evidence",
            "message": "No expert-approved disease-to-species host relationships are available for this species.",
            "species": species,
            "observed_sign_keys": clean_signs,
            "differentials": [],
            "diagnosis_made": False,
        }

    disease_ids = list(dict.fromkeys(row["disease_id"] for row in host_rows if row.get("disease_id")))
    diseases = _get(
        "gaia_vet_diseases",
        {
            "select": "disease_id,disease_key,canonical_name,pathogen_type,disease_category,woah_listed,zoonotic_status,evidence_status",
            "disease_id": "in.(" + ",".join(disease_ids) + ")",
            "review_status": "eq.approved",
            "limit": 500,
        },
    )
    disease_map = {d["disease_id"]: d for d in diseases}
    eligible_ids = list(disease_map)
    if not eligible_ids:
        return {
            "ok": True,
            "status": "insufficient_evidence",
            "message": "No approved disease entries are linked to this species.",
            "species": species,
            "observed_sign_keys": clean_signs,
            "differentials": [],
            "diagnosis_made": False,
        }

    sign_rows = _get(
        "gaia_vet_disease_signs",
        {
            "select": "sign_id,disease_id,sign_key,sign_name,specificity,species_taxon_id,source_id,evidence_excerpt",
            "disease_id": "in.(" + ",".join(eligible_ids) + ")",
            "sign_key": "in.(" + ",".join(clean_signs) + ")",
            "review_status": "eq.approved",
            "limit": 1000,
        },
    )
    # A sign explicitly assigned to another species is never reused.
    sign_rows = [
        row for row in sign_rows
        if row.get("species_taxon_id") in (None, species_id)
        and row.get("disease_id") in disease_map
    ]
    if not sign_rows:
        return {
            "ok": True,
            "status": "insufficient_evidence",
            "message": "No approved clinical-sign evidence matches the supplied observations for this species.",
            "species": species,
            "observed_sign_keys": clean_signs,
            "differentials": [],
            "diagnosis_made": False,
        }

    grouped = {}
    for row in sign_rows:
        disease_id = row["disease_id"]
        item = grouped.setdefault(disease_id, {"score": 0, "matched_signs": [], "source_ids": set()})
        item["score"] += SPECIFICITY_WEIGHT.get(row.get("specificity"), 0)
        item["matched_signs"].append({
            "key": row.get("sign_key"),
            "name": row.get("sign_name"),
            "specificity": row.get("specificity"),
            "evidence_excerpt": row.get("evidence_excerpt"),
        })
        if row.get("source_id"):
            item["source_ids"].add(row["source_id"])

    source_ids = set()
    for row in host_rows:
        if row.get("disease_id") in grouped and row.get("source_id"):
            grouped[row["disease_id"]]["source_ids"].add(row["source_id"])
    for item in grouped.values():
        source_ids.update(item["source_ids"])

    sources = []
    if source_ids:
        sources = _get(
            "gaia_taxon_sources",
            {
                "select": "source_id,source_name,publisher,source_type,source_url,doi,citation,publication_date,access_level,license_name,source_version",
                "source_id": "in.(" + ",".join(sorted(source_ids)) + ")",
                "limit": 500,
            },
        )
    source_map = {source["source_id"]: source for source in sources}

    differentials = []
    for disease_id, evidence in grouped.items():
        disease = disease_map[disease_id]
        differentials.append({
            **disease,
            "evidence_score": evidence["score"],
            "matched_signs": evidence["matched_signs"],
            "sources": [source_map[sid] for sid in sorted(evidence["source_ids"]) if sid in source_map],
            "host_relationship": next(
                (h["host_role"] for h in host_rows if h.get("disease_id") == disease_id),
                "susceptible",
            ),
            "requires_veterinary_assessment": True,
        })
    differentials.sort(key=lambda item: (item["evidence_score"], item["canonical_name"]), reverse=True)

    urgent_flags = [
        {
            "disease": item["canonical_name"],
            "woah_listed": item.get("woah_listed"),
            "zoonotic_status": item.get("zoonotic_status"),
        }
        for item in differentials
        if item.get("woah_listed") is True or item.get("zoonotic_status") in ("yes", "potential")
    ]
    return {
        "ok": True,
        "status": "evidence_matched",
        "species": species,
        "observed_sign_keys": clean_signs,
        "differentials": differentials,
        "urgent_review_flags": urgent_flags,
        "diagnosis_made": False,
        "interpretation": "Ranking is an evidence-match score, not disease probability. Clinical examination and fit-for-purpose laboratory testing are required.",
        "jurisdiction": body.country_code,
    }
