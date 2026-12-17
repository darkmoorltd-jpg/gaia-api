"""Generate embeddings for knowledge chunks."""
import os, hashlib
from typing import List

EMBEDDING_PROVIDER = os.environ.get('KNOWLEDGE_EMBEDDING_PROVIDER', 'openai')
OPENAI_API_KEY = os.environ.get('OPENAI_API_KEY', '')
EMBEDDING_MODEL = os.environ.get('KNOWLEDGE_EMBEDDING_MODEL', 'text-embedding-3-small')
EMBEDDING_DIMS = int(os.environ.get('KNOWLEDGE_EMBEDDING_DIMS', '1536'))


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode('utf-8')).hexdigest()[:32]


def embed_texts(texts: List[str]) -> List[List[float]]:
    """Embed a list of texts. Batches internally."""
    if not texts:
        return []
    if EMBEDDING_PROVIDER == 'openai':
        return _embed_openai(texts)
    if EMBEDDING_PROVIDER == 'cohere':
        return _embed_cohere(texts)
    if EMBEDDING_PROVIDER == 'voyage':
        return _embed_voyage(texts)
    raise RuntimeError(f"Unknown embedding provider: {EMBEDDING_PROVIDER}")


def _embed_openai(texts: List[str]) -> List[List[float]]:
    if not OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY not set — required for embeddings")
    try:
        from openai import OpenAI
    except ImportError:
        raise RuntimeError("openai package not installed — add to requirements.txt")

    client = OpenAI(api_key=OPENAI_API_KEY)
    BATCH = 100
    results = []
    for i in range(0, len(texts), BATCH):
        batch = texts[i:i+BATCH]
        batch = [t[:30000] for t in batch]
        response = client.embeddings.create(model=EMBEDDING_MODEL, input=batch)
        ordered = sorted(response.data, key=lambda x: x.index)
        for item in ordered:
            results.append(item.embedding)
    return results


def _embed_cohere(texts: List[str]) -> List[List[float]]:
    raise NotImplementedError("Cohere provider — add COHERE_API_KEY + cohere sdk")


def _embed_voyage(texts: List[str]) -> List[List[float]]:
    raise NotImplementedError("Voyage provider — add VOYAGE_API_KEY + voyageai sdk")


def estimate_embedding_cost(token_count: int, provider: str = None) -> float:
    """Rough cost estimate in USD for logging."""
    p = provider or EMBEDDING_PROVIDER
    if p == 'openai':
        return token_count * 0.02 / 1_000_000  # $0.02 / 1M tokens
    return 0.0
