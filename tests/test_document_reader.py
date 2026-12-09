import io
import unittest
import warnings
import zipfile
from unittest.mock import MagicMock, patch

from backend.document_reader import (
    DocumentReadError,
    extract_docx_text,
    extract_document_text,
)


class UnicodeNormalizationTests(unittest.TestCase):

    def test_unrelated_unicode_characters_are_preserved(self):
        original = "Café ² ① — résumé"
        result = extract_document_text(
            "unicode.txt",
            original.encode("utf-8"),
        )

        self.assertEqual(result, original)

    def test_txt_ligatures_are_normalized(self):
        raw = "Ofﬁce and moving ﬁles".encode("utf-8")

        result = extract_document_text("sample.txt", raw)

        self.assertEqual(result, "Office and moving files")

    @patch("backend.document_reader.PdfReader")
    def test_pdf_ligatures_are_normalized(self, mock_pdf_reader):
        page = MagicMock()
        page.extract_text.return_value = "Moving ﬁles in the Ofﬁce"

        reader = MagicMock()
        reader.is_encrypted = False
        reader.pages = [page]
        mock_pdf_reader.return_value = reader

        result = extract_document_text("sample.pdf", b"mock PDF data")

        self.assertEqual(result, "Moving files in the Office")


class PdfPageLimitTests(unittest.TestCase):

    @patch("backend.document_reader.PdfReader")
    def test_pdf_over_300_pages_is_rejected_without_extracting_text(
        self, mock_pdf_reader
    ):
        pages = [MagicMock() for _ in range(301)]
        for page in pages:
            page.extract_text.return_value = "Sample PDF text"

        reader = MagicMock()
        reader.is_encrypted = False
        reader.pages = pages
        mock_pdf_reader.return_value = reader

        with self.assertRaisesRegex(DocumentReadError, "300-page limit"):
            extract_document_text("large.pdf", b"mock PDF data")

        for page in pages:
            page.extract_text.assert_not_called()

    @patch("backend.document_reader.PdfReader")
    def test_pdf_page_count_failure_is_wrapped(self, mock_pdf_reader):
        reader = MagicMock()
        reader.is_encrypted = False
        reader.pages.__len__.side_effect = ValueError("Invalid page tree")
        mock_pdf_reader.return_value = reader

        with self.assertRaisesRegex(
            DocumentReadError,
            "PDF file is damaged or cannot be read",
        ):
            extract_document_text("broken.pdf", b"mock PDF data")

    @patch("backend.document_reader.PdfReader")
    def test_pdf_at_300_page_limit_is_accepted(self, mock_pdf_reader):
        pages = [MagicMock() for _ in range(300)]

        for page in pages:
            page.extract_text.return_value = "Warehouse inventory management"

        reader = MagicMock()
        reader.is_encrypted = False
        reader.pages = pages
        mock_pdf_reader.return_value = reader

        result = extract_document_text("large.pdf", b"mock PDF data")

        self.assertEqual(result.count("Warehouse"), 300)
        self.assertEqual(len(result.splitlines()), 300)


class DocxSecurityTests(unittest.TestCase):

    def make_docx(self, document_xml=b"<document/>", extra_files=None):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("[Content_Types].xml", b"<Types/>")
            archive.writestr("_rels/.rels", b"<Relationships/>")
            archive.writestr("word/document.xml", document_xml)

            for name, data in (extra_files or {}).items():
                archive.writestr(name, data)

        return buffer.getvalue()

    def test_incomplete_package_rejected(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("word/document.xml", b"<document/>")

        with self.assertRaisesRegex(DocumentReadError, "incomplete or invalid"):
            extract_docx_text(buffer.getvalue())

    def test_oversized_archive_rejected(self):
        raw = self.make_docx(extra_files={
            "word/large.bin": b"A" * (10 * 1024 * 1024 + 1)
        })
        with self.assertRaisesRegex(DocumentReadError, "expands beyond"):
            extract_docx_text(raw)

    def test_oversized_document_xml_rejected(self):
        raw = self.make_docx(
            document_xml=b" " * (5 * 1024 * 1024 + 1)
        )
        with self.assertRaisesRegex(DocumentReadError, "XML exceeds"):
            extract_docx_text(raw)

    def test_duplicate_entries_rejected(self):
        buffer = io.BytesIO()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            with zipfile.ZipFile(buffer, "w") as archive:
                archive.writestr("[Content_Types].xml", b"<Types/>")
                archive.writestr("_rels/.rels", b"<Relationships/>")
                archive.writestr("word/document.xml", b"<document/>")
                archive.writestr("word/document.xml", b"<document/>")

        with self.assertRaisesRegex(DocumentReadError, "duplicate ZIP entries"):
            extract_docx_text(buffer.getvalue())

    def test_docx_ligatures_are_normalized(self):
        document_xml = (
            b'<w:document xmlns:w="http://schemas.openxmlformats.org/'
            b'wordprocessingml/2006/main">'
            b'<w:body><w:p><w:r><w:t>Of\xef\xac\x81ce and moving '
            b'\xef\xac\x81les</w:t></w:r></w:p></w:body></w:document>'
        )
        raw = self.make_docx(document_xml=document_xml)

        result = extract_document_text("sample.docx", raw)

        self.assertEqual(result, "Office and moving files")

    def test_malformed_xml_rejected(self):
        raw = self.make_docx(document_xml=b"<document>")
        with self.assertRaisesRegex(DocumentReadError, "damaged or invalid"):
            extract_docx_text(raw)


if __name__ == "__main__":
    unittest.main()
