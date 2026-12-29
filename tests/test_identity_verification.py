import unittest
from unittest.mock import AsyncMock, patch
from uuid import UUID

from fastapi import HTTPException
from pydantic import SecretStr

from app.identity.adapters import IdentityVerificationResult, VerificationStatus
from app.routers import identity_verification as verification


ACTOR = "00000000-0000-0000-0000-000000000001"
CASE = "00000000-0000-0000-0000-000000000002"


class StubAdapter:
    country_code = "NG"
    provider_key = "nigeria_nin_stub"
    identity_types = frozenset({"nin"})

    async def verify(self, request):
        self.last_request = request
        return IdentityVerificationResult(
            status=VerificationStatus.VERIFIED,
            provider_key=self.provider_key,
            provider_reference="provider-ref-safe",
            result_code="MATCH",
            evidence_digest="a" * 64,
        )


class CaseVerificationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.body = verification.StartVerification(
            identity_type="nin", identifier=SecretStr("12345678901"),
            claims={"given_name": "Ada"}, idempotency_key="verify-request-00001",
        )
        self.case = {
            "id": CASE, "user_id": ACTOR, "subject_role": "farmer",
            "residence_country_code": "NG", "operating_country_code": None,
            "status": "draft",
        }
        self.policy = [{
            "identity_type": "nin", "requirement": "required",
            "effective_from": None, "effective_to": None,
            "legal_basis_reference": "approved-evidence-ref", "reviewed_at": "2026-01-01T00:00:00Z",
        }]

    @patch.object(verification, "_actor", return_value=(ACTOR, "token"))
    @patch.object(verification, "_db", new_callable=AsyncMock)
    async def test_case_owner_cannot_verify_another_users_case(self, db, actor):
        db.return_value = []
        with self.assertRaises(HTTPException) as caught:
            await verification.start_case_verification(UUID(CASE), self.body, "Bearer token")
        self.assertEqual(caught.exception.status_code, 404)
        db.assert_awaited_once()

    @patch.object(verification, "_actor", return_value=(ACTOR, "token"))
    @patch.object(verification, "_db", new_callable=AsyncMock)
    async def test_idempotency_replay_is_bound_to_same_case(self, db, actor):
        db.side_effect = [
            [self.case],
            [{"id": "attempt-1", "case_id": "00000000-0000-0000-0000-000000000099",
              "status": "pending", "provider_key": "nigeria_nin_stub"}],
        ]
        with self.assertRaises(HTTPException) as caught:
            await verification.start_case_verification(UUID(CASE), self.body, "Bearer token")
        self.assertEqual(caught.exception.status_code, 409)
        self.assertEqual(db.await_count, 2)

    @patch.object(verification, "_actor", return_value=(ACTOR, "token"))
    @patch.object(verification, "_db", new_callable=AsyncMock)
    async def test_missing_adapter_fails_closed_without_creating_attempt(self, db, actor):
        db.side_effect = [
            [self.case], [], [{"review_status": "approved",
                              "identity_rules_status": "approved",
                              "legal_evidence_reference": "legal-ref", "reviewed_at": "2026-01-01"}],
            self.policy, [{"id": "capability"}],
            [{"provider_key": "nigeria_nin_stub", "identity_type": "nin", "status": "verified"}],
        ]
        with self.assertRaises(HTTPException) as caught:
            await verification.start_case_verification(UUID(CASE), self.body, "Bearer token")
        self.assertEqual(caught.exception.status_code, 409)
        self.assertIn("runtime adapter", caught.exception.detail)
        self.assertFalse(any(call.args[0] == "POST" for call in db.await_args_list))

    @patch.object(verification, "_actor", return_value=(ACTOR, "token"))
    @patch.object(verification, "_db", new_callable=AsyncMock)
    async def test_verified_adapter_result_is_linked_to_case_and_audited(self, db, actor):
        adapter = StubAdapter()
        db.side_effect = [
            [self.case], [], [{"review_status": "approved",
                              "identity_rules_status": "approved",
                              "legal_evidence_reference": "legal-ref", "reviewed_at": "2026-01-01"}],
            self.policy, [{"id": "capability"}],
            [{"provider_key": "nigeria_nin_stub", "identity_type": "nin", "status": "verified"}],
            [{"id": "attempt-id"}],
            [{"id": "attempt-id", "status": "verified"}],
            [{"id": CASE, "status": "manual_review"}],
            [{"id": 1}],
        ]
        with patch.object(verification.IDENTITY_ADAPTERS, "resolve", return_value=adapter):
            result = await verification.start_case_verification(UUID(CASE), self.body, "Bearer token")
        self.assertEqual(result["attempt"]["status"], "verified")
        self.assertEqual(result["final_approval_authority"], "country_admin")
        insert = db.await_args_list[6].kwargs["body"]
        self.assertEqual(insert["case_id"], CASE)
        self.assertEqual(insert["subject_user_id"], ACTOR)
        self.assertNotIn("12345678901", repr([call.kwargs.get("body") for call in db.await_args_list]))
        self.assertEqual(adapter.last_request.identifier, "12345678901")
        case_transition = db.await_args_list[9]
        self.assertEqual(case_transition.args[0], "PATCH")
        self.assertEqual(case_transition.kwargs["body"]["status"], "manual_review")
        audit = db.await_args_list[10].kwargs["body"]
        self.assertEqual(audit["action"], "identity_verification_result_recorded")
        self.assertEqual(audit["metadata"]["result_code"], "MATCH")

    @patch.object(verification, "_actor", return_value=(ACTOR, "token"))
    @patch.object(verification, "_db", new_callable=AsyncMock)
    async def test_provider_failure_is_recorded_without_exposing_exception(self, db, actor):
        class BrokenAdapter(StubAdapter):
            async def verify(self, request):
                raise RuntimeError("provider response contains 12345678901")
        adapter = BrokenAdapter()
        db.side_effect = [
            [self.case], [], [{"review_status": "approved",
                              "identity_rules_status": "approved",
                              "legal_evidence_reference": "legal-ref", "reviewed_at": "2026-01-01"}],
            self.policy, [{"id": "capability"}],
            [{"provider_key": "nigeria_nin_stub", "identity_type": "nin", "status": "verified"}],
            [{"id": "attempt-id"}], [{"id": "attempt-id"}], [{"id": 1}],
        ]
        with patch.object(verification.IDENTITY_ADAPTERS, "resolve", return_value=adapter):
            with self.assertRaises(HTTPException) as caught:
                await verification.start_case_verification(UUID(CASE), self.body, "Bearer token")
        self.assertEqual(caught.exception.status_code, 502)
        self.assertNotIn("12345678901", caught.exception.detail)
        self.assertEqual(db.await_args_list[8].kwargs["body"]["status"], "failed")
        self.assertEqual(db.await_args_list[9].kwargs["body"]["action"], "identity_verification_failed")


if __name__ == "__main__":
    unittest.main()
