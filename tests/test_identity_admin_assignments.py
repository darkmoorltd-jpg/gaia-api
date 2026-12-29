import asyncio
import unittest
from unittest.mock import AsyncMock, patch
from uuid import UUID
from pydantic import ValidationError
from fastapi import HTTPException

from app.routers.identity_admin import (
    GrantCountryAdmin, RevokeCountryAdmin, _caller_token, _caller_rpc, _resolve_auth_user_id_by_email,
)
from app.routers.identity_review import review_case


class IdentityAdminAssignmentInputTests(unittest.TestCase):
    def test_grant_requires_uuid_country_and_reason(self):
        with self.assertRaises(ValidationError):
            GrantCountryAdmin(admin_user_id="not-a-uuid", country_code="NG", reason_code="GRANT")

    def test_grant_keeps_uuid_target_compatibility(self):
        body = GrantCountryAdmin(admin_user_id="00000000-0000-0000-0000-000000000001", country_code="NG", reason_code="GRANT")
        self.assertEqual(str(body.admin_user_id), "00000000-0000-0000-0000-000000000001")
        self.assertIsNone(body.admin_email)

    def test_grant_accepts_normalized_existing_account_email(self):
        body = GrantCountryAdmin(admin_email="  ADMIN@EXAMPLE.COM ", country_code="NG", reason_code="GRANT")
        self.assertEqual(body.admin_email, "admin@example.com")
        self.assertIsNone(body.admin_user_id)

    def test_grant_requires_exactly_one_target(self):
        with self.assertRaises(ValidationError):
            GrantCountryAdmin(country_code="NG", reason_code="GRANT")
        with self.assertRaises(ValidationError):
            GrantCountryAdmin(admin_user_id="00000000-0000-0000-0000-000000000001", admin_email="admin@example.com", country_code="NG", reason_code="GRANT")

    def test_grant_rejects_invalid_email(self):
        with self.assertRaises(ValidationError):
            GrantCountryAdmin(admin_email="not-an-email", country_code="NG", reason_code="GRANT")

    def test_grant_rejects_extra_privilege_fields(self):
        with self.assertRaises(ValidationError):
            GrantCountryAdmin(
                admin_user_id="00000000-0000-0000-0000-000000000001",
                country_code="NG", reason_code="GRANT", is_platform_admin=True,
            )

    def test_revoke_requires_reason(self):
        with self.assertRaises(ValidationError):
            RevokeCountryAdmin(assignment_id="00000000-0000-0000-0000-000000000001", reason_code="")

    def test_missing_bearer_is_denied(self):
        with self.assertRaises(HTTPException) as ctx:
            _caller_token(None)
        self.assertEqual(ctx.exception.status_code, 401)

    @patch("app.routers.identity_admin.verify_supabase_token", return_value={"sub": "00000000-0000-0000-0000-000000000010"})
    @patch("app.routers.identity_admin.SUPABASE_KEY", "service-key")
    def test_actor_identity_comes_from_verified_token(self, _verify):
        actor, token = _caller_token("Bearer caller-jwt")
        self.assertEqual(actor, "00000000-0000-0000-0000-000000000010")
        self.assertEqual(token, "caller-jwt")


class _FakeResponse:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self._payload = payload
    def json(self):
        return self._payload


class _FakeClient:
    def __init__(self, *args, **kwargs): pass
    last_headers = None
    last_url = None
    next_response = _FakeResponse(200, {"assignment_id": "x"})
    async def __aenter__(self): return self
    async def __aexit__(self, *args): return False
    async def get(self, url, headers=None, params=None):
        type(self).last_headers = headers
        type(self).last_url = url
        type(self).last_params = params
        return type(self).next_response
    async def post(self, url, headers=None, json=None):
        type(self).last_headers = headers
        type(self).last_url = url
        type(self).last_json = json
        return type(self).next_response


class IdentityAdminRpcTests(unittest.TestCase):
    def test_rpc_forwards_real_user_jwt_not_service_role(self):
        with patch("app.routers.identity_admin.httpx.AsyncClient", _FakeClient), \
             patch("app.routers.identity_admin.SUPABASE_KEY", "service-key"):
            result = asyncio.run(_caller_rpc("identity_admin_list_assignments", {}, "actual-user-jwt"))
        self.assertEqual(result, {"assignment_id": "x"})
        self.assertEqual(_FakeClient.last_headers["Authorization"], "Bearer actual-user-jwt")
        self.assertEqual(_FakeClient.last_headers["apikey"], "service-key")

    def test_database_denial_is_returned_as_forbidden(self):
        _FakeClient.next_response = _FakeResponse(403, {"message": "IDENTITY_PLATFORM_ADMIN_REQUIRED"})
        try:
            with patch("app.routers.identity_admin.httpx.AsyncClient", _FakeClient), \
                 patch("app.routers.identity_admin.SUPABASE_KEY", "service-key"):
                with self.assertRaises(HTTPException) as ctx:
                    asyncio.run(_caller_rpc("identity_admin_grant_country_admin", {}, "non-admin-jwt"))
            self.assertEqual(ctx.exception.status_code, 403)
        finally:
            _FakeClient.next_response = _FakeResponse(200, {"assignment_id": "x"})


class IdentityAdminEmailResolutionTests(unittest.TestCase):
    def test_resolves_existing_auth_account_by_case_insensitive_email(self):
        _FakeClient.next_response = _FakeResponse(200, {"users": [{"id": "00000000-0000-0000-0000-000000000021", "email": "Admin@Example.com"}]})
        try:
            with patch("app.routers.identity_admin.httpx.AsyncClient", _FakeClient), patch("app.routers.identity_admin.SUPABASE_KEY", "service-key"):
                result = asyncio.run(_resolve_auth_user_id_by_email("admin@example.com"))
            self.assertEqual(str(result), "00000000-0000-0000-0000-000000000021")
            self.assertEqual(_FakeClient.last_params, {"page": 1, "per_page": 1000})
        finally:
            _FakeClient.next_response = _FakeResponse(200, {"assignment_id": "x"})

    def test_missing_auth_account_returns_404(self):
        _FakeClient.next_response = _FakeResponse(200, {"users": []})
        try:
            with patch("app.routers.identity_admin.httpx.AsyncClient", _FakeClient), patch("app.routers.identity_admin.SUPABASE_KEY", "service-key"):
                with self.assertRaises(HTTPException) as ctx:
                    asyncio.run(_resolve_auth_user_id_by_email("missing@example.com"))
            self.assertEqual(ctx.exception.status_code, 404)
        finally:
            _FakeClient.next_response = _FakeResponse(200, {"assignment_id": "x"})


class IdentityAdminCountryIsolationTests(unittest.TestCase):
    def test_admin_cannot_open_case_outside_assigned_country(self):
        case = {
            "id": "00000000-0000-0000-0000-000000000099",
            "subject_role": "farmer",
            "residence_country_code": "GH",
            "nationality_country_code": "GH",
            "operating_country_code": "GH",
            "status": "manual_review",
        }
        with patch("app.routers.identity_review._actor", return_value=("admin-1", "jwt")), \
             patch("app.routers.identity_review._assignments", new=AsyncMock(return_value=[{"country_code": "NG"}])), \
             patch("app.routers.identity_review._db", new=AsyncMock(return_value=[case])) as db:
            with self.assertRaises(HTTPException) as ctx:
                asyncio.run(review_case(case["id"], role="admin", authorization="Bearer jwt"))
        self.assertEqual(ctx.exception.status_code, 404)
        self.assertEqual(db.await_count, 1)

    def test_admin_can_open_case_inside_assigned_country(self):
        case = {
            "id": "00000000-0000-0000-0000-000000000098",
            "subject_role": "farmer",
            "residence_country_code": "NG",
            "nationality_country_code": "NG",
            "operating_country_code": "NG",
            "status": "manual_review",
        }
        async def db_side_effect(method, table, **kwargs):
            return {
                "identity_onboarding_cases": [case],
                "identity_onboarding_documents": [],
                "identity_verification_attempts": [],
                "identity_onboarding_recommendations": [],
                "identity_onboarding_audit": [],
            }.get(table, [])
        with patch("app.routers.identity_review._actor", return_value=("admin-1", "jwt")), \
             patch("app.routers.identity_review._assignments", new=AsyncMock(return_value=[{"country_code": "NG"}])), \
             patch("app.routers.identity_review._db", new=AsyncMock(side_effect=db_side_effect)):
            result = asyncio.run(review_case(case["id"], role="admin", authorization="Bearer jwt"))
        self.assertEqual(result["case"]["id"], case["id"])


if __name__ == "__main__":
    unittest.main()
