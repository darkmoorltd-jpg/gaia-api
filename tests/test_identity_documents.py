import io
import os
import unittest
from unittest.mock import AsyncMock, patch
from fastapi import HTTPException
from starlette.datastructures import UploadFile as StarletteUploadFile

from app.routers import identity_documents as docs


class IdentityDocumentTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.case_id = "00000000-0000-0000-0000-000000000010"
        self.user_id = "00000000-0000-0000-0000-000000000001"

    def upload(self, data=b"%PDF-1.7\nexample", content_type="application/pdf"):
        return StarletteUploadFile(
            filename="../../identity-proof.pdf",
            file=io.BytesIO(data),
            headers={"content-type": content_type},
        )

    @patch.object(docs, "_user_id", return_value="00000000-0000-0000-0000-000000000001")
    @patch.object(docs, "_db", new_callable=AsyncMock)
    async def test_quarantined_document_cannot_be_downloaded(self, db, user):
        db.return_value = [{"storage_path": "user/case/file.pdf", "status": "quarantined"}]
        with self.assertRaises(HTTPException) as caught:
            await docs.create_download_url(
                "00000000-0000-0000-0000-000000000020", "Bearer valid"
            )
        self.assertEqual(caught.exception.status_code, 423)

    @patch.object(docs, "_user_id", return_value="00000000-0000-0000-0000-000000000001")
    @patch.object(docs, "_storage", new_callable=AsyncMock)
    @patch.object(docs, "_db", new_callable=AsyncMock)
    async def test_delete_marks_metadata_and_removes_private_object(self, db, storage, user):
        db.side_effect = [
            [{"id": "doc-1", "case_id": self.case_id,
              "storage_path": "user/case/file.pdf", "status": "quarantined"}],
            [{"id": "doc-1", "status": "deletion_pending"}],
            [{"id": "audit-request-1"}],
            [{"id": "doc-1", "status": "deleted"}],
            [{"id": "audit-complete-1"}],
        ]
        result = await docs.delete_document(
            "00000000-0000-0000-0000-000000000020", "Bearer valid"
        )
        self.assertEqual(result["status"], "deleted")
        self.assertEqual(storage.await_args.args[0], "DELETE")
        self.assertEqual(db.await_args_list[1].kwargs["body"]["status"], "deletion_pending")
        self.assertEqual(db.await_args_list[2].kwargs["body"]["action"], "document_deletion_requested")
        self.assertEqual(db.await_args_list[3].kwargs["body"]["status"], "deleted")
        self.assertEqual(db.await_args_list[4].kwargs["body"]["action"], "document_deleted")

    @patch.object(docs, "_clamav_scan", new_callable=AsyncMock, return_value=("unavailable", "SCANNER_NOT_CONFIGURED"))
    @patch.object(docs, "_user_id", return_value="00000000-0000-0000-0000-000000000001")
    @patch.object(docs, "_storage", new_callable=AsyncMock)
    @patch.object(docs, "_db", new_callable=AsyncMock)
    async def test_upload_is_case_owned_and_private(self, db, storage, user, scanner):
        db.side_effect = [
            [{"id": self.case_id, "user_id": self.user_id, "status": "draft"}],
            [{"id": "doc-1", "document_type": "government_id_front", "status": "quarantined"}],
            [{"id": "doc-1", "status": "quarantined"}],
            [{"id": 1}],
        ]
        result = await docs.upload_document(
            self.case_id, "government_id_front", self.upload(), "Bearer valid"
        )
        self.assertEqual(result["document"]["id"], "doc-1")
        storage.assert_awaited_once()
        self.assertEqual(storage.await_args.args[0], "POST")
        metadata = db.await_args_list[1].kwargs["body"]
        self.assertEqual(metadata["user_id"], self.user_id)
        self.assertEqual(metadata["case_id"], self.case_id)
        self.assertEqual(metadata["storage_bucket"], docs.BUCKET)
        self.assertEqual(result["document"]["status"], "quarantined")
        scanner.assert_awaited_once()
        self.assertEqual(metadata["status"], "quarantined")
        self.assertEqual(db.await_args_list[2].args[0], "PATCH")
        self.assertEqual(db.await_args_list[2].kwargs["body"]["scan_error_code"], "SCANNER_NOT_CONFIGURED")
        self.assertEqual(db.await_args_list[3].kwargs["body"]["action"], "identity_document_scan_unavailable")

    @patch.object(docs, "_user_id", return_value="00000000-0000-0000-0000-000000000001")
    @patch.object(docs, "_storage", new_callable=AsyncMock)
    @patch.object(docs, "_db", new_callable=AsyncMock)
    async def test_rejects_fake_pdf_before_storage(self, db, storage, user):
        db.return_value = [{"id": self.case_id, "user_id": self.user_id, "status": "draft"}]
        with self.assertRaises(HTTPException) as caught:
            await docs.upload_document(
                self.case_id, "government_id_front",
                self.upload(data=b"not a pdf"), "Bearer valid"
            )
        self.assertEqual(caught.exception.status_code, 415)
        storage.assert_not_awaited()

    @patch.object(docs, "_user_id", return_value="00000000-0000-0000-0000-000000000001")
    @patch.object(docs, "_storage", new_callable=AsyncMock)
    @patch.object(docs, "_db", new_callable=AsyncMock)
    async def test_rejects_upload_to_non_owned_case(self, db, storage, user):
        db.return_value = []
        with self.assertRaises(HTTPException) as caught:
            await docs.upload_document(
                self.case_id, "government_id_front", self.upload(), "Bearer valid"
            )
        self.assertEqual(caught.exception.status_code, 404)
        storage.assert_not_awaited()

    @patch.object(docs, "_user_id", return_value="00000000-0000-0000-0000-000000000001")
    @patch.object(docs, "_storage", new_callable=AsyncMock)
    @patch.object(docs, "_db", new_callable=AsyncMock)
    async def test_rolls_back_storage_when_metadata_insert_fails(self, db, storage, user):
        db.side_effect = [
            [{"id": self.case_id, "user_id": self.user_id, "status": "draft"}],
            HTTPException(503, "metadata unavailable"),
        ]
        with self.assertRaises(HTTPException):
            await docs.upload_document(
                self.case_id, "government_id_front", self.upload(), "Bearer valid"
            )
        self.assertEqual(storage.await_count, 2)
        self.assertEqual(storage.await_args_list[1].args[0], "DELETE")


    @patch.object(docs, "_clamav_scan", new_callable=AsyncMock, return_value=("clean", None))
    @patch.object(docs, "_user_id", return_value="00000000-0000-0000-0000-000000000001")
    @patch.object(docs, "_storage", new_callable=AsyncMock)
    @patch.object(docs, "_db", new_callable=AsyncMock)
    async def test_clean_scan_is_recorded_before_document_is_released(self, db, storage, user, scanner):
        db.side_effect = [
            [{"id": self.case_id, "user_id": self.user_id, "status": "draft"}],
            [{"id": "doc-clean", "document_type": "government_id_front", "status": "quarantined"}],
            [{"id": "doc-clean", "status": "scan_clean"}],
            [{"id": 1}],
        ]
        result = await docs.upload_document(
            self.case_id, "government_id_front", self.upload(), "Bearer valid"
        )
        self.assertEqual(result["document"]["status"], "scan_clean")
        self.assertEqual(db.await_args_list[2].args[0], "PATCH")
        self.assertEqual(db.await_args_list[2].kwargs["body"]["scan_engine"], "clamav")
        self.assertEqual(db.await_args_list[2].kwargs["body"]["status"], "scan_clean")
        self.assertEqual(db.await_args_list[3].kwargs["body"]["action"], "identity_document_scan_completed")

    @patch.object(docs, "_clamav_scan", new_callable=AsyncMock, return_value=("infected", "MALWARE_DETECTED"))
    @patch.object(docs, "_user_id", return_value="00000000-0000-0000-0000-000000000001")
    @patch.object(docs, "_storage", new_callable=AsyncMock)
    @patch.object(docs, "_db", new_callable=AsyncMock)
    async def test_infected_document_is_marked_failed_not_released(self, db, storage, user, scanner):
        db.side_effect = [
            [{"id": self.case_id, "user_id": self.user_id, "status": "draft"}],
            [{"id": "doc-bad", "document_type": "government_id_front", "status": "quarantined"}],
            [{"id": "doc-bad", "status": "scan_failed"}],
            [{"id": 1}],
        ]
        result = await docs.upload_document(
            self.case_id, "government_id_front", self.upload(), "Bearer valid"
        )
        self.assertEqual(result["document"]["status"], "scan_failed")
        self.assertEqual(db.await_args_list[2].kwargs["body"]["status"], "scan_failed")

    @patch.object(docs, "_user_id", return_value="00000000-0000-0000-0000-000000000001")
    @patch.object(docs, "_storage", new_callable=AsyncMock)
    @patch.object(docs, "_db", new_callable=AsyncMock)
    async def test_rejects_mismatched_extension_before_storage(self, db, storage, user):
        db.return_value = [{"id": self.case_id, "user_id": self.user_id, "status": "draft"}]
        upload = self.upload()
        upload.filename = "proof.png"
        with self.assertRaises(HTTPException) as caught:
            await docs.upload_document(self.case_id, "government_id_front", upload, "Bearer valid")
        self.assertEqual(caught.exception.status_code, 415)
        storage.assert_not_awaited()

    async def test_missing_clamav_configuration_fails_closed(self):
        with patch.dict(os.environ, {"CLAMD_HOST": ""}):
            result = await docs._clamav_scan(b"%PDF-1.7 test")
        self.assertEqual(result, ("unavailable", "SCANNER_NOT_CONFIGURED"))


    @patch.object(docs.asyncio, "open_connection", new_callable=AsyncMock)
    async def test_clamav_uses_framed_instream_protocol(self, open_connection):
        class FakeWriter:
            def __init__(self):
                self.writes = []
                self.drain = AsyncMock()
                self.wait_closed = AsyncMock()
            def write(self, value):
                self.writes.append(value)
            def close(self):
                pass

        class FakeReader:
            async def read(self, limit):
                return b"stream: OK\0"

        reader = FakeReader()
        writer = FakeWriter()
        open_connection.return_value = (reader, writer)
        with patch.dict(os.environ, {"CLAMD_HOST": "clamav.internal", "CLAMD_PORT": "3310"}):
            result = await docs._clamav_scan(b"hello")
        self.assertEqual(result, ("clean", None))
        self.assertEqual(writer.writes[0], b"zINSTREAM\0")
        self.assertEqual(writer.writes[1], (5).to_bytes(4, "big") + b"hello")
        self.assertEqual(writer.writes[2], b"\0\0\0\0")


if __name__ == "__main__":
    unittest.main()
