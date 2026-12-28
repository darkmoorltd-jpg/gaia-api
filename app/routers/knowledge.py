"""GAIA Knowledge Engine API — ingest, ask, compare, graph."""
import os, time, json, hashlib
from datetime import datetime
from typing import Optional, List, Dict
from fastapi import APIRouter, HTTPException, Header, Request
import requests

from app.services.auth import verify_supabase_token
from app.services.knowledge_extractor import (
    extract_text, chunk_text, is_supported, SUPPORTED_MIMES, UNSUPPORTED_MIMES
)
from app.services.knowledge_embedder import (
    embed_texts, content_hash, estimate_embedding_cost
)

router = APIRouter()

SUPABASE_URL = os.environ.get("SUPABASE_URL", "https://pxvtvuwlpzwlkdoxjrep.supabase.co")
SUPABASE_SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
GROQ_MODEL = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")

HEADERS = {
    "apikey": SUPABASE_SERVICE_KEY,
    "Authorization": "Bearer " + SUPABASE_SERVICE_KEY,
    "Content-Type": "application/json",
    "Prefer": "return=representation",
}


def _get_user(authorization: str):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Bearer token")
    token = authorization.split(" ", 1)[1]
    try:
        return verify_supabase_token(token)
    except Exception as e:
        raise HTTPException(401, "Invalid token: " + str(e))


def _supa_get(path: str, params: dict = None):
    r = requests.get(SUPABASE_URL + path, headers=HEADERS, params=params or {}, timeout=30)
    return r.json() if r.content else []


def _supa_post(path: str, data):
    r = requests.post(SUPABASE_URL + path, headers=HEADERS, json=data, timeout=30)
    return r.json() if r.content else []


def _supa_patch(path: str, data):
    r = requests.patch(SUPABASE_URL + path, headers=HEADERS, json=data, timeout=30)
    return r.json() if r.content else []


def _supa_delete(path: str):
    requests.delete(SUPABASE_URL + path, headers=HEADERS, timeout=30)


def _download_from_storage(path: str, bucket: str = "knowledge-files") -> bytes:
    """Download a file from Supabase Storage.
    path = object key, e.g. "<user_id>/<timestamp>-<filename>".
    The bucket is prepended automatically unless it's already part of path.
    """
    path = path.lstrip("/")
    # Guard against double-bucket: if path already starts with "knowledge-files/", don't prepend
    if path.startswith(bucket + "/"):
        full_path = path
    else:
        full_path = f"{bucket}/{path}"
    url = f"{SUPABASE_URL}/storage/v1/object/{full_path}"
    r = requests.get(url, headers={
        "apikey": SUPABASE_SERVICE_KEY,
        "Authorization": "Bearer " + SUPABASE_SERVICE_KEY,
    }, timeout=120)
    if r.status_code != 200:
        print(f"[storage] FAIL bucket={bucket} path={path} status={r.status_code} body={r.text[:300]}", flush=True)
        raise HTTPException(500, f"Storage download failed: {r.status_code} — {r.text[:200]}")
    return r.content


# ═══════════════════════════════════════════════════════════
# INGEST
# ═══════════════════════════════════════════════════════════
@router.post("/knowledge/ingest")
async def knowledge_ingest(request: Request, authorization: str = Header(None)):
    user = _get_user(authorization)
    user_id = user["sub"]
    body = await request.json()
    doc_id = body.get("document_id")
    if not doc_id:
        raise HTTPException(400, "document_id required")

    docs = _supa_get(f"/rest/v1/knowledge_documents?id=eq.{doc_id}&select=*")
    if not docs:
        raise HTTPException(404, "Document not found")
    doc = docs[0]
    if doc["user_id"] != user_id:
        raise HTTPException(403, "Not your document")
    if doc["status"] in ("chunking", "embedding", "ready"):
        return {"ok": True, "status": doc["status"], "skipped": "already processed"}

    started_at = datetime.utcnow().isoformat()
    _supa_patch(f"/rest/v1/knowledge_documents?id=eq.{doc_id}", {
        "status": "extracting",
        "processing_started_at": started_at,
        "extraction_error": None,
    })

    try:
        ok, fmt_or_err = is_supported(doc.get("mime_type", ""), doc.get("filename", ""))
        if not ok:
            raise RuntimeError(fmt_or_err)
        fmt = fmt_or_err

        file_path = doc["file_path"]
        bucket = doc.get("storage_bucket") or doc.get("bucket") or "knowledge-files"
        contents = _download_from_storage(file_path, bucket)
        if len(contents) > 50 * 1024 * 1024:
            raise RuntimeError("File too large (>50 MB)")

        extracted = extract_text(contents, fmt, doc.get("filename", ""), mime=doc.get("mime_type", ""))
        if not extracted:
            raise RuntimeError("No text could be extracted from this file")

        _supa_patch(f"/rest/v1/knowledge_documents?id=eq.{doc_id}", {"status": "chunking"})
        chunks = chunk_text(extracted, target_tokens=800, overlap_tokens=100)
        if not chunks:
            raise RuntimeError("No chunks produced")

        _supa_delete(f"/rest/v1/knowledge_chunks?document_id=eq.{doc_id}")

        _supa_patch(f"/rest/v1/knowledge_documents?id=eq.{doc_id}", {"status": "embedding"})
        texts = [c["content"] for c in chunks]
        total_tokens = sum(c["tokens"] for c in chunks)
        embeddings = embed_texts(texts, input_type="search_document")
        if len(embeddings) != len(chunks):
            raise RuntimeError(f"Embedding count mismatch: {len(embeddings)} vs {len(chunks)}")

        rows = []
        for i, (c, emb) in enumerate(zip(chunks, embeddings)):
            rows.append({
                "document_id": doc_id,
                "chunk_index": i,
                "content": c["content"],
                "content_tokens": c["tokens"],
                "heading_path": c.get("heading_path") or [],
                "page_number": c.get("page"),
                "start_char": c.get("start_char"),
                "end_char": c.get("end_char"),
                "metadata": c.get("metadata") or {},
                "embedding": emb,
                "content_hash": content_hash(c["content"]),
            })

        for i in range(0, len(rows), 200):
            _supa_post("/rest/v1/knowledge_chunks", rows[i:i+200])

        # Detect media type from chunk metadata
        first_meta = chunks[0].get("metadata", {}) if chunks else {}
        src_type = first_meta.get("source_type", "")
        if "audio" in src_type or "video" in src_type:
            media_type = "video" if fmt == "video" else "audio"
        elif "image" in src_type:
            media_type = "image"
        else:
            media_type = "document"

        completed_at = datetime.utcnow().isoformat()
        _supa_patch(f"/rest/v1/knowledge_documents?id=eq.{doc_id}", {
            "status": "ready",
            "total_chunks": len(chunks),
            "total_tokens": total_tokens,
            "word_count": sum(len(c["content"].split()) for c in chunks),
            "processing_completed_at": completed_at,
            "extraction_error": None,
            "media_type": media_type,
        })

        cost_est = estimate_embedding_cost(total_tokens)
        return {
            "ok": True,
            "status": "ready",
            "chunks": len(chunks),
            "tokens": total_tokens,
            "media_type": media_type,
            "cost_estimate_usd": round(cost_est, 4),
        }

    except Exception as e:
        err = str(e)[:500]
        _supa_patch(f"/rest/v1/knowledge_documents?id=eq.{doc_id}", {
            "status": "failed",
            "extraction_error": err,
            "processing_completed_at": datetime.utcnow().isoformat(),
        })
        raise HTTPException(400, err)


# ═══════════════════════════════════════════════════════════
# ASK — RAG with citations
# ═══════════════════════════════════════════════════════════
@router.post("/knowledge/ask")
async def knowledge_ask(request: Request, authorization: str = Header(None)):
    user = _get_user(authorization)
    user_id = user["sub"]
    body = await request.json()
    question = (body.get("question") or "").strip()
    if not question:
        raise HTTPException(400, "question required")

    document_ids = body.get("document_ids") or []
    top_k = int(body.get("top_k") or 8)
    min_similarity = float(body.get("min_similarity") or 0.65)
    language_codes = {
        "en": "English", "ha": "Hausa", "yo": "Yoruba", "ig": "Igbo",
        "pcm": "Nigerian Pidgin", "fr": "French", "sw": "Kiswahili",
    }
    requested_language = str(body.get("language") or "en").lower().split("-")[0]
    response_language = language_codes.get(requested_language, "English")
    t_start = time.time()

    try:
        q_embedding = embed_texts([question], input_type="search_query")[0]
    except Exception as e:
        raise HTTPException(500, f"Embedding failed: {e}")

    r = requests.post(
        SUPABASE_URL + "/rest/v1/rpc/knowledge_search_chunks",
        headers=HEADERS,
        json={
            "p_query_embedding": q_embedding,
            "p_document_ids": document_ids if document_ids else None,
            "p_user_id": user_id,
            "p_limit": top_k,
            "p_min_similarity": min_similarity,
        },
        timeout=30,
    )
    if r.status_code != 200:
        raise HTTPException(500, f"Search failed: {r.text[:200]}")
    hits = r.json() or []

    if not hits:
        return {
            "ok": True,
            "answer": "I don't have enough information in your uploaded documents to answer this question. Try uploading relevant documents first, or rephrase your question.",
            "citations": [], "confidence": 0.0, "found": 0,
        }

    context_blocks, citations = [], []
    for i, hit in enumerate(hits):
        doc_title = hit.get("document_title", "Untitled")
        page = hit.get("page_number")
        page_ref = f" (page {page})" if page else ""
        citation_id = i + 1
        context_blocks.append(f"[SOURCE {citation_id}] {doc_title}{page_ref}\n{hit['content']}")
        citations.append({
            "id": citation_id,
            "chunk_id": hit.get("chunk_id"),
            "document_id": hit.get("document_id"),
            "document_title": doc_title,
            "page": page,
            "quote": hit["content"][:200],
            "similarity": round(float(hit.get("similarity", 0)), 3),
        })

    context_text = "\n\n---\n\n".join(context_blocks)

    system_prompt = f"""You are GAIA, an expert agricultural advisor answering questions based ONLY on the provided source documents.
Respond in {response_language}, using natural conversational language suitable for a local farmer. Do not translate technical names inaccurately.

RULES:
- Answer strictly using the information from the [SOURCE N] blocks below.
- Cite sources inline using [1], [2], etc. referencing the source numbers.
- If the sources don't contain enough information to answer confidently, say so explicitly.
- Never invent facts, numbers, or scientific findings that aren't in the sources.
- Preserve exact figures, dates, species names, chemical names, and dosages from sources.
- Be direct and useful. Farmers need actionable answers."""

    user_prompt = f"""SOURCE DOCUMENTS:
{context_text}

QUESTION: {question}

Answer based only on the sources above. Include [N] citations."""

    if not GROQ_API_KEY:
        raise HTTPException(500, "GROQ_API_KEY not configured")

    groq_resp = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"},
        json={
            "model": GROQ_MODEL,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.2, "max_tokens": 1200,
        },
        timeout=60,
    )
    if groq_resp.status_code != 200:
        raise HTTPException(500, f"LLM error: {groq_resp.text[:200]}")

    answer = groq_resp.json()["choices"][0]["message"]["content"].strip()
    latency_ms = int((time.time() - t_start) * 1000)
    confidence = round(sum(float(h.get("similarity", 0)) for h in hits) / len(hits), 3)

    try:
        _supa_post("/rest/v1/knowledge_queries", {
            "user_id": user_id,
            "document_ids": [h["document_id"] for h in hits],
            "query_text": question,
            "answer_text": answer,
            "answer_citations": citations,
            "confidence": confidence,
            "latency_ms": latency_ms,
            "model_used": GROQ_MODEL,
        })
    except Exception:
        pass

    return {
        "ok": True,
        "answer": answer,
        "citations": citations,
        "confidence": confidence,
        "found": len(hits),
        "latency_ms": latency_ms,
    }


# ═══════════════════════════════════════════════════════════
# STATUS
# ═══════════════════════════════════════════════════════════
@router.get("/knowledge/status/{doc_id}")
async def knowledge_status(doc_id: str, authorization: str = Header(None)):
    user = _get_user(authorization)
    user_id = user["sub"]
    docs = _supa_get(
        f"/rest/v1/knowledge_documents?id=eq.{doc_id}&select=id,status,total_chunks,total_tokens,extraction_error,processing_started_at,processing_completed_at,user_id"
    )
    if not docs:
        raise HTTPException(404, "Not found")
    doc = docs[0]
    if doc["user_id"] != user_id:
        raise HTTPException(403, "Not yours")
    return {
        "id": doc["id"],
        "status": doc["status"],
        "chunks": doc.get("total_chunks", 0),
        "tokens": doc.get("total_tokens", 0),
        "error": doc.get("extraction_error"),
        "started_at": doc.get("processing_started_at"),
        "completed_at": doc.get("processing_completed_at"),
    }


# ═══════════════════════════════════════════════════════════
# FORMATS
# ═══════════════════════════════════════════════════════════
@router.get("/knowledge/formats")
async def knowledge_formats():
    return {
        "supported": list(SUPPORTED_MIMES.keys()),
        "unsupported": UNSUPPORTED_MIMES,
        "max_file_size_mb": 50,
    }


# ═══════════════════════════════════════════════════════════
# COMPARE — cross-document comparison
# ═══════════════════════════════════════════════════════════
@router.post("/knowledge/compare")
async def knowledge_compare(request: Request, authorization: str = Header(None)):
    user = _get_user(authorization)
    user_id = user["sub"]
    body = await request.json()
    question = (body.get("question") or "").strip()
    document_ids = body.get("document_ids") or []
    collection_id = body.get("collection_id")

    if not question:
        raise HTTPException(400, "question required")

    if collection_id:
        docs_in_col = _supa_get(
            f"/rest/v1/knowledge_collection_docs?collection_id=eq.{collection_id}&select=document_id"
        )
        document_ids = [d["document_id"] for d in docs_in_col]

    if not document_ids:
        raise HTTPException(400, "provide document_ids or collection_id")
    if len(document_ids) < 2:
        raise HTTPException(400, "comparison needs at least 2 documents")

    t_start = time.time()
    try:
        q_embedding = embed_texts([question], input_type="search_query")[0]
    except Exception as e:
        raise HTTPException(500, f"Embedding failed: {e}")

    r = requests.post(
        SUPABASE_URL + "/rest/v1/rpc/knowledge_search_chunks",
        headers=HEADERS,
        json={
            "p_query_embedding": q_embedding,
            "p_document_ids": document_ids,
            "p_user_id": user_id,
            "p_limit": 30,
            "p_min_similarity": 0.55,
        },
        timeout=30,
    )
    hits = r.json() or []
    if not hits:
        return {
            "ok": True,
            "answer": "No relevant content found in the selected documents.",
            "citations": [], "documents_compared": 0,
        }

    by_doc = {}
    for hit in hits:
        did = hit["document_id"]
        if did not in by_doc:
            by_doc[did] = {"title": hit["document_title"], "chunks": []}
        by_doc[did]["chunks"].append(hit)

    context_blocks = []
    for i, (did, data) in enumerate(by_doc.items(), start=1):
        context_blocks.append(f"=== DOCUMENT {i}: {data['title']} ===")
        for chunk in data["chunks"][:4]:
            page_ref = f" (p.{chunk.get('page_number')})" if chunk.get("page_number") else ""
            context_blocks.append(f"[DOC {i}{page_ref}]\n{chunk['content']}")
        context_blocks.append("")

    prompt = f"""You are comparing findings across {len(by_doc)} documents about the same question.

QUESTION: {question}

Compare what each document says. Structure your answer:

1. **Per-document summary** — for each document, what does it say about this question? (Use [DOC N] citations)
2. **Points of agreement** — where do documents agree?
3. **Points of disagreement** — where do they contradict or differ?
4. **Overall synthesis** — what's the combined answer? Who is more credible and why?
5. **Confidence** — how confident are you in this synthesis?

RULES:
- Cite with [DOC N] inline
- Preserve exact figures, species names, chemicals
- If a document doesn't address the question, say so
- Never invent content not in the sources

DOCUMENTS:
{chr(10).join(context_blocks)}"""

    groq_resp = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"},
        json={
            "model": GROQ_MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.2, "max_tokens": 2500,
        },
        timeout=90,
    )
    if groq_resp.status_code != 200:
        raise HTTPException(500, f"LLM error: {groq_resp.text[:200]}")

    answer = groq_resp.json()["choices"][0]["message"]["content"].strip()
    citations = [
        {
            "id": i,
            "document_id": did,
            "document_title": data["title"],
            "chunk_count": len(data["chunks"]),
        }
        for i, (did, data) in enumerate(by_doc.items(), start=1)
    ]
    latency_ms = int((time.time() - t_start) * 1000)

    try:
        _supa_post("/rest/v1/knowledge_queries", {
            "user_id": user_id,
            "document_ids": list(by_doc.keys()),
            "query_text": f"[COMPARE] {question}",
            "answer_text": answer,
            "answer_citations": citations,
            "latency_ms": latency_ms,
            "model_used": GROQ_MODEL,
        })
    except Exception:
        pass

    return {
        "ok": True,
        "answer": answer,
        "documents_compared": len(by_doc),
        "citations": citations,
        "latency_ms": latency_ms,
    }


# ═══════════════════════════════════════════════════════════
# GRAPH EXTRACT
# ═══════════════════════════════════════════════════════════
@router.post("/knowledge/graph/extract/{doc_id}")
async def knowledge_graph_extract(doc_id: str, authorization: str = Header(None)):
    from app.services.knowledge_graph import extract_entities_and_relations

    user = _get_user(authorization)
    user_id = user["sub"]

    docs = _supa_get(f"/rest/v1/knowledge_documents?id=eq.{doc_id}&select=id,user_id,status,title")
    if not docs:
        raise HTTPException(404, "Document not found")
    if docs[0]["user_id"] != user_id:
        raise HTTPException(403, "Not your document")
    if docs[0]["status"] != "ready":
        raise HTTPException(400, f"Document not ready (status: {docs[0]['status']})")

    job = _supa_post("/rest/v1/knowledge_graph_jobs", {
        "document_id": doc_id, "user_id": user_id,
        "status": "running", "started_at": datetime.utcnow().isoformat(),
    })
    job_id = job[0]["id"] if isinstance(job, list) and job else None

    try:
        chunks = _supa_get(
            f"/rest/v1/knowledge_chunks?document_id=eq.{doc_id}&select=id,content&order=chunk_index.asc&limit=50"
        )
        if not chunks:
            raise RuntimeError("No chunks found")

        all_entities, all_relations = {}, []
        for chunk in chunks:
            result = extract_entities_and_relations(chunk["content"])
            for e in result.get("entities", []):
                key = f"{e['type']}:{e['name'].lower()}"
                if key not in all_entities:
                    all_entities[key] = {
                        "name": e["name"], "type": e["type"],
                        "description": e.get("description", ""),
                        "confidence": e.get("confidence", 0.7),
                        "mentions": 0,
                    }
                all_entities[key]["mentions"] += 1
            for rel in result.get("relations", []):
                all_relations.append({**rel, "chunk_id": chunk["id"]})

        _supa_delete(f"/rest/v1/knowledge_entities?document_id=eq.{doc_id}")
        _supa_delete(f"/rest/v1/knowledge_relations?document_id=eq.{doc_id}")

        entity_rows = [
            {
                "user_id": user_id, "document_id": doc_id,
                "name": e["name"], "normalized_name": e["name"].lower(),
                "entity_type": e["type"], "description": e["description"],
                "confidence": e["confidence"], "mentions": e["mentions"],
            }
            for e in all_entities.values()
        ]
        if entity_rows:
            _supa_post("/rest/v1/knowledge_entities", entity_rows)

        stored_entities = _supa_get(
            f"/rest/v1/knowledge_entities?document_id=eq.{doc_id}&select=id,normalized_name,entity_type"
        )
        ent_map = {}
        for e in stored_entities:
            ent_map[e["normalized_name"]] = e["id"]
            ent_map[f"{e['normalized_name']}:{e['entity_type']}"] = e["id"]

        rel_rows = []
        for rel in all_relations:
            src_key = (rel.get("source") or "").lower()
            tgt_key = (rel.get("target") or "").lower()
            src_id = ent_map.get(src_key) or ent_map.get(f"{src_key}:{rel.get('source_type', '')}")
            tgt_id = ent_map.get(tgt_key) or ent_map.get(f"{tgt_key}:{rel.get('target_type', '')}")
            if src_id and tgt_id:
                rel_rows.append({
                    "user_id": user_id, "document_id": doc_id,
                    "source_entity_id": src_id, "target_entity_id": tgt_id,
                    "relation_type": rel["relation"], "confidence": rel["confidence"],
                    "chunk_id": rel.get("chunk_id"),
                })
        if rel_rows:
            _supa_post("/rest/v1/knowledge_relations", rel_rows)

        if job_id:
            _supa_patch(f"/rest/v1/knowledge_graph_jobs?id=eq.{job_id}", {
                "status": "completed",
                "entities_extracted": len(entity_rows),
                "relations_extracted": len(rel_rows),
                "completed_at": datetime.utcnow().isoformat(),
            })

        return {"ok": True, "entities": len(entity_rows), "relations": len(rel_rows)}

    except Exception as e:
        err = str(e)[:400]
        if job_id:
            _supa_patch(f"/rest/v1/knowledge_graph_jobs?id=eq.{job_id}", {
                "status": "failed", "error_message": err,
                "completed_at": datetime.utcnow().isoformat(),
            })
        raise HTTPException(400, err)


# ═══════════════════════════════════════════════════════════
# GRAPH GET
# ═══════════════════════════════════════════════════════════
@router.get("/knowledge/graph/{doc_id}")
async def knowledge_graph_get(doc_id: str, authorization: str = Header(None)):
    user = _get_user(authorization)
    user_id = user["sub"]

    docs = _supa_get(f"/rest/v1/knowledge_documents?id=eq.{doc_id}&select=id,user_id")
    if not docs or docs[0]["user_id"] != user_id:
        raise HTTPException(404, "Document not found")

    entities = _supa_get(
        f"/rest/v1/knowledge_entities?document_id=eq.{doc_id}&order=mentions.desc&select=id,name,entity_type,description,mentions,confidence"
    )
    relations = _supa_get(
        f"/rest/v1/knowledge_relations?document_id=eq.{doc_id}&select=id,source_entity_id,target_entity_id,relation_type,confidence"
    )

    ent_by_id = {e["id"]: e for e in entities}
    relations_enriched = []
    for rel in relations:
        s = ent_by_id.get(rel["source_entity_id"])
        t = ent_by_id.get(rel["target_entity_id"])
        if s and t:
            relations_enriched.append({
                "id": rel["id"],
                "source_name": s["name"], "source_type": s["entity_type"],
                "target_name": t["name"], "target_type": t["entity_type"],
                "relation": rel["relation_type"],
                "confidence": rel["confidence"],
            })

    return {"entities": entities, "relations": relations_enriched}
