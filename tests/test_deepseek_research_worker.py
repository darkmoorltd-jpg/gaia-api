import base64
import json

import httpx
import pytest

from app.services.deepseek_research_worker import (
    DeepSeekResearchWorker,
    DeepSeekResearchWorkerError,
)


def mock_client(response_body):
    async def handler(request):
        payload = json.loads(request.content)
        assert payload["model"] == "deepseek-flash"
        return httpx.Response(200, json={
            "choices": [{"message": {"content": json.dumps(response_body)}}]
        })
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


@pytest.mark.asyncio
async def test_discovery_only_accepts_urls_from_supplied_search_results():
    client = mock_client({"candidates": [
        {
            "kind": "dataset",
            "name": "Field images",
            "version_or_release": "v1",
            "source_url": "https://source.example/data",
            "declared_license": "CC BY 4.0",
            "license_evidence_url": "https://source.example/license",
            "evidence_summary": "Dataset page says field images.",
        },
        {
            "kind": "model",
            "name": "Invented model",
            "version_or_release": "v9",
            "source_url": "https://invented.example/model",
            "declared_license": "MIT",
            "license_evidence_url": "https://invented.example/license",
            "artifact_format": "onnx",
        },
    ]})
    worker = DeepSeekResearchWorker(api_key="test", client=client)
    result = await worker.discover_candidates([{
        "url": "https://source.example/data",
        "title": "Field images",
        "snippet": "Dataset page says field images. License: CC BY 4.0.",
    }])
    await client.aclose()
    assert result["candidate_count"] == 1
    assert result["candidates"][0]["license"]["review_status"] == "unreviewed"
    assert result["candidates"][0]["acceptance_status"] == "not_accepted"


@pytest.mark.asyncio
async def test_preannotation_is_bound_to_exact_image_bytes_and_pending_review():
    image = b"fake-image-bytes"
    client = mock_client({"proposals": [
        {"class_name": "leaf", "bbox_normalized_xyxy": [0.1, 0.2, 0.8, 0.9]}
    ]})
    worker = DeepSeekResearchWorker(api_key="test", client=client)
    result = await worker.preannotate_image(
        image,
        mime_type="image/jpeg",
        class_ontology=["leaf", "weed"],
    )
    await client.aclose()
    import hashlib
    assert result["source_image_sha256"] == hashlib.sha256(image).hexdigest()
    assert result["review_status"] == "pending_expert_review"
    assert result["ground_truth"] is False


@pytest.mark.asyncio
async def test_invalid_provider_geometry_fails_closed():
    client = mock_client({"proposals": [
        {"class_name": "leaf", "bbox_normalized_xyxy": [0.8, 0.2, 0.1, 0.9]}
    ]})
    worker = DeepSeekResearchWorker(api_key="test", client=client)
    with pytest.raises(DeepSeekResearchWorkerError, match="schema validation"):
        await worker.preannotate_image(b"image", mime_type="image/jpeg", class_ontology=["leaf"])
    await client.aclose()


def test_worker_requires_api_key():
    with pytest.raises(DeepSeekResearchWorkerError, match="DEEPSEEK_API_KEY"):
        DeepSeekResearchWorker(api_key="")
