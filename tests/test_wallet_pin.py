import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fastapi import HTTPException

from app.routers import wallet_pin


class FakeQuery:
    def __init__(self, data):
        self.data = data

    def select(self, _columns):
        return self

    def eq(self, _column, _value):
        return self

    def limit(self, _count):
        return self

    def execute(self):
        return SimpleNamespace(data=self.data)


class FakeClient:
    def __init__(self, tables=None, rpc_response=None, error=None):
        self.tables = tables or {}
        self.rpc_response = rpc_response
        self.error = error
        self.rpc_calls = []

    def table(self, name):
        if self.error:
            raise self.error
        return FakeQuery(self.tables.get(name, []))

    def rpc(self, name, params):
        self.rpc_calls.append((name, params))
        if self.error:
            raise self.error
        return SimpleNamespace(execute=lambda: SimpleNamespace(data=self.rpc_response))


class WalletHasPinTests(unittest.IsolatedAsyncioTestCase):
    async def test_legacy_profile_only_pin_is_reported_as_configured(self):
        client = FakeClient(tables={
            "farmer_wallets": [{"pin_hash": None}],
            "user_profiles": [{"wallet_pin_hash": "legacy-hash"}],
        })
        with patch.object(wallet_pin, "auth_user", return_value={"sub": "user-1"}), \
             patch.object(wallet_pin, "svc", return_value=client):
            result = await wallet_pin.wallet_has_pin("Bearer token")
        self.assertEqual(result, {"has_pin": True})

    async def test_no_wallet_or_profile_pin_returns_false(self):
        client = FakeClient(tables={"farmer_wallets": [], "user_profiles": []})
        with patch.object(wallet_pin, "auth_user", return_value={"sub": "user-1"}), \
             patch.object(wallet_pin, "svc", return_value=client):
            result = await wallet_pin.wallet_has_pin("Bearer token")
        self.assertEqual(result, {"has_pin": False})

    async def test_status_lookup_fails_closed(self):
        client = FakeClient(error=RuntimeError("database unavailable"))
        with patch.object(wallet_pin, "auth_user", return_value={"sub": "user-1"}), \
             patch.object(wallet_pin, "svc", return_value=client):
            with self.assertRaises(HTTPException) as caught:
                await wallet_pin.wallet_has_pin("Bearer token")
        self.assertEqual(caught.exception.status_code, 503)


class WalletPinVerificationTests(unittest.TestCase):
    def test_verification_uses_atomic_database_rpc(self):
        client = FakeClient(rpc_response={"ok": True, "upgraded": True})
        with patch.object(wallet_pin, "svc", return_value=client):
            self.assertTrue(wallet_pin.check_pin("user-1", "4826"))
        self.assertEqual(client.rpc_calls[0][0], "gaia_wallet_pin_verify_v2")
        self.assertEqual(client.rpc_calls[0][1]["p_user_id"], "user-1")
        self.assertEqual(client.rpc_calls[0][1]["p_pin"], "4826")
        self.assertTrue(client.rpc_calls[0][1]["p_legacy_hash"])

    def test_invalid_pin_is_rejected_before_database_call(self):
        client = FakeClient(rpc_response={"ok": True})
        with patch.object(wallet_pin, "svc", return_value=client):
            with self.assertRaises(HTTPException) as caught:
                wallet_pin.check_pin("user-1", "123")
        self.assertEqual(caught.exception.status_code, 400)
        self.assertEqual(client.rpc_calls, [])

    def test_database_error_never_authenticates(self):
        client = FakeClient(error=RuntimeError("database unavailable"))
        with patch.object(wallet_pin, "svc", return_value=client):
            with self.assertRaises(HTTPException) as caught:
                wallet_pin.check_pin("user-1", "4826")
        self.assertEqual(caught.exception.status_code, 503)

    def test_lockout_is_returned_as_rate_limit(self):
        with self.assertRaises(HTTPException) as caught:
            wallet_pin.enforce_pin_result({"ok": False, "code": "PIN_LOCKED"})
        self.assertEqual(caught.exception.status_code, 429)

    def test_incorrect_pin_is_forbidden(self):
        with self.assertRaises(HTTPException) as caught:
            wallet_pin.enforce_pin_result({"ok": False, "code": "INVALID_PIN"})
        self.assertEqual(caught.exception.status_code, 403)


if __name__ == "__main__":
    unittest.main()
