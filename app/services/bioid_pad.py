"""Fail-closed PAD contract and evaluation metrics.

This module intentionally contains NO production PAD model. It defines the
server-side decision contract and computes evaluation metrics from labelled
experiments. A model must not be enabled until its weights, license, provenance,
threshold, cross-domain results and security review are approved.
"""
from dataclasses import dataclass
from typing import Iterable, Optional


class PadUnavailable(RuntimeError):
    """No approved PAD model/runtime is available."""


class PadInputRejected(ValueError):
    """Malformed or unsupported PAD input/result."""


@dataclass(frozen=True)
class PadInference:
    model_id: str
    model_version: str
    score_attack: float
    threshold_attack: float
    frame_count: int
    preprocessing_version: str


@dataclass(frozen=True)
class PadDecision:
    available: bool
    accepted_as_bona_fide: bool
    decision: str
    model_id: Optional[str] = None
    score_attack: Optional[float] = None
    reason: str = ""


@dataclass(frozen=True)
class PadMetrics:
    attack_count: int
    bona_fide_count: int
    attack_presentations_accepted: int
    bona_fide_presentations_rejected: int
    apcer: float
    bpcer: float
    acer: float


def validate_pad_inference(result: PadInference) -> PadInference:
    """Validate a model result; this does not prove the model is trustworthy."""
    import math

    if not isinstance(result, PadInference):
        raise PadInputRejected("PAD result must be a PadInference instance.")
    if not result.model_id or not result.model_version or not result.preprocessing_version:
        raise PadInputRejected("PAD model and preprocessing provenance are required.")
    if isinstance(result.frame_count, bool) or not isinstance(result.frame_count, int):
        raise PadInputRejected("PAD frame_count must be an integer.")
    if result.frame_count < 1 or result.frame_count > 60:
        raise PadInputRejected("PAD frame_count must be between 1 and 60.")
    for name, value in (
        ("score_attack", result.score_attack),
        ("threshold_attack", result.threshold_attack),
    ):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise PadInputRejected(f"{name} must be a finite numeric value.")
        if not 0.0 <= float(value) <= 1.0:
            raise PadInputRejected(f"{name} must be between 0 and 1.")
    return result


def decide_pad(result: PadInference, *, approved_model_ids: Iterable[str]) -> PadDecision:
    """Apply only a pre-approved model result; unapproved models never pass."""
    validated = validate_pad_inference(result)
    approved = set(approved_model_ids)
    if validated.model_id not in approved:
        return PadDecision(
            available=False,
            accepted_as_bona_fide=False,
            decision="verification_unavailable",
            model_id=validated.model_id,
            score_attack=float(validated.score_attack),
            reason="PAD model is not on the approved production allowlist.",
        )
    attack_detected = float(validated.score_attack) >= float(validated.threshold_attack)
    return PadDecision(
        available=True,
        accepted_as_bona_fide=not attack_detected,
        decision="attack_detected" if attack_detected else "bona_fide_candidate",
        model_id=validated.model_id,
        score_attack=float(validated.score_attack),
        reason="PAD score evaluated; this is not camera attestation or identity verification.",
    )


def calculate_pad_metrics(
    labels_is_attack: Iterable[bool],
    scores_attack: Iterable[float],
    threshold_attack: float,
) -> PadMetrics:
    """Calculate APCER/BPCER/ACER at a pre-registered threshold.

    APCER = attacks classified as bona fide / all attack presentations.
    BPCER = bona-fide presentations classified as attacks / all bona-fide presentations.
    Inputs must be predictions from a held-out labelled evaluation set.
    """
    import math

    labels = list(labels_is_attack)
    scores = list(scores_attack)
    if not labels or len(labels) != len(scores):
        raise PadInputRejected("Labels and scores must be non-empty and equal length.")
    if any(type(label) is not bool for label in labels):
        raise PadInputRejected("Every label must be a boolean is_attack value.")
    if isinstance(threshold_attack, bool) or not isinstance(threshold_attack, (int, float)):
        raise PadInputRejected("Threshold must be numeric.")
    if not math.isfinite(threshold_attack) or not 0 <= threshold_attack <= 1:
        raise PadInputRejected("Threshold must be finite and between 0 and 1.")
    for score in scores:
        if isinstance(score, bool) or not isinstance(score, (int, float)):
            raise PadInputRejected("Every attack score must be numeric.")
        if not math.isfinite(score) or not 0 <= score <= 1:
            raise PadInputRejected("Every attack score must be finite and between 0 and 1.")

    attack_indices = [i for i, label in enumerate(labels) if label]
    bona_indices = [i for i, label in enumerate(labels) if not label]
    if not attack_indices or not bona_indices:
        raise PadInputRejected("Evaluation requires both attack and bona-fide samples.")

    attacks_accepted = sum(scores[i] < threshold_attack for i in attack_indices)
    bona_rejected = sum(scores[i] >= threshold_attack for i in bona_indices)
    apcer = attacks_accepted / len(attack_indices)
    bpcer = bona_rejected / len(bona_indices)
    return PadMetrics(
        attack_count=len(attack_indices),
        bona_fide_count=len(bona_indices),
        attack_presentations_accepted=attacks_accepted,
        bona_fide_presentations_rejected=bona_rejected,
        apcer=apcer,
        bpcer=bpcer,
        acer=(apcer + bpcer) / 2.0,
    )


def run_pad_inference(_frames: list[bytes]) -> PadDecision:
    """Production entry point; disabled until a model passes independent gates."""
    raise PadUnavailable(
        "No PAD model is approved. BioID must remain verification_unavailable."
    )
