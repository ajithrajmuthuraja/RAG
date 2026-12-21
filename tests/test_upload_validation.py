import io
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import HTTPException

from api.upload_validation import validate_upload


class UploadValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.settings = SimpleNamespace(
            allowed_upload_extensions=frozenset(
                {".pdf", ".txt", ".md", ".docx", ".html", ".csv"}
            ),
            max_upload_size_bytes=1024 * 1024,
            upload_max_size_mib=1,
        )
        self.settings_patch = patch(
            "api.upload_validation.get_settings",
            return_value=self.settings,
        )
        self.settings_patch.start()
        self.addCleanup(self.settings_patch.stop)

    def test_rejects_unsupported_extension_with_allowed_types(self) -> None:
        with self.assertRaises(HTTPException) as raised:
            validate_upload("payload.exe", "application/octet-stream", io.BytesIO(b"x"))

        self.assertEqual(raised.exception.status_code, 415)
        self.assertIn(".pdf", raised.exception.detail)
        self.assertIn(".docx", raised.exception.detail)

    def test_rejects_declared_media_type_mismatch(self) -> None:
        with self.assertRaises(HTTPException) as raised:
            validate_upload("report.pdf", "image/png", io.BytesIO(b"%PDF-1.7"))

        self.assertEqual(raised.exception.status_code, 415)
        self.assertIn("does not match", raised.exception.detail)

    def test_rejects_invalid_pdf_signature(self) -> None:
        with self.assertRaises(HTTPException) as raised:
            validate_upload("report.pdf", "application/pdf", io.BytesIO(b"not a PDF"))

        self.assertEqual(raised.exception.status_code, 415)
        self.assertIn("valid PDF signature", raised.exception.detail)

    def test_rejects_files_over_configured_limit(self) -> None:
        with self.assertRaises(HTTPException) as raised:
            validate_upload(
                "notes.txt",
                "text/plain",
                io.BytesIO(b"x" * (self.settings.max_upload_size_bytes + 1)),
            )

        self.assertEqual(raised.exception.status_code, 413)
        self.assertIn("1 MiB", raised.exception.detail)


if __name__ == "__main__":
    unittest.main()
