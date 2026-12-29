import asyncio
import unittest
from unittest.mock import AsyncMock, patch
from fastapi import HTTPException

from app.routers.identity_global_admin import (
    get_jurisdiction_detail, get_global_identity_audit, get_platform_readiness,
)


class GlobalIdentityAdminReadTests(unittest.TestCase):
    def test_jurisdiction_detail_requires_bearer(self):
        with self.assertRaises(HTTPException) as ctx:
            asyncio.run(get_jurisdiction_detail("NG", authorization=None))
        self.assertEqual(ctx.exception.status_code, 401)

    def test_jurisdiction_detail_calls_scoped_rpc_with_user_jwt(self):
        result = {"country_code": "NG", "profile": {"country_code": "NG"}, "capabilities": [], "submissions": []}
        with patch("app.routers.identity_global_admin._caller_token", return_value=("actor", "jwt")), patch(
            "app.routers.identity_global_admin._caller_rpc", new=AsyncMock(return_value=result)
        ) as rpc:
            response = asyncio.run(get_jurisdiction_detail("NG", authorization="Bearer jwt"))
        self.assertEqual(response["country_code"], "NG")
        self.assertEqual(rpc.await_args.args[0], "identity_country_jurisdiction_detail")
        self.assertEqual(rpc.await_args.args[1], {"p_country_code": "NG"})
        self.assertEqual(rpc.await_args.args[2], "jwt")

    def test_jurisdiction_detail_rejects_bad_country_code(self):
        with self.assertRaises(HTTPException) as ctx:
            asyncio.run(get_jurisdiction_detail("nigeria", authorization="Bearer jwt"))
        self.assertEqual(ctx.exception.status_code, 422)

    def test_audit_feed_calls_scoped_paginated_rpc(self):
        result = {"events": [{"id": "1", "domain": "country_configuration"}], "total": 1, "limit": 50, "offset": 0}
        with patch("app.routers.identity_global_admin._caller_token", return_value=("actor", "jwt")), patch(
            "app.routers.identity_global_admin._caller_rpc", new=AsyncMock(return_value=result)
        ) as rpc:
            response = asyncio.run(get_global_identity_audit(country_code="NG", limit=50, offset=0, authorization="Bearer jwt"))
        self.assertEqual(response["total"], 1)
        self.assertEqual(rpc.await_args.args[0], "identity_global_audit_feed")
        self.assertEqual(rpc.await_args.args[1], {"p_country_code": "NG", "p_limit": 50, "p_offset": 0})
        self.assertEqual(rpc.await_args.args[2], "jwt")

    def test_audit_feed_requires_bearer(self):
        with self.assertRaises(HTTPException) as ctx:
            asyncio.run(get_global_identity_audit(country_code=None, limit=100, offset=0, authorization=None))
        self.assertEqual(ctx.exception.status_code, 401)

    def test_platform_readiness_reports_separate_provider_state(self):
        result = {"total_jurisdictions": 249, "platform_ready_jurisdictions": 249,
                  "provider_verification_deferred": True, "jurisdictions": []}
        with patch("app.routers.identity_global_admin._caller_token", return_value=("actor", "jwt")), patch(
            "app.routers.identity_global_admin._caller_rpc", new=AsyncMock(return_value=result)
        ) as rpc:
            response = asyncio.run(get_platform_readiness(country_code=None, authorization="Bearer jwt"))
        self.assertEqual(response["platform_ready_jurisdictions"], 249)
        self.assertTrue(response["provider_verification_deferred"])
        self.assertEqual(rpc.await_args.args[0], "identity_platform_readiness_list")
        self.assertEqual(rpc.await_args.args[1], {"p_country_code": None})
        self.assertEqual(rpc.await_args.args[2], "jwt")

    def test_platform_readiness_requires_bearer(self):
        with self.assertRaises(HTTPException) as ctx:
            asyncio.run(get_platform_readiness(country_code=None, authorization=None))
        self.assertEqual(ctx.exception.status_code, 401)


if __name__ == "__main__":
    unittest.main()
