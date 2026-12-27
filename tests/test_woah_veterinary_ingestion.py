import unittest
from unittest.mock import Mock

from app.workers.woah_veterinary_ingestion import (
    audit_source, extract_visible_text, normalize_text, quote_is_verbatim,
    validate_woah_url, fetch_source,
)


class WoahVeterinaryIngestionTests(unittest.TestCase):
    def test_extracts_visible_main_text_and_discards_navigation(self):
        html = """<html><body><nav>irrelevant nav</nav><main>
        <h1>Rabies</h1><p>Ataxia and progressive paralysis are observed.</p>
        <script>secret junk</script></main><footer>footer junk</footer></body></html>"""
        text = extract_visible_text(html)
        self.assertIn("Ataxia and progressive paralysis", text)
        self.assertNotIn("irrelevant nav", text)
        self.assertNotIn("secret junk", text)
        self.assertNotIn("footer junk", text)

    def test_quote_check_is_whitespace_and_unicode_robust(self):
        self.assertTrue(quote_is_verbatim(
            "Ataxia (a lack of muscle control or coordination)",
            "Ataxia (a lack of muscle control\u00a0or coordination)"
        ))
        self.assertFalse(quote_is_verbatim("ataxia", "Ataxia and paralysis"))
        self.assertFalse(quote_is_verbatim("", "anything"))

    def test_rejects_non_woah_urls(self):
        with self.assertRaises(ValueError):
            validate_woah_url("https://example.com/paper")
        with self.assertRaises(ValueError):
            validate_woah_url("http://www.woah.org/page")

    def test_fetch_rejects_non_html(self):
        response = Mock()
        response.url = "https://www.woah.org/page"
        response.headers = {"content-type": "application/pdf"}
        response.content = b"%PDF"
        response.text = ""
        response.raise_for_status = Mock()
        session = Mock()
        session.get.return_value = response
        with self.assertRaises(ValueError):
            fetch_source("https://www.woah.org/page", session=session)

    def test_audit_never_changes_review_status(self):
        source = {"source_key": "woah_rabies_disease_page_2026", "source_id": "source-1"}
        document = {"url": "https://www.woah.org/en/disease/rabies/",
                    "checksum": "abc", "retrieved_at": "2026-12-27T00:00:00Z",
                    "text": "Ataxia and progressive paralysis are clinical signs of rabies."}
        claims = [{"sign_id": "sign-1", "sign_key": "ataxia",
                   "review_status": "pending", "evidence_excerpt": "Ataxia and progressive paralysis"}]
        result = audit_source(source, claims, document)
        self.assertEqual(result["claims_quote_verified"], 1)
        self.assertEqual(result["claims"][0]["review_status"], "pending")


if __name__ == "__main__":
    unittest.main()
