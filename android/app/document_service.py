"""Document-processing bridge for the standalone Android application."""

from backend.analyzer import analyze_text
from backend.document_reader import (
    DocumentReadError,
    extract_document_text,
)


MAX_FILE_SIZE = 5 * 1024 * 1024


def process_document(filename, raw_data):
    """Extract and analyze one supported document entirely on-device."""

    if not isinstance(raw_data, bytes):
        raise TypeError("Document data must be bytes")

    if len(raw_data) > MAX_FILE_SIZE:
        raise DocumentReadError("File exceeds the 5 MB limit")

    extracted_text = extract_document_text(filename, raw_data)
    results = analyze_text(extracted_text)

    return {
        "filename": filename,
        **results,
    }
