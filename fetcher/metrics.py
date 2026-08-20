import re

from wordfreq import zipf_frequency

# zipf < 3.5 視為罕見字，約為每百萬詞出現 0.3 次以下
RARE_ZIPF = 3.5


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p for p in parts if p]


def _words(text: str) -> list[str]:
    return re.findall(r"[A-Za-z']+", text.lower())


def _syllables(word: str) -> int:
    groups = re.findall(r"[aeiouy]+", word)
    n = len(groups)
    if word.endswith("e") and n > 1:
        n -= 1
    return max(n, 1)


def avg_sentence_len(text: str) -> float:
    sents = _sentences(text)
    if not sents:
        return 0.0
    return len(_words(text)) / len(sents)


def fk_grade(text: str) -> float:
    words = _words(text)
    sents = _sentences(text)
    if not words or not sents:
        return 0.0
    syl = sum(_syllables(w) for w in words)
    return round(0.39 * len(words) / len(sents) + 11.8 * syl / len(words) - 15.59, 2)


def rare_word_ratio(text: str) -> float:
    words = _words(text)
    if not words:
        return 0.0
    rare = sum(1 for w in words if zipf_frequency(w, "en") < RARE_ZIPF)
    return round(rare / len(words), 3)


def compute_metrics(text: str) -> dict:
    return {
        "avg_sentence_len": round(avg_sentence_len(text), 1),
        "rare_word_ratio": rare_word_ratio(text),
        "fk_grade": fk_grade(text),
    }
