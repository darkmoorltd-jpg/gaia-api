"""Startup-safety tests for optional Groq credentials."""
import importlib
import os
import unittest
from unittest.mock import patch


class GroqConfigurationTests(unittest.TestCase):
    def test_module_imports_without_groq_key(self):
        with patch.dict(os.environ, {}, clear=True):
            os.environ.pop("GROQ_API_KEY", None)
            import app.services.groq_client as groq_client
            reloaded = importlib.reload(groq_client)
            self.assertEqual(reloaded.GROQ_API_KEY, "")

    def test_groq_request_fails_closed_without_key(self):
        import app.services.groq_client as groq_client
        with patch.dict(os.environ, {}, clear=True):
            os.environ.pop("GROQ_API_KEY", None)
            with self.assertRaisesRegex(
                groq_client.GroqConfigurationError, "GROQ_API_KEY is not configured"
            ):
                groq_client._headers()

    def test_groq_request_uses_runtime_key(self):
        import app.services.groq_client as groq_client
        with patch.dict(os.environ, {"GROQ_API_KEY": "test-only-key"}):
            self.assertEqual(
                groq_client._headers()["Authorization"], "Bearer test-only-key"
            )


if __name__ == "__main__":
    unittest.main()
