import unittest
from pydantic import ValidationError

from app.routers.identity_review import (\n    RecommendationInput, _case_country, SECURITY_CLEARED_DOCUMENT_STATES,\n)


class IdentityReviewQueueTests(unittest.TestCase):
    def test_operating_country_takes_precedence(self):
        self.assertEqual(_case_country({
            "operating_country_code": "GH",
            "residence_country_code": "NG",
        }), "GH")

    def test_residence_country_is_fallback(self):
        self.assertEqual(_case_country({
            "operating_country_code": None,
            "residence_country_code": "NG",
        }), "NG")

    def test_missing_country_is_empty_and_fails_closed_at_assignment_check(self):
        self.assertEqual(_case_country({}), "")

    def test_recommendation_requires_controlled_enum(self):
        with self.assertRaises(ValidationError):
            RecommendationInput(
                case_id="00000000-0000-0000-0000-000000000001",
                recommendation="approve_now",
                reason_code="DOCS_OK",
            )

    def test_recommendation_rejects_unexpected_fields(self):
        with self.assertRaises(ValidationError):
            RecommendationInput(
                case_id="00000000-0000-0000-0000-000000000001",
                recommendation="recommend_approval",
                reason_code="DOCS_OK",
                status="approved",
            )

    def test_only_scan_clean_or_accepted_documents_are_security_cleared(self):
        self.assertEqual(SECURITY_CLEARED_DOCUMENT_STATES, {"scan_clean", "accepted"})
        self.assertNotIn("under_review", SECURITY_CLEARED_DOCUMENT_STATES)
        self.assertNotIn("rejected", SECURITY_CLEARED_DOCUMENT_STATES)
        self.assertNotIn("quarantined", SECURITY_CLEARED_DOCUMENT_STATES)

    def test_recommendation_notes_are_bounded(self):
        with self.assertRaises(ValidationError):
            RecommendationInput(
                case_id="00000000-0000-0000-0000-000000000001",
                recommendation="recommend_approval",
                reason_code="DOCS_OK",
                notes="x" * 2001,
            )


if __name__ == "__main__":
    unittest.main()
