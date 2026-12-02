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

    def test_meaningful_verbs_can_appear_in_phrases(self):
        text = """
        Supply chain improves operations.
        Supply chain improves operations.
        """
        result = analyze_text(text)
        phrases = {item["phrase"] for item in result["key_phrases"]}

        self.assertIn("chain improves", phrases)
        self.assertIn("improves operations", phrases)
    def test_meaningful_reporting_verbs_can_appear_in_phrases(self):
        cases = [
            ("Warehouse staff recorded computer equipment.", ("staff recorded", "recorded computer")),
            ("Inventory checks conducted stock reviews.", ("checks conducted", "conducted stock")),
            ("Staff performed inventory checks.", ("staff performed", "performed inventory")),
            ("Reports identified warehouse records.", ("reports identified", "identified warehouse")),
        ]

        for sentence, expected_phrases in cases:
            with self.subTest(sentence=sentence):
                result = analyze_text(f"{sentence} {sentence}")
                phrases = {item["phrase"] for item in result["key_phrases"]}
                for phrase in expected_phrases:
                    self.assertIn(phrase, phrases)

    def test_single_occurrence_phrase_is_excluded(self):
        result = analyze_text("Supply chain management improves operations.")
        self.assertEqual(result["key_phrases"], [])



    def test_meaningful_verbs_are_preserved_in_keywords(self):
        for word in ("completed", "improves", "supports", "recorded"):
            with self.subTest(word=word):
                result = analyze_text(f"{word} {word}")
                keywords = {item["word"] for item in result["keywords"]}
                self.assertIn(word, keywords)

    def test_useful_operational_nouns_are_preserved(self):
        text = (
            "Warehouse staff maintain stock records. "
            "Inventory checks verify office supplies."
        )
        result = analyze_text(text)
        keywords = {item["word"] for item in result["keywords"]}

        for word in (
            "staff", "stock", "records", "checks", "supplies"
        ):
            self.assertIn(word, keywords)


    def test_url_and_domain_fragments_are_excluded_from_keywords(self):
        text = (
            "Warehouse control. "
            "Visit www.tcpdf.org for details. "
            "See https://example.com/inventory for records. "
            "Also visit example.org."
        )
        result = analyze_text(text)
        keywords = {item["word"] for item in result["keywords"]}

        for fragment in (
            "www", "tcpdf", "org", "https",
            "example", "com"
        ):
            self.assertNotIn(fragment, keywords)

        self.assertIn("warehouse", keywords)
        self.assertIn("control", keywords)

    def test_email_addresses_are_excluded_from_keywords(self):
        text = (
            "Contact warehouse@example.com for inventory support. "
            "Warehouse inventory records. "
            "Contact warehouse@example.com for inventory support. "
            "Warehouse inventory records."
        )
        result = analyze_text(text)
        keywords = {
            item["word"]: item["frequency"]
            for item in result["keywords"]
        }

        self.assertNotIn("example", keywords)
        self.assertNotIn("com", keywords)
        self.assertEqual(keywords.get("warehouse"), 2)
        self.assertEqual(keywords.get("inventory"), 4)
        self.assertEqual(keywords.get("support"), 2)

    def test_ftp_urls_are_excluded_but_ftp_term_is_preserved(self):
        text = (
            "ftp://files.example.com/report "
            "ftp://downloads.example.org/archive "
            "FTP support for warehouse inventory. "
            "FTP support for warehouse inventory."
        )
        result = analyze_text(text)
        keywords = {item["word"] for item in result["keywords"]}

        for fragment in ("files", "downloads", "example", "org"):
            self.assertNotIn(fragment, keywords)

        self.assertIn("ftp", keywords)
        self.assertIn("warehouse", keywords)
        self.assertIn("inventory", keywords)


    def test_operational_terms_are_preserved_with_correct_frequencies(self):
        text = (
            "fifo fifo "
            "deliveries deliveries "
            "inventory inventory inventory "
            "warehouse warehouse warehouse warehouse "
            "stock stock stock stock stock stock "
            "records records records records"
        )
        result = analyze_text(text)
        keywords = {
            item["word"]: item["frequency"]
            for item in result["keywords"]
        }

        expected_frequencies = {
            "fifo": 2,
            "deliveries": 2,
            "inventory": 3,
            "warehouse": 4,
            "stock": 6,
            "records": 4,
        }

        self.assertEqual(keywords, expected_frequencies)

    def test_keywords_are_ranked_by_frequency(self):
        text = (
            "alpha alpha alpha "
            "bravo bravo "
            "charlie charlie "
            "delta"
        )
        result = analyze_text(text)
        keywords = result["keywords"]

        self.assertEqual(
            [item["word"] for item in keywords],
            ["alpha", "bravo", "charlie", "delta"],
        )

        frequencies = [item["frequency"] for item in keywords]
        self.assertEqual(frequencies, [3, 2, 2, 1])

    def test_review_vocabulary_is_preserved(self):
        text = (
            "Performance review supports warehouse management. "
            "Performance review supports warehouse management. "
            "Stock reviews improve inventory control. "
            "Stock reviews improve inventory control."
        )
        result = analyze_text(text)

        keywords = {item["word"] for item in result["keywords"]}
        phrases = {item["phrase"] for item in result["key_phrases"]}

        self.assertIn("review", keywords)
        self.assertIn("reviews", keywords)
        self.assertIn("performance review", phrases)
        self.assertIn("stock reviews", phrases)

    def test_ordinary_web_words_are_preserved(self):
        result = analyze_text(
            "Web development and website management support operations."
        )
        keywords = {item["word"] for item in result["keywords"]}

        self.assertIn("web", keywords)
        self.assertIn("development", keywords)
        self.assertIn("website", keywords)
        self.assertIn("management", keywords)

    def test_url_does_not_join_unrelated_phrase_words(self):
        text = (
            "Warehouse control www.example.com inventory management. "
            "Warehouse control www.example.com inventory management."
        )
        result = analyze_text(text)
        phrases = {
            item["phrase"]: item["frequency"]
            for item in result["key_phrases"]
        }

        self.assertEqual(phrases.get("warehouse control"), 2)
        self.assertEqual(phrases.get("inventory management"), 2)
        self.assertNotIn("control inventory", phrases)

    def test_document_statistics_preserve_original_url_text(self):
        text = (
            "Warehouse inventory management. "
            "Warehouse records. "
            "Visit www.tcpdf.org for more information."
        )
        result = analyze_text(text)

        self.assertEqual(result["word_count"], 12)
        self.assertEqual(result["unique_words"], 11)
        self.assertEqual(result["character_count"], len(text))

if __name__ == "__main__":
    unittest.main()
