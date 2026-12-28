"""Deterministic metrics for labelled native-language voice evaluations."""
from collections import Counter, defaultdict
from math import ceil
from typing import Dict, Iterable, List, Optional


def _percentile(values: List[float], percentile: float) -> Optional[float]:
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, ceil(percentile * len(ordered)) - 1))
    return round(ordered[index], 3)


def evaluate_language_predictions(cases: Iterable[dict]) -> dict:
    rows = list(cases)
    usable = [
        row for row in rows
        if row.get("expected_language") and row.get("predicted_language")
    ]
    if not usable:
        return {
            "sample_count": 0,
            "accuracy": None,
            "macro_f1": None,
            "confusion": {},
            "latency_ms_p50": None,
            "latency_ms_p95": None,
            "status": "insufficient_data",
        }

    labels = sorted({
        str(row["expected_language"]) for row in usable
    } | {
        str(row["predicted_language"]) for row in usable
    })
    confusion = {label: {pred: 0 for pred in labels} for label in labels}
    correct = 0
    for row in usable:
        expected = str(row["expected_language"])
        predicted = str(row["predicted_language"])
        confusion[expected][predicted] += 1
        correct += expected == predicted

    f1_values = []
    for label in labels:
        tp = confusion[label][label]
        fp = sum(confusion[actual][label] for actual in labels if actual != label)
        fn = sum(confusion[label][pred] for pred in labels if pred != label)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1_values.append((2 * precision * recall / (precision + recall)) if precision + recall else 0.0)

    latencies = [
        float(row["latency_ms"]) for row in usable
        if isinstance(row.get("latency_ms"), (int, float)) and row["latency_ms"] >= 0
    ]
    return {
        "sample_count": len(usable),
        "accuracy": round(correct / len(usable), 4),
        "macro_f1": round(sum(f1_values) / len(f1_values), 4),
        "confusion": confusion,
        "latency_ms_p50": _percentile(latencies, 0.50),
        "latency_ms_p95": _percentile(latencies, 0.95),
        "status": "measured",
    }
