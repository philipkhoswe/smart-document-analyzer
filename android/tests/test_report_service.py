import unittest

from android.app.report_service import (
    APP_VERSION,
    REPORT_FILENAME,
    format_report,
)


class ReportServiceTests(unittest.TestCase):
    def setUp(self):
        self.analysis = {
            "word_count": 12,
            "character_count": 78,
            "unique_words": 8,
            "keywords": [
                {"word": "document", "frequency": 3},
                {"word": "analysis", "frequency": 2},
            ],
            "key_phrases": [
                {"phrase": "document analysis", "frequency": 2},
            ],
        }

    def test_report_contains_statistics_and_version(self):
        report = format_report(
            self.analysis, "sample.pdf", "2026-12-09 10:00:00"
        )

        self.assertIn("Source: sample.pdf", report)
        self.assertIn("Document type: PDF", report)
        self.assertIn("Total words: 12", report)
        self.assertIn("Total characters: 78", report)
        self.assertIn("Unique words: 8", report)
        self.assertIn("Application version: {}".format(APP_VERSION), report)
        self.assertEqual(REPORT_FILENAME, "smart-document-analysis-report.txt")

    def test_ranked_terms_are_sorted_by_frequency(self):
        report = format_report(self.analysis, "sample.txt", "test")

        self.assertLess(
            report.index("1. document — 3 occurrences"),
            report.index("2. analysis — 2 occurrences"),
        )
        self.assertIn("1. document analysis — 2 occurrences", report)

    def test_empty_ranked_sections_have_explanations(self):
        analysis = dict(self.analysis, keywords=[], key_phrases=[])
        report = format_report(analysis, "sample.txt", "test")

        self.assertIn("No meaningful keywords were identified.", report)
        self.assertIn("No repeated key phrases were identified.", report)

    def test_invalid_statistics_and_terms_are_rejected(self):
        invalid = dict(self.analysis, unique_words=13)

        with self.assertRaises(ValueError):
            format_report(invalid, "sample.txt", "test")

        invalid = dict(self.analysis)
        invalid["keywords"] = [{"word": "document", "frequency": 0}]

        with self.assertRaises(ValueError):
            format_report(invalid, "sample.txt", "test")

    def test_pasted_text_document_type(self):
        report = format_report(
            self.analysis, "Pasted text", "test"
        )
        self.assertIn("Document type: Pasted text", report)


if __name__ == "__main__":
    unittest.main()
