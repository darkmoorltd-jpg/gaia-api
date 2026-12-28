import unittest

from app.services.native_language import (
    canonical_language_code,
    detected_language_from_provider,
    language_name,
    whisper_language_hint,
)
from app.services.native_language_eval import evaluate_language_predictions


class NativeLanguageRoutingTests(unittest.TestCase):
    def test_locale_aliases_normalize(self):
        cases = {
            "yo-NG": "yo", "ha_NG": "ha", "ig-NG": "ig",
            "pcm-NG": "pcm", "Kiswahili": "sw", "French": "fr",
        }
        for value, expected in cases.items():
            with self.subTest(value=value):
                self.assertEqual(canonical_language_code(value), expected)

    def test_pidgin_is_not_sent_as_invalid_whisper_language(self):
        self.assertIsNone(whisper_language_hint("pcm-NG"))
        self.assertEqual(whisper_language_hint("yo-NG"), "yo")

    def test_provider_language_names_are_normalized(self):
        self.assertEqual(detected_language_from_provider("yoruba"), "yo")
        self.assertEqual(detected_language_from_provider("hausa"), "ha")
        self.assertEqual(language_name("ig-NG"), "Igbo")

    def test_unknown_language_uses_explicit_default(self):
        self.assertEqual(canonical_language_code("xx-YY", default="en"), "en")


class NativeLanguageEvaluationTests(unittest.TestCase):
    def test_metrics_and_confusion_matrix(self):
        result = evaluate_language_predictions([
            {"expected_language": "yo", "predicted_language": "yo", "latency_ms": 800},
            {"expected_language": "yo", "predicted_language": "ha", "latency_ms": 1200},
            {"expected_language": "ha", "predicted_language": "ha", "latency_ms": 600},
        ])
        self.assertEqual(result["sample_count"], 3)
        self.assertAlmostEqual(result["accuracy"], 0.6667, places=4)
        self.assertEqual(result["confusion"]["yo"]["ha"], 1)
        self.assertEqual(result["latency_ms_p50"], 800.0)
        self.assertEqual(result["latency_ms_p95"], 1200.0)

    def test_empty_dataset_is_not_reported_as_success(self):
        result = evaluate_language_predictions([])
        self.assertEqual(result["status"], "insufficient_data")
        self.assertIsNone(result["accuracy"])


if __name__ == "__main__":
    unittest.main()
