import hashlib

from app.services.model_provenance import model_provenance
from app.services.release_manifest import build_release_manifest, release_manifest_is_valid


def _verified_model(tmp_path, monkeypatch):
    artifact = tmp_path / "weights.bin"
    artifact.write_bytes(b"immutable model bytes")
    digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
    monkeypatch.setenv("GAIA_MODEL_ARTIFACT_SHA256_TEST", digest)
    monkeypatch.setenv("GAIA_MODEL_ARTIFACT_PATH_TEST", str(artifact))
    monkeypatch.setenv("GAIA_MODEL_CONFIG_VERSION_TEST", "cfg-1")
    return model_provenance("test-provider", "model-1",
        "GAIA_MODEL_ARTIFACT_SHA256_TEST", "GAIA_MODEL_CONFIG_VERSION_TEST")


def test_four_layer_manifest_verified_and_deterministic(tmp_path, monkeypatch):
    model = _verified_model(tmp_path, monkeypatch)
    kwargs = dict(
        specialist_id="CropID",
        model_provenance=model,
        knowledge_snapshot=b"active knowledge snapshot v1",
        inference_config={"preprocess": "rgb-v2", "threshold": 0.65},
        evidence_bytes=b"actual uploaded image bytes",
    )
    first = build_release_manifest(**kwargs)
    second = build_release_manifest(**kwargs)
    assert first == second
    assert first["release_status"] == "verified"
    assert first["pipeline_release_fingerprint"].startswith("sha256:")
    assert first["fingerprint_semantics"] == "four-layer-pipeline-release-v1"


def test_missing_knowledge_or_evidence_withholds_release_fingerprint(tmp_path, monkeypatch):
    model = _verified_model(tmp_path, monkeypatch)
    result = build_release_manifest(
        specialist_id="CropID",
        model_provenance=model,
        knowledge_snapshot=None,
        inference_config={"threshold": 0.65},
        evidence_bytes=None,
    )
    assert result["release_status"] == "partial"
    assert result["pipeline_release_fingerprint"] is None
    assert result["components"]["knowledge"]["status"] == "unverifiable"
    assert result["components"]["evidence"]["status"] == "unverifiable"


def test_config_or_knowledge_change_changes_pipeline_fingerprint(tmp_path, monkeypatch):
    model = _verified_model(tmp_path, monkeypatch)
    base = dict(
        specialist_id="CropID",
        model_provenance=model,
        knowledge_snapshot=b"knowledge-v1",
        inference_config={"threshold": 0.65},
        evidence_bytes=b"image",
    )
    original = build_release_manifest(**base)
    changed = build_release_manifest(**{**base, "knowledge_snapshot": b"knowledge-v2"})
    assert original["pipeline_release_fingerprint"] != changed["pipeline_release_fingerprint"]


def test_unverified_model_blocks_verified_pipeline(tmp_path, monkeypatch):
    monkeypatch.delenv("GAIA_MODEL_ARTIFACT_SHA256_TEST", raising=False)
    model = {"status": "unverifiable", "provider": "remote", "model_id": "hosted"}
    result = build_release_manifest(
        specialist_id="CropID",
        model_provenance=model,
        knowledge_snapshot=b"knowledge",
        inference_config={"threshold": 0.65},
        evidence_bytes=b"image",
    )
    assert result["release_status"] == "partial"
    assert result["pipeline_release_fingerprint"] is None
    assert result["components"]["model"]["status"] == "unverifiable"



def test_manifest_validator_checks_composite_digest_and_component_set(tmp_path, monkeypatch):
    model = _verified_model(tmp_path, monkeypatch)
    manifest = build_release_manifest(
        specialist_id="CropID",
        model_provenance=model,
        knowledge_snapshot=b"knowledge",
        inference_config={"provider_model": "plantnet-v2", "threshold": 0.65},
        evidence_bytes=b"image-bytes",
    )
    assert release_manifest_is_valid(manifest)
    tampered = {**manifest, "pipeline_release_fingerprint": "sha256:" + "0" * 64}
    assert not release_manifest_is_valid(tampered)
    missing_layer = {**manifest, "components": {k: v for k, v in manifest["components"].items() if k != "evidence"}}
    assert not release_manifest_is_valid(missing_layer)


def test_empty_successful_knowledge_snapshot_is_a_valid_exact_byte_identity():
    result = build_release_manifest(
        specialist_id="WeedID",
        model_provenance={"status": "unverifiable", "provider": "remote", "model_id": "hosted"},
        knowledge_snapshot=b"",
        inference_config={"provider_model": "deepseek-chat"},
        evidence_bytes=b"image-bytes",
    )
    assert result["components"]["knowledge"]["status"] == "verified"
    assert result["components"]["knowledge"]["identity"]["snapshot_sha256"].startswith("sha256:")
    assert result["release_status"] == "partial"
