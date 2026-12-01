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

WORD_PATTERN = re.compile(
    r"[^\W\d_](?:[^\W_]|['’\-](?=[^\W\d_]))*",
    re.UNICODE
)

PHRASE_MIN_FREQUENCY = 2
MAX_PHRASES = 10

PHRASE_EXCLUDED_WORDS = {
    "improves", "improve", "improved",
    "supports", "support", "supported",
    "requires", "require", "required",
    "provides", "provide", "provided",
    "helps", "help", "helped"
}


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
                    and word not in PHRASE_EXCLUDED_WORDS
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
    sentence_parts = re.split(r"[.!?;\n]+", text.lower())

    sentences = [
        WORD_PATTERN.findall(part)
        for part in sentence_parts
    ]

    words = [word for sentence in sentences for word in sentence]

    meaningful_words = [
        word for word in words if is_meaningful(word)
    ]

    frequencies = Counter(meaningful_words)

    keywords = [
        {"word": word, "frequency": count}
        for word, count in frequencies.most_common(10)
    ]

    key_phrases = extract_key_phrases(sentences)

    return {
        "word_count": len(words),
        "character_count": len(text),
        "unique_words": len(set(words)),
        "keywords": keywords,
        "key_phrases": key_phrases
    }
