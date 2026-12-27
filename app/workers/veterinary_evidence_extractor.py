"""Controlled WOAH evidence candidate extractor.

This worker retrieves registered official WOAH disease pages, extracts verbatim
sentences under relevant headings, and stages candidates for expert review.
It does not create canonical veterinary knowledge or approve claims.

Dry run: python -m app.workers.veterinary_evidence_extractor
Persist:  python -m app.workers.veterinary_evidence_extractor --apply
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

BASE = os.environ.get("SUPABASE_URL", "https://pxvtvuwlpzwlkdoxjrep.supabase.co").rstrip("/")
KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")
ALLOWED_HOSTS = {"www.woah.org", "woah.org"}
VERSION = "gaia-vet-extractor-0.1.0"
TIMEOUT = 35

DISEASE_SOURCES = {
    "african_swine_fever": "woah_asf_disease_card_portal_2026",
    "foot_and_mouth_disease": "woah_fmd_disease_page_2026",
    "rabies": "woah_rabies_disease_page_2026",
}

RULES = {
    "clinical_sign": re.compile(r"clinical signs?|signs and symptoms|symptoms", re.I),
    "diagnostic_test": re.compile(r"diagnos(is|tic)|laboratory tests?|laboratory diagnosis|testing", re.I),
    "management_guidance": re.compile(r"prevention|control measures?|biosecurity|vaccination|surveillance", re.I),
}
TEST_TERMS = re.compile(r"\b(PCR|RT-PCR|ELISA|virus isolation|antigen|antibody|laboratory confirmation|fluorescent antibody|diagnostic test)\b", re.I)
GUIDANCE_TERMS = re.compile(r"\b(prevent|prevention|control|biosecurity|vaccinat|surveillance|disinfect|movement control|reporting)\w*\b", re.I)
SIGN_TERMS = re.compile(r"\b(signs?|symptoms?|fever|paralysis|salivation|ataxia|lesions?|lameness|vesicles?)\b", re.I)


def validate_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
        raise ValueError(f"Refusing unapproved source host or protocol: {url}")


def normalize(value: str) -> str:
    value = value.replace("\u00a0", " ").replace("\u2019", "'").replace("\u2013", "-").replace("\u2014", "-")
    return re.sub(r"\s+", " ", value).strip()


def fetch_page(url: str, session: requests.Session | None = None) -> dict:
    validate_url(url)
    client = session or requests.Session()
    response = client.get(url, timeout=TIMEOUT, allow_redirects=True,
                          headers={"User-Agent": "DarkmoorAI-GAIA-Evidence/1.0", "Accept": "text/html"})
    response.raise_for_status()
    validate_url(response.url)
    content_type = response.headers.get("content-type", "").lower()
    if "text/html" not in content_type:
        raise ValueError(f"Expected HTML, received {content_type or 'unknown'}")
    soup = BeautifulSoup(response.text, "html.parser")
    for node in soup(["script", "style", "noscript", "svg", "iframe", "nav", "footer"]):
        node.decompose()
    main = soup.find("main") or soup.find("article") or soup.body or soup
    sections = []
    current_heading = "page"
    current_parts = []
    for node in main.find_all(["h1", "h2", "h3", "h4", "p", "li"]):
        if node.name.startswith("h"):
            if current_parts:
                sections.append((current_heading, " ".join(current_parts)))
            current_heading = normalize(node.get_text(" ", strip=True))
            current_parts = []
        else:
            text = normalize(node.get_text(" ", strip=True))
            if text:
                current_parts.append(text)
    if current_parts:
        sections.append((current_heading, " ".join(current_parts)))
    visible_text = normalize(main.get_text(" ", strip=True))
    if len(visible_text) < 300:
        raise ValueError("Source page text too short; refusing extraction")
    return {
        "url": response.url,
        "sections": sections,
        "checksum": hashlib.sha256(response.content).hexdigest(),
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "content_type": content_type,
    }


def sentence_candidates(disease_key: str, page: dict) -> list[dict]:
    candidates = []
    seen = set()
    for heading, body in page["sections"]:
        for candidate_type, heading_rule in RULES.items():
            if not heading_rule.search(heading):
                continue
            for sentence in re.split(r"(?<=[.!?])\s+", body):
                sentence = normalize(sentence)
                if len(sentence) < 24 or len(sentence) > 1800:
                    continue
                if candidate_type == "clinical_sign" and not SIGN_TERMS.search(sentence):
                    continue
                if candidate_type == "diagnostic_test" and not TEST_TERMS.search(sentence):
                    continue
                if candidate_type == "management_guidance" and not GUIDANCE_TERMS.search(sentence):
                    continue
                # A deterministic fingerprint, not a semantic claim of uniqueness.
                key_material = f"{disease_key}|{candidate_type}|{normalize(sentence).casefold()}"
                key = hashlib.sha256(key_material.encode("utf-8")).hexdigest()[:32]
                dedupe = (candidate_type, key)
                if dedupe in seen:
                    continue
                seen.add(dedupe)
                candidates.append({
                    "candidate_type": candidate_type,
                    "candidate_key": key,
                    "claim_text": sentence,
                    "evidence_excerpt": sentence,
                    "source_locator": heading[:240],
                    "extraction_method": "deterministic_rule",
                    "extractor_version": VERSION,
                    "extraction_confidence": 0.65,
                    "metadata": {
                        "disease_key": disease_key,
                        "section_heading": heading,
                        "retrieved_url": page["url"],
                        "retrieved_at": page["retrieved_at"],
                        "candidate_only": True,
                        "semantic_validation": "not_performed",
                    },
                })
    return candidates


def source_reuse_approved(source: dict) -> bool:
    """Require explicit documented reuse approval before storing verbatim excerpts."""
    metadata = source.get("metadata") or {}
    return bool(
        source.get("license_name")
        and metadata.get("reuse_permission") == "approved"
        and metadata.get("reuse_reviewed_by")
        and metadata.get("reuse_reviewed_at")
    )


def headers() -> dict:
    if not KEY:
        raise RuntimeError("SUPABASE_SERVICE_KEY is required")
    return {"apikey": KEY, "Authorization": f"Bearer {KEY}",
            "Accept": "application/json", "Content-Type": "application/json"}


def db_get(table: str, params: dict) -> list[dict]:
    response = requests.get(f"{BASE}/rest/v1/{table}", headers=headers(), params=params, timeout=TIMEOUT)
    response.raise_for_status()
    return response.json() or []


def persist_candidates(source: dict, disease_id: str, page: dict, candidates: list[dict]) -> int:
    if not candidates:
        return 0
    rows = [{
        **candidate,
        "source_id": source["source_id"],
        "disease_id": disease_id,
        "source_checksum": page["checksum"],
    } for candidate in candidates]
    response = requests.post(
        f"{BASE}/rest/v1/gaia_vet_evidence_candidates",
        headers={**headers(), "Prefer": "resolution=ignore-duplicates,return=representation"},
        params={"on_conflict": "source_id,candidate_type,candidate_key,source_checksum"},
        json=rows,
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    return len(response.json() or [])


def run(apply: bool = False, session: requests.Session | None = None) -> dict:
    source_keys = ",".join(DISEASE_SOURCES.values())
    sources = db_get("gaia_taxon_sources", {
        "select": "source_id,source_key,source_url,source_version,license_name,license_url,access_level,metadata",
        "source_key": f"in.({source_keys})",
    })
    diseases = db_get("gaia_vet_diseases", {
        "select": "disease_id,disease_key",
        "disease_key": f"in.({','.join(DISEASE_SOURCES)})",
    })
    source_map = {x["source_key"]: x for x in sources}
    disease_map = {x["disease_key"]: x["disease_id"] for x in diseases}
    report = []
    for disease_key, source_key in DISEASE_SOURCES.items():
        source, disease_id = source_map.get(source_key), disease_map.get(disease_key)
        if not source or not disease_id:
            report.append({"disease_key": disease_key, "status": "blocked", "reason": "registered source or disease missing"})
            continue
        if apply and not source_reuse_approved(source):
            report.append({
                "disease_key": disease_key, "source_key": source_key,
                "status": "blocked",
                "reason": "Verbatim excerpt reuse is not legally cleared in source metadata.",
                "persisted_new_candidates": 0,
            })
            continue
        page = fetch_page(source["source_url"], session=session)
        candidates = sentence_candidates(disease_key, page)
        inserted = persist_candidates(source, disease_id, page, candidates) if apply else 0
        report.append({
            "disease_key": disease_key, "source_key": source_key,
            "source_checksum": page["checksum"], "candidate_count": len(candidates),
            "persisted_new_candidates": inserted, "status": "staged" if apply else "dry_run",
            "all_candidates_pending_review": True,
        })
    return {
        "mode": "apply" if apply else "dry_run",
        "extractor_version": VERSION,
        "sources_processed": len([x for x in report if x["status"] in ("staged", "dry_run")]),
        "candidates_proposed": sum(x.get("candidate_count", 0) for x in report),
        "new_candidates_persisted": sum(x.get("persisted_new_candidates", 0) for x in report),
        "approvals_performed": 0,\n        "reuse_permission_required_for_persistence": True,
        "results": report,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="Persist pending candidates; does not approve or promote them")
    args = parser.parse_args()
    try:
        print(json.dumps(run(apply=args.apply), indent=2, ensure_ascii=False))
    except Exception as exc:
        print(json.dumps({"status": "failed", "error": str(exc)[:1000]}), file=sys.stderr)
        sys.exit(1)
