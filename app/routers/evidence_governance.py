"""Backend-only API for GAIA scientific evidence governance.

All authorization derives from verified Supabase JWT claims. Reviewer identity is
bound to auth.users.id; clients never receive the service-role key.
"""
import os
import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID

import requests
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field, ConfigDict

from app.services.auth import verify_supabase_token

router = APIRouter(prefix="/evidence-governance", tags=["evidence-governance"])

SUPABASE_URL = os.environ.get("SUPABASE_URL", "https://pxvtvuwlpzwlkdoxjrep.supabase.co").rstrip("/")
SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")
GOVERNANCE_ENABLED = os.environ.get("EVIDENCE_GOVERNANCE_ENABLED", "false").lower() == "true"
GOVERNANCE_ALLOWED_PROJECT_REF = os.environ.get("EVIDENCE_GOVERNANCE_ALLOWED_PROJECT_REF", "ceyngigjjkdpejvqeuzq")
SUPABASE_PROJECT_REF = SUPABASE_URL.split("://")[-1].split(".", 1)[0]


class SourceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_id: str = Field(min_length=3, max_length=160)
    title: str = Field(min_length=3, max_length=1000)
    authors: Optional[str] = None
    publisher: Optional[str] = None
    published_at: Optional[str] = None
    doi: Optional[str] = None
    accession: Optional[str] = None
    canonical_url: Optional[str] = None
    source_type: str
    version_label: Optional[str] = None
    retrieved_at: Optional[str] = None
    access_level: str = "metadata_only"
    source_notes: Optional[str] = None


class ClaimInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    claim_id: str = Field(pattern=r"^MZ-CLM-[0-9]{4,}$")
    claim_version: int = Field(ge=1)
    crop_key: str = "maize"
    claim_text: str = Field(min_length=10)
    claim_type: str
    evidence_class: Optional[str] = None
    study_context: dict[str, Any] = Field(default_factory=dict)
    geographic_scope: str = Field(min_length=3)
    temporal_scope: Optional[str] = None
    limitations: list[str] = Field(default_factory=list)
    contradictions: list[str] = Field(default_factory=list)
    curator_rationale: Optional[str] = None


class ClaimSourceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    claim_id: str
    claim_version: int = Field(ge=1)
    source_id: str
    passage_location: Optional[str] = None
    short_excerpt: Optional[str] = Field(default=None, max_length=500)
    access_level: str
    supports_claim: bool
    source_version: Optional[str] = None
    extraction_notes: Optional[str] = None


class ReviewerInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    auth_user_id: UUID
    display_name: str = Field(min_length=2, max_length=200)
    credentials: str = Field(min_length=3, max_length=1000)
    institution: Optional[str] = None
    expertise_domains: list[str] = Field(min_length=1)
    affiliation_reference: Optional[str] = None


class ReviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    claim_id: str
    claim_version: int = Field(ge=1)
    decision: str = Field(pattern=r"^(accept|accept_with_restriction|revise|reject|unresolved)$")
    rationale: str = Field(min_length=10)
    independence_declared: bool
    conflict_declaration: Optional[str] = None
    claim_content_hash: str
    reviewed_at: Optional[datetime] = None
    signature_reference: Optional[str] = None


def _identity(authorization: Optional[str]) -> dict:
    if not GOVERNANCE_ENABLED or SUPABASE_PROJECT_REF != GOVERNANCE_ALLOWED_PROJECT_REF:
        raise HTTPException(status_code=404, detail="Evidence governance is not enabled for this environment")
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Bearer token required")
    try:
        payload = verify_supabase_token(authorization.split(" ", 1)[1])
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired Supabase token")
    subject = payload.get("sub")
    if not subject:
        raise HTTPException(status_code=401, detail="Token subject missing")
    try:
        UUID(subject)
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(status_code=401, detail="Invalid token subject")
    return payload


def _roles(payload: dict) -> set[str]:
    # app_metadata is server-controlled; never authorize from user_metadata.
    metadata = payload.get("app_metadata") or {}
    roles = metadata.get("roles") or []
    if isinstance(roles, str):
        roles = [roles]
    if metadata.get("role"):
        roles = list(roles) + [metadata["role"]]
    return {str(role) for role in roles}


def _require(payload: dict, allowed: set[str]) -> None:
    if not (_roles(payload) & allowed):
        raise HTTPException(status_code=403, detail="Insufficient evidence-governance role")


def _rpc(name: str, payload: dict) -> Any:
    if not SERVICE_KEY:
        raise HTTPException(status_code=503, detail="Evidence governance service is not configured")
    response = requests.post(
        f"{SUPABASE_URL}/rest/v1/rpc/{name}",
        headers={
            "apikey": SERVICE_KEY,
            "Authorization": f"Bearer {SERVICE_KEY}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=15,
    )
    if response.status_code >= 400:
        try:
            detail = response.json().get("message", "Evidence governance request failed")
        except Exception:
            detail = "Evidence governance request failed"
        status = 409 if response.status_code in (409, 40001) or "stale" in detail or "hash mismatch" in detail else 400
        if ("active reviewer identity" in detail or "cannot independently review" in detail
                or "independence declaration required" in detail):
            status = 403
        if "not found" in detail:
            status = 404
        raise HTTPException(status_code=status, detail=detail)
    return response.json()


def _actor(payload: dict) -> str:
    return payload["sub"]


@router.post("/sources", status_code=201)
def create_source(body: SourceInput, authorization: Optional[str] = Header(default=None)):
    identity = _identity(authorization)
    _require(identity, {"gaia_evidence_curator", "gaia_evidence_admin"})
    return _rpc("mz09_create_source", {"p_actor": _actor(identity), "p_payload": body.model_dump(mode="json")})


@router.post("/claims", status_code=201)
def create_claim(body: ClaimInput, authorization: Optional[str] = Header(default=None)):
    identity = _identity(authorization)
    _require(identity, {"gaia_evidence_curator", "gaia_evidence_admin"})
    payload = body.model_dump(mode="json")
    # Canonical server-side hash prevents clients from choosing a misleading review fingerprint.
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    payload["content_hash"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    payload["evidence_status"] = "discovered"
    payload["curator_disposition"] = "pending"
    return _rpc("mz09_create_claim", {"p_actor": _actor(identity), "p_payload": payload})


@router.post("/claim-sources", status_code=201)
def link_source(body: ClaimSourceInput, authorization: Optional[str] = Header(default=None)):
    identity = _identity(authorization)
    _require(identity, {"gaia_evidence_curator", "gaia_evidence_admin"})
    return _rpc("mz09_link_claim_source", {"p_actor": _actor(identity), "p_payload": body.model_dump(mode="json")})


@router.post("/reviewers", status_code=201)
def register_reviewer(body: ReviewerInput, authorization: Optional[str] = Header(default=None)):
    identity = _identity(authorization)
    _require(identity, {"gaia_evidence_admin"})
    payload = body.model_dump(mode="json")
    payload["auth_user_id"] = str(body.auth_user_id)
    return _rpc("mz09_register_reviewer", {"p_actor": _actor(identity), "p_payload": payload})


@router.post("/reviews", status_code=201)
def submit_review(body: ReviewInput, authorization: Optional[str] = Header(default=None)):
    identity = _identity(authorization)
    _require(identity, {"gaia_evidence_reviewer", "gaia_evidence_admin"})
    payload = body.model_dump(mode="json")
    payload["reviewed_at"] = (body.reviewed_at or datetime.now(timezone.utc)).isoformat()
    return _rpc("mz09_submit_review", {"p_actor": _actor(identity), "p_payload": payload})


@router.get("/claims/{claim_id}/{claim_version}")
def get_claim(claim_id: str, claim_version: int, authorization: Optional[str] = Header(default=None)):
    identity = _identity(authorization)
    _require(identity, {"gaia_evidence_curator", "gaia_evidence_reviewer", "gaia_evidence_admin"})
    return _rpc("mz09_get_claim", {
        "p_actor": _actor(identity), "p_claim_id": claim_id, "p_claim_version": claim_version
    })
