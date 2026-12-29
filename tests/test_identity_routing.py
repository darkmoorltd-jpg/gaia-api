import unittest
from datetime import date

from app.routers.identity import _policy_is_effective, _adapter_is_registered, IDENTITY_ADAPTERS
from app.identity.adapters import IdentityAdapterError


class IdentityRoutingTests(unittest.TestCase):
    def test_policy_without_dates_is_effective(self):
        self.assertTrue(_policy_is_effective({}, date(2026, 12, 29)))

    def test_policy_not_yet_effective_is_rejected(self):
        self.assertFalse(_policy_is_effective({"effective_from": "2027-01-01"}, date(2026, 12, 29)))

    def test_expired_policy_is_rejected(self):
        self.assertFalse(_policy_is_effective({"effective_to": "2026-12-28"}, date(2026, 12, 29)))

    def test_malformed_policy_date_fails_closed(self):
        self.assertFalse(_policy_is_effective({"effective_from": "not-a-date"}, date(2026, 12, 29)))

    def test_no_adapter_is_never_reported_operational(self):
        self.assertFalse(_adapter_is_registered("NG", "nigeria_nin", "nin"))

    def test_unregistered_adapter_lookup_is_fail_closed(self):
        with self.assertRaises(IdentityAdapterError):
            IDENTITY_ADAPTERS.resolve("NG", "nigeria_nin", "nin")


if __name__ == "__main__":
    unittest.main()
