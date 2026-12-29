"""DeepSeek-assisted research and pre-annotation worker.

This worker only structures supplied, source-backed discovery material and
creates preliminary visual proposals. It does not crawl the web, download
artifacts, decide license eligibility, verify hashes, accept datasets, or
admit models. Search results must come from a separately trusted search
adapter; all candidate URLs are constrained to those supplied results.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

import httpx

from app.services.research_candidate_intake import (
    ResearchIntakeError,
    validate_ai_preannotation,
    validate_research_candidate,
)

DEFAULT_BASE_URL = "https://api.deepseek.com"
DEFAULT_MODEL = "deepseek-flash"
MAX_SEARCH_RESULTS = 30
MAX_RESULT_TEXT = 8000
MAX_IMAGE_BYTES = 15 * 1024 * 1024
SUPPORTED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}


class DeepSeekResearchWorkerError(RuntimeError):
    """Provider, input, or response contract failure."""


def _json_object(content: str) -> dict[str, Any]:
    try:
        value = json.loads(content)
    except (TypeError, json.JSONDecodeError) as exc:
        raise DeepSeekResearchWorkerError("Provider did not return valid JSON") from exc
    if not isinstance(value, dict):
        raise DeepSeekResearchWorkerError("Provider JSON response must be an object")
    return value


class DeepSeekResearchWorker:
    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str = DEFAULT_MODEL,
        base_url: str = DEFAULT_BASE_URL,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.api_key = api_key if api_key is not None else os.getenv("DEEPSEEK_API_KEY")
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.client = client
        if not self.api_key:
            raise DeepSeekResearchWorkerError("DEEPSEEK_API_KEY is not configured")
        if not model.strip():
            raise DeepSeekResearchWorkerError("DeepSeek model identifier is required")

    async def _complete(self, messages: list[dict[str, Any]], *, max_tokens: int = 3000) -> dict[str, Any]:
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0,
            "max_tokens": max_tokens,
            "response_format": {"type": "json_object"},
        }
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        owns_client = self.client is None
        client = self.client or httpx.AsyncClient(timeout=httpx.Timeout(60.0))
        try:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                json=payload,
            )
            response.raise_for_status()
            body = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise DeepSeekResearchWorkerError("DeepSeek request failed") from exc
        finally:
            if owns_client:
                await client.aclose()
        try:
            content = body["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise DeepSeekResearchWorkerError("DeepSeek response is missing message content") from exc
        return _json_object(content)

    async def discover_candidates(self, search_results: list[dict[str, Any]]) -> dict[str, Any]:
        """Extract candidate records only from trusted, supplied search results."""
        if not isinstance(search_results, list) or not 1 <= len(search_results) <= MAX_SEARCH_RESULTS:
            raise DeepSeekResearchWorkerError(f"Provide 1 to {MAX_SEARCH_RESULTS} search results")
        normalized: list[dict[str, str]] = []
        allowed_urls: set[str] = set()
        for index, item in enumerate(search_results):
            if not isinstance(item, dict):
                raise DeepSeekResearchWorkerError(f"Search result {index} must be an object")
            url, title, snippet = item.get("url"), item.get("title"), item.get("snippet")
            if not all(isinstance(v, str) and v.strip() for v in (url, title, snippet)):
                raise DeepSeekResearchWorkerError(f"Search result {index} requires url, title and snippet")
            parsed = urlparse(url)
            if parsed.scheme not in {"https", "http"} or not parsed.netloc:
                raise DeepSeekResearchWorkerError(f"Search result {index} URL is invalid")
            allowed_urls.add(url)
            normalized.append({"url": url, "title": title[:500], "snippet": snippet[:MAX_RESULT_TEXT]})

        prompt = (
            "Extract only agricultural image dataset or visual detector model candidates explicitly evidenced "
            "by the supplied search results. Return JSON with key candidates, an array. Each candidate must "
            "contain kind (dataset or model), name, version_or_release, source_url, declared_license, "
            "license_evidence_url, artifact_format (models only), and evidence_summary. Never invent a URL, "
            "version, license, count, or capability. Use null when the source does not say. A search snippet "
            "is not proof of license eligibility. Do not infer commercial-use permission. Exclude weak or "
            "irrelevant results. source_url and license_evidence_url must be exact URLs copied from input."
        )
        result = await self._complete([
            {"role": "system", "content": prompt},
            {"role": "user", "content": json.dumps(normalized, ensure_ascii=False)},
        ])
        raw = result.get("candidates")
        if not isinstance(raw, list):
            raise DeepSeekResearchWorkerError("Research response must contain a candidates array")

        discovered_at = datetime.now(timezone.utc).isoformat()
        candidates = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            source_url = item.get("source_url")
            if source_url not in allowed_urls:
                continue
            kind = item.get("kind")
            if kind not in {"dataset", "model"}:
                continue
            declared_license = item.get("declared_license")
            license_url = item.get("license_evidence_url")
            if not isinstance(declared_license, str) or not declared_license.strip():
                declared_license = "not stated in supplied source"
            if license_url not in allowed_urls:
                license_url = source_url
            name = item.get("name")
            version = item.get("version_or_release")
            if not isinstance(name, str) or not name.strip() or not isinstance(version, str) or not version.strip():
                continue
            candidate_id = hashlib.sha256(f"{kind}:{source_url}:{name}:{version}".encode()).hexdigest()[:24]
            candidate: dict[str, Any] = {
                "schema_version": "gaia.research-candidate.v1",
                "candidate_id": f"ds-{candidate_id}",
                "kind": kind,
                "name": name[:200],
                "version_or_release": version[:200],
                "source_url": source_url,
                "discovery": {"source": "deepseek", "discovered_at": discovered_at},
                "license": {
                    "declared_license": declared_license[:1000],
                    "evidence_url": license_url,
                    "review_status": "unreviewed",
                },
                "state": "discovered",
                "acceptance_status": "not_accepted",
                "admission_status": "not_admitted",
                "evidence_summary": str(item.get("evidence_summary") or "")[:2000],
            }
            if kind == "model":
                artifact_format = item.get("artifact_format")
                candidate["artifact_format"] = artifact_format if isinstance(artifact_format, str) and artifact_format.strip() else "unknown"
            try:
                validate_research_candidate(candidate)
            except ResearchIntakeError:
                continue
            candidates.append(candidate)
        return {
            "schema_version": "gaia.deepseek-research-discovery.v1",
            "provider": "deepseek",
            "provider_model": self.model,
            "input_result_count": len(normalized),
            "candidate_count": len(candidates),
            "candidates": candidates,
            "limitations": [
                "Candidates are extracted from supplied search results; no web crawling or source-page verification occurred.",
                "License declarations are unreviewed and do not establish commercial-use eligibility.",
                "No dataset has been accepted and no model has been admitted.",
            ],
        }

    async def preannotate_image(
        self,
        image_bytes: bytes,
        *,
        mime_type: str,
        class_ontology: list[str],
        image_context: str = "",
    ) -> dict[str, Any]:
        """Generate proposals only; every result remains pending expert review."""
        if not isinstance(image_bytes, bytes) or not image_bytes or len(image_bytes) > MAX_IMAGE_BYTES:
            raise DeepSeekResearchWorkerError("Image must be non-empty and at most 15 MiB")
        if mime_type not in SUPPORTED_IMAGE_TYPES:
            raise DeepSeekResearchWorkerError("Only JPEG, PNG and WebP images are supported")
        if not isinstance(class_ontology, list) or not class_ontology or len(class_ontology) > 100:
            raise DeepSeekResearchWorkerError("A class ontology of 1 to 100 labels is required")
        if any(not isinstance(label, str) or not label.strip() or len(label) > 100 for label in class_ontology):
            raise DeepSeekResearchWorkerError("Ontology labels must be non-empty strings of at most 100 characters")

        image_digest = hashlib.sha256(image_bytes).hexdigest()
        encoded = base64.b64encode(image_bytes).decode("ascii")
        prompt = (
            "You are producing preliminary bounding-box proposals for an agricultural image annotation queue. "
            "Return JSON with key proposals, an array of objects containing class_name and "
            "bbox_normalized_xyxy [x1,y1,x2,y2] in the original image coordinate system normalized to 0..1. "
            "Use only these exact class labels: " + json.dumps(class_ontology) + ". "
            "Do not diagnose disease, infer causality, infer severity or prevalence, or invent invisible objects. "
            "Omit uncertain or unobservable objects. Boxes should tightly cover visible instances. "
            "These are AI suggestions, never ground truth."
        )
        result = await self._complete([
            {"role": "system", "content": prompt},
            {"role": "user", "content": [
                {"type": "text", "text": f"Context: {image_context[:1000]}"},
                {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{encoded}", "detail": "high"}},
            ]},
        ], max_tokens=4000)
        proposals = result.get("proposals")
        if not isinstance(proposals, list):
            raise DeepSeekResearchWorkerError("Vision response must contain a proposals array")
        annotation = {
            "schema_version": "gaia.ai-preannotation.v1",
            "provider": "deepseek",
            "provider_model": self.model,
            "source_image_sha256": image_digest,
            "review_status": "pending_expert_review",
            "label_status": "provisional",
            "ground_truth": False,
            "proposals": proposals,
        }
        try:
            validated = validate_ai_preannotation(annotation)
        except ResearchIntakeError as exc:
            raise DeepSeekResearchWorkerError(f"Pre-annotation failed GAIA schema validation: {exc}") from exc
        return {
            **annotation,
            "validation": validated,
            "limitations": [
                "AI proposals require qualified human review and adjudication.",
                "Bounding boxes do not establish disease identity, causal organism, severity or prevalence.",
                "The provider's visual coordinates are proposals and must be checked against the original image.",
            ],
        }
