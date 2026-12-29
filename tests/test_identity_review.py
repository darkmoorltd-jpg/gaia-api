import unittest
from unittest.mock import AsyncMock, patch
from uuid import UUID

from fastapi import HTTPException
from pydantic import ValidationError

from app.routers import identity_review as review


ACTOR = "00000000-0000-0000-0000-000000000001"
APPLICANT = "00000000-0000-0000-0000-000000000002"
CASE = "00000000-0000-0000-0000-000000000003"


class IdentityReviewQueueTests(unittest.TestCase):
    def test_operating_country_takes_precedence(self):
        self.assertEqual(review._case_country({
            "operating_country_code": "GH", "residence_country_code": "NG",
        }), "GH")

    def test_residence_country_is_fallback(self):
        self.assertEqual(review._case_country({
            "operating_country_code": None, "residence_country_code": "NG",
        }), "NG")

    def test_missing_country_fails_closed(self):
        self.assertEqual(review._case_country({}), "")

    def test_recommendation_is_not_a_final_decision(self):
        with self.assertRaises(ValidationError):
            review.RecommendationInput(
                case_id=CASE, recommendation="approved", reason_code="DOCS_OK",
            )

    def test_recommendation_rejects_unexpected_fields(self):
        with self.assertRaises(ValidationError):
            review.RecommendationInput(
                case_id=CASE, recommendation="recommend_approval",
                reason_code="DOCS_OK", status="approved",
            )

    def test_only_cleared_documents_are_security_evidence(self):
        self.assertEqual(review.SECURITY_CLEARED_DOCUMENT_STATES, {"scan_clean", "accepted"})
        for state in ("under_review", "rejected", "quarantined", "scan_failed"):
            self.assertNotIn(state, review.SECURITY_CLEARED_DOCUMENT_STATES)

    def test_evidence_request_requires_document_types(self):
        with self.assertRaises(ValidationError):
            review.EvidenceRequestInput(
                case_id=CASE, reason_code="MISSING_DOC",
                message="Please provide the missing document.",
                requested_document_types=[],
            )

    def test_evidence_request_rejects_duplicate_types(self):
        with self.assertRaises(ValidationError):
            review.EvidenceRequestInput(
                case_id=CASE, reason_code="MISSING_DOC",
                message="Please provide the missing document.",
                requested_document_types=["proof_of_address", "proof_of_address"],
            )


    def test_evidence_request_only_accepts_uploadable_document_types(self):
        with self.assertRaises(ValidationError):
            review.EvidenceRequestInput(
                case_id=CASE, reason_code="MISSING_DOC",
                message="Please provide the missing document.",
                requested_document_types=["national_identity_card"],
            )

    def test_recommendation_notes_are_bounded(self):
        with self.assertRaises(ValidationError):
            review.RecommendationInput(
                case_id=CASE, recommendation="recommend_approval",
                reason_code="DOCS_OK", notes="x" * 2001,
            )


class IdentityReviewWorkflowTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.case = {
            "id": CASE, "user_id": APPLICANT, "status": "manual_review",
            "residence_country_code": "NG", "operating_country_code": None,
        }
        self.assignment = [{"country_code": "NG", "reviewer_role": "reviewer"}]


    @patch.object(review, "_actor", return_value=(ACTOR, "reviewer-jwt"))
    @patch.object(review, "_caller_rpc", new_callable=AsyncMock)
    @patch.object(review, "_assignments", new_callable=AsyncMock)
    @patch.object(review, "_db", new_callable=AsyncMock)
    async def test_recommendation_is_persisted_by_caller_authorized_rpc(self, db, assignments, caller_rpc, actor):
        assignments.return_value = self.assignment
        db.return_value = [self.case]
        caller_rpc.return_value = {"id": "recommendation-1", "recommendation": "recommend_approval"}
        body = review.RecommendationInput(
            case_id=CASE, recommendation="recommend_approval", reason_code="DOCS_OK",
            evidence_document_ids=[],
        )
        result = await review.create_recommendation(body, "Bearer token")
        self.assertEqual(result["recommendation"]["id"], "recommendation-1")
        self.assertEqual(result["final_decision_authority"], "country_admin")
        caller_rpc.assert_awaited_once_with("identity_reviewer_submit_recommendation", {
            "p_case_id": CASE, "p_recommendation": "recommend_approval",
            "p_reason_code": "DOCS_OK", "p_notes": None,
            "p_evidence_document_ids": [],
        }, "reviewer-jwt")

    @patch.object(review, "_actor", return_value=(ACTOR, "token"))
    @patch.object(review, "_caller_rpc", new_callable=AsyncMock)
    @patch.object(review, "_assignments", new_callable=AsyncMock)
    @patch.object(review, "_db", new_callable=AsyncMock)
    async def test_reviewer_requests_evidence_and_writes_audit(self, db, assignments, caller_rpc, actor):
        assignments.return_value = self.assignment
        db.return_value = [self.case]
        caller_rpc.return_value = {"id": "action-1", "action_type": "evidence_requested"}
        body = review.EvidenceRequestInput(
            case_id=CASE, reason_code="MISSING_DOC",
            message="Please upload proof of address.",
            requested_document_types=["proof_of_address"],
        )
        result = await review.request_additional_evidence(body, "Bearer token")
        self.assertEqual(result["action"]["id"], "action-1")
        self.assertTrue(result["case_status_unchanged"])
        caller_rpc.assert_awaited_once_with("identity_reviewer_record_workflow_action", {
            "p_case_id": CASE, "p_action_type": "evidence_requested",
            "p_reason_code": "MISSING_DOC", "p_message": "Please upload proof of address.",
            "p_requested_document_types": ["proof_of_address"],
        }, "token")

    @patch.object(review, "_actor", return_value=(ACTOR, "token"))
    @patch.object(review, "_caller_rpc", new_callable=AsyncMock)
    @patch.object(review, "_assignments", new_callable=AsyncMock)
    @patch.object(review, "_db", new_callable=AsyncMock)
    async def test_reviewer_escalates_case_to_admin_without_approving(self, db, assignments, caller_rpc, actor):
        assignments.return_value = self.assignment
        db.return_value = [self.case]
        caller_rpc.return_value = {"id": "action-2", "action_type": "escalated_to_admin"}
        body = review.EscalationInput(
            case_id=CASE, reason_code="COMPLEX_CASE",
            message="Conflicting evidence requires Country Admin attention.",
        )
        result = await review.escalate_case_to_admin(body, "Bearer token")
        self.assertEqual(result["final_decision_authority"], "country_admin")
        caller_rpc.assert_awaited_once_with("identity_reviewer_record_workflow_action", {
            "p_case_id": CASE, "p_action_type": "escalated_to_admin",
            "p_reason_code": "COMPLEX_CASE",
            "p_message": "Conflicting evidence requires Country Admin attention.",
            "p_requested_document_types": [],
        }, "token")

    @patch.object(review, "_actor", return_value=(APPLICANT, "token"))
    @patch.object(review, "_assignments", new_callable=AsyncMock)
    @patch.object(review, "_db", new_callable=AsyncMock)
    async def test_reviewer_without_country_assignment_is_denied(self, db, assignments, actor):
        assignments.return_value = [{"country_code": "GH", "reviewer_role": "reviewer"}]
        db.return_value = [self.case]
        body = review.EscalationInput(
            case_id=CASE, reason_code="COMPLEX_CASE", message="Escalation required.",
        )
        with self.assertRaises(HTTPException) as caught:
            await review.escalate_case_to_admin(body, "Bearer token")
        self.assertEqual(caught.exception.status_code, 403)
        self.assertEqual(db.await_count, 1)

    @patch.object(review, "_actor", return_value=(APPLICANT, "token"))
    @patch.object(review, "_assignments", new_callable=AsyncMock)
    @patch.object(review, "_db", new_callable=AsyncMock)
    async def test_applicant_cannot_escalate_own_case(self, db, assignments, actor):
        assignments.return_value = self.assignment
        db.return_value = [self.case]
        body = review.EscalationInput(
            case_id=CASE, reason_code="COMPLEX_CASE", message="Self escalation.",
        )
        with self.assertRaises(HTTPException) as caught:
            await review.escalate_case_to_admin(body, "Bearer token")
        self.assertEqual(caught.exception.status_code, 403)
        self.assertEqual(db.await_count, 1)


if __name__ == "__main__":
    unittest.main()
