"""Offline evaluation metrics for GAIA plant-identification provider outputs."""
from __future__ import annotations
import math
from collections import defaultdict
from typing import Any
import re

class PlantIdentificationBenchmarkError(ValueError):
    """Invalid plant-identification benchmark input."""

NAME_RE = re.compile(r"^[A-Z][a-z-]+(?: [a-z][a-z-]+){1,3}$")

def _taxon(value: Any, field: str) -> str:
    if not isinstance(value, str) or not NAME_RE.fullmatch(value.strip()):
        raise PlantIdentificationBenchmarkError(f"{field} must be a binomial or infraspecific scientific name")
    return " ".join(value.strip().split())

def _score(value: Any, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise PlantIdentificationBenchmarkError(f"{field} must be numeric")
    result = float(value)
    if not math.isfinite(result) or not 0 <= result <= 1:
        raise PlantIdentificationBenchmarkError(f"{field} must be between 0 and 1")
    return result

def validate_identification_record(record: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(record, dict):
        raise PlantIdentificationBenchmarkError("record must be an object")
    case_id = record.get("case_id")
    if not isinstance(case_id, str) or not case_id.strip():
        raise PlantIdentificationBenchmarkError("case_id is required")
    split, task = record.get("split"), record.get("task")
    if split not in {"train", "validation", "test"}:
        raise PlantIdentificationBenchmarkError("split must be train, validation or test")
    if task not in {"plant_identification", "crop_identification", "weed_identification"}:
        raise PlantIdentificationBenchmarkError("unsupported identification task")
    if task == "weed_identification" and not isinstance(record.get("weed_context"), dict):
        raise PlantIdentificationBenchmarkError("weed identification requires field/crop context")
    expected = record.get("reference_taxa")
    if not isinstance(expected, list) or not expected:
        raise PlantIdentificationBenchmarkError("reference_taxa must be a non-empty independent label list")
    refs = list(dict.fromkeys(_taxon(x, "reference_taxa item") for x in expected))
    predictions = record.get("predictions")
    if not isinstance(predictions, list) or len(predictions) > 100:
        raise PlantIdentificationBenchmarkError("predictions must be a list of at most 100 ranked candidates")
    normalized, seen, previous = [], set(), float("inf")
    for item in predictions:
        if not isinstance(item, dict):
            raise PlantIdentificationBenchmarkError("each prediction must be an object")
        name = _taxon(item.get("scientific_name"), "prediction.scientific_name")
        score = _score(item.get("score"), "prediction.score")
        if name in seen:
            raise PlantIdentificationBenchmarkError("duplicate predicted taxa are not allowed")
        if score > previous:
            raise PlantIdentificationBenchmarkError("predictions must be sorted by descending score")
        seen.add(name); previous = score
        normalized.append({"scientific_name": name, "score": score})
    ref_id = record.get("ground_truth_reference_id")
    if not isinstance(ref_id, str) or not ref_id.strip():
        raise PlantIdentificationBenchmarkError("ground_truth_reference_id is required")
    status = record.get("ground_truth_status")
    if status not in {"expert_adjudicated", "reference_taxonomy_verified", "multi_expert_consensus"}:
        raise PlantIdentificationBenchmarkError("ground truth must be independently reviewed")
    return {"case_id": case_id.strip(), "split": split, "task": task, "reference_taxa": refs,
            "predictions": normalized, "ground_truth_reference_id": ref_id.strip(),
            "ground_truth_status": status, "weed_context": record.get("weed_context")}

def evaluate_plant_identification(records: list[dict[str, Any]], *, top_k: int = 5, split: str = "test") -> dict[str, Any]:
    if not isinstance(records, list) or not records:
        raise PlantIdentificationBenchmarkError("at least one record is required")
    if isinstance(top_k, bool) or not isinstance(top_k, int) or not 1 <= top_k <= 20:
        raise PlantIdentificationBenchmarkError("top_k must be an integer from 1 to 20")
    if split not in {"train", "validation", "test"}:
        raise PlantIdentificationBenchmarkError("unsupported split")
    validated = [validate_identification_record(r) for r in records]
    ids = [r["case_id"] for r in validated]
    if len(ids) != len(set(ids)):
        raise PlantIdentificationBenchmarkError("case_id values must be unique")
    selected = [r for r in validated if r["split"] == split]
    if not selected:
        raise PlantIdentificationBenchmarkError(f"no records found for split {split}")
    def hit(row: dict[str, Any], k: int) -> bool:
        accepted = set(row["reference_taxa"])
        return any(p["scientific_name"] in accepted for p in row["predictions"][:k])
    n = len(selected)
    identified = sum(bool(r["predictions"]) for r in selected)
    correct1, correctk = sum(hit(r, 1) for r in selected), sum(hit(r, top_k) for r in selected)
    by_task: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in selected: by_task[row["task"]].append(row)
    per_task = {}
    for task, rows in sorted(by_task.items()):
        count = len(rows)
        per_task[task] = {"cases": count, "top1_accuracy": sum(hit(r, 1) for r in rows) / count,
                          f"top{top_k}_accuracy": sum(hit(r, top_k) for r in rows) / count,
                          "coverage": sum(bool(r["predictions"]) for r in rows) / count}
    return {"schema": "gaia.plant-identification-benchmark.v1", "split": split, "top_k": top_k,
            "cases": n, "top1_accuracy": correct1 / n, f"top{top_k}_accuracy": correctk / n,
            "coverage": identified / n, "selective_top1_accuracy": correct1 / identified if identified else None,
            "abstentions": n - identified, "per_task": per_task,
            "matching": "exact_normalized_scientific_name",
            "limitations": ["No synonym or taxonomic hierarchy equivalence is inferred.",
                            "Provider scores are not calibrated correctness probabilities.",
                            "Results do not establish geographic representativeness."]}
