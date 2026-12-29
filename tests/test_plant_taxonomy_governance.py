from copy import deepcopy
import pytest

from app.services.plant_taxonomy_governance import (
    PlantTaxonomyGovernanceError, create_adjudication_event,
    normalize_reference_taxa, validate_taxonomy_resolution,
    verify_adjudication_chain,
)

def resolution(submitted="Zea mays", accepted="Zea mays", relationship="accepted_name"):
    return {
        "schema_version": "gaia.plant-taxonomy-resolution.v1",
        "submitted_name": submitted, "accepted_name": accepted,
        "relationship": relationship, "taxon_id": "taxon:123",
        "authority": "Example Botanical Authority", "authority_version": "2026-01",
        "record_url": "https://authority.example/taxa/123",
        "accessed_at": "2026-12-29", "evidence_sha256": "a" * 64,
    }

def test_accepts_accepted_name_resolution():
    result = validate_taxonomy_resolution(resolution())
    assert result["verification_state"] == "authority_evidence_recorded_not_independently_verified"

def test_synonym_resolution_maps_to_accepted_name():
    item = resolution("Old Zea", "Zea mays", "synonym")
    result = normalize_reference_taxa(["Old Zea", "Unknown plant"], [item])
    assert result["accepted_names"] == ["Zea mays"]
    assert result["unresolved_names"] == ["Unknown plant"]
    assert result["taxonomy_resolution"] == "incomplete"

def test_unresolved_name_cannot_claim_taxon_id_or_accepted_name():
    item = resolution()
    item.update(relationship="unresolved", accepted_name=None, taxon_id=None)
    assert validate_taxonomy_resolution(item)["accepted_name"] is None

def test_rejects_invalid_synonym_and_digest():
    item = resolution("Zea mays", "Zea mays", "synonym")
    with pytest.raises(PlantTaxonomyGovernanceError):
        validate_taxonomy_resolution(item)
    item = resolution()
    item["evidence_sha256"] = "not-a-hash"
    with pytest.raises(PlantTaxonomyGovernanceError):
        validate_taxonomy_resolution(item)

def event(version, previous=None, decision="accept_reference"):
    return create_adjudication_event(
        case_id="sample-1", label_version=version, decision=decision,
        rationale="Independent reviewers reconciled diagnostic evidence.",
        reviewer_ids=["reviewer-a", "reviewer-b"], adjudicator_id="adjudicator-c",
        created_at=f"2026-12-29T10:0{version}:00Z",
        previous_event_hash=previous,
        replacement_taxa=["Zea mays"] if decision == "replace_reference" else None,
    )

def test_adjudication_chain_and_tamper_detection():
    first = event(1)
    second = event(2, first["event_hash"], "replace_reference")
    assert verify_adjudication_chain([first, second])["chain_integrity"] == "valid"
    tampered = deepcopy(second)
    tampered["rationale"] = "Changed after signing"
    with pytest.raises(PlantTaxonomyGovernanceError):
        verify_adjudication_chain([first, tampered])

def test_requires_distinct_reviewers_and_adjudicator():
    with pytest.raises(PlantTaxonomyGovernanceError):
        create_adjudication_event(
            case_id="sample-1", label_version=1, decision="accept_reference",
            rationale="Reason", reviewer_ids=["same", "same"], adjudicator_id="arbiter",
            created_at="2026-12-29T10:00:00Z",
        )
    with pytest.raises(PlantTaxonomyGovernanceError):
        create_adjudication_event(
            case_id="sample-1", label_version=1, decision="accept_reference",
            rationale="Reason", reviewer_ids=["a", "b"], adjudicator_id="a",
            created_at="2026-12-29T10:00:00Z",
        )

def test_rejects_version_gap_or_broken_chain():
    first = event(1)
    third = event(3, first["event_hash"])
    with pytest.raises(PlantTaxonomyGovernanceError):
        verify_adjudication_chain([first, third])
