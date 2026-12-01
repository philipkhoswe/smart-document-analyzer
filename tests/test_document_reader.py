import io
import unittest
import warnings
import zipfile

from backend.document_reader import DocumentReadError, extract_docx_text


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

    def test_malformed_xml_rejected(self):
        raw = self.make_docx(document_xml=b"<document>")
        with self.assertRaisesRegex(DocumentReadError, "damaged or invalid"):
            extract_docx_text(raw)


if __name__ == "__main__":
    unittest.main()
