import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException

from app.routers.identity_orchestration import (
    _readiness_payload,
    get_global_identity_readiness,
)


class GlobalIdentityReadinessTests(unittest.TestCase):
    def test_manual_review_only_requires_database_approved_legal_path(self):
        item = _readiness_payload({
            "country_code": "NG",
            "country_name": "Nigeria",
            "registration_enabled": True,
            "jurisdiction_approved": True,
            "jurisdiction_review_status": "approved",
            "identity_rules_status": "approved",
            "approved_policy_count": 1,
            "approved_manual_review_policy_count": 1,
            "capability_count": 10,
            "verified_personal_identity_count": 0,
            "verified_provider_count": 0,
            "identity_readiness_status": "manual_review_only",
            "readiness_reason_code": "MANUAL_REVIEW_ONLY_NO_PROVIDER",
        })
        self.assertEqual(item["identity_readiness_status"], "manual_review_only")

    def test_verified_provider_without_runtime_adapter_is_not_operational(self):
        item = _readiness_payload({
            "country_code": "GB",
            "country_name": "United Kingdom",
            "registration_enabled": True,
            "jurisdiction_approved": True,
            "jurisdiction_review_status": "approved",
            "identity_rules_status": "approved",
            "approved_policy_count": 2,
            "approved_manual_review_policy_count": 0,
            "capability_count": 10,
            "verified_personal_identity_count": 1,
            "verified_provider_count": 1,
            "identity_readiness_status": "operational",
            "readiness_reason_code": None,
        })
        self.assertEqual(item["identity_readiness_status"], "provider_integration_pending")
        self.assertEqual(item["readiness_reason_code"], "VERIFIED_PROVIDER_HAS_NO_RUNTIME_ADAPTER")

    def test_unreviewed_country_never_becomes_manual_review_only(self):
        item = _readiness_payload({
            "country_code": "BR",
            "country_name": "Brazil",
            "registration_enabled": True,
            "jurisdiction_approved": False,
            "jurisdiction_review_status": "not_reviewed",
            "identity_rules_status": "not_reviewed",
            "approved_policy_count": 0,
            "approved_manual_review_policy_count": 0,
            "capability_count": 10,
            "verified_personal_identity_count": 0,
            "verified_provider_count": 0,
            "identity_readiness_status": "not_configured",
            "readiness_reason_code": "JURISDICTION_NOT_APPROVED",
        })
        self.assertEqual(item["identity_readiness_status"], "not_configured")
        self.assertFalse(item["jurisdiction_approved"])

    def test_missing_bearer_is_denied(self):
        with self.assertRaises(HTTPException) as ctx:
            asyncio.run(get_global_identity_readiness(authorization=None))
        self.assertEqual(ctx.exception.status_code, 401)

    def test_all_country_endpoint_returns_coverage_summary(self):
        rows = [
            {"country_code": f"C{i:02}", "identity_readiness_status": "not_configured"}
            for i in range(249)
        ]
        with patch("app.routers.identity_orchestration.SERVICE_KEY", "service-key"), \
             patch("app.routers.identity_orchestration._verify_bearer", return_value="user-1"), \
             patch("app.routers.identity_orchestration._rest_get", new=AsyncMock(return_value=rows)):
            result = asyncio.run(get_global_identity_readiness(authorization="Bearer token"))
        self.assertEqual(result["total_countries"], 249)
        self.assertTrue(result["coverage_complete"])
        self.assertEqual(result["readiness_counts"]["not_configured"], 249)


if __name__ == "__main__":
    unittest.main()
