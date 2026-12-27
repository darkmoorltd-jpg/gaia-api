import unittest

from app.services.bioid_temporal import FaceObservation, evaluate_temporal_challenge


class BioIDTemporalEvaluatorTests(unittest.TestCase):
    def observations(self, yaws, blinks=None, step=200):
        blinks = blinks or [0.05] * len(yaws)
        return [
            FaceObservation(i * step, 1, yaw, blink)
            for i, (yaw, blink) in enumerate(zip(yaws, blinks))
        ]

    def test_ordered_head_turn_and_blink_pass(self):
        obs = self.observations(
            [0.0, 0.0, -0.25, -0.28, 0.0, 0.0, 0.0, 0.0],
            [0.05, 0.05, 0.05, 0.05, 0.05, 0.05, 0.8, 0.85],
        )
        result = evaluate_temporal_challenge(obs, ["turn_head_left", "blink"])
        self.assertTrue(result.passed)
        self.assertEqual(result.verified_actions, ("turn_head_left", "blink"))

    def test_wrong_order_fails(self):
        obs = self.observations(
            [0.0, 0.0, 0.25, 0.28, 0.0, 0.0, -0.25, -0.28]
        )
        result = evaluate_temporal_challenge(obs, ["turn_head_left", "turn_head_right"])
        self.assertFalse(result.passed)

    def test_duplicate_or_nonmonotonic_timestamps_fail(self):
        obs = self.observations([0.0] * 8)
        obs[4] = FaceObservation(obs[3].timestamp_ms, 1, 0.0, 0.05)
        self.assertEqual(
            evaluate_temporal_challenge(obs, ["blink"]).reason,
            "timestamps_not_strictly_increasing",
        )

    def test_multiple_faces_fail(self):
        obs = self.observations([0.0] * 8)
        obs[3] = FaceObservation(obs[3].timestamp_ms, 2, 0.0, 0.05)
        self.assertEqual(
            evaluate_temporal_challenge(obs, ["blink"]).reason,
            "face_count_not_one",
        )

    def test_missing_signal_fails_closed(self):
        obs = self.observations([0.0] * 8)
        self.assertFalse(evaluate_temporal_challenge(obs, ["turn_head_left"]).passed)

    def test_invalid_challenge_fails(self):
        obs = self.observations([0.0] * 8)
        self.assertEqual(
            evaluate_temporal_challenge(obs, ["smile"]).reason,
            "invalid_challenge",
        )


if __name__ == "__main__":
    unittest.main()
