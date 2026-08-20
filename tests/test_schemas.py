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


def test_bad_answer_index_fails(tmp_path):
    quiz = make_quiz()
    quiz["cloze"][0]["answer"] = 4
    write_bundle(tmp_path / "a", quiz=quiz)
    assert schemas.validate_article_dir(tmp_path / "a") != []
