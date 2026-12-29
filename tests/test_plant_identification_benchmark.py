import pytest
from app.services.plant_identification_benchmark import PlantIdentificationBenchmarkError, evaluate_plant_identification, validate_identification_record

def row(case_id="c1", split="test", task="crop_identification", predictions=None):
    return {"case_id": case_id, "split": split, "task": task, "reference_taxa": ["Zea mays"],
            "predictions": predictions if predictions is not None else [
                {"scientific_name": "Zea mays", "score": 0.83}, {"scientific_name": "Sorghum bicolor", "score": 0.12}],
            "ground_truth_reference_id": "expert-review-1", "ground_truth_status": "multi_expert_consensus"}

def test_top1_topk_coverage_and_selective_accuracy():
    records = [row(), row("c2", predictions=[{"scientific_name": "Sorghum bicolor", "score": 0.8},
                                               {"scientific_name": "Zea mays", "score": 0.1}]), row("c3", predictions=[])]
    result = evaluate_plant_identification(records, top_k=2)
    assert result["cases"] == 3
    assert result["top1_accuracy"] == pytest.approx(1 / 3)
    assert result["top2_accuracy"] == pytest.approx(2 / 3)
    assert result["coverage"] == pytest.approx(2 / 3)
    assert result["selective_top1_accuracy"] == pytest.approx(1 / 2)
    assert result["abstentions"] == 1

def test_only_requested_split_is_scored():
    result = evaluate_plant_identification([row(), row("train-1", split="train",
        predictions=[{"scientific_name": "Sorghum bicolor", "score": 0.9}])])
    assert result["cases"] == 1

def test_weed_task_requires_context():
    with pytest.raises(PlantIdentificationBenchmarkError):
        validate_identification_record(row(task="weed_identification"))

@pytest.mark.parametrize("predictions", [
    [{"scientific_name": "Zea mays", "score": 1.2}],
    [{"scientific_name": "Zea mays", "score": 0.4}, {"scientific_name": "Sorghum bicolor", "score": 0.8}],
    [{"scientific_name": "Zea mays", "score": float("nan")}],
    [{"scientific_name": "Zea mays", "score": 0.8}, {"scientific_name": "Zea mays", "score": 0.7}]])
def test_invalid_rankings_rejected(predictions):
    with pytest.raises(PlantIdentificationBenchmarkError):
        validate_identification_record(row(predictions=predictions))

def test_duplicate_case_ids_rejected():
    with pytest.raises(PlantIdentificationBenchmarkError):
        evaluate_plant_identification([row(), row()])

def test_unreviewed_ground_truth_rejected():
    item = row(); item["ground_truth_status"] = "provider_output"
    with pytest.raises(PlantIdentificationBenchmarkError):
        validate_identification_record(item)
