"""GAIA scientific evidence extraction worker.

Run: python -m app.workers.scientific_evidence_worker --limit 10
Required env: SUPABASE_URL, SUPABASE_SERVICE_KEY, GROQ_API_KEY
The worker never approves claims. Every persisted claim requires a verbatim source
passage that can be located in the retrieved text.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Any
from uuid import UUID
from urllib.parse import urlparse

import requests
from pypdf import PdfReader
from io import BytesIO

BASE = os.environ.get("SUPABASE_URL", "https://pxvtvuwlpzwlkdoxjrep.supabase.co").rstrip("/")
KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")
GROQ_KEY = os.environ.get("GROQ_API_KEY", "")
MODEL = os.environ.get("SCIENTIFIC_EXTRACTION_MODEL", "llama-3.3-70b-versatile")
PROMPT_VERSION = "gaia-evidence-claims-v1.2"
CLAIM_TYPES = {
    "species_association", "disease_association", "symptom_association",
    "diagnostic_method", "diagnostic_performance", "water_parameter",
    "water_threshold", "geographic_applicability", "life_stage_susceptibility",
    "epidemiology", "treatment_outcome", "other",
}
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "GAIA-ScientificEvidenceBot/1.0 (research provenance; contact: darkmoorltd@gmail.com)"})


def normalize_for_match(value: str) -> str:
    """Whitespace/unicode-normalized text used only for quote verification."""
    value = value.replace("\u00ad", "")
    return re.sub(r"\s+", " ", value).strip()


def verify_quote(quote: str, source_text: str) -> bool:
    if not quote or len(quote.strip()) < 25:
        return False
    return normalize_for_match(quote) in normalize_for_match(source_text)


def _headers() -> dict:
    if not KEY:
        raise RuntimeError("SUPABASE_SERVICE_KEY is not configured")
    return {"apikey": KEY, "Authorization": f"Bearer {KEY}",
            "Content-Type": "application/json", "Prefer": "return=representation"}


def _rest_target(path: str) -> tuple[str, dict]:
    """Map schema-qualified table names to PostgREST's profile headers."""
    if "." in path:
        schema, table = path.split(".", 1)
        if not schema or not table:
            raise ValueError(f"Invalid schema-qualified REST path: {path}")
        return table, {"Accept-Profile": schema, "Content-Profile": schema}
    return path, {}


def db_get(path: str, params: dict | None = None) -> list[dict]:
    table, profile = _rest_target(path)
    headers = {**_headers(), **({"Accept-Profile": profile["Accept-Profile"]} if profile else {})}
    r = SESSION.get(f"{BASE}/rest/v1/{table}", headers=headers, params=params, timeout=30)
    r.raise_for_status()
    return r.json()


def db_patch(path: str, params: dict, payload: dict) -> None:
    table, profile = _rest_target(path)
    headers = {**_headers(), **({"Accept-Profile": profile["Accept-Profile"],
                                 "Content-Profile": profile["Content-Profile"]} if profile else {})}
    r = SESSION.patch(f"{BASE}/rest/v1/{table}", headers=headers, params=params,
                      json=payload, timeout=30)
    r.raise_for_status()


def db_insert(path: str, rows: list[dict]) -> list[dict]:
    if not rows:
        return []
    table, profile = _rest_target(path)
    headers = {**_headers(), **({"Content-Profile": profile["Content-Profile"]} if profile else {})}
    r = SESSION.post(f"{BASE}/rest/v1/{table}", headers=headers, json=rows, timeout=45)
    r.raise_for_status()
    return r.json() if r.content else []

def db_rpc(function_name: str, payload: dict) -> list[dict]:
    r = SESSION.post(f"{BASE}/rest/v1/rpc/{function_name}", headers=_headers(),
                     json=payload, timeout=30)
    r.raise_for_status()
    data = r.json()
    return data if isinstance(data, list) else [data]


def _pubmed_id(url: str | None) -> str | None:
    if not url:
        return None
    m = re.search(r"pubmed\.ncbi\.nlm\.nih\.gov/(\d+)", url)
    return m.group(1) if m else None


def retrieve_source(source: dict) -> tuple[list[dict], str, str]:
    """Return page/section records, retrieval mode and stable SHA-256 fingerprint.

    Only public URLs are fetched. Paywalled publishers are not bypassed. PubMed
    abstracts are a permitted fallback and are explicitly marked abstract_only.
    """
    url = source.get("url")
    if not url:
        raise RuntimeError("Source has no URL; cannot retrieve auditable source text")
    parsed = urlparse(url)
    if parsed.scheme != "https":
        raise RuntimeError("Only HTTPS source URLs are permitted")

    response = SESSION.get(url, timeout=45, allow_redirects=True)
    response.raise_for_status()
    body = response.content
    ctype = response.headers.get("content-type", "").lower()
    if "pdf" in ctype or body[:4] == b"%PDF":
        reader = PdfReader(BytesIO(body))
        pages = []
        for index, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if text:
                pages.append({"text": text, "page_or_section": f"PDF page {index}",
                              "source_url": response.url, "content_type": "application/pdf"})
        if not pages:
            raise RuntimeError("PDF downloaded but no selectable text was extracted (OCR required)")
        return pages, "full_text_pdf", hashlib.sha256(body).hexdigest()

    pmid = _pubmed_id(url)
    if pmid:
        xml_url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
        xml_response = SESSION.get(xml_url, params={"db": "pubmed", "id": pmid, "retmode": "xml"},
                                   timeout=45)
        xml_response.raise_for_status()
        root = ET.fromstring(xml_response.content)
        abstract_parts = [el.text or "" for el in root.findall(".//Abstract/AbstractText")]
        title = " ".join((el.text or "") for el in root.findall(".//ArticleTitle"))
        abstract = " ".join(x for x in abstract_parts if x).strip()
        text = "\n".join(x for x in (title, abstract) if x)
        if not text:
            raise RuntimeError(f"PubMed {pmid} has no retrievable abstract")
        fingerprint = hashlib.sha256(xml_response.content).hexdigest()
        return [{"text": text, "page_or_section": "PubMed title/abstract",
                 "source_url": xml_response.url, "content_type": "application/xml"}], "abstract_only", fingerprint

    if "text/html" in ctype:
        # Extract only content delivered in the public HTML response; never bypass access controls.
        try:
            from bs4 import BeautifulSoup
        except ImportError as exc:
            raise RuntimeError("beautifulsoup4 is required for public HTML source extraction") from exc
        soup = BeautifulSoup(body, "html.parser")
        for tag in soup(["script", "style", "noscript", "nav", "footer", "form", "aside"]):
            tag.decompose()
        root = soup.find("article") or soup.find("main") or soup.body or soup
        page_text = root.get_text(" ", strip=True)
        lower_text = page_text.lower()
        paywall_markers = ("subscribe to read", "purchase this article", "institutional access",
                           "sign in to access this", "access through your institution")
        if len(page_text) < 500 or any(marker in lower_text for marker in paywall_markers):
            raise RuntimeError("HTML response appears to be a login/paywall shell or contains too little source text")
        sections = []
        current_heading = "Public HTML article text"
        current_parts = []
        for node in root.find_all(["h1", "h2", "h3", "p", "li"]):
            value = node.get_text(" ", strip=True)
            if not value:
                continue
            if node.name in ("h1", "h2", "h3"):
                if current_parts:
                    section_text = "\n".join(current_parts).strip()
                    if len(section_text) >= 25:
                        sections.append({"text": section_text, "page_or_section": current_heading,
                                         "source_url": response.url, "content_type": "text/html"})
                current_heading, current_parts = value[:240], []
            else:
                current_parts.append(value)
        if current_parts:
            section_text = "\n".join(current_parts).strip()
            if len(section_text) >= 25:
                sections.append({"text": section_text, "page_or_section": current_heading,
                                 "source_url": response.url, "content_type": "text/html"})
        if not sections:
            raise RuntimeError("Public HTML page contained no extractable article sections")
        return sections, "public_html_article", hashlib.sha256(body).hexdigest()

    raise RuntimeError(f"Unsupported source response content-type: {ctype or 'unknown'}")


def build_prompt(source: dict, sections: list[dict]) -> str:
    material = "\n\n".join(
        f"[{s['page_or_section']}]\n{s['text']}" for s in sections
    )
    return f"""Extract only explicit scientific claims from this source. Return JSON object
{{"claims":[...]}}. Do not use outside knowledge or infer missing values.
For veterinary/poultry sources, explicitly capture the named host species (do not generalize chicken findings to ducks, turkeys, geese or quail), disease/pathogen identity, clinical signs, transmission route, epidemiological context, and laboratory diagnostic method only when stated. Distinguish clinical signs from confirmed diagnosis and do not infer transmission from co-occurrence.
Each claim must contain:
claim_type (one of {sorted(CLAIM_TYPES)}), claim_text, structured_value (object),
population (object), geography (object), life_stage (string|null),
sample_matrix (string|null), study_design (string|null), sample_size (integer|null),
estimate_type (string|null), estimate_value/lower/upper (number|null),
estimate_unit (string|null), exact_passage (verbatim contiguous quotation),
page_or_section (exact label), extraction_confidence (0..1).
For diagnostic performance distinguish analytical from diagnostic sensitivity/specificity;
never invent sensitivity, specificity, confidence intervals, sample sizes, thresholds or units.
For water thresholds preserve species, life stage, water system, parameter form (e.g. TAN vs
unionized NH3), units, temperature/pH context and whether value is optimal, observed,
tolerance or toxicity. If not stated, leave null. Do not produce recommendations.
Source title: {source.get('title')}
DOI: {source.get('doi')}
Source type: {source.get('source_type')}
Retrieved material (only this material is evidence):
{material}
"""


def call_extractor(source: dict, sections: list[dict]) -> list[dict]:
    if not GROQ_KEY:
        raise RuntimeError("GROQ_API_KEY is not configured; extraction cannot run")
    prompt = build_prompt(source, sections)
    r = SESSION.post("https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {GROQ_KEY}", "Content-Type": "application/json"},
        json={"model": MODEL, "temperature": 0, "response_format": {"type": "json_object"},
              "messages": [
                  {"role": "system", "content": "You are a scientific evidence extraction system. Output JSON only. Never fabricate quotations or numerical results."},
                  {"role": "user", "content": prompt}],
              "max_tokens": 6000}, timeout=120)
    r.raise_for_status()
    payload = r.json()
    result = json.loads(payload["choices"][0]["message"]["content"])
    claims = result.get("claims")
    if not isinstance(claims, list):
        raise ValueError("Model response missing claims array")
    return claims


def validate_and_map_claims(source_id: str, job_id: str, claims: list[dict],
                            sections: list[dict]) -> list[dict]:
    rows = []
    for claim in claims:
        if claim.get("claim_type") not in CLAIM_TYPES:
            continue
        quote = str(claim.get("exact_passage") or "").strip()
        # Verify within one actual page/section and resolve provenance ourselves.
        matching_sections = [s for s in sections if verify_quote(quote, s["text"])]
        if not matching_sections:
            continue
        page_ref = (matching_sections[0].get("page_or_section")
                    if len(matching_sections) == 1 else None)
        confidence = claim.get("extraction_confidence")
        try:
            confidence = max(0.0, min(1.0, float(confidence))) if confidence is not None else None
        except (TypeError, ValueError):
            confidence = None
        rows.append({
            "source_id": source_id, "job_id": job_id,
            "claim_type": claim["claim_type"],
            "claim_text": str(claim.get("claim_text") or "").strip()[:12000],
            "structured_value": claim.get("structured_value") if isinstance(claim.get("structured_value"), dict) else {},
            "population": claim.get("population") if isinstance(claim.get("population"), dict) else {},
            "geography": claim.get("geography") if isinstance(claim.get("geography"), dict) else {},
            "life_stage": claim.get("life_stage"), "sample_matrix": claim.get("sample_matrix"),
            "study_design": claim.get("study_design"),
            "sample_size": claim.get("sample_size") if isinstance(claim.get("sample_size"), int) else None,
            "estimate_type": claim.get("estimate_type"),
            "estimate_value": claim.get("estimate_value") if isinstance(claim.get("estimate_value"), (int, float)) else None,
            "estimate_lower": claim.get("estimate_lower") if isinstance(claim.get("estimate_lower"), (int, float)) else None,
            "estimate_upper": claim.get("estimate_upper") if isinstance(claim.get("estimate_upper"), (int, float)) else None,
            "estimate_unit": claim.get("estimate_unit"),
            "exact_passage": quote, "page_or_section": page_ref,
            "extraction_confidence": confidence,
            "evidence_strength": "unassessed",
            "verification_status": "needs_review",
        })
    return rows


def process_job(job: dict) -> dict:
    job_id, source_id = job["id"], job["source_id"]
    db_rpc("gaia_worker_update_job", {"p_job_id": job_id, "p_payload":
           {"status": "processing", "model_name": MODEL, "prompt_version": PROMPT_VERSION,
            "error_message": None}})
    try:
        sources = db_rpc("gaia_worker_get_source", {"p_source_id": source_id})
        if not sources or not isinstance(sources[0], dict):
            raise RuntimeError("Referenced source record does not exist")
        source = sources[0]
        if source.get("verification_status") != "verified":
            db_rpc("gaia_worker_update_job", {"p_job_id": job_id, "p_payload":
                   {"status": "queued",
                    "error_message": "Blocked: source has not passed GAIA source verification."}})
            return {"job_id": job_id, "status": "skipped_unverified_source"}
        sections, retrieval_mode, fingerprint = retrieve_source(source)
        extracted = call_extractor(source, sections)
        rows = validate_and_map_claims(source_id, job_id, extracted, sections)
        # Make retries idempotent: preserve existing verified passages for this job
        # and only insert genuinely new exact quotations.
        existing = db_rpc("gaia_worker_get_claim_quotes", {"p_job_id": job_id})
        existing_quotes = {item.get("exact_passage") for item in existing if isinstance(item, dict)}
        rows = [row for row in rows if row["exact_passage"] not in existing_quotes]
        # A source with no verifiable claims is a successful extraction with zero claims;
        # it is not permission to synthesize claims from its abstract/metadata.
        db_rpc("gaia_worker_insert_claims", {"p_rows": rows})
        db_rpc("gaia_worker_update_job", {"p_job_id": job_id, "p_payload":
               {"status": "extracted", "document_fingerprint": fingerprint,
                "source_fingerprint": fingerprint, "retrieval_mode": retrieval_mode,
                "retrieved_url": sections[0].get("source_url") or source.get("url"),
                "retrieved_content_type": sections[0].get("content_type"),
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
                "model_name": f"{MODEL}:{retrieval_mode}", "prompt_version": PROMPT_VERSION,
                "completed_at": datetime.now(timezone.utc).isoformat(), "error_message": None}})
        return {"job_id": job_id, "status": "extracted", "retrieval_mode": retrieval_mode,
                "claims_proposed": len(rows), "claims_rejected_quote_check": len(extracted)-len(rows)}
    except Exception as exc:
        db_rpc("gaia_worker_update_job", {"p_job_id": job_id, "p_payload":
               {"status": "failed", "error_message": str(exc)[:2000],
                "completed_at": datetime.now(timezone.utc).isoformat()}})
        return {"job_id": job_id, "status": "failed", "error": str(exc)[:300]}


def run(limit: int = 10, source_ids: list[str] | None = None) -> list[dict]:
    # Atomic SKIP LOCKED claim prevents two worker processes from extracting
    # the same queued job concurrently. Both claim RPCs are service_role-only.
    if source_ids:
        validated_ids = [str(UUID(value)) for value in source_ids]
        jobs = db_rpc("claim_gaia_evidence_jobs_for_sources",
                      {"p_source_ids": validated_ids, "p_limit": limit})
    else:
        jobs = db_rpc("claim_gaia_evidence_extraction_jobs", {"p_limit": limit})
    results = []
    for job in jobs:
        results.append(process_job(job))
        time.sleep(0.25)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--source-ids", type=str, default="",
                        help="Optional comma-separated source UUIDs to process without claiming unrelated jobs")
    args = parser.parse_args()
    source_ids = [item.strip() for item in args.source_ids.split(",") if item.strip()]
    output = run(max(1, min(args.limit, 50)), source_ids=source_ids or None)
    print(json.dumps({"processed": len(output), "results": output}, indent=2))
    sys.exit(1 if any(x["status"] == "failed" for x in output) else 0)
