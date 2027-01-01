"""Live, two-principal integration test for GAIA cloud conversations.

Run against a disposable pair of Supabase users:
  GAIA_TEST_API_URL=https://... 
  GAIA_TEST_USER_A_TOKEN=<access token>
  GAIA_TEST_USER_B_TOKEN=<access token>
  python -m unittest tests.test_assistant_conversations_live -v

The test creates and deletes only its own conversation. Never use production
accounts containing user data; use dedicated disposable test identities.
"""
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
import uuid

import requests


API_URL = os.getenv("GAIA_TEST_API_URL", "https://gaia-api-xuly.onrender.com").rstrip("/")
TOKEN_A = os.getenv("GAIA_TEST_USER_A_TOKEN")
TOKEN_B = os.getenv("GAIA_TEST_USER_B_TOKEN")


@unittest.skipUnless(TOKEN_A and TOKEN_B, "Set two disposable Supabase user access tokens")
class AssistantConversationLiveTests(unittest.TestCase):
    def setUp(self):
        self.a = requests.Session()
        self.b = requests.Session()
        self.a.headers.update({"Authorization": f"Bearer {TOKEN_A}"})
        self.b.headers.update({"Authorization": f"Bearer {TOKEN_B}"})
        self.conversation_id = None

    def tearDown(self):
        if self.conversation_id:
            # Cleanup is performed only by the owner principal.
            self.a.delete(f"{API_URL}/assistant/conversations/{self.conversation_id}", timeout=30)

    def test_owner_isolation_approved_reply_duplicate_and_persistence(self):
        created = self.a.post(
            f"{API_URL}/assistant/conversations",
            json={"title": "REBUILD-03.1 disposable integration test"},
            timeout=30,
        )
        self.assertEqual(created.status_code, 200, created.text)
        self.conversation_id = created.json()["conversation"]["id"]
        cid = self.conversation_id

        # BOLA/IDOR checks: non-owner cannot read conversation or messages,
        # mutate it (there is intentionally no public update endpoint), or delete it.
        b_list = self.b.get(f"{API_URL}/assistant/conversations", timeout=30)
        self.assertEqual(b_list.status_code, 200, b_list.text)
        self.assertNotIn(cid, [row["id"] for row in b_list.json()["conversations"]])
        self.assertEqual(self.b.get(f"{API_URL}/assistant/conversations/{cid}/messages", timeout=30).status_code, 404)
        # No conversation update route is exposed; the method must be rejected.
        self.assertEqual(self.b.patch(
            f"{API_URL}/assistant/conversations/{cid}", json={"title": "hijacked"}, timeout=30
        ).status_code, 405)
        self.assertEqual(self.b.delete(f"{API_URL}/assistant/conversations/{cid}", timeout=30).status_code, 404)

        # Owner can still read its own conversation.
        own_list = self.a.get(f"{API_URL}/assistant/conversations", timeout=30)
        self.assertEqual(own_list.status_code, 200, own_list.text)
        self.assertIn(cid, [row["id"] for row in own_list.json()["conversations"]])

        client_message_id = str(uuid.uuid4())
        request_body = {
            "conversation_id": cid,
            "message": "Reply with a short greeting and identify yourself as GAIA.",
            "language": "en",
            "client_message_id": client_message_id,
        }
        sent = self.a.post(f"{API_URL}/assistant/chat", json=request_body, timeout=150)
        self.assertEqual(sent.status_code, 200, sent.text)
        result = sent.json()
        self.assertTrue(result.get("answer", "").strip())
        self.assertEqual(result.get("gate", {}).get("gate_action"), "allow_unverified_draft")

        # Replaying the same client id must not insert a second user message.
        replay = self.a.post(f"{API_URL}/assistant/chat", json=request_body, timeout=30)
        self.assertEqual(replay.status_code, 409, replay.text)

        # A fresh HTTP session models a fresh client process: cloud history must
        # be recoverable without relying on in-memory state from the first session.
        fresh_a = requests.Session()
        fresh_a.headers.update({"Authorization": f"Bearer {TOKEN_A}"})
        restored = fresh_a.get(f"{API_URL}/assistant/conversations/{cid}/messages", timeout=30)
        self.assertEqual(restored.status_code, 200, restored.text)
        messages = restored.json()["messages"]
        matching_user_messages = [
            item for item in messages if item.get("client_message_id") == client_message_id
        ]
        self.assertEqual(len(matching_user_messages), 1)
        self.assertTrue(any(item.get("role") == "assistant" and item.get("status") == "completed"
                            for item in messages))

        # B must not see the owner's newly-created messages after the chat call.
        self.assertEqual(self.b.get(
            f"{API_URL}/assistant/conversations/{cid}/messages", timeout=30
        ).status_code, 404)


    def test_concurrent_duplicate_submission_is_atomic(self):
        created = self.a.post(
            f"{API_URL}/assistant/conversations",
            json={"title": "REBUILD-03.1 concurrent idempotency test"},
            timeout=30,
        )
        self.assertEqual(created.status_code, 200, created.text)
        self.conversation_id = created.json()["conversation"]["id"]
        client_message_id = str(uuid.uuid4())
        body = {
            "conversation_id": self.conversation_id,
            "message": "Give a one-sentence greeting.",
            "language": "en",
            "client_message_id": client_message_id,
        }

        def submit():
            session = requests.Session()
            session.headers.update({"Authorization": f"Bearer {TOKEN_A}"})
            return session.post(f"{API_URL}/assistant/chat", json=body, timeout=150)

        # The DB unique constraint, not only an application pre-check, must
        # serialize simultaneous retries using the same idempotency key.
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(lambda _: submit(), range(2)))

        self.assertEqual(sorted(response.status_code for response in responses), [200, 409])
        history = self.a.get(
            f"{API_URL}/assistant/conversations/{self.conversation_id}/messages",
            timeout=30,
        )
        self.assertEqual(history.status_code, 200, history.text)
        user_records = [
            row for row in history.json()["messages"]
            if row.get("role") == "user" and row.get("client_message_id") == client_message_id
        ]
        self.assertEqual(len(user_records), 1)


if __name__ == "__main__":
    unittest.main()
