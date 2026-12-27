import unittest

from app.services.bioid_temporal import FaceObservation, evaluate_temporal_challenge


class BioIDTemporalEvaluatorTests(unittest.TestCase):
    def observations(self, yaws, blinks=None, step=200):
        blinks = blinks if blinks is not None else [0.05] * len(yaws)
        return [
            FaceObservation(i * step, 1, yaw, blink)
            for i, (yaw, blink) in enumerate(zip(yaws, blinks))
        ]

    def test_ordered_head_turn_then_complete_blink_cycle_passes(self):
        obs = self.observations(
            [0.0, 0.01, -0.25, -0.28, 0.02, 0.01, 0.0],
            [0.05, 0.05, 0.05, 0.05, 0.80, 0.10, 0.05],
        )
        result = evaluate_temporal_challenge(obs, ["turn_head_left", "blink"])
        self.assertTrue(result.passed)
        self.assertEqual(result.verified_actions, ("turn_head_left", "blink"))

    def test_blink_requires_closure_then_reopening(self):
        obs = self.observations(
            [0.0, 0.0, 0.0, 0.0, 0.8, 0.85],
            [0.05, 0.05, 0.05, 0.05, 0.85, 0.90],
        )
        result = evaluate_temporal_challenge(obs, ["blink"])
        self.assertFalse(result.passed)
        self.assertEqual(result.reason, "challenge_sequence_not_observed")

    def test_blink_cycle_without_closed_state_fails(self):
        obs = self.observations(
            [0.0] * 6,
            [0.05, 0.05, 0.05, 0.05, 0.45, 0.30],
        )
        self.assertFalse(evaluate_temporal_challenge(obs, ["blink"]).passed)

    def test_wrong_action_order_fails(self):
        obs = self.observations(
            [0.0, 0.0, 0.25, 0.28, 0.0, 0.0, -0.25, -0.28],
        )
        result = evaluate_temporal_challenge(obs, ["turn_head_left", "turn_head_right"])
        self.assertFalse(result.passed)

    def test_non_neutral_calibration_fails(self):
        obs = self.observations([0.3, 0.32, 0.0, 0.0, 0.0, 0.0])
        self.assertEqual(
            evaluate_temporal_challenge(obs, ["blink"]).reason,
            "neutral_pose_not_established",
        )

    def test_eyes_must_be_open_at_calibration(self):
        obs = self.observations(
            [0.0] * 6,
            [0.8, 0.75, 0.05, 0.05, 0.05, 0.05],
        )
        self.assertEqual(
            evaluate_temporal_challenge(obs, ["blink"]).reason,
            "eyes_not_open_at_calibration",
        )

    def test_nonmonotonic_timestamps_fail(self):
        obs = self.observations([0.0] * 6)
        obs[4] = FaceObservation(obs[3].timestamp_ms, 1, 0.0, 0.05)
        self.assertEqual(
            evaluate_temporal_challenge(obs, ["blink"]).reason,
            "timestamps_not_strictly_increasing",
        )

    def test_multiple_faces_fail(self):
        obs = self.observations([0.0] * 6)
        obs[3] = FaceObservation(obs[3].timestamp_ms, 2, 0.0, 0.05)
        self.assertEqual(
            evaluate_temporal_challenge(obs, ["blink"]).reason,
            "face_count_not_one",
        )

    def test_large_frame_gap_fails(self):
        obs = self.observations([0.0] * 6, step=200)
        obs[4] = FaceObservation(1600, 1, 0.0, 0.05)
        obs[5] = FaceObservation(1800, 1, 0.0, 0.05)
        self.assertEqual(
            evaluate_temporal_challenge(obs, ["blink"]).reason,
            "frame_gap_too_large",
        )

    def test_nan_and_infinite_signals_fail(self):
        obs = self.observations([0.0] * 6)
        obs[3] = FaceObservation(obs[3].timestamp_ms, 1, float("nan"), 0.05)
        self.assertEqual(
            evaluate_temporal_challenge(obs, ["blink"]).reason,
            "invalid_observation",
        )

    def test_non_numeric_signal_fails_closed(self):
        obs = self.observations([0.0] * 6)
        obs[3] = FaceObservation(obs[3].timestamp_ms, 1, "left", 0.05)
        self.assertEqual(
            evaluate_temporal_challenge(obs, ["blink"]).reason,
            "invalid_observation",
        )

    def test_duplicate_challenge_action_fails(self):
        obs = self.observations([0.0] * 6)
        self.assertEqual(
            evaluate_temporal_challenge(obs, ["blink", "blink"]).reason,
            "invalid_challenge",
        )

    def test_invalid_challenge_fails(self):
        obs = self.observations([0.0] * 6)
        self.assertEqual(
            evaluate_temporal_challenge(obs, ["smile"]).reason,
            "invalid_challenge",
        )


if __name__ == "__main__":
    unittest.main()
