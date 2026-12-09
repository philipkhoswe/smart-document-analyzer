# Local Smart Document Analyzer

**Version 1.4.0**

A locally hosted document analysis tool built with Python and Flask.

## Features

- Paste text or upload TXT, PDF and DOCX files.
- Count words, characters and unique words.
- Identify keyword frequency and repeated key phrases.
- Rank keywords by frequency, with alphabetical ordering for ties.
- Filter common URL, domain and email patterns from keyword and phrase extraction.
- View recent analysis history.
- Export structured TXT reports with source filename, document type and generation timestamp.
- View ranked keyword and key-phrase frequencies in exported reports.
- Export reports with document statistics and application version information.
- Clear browser history.
- Validate uploaded documents and reject oversized or corrupted files.

## Technology

- Python and Flask
- HTML, CSS and JavaScript
- pypdf
- Python ZIP and XML libraries

## Installation

Install dependencies:

    pip install -r requirements.txt

## Run the application

    python -m backend.app

Open:

    http://127.0.0.1:5000

## Run tests

    python -m unittest discover -s tests -v

## Limitations

- Maximum upload size: 5 MB.
- Maximum PDF page count: 300 pages.
- DOCX uncompressed archive limit: 10 MB.
- DOCX document XML limit: 5 MB.
- PDF image-only pages are not OCR-processed.
- DOCX extraction focuses on the main document body, including paragraphs and tables.
- Analysis is frequency-based, not semantic AI analysis.
- Browser history is limited to 10 records.

## Version history

### Unreleased


### 1.4.0
- Added a 300-page PDF limit before text extraction.
- Increased the maximum uploaded file size to 5 MB.
- Added Unicode ligature normalization for TXT, PDF and DOCX extraction.
- Expanded regression tests for upload boundaries and Unicode handling.

### 1.3.0
- Refined keyword and phrase extraction to retain meaningful verbs and useful vocabulary.
- Added filtering for common URL, domain and email patterns.
- Prevented phrase extraction from joining text across detected URLs and email addresses.
- Added regression tests for keyword ranking, vocabulary retention and extraction accuracy.

### 1.2.0
- Improved TXT report layout and section organization.
- Added source filename, document type and generation timestamp.
- Added frequency-ranked keywords and key phrases.
- Added clear messages for empty keyword and phrase results.
- Updated report footer and application version information.

### 1.1.0
- Added PDF and DOCX text extraction.
- Added DOCX package and size validation.
- Added DOCX security tests.

### 1.0.0
- Initial text and TXT analysis.
- Keyword and phrase frequency.
- Document statistics.
- Browser history and TXT report export.
