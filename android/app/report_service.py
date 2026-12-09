"""Plain-text analysis report generation for the Android application."""

from datetime import datetime


APP_VERSION = "1.4.0"
REPORT_FILENAME = "smart-document-analysis-report.txt"


def format_report(analysis, source_name, generated_at=None):
    """Format analysis results using the v1.4.0 report structure."""

    if not isinstance(analysis, dict):
        raise TypeError("Analysis must be a dictionary")

    for field in ("word_count", "character_count", "unique_words"):
        value = analysis.get(field)
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise ValueError("Invalid analysis statistics")

    if analysis["unique_words"] > analysis["word_count"]:
        raise ValueError("Unique words cannot exceed total words")

    keywords = analysis.get("keywords", [])
    phrases = analysis.get("key_phrases", [])

    if not isinstance(keywords, list) or not isinstance(phrases, list):
        raise ValueError("Invalid keyword or phrase data")

    if not isinstance(source_name, str) or not source_name.strip():
        raise ValueError("A valid source filename is required")

    generated_at = generated_at or datetime.now().astimezone().strftime(
        "%Y-%m-%d %H:%M:%S %Z"
    )

    file_type = (
        "Pasted text"
        if source_name == "Pasted text"
        else (source_name.rsplit(".", 1)[-1] or "Unknown").upper()
    )

    def ranked_items(items, field):
        output = []

        for item in items:
            if not isinstance(item, dict):
                raise ValueError("Invalid ranked item")

            term = item.get(field)
            frequency = item.get("frequency")

            if not isinstance(term, str) or not term.strip():
                raise ValueError("Invalid ranked term")

            if (
                not isinstance(frequency, int)
                or isinstance(frequency, bool)
                or frequency <= 0
            ):
                raise ValueError("Invalid term frequency")

            output.append((term, frequency))

        return sorted(output, key=lambda item: -item[1])

    ranked_keywords = ranked_items(keywords, "word")
    ranked_phrases = ranked_items(phrases, "phrase")

    def frequency_text(count):
        return "{} occurrence{}".format(
            count, "" if count == 1 else "s"
        )

    lines = [
        "SMART DOCUMENT ANALYZER",
        "DOCUMENT ANALYSIS REPORT",
        "========================================",
        "",
        "REPORT INFORMATION",
        "----------------------------------------",
        "Source: {}".format(source_name),
        "Document type: {}".format(file_type),
        "Generated: {}".format(generated_at),
        "Application version: {}".format(APP_VERSION),
        "",
        "DOCUMENT STATISTICS",
        "----------------------------------------",
        "Total words: {}".format(analysis["word_count"]),
        "Total characters: {}".format(analysis["character_count"]),
        "Unique words: {}".format(analysis["unique_words"]),
        "",
        "RANKED KEYWORDS",
        "----------------------------------------",
    ]

    if ranked_keywords:
        lines.extend(
            "{}. {} — {}".format(index, term, frequency_text(count))
            for index, (term, count) in enumerate(ranked_keywords, 1)
        )
    else:
        lines.append("No meaningful keywords were identified.")

    lines.extend([
        "",
        "RANKED KEY PHRASES",
        "----------------------------------------",
    ])

    if ranked_phrases:
        lines.extend(
            "{}. {} — {}".format(index, term, frequency_text(count))
            for index, (term, count) in enumerate(ranked_phrases, 1)
        )
    else:
        lines.append("No repeated key phrases were identified.")

    lines.extend([
        "",
        "----------------------------------------",
        "Report generated locally by Smart Document Analyzer.",
        "Version {}".format(APP_VERSION),
        "========================================",
    ])

    return "\n".join(lines)
