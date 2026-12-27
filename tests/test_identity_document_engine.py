"""Unit tests for DarkmoorAI identity-document OCR validation.

Run with: python -m unittest discover -s tests -v
No live provider call or real identity document is used.
"""
import unittest
import io
import os
from unittest.mock import AsyncMock, patch

from PIL import Image
from fastapi import HTTPException, UploadFile
import app.routers.identity_document as identity_module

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



class IdentityDocumentRouteFlowTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        image = Image.new("RGB", (900, 700), "white")
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        self.image_bytes = buffer.getvalue()

    async def _invoke(self, classification, extracted=None):
        upload = UploadFile(filename="synthetic.png", file=io.BytesIO(self.image_bytes), headers={"content-type": "image/png"})
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "test-key"}), \
             patch.object(identity_module, "_get_agent", new=AsyncMock(return_value={"id": "test-agent"})), \
             patch.object(identity_module, "_deepseek_classify", new=AsyncMock(return_value=classification)), \
             patch.object(identity_module, "_deepseek_read", new=AsyncMock(return_value=extracted or {})) as read_mock:
            try:
                result = await identity_module.identity_document_ocr(
                    document_type="nin_slip",
                    image=upload,
                    expected_number=None,
                    expected_full_name=None,
                    expected_date_of_birth=None,
                    authorization="Bearer synthetic-test-token",
                )
                return result, read_mock
            except HTTPException as exc:
                return exc, read_mock

    async def test_non_identity_image_rejected_before_ocr(self):
        result, read_mock = await self._invoke({
            "is_identity_document": False,
            "detected_document_type": "not_identity_document",
            "confidence": 0.99,
        })
        self.assertIsInstance(result, HTTPException)
        self.assertEqual(result.status_code, 422)
        read_mock.assert_not_awaited()

    async def test_wrong_document_class_rejected_before_ocr(self):
        result, read_mock = await self._invoke({
            "is_identity_document": True,
            "detected_document_type": "international_passport",
            "confidence": 0.99,
        })
        self.assertIsInstance(result, HTTPException)
        self.assertEqual(result.status_code, 422)
        read_mock.assert_not_awaited()

    async def test_classifier_uncertainty_rejected_before_ocr(self):
        result, read_mock = await self._invoke({
            "is_identity_document": True,
            "detected_document_type": "nin_slip",
            "confidence": 0.60,
        })
        self.assertIsInstance(result, HTTPException)
        self.assertEqual(result.status_code, 422)
        read_mock.assert_not_awaited()

    async def test_matching_document_runs_ocr_and_masks_identity_number(self):
        result, read_mock = await self._invoke(
            {
                "is_identity_document": True,
                "detected_document_type": "nin_slip",
                "confidence": 0.98,
            },
            {
                "document_type_detected": "NIN Slip",
                "full_name": "SYNTHETIC TEST PERSON",
                "date_of_birth": "1998-04-12",
                "identity_number": "12345678901",
                "readability": "clear",
                "uncertain_fields": [],
            },
        )
        self.assertIsInstance(result, dict)
        self.assertEqual(result["extracted"]["identity_number_masked"], "*******8901")
        self.assertNotIn("12345678901", str(result))
        self.assertFalse(result["sensitive_values_returned"])
        self.assertNotIn("provider", result)
        self.assertIn("DarkmoorAI", result["engine"])
        read_mock.assert_awaited_once()

    async def test_ocr_document_type_contradiction_rejected(self):
        result, read_mock = await self._invoke(
            {
                "is_identity_document": True,
                "detected_document_type": "nin_slip",
                "confidence": 0.98,
            },
            {
                "document_type_detected": "international_passport",
                "identity_number": "12345678901",
            },
        )
        self.assertIsInstance(result, HTTPException)
        self.assertEqual(result.status_code, 422)
        self.assertNotIn("12345678901", result.detail)


if __name__ == "__main__":
    unittest.main()
