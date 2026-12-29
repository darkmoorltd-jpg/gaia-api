import copy

import pytest

from app.services.plant_reference_preparation import (
    PlantReferencePreparationError,
    prepare_plant_identification_records,
    validate_plant_reference_label,
)


def label(sample_id="s1", digest="a" * 64, task="plant_identification", groups=None, status="expert_adjudicated"):
    return {
        "schema_version": "gaia.plant-reference-label.v1",
        "sample_id": sample_id,
        "image_sha256": digest,
        "task": task,
        "reference_taxa": ["Zea mays"],
        "ground_truth_reference_id": "taxonomy-record-001",
        "review_status": status,
        "reviewers": [
            {"reviewer_id": "reviewer-1", "role": "botanist", "qualification": "MSc Botany", "reviewed_at": "2026-12-29"}
        ],
        "taxonomy_authority": {
            "name": "Kew Plants of the World Online",
            "record_url": "https://powo.science.kew.org/",
            "accessed_at": "2026-12-29",
        },
        "group_ids": groups or ["source-a", "farm-a", "plant-a", "session-a"],
    }


def run(sample_id="s1", digest="a" * 64, status="success", candidates=None):
    if candidates is None:
        candidates = [{"scientific_name": "Zea mays", "score": 0.83}] if status == "success" else []
    return {
        "sample_id": sample_id, "image_sha256": digest,
        "provider": "hosted-plant-provider", "model_version": "provider-version-recorded",
        "captured_at": "2026-12-29T10:00:00Z",
        "response_status": status, "candidates": candidates,
    }


def test_prepares_joined_records_without_claiming_truth_or_acceptance():
    result = prepare_plant_identification_records(
        [label()], [run()], {"s1": "test"}
    )
    row = result["records"][0]
    assert row["reference_taxa"] == ["Zea mays"]
    assert row["predictions"][0]["scientific_name"] == "Zea mays"
    assert row["image_sha256"] == "a" * 64
    assert result["summary"]["dataset_acceptance"] == "not_performed"
    assert result["summary"]["reviewer_authentication"] == "not_performed"
    assert result["summary"]["split_counts"]["test"] == 1


def test_consensus_requires_two_distinct_reviewers():
    data = label(status="multi_expert_consensus")
    with pytest.raises(PlantReferencePreparationError, match="two distinct"):
        validate_plant_reference_label(data)
    data["reviewers"].append({
        "reviewer_id": "reviewer-2", "role": "taxonomist",
        "qualification": "PhD Plant Taxonomy", "reviewed_at": "2026-12-29"
    })
    assert validate_plant_reference_label(data)["ground_truth_status"] == "multi_expert_consensus"


def test_rejects_provider_image_hash_mismatch_and_unmatched_runs():
    with pytest.raises(PlantReferencePreparationError, match="hash mismatch"):
        prepare_plant_identification_records([label()], [run(digest="b" * 64)], {"s1": "test"})
    with pytest.raises(PlantReferencePreparationError, match="exactly one"):
        prepare_plant_identification_records([label()], [], {"s1": "test"})


def test_rejects_group_leakage_even_when_image_hashes_differ():
    labels = [
        label("s1", "a" * 64, groups=["farm-same", "plant-1"]),
        label("s2", "b" * 64, groups=["farm-same", "plant-2"]),
    ]
    runs = [run("s1", "a" * 64), run("s2", "b" * 64)]
    with pytest.raises(PlantReferencePreparationError, match="Group leakage"):
        prepare_plant_identification_records(labels, runs, {"s1": "train", "s2": "test"})


def test_rejects_weed_label_without_context_and_bad_provider_scores():
    data = label(task="weed_identification")
    with pytest.raises(PlantReferencePreparationError, match="Weed labels"):
        validate_plant_reference_label(data)
    bad = run(candidates=[{"scientific_name": "Zea mays", "score": 83.7}])
    with pytest.raises(PlantReferencePreparationError, match="0 to 1"):
        prepare_plant_identification_records([label()], [bad], {"s1": "test"})


def test_rejects_unreviewed_label_and_provider_taxon_as_ground_truth_shortcut():
    data = label()
    data["review_status"] = "provider_confirmed"
    with pytest.raises(PlantReferencePreparationError, match="approved review"):
        validate_plant_reference_label(data)
    # A provider output without an independently supplied label cannot be admitted.
    with pytest.raises(PlantReferencePreparationError, match="no independent reference"):
        prepare_plant_identification_records([label()], [run("unknown")], {"s1": "test"})
