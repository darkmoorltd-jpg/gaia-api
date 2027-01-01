"""Live attachment authorization and lifecycle checks using two disposable users."""
import os
import unittest
import uuid

import requests

API_URL = os.getenv("GAIA_TEST_API_URL", "https://gaia-api-xuly.onrender.com").rstrip("/")
TOKEN_A = os.getenv("GAIA_TEST_USER_A_TOKEN")
TOKEN_B = os.getenv("GAIA_TEST_USER_B_TOKEN")


@unittest.skipUnless(TOKEN_A and TOKEN_B, "Set two disposable Supabase user access tokens")
class AssistantAttachmentLiveTests(unittest.TestCase):
    def setUp(self):
        self.a = requests.Session()
        self.b = requests.Session()
        self.a.headers.update({"Authorization": f"Bearer {TOKEN_A}"})
        self.b.headers.update({"Authorization": f"Bearer {TOKEN_B}"})
        self.cid_a = None
        self.cid_b = None
        self.attachment_id = None

    def _create_conversation(self, session, title):
        response = session.post(
            f"{API_URL}/assistant/conversations",
            json={"title": title}, timeout=30,
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["conversation"]["id"]

    def tearDown(self):
        if self.cid_a:
            self.a.delete(f"{API_URL}/assistant/conversations/{self.cid_a}", timeout=30)
        if self.cid_b:
            self.b.delete(f"{API_URL}/assistant/conversations/{self.cid_b}", timeout=30)

    def test_attachment_isolation_reuse_and_owner_deletion(self):
        self.cid_a = self._create_conversation(self.a, "Disposable attachment owner test")
        self.cid_b = self._create_conversation(self.b, "Disposable foreign attachment test")

        uploaded = self.a.post(
            f"{API_URL}/assistant/conversations/{self.cid_a}/attachments",
            files={"file": ("private-evidence.txt", b"Owner-only GAIA evidence 48291", "text/plain")},
            timeout=45,
        )
        self.assertEqual(uploaded.status_code, 200, uploaded.text)
        attachment = uploaded.json()["attachment"]
        self.attachment_id = attachment["id"]
        self.assertEqual(attachment["processing_status"], "ready")

        # User B cannot enumerate or delete User A's attachment.
        self.assertEqual(
            self.b.get(f"{API_URL}/assistant/conversations/{self.cid_a}/attachments", timeout=30).status_code,
            404,
        )
        self.assertEqual(
            self.b.delete(
                f"{API_URL}/assistant/conversations/{self.cid_a}/attachments/{self.attachment_id}",
                timeout=30,
            ).status_code,
            404,
        )

        # Even with a valid conversation owned by B, B cannot attach A's ID to a chat request.
        reused = self.b.post(
            f"{API_URL}/assistant/chat",
            json={
                "conversation_id": self.cid_b,
                "message": "Summarize the attached document.",
                "attachment_ids": [self.attachment_id],
            },
            timeout=30,
        )
        self.assertEqual(reused.status_code, 404, reused.text)

        own_list = self.a.get(
            f"{API_URL}/assistant/conversations/{self.cid_a}/attachments", timeout=30
        )
        self.assertEqual(own_list.status_code, 200, own_list.text)
        self.assertEqual([row["id"] for row in own_list.json()["attachments"]], [self.attachment_id])

        # Owner deletion must remove the object and metadata; subsequent list is empty.
        deleted = self.a.delete(
            f"{API_URL}/assistant/conversations/{self.cid_a}/attachments/{self.attachment_id}",
            timeout=30,
        )
        self.assertEqual(deleted.status_code, 200, deleted.text)
        self.attachment_id = None
        after = self.a.get(
            f"{API_URL}/assistant/conversations/{self.cid_a}/attachments", timeout=30
        )
        self.assertEqual(after.status_code, 200, after.text)
        self.assertEqual(after.json()["attachments"], [])


if __name__ == "__main__":
    unittest.main()
