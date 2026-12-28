import asyncio
import os
import unittest
from unittest.mock import Mock, patch

from fastapi import HTTPException
from pydantic import ValidationError

from app.routers.driver_verification import (
    DriverLicenseVerifyRequest,
    verify_driver_license,
)


class DriverLicenseVerificationTests(unittest.TestCase):
    def setUp(self):
        self.driver_patch = patch(
            "app.routers.driver_verification._driver_id",
            return_value="user-123456",
        )
        self.persist_patch = patch(
            "app.routers.driver_verification.persist_check",
            return_value={"id": "check-1"},
        )
        self.driver_patch.start()
        self.persist_patch.start()

    def tearDown(self):
        self.driver_patch.stop()
        self.persist_patch.stop()

    def payload(self, **overrides):
        data = {
            "license_number": "  ABC 12345 ",
            "first_name": " Ada ",
            "last_name": " Okafor ",
            "date_of_birth": "1995-04-12",
        }
        data.update(overrides)
        return DriverLicenseVerifyRequest(**data)

    @patch("app.routers.driver_verification.verify_supabase_token")
    @patch("app.routers.driver_verification.requests.post")
    def test_verified_response_normalizes_input_and_returns_safe_evidence(
        self, post, verify_token
    ):
        verify_token.return_value = {"sub": "user-123456"}
        response = Mock()
        response.status_code = 200
        response.headers = {"X-Reference": "ninja-ref-1"}
        response.json.return_value = {
            "verified": True,
            "recommendation": "accept",
            "score": 99,
            "fields": [{"field": "name", "match": True}],
        }
        post.return_value = response

        with patch.dict(os.environ, {"NINJA_SECRET_KEY": "test-secret"}):
            result = asyncio.run(
                verify_driver_license(self.payload(), "Bearer test-token")
            )

        sent = post.call_args.kwargs["json"]
        self.assertEqual(sent["idNumber"], "ABC12345")
        self.assertEqual(sent["firstName"], "Ada")
        self.assertEqual(sent["lastName"], "Okafor")
        self.assertTrue(result["verified"])
        self.assertEqual(result["verdict"], "verified")
        self.assertEqual(result["reference"], "ninja-ref-1")
        self.assertNotIn("idNumber", result)
        self.assertTrue(result["persisted"])

    @patch("app.routers.driver_verification.verify_supabase_token")
    @patch("app.routers.driver_verification.requests.post")
    def test_unverified_or_review_response_never_passes(self, post, verify_token):
        verify_token.return_value = {"sub": "user-1"}
        response = Mock()
        response.status_code = 200
        response.headers = {}
        response.json.return_value = {
            "verified": False,
            "recommendation": "review",
            "score": 62,
            "fields": [],
        }
        post.return_value = response
        with patch.dict(os.environ, {"NINJA_SECRET_KEY": "test-secret"}):
            result = asyncio.run(
                verify_driver_license(self.payload(), "Bearer token")
            )
        self.assertFalse(result["verified"])
        self.assertEqual(result["verdict"], "review")

    def test_missing_bearer_token_is_rejected(self):
        with self.assertRaises(HTTPException) as ctx:
            asyncio.run(verify_driver_license(self.payload(), None))
        self.assertEqual(ctx.exception.status_code, 401)

    @patch("app.routers.driver_verification.verify_supabase_token")
    def test_invalid_token_is_rejected(self, verify_token):
        verify_token.side_effect = ValueError("bad token")
        with self.assertRaises(HTTPException) as ctx:
            asyncio.run(
                verify_driver_license(self.payload(), "Bearer invalid")
            )
        self.assertEqual(ctx.exception.status_code, 401)

    @patch("app.routers.driver_verification.verify_supabase_token")
    def test_impossible_date_is_rejected(self, verify_token):
        verify_token.return_value = {"sub": "user-1"}
        with self.assertRaises(HTTPException) as ctx:
            asyncio.run(
                verify_driver_license(
                    self.payload(date_of_birth="1995-02-30"), "Bearer token"
                )
            )
        self.assertEqual(ctx.exception.status_code, 422)

    def test_invalid_date_format_is_rejected_by_request_model(self):
        with self.assertRaises(ValidationError):
            self.payload(date_of_birth="12-04-1995")

    @patch("app.routers.driver_verification.verify_supabase_token")
    def test_missing_provider_secret_returns_service_unavailable(self, verify_token):
        verify_token.return_value = {"sub": "user-1"}
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(HTTPException) as ctx:
                asyncio.run(
                    verify_driver_license(self.payload(), "Bearer token")
                )
        self.assertEqual(ctx.exception.status_code, 503)

    @patch("app.routers.driver_verification.verify_supabase_token")
    @patch("app.routers.driver_verification.requests.post")
    def test_provider_rate_limit_is_not_treated_as_verification(
        self, post, verify_token
    ):
        verify_token.return_value = {"sub": "user-1"}
        response = Mock()
        response.status_code = 429
        post.return_value = response
        with patch.dict(os.environ, {"NINJA_SECRET_KEY": "test-secret"}):
            with self.assertRaises(HTTPException) as ctx:
                asyncio.run(
                    verify_driver_license(self.payload(), "Bearer token")
                )
        self.assertEqual(ctx.exception.status_code, 503)

    @patch("app.routers.driver_verification.verify_supabase_token")
    @patch("app.routers.driver_verification.requests.post")
    def test_malformed_provider_json_is_rejected(self, post, verify_token):
        verify_token.return_value = {"sub": "user-1"}
        response = Mock()
        response.status_code = 200
        response.json.side_effect = ValueError("not json")
        post.return_value = response
        with patch.dict(os.environ, {"NINJA_SECRET_KEY": "test-secret"}):
            with self.assertRaises(HTTPException) as ctx:
                asyncio.run(
                    verify_driver_license(self.payload(), "Bearer token")
                )
        self.assertEqual(ctx.exception.status_code, 502)


if __name__ == "__main__":
    unittest.main()
