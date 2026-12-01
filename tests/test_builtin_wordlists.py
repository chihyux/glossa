"""repo 內建單字表（wordlists/*.txt）的資料檢查。撰寫規則寫在 README 的單字表一節。

意思是否對應中文、事實是否正確測不出來，靠撰寫時自己檢查。
"""
import re
from pathlib import Path

import pytest

from server import quizlet

FILES = sorted((Path(__file__).resolve().parent.parent / "wordlists").glob("*.txt"))
# 例句用不規則變化形，字串比對找不到原形
IRREGULAR = {"shine": "shone", "shoot": "shot", "shrink": "shrank", "sink": "sank",
             "slay": "slew", "overdraw": "overdrew", "stride": "strode",
             "forbid": "forbade", "overcome": "overcame", "spin": "spun"}
# 句點後接大寫字母視為第二句，但 Dr. Hayes、U.S. Army 這類縮寫不算
SECOND_SENTENCE = re.compile(r"(?<!\bDr)(?<!\bMr)(?<!\bMrs)(?<!\bMs)(?<!\bSt)(?<!\bU\.S)"
                             r"[.!?][\"”']?\s+[A-Z]")


def _forms(word: str) -> set[str]:
    word = word.lower()
    forms = {word, IRREGULAR.get(word, word)}
    if word.endswith("e"):
        forms.add(word[:-1])  # make → making
    if word.endswith("y"):
        forms.add(word[:-1] + "i")  # carry → carried
    return forms


def _cards(path: Path) -> list[dict]:
    return quizlet.from_quizlet(path.read_text(encoding="utf-8"))


def test_builtin_files_exist():
    assert FILES


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_every_line_is_a_complete_card(path):
    text = path.read_text(encoding="utf-8")
    assert text.endswith("\n")
    for line in text.splitlines():
        assert line.count("\t") == 1 and line.count(quizlet.EXAMPLE_PREFIX) == 1, line
    cards = _cards(path)
    assert len(cards) == len(text.splitlines())
    for card in cards:
        assert card["pos"].startswith("[") and card["zh"] and card["example"], card


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_round_trip_is_lossless(path):
    text = path.read_text(encoding="utf-8")
    assert quizlet.to_quizlet(_cards(path), with_example=True) == text.rstrip("\n")


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_example_is_one_sentence_using_the_word(path):
    for card in _cards(path):
        example = card["example"]
        assert re.search(r"[.!?][\"”']?$", example), card
        assert not SECOND_SENTENCE.search(example), card
        # 從字首比對，art 才不會被 start 混過去
        assert any(re.search(rf"\b{re.escape(f)}", example.lower())
                   for f in _forms(card["word"])), card


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_no_duplicate_word_within_a_file(path):
    words = [c["word"].casefold() for c in _cards(path)]
    assert len(words) == len(set(words))


def test_no_duplicate_example_across_files():
    seen = {}
    for path in FILES:
        for card in _cards(path):
            key = card["example"].casefold()
            assert key not in seen, (card["word"], seen.get(key))
            seen[key] = card["word"]
