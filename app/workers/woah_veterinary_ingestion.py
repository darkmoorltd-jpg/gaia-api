"""WOAH veterinary evidence adapter.

Fetches only an explicit allowlist of official WOAH pages, extracts visible text,
checks each pending clinical-sign quotation verbatim, and records source fingerprints.
It never creates or approves a scientific claim. Existing claims remain pending until
credential-verified veterinary review.

Run:
  python -m app.workers.woah_veterinary_ingestion          # dry-run
  python -m app.workers.woah_veterinary_ingestion --apply  # persist source audit metadata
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
USER_AGENT = "DarkmoorAI-GAIA-WOAH-Evidence/1.0 (source provenance; veterinary knowledge)"
TIMEOUT = 35
ALLOWED_HOSTS = {"www.woah.org", "woah.org"}

DISEASE_SOURCES = {
    "african_swine_fever": "woah_asf_disease_card_portal_2026",
    "foot_and_mouth_disease": "woah_fmd_disease_page_2026",
    "rabies": "woah_rabies_disease_page_2026",
}


def normalize_text(value: str) -> str:
    value = value.replace("\u00a0", " ").replace("\u2019", "'").replace("\u2018", "'")
    value = value.replace("\u2013", "-").replace("\u2014", "-")
    return re.sub(r"\s+", " ", value).strip().casefold()


def validate_woah_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
        raise ValueError(f"Refusing non-WOAH or non-HTTPS source URL: {url}")


def extract_visible_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for node in soup(["script", "style", "noscript", "svg", "iframe", "nav", "footer"]):
        node.decompose()
    main = soup.find("main") or soup.find("article") or soup.body or soup
    return re.sub(r"\s+", " ", main.get_text(" ", strip=True)).strip()


def quote_is_verbatim(quote: str, source_text: str) -> bool:
    if not quote or len(quote.strip()) < 8:
        return False
    return normalize_text(quote) in normalize_text(source_text)


def fetch_source(url: str, session: requests.Session | None = None) -> dict:
    validate_woah_url(url)
    client = session or requests.Session()
    response = client.get(url, timeout=TIMEOUT, allow_redirects=True,
                          headers={"User-Agent": USER_AGENT, "Accept": "text/html"})
    response.raise_for_status()
    validate_woah_url(response.url)
    content_type = response.headers.get("content-type", "").lower()
    if "text/html" not in content_type:
        raise ValueError(f"Expected HTML, received {content_type or 'unknown'}")
    text = extract_visible_text(response.text)
    if len(text) < 300:
        raise ValueError("WOAH page text is unexpectedly short; refusing to ingest")
    return {
        "url": response.url,
        "text": text,
        "content_type": content_type,
        "checksum": hashlib.sha256(response.content).hexdigest(),
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
    }


def _headers(content_profile: bool = False) -> dict:
    if not KEY:
        raise RuntimeError("SUPABASE_SERVICE_KEY is required")
    headers = {
        "apikey": KEY,
        "Authorization": f"Bearer {KEY}",
        "Accept-Profile": "public",
        "Content-Type": "application/json",
    }
    if content_profile:
        headers["Content-Profile"] = "public"
    return headers


def db_get(table: str, params: dict) -> list[dict]:
    response = requests.get(f"{BASE}/rest/v1/{table}", headers=_headers(),
                            params=params, timeout=TIMEOUT)
    response.raise_for_status()
    return response.json()


def db_patch(table: str, params: dict, payload: dict) -> None:
    headers = _headers(content_profile=True)
    headers["Prefer"] = "return=minimal"
    response = requests.patch(f"{BASE}/rest/v1/{table}", headers=headers,
                               params=params, json=payload, timeout=TIMEOUT)
    response.raise_for_status()


def audit_source(source: dict, claims: list[dict], document: dict) -> dict:
    checked = []
    for claim in claims:
        quote = claim.get("evidence_excerpt") or ""
        checked.append({
            "sign_id": claim["sign_id"],
            "sign_key": claim["sign_key"],
            "review_status": claim["review_status"],
            "quote_present": quote_is_verbatim(quote, document["text"]),
            "quote": quote,
        })
    matched = sum(1 for item in checked if item["quote_present"])
    return {
        "source_key": source["source_key"],
        "source_id": source["source_id"],
        "url": document["url"],
        "checksum": document["checksum"],
        "retrieved_at": document["retrieved_at"],
        "claims_checked": len(checked),
        "claims_quote_verified": matched,
        "claims_quote_mismatch": len(checked) - matched,
        "claims": checked,
    }


def run(apply: bool = False, session: requests.Session | None = None) -> dict:
    sources = db_get(
        "gaia_taxon_sources",
        {"select": "source_id,source_key,source_url,content_checksum,metadata",
         "source_key": "in.(" + ",".join(DISEASE_SOURCES.values()) + ")"},
    )
    by_key = {item["source_key"]: item for item in sources}
    disease_rows = db_get(
        "gaia_vet_diseases",
        {"select": "disease_id,disease_key", "disease_key": "in.(" + ",".join(DISEASE_SOURCES) + ")"},
    )
    diseases = {item["disease_key"]: item["disease_id"] for item in disease_rows}
    results = []

    for disease_key, source_key in DISEASE_SOURCES.items():
        source = by_key.get(source_key)
        disease_id = diseases.get(disease_key)
        if not source or not disease_id:
            results.append({"disease_key": disease_key, "status": "blocked",
                            "reason": "registered source or disease record missing"})
            continue
        document = fetch_source(source["source_url"], session=session)
        claims = db_get(
            "gaia_vet_disease_signs",
            {"select": "sign_id,sign_key,evidence_excerpt,review_status",
             "disease_id": f"eq.{disease_id}", "source_id": f"eq.{source['source_id']}",
             "order": "sign_key.asc"},
        )
        audit = audit_source(source, claims, document)
        audit["status"] = "audited"
        results.append(audit)

        if apply:
            metadata = source.get("metadata") or {}
            metadata = {
                **metadata,
                "last_content_audit": {
                    "adapter": "woah_veterinary_ingestion_v1",
                    "retrieved_at": document["retrieved_at"],
                    "retrieved_url": document["url"],
                    "content_type": document["content_type"],
                    "claims_checked": audit["claims_checked"],
                    "claims_quote_verified": audit["claims_quote_verified"],
                    "claims_quote_mismatch": audit["claims_quote_mismatch"],
                    "claim_approval": "not_performed",
                },
            }
            db_patch("gaia_taxon_sources", {"source_id": f"eq.{source['source_id']}"},
                     {"content_checksum": document["checksum"], "accessed_at": document["retrieved_at"],
                      "metadata": metadata})
    return {"mode": "apply" if apply else "dry_run", "sources": results,
            "claims_checked": sum(x.get("claims_checked", 0) for x in results),
            "claims_quote_verified": sum(x.get("claims_quote_verified", 0) for x in results),
            "claims_quote_mismatch": sum(x.get("claims_quote_mismatch", 0) for x in results),
            "approvals_performed": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true",
                        help="Persist source checksum and audit metadata; never changes claim review status")
    args = parser.parse_args()
    try:
        print(json.dumps(run(apply=args.apply), indent=2, ensure_ascii=False))
    except Exception as exc:
        print(json.dumps({"status": "failed", "error": str(exc)[:1000]}), file=sys.stderr)
        sys.exit(1)
