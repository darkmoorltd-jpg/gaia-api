"""V1 contract for evaluating GAIA's hosted multimodal agricultural vision pipeline."""
from __future__ import annotations
import re
from typing import Any

CONTRACT_VERSION = "gaia.vision-benchmark.v1"
ALLOWED_MODALITIES = {"image", "video_frame_sequence"}
ALLOWED_TASKS = {"plant_identification", "crop_identification", "weed_identification", "visual_observation", "visible_pest_identification", "visible_pest_damage_interpretation", "disease_hypothesis_interpretation", "video_frame_consistency", "agricultural_knowledge_grounding"}
ALLOWED_GROUND_TRUTH = {"expert_adjudicated", "reference_taxonomy_verified", "multi_expert_consensus"}
ALLOWED_PROVIDER_ROLES = {"plant_identification", "vision_interpretation", "gaia_reasoning"}
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")

class VisionBenchmarkContractError(ValueError):
    """Benchmark record violates the GAIA vision benchmark contract."""

def _required_text(value: Any, field: str, maximum: int = 200) -> str:
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > maximum:
        raise VisionBenchmarkContractError(f"{field} must be a non-empty string of at most {maximum} characters")
    return value.strip()

def validate_benchmark_case(case: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(case, dict) or case.get("contract_version") != CONTRACT_VERSION:
        raise VisionBenchmarkContractError("Unsupported benchmark contract version")
    case_id = _required_text(case.get("case_id"), "case_id", 120)
    modality, task = case.get("modality"), case.get("task")
    if modality not in ALLOWED_MODALITIES:
        raise VisionBenchmarkContractError("Unsupported modality")
    if task not in ALLOWED_TASKS:
        raise VisionBenchmarkContractError("Unsupported benchmark task")
    asset = case.get("asset")
    if not isinstance(asset, dict):
        raise VisionBenchmarkContractError("asset must be an object")
    digest = asset.get("sha256")
    if not isinstance(digest, str) or not SHA256_RE.fullmatch(digest):
        raise VisionBenchmarkContractError("asset.sha256 must be a lowercase SHA-256 digest")
    if asset.get("private") is not True:
        raise VisionBenchmarkContractError("Benchmark assets must be access-controlled")
    asset_id = _required_text(asset.get("asset_id"), "asset.asset_id", 160)
    truth = case.get("ground_truth")
    if not isinstance(truth, dict):
        raise VisionBenchmarkContractError("ground_truth must be an object")
    status = truth.get("status")
    if status not in ALLOWED_GROUND_TRUTH:
        raise VisionBenchmarkContractError("Ground truth must have an approved review status")
    reviewers = truth.get("reviewer_count")
    if isinstance(reviewers, bool) or not isinstance(reviewers, int) or reviewers < 1:
        raise VisionBenchmarkContractError("ground_truth.reviewer_count must be a positive integer")
    if status == "multi_expert_consensus" and reviewers < 2:
        raise VisionBenchmarkContractError("Multi-expert consensus requires at least two reviewers")
    reference_id = _required_text(truth.get("reference_id"), "ground_truth.reference_id", 200)
    expected = case.get("expected")
    if not isinstance(expected, dict) or not expected:
        raise VisionBenchmarkContractError("expected must contain task-specific reference outcomes")
    if "provider_output" in expected or "deepseek_output" in expected:
        raise VisionBenchmarkContractError("Provider output cannot be used as ground truth")
    context = case.get("context", {})
    if not isinstance(context, dict):
        raise VisionBenchmarkContractError("context must be an object")
    for key in ("crop", "growth_stage", "country", "region", "capture_device", "lighting"):
        if key in context and context[key] is not None:
            _required_text(context[key], f"context.{key}", 160)
    return {"contract_version": CONTRACT_VERSION, "case_id": case_id, "modality": modality, "task": task,
            "asset": {"asset_id": asset_id, "sha256": digest, "private": True},
            "ground_truth": {"status": status, "reviewer_count": reviewers, "reference_id": reference_id},
            "expected": expected, "context": context}

def validate_provider_run(run: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(run, dict):
        raise VisionBenchmarkContractError("provider run must be an object")
    role = run.get("provider_role")
    if role not in ALLOWED_PROVIDER_ROLES:
        raise VisionBenchmarkContractError("Unsupported provider role")
    provider = _required_text(run.get("provider"), "provider", 100)
    model = _required_text(run.get("model"), "model", 120)
    version = _required_text(run.get("provider_version"), "provider_version", 120)
    prompt_hash = run.get("prompt_sha256")
    if not isinstance(prompt_hash, str) or not SHA256_RE.fullmatch(prompt_hash):
        raise VisionBenchmarkContractError("prompt_sha256 must be a lowercase SHA-256 digest")
    settings = run.get("settings")
    if not isinstance(settings, dict):
        raise VisionBenchmarkContractError("settings must be an object")
    latency = run.get("latency_ms")
    if isinstance(latency, bool) or not isinstance(latency, int) or latency < 0:
        raise VisionBenchmarkContractError("latency_ms must be a non-negative integer")
    outcome = run.get("outcome")
    if outcome not in {"success", "abstained", "provider_error", "invalid_output", "timeout"}:
        raise VisionBenchmarkContractError("Unsupported provider outcome")
    output = run.get("output")
    if outcome in {"success", "abstained"} and not isinstance(output, dict):
        raise VisionBenchmarkContractError("Successful and abstained runs require structured output")
    return {"provider_role": role, "provider": provider, "model": model, "provider_version": version,
            "prompt_sha256": prompt_hash, "settings": settings, "latency_ms": latency, "outcome": outcome,
            "output": output if isinstance(output, dict) else None}
