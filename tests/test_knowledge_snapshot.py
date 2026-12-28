import hashlib
import json

from app.services.knowledge_snapshot import attest_knowledge_snapshot


def test_snapshot_hashes_exact_runtime_records():
    records = [
        {"species_id": "a", "morphology": {"leaf": "linear"}},
        {"species_id": "b", "morphology": {"leaf": "ovate"}},
    ]
    result = attest_knowledge_snapshot(
        source="supabase.rpc:weedid_rag_context",
        query_context={"crop_key": "maize", "region_code": "NG-EN"},
        records=records,
        retrieval_succeeded=True,
    )
    canonical = json.dumps(records, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    assert result["status"] == "verified"
    assert result["snapshot_sha256"] == "sha256:" + hashlib.sha256(canonical).hexdigest()
    assert result["record_count"] == 2



def test_string_snapshot_hashes_exact_runtime_prompt_bytes():
    prompt = '[{"species_id": "abc"}]'
    result = attest_knowledge_snapshot(
        source="supabase.rpc:weedid_rag_context",
        query_context={"crop_key": "maize"},
        records=prompt,
        retrieval_succeeded=True,
        record_count=1,
    )
    assert result["snapshot_sha256"] == "sha256:" + hashlib.sha256(prompt.encode("utf-8")).hexdigest()
    assert result["record_count"] == 1
    assert result["serialization"] == "exact UTF-8 runtime prompt bytes"

def test_changed_runtime_records_change_snapshot_hash():
    base = dict(
        source="supabase.rpc:weedid_rag_context",
        query_context={"crop_key": "maize"},
        retrieval_succeeded=True,
    )
    first = attest_knowledge_snapshot(records=[{"id": "1"}], **base)
    second = attest_knowledge_snapshot(records=[{"id": "2"}], **base)
    assert first["snapshot_sha256"] != second["snapshot_sha256"]


def test_failed_retrieval_is_never_marked_verified():
    result = attest_knowledge_snapshot(
        source="supabase.rpc:weedid_rag_context",
        query_context={"crop_key": "maize"},
        records=[],
        retrieval_succeeded=False,
    )
    assert result["status"] == "unverifiable"
    assert result["snapshot_sha256"] is None


def test_empty_successful_payload_is_attested_but_empty():
    result = attest_knowledge_snapshot(
        source="supabase.rpc:weedid_rag_context",
        query_context={},
        records=[],
        retrieval_succeeded=True,
    )
    assert result["status"] == "verified"
    assert result["record_count"] == 0
