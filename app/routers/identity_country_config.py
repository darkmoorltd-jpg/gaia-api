"""Country-scoped configuration submissions and platform review for GAIA identity."""
from __future__ import annotations

from uuid import UUID
from typing import Any

from fastapi import APIRouter, Header, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from app.routers.identity_admin import _caller_rpc, _caller_token

router = APIRouter(prefix="/identity/country-config", tags=["identity-country-config"])


class CountryConfigSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    country_code: str = Field(pattern=r"^[A-Z]{2}$")
    configuration: dict[str, Any]
    legal_evidence_reference: str = Field(min_length=12, max_length=1000, pattern=r"^https://\S+$")
    reason_code: str = Field(min_length=3, max_length=64, pattern=r"^[A-Z0-9_.-]+$")
    notes: str | None = Field(default=None, max_length=2000)


class CountryConfigReview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: str = Field(pattern=r"^(approved|rejected)$")
    reason_code: str = Field(min_length=3, max_length=64, pattern=r"^[A-Z0-9_.-]+$")
    notes: str | None = Field(default=None, max_length=2000)


@router.get("/submissions")
async def list_country_config_submissions(
    country_code: str | None = Query(default=None, min_length=2, max_length=2, pattern=r"^[A-Z]{2}$"),
    authorization: str | None = Header(default=None),
):
    _, token = _caller_token(authorization)
    result = await _caller_rpc(
        "identity_country_config_list",
        {"p_country_code": country_code},
        token,
    )
    return {"submissions": result if isinstance(result, list) else result or []}


@router.post("/submissions", status_code=201)
async def submit_country_configuration(
    body: CountryConfigSubmission,
    authorization: str | None = Header(default=None),
):
    actor_id, token = _caller_token(authorization)
    result = await _caller_rpc(
        "identity_country_config_submit",
        {
            "p_country_code": body.country_code,
            "p_configuration": body.configuration,
            "p_legal_evidence_reference": body.legal_evidence_reference,
            "p_reason_code": body.reason_code,
            "p_notes": body.notes,
        },
        token,
    )
    if not isinstance(result, dict):
        raise HTTPException(503, "Country configuration submission returned an invalid response")
    return {"submission": result, "submitted_by": actor_id}


@router.post("/submissions/{configuration_id}/review")
async def review_country_configuration(
    configuration_id: UUID,
    body: CountryConfigReview,
    authorization: str | None = Header(default=None),
):
    actor_id, token = _caller_token(authorization)
    result = await _caller_rpc(
        "identity_country_config_review",
        {
            "p_configuration_id": str(configuration_id),
            "p_decision": body.decision,
            "p_reason_code": body.reason_code,
            "p_notes": body.notes,
        },
        token,
    )
    if not isinstance(result, dict):
        raise HTTPException(503, "Country configuration review returned an invalid response")
    return {"review": result, "reviewed_by": actor_id}


@router.post("/submissions/{configuration_id}/activate")
async def activate_country_configuration(
    configuration_id: UUID,
    authorization: str | None = Header(default=None),
):
    actor_id, token = _caller_token(authorization)
    result = await _caller_rpc(
        "identity_country_config_activate",
        {"p_configuration_id": str(configuration_id)},
        token,
    )
    if not isinstance(result, dict):
        raise HTTPException(503, "Country configuration activation returned an invalid response")
    return {"activation": result, "activated_by": actor_id}
