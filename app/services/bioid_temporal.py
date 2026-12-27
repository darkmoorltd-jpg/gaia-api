"""Pure temporal-signal evaluator for BioID challenge sequences.

This module does not decode media or infer landmarks. It only evaluates
server-produced observations from a separately validated face-landmark
pipeline. It is NOT PAD, anti-spoofing, face recognition, or proof of identity.
Do not call it with client-supplied yaw/blink values.
"""
from dataclasses import dataclass
from typing import Iterable, Sequence


@dataclass(frozen=True)
class FaceObservation:
    timestamp_ms: int
    face_count: int
    # Yaw normalized to the user's neutral pose; negative = subject turns left.
    yaw_delta: float
    # Model-produced probability in [0, 1] that the eyes are closed/blinking.
    blink_score: float


@dataclass(frozen=True)
class TemporalEvaluation:
    passed: bool
    verified_actions: tuple[str, ...]
    reason: str


ALLOWED_ACTIONS = {"turn_head_left", "turn_head_right", "blink"}
MIN_FRAMES = 5
MIN_DURATION_MS = 600
MAX_DURATION_MS = 15_000
MAX_FRAME_GAP_MS = 1_000
TURN_THRESHOLD = 0.18
BLINK_THRESHOLD = 0.65
CONSECUTIVE_SIGNAL_FRAMES = 2


def evaluate_temporal_challenge(
    observations: Sequence[FaceObservation],
    challenge_sequence: Iterable[str],
) -> TemporalEvaluation:
    """Evaluate ordered observations; fail closed on malformed/weak signals."""
    actions = tuple(challenge_sequence)
    if not actions or len(actions) > 4 or any(a not in ALLOWED_ACTIONS for a in actions):
        return TemporalEvaluation(False, (), "invalid_challenge")
    if len(observations) < MIN_FRAMES:
        return TemporalEvaluation(False, (), "insufficient_frames")

    if any(o.face_count != 1 for o in observations):
        return TemporalEvaluation(False, (), "face_count_not_one")
    if any(
        not isinstance(o.timestamp_ms, int)
        or not -1.0 <= o.yaw_delta <= 1.0
        or not 0.0 <= o.blink_score <= 1.0
        for o in observations
    ):
        return TemporalEvaluation(False, (), "invalid_observation")

    times = [o.timestamp_ms for o in observations]
    if any(b <= a for a, b in zip(times, times[1:])):
        return TemporalEvaluation(False, (), "timestamps_not_strictly_increasing")
    duration = times[-1] - times[0]
    if duration < MIN_DURATION_MS or duration > MAX_DURATION_MS:
        return TemporalEvaluation(False, (), "duration_out_of_bounds")
    if any(b - a > MAX_FRAME_GAP_MS for a, b in zip(times, times[1:])):
        return TemporalEvaluation(False, (), "frame_gap_too_large")

    # Require each requested action to be observed in order, with two
    # consecutive model observations above threshold.
    verified = []
    cursor = 0
    for action in actions:
        found = False
        while cursor < len(observations) - 1:
            first, second = observations[cursor], observations[cursor + 1]
            if action == "turn_head_left":
                active = first.yaw_delta <= -TURN_THRESHOLD and second.yaw_delta <= -TURN_THRESHOLD
            elif action == "turn_head_right":
                active = first.yaw_delta >= TURN_THRESHOLD and second.yaw_delta >= TURN_THRESHOLD
            else:
                active = first.blink_score >= BLINK_THRESHOLD and second.blink_score >= BLINK_THRESHOLD
            if active:
                verified.append(action)
                cursor += 2
                found = True
                break
            cursor += 1
        if not found:
            return TemporalEvaluation(False, tuple(verified), "challenge_sequence_not_observed")

    return TemporalEvaluation(True, tuple(verified), "temporal_signals_match")
