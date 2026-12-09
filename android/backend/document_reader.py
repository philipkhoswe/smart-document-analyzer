import io
import zipfile
import xml.etree.ElementTree as ET

from pypdf import PdfReader


MAX_DOCX_UNCOMPRESSED_SIZE = 10 * 1024 * 1024
MAX_DOCX_XML_SIZE = 5 * 1024 * 1024
MAX_PDF_PAGES = 300


LIGATURE_TRANSLATION = str.maketrans({
    "ﬀ": "ff",
    "ﬁ": "fi",
    "ﬂ": "fl",
    "ﬃ": "ffi",
    "ﬄ": "ffl",
    "ﬅ": "st",
    "ﬆ": "st",
})


def normalize_extracted_text(text):
    """Expand common presentation ligatures without broader Unicode changes."""
    return text.translate(LIGATURE_TRANSLATION)


class DocumentReadError(Exception):
    """Raised when a document cannot be read or contains no usable text."""


def extract_docx_text(raw_data):
    required_files = {
        "[Content_Types].xml",
        "_rels/.rels",
        "word/document.xml",
    }

    try:
        with zipfile.ZipFile(io.BytesIO(raw_data)) as archive:
            entries = archive.infolist()
            names = [entry.filename for entry in entries]

            if len(names) != len(set(names)):
                raise DocumentReadError(
                    "The DOCX file contains duplicate ZIP entries"
                )

            if not required_files.issubset(set(names)):
                raise DocumentReadError(
                    "The DOCX package is incomplete or invalid"
                )

            total_uncompressed_size = 0

            for entry in entries:
                if entry.flag_bits & 0x1:
                    raise DocumentReadError(
                        "Encrypted DOCX files are not supported"
                    )

                total_uncompressed_size += entry.file_size

                if total_uncompressed_size > MAX_DOCX_UNCOMPRESSED_SIZE:
                    raise DocumentReadError(
                        "The DOCX document expands beyond the allowed size"
                    )

            if archive.testzip() is not None:
                raise DocumentReadError(
                    "The Word document is corrupted"
                )

            document_info = archive.getinfo("word/document.xml")

            if document_info.file_size > MAX_DOCX_XML_SIZE:
                raise DocumentReadError(
                    "The DOCX document XML exceeds the allowed size"
                )

            document_xml = archive.read("word/document.xml")

        root = ET.fromstring(document_xml)

        namespace = {
            "w": (
                "http://schemas.openxmlformats.org/"
                "wordprocessingml/2006/main"
            )
        }

        paragraphs = []

        for paragraph in root.findall(".//w:p", namespace):
            words = [
                node.text or ""
                for node in paragraph.findall(".//w:t", namespace)
            ]

            paragraph_text = "".join(words).strip()

            if paragraph_text:
                paragraphs.append(paragraph_text)

        return "\n".join(paragraphs)

    except DocumentReadError:
        raise
    except (
        zipfile.BadZipFile,
        KeyError,
        ET.ParseError,
        OSError,
        RuntimeError,
        ValueError,
    ) as error:
        raise DocumentReadError(
            "The DOCX file is damaged or invalid"
        ) from error


def extract_document_text(filename, raw_data):
    extension = filename.lower().rsplit(".", 1)[-1]

    if not raw_data:
        raise DocumentReadError("The file is empty")

    if extension == "txt":
        try:
            text = raw_data.decode("utf-8")
        except UnicodeDecodeError as error:
            raise DocumentReadError(
                "The TXT file must be encoded as UTF-8"
            ) from error

    elif extension == "pdf":
        try:
            reader = PdfReader(io.BytesIO(raw_data))

            if reader.is_encrypted:
                raise DocumentReadError(
                    "Encrypted PDF files are not supported"
                )

            if len(reader.pages) > MAX_PDF_PAGES:
                raise DocumentReadError(
                    "PDF exceeds the 300-page limit"
                )

            pages = []

            for page in reader.pages:
                pages.append(page.extract_text() or "")

            text = "\n".join(pages)

        except DocumentReadError:
            raise
        except Exception as error:
            raise DocumentReadError(
                "The PDF file is damaged or cannot be read"
            ) from error

    elif extension == "docx":
        text = extract_docx_text(raw_data)

    else:
        raise DocumentReadError(
            "Supported formats are TXT, PDF and DOCX"
        )

    if not text.strip():
        raise DocumentReadError(
            "No readable text was found in the document"
        )

    return normalize_extracted_text(text)
