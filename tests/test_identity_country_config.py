import asyncio
import unittest
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from fastapi import HTTPException
from pydantic import ValidationError

from app.routers.identity_country_config import (
    CountryConfigSubmission, CountryConfigReview, list_country_config_submissions,
    submit_country_configuration, review_country_configuration, activate_country_configuration,
)


def valid_config():
    return {
        "identity_types": ["natural_person"],
        "document_types": [{"type": "passport", "required": True}],
        "verification_methods": ["document_review"],
        "manual_review_allowed": True,
        "data_residency_required": False,
        "jurisdiction_class": "sovereign_state",
        "privacy_regime": "example-privacy-law",
        "policy_requirements": [{"subject_type": "person", "identity_type": "passport", "requirement": "required", "effective_from": "2026-01-01"}],
    }


class CountryConfigControlPlaneTests(unittest.TestCase):
    def test_rejects_non_https_legal_evidence(self):
        with self.assertRaises(ValidationError):
            CountryConfigSubmission(country_code="NG", configuration=valid_config(),
                legal_evidence_reference="http://not-secure.example/legal", reason_code="LEGAL_REVIEW")

    def test_rejects_extra_fields(self):
        with self.assertRaises(ValidationError):
            CountryConfigReview(decision="approved", reason_code="REVIEW_OK", is_super_admin=True)

    def test_rejects_invalid_decision(self):
        with self.assertRaises(ValidationError):
            CountryConfigReview(decision="activate", reason_code="REVIEW_OK")

    def test_missing_bearer_is_denied(self):
        with self.assertRaises(HTTPException) as ctx:
            asyncio.run(list_country_config_submissions(authorization=None))
        self.assertEqual(ctx.exception.status_code, 401)

    def test_submission_forwards_country_and_evidence_to_caller_jwt_rpc(self):
        body = CountryConfigSubmission(country_code="NG", configuration=valid_config(),
            legal_evidence_reference="https://example.gov.ng/identity-law", reason_code="LEGAL_REVIEW")
        result = {"id": str(uuid4()), "country_code": "NG", "revision": 1, "status": "submitted"}
        with patch("app.routers.identity_country_config._caller_token", return_value=("actor-id", "user-jwt")) as _, patch("app.routers.identity_country_config._caller_rpc", new=AsyncMock(return_value=result)) as rpc:
            response = asyncio.run(submit_country_configuration(body, authorization="Bearer user-jwt"))
        self.assertEqual(response["submission"]["status"], "submitted")
        self.assertEqual(rpc.await_args.args[0], "identity_country_config_submit")
        self.assertEqual(rpc.await_args.args[2], "user-jwt")
        self.assertEqual(rpc.await_args.args[1]["p_country_code"], "NG")

    def test_review_calls_separate_platform_review_rpc(self):
        config_id = uuid4()
        body = CountryConfigReview(decision="approved", reason_code="LEGAL_APPROVED")
        result = {"id": str(config_id), "status": "approved"}
        with patch("app.routers.identity_country_config._caller_token", return_value=("reviewer-id", "user-jwt")), patch("app.routers.identity_country_config._caller_rpc", new=AsyncMock(return_value=result)) as rpc:
            response = asyncio.run(review_country_configuration(config_id, body, authorization="Bearer user-jwt"))
        self.assertEqual(response["review"]["status"], "approved")
        self.assertEqual(rpc.await_args.args[0], "identity_country_config_review")
        self.assertEqual(rpc.await_args.args[2], "user-jwt")

    def test_activation_uses_distinct_database_rpc(self):
        config_id = uuid4()
        result = {"configuration_id": str(config_id), "activated": True}
        with patch("app.routers.identity_country_config._caller_token", return_value=("activator-id", "user-jwt")), patch("app.routers.identity_country_config._caller_rpc", new=AsyncMock(return_value=result)) as rpc:
            response = asyncio.run(activate_country_configuration(config_id, authorization="Bearer user-jwt"))
        self.assertTrue(response["activation"]["activated"])
        self.assertEqual(rpc.await_args.args[0], "identity_country_config_activate")
        self.assertEqual(rpc.await_args.args[2], "user-jwt")


if __name__ == "__main__":
    unittest.main()
