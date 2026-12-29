import unittest
from unittest.mock import AsyncMock, patch
from fastapi import HTTPException

from app.routers import identity_onboarding as onboarding


class IdentityOnboardingTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.body = onboarding.CreateCase(
            subject_role="individual",
            residence_country_code="NG",
            nationality_country_code="NG",
            idempotency_key="signup-0001",
            payload={"preferred_language": "en"},
        )

    @patch.object(onboarding, "_user_id", return_value="00000000-0000-0000-0000-000000000001")
    @patch.object(onboarding, "_request", new_callable=AsyncMock)
    async def test_creates_applicant_owned_case(self, request, user):
        request.side_effect = [
            [{"code": "NG"}],
            [{"user_id": "00000000-0000-0000-0000-000000000001", "role": "user"}],
            [],
            [{"id": "case-1", "status": "draft"}],
        ]
        result = await onboarding.create_case(self.body, "Bearer valid")
        self.assertEqual(result["case"]["id"], "case-1")
        self.assertFalse(result["idempotent_replay"])
        insert = request.await_args_list[-1]
        self.assertEqual(insert.args[0], "POST")
        self.assertEqual(insert.kwargs["body"]["user_id"], "00000000-0000-0000-0000-000000000001")

    @patch.object(onboarding, "_user_id", return_value="00000000-0000-0000-0000-000000000001")
    @patch.object(onboarding, "_request", new_callable=AsyncMock)
    async def test_rejects_disabled_country(self, request, user):
        request.return_value = []
        with self.assertRaises(HTTPException) as caught:
            await onboarding.create_case(self.body, "Bearer valid")
        self.assertEqual(caught.exception.status_code, 422)
        self.assertEqual(request.await_count, 1)

    @patch.object(onboarding, "_user_id", return_value="00000000-0000-0000-0000-000000000001")
    @patch.object(onboarding, "_request", new_callable=AsyncMock)
    async def test_rejects_role_escalation(self, request, user):
        request.side_effect = [[{"code": "NG"}], [{"user_id": "00000000-0000-0000-0000-000000000001", "role": "buyer"}]]
        with self.assertRaises(HTTPException) as caught:
            await onboarding.create_case(self.body, "Bearer valid")
        self.assertEqual(caught.exception.status_code, 403)

    @patch.object(onboarding, "_user_id", return_value="00000000-0000-0000-0000-000000000001")
    @patch.object(onboarding, "_request", new_callable=AsyncMock)
    async def test_replays_same_idempotency_key(self, request, user):
        case = {"id": "case-1", "subject_role": "individual",
                "residence_country_code": "NG", "nationality_country_code": "NG",
                "operating_country_code": None, "status": "draft"}
        request.side_effect = [[{"code": "NG"}],
                               [{"user_id": "00000000-0000-0000-0000-000000000001", "role": "user"}],
                               [case]]
        result = await onboarding.create_case(self.body, "Bearer valid")
        self.assertTrue(result["idempotent_replay"])
        self.assertEqual(request.await_count, 3)

    def test_rejects_sensitive_payload_fields(self):
        bad = onboarding.CreateCase(
            subject_role="individual", residence_country_code="NG",
            idempotency_key="signup-0002", payload={"nin": "123"}
        )
        with patch.object(onboarding, "_user_id", return_value="00000000-0000-0000-0000-000000000001"):
            with self.assertRaises(HTTPException) as caught:
                # No database call should occur for a forbidden payload.
                import asyncio
                asyncio.run(onboarding.create_case(bad, "Bearer valid"))
        self.assertEqual(caught.exception.status_code, 422)


if __name__ == "__main__":
    unittest.main()
