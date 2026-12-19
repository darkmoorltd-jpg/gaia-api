# app/services/knowledge_embedder.py — Cohere version
import os
import hashlib
import requests

COHERE_API_KEY = os.environ.get("COHERE_API_KEY", "")
COHERE_URL = "https://api.cohere.com/v2/embed"
COHERE_MODEL = os.environ.get("COHERE_EMBED_MODEL", "embed-multilingual-v3.0")
COHERE_DIM = 1024
COHERE_PRICE_PER_M = 0.10


def _headers():
    if not COHERE_API_KEY:
        raise RuntimeError("COHERE_API_KEY not set — add it in Render > Environment")
    return {
        "Authorization": f"Bearer {COHERE_API_KEY}",
        "Content-Type": "application/json",
    }


def embed_texts(texts, input_type="search_document"):
    """Embed a list of texts using Cohere.

    input_type is REQUIRED:
      - "search_document" for documents being indexed
      - "search_query"    for questions searching the index
    """
    if not texts:
        return []
    if not COHERE_API_KEY:
        raise RuntimeError("COHERE_API_KEY not set — add it in Render > Environment")

    out = []
    for i in range(0, len(texts), 96):
        batch = texts[i:i + 96]
        r = requests.post(
            COHERE_URL,
            headers=_headers(),
            json={
                "model": COHERE_MODEL,
                "texts": batch,
                "input_type": input_type,
                "embedding_types": ["float"],
            },
            timeout=60,
        )
        if r.status_code != 200:
            raise RuntimeError(f"Cohere embed failed: {r.status_code} {r.text[:300]}")
        data = r.json()
        vectors = data.get("embeddings", {}).get("float")
        if vectors is None:
            vectors = [d["embedding"] for d in data.get("data", [])]
        out.extend(vectors)

    if len(out) != len(texts):
        raise RuntimeError(f"Cohere returned {len(out)} embeddings for {len(texts)} texts")
    return out


def content_hash(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def estimate_embedding_cost(token_count):
    return (token_count / 1_000_000) * COHERE_PRICE_PER_M
