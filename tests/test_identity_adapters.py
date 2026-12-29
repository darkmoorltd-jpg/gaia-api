import unittest

from app.identity.adapters import (
    IdentityAdapterError,
    IdentityAdapterRegistry,
    IdentityVerificationRequest,
    IdentityVerificationResult,
    VerificationStatus,
)


class StubAdapter:
    country_code = "NG"
    provider_key = "nigeria_nin_stub"
    identity_types = frozenset({"nin"})

    async def verify(self, request):
        return IdentityVerificationResult(
            status=VerificationStatus.VERIFIED,
            provider_key=self.provider_key,
            provider_reference="provider-ref-123",
            result_code="MATCH",
        )


class IdentityContractTests(unittest.TestCase):
    def test_local_identity_request_requires_country_context(self):
        with self.assertRaises(ValueError):
            IdentityVerificationRequest(
                country_code="ng",
                identity_type="nin",
                subject_user_id="user-1",
                correlation_id="corr-1",
                idempotency_key="request-key-000001",
                identifier="12345678901",
            )

    def test_identifier_is_not_in_repr(self):
        request = IdentityVerificationRequest(
            country_code="NG",
            identity_type="nin",
            subject_user_id="user-1",
            correlation_id="corr-1",
            idempotency_key="request-key-000001",
            identifier="12345678901",
        )
        self.assertNotIn("12345678901", repr(request))

    def test_unsupported_country_fails_closed(self):
        registry = IdentityAdapterRegistry()
        with self.assertRaises(IdentityAdapterError):
            registry.resolve("US", "unknown_provider", "national_id")

    def test_registered_adapter_is_scoped_to_country_and_identity_type(self):
        registry = IdentityAdapterRegistry()
        adapter = StubAdapter()
        registry.register(adapter)
        self.assertIs(registry.resolve("NG", "nigeria_nin_stub", "nin"), adapter)
        with self.assertRaises(IdentityAdapterError):
            registry.resolve("NG", "nigeria_nin_stub", "bvn")

    def test_duplicate_adapter_registration_is_rejected(self):
        registry = IdentityAdapterRegistry()
        registry.register(StubAdapter())
        with self.assertRaises(ValueError):
            registry.register(StubAdapter())

    def test_provider_result_rejects_unsafe_codes(self):
        with self.assertRaises(ValueError):
            IdentityVerificationResult(
                status=VerificationStatus.FAILED,
                provider_key="provider_x",
                result_code="raw response with PII",
            )


if __name__ == "__main__":
    unittest.main()
