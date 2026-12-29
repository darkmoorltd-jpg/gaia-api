import unittest
from unittest.mock import AsyncMock, patch
from uuid import UUID

from fastapi import HTTPException
from pydantic import ValidationError

from app.routers import identity_admin as admin


ACTOR = "00000000-0000-0000-0000-000000000001"
CASE = "00000000-0000-0000-0000-000000000002"


class CountryAdminDecisionTests(unittest.IsolatedAsyncioTestCase):
    def test_admin_decision_model_rejects_provider_style_final_status(self):
        with self.assertRaises(ValidationError):
            admin.AdminDecision(case_id=CASE, decision="verified", reason_code="ID_OK")

    def test_admin_decision_model_only_allows_final_outcomes(self):
        with self.assertRaises(ValidationError):
            admin.AdminDecision(case_id=CASE, decision="manual_review", reason_code="ID_OK")

    @patch.object(admin, "_caller_token", return_value=(ACTOR, "verified-user-jwt"))
    @patch.object(admin, "_caller_rpc", new_callable=AsyncMock)
    async def test_final_decision_uses_callers_jwt_and_database_authorization(self, rpc, caller):
        rpc.return_value = {
            "id": CASE, "status": "approved", "decision_at": "2026-12-29T00:00:00Z",
            "decision_reason_code": "EVIDENCE_VERIFIED",
        }
        body = admin.AdminDecision(case_id=CASE, decision="approved", reason_code="EVIDENCE_VERIFIED")
        result = await admin.decide_identity_case(body, "Bearer token")
        caller.assert_called_once_with("Bearer token")
        rpc.assert_awaited_once_with("admin_decide_identity_case", {
            "p_case_id": CASE, "p_decision": "approved",
            "p_reason_code": "EVIDENCE_VERIFIED", "p_notes": None,
        }, "verified-user-jwt")
        self.assertEqual(result["status"], "approved")
        self.assertEqual(result["decision_by"], ACTOR)

    @patch.object(admin, "_caller_token", return_value=(ACTOR, "reviewer-jwt"))
    @patch.object(admin, "_caller_rpc", new_callable=AsyncMock)
    async def test_non_admin_database_rejection_is_not_overridden(self, rpc, caller):
        rpc.side_effect = HTTPException(403, "Platform super-admin authorization required")
        body = admin.AdminDecision(case_id=CASE, decision="rejected", reason_code="NOT_MATCHED")
        with self.assertRaises(HTTPException) as caught:
            await admin.decide_identity_case(body, "Bearer reviewer-token")
        self.assertEqual(caught.exception.status_code, 403)
        rpc.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
