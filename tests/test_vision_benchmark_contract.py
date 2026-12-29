import pytest
from app.services.vision_benchmark_contract import CONTRACT_VERSION, VisionBenchmarkContractError, validate_benchmark_case, validate_provider_run

def valid_case():
    return {"contract_version": CONTRACT_VERSION, "case_id": "case-001", "modality": "image", "task": "crop_identification",
            "asset": {"asset_id": "asset-001", "sha256": "a" * 64, "private": True},
            "ground_truth": {"status": "multi_expert_consensus", "reviewer_count": 2, "reference_id": "review-001"},
            "expected": {"accepted_taxa": ["Zea mays"]}, "context": {"country": "Nigeria", "region": "Enugu"}}

def valid_run():
    return {"provider_role": "vision_interpretation", "provider": "hosted_vision_provider", "model": "vision-model-version",
            "provider_version": "provider-api-version", "prompt_sha256": "b" * 64, "settings": {"temperature": 0.1},
            "latency_ms": 1250, "outcome": "success", "output": {"observations": []}}

def test_valid_case_is_normalized():
    assert validate_benchmark_case(valid_case())["ground_truth"]["reviewer_count"] == 2

@pytest.mark.parametrize("change", [
    {"asset": {"asset_id": "asset-001", "sha256": "bad", "private": True}},
    {"asset": {"asset_id": "asset-001", "sha256": "a" * 64, "private": False}},
    {"ground_truth": {"status": "multi_expert_consensus", "reviewer_count": 1, "reference_id": "r1"}},
    {"expected": {"deepseek_output": {"label": "maize"}}}, {"task": "unregistered_task"}])
def test_invalid_case_is_rejected(change):
    case = valid_case(); case.update(change)
    with pytest.raises(VisionBenchmarkContractError): validate_benchmark_case(case)

def test_provider_output_cannot_be_ground_truth():
    case = valid_case()
    case["ground_truth"] = {"status": "provider_output", "reviewer_count": 1, "reference_id": "provider-response"}
    with pytest.raises(VisionBenchmarkContractError): validate_benchmark_case(case)

def test_valid_provider_run_is_normalized():
    assert validate_provider_run(valid_run())["outcome"] == "success"

@pytest.mark.parametrize("field,value", [("provider_role", "detector_weights"), ("prompt_sha256", "bad"),
                                         ("latency_ms", -1), ("outcome", "probably_correct"), ("output", None)])
def test_invalid_provider_run_is_rejected(field, value):
    run = valid_run(); run[field] = value
    with pytest.raises(VisionBenchmarkContractError): validate_provider_run(run)

def test_provider_error_may_have_no_output():
    run = valid_run(); run.update(outcome="provider_error", output=None)
    assert validate_provider_run(run)["output"] is None
