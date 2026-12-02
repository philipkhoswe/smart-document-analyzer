import re
from collections import Counter

STOP_WORDS = {
    "the", "and", "is", "in", "to", "of", "a", "an",
    "for", "on", "with", "that", "this", "it", "as",
    "are", "was", "were", "be", "by", "or", "from",
    "at", "has", "have", "had", "i", "you", "he",
    "she", "we", "they", "them", "my", "your", "our",
    "their", "but", "not", "if", "so", "do", "does",
    "did", "can", "will", "would", "should", "about",
    "into", "than", "then", "also", "all", "who",
    "what", "when", "where", "how"
}

SHORT_KEYWORDS = {
    "ai", "hr", "uk", "eu", "ml", "io"
}

EMAIL_PATTERN = re.compile(
    r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
    re.IGNORECASE
)

URL_PATTERN = re.compile(
    r"\b[a-z][a-z0-9+.-]*://[^\s<>()]+"
    r"|\bwww\.[^\s<>()]+"
    r"|\b(?:[a-z0-9-]+\.)+[a-z]{2,}(?:/[^\s<>()]*)?",
    re.IGNORECASE
)

WORD_PATTERN = re.compile(
    r"[^\W\d_](?:[^\W_]|['’\-](?=[^\W\d_]))*",
    re.UNICODE
)

PHRASE_MIN_FREQUENCY = 2
MAX_PHRASES = 10


def is_meaningful(word):
    return (
        word in SHORT_KEYWORDS
        or (word not in STOP_WORDS and len(word) > 2)
    )


def extract_key_phrases(sentences):
    phrase_frequencies = Counter()

    for words in sentences:
        for size in (2, 3):
            for index in range(len(words) - size + 1):
                phrase_words = words[index:index + size]

                if all(
                    is_meaningful(word)
                    for word in phrase_words
                ):
                    phrase = " ".join(phrase_words)
                    phrase_frequencies[phrase] += 1

    return [
        {"phrase": phrase, "frequency": count}
        for phrase, count in phrase_frequencies.most_common()
        if count >= PHRASE_MIN_FREQUENCY
    ][:MAX_PHRASES]


def analyze_text(text):
    original_words = WORD_PATTERN.findall(text.lower())

    # Remove URLs and domain names from keyword analysis.
    # Newlines prevent words on either side from forming false phrases.
    analysis_text = URL_PATTERN.sub("\n", EMAIL_PATTERN.sub("\n", text.lower()))

    sentence_parts = re.split(r"[.!?;\n]+", analysis_text)

    sentences = [
        WORD_PATTERN.findall(part)
        for part in sentence_parts
    ]

    meaningful_words = [
        word
        for sentence in sentences
        for word in sentence
        if is_meaningful(word)
    ]

    frequencies = Counter(meaningful_words)

    ranked_keywords = sorted(
        frequencies.items(),
        key=lambda item: (-item[1], item[0]),
    )

    keywords = [
        {"word": word, "frequency": count}
        for word, count in ranked_keywords[:10]
    ]

    key_phrases = extract_key_phrases(sentences)

    return {
        "word_count": len(original_words),
        "character_count": len(text),
        "unique_words": len(set(original_words)),
        "keywords": keywords,
        "key_phrases": key_phrases
    }
