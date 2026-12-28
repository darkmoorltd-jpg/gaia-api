"""Trusted UAIA inference receipt ingestion.

Only this API route writes verified specialist observations. The client submits
the exact signed inference result; it cannot choose the owner, case, evidence,
specialist identity or model provenance independently.
"""
import os
import requests
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field
from typing import Any, Dict

from app.services.auth import verify_supabase_token
from app.services.inference_receipts import verify_receipt
from app.services.model_provenance import provenance_is_verified
from app.services.release_manifest import release_manifest_is_valid

router = APIRouter(prefix="/uaia", tags=["UAIA trusted ingestion"])
SUPABASE_URL = os.environ.get("SUPABASE_URL", "https://pxvtvuwlpzwlkdoxjrep.supabase.co")
SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")
HEADERS = {"apikey": SERVICE_KEY, "Authorization": "Bearer " + SERVICE_KEY,
           "Content-Type": "application/json", "Prefer": "return=representation"}


class InferenceIngest(BaseModel):
    receipt: str = Field(min_length=20, max_length=4096)
    result_canonical: str = Field(min_length=2, max_length=1500000)


def _get_case_and_evidence(case_id: str, evidence_id: str, user_id: str) -> None:
    if not SERVICE_KEY:
        raise HTTPException(503, "Trusted ingestion is not configured")
    case = requests.get(SUPABASE_URL + "/rest/v1/gaia_field_cases",
        headers=HEADERS, params={"id": "eq." + case_id, "owner_user_id": "eq." + user_id,
        "select": "id,status", "limit": "1"}, timeout=8)
    if case.status_code != 200 or not case.json() or case.json()[0].get("status") != "capturing":
        raise HTTPException(404, "Active field case not found for this account")
    evidence = requests.get(SUPABASE_URL + "/rest/v1/gaia_field_evidence",
        headers=HEADERS, params={"id": "eq." + evidence_id, "case_id": "eq." + case_id,
        "owner_user_id": "eq." + user_id, "select": "id", "limit": "1"}, timeout=8)
    if evidence.status_code != 200 or not evidence.json():
        raise HTTPException(404, "Evidence does not belong to this field case")


@router.post("/observations/ingest")
def ingest_signed_observation(payload: InferenceIngest, authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Bearer token")
    try:
        user = verify_supabase_token(authorization.split(" ", 1)[1])
        user_id = user["sub"]
        result = __import__('json').loads(payload.result_canonical)
        if not isinstance(result, dict):
            raise ValueError('Inference result must be a JSON object')
        claims = verify_receipt(payload.receipt, user_id=user_id, result=payload.result_canonical)
    except ValueError as exc:
        raise HTTPException(401, str(exc))
    except Exception:
        raise HTTPException(401, "Invalid authentication token")

    case_id, evidence_id = claims.get("case_id"), claims.get("evidence_id")
    specialist = claims.get("specialist_id")
    allowed = {"CropID": ("crop", "/identify-crop"), "WeedID": ("weed", "/weed/diagnose")}
    if specialist not in allowed:
        raise HTTPException(422, "Unsupported specialist receipt")
    domain, _ = allowed[specialist]
    _get_case_and_evidence(case_id, evidence_id, user_id)

    supplied_provenance = result.get("model_provenance") if isinstance(result.get("model_provenance"), dict) else {}
    # Never trust a client-provided status flag. Recompute the canonical fingerprint
    # from the provider, model, artifact digest and configuration before persisting it.
    verified = provenance_is_verified(supplied_provenance)
    provenance = dict(supplied_provenance)
    if not verified:
        provenance["status"] = "unverifiable"
        provenance["fingerprint"] = None
        provenance["fingerprint_algorithm"] = None
        limitations = provenance.get("limitations")
        if not isinstance(limitations, list):
            limitations = []
        if "Provenance fingerprint failed server-side verification." not in limitations:
            limitations.append("Provenance fingerprint failed server-side verification.")
        provenance["limitations"] = limitations
    fingerprint = provenance.get("fingerprint") if verified else None
    knowledge_provenance = result.get("knowledge_provenance")
    if not isinstance(knowledge_provenance, dict):
        knowledge_provenance = {
            "schema_version": "1.0",
            "status": "unverifiable",
            "snapshot_sha256": None,
            "limitations": ["Signed inference result did not include a knowledge snapshot attestation."],
        }
    else:
        # The signed receipt authenticates this metadata. Still reject malformed
        # digest/status combinations before persisting the snapshot claim.
        digest = knowledge_provenance.get("snapshot_sha256")
        if knowledge_provenance.get("status") == "verified" and (
            not isinstance(digest, str) or
            len(digest) != 71 or
            not digest.startswith("sha256:") or
            any(ch not in "0123456789abcdef" for ch in digest[7:])
        ):
            knowledge_provenance = {
                **knowledge_provenance,
                "status": "unverifiable",
                "snapshot_sha256": None,
                "limitations": list(knowledge_provenance.get("limitations") or []) + [
                    "Knowledge snapshot digest failed ingestion validation."
                ],
            }
    supplied_release_manifest = result.get("release_manifest")
    release_manifest_valid = (
        isinstance(supplied_release_manifest, dict)
        and supplied_release_manifest.get("specialist_id") == specialist
        and release_manifest_is_valid(supplied_release_manifest)
    )
    stored_release_manifest = supplied_release_manifest if release_manifest_valid else {
        "schema_version": "1.0",
        "specialist_id": specialist,
        "release_status": "unverifiable",
        "pipeline_release_fingerprint": None,
        "limitations": [
            "Missing, malformed or inconsistent four-layer runtime manifest; no pipeline release identity is accepted."
        ],
    }

    if specialist == "CropID":
        suggestions = result.get("suggestions") if isinstance(result.get("suggestions"), list) else []
        predictions = [{
            "label": item.get("common_name") or item.get("scientific_name") or "Unknown",
            "scientificName": item.get("scientific_name"), "taxonId": item.get("crop_key"),
            "confidence": max(0.0, min(1.0, float(item.get("score") or 0))),
        } for item in suggestions[:5] if isinstance(item, dict)]
        status = "identified" if result.get("ok") is True and result.get("is_plant") is True and result.get("confidence_level") == "high" and predictions else ("candidate" if predictions else "insufficient_evidence")
    else:
        label = result.get("common_name") or result.get("weed_name") or result.get("top_species_label") or result.get("scientific_name")
        predictions = []
        if isinstance(label, str) and label.strip():
            try: confidence = max(0.0, min(1.0, float(result.get("confidence") or 0) / 100))
            except (TypeError, ValueError): confidence = 0.0
            predictions.append({"label": label.strip(), "scientificName": result.get("scientific_name"),
                                "taxonId": result.get("top_species_id"), "confidence": confidence})
        for item in (result.get("alternatives") or [])[:5]:
            if isinstance(item, dict) and item.get("label"):
                try: confidence = max(0.0, min(1.0, float(item.get("confidence") or 0) / 100))
                except (TypeError, ValueError): confidence = 0.0
                predictions.append({"label": str(item["label"]), "taxonId": item.get("species_id"), "confidence": confidence})
        status = "identified" if result.get("identification_status") == "confident" and predictions else ("not_detected" if result.get("identification_status") == "no_weed_detected" else ("candidate" if predictions else "insufficient_evidence"))

    row = {
        "case_id": case_id, "owner_user_id": user_id, "domain": domain,
        "specialist_id": specialist, "specialist_version": fingerprint,
        "model_provenance": provenance, "status": status, "predictions": predictions,
        "evidence_ids": [evidence_id], "confirmation": "specialist_model_candidate",
        "provider_metadata": {\n            "knowledge_provenance": knowledge_provenance,\n            "release_manifest": stored_release_manifest,\n        },
        # Let the database RPC assign observed_at with its transaction timestamp.
    }
    rpc_payload = {
        "p_receipt_id": claims["jti"],
        "p_user_id": user_id,
        "p_case_id": case_id,
        "p_evidence_id": evidence_id,
        "p_specialist_id": specialist,
        "p_expires_at": __import__("datetime").datetime.fromtimestamp(
            claims["exp"], __import__("datetime").timezone.utc
        ).isoformat(),
        "p_observation": row,
    }
    saved = requests.post(
        SUPABASE_URL + "/rest/v1/rpc/uaia_ingest_signed_specialist_observation",
        headers=HEADERS, json=rpc_payload, timeout=10,
    )
    if saved.status_code not in (200, 201) or not saved.json():
        raise HTTPException(409, "Trusted atomic ingestion failed; the receipt may already be consumed")
    observation = saved.json()
    return {"ok": True, "observation": observation}
