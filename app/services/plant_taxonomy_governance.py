"""Taxonomy governance and expert adjudication for plant reference labels.

This module validates submitted authority evidence and records explicit,
append-only adjudication events. It does not query or authenticate taxonomic
authorities, authenticate reviewers, or independently establish botanical truth.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import date, datetime, timezone
from typing import Any
from urllib.parse import urlparse

SCHEMA = "gaia.plant-taxonomy-resolution.v1"
EVENT_SCHEMA = "gaia.plant-adjudication-event.v1"
NAME_RE = re.compile(r"^[A-Z][a-z-]+(?: [a-z][a-z-]+){1,3}$")
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
RELATIONSHIPS = {"accepted_name", "synonym", "unresolved"}
DECISIONS = {"accept_reference", "replace_reference", "reject_reference", "request_more_evidence"}


class PlantTaxonomyGovernanceError(ValueError):
    """Invalid taxonomy evidence or adjudication event."""


def _required(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise PlantTaxonomyGovernanceError(f"{field} is required")
    return value.strip()


def _name(value: Any, field: str) -> str:
    result = _required(value, field)
    if not NAME_RE.fullmatch(result):
        raise PlantTaxonomyGovernanceError(f"{field} must be a normalized scientific name")
    return result


def _submitted_name(value: Any, field: str) -> str:
    """Accept a documented submitted label/synonym; accepted names remain scientific binomials."""
    result = _required(value, field)
    if len(result) > 100 or not re.fullmatch(r"[A-Za-z][A-Za-z -]*[A-Za-z]", result):
        raise PlantTaxonomyGovernanceError(f"{field} must be a normalized submitted taxon label")
    return result


def _https(value: Any, field: str) -> str:
    result = _required(value, field)
    parsed = urlparse(result)
    if parsed.scheme != "https" or not parsed.hostname:
        raise PlantTaxonomyGovernanceError(f"{field} must be an HTTPS URL")
    return result


def validate_taxonomy_resolution(record: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(record, dict) or record.get("schema_version") != SCHEMA:
        raise PlantTaxonomyGovernanceError("Unsupported taxonomy-resolution schema")
    submitted = _submitted_name(record.get("submitted_name"), "submitted_name")
    relationship = record.get("relationship")
    if relationship not in RELATIONSHIPS:
        raise PlantTaxonomyGovernanceError("Unsupported taxonomy relationship")
    accepted = record.get("accepted_name")
    if relationship == "unresolved":
        if accepted is not None:
            raise PlantTaxonomyGovernanceError("Unresolved names cannot declare an accepted_name")
    else:
        accepted = _name(accepted, "accepted_name")
    taxon_id = record.get("taxon_id")
    if relationship != "unresolved":
        taxon_id = _required(taxon_id, "taxon_id")
    elif taxon_id is not None:
        raise PlantTaxonomyGovernanceError("Unresolved names cannot declare a taxon_id")
    authority = _required(record.get("authority"), "authority")
    authority_version = _required(record.get("authority_version"), "authority_version")
    record_url = _https(record.get("record_url"), "record_url")
    accessed_at = _required(record.get("accessed_at"), "accessed_at")
    try:
        date.fromisoformat(accessed_at)
    except ValueError as exc:
        raise PlantTaxonomyGovernanceError("accessed_at must be an ISO date") from exc
    evidence_digest = _required(record.get("evidence_sha256"), "evidence_sha256")
    if not SHA256_RE.fullmatch(evidence_digest):
        raise PlantTaxonomyGovernanceError("evidence_sha256 must be lowercase SHA-256")
    if relationship == "accepted_name" and submitted != accepted:
        raise PlantTaxonomyGovernanceError("accepted_name relationship requires identical submitted and accepted names")
    if relationship == "synonym" and submitted == accepted:
        raise PlantTaxonomyGovernanceError("synonym relationship requires distinct names")
    return {
        "schema_version": SCHEMA, "submitted_name": submitted,
        "accepted_name": accepted, "relationship": relationship,
        "taxon_id": taxon_id, "authority": authority,
        "authority_version": authority_version, "record_url": record_url,
        "accessed_at": accessed_at, "evidence_sha256": evidence_digest,
        "verification_state": "authority_evidence_recorded_not_independently_verified",
    }


def normalize_reference_taxa(
    submitted_names: list[str], resolutions: list[dict[str, Any]]
) -> dict[str, Any]:
    if not isinstance(submitted_names, list) or not submitted_names:
        raise PlantTaxonomyGovernanceError("submitted_names must be non-empty")
    validated = [validate_taxonomy_resolution(item) for item in resolutions]
    by_name = {item["submitted_name"]: item for item in validated}
    if len(by_name) != len(validated):
        raise PlantTaxonomyGovernanceError("Duplicate submitted-name resolutions")
    output, unresolved = [], []
    for raw in submitted_names:
        name = _submitted_name(raw, "submitted_names item")
        resolution = by_name.get(name)
        if resolution is None or resolution["relationship"] == "unresolved":
            unresolved.append(name)
        else:
            output.append(resolution["accepted_name"])
    return {
        "accepted_names": sorted(set(output)),
        "unresolved_names": sorted(set(unresolved)),
        "taxonomy_resolution": "complete" if not unresolved else "incomplete",
        "authority_evidence": validated,
    }


def _canonical_event_payload(event: dict[str, Any]) -> bytes:
    payload = {key: value for key, value in event.items() if key != "event_hash"}
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def create_adjudication_event(
    *, case_id: str, label_version: int, decision: str,
    rationale: str, reviewer_ids: list[str], adjudicator_id: str,
    created_at: str, previous_event_hash: str | None = None,
    replacement_taxa: list[str] | None = None,
) -> dict[str, Any]:
    case_id = _required(case_id, "case_id")
    rationale = _required(rationale, "rationale")
    adjudicator_id = _required(adjudicator_id, "adjudicator_id")
    if isinstance(label_version, bool) or not isinstance(label_version, int) or label_version < 1:
        raise PlantTaxonomyGovernanceError("label_version must be a positive integer")
    if decision not in DECISIONS:
        raise PlantTaxonomyGovernanceError("Unsupported adjudication decision")
    if not isinstance(reviewer_ids, list) or len(reviewer_ids) < 2:
        raise PlantTaxonomyGovernanceError("At least two distinct reviewers are required to adjudicate disagreement")
    reviewers = [_required(item, "reviewer_id") for item in reviewer_ids]
    if len(set(reviewers)) != len(reviewers):
        raise PlantTaxonomyGovernanceError("Reviewer IDs must be distinct")
    if adjudicator_id in reviewers:
        raise PlantTaxonomyGovernanceError("Adjudicator must be distinct from the submitting reviewers")
    try:
        timestamp = datetime.fromisoformat(_required(created_at, "created_at").replace("Z", "+00:00"))
    except ValueError as exc:
        raise PlantTaxonomyGovernanceError("created_at must be ISO-8601") from exc
    if timestamp.tzinfo is None:
        raise PlantTaxonomyGovernanceError("created_at must include a timezone")
    if previous_event_hash is not None and not SHA256_RE.fullmatch(previous_event_hash):
        raise PlantTaxonomyGovernanceError("previous_event_hash must be lowercase SHA-256")
    replacements = None
    if decision == "replace_reference":
        if not isinstance(replacement_taxa, list) or not replacement_taxa:
            raise PlantTaxonomyGovernanceError("replace_reference requires replacement_taxa")
        replacements = sorted({_name(item, "replacement_taxa item") for item in replacement_taxa})
    elif replacement_taxa is not None:
        raise PlantTaxonomyGovernanceError("replacement_taxa is only valid for replace_reference")
    event = {
        "schema_version": EVENT_SCHEMA, "case_id": case_id,
        "label_version": label_version, "decision": decision,
        "rationale": rationale, "reviewer_ids": sorted(reviewers),
        "adjudicator_id": adjudicator_id, "created_at": timestamp.astimezone(timezone.utc).isoformat(),
        "previous_event_hash": previous_event_hash, "replacement_taxa": replacements,
    }
    event["event_hash"] = hashlib.sha256(_canonical_event_payload(event)).hexdigest()
    return event


def verify_adjudication_chain(events: list[dict[str, Any]]) -> dict[str, Any]:
    if not isinstance(events, list) or not events:
        raise PlantTaxonomyGovernanceError("At least one adjudication event is required")
    previous = None
    seen_cases: set[str] = set()
    last_versions: dict[str, int] = {}
    for event in events:
        if not isinstance(event, dict) or event.get("schema_version") != EVENT_SCHEMA:
            raise PlantTaxonomyGovernanceError("Unsupported adjudication event")
        case_id = _required(event.get("case_id"), "case_id")
        version = event.get("label_version")
        if isinstance(version, bool) or not isinstance(version, int) or version < 1:
            raise PlantTaxonomyGovernanceError("Invalid label_version")
        expected_version = last_versions.get(case_id, 0) + 1
        if version != expected_version:
            raise PlantTaxonomyGovernanceError("Adjudication label versions must be sequential per case")
        if event.get("previous_event_hash") != previous:
            raise PlantTaxonomyGovernanceError("Adjudication event chain is broken")
        digest = event.get("event_hash")
        if not isinstance(digest, str) or not SHA256_RE.fullmatch(digest):
            raise PlantTaxonomyGovernanceError("Invalid event_hash")
        if hashlib.sha256(_canonical_event_payload(event)).hexdigest() != digest:
            raise PlantTaxonomyGovernanceError("Adjudication event content hash mismatch")
        previous = digest
        last_versions[case_id] = version
        seen_cases.add(case_id)
    return {
        "event_count": len(events), "case_count": len(seen_cases),
        "chain_integrity": "valid", "reviewer_authentication": "not_performed",
        "append_only_storage": "not_enforced_by_this_module",
    }
