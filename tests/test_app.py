import json
from pathlib import Path

import pytest

from fetcher import article_io
from server.app import create_app


def seed(data_dir: Path):
    meta = {"title": "T", "url": "https://x", "published": "2026-08-19",
            "fetched_at": "t", "status": "ready", "cefr": "B2",
            "metrics": {"avg_sentence_len": 20.0, "rare_word_ratio": 0.1,
                        "fk_grade": 12.0}}
    d = data_dir / "articles" / "s1"
    article_io.write_article(d, meta, "Body.")
    (d / "content.json").write_text(json.dumps(
        {"paragraphs": [{"sentences": [{"en": "Hi.", "zh": "嗨。"}]}]}))
    (d / "vocab.json").write_text(json.dumps(
        [{"word": "win", "pos": "n.", "zh": "勝利", "example": "x"}]))
    (d / "quiz.json").write_text(json.dumps(
        {"exam_style": "entrance",
         "reading": [{"id": "r1", "question": "Q", "options": list("abcd"),
                      "answer": 0, "explanation": "E", "paragraph": 0,
                      "difficulty": "medium"}],
         "cloze": [{"id": "c1", "sentence": "The ___.",
                    "options": ["win", "w2", "w3", "w4"], "answer": 0,
                    "hint_zh": "提示", "explanation": "E", "paragraph": 0,
                    "difficulty": "hard"}]}))
    (data_dir / "settings.json").write_text(json.dumps({"current_level": "B2"}))


@pytest.fixture()
def client(tmp_path):
    seed(tmp_path)
    app = create_app(data_dir=tmp_path)
    return app.test_client()


def test_articles_list(client):
    data = client.get("/api/articles").get_json()
    assert data["articles"][0]["slug"] == "s1"
    assert data["settings"]["current_level"] == "B2"
    # 錯題畢業次數是前端文案要用的可調參數，一併曝給前端
    assert data["settings"]["graduate_correct_count"] == 2


def test_article_bundle_and_404(client):
    assert client.get("/api/articles/s1").get_json()["meta"]["title"] == "T"
    assert client.get("/api/articles/nope").status_code == 404


def test_submit_attempt_grades_and_persists(client):
    payload = {"slug": "s1", "mode": "mixed", "timed": False,
               "duration_sec": 30, "overtime": False,
               "answers": [{"slug": "s1", "qid": "r1", "choice": 0,
                            "used_hint": False}]}
    res = client.post("/api/attempts", json=payload).get_json()
    assert res["attempt"]["score"] == 100
    trend = client.get("/api/analysis").get_json()["trend"]
    assert len(trend) == 1


def test_wrong_questions_endpoint(client):
    payload = {"slug": "s1", "mode": "mixed", "timed": False,
               "duration_sec": 30, "overtime": False,
               "answers": [{"slug": "s1", "qid": "c1", "choice": 1,
                            "used_hint": False}]}
    client.post("/api/attempts", json=payload)
    qs = client.get("/api/wrong-questions").get_json()["questions"]
    assert qs[0]["id"] == "c1" and qs[0]["slug"] == "s1"
    assert qs[0]["article_title"] == "T"


def test_update_level_validates(client):
    ok = client.post("/api/level", json={"level": "C1"})
    assert ok.get_json() == {"ok": True, "current_level": "C1"}
    assert client.post("/api/level", json={"level": "Z9"}).status_code == 400


def test_report_endpoint_empty_then_filled(client, tmp_path):
    assert client.get("/api/report").get_json()["report"] is None
    reports = tmp_path / "reports"
    reports.mkdir()
    (reports / "2026-08-20-review.md").write_text("報告內容", encoding="utf-8")
    data = client.get("/api/report").get_json()
    assert data["report"] == "報告內容"
    assert data["name"] == "2026-08-20-review.md"


def test_incomplete_bundle_returns_message_not_traceback(client, tmp_path):
    (tmp_path / "articles" / "s1" / "vocab.json").unlink()
    res = client.get("/api/articles/s1")
    assert res.status_code == 404
    assert "資料不完整" in res.get_json()["error"]
