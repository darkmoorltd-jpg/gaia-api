"""Unit tests for DarkmoorAI identity-document OCR validation.

Run with: python -m unittest discover -s tests -v
No live provider call or real identity document is used.
"""
import unittest
import io

from PIL import Image
from fastapi import HTTPException

from app.routers.identity_document import (
    _date_key,
    _mask,
    _norm,
    _validate,
    _validate_image,
    _normalize_document_type,
    _classification_decision,
)


class IdentityDocumentMaskingTests(unittest.TestCase):
    def test_nin_and_bvn_are_masked_to_last_four(self):
        self.assertEqual(_mask("12345678901"), "*******8901")
        self.assertEqual(_mask("123 456 789 01"), "*******8901")

    def test_short_values_are_fully_masked(self):
        self.assertEqual(_mask("123"), "***")

    def test_empty_value_stays_none(self):
        self.assertIsNone(_mask(None))


class IdentityDocumentNormalizationTests(unittest.TestCase):
    def test_name_normalization_ignores_case_and_punctuation(self):
        self.assertEqual(_norm("Owei-Prosper"), _norm("OWEI PROSPER"))

    def test_supported_date_formats_normalize(self):
        expected = "19980412"
        for value in ("1998-04-12", "12/04/1998", "12-04-1998", "12.04.1998"):
            with self.subTest(value=value):
                self.assertEqual(_date_key(value), expected)

    def test_invalid_date_is_not_accepted(self):
        self.assertIsNone(_date_key("not-a-date"))


class IdentityDocumentValidationTests(unittest.TestCase):
    def test_nin_requires_exactly_eleven_digits(self):
        self.assertTrue(_validate("nin_slip", "12345678901", None)[0])
        self.assertFalse(_validate("nin_slip", "1234567890", None)[0])
        self.assertFalse(_validate("nin_slip", "123456789012", None)[0])

    def test_bvn_requires_exactly_eleven_digits(self):
        self.assertTrue(_validate("bvn_document", "10987654321", None)[0])
        self.assertFalse(_validate("bvn_document", "1098765432", None)[0])

    def test_voter_card_number_has_document_specific_length(self):
        self.assertTrue(_validate("voters_card", "ABC123456789", None)[0])
        self.assertFalse(_validate("voters_card", "ABC12", None)[0])

    def test_passport_requires_mrz_and_document_number(self):
        mrz = "P<NGADOE<<JOHN<<<<<<<<<<<<<<<<<<<<<<<<<<<<\nA12345678< N NGA9804121M3001019<<<<<<<<<<<<<<08"
        self.assertTrue(_validate("international_passport", "A12345678", mrz)[0])
        self.assertFalse(_validate("international_passport", "A12345678", None)[0])

    def test_drivers_licence_number_has_document_specific_length(self):
        self.assertTrue(_validate("drivers_licence", "ABC1234567", None)[0])
        self.assertFalse(_validate("drivers_licence", "ABC12", None)[0])

    def test_unknown_document_type_fails_closed(self):
        self.assertFalse(_validate("unknown", "12345678901", None)[0])



class IdentityDocumentImageGateTests(unittest.TestCase):
    def _png(self):
        image = Image.new("RGB", (800, 600), "white")
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        return buffer.getvalue()

    def test_valid_png_passes_content_validation(self):
        _validate_image(self._png(), "image/png")

    def test_wrong_declared_mime_is_rejected(self):
        with self.assertRaises(HTTPException) as caught:
            _validate_image(self._png(), "image/jpeg")
        self.assertEqual(caught.exception.status_code, 415)

    def test_non_image_bytes_are_rejected(self):
        with self.assertRaises(HTTPException):
            _validate_image(b"this is not an image", "image/png")


class IdentityDocumentClassificationGateTests(unittest.TestCase):
    def test_document_type_aliases_normalize_whitespace(self):
        self.assertEqual(_normalize_document_type("International   Passport"), "international_passport")
        self.assertEqual(_normalize_document_type("Voter's Card"), "voters_card")
        self.assertEqual(_normalize_document_type("Driver's Licence"), "drivers_licence")

    def test_animal_or_non_document_classification_is_rejected(self):
        with self.assertRaises(HTTPException):
            _classification_decision({
                "is_identity_document": False,
                "detected_document_type": "not_identity_document",
                "confidence": 0.99,
            }, "nin_slip")

    def test_wrong_document_type_is_rejected(self):
        with self.assertRaises(HTTPException):
            _classification_decision({
                "is_identity_document": True,
                "detected_document_type": "international_passport",
                "confidence": 0.99,
            }, "nin_slip")

    def test_low_missing_and_non_finite_confidence_fail_closed(self):
        for confidence in (0.74, None, float("nan"), float("inf"), 1.01):
            with self.subTest(confidence=confidence):
                with self.assertRaises(HTTPException):
                    _classification_decision({
                        "is_identity_document": True,
                        "detected_document_type": "nin_slip",
                        "confidence": confidence,
                    }, "nin_slip")

    def test_valid_matching_document_passes(self):
        self.assertEqual(_classification_decision({
            "is_identity_document": True,
            "detected_document_type": "NIN Slip",
            "confidence": 0.95,
        }, "nin_slip"), 0.95)

if __name__ == "__main__":
    unittest.main()
