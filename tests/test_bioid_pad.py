"""Unit tests for the fail-closed BioID PAD contract and metrics."""
import unittest

from app.services.bioid_pad import (
    PadInference,
    PadInputRejected,
    PadUnavailable,
    calculate_pad_metrics,
    decide_pad,
    run_pad_inference,
)


class BioIDPadContractTests(unittest.TestCase):
    def test_no_production_model_is_enabled(self):
        with self.assertRaises(PadUnavailable):
            run_pad_inference([b"frame"])

    def test_unapproved_model_cannot_pass(self):
        result = PadInference(
            model_id="candidate-model",
            model_version="0.1",
            score_attack=0.01,
            threshold_attack=0.5,
            frame_count=5,
            preprocessing_version="rgb-v1",
        )
        decision = decide_pad(result, approved_model_ids=[])
        self.assertFalse(decision.available)
        self.assertFalse(decision.accepted_as_bona_fide)
        self.assertEqual(decision.decision, "verification_unavailable")

    def test_approved_model_result_is_only_bona_fide_candidate(self):
        result = PadInference(
            model_id="approved-test-double",
            model_version="1.0",
            score_attack=0.1,
            threshold_attack=0.5,
            frame_count=5,
            preprocessing_version="rgb-v1",
        )
        decision = decide_pad(result, approved_model_ids=["approved-test-double"])
        self.assertTrue(decision.available)
        self.assertTrue(decision.accepted_as_bona_fide)
        self.assertEqual(decision.decision, "bona_fide_candidate")
        self.assertIn("not camera attestation", decision.reason)

    def test_attack_score_at_threshold_is_rejected(self):
        result = PadInference("test", "1", 0.5, 0.5, 1, "rgb-v1")
        decision = decide_pad(result, approved_model_ids=["test"])
        self.assertFalse(decision.accepted_as_bona_fide)
        self.assertEqual(decision.decision, "attack_detected")

    def test_metrics_apcer_bpcer_acer(self):
        metrics = calculate_pad_metrics(
            [True, True, True, False, False, False],
            [0.1, 0.8, 0.2, 0.1, 0.9, 0.2],
            0.5,
        )
        self.assertEqual(metrics.attack_count, 3)
        self.assertEqual(metrics.bona_fide_count, 3)
        self.assertEqual(metrics.attack_presentations_accepted, 2)
        self.assertEqual(metrics.bona_fide_presentations_rejected, 1)
        self.assertAlmostEqual(metrics.apcer, 2 / 3)
        self.assertAlmostEqual(metrics.bpcer, 1 / 3)
        self.assertAlmostEqual(metrics.acer, 0.5)

    def test_metrics_require_both_classes(self):
        with self.assertRaises(PadInputRejected):
            calculate_pad_metrics([True], [0.2], 0.5)

    def test_non_finite_score_rejected(self):
        with self.assertRaises(PadInputRejected):
            calculate_pad_metrics([True, False], [float("nan"), 0.1], 0.5)

    def test_boolean_is_not_numeric_score(self):
        with self.assertRaises(PadInputRejected):
            calculate_pad_metrics([True, False], [True, 0.1], 0.5)


if __name__ == "__main__":
    unittest.main()
