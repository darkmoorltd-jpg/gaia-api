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


    def test_live_deepseek_image_scanned_pdf_and_office_documents(self):
        import base64
        import io
        import json
        import zipfile

        self.cid_a = self._create_conversation(self.a, "Disposable DeepSeek file E2E")
        jpeg = base64.b64decode("/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAoHBwgHBgoICAgLCgoLDhgQDg0NDh0VFhEYIx8lJCIfIiEmKzcvJik0KSEiMEExNDk7Pj4+JS5ESUM8SDc9Pjv/2wBDAQoLCw4NDhwQEBw7KCIoOzs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozv/wAARCAACAAIDASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5eb6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwD2aiiigD//2Q==")
        def make_scanned_pdf(image_bytes):
            stream = b"q 300 0 0 300 0 0 cm /Im0 Do Q"
            objects = [
                b"<< /Type /Catalog /Pages 2 0 R >>",
                b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
                b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 300] /Resources << /XObject << /Im0 5 0 R >> >> /Contents 4 0 R >>",
                b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
                b"<< /Type /XObject /Subtype /Image /Width 2 /Height 2 /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length " + str(len(image_bytes)).encode() + b" >>\nstream\n" + image_bytes + b"\nendstream",
            ]
            pdf = bytearray(b"%PDF-1.4\n")
            offsets = [0]
            for index, obj in enumerate(objects, 1):
                offsets.append(len(pdf))
                pdf.extend(f"{index} 0 obj\n".encode() + obj + b"\nendobj\n")
            xref = len(pdf)
            pdf.extend(f"xref\n0 {len(objects)+1}\n0000000000 65535 f \n".encode())
            for offset in offsets[1:]:
                pdf.extend(f"{offset:010d} 00000 n \n".encode())
            pdf.extend(f"trailer << /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode())
            return bytes(pdf)

        fixtures = [
            ("gaia-test.png", "image/png",
             base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/p7sAAAAASUVORK5CYII="),
             "Describe the attached image."),
            ("gaia-scanned-test.pdf", "application/pdf", make_scanned_pdf(jpeg),
             "Read the attached scanned PDF image. If it has no readable content, say so."),
        ]

        def make_office(entries):
            out = io.BytesIO()
            with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
                archive.writestr("[Content_Types].xml", '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
                for name, body in entries.items():
                    archive.writestr(name, body)
            return out.getvalue()

        fixtures.extend([
            ("gaia-test.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
             make_office({"word/document.xml": '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>GAIA document test</w:t></w:r></w:p></w:body></w:document>'}),
             "Summarize the attached Word document."),
            ("gaia-test.pptx", "application/vnd.openxmlformats-officedocument.presentationml.presentation",
             make_office({"ppt/presentation.xml": '<p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"/>'}),
             "Summarize the attached PowerPoint."),
            ("gaia-test.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
             make_office({"xl/workbook.xml": '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"/>'}),
             "Summarize the attached Excel workbook."),
        ])

        results = []
        failures = []
        for filename, mime, raw, prompt in fixtures:
            record = {"file": filename}
            try:
                uploaded = self.a.post(
                    f"{API_URL}/assistant/conversations/{self.cid_a}/attachments",
                    files={"file": (filename, raw, mime)}, timeout=240,
                )
                record["upload_status"] = uploaded.status_code
                if uploaded.status_code != 200:
                    record["upload_error"] = uploaded.text[:1200]
                    failures.append(record)
                    print("GAIA_DEEPSEEK_E2E " + json.dumps(record, sort_keys=True))
                    results.append(record)
                    continue
                attachment = uploaded.json()["attachment"]
                record["processing_status"] = attachment.get("processing_status")
                response = self.a.post(
                    f"{API_URL}/assistant/chat",
                    json={"conversation_id": self.cid_a, "message": prompt, "language": "en",
                          "client_message_id": str(uuid.uuid4()), "attachment_ids": [attachment["id"]]},
                    timeout=240,
                )
                record["chat_status"] = response.status_code
                if response.status_code != 200:
                    record["chat_error"] = response.text[:1200]
                    failures.append(record)
                else:
                    payload = response.json()
                    record["answer_chars"] = len(payload.get("answer", ""))
                    record["answer_preview"] = payload.get("answer", "")[:600]
                    record["gate_action"] = payload.get("gate", {}).get("gate_action")
                    if not payload.get("answer", "").strip():
                        record["chat_error"] = "HTTP 200 returned an empty answer"
                        failures.append(record)
            except requests.RequestException as exc:
                record["transport_error"] = str(exc)[:500]
                failures.append(record)
            results.append(record)
            print("GAIA_DEEPSEEK_E2E " + json.dumps(record, sort_keys=True))
        self.assertEqual(len(results), 5, json.dumps(results, sort_keys=True))
        self.assertFalse(failures, "DeepSeek E2E failures: " + json.dumps(failures, sort_keys=True))



if __name__ == "__main__":
    unittest.main()
