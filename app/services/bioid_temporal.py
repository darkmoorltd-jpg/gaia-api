"""Fail-closed temporal challenge evaluator for server-derived BioID signals.

Thresholds are engineering starting points only. This evaluator is not PAD,
camera attestation, face recognition, or proof of identity.
"""
from dataclasses import dataclass
from math import isfinite
from numbers import Real
from typing import Iterable, Sequence


@dataclass(frozen=True)
class FaceObservation:
    timestamp_ms: int
    face_count: int
    # Yaw in radians relative to the first-frame neutral calibration.
    yaw_delta: float
    # Mean MediaPipe eyeBlinkLeft/Right blendshape score [0, 1].
    blink_score: float


@dataclass(frozen=True)
class TemporalEvaluation:
    passed: bool
    verified_actions: tuple[str, ...]
    reason: str


ALLOWED_ACTIONS = {"turn_head_left", "turn_head_right", "blink"}
MIN_FRAMES = 6
MIN_DURATION_MS = 800
MAX_DURATION_MS = 15_000
MAX_FRAME_GAP_MS = 700
NEUTRAL_YAW_MAX = 0.12
EYES_OPEN_MAX = 0.40
TURN_THRESHOLD = 0.20
BLINK_CLOSED_MIN = 0.70
BLINK_REOPEN_MAX = 0.35
MAX_BLINK_CYCLE_FRAMES = 4
TURN_HOLD_FRAMES = 2


def _valid_observations(observations: Sequence[FaceObservation]) -> str | None:
    if len(observations) < MIN_FRAMES:
        return "insufficient_frames"
    for o in observations:
        if o.face_count != 1:
            return "face_count_not_one"
        if (
            isinstance(o.timestamp_ms, bool)
            or not isinstance(o.timestamp_ms, int)
            or isinstance(o.yaw_delta, bool)
            or not isinstance(o.yaw_delta, Real)
            or isinstance(o.blink_score, bool)
            or not isinstance(o.blink_score, Real)
            or not isfinite(o.yaw_delta)
            or not isfinite(o.blink_score)
            or not -1.2 <= o.yaw_delta <= 1.2
            or not 0.0 <= o.blink_score <= 1.0
        ):
            return "invalid_observation"
    times = [o.timestamp_ms for o in observations]
    if any(b <= a for a, b in zip(times, times[1:])):
        return "timestamps_not_strictly_increasing"
    duration = times[-1] - times[0]
    if duration < MIN_DURATION_MS or duration > MAX_DURATION_MS:
        return "duration_out_of_bounds"
    if any(b - a > MAX_FRAME_GAP_MS for a, b in zip(times, times[1:])):
        return "frame_gap_too_large"
    return None


def evaluate_temporal_challenge(
    observations: Sequence[FaceObservation],
    challenge_sequence: Iterable[str],
) -> TemporalEvaluation:
    """Check neutral calibration and ordered head-turn/blink events."""
    actions = tuple(challenge_sequence)
    if (
        not actions
        or len(actions) > 4
        or len(set(actions)) != len(actions)
        or any(a not in ALLOWED_ACTIONS for a in actions)
    ):
        return TemporalEvaluation(False, (), "invalid_challenge")

    invalid = _valid_observations(observations)
    if invalid:
        return TemporalEvaluation(False, (), invalid)

    # First two observations establish a neutral, eyes-open baseline.
    baseline = (observations[0].yaw_delta + observations[1].yaw_delta) / 2.0
    if abs(baseline) > NEUTRAL_YAW_MAX or any(
        abs(o.yaw_delta - baseline) > NEUTRAL_YAW_MAX for o in observations[:2]
    ):
        return TemporalEvaluation(False, (), "neutral_pose_not_established")
    if any(o.blink_score > EYES_OPEN_MAX for o in observations[:2]):
        return TemporalEvaluation(False, (), "eyes_not_open_at_calibration")

    normalized = [
        FaceObservation(o.timestamp_ms, o.face_count, o.yaw_delta - baseline, o.blink_score)
        for o in observations
    ]
    verified = []
    cursor = 2

    for action in actions:
        found_at = None
        if action == "turn_head_left":
            for i in range(cursor, len(normalized) - TURN_HOLD_FRAMES + 1):
                if all(normalized[j].yaw_delta <= -TURN_THRESHOLD
                       for j in range(i, i + TURN_HOLD_FRAMES)):
                    found_at = i + TURN_HOLD_FRAMES - 1
                    break
        elif action == "turn_head_right":
            for i in range(cursor, len(normalized) - TURN_HOLD_FRAMES + 1):
                if all(normalized[j].yaw_delta >= TURN_THRESHOLD
                       for j in range(i, i + TURN_HOLD_FRAMES)):
                    found_at = i + TURN_HOLD_FRAMES - 1
                    break
        else:
            # A blink is a closed-eye event followed by reopening, not
            # merely two consecutive high "blink" scores.
            for i in range(cursor, len(normalized) - 1):
                if normalized[i].blink_score < BLINK_CLOSED_MIN:
                    continue
                stop = min(len(normalized), i + MAX_BLINK_CYCLE_FRAMES + 1)
                reopened = next(
                    (j for j in range(i + 1, stop)
                     if normalized[j].blink_score <= BLINK_REOPEN_MAX),
                    None,
                )
                if reopened is not None:
                    found_at = reopened
                    break

        if found_at is None:
            return TemporalEvaluation(False, tuple(verified), "challenge_sequence_not_observed")
        verified.append(action)
        cursor = found_at + 1

    return TemporalEvaluation(True, tuple(verified), "temporal_signals_match")
