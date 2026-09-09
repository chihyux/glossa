import json
from pathlib import Path

from server import schemas


def make_quiz(n_reading=20, n_cloze=20):
    return {
        "exam_style": "entrance",
        "reading": [{"id": f"r{i}", "question": "Q?", "options": ["a", "b", "c", "d"],
                     "answer": 0, "explanation": "E", "paragraph": 0,
                     "difficulty": "medium"} for i in range(n_reading)],
        "cloze": [{"id": f"c{i}", "sentence": "The ___ x.",
                   "options": ["w1", "w2", "w3", "w4"], "answer": 1,
                   "hint_zh": "提示", "explanation": "E", "paragraph": 0,
                   "difficulty": "easy"} for i in range(n_cloze)],
    }


def write_bundle(d: Path, quiz=None):
    d.mkdir(parents=True, exist_ok=True)
    (d / "content.json").write_text(json.dumps(
        {"paragraphs": [{"sentences": [{"en": "Hi.", "zh": "嗨。"}]}]}))
    (d / "vocab.json").write_text(json.dumps(
        [{"word": "w", "pos": "n.", "zh": "字", "example": "W here."}] * 15))
    (d / "quiz.json").write_text(json.dumps(quiz or make_quiz()))


def test_valid_bundle_passes(tmp_path):
    write_bundle(tmp_path / "a")
    assert schemas.validate_article_dir(tmp_path / "a") == []


def test_wrong_question_count_fails(tmp_path):
    write_bundle(tmp_path / "a", quiz=make_quiz(n_reading=19))
    errors = schemas.validate_article_dir(tmp_path / "a")
    assert any("reading" in e for e in errors)


def test_missing_file_fails(tmp_path):
    write_bundle(tmp_path / "a")
    (tmp_path / "a" / "vocab.json").unlink()
    errors = schemas.validate_article_dir(tmp_path / "a")
    assert any("vocab.json" in e for e in errors)


def make_grammar_item(**over):
    return {"id": "g1", "level": "B2", "kind": "fill", "point": "分詞構句",
            "sentence": "___ the report, she left the office.",
            "options": ["Having finished", "Have finished", "Finished having",
                        "To have finish"],
            "answer": 0, "explanation": "E", "difficulty": "medium",
            "created_at": "2026-09-03T10:00:00+08:00", **over}


def test_grammar_bank_valid():
    assert schemas.validate_grammar_bank([make_grammar_item()]) == []


def test_grammar_bad_kind_fails():
    errors = schemas.validate_grammar_bank([make_grammar_item(kind="rewrite")])
    assert any("kind" in e for e in errors)


def test_grammar_fill_without_blank_fails():
    assert schemas.validate_grammar_bank(
        [make_grammar_item(sentence="She left the office.")]) != []


def test_grammar_error_segment_must_appear_once():
    errors = schemas.validate_grammar_bank([make_grammar_item(
        kind="error", sentence="She has been working and has been waiting.",
        options=["She", "has been", "working", "waiting"], answer=1)])
    assert any("恰好一次" in e for e in errors)


def test_bad_answer_index_fails(tmp_path):
    quiz = make_quiz()
    quiz["cloze"][0]["answer"] = 4
    write_bundle(tmp_path / "a", quiz=quiz)
    assert schemas.validate_article_dir(tmp_path / "a") != []


def make_vocab_item(**over):
    return {"id": "v1", "word": "spur",
            "sentence": "The subsidy will ___ demand for electric cars.",
            "options": ["spur", "spare", "spurn", "sprout"], "answer": 0,
            "hint_zh": "刺激、促進", "explanation": "E", "difficulty": "medium",
            "created_at": "2026-09-09T10:00:00+08:00", **over}


def test_vocab_bank_valid():
    assert schemas.validate_vocab_bank([make_vocab_item()]) == []


def test_vocab_without_blank_fails():
    assert schemas.validate_vocab_bank(
        [make_vocab_item(sentence="The subsidy will help.")]) != []


def test_vocab_answer_must_be_the_word():
    errors = schemas.validate_vocab_bank([make_vocab_item(answer=1)])
    assert any("不是這一題的字" in e for e in errors)


def test_vocab_word_must_not_show_in_sentence():
    errors = schemas.validate_vocab_bank([make_vocab_item(
        sentence="The spur was clear: the subsidy will ___ demand.")])
    assert any("答案會直接被看到" in e for e in errors)


def test_vocab_has_no_level_field():
    # 單字題不存 level：文法題那個欄位沒有任何讀取端，不再複製一份
    assert "level" not in schemas.VOCAB_BANK_SCHEMA["items"]["properties"]
