"""Unit tests for MZ-09 evidence-governance API authorization and payload validation."""
import hashlib
import json
import pytest
from fastapi import HTTPException

from app.routers import evidence_governance as governance
from app.routers.evidence_governance import ClaimInput, ReviewInput, _require, _roles, _identity


def test_roles_only_read_server_controlled_app_metadata():
    assert _roles({"app_metadata":{"roles":["gaia_evidence_reviewer"]},
                   "user_metadata":{"roles":["gaia_evidence_admin"]}}) == {"gaia_evidence_reviewer"}


def test_role_string_supported():
    assert _roles({"app_metadata":{"role":"gaia_evidence_admin"}}) == {"gaia_evidence_admin"}


def test_user_metadata_cannot_grant_privileges():
    with pytest.raises(HTTPException) as exc:
        _require({"user_metadata":{"roles":["gaia_evidence_admin"]}}, {"gaia_evidence_admin"})
    assert exc.value.status_code == 403


def test_claim_id_pattern_and_strict_payload():
    with pytest.raises(Exception):
        ClaimInput(claim_id="not-a-claim",claim_version=1,claim_text="A sufficiently long claim statement",
                   claim_type="occurrence",geographic_scope="Nigeria")
    item=ClaimInput(claim_id="MZ-CLM-1000",claim_version=1,
                    claim_text="A sufficiently long claim statement",claim_type="occurrence",
                    geographic_scope="Nigeria")
    canonical=json.dumps(item.model_dump(mode="json"),sort_keys=True,separators=(",",":"),ensure_ascii=False)
    digest=hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    assert len(digest)==64
    assert item.crop_key == "maize"
    with pytest.raises(Exception):
        ClaimInput(claim_id="MZ-CLM-1000",claim_version=1,
                   claim_text="A sufficiently long claim statement",claim_type="occurrence",
                   geographic_scope="Nigeria",evidence_status="validated")


def test_review_independence_must_be_explicit():
    with pytest.raises(Exception):
        ReviewInput(claim_id="MZ-CLM-1000",claim_version=1,decision="accept",
                    rationale="This rationale is sufficiently long",independence_declared=False,
                    claim_content_hash="a"*32)


def test_review_decision_is_allowlisted():
    with pytest.raises(Exception):
        ReviewInput(claim_id="MZ-CLM-1000",claim_version=1,decision="promote_to_validated",
                    rationale="This rationale is sufficiently long",independence_declared=True,
                    claim_content_hash="a"*32)


def test_missing_bearer_token_rejected():
    with pytest.raises(HTTPException) as exc:
        _identity(None)
    assert exc.value.status_code == 401


def test_governance_disabled_by_default(monkeypatch):
    monkeypatch.setattr(governance, "GOVERNANCE_ENABLED", False)
    with pytest.raises(HTTPException) as exc:
        _identity("Bearer any-token")
    assert exc.value.status_code == 404


def test_wrong_supabase_project_blocked_even_when_enabled(monkeypatch):
    monkeypatch.setattr(governance, "GOVERNANCE_ENABLED", True)
    monkeypatch.setattr(governance, "SUPABASE_PROJECT_REF", "pxvtvuwlpzwlkdoxjrep")
    monkeypatch.setattr(governance, "GOVERNANCE_ALLOWED_PROJECT_REF", "ceyngigjjkdpejvqeuzq")
    with pytest.raises(HTTPException) as exc:
        _identity("Bearer any-token")
    assert exc.value.status_code == 404
