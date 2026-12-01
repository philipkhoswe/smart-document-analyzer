import unittest

from backend.analyzer import analyze_text


class AnalyzerAccuracyTests(unittest.TestCase):

    def test_apostrophes_are_preserved(self):
        result = analyze_text("don't company's workers")
        self.assertEqual(result["word_count"], 3)
        self.assertIn(
            {"word": "don't", "frequency": 1},
            result["keywords"]
        )

    def test_hyphenated_words_are_preserved(self):
        result = analyze_text("stock-control supply-chain")
        self.assertEqual(result["word_count"], 2)
        self.assertEqual(result["unique_words"], 2)

    def test_unicode_words_are_recognized(self):
        result = analyze_text("café résumé naïve")
        self.assertEqual(result["word_count"], 3)
        self.assertEqual(result["unique_words"], 3)

    def test_approved_short_keywords_are_retained(self):
        result = analyze_text("AI HR AI HR")
        keywords = {item["word"] for item in result["keywords"]}
        self.assertIn("ai", keywords)
        self.assertIn("hr", keywords)

    def test_common_short_words_are_excluded(self):
        result = analyze_text("it is what it is and it works")
        keywords = {item["word"] for item in result["keywords"]}
        self.assertNotIn("it", keywords)

    def test_numbers_only_text_has_no_words(self):
        result = analyze_text("123 456 2026")
        self.assertEqual(result["word_count"], 0)
        self.assertEqual(result["unique_words"], 0)
        self.assertEqual(result["keywords"], [])


    def test_repeated_key_phrases_are_detected(self):
        text = """
        Supply chain management improves operations.
        Supply chain management supports inventory control.
        """
        result = analyze_text(text)
        phrases = {
            item["phrase"]: item["frequency"]
            for item in result["key_phrases"]
        }

        self.assertEqual(phrases.get("supply chain"), 2)
        self.assertEqual(phrases.get("supply chain management"), 2)

    def test_phrases_do_not_cross_sentence_boundaries(self):
        text = """
        Supply chain.
        Management improves operations.
        Supply chain.
        Management improves operations.
        """
        result = analyze_text(text)
        phrases = {
            item["phrase"]: item["frequency"]
            for item in result["key_phrases"]
        }

        self.assertEqual(phrases.get("supply chain"), 2)
        self.assertNotIn("chain management", phrases)

    def test_excluded_verbs_do_not_appear_in_phrases(self):
        text = """
        Supply chain improves operations.
        Supply chain improves operations.
        """
        result = analyze_text(text)

        for item in result["key_phrases"]:
            self.assertNotIn("improves", item["phrase"])

    def test_single_occurrence_phrase_is_excluded(self):
        result = analyze_text("Supply chain management improves operations.")
        self.assertEqual(result["key_phrases"], [])


if __name__ == "__main__":
    unittest.main()
