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
    (data_dir / "grammar.json").write_text(json.dumps(
        [{"id": "g1", "level": "B2", "kind": "fill", "point": "分詞構句",
          "sentence": "___ the report, she left.",
          "options": ["Having finished", "Have finished", "Finished having",
                      "To have finish"],
          "answer": 0, "explanation": "E", "difficulty": "medium",
          "created_at": "2026-09-03T10:00:00+08:00"}]))
    (data_dir / "vocab.json").write_text(json.dumps(
        [{"id": "v1", "word": "spur",
          "sentence": "The subsidy will ___ demand for electric cars.",
          "options": ["spur", "spare", "spurn", "sprout"], "answer": 0,
          "hint_zh": "刺激、促進", "explanation": "E", "difficulty": "medium",
          "created_at": "2026-09-09T10:00:00+08:00"}]))
    (data_dir / "settings.json").write_text(json.dumps({"current_level": "B2"}))


@pytest.fixture()
def client(tmp_path):
    seed(tmp_path)
    app = create_app(data_dir=tmp_path, builtin_dir=tmp_path / "builtin")
    return app.test_client()


def test_articles_list(client):
    data = client.get("/api/articles").get_json()
    assert data["articles"][0]["slug"] == "s1"
    assert data["settings"]["current_level"] == "B2"
    # 錯題畢業次數是前端文案要用的可調參數，一併曝給前端
    assert data["settings"]["graduate_correct_count"] == 2
    assert data["settings"]["seconds_per_grammar"] == 40
    assert data["settings"]["seconds_per_vocab"] == 30
    assert "hint_weight" not in data["settings"]


def test_article_bundle_and_404(client):
    assert client.get("/api/articles/s1").get_json()["meta"]["title"] == "T"
    assert client.get("/api/articles/nope").status_code == 404


def test_submit_attempt_grades_and_persists(client):
    payload = {"slug": "s1", "mode": "reading", "timed": False,
               "duration_sec": 30, "overtime": False,
               "answers": [{"slug": "s1", "qid": "r1", "choice": 0,
                            "used_hint": False}]}
    res = client.post("/api/attempts", json=payload).get_json()
    assert res["attempt"]["score"] == 100
    trend = client.get("/api/analysis").get_json()["trend"]
    assert len(trend) == 1


def test_wrong_questions_endpoint(client):
    payload = {"slug": "s1", "mode": "reading", "timed": False,
               "duration_sec": 30, "overtime": False,
               "answers": [{"slug": "s1", "qid": "c1", "choice": 1,
                            "used_hint": False}]}
    client.post("/api/attempts", json=payload)
    qs = client.get("/api/wrong-questions").get_json()["questions"]
    assert qs[0]["id"] == "c1" and qs[0]["slug"] == "s1"
    assert qs[0]["article_title"] == "T"


def test_wrong_questions_skips_reading(client):
    payload = {"slug": "s1", "mode": "reading", "timed": False,
               "duration_sec": 30, "overtime": False,
               "answers": [{"slug": "s1", "qid": "r1", "choice": 2},
                           {"slug": "s1", "qid": "c1", "choice": 1}]}
    client.post("/api/attempts", json=payload)
    qs = client.get("/api/wrong-questions").get_json()["questions"]
    # 閱讀題答錯也不進重練（重練給不了原文），克漏字照收
    assert [q["id"] for q in qs] == ["c1"]


def test_grammar_bank_endpoint(client):
    body = client.get("/api/grammar").get_json()
    assert [q["id"] for q in body["questions"]] == ["g1"] and body["total"] == 1


def test_grammar_bank_drops_asked_questions(client):
    payload = {"slug": None, "mode": "grammar", "timed": False,
               "duration_sec": 40, "overtime": False,
               "answers": [{"slug": None, "qid": "g1", "choice": 0}]}
    client.post("/api/attempts", json=payload)
    body = client.get("/api/grammar").get_json()
    # 抽過就不再出，答對答錯都一樣；total 仍是整份題庫的題數
    assert body["questions"] == [] and body["total"] == 1


def test_grammar_wrong_answer_reaches_wrong_bank(client):
    payload = {"slug": None, "mode": "grammar", "timed": False,
               "duration_sec": 40, "overtime": False,
               "answers": [{"slug": None, "qid": "g1", "choice": 3}]}
    assert client.post("/api/attempts", json=payload).get_json()["attempt"]["score"] == 0
    qs = client.get("/api/wrong-questions").get_json()["questions"]
    # 錯題本同一支 API 要從文章與題庫兩個來源找題
    assert [q["id"] for q in qs] == ["g1"]
    assert qs[0]["type"] == "grammar" and qs[0]["slug"] is None
    assert qs[0]["article_title"] == "文法題：分詞構句"
    # 文法題不綁文章，也不該混進成績走勢
    assert client.get("/api/analysis").get_json()["trend"] == []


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


def test_wordlist_create_list_and_name_rules(client):
    created = client.post("/api/wordlists", json={"name": "科技字彙"}).get_json()
    assert created["id"] == "wl-1" and created["count"] == 0
    assert client.get("/api/wordlists").get_json()["wordlists"][0]["name"] == "科技字彙"
    assert client.post("/api/wordlists", json={"name": "  "}).status_code == 400
    assert client.post("/api/wordlists", json={"name": "科技字彙"}).status_code == 400


def test_wordlist_add_items_and_dedupe_report(client):
    wid = client.post("/api/wordlists", json={"name": "L"}).get_json()["id"]
    items = [{"word": "win", "pos": "n.", "zh": "勝利", "example": "x",
              "source_slug": "s1"}]
    assert client.post(f"/api/wordlists/{wid}/items",
                       json={"items": items}).get_json() == {"added": 1, "skipped": 0}
    assert client.post(f"/api/wordlists/{wid}/items",
                       json={"items": items}).get_json() == {"added": 0, "skipped": 1}
    assert client.get(f"/api/wordlists/{wid}").get_json()["items"][0]["word"] == "win"
    assert client.post("/api/wordlists/wl-9/items",
                       json={"items": items}).status_code == 404
    assert client.get("/api/wordlists/wl-9").status_code == 404
    # 空清單是合法輸入（spec 第七節），不該報錯
    assert client.post(f"/api/wordlists/{wid}/items",
                       json={"items": []}).get_json() == {"added": 0, "skipped": 0}


def test_wordlist_delete_multi_word_item(client):
    wid = client.post("/api/wordlists", json={"name": "L"}).get_json()["id"]
    client.post(f"/api/wordlists/{wid}/items", json={"items": [
        {"word": "poster child", "pos": "n.", "zh": "典型代表", "example": "x",
         "source_slug": "s1"}]})
    # 多詞條目在網址裡要編碼，這是 spec 特別點出的邊界
    res = client.delete(f"/api/wordlists/{wid}/items/poster%20child")
    assert res.get_json() == {"count": 0}
    assert client.delete(f"/api/wordlists/{wid}/items/nope").status_code == 404


def test_wordlist_rename_and_delete(client):
    wid = client.post("/api/wordlists", json={"name": "舊名"}).get_json()["id"]
    client.post("/api/wordlists", json={"name": "別的"})
    assert client.patch(f"/api/wordlists/{wid}",
                        json={"name": "新名"}).get_json()["name"] == "新名"
    assert client.patch(f"/api/wordlists/{wid}",
                        json={"name": "別的"}).status_code == 400
    assert client.patch("/api/wordlists/wl-9", json={"name": "x"}).status_code == 404
    assert client.delete(f"/api/wordlists/{wid}").get_json() == {"ok": True}
    assert client.delete(f"/api/wordlists/{wid}").status_code == 404


def test_wordlist_export_is_tab_separated_text(client):
    wid = client.post("/api/wordlists", json={"name": "L"}).get_json()["id"]
    client.post(f"/api/wordlists/{wid}/items", json={"items": [
        {"word": "win", "pos": "n.", "zh": "勝利", "example": "We win here.",
         "source_slug": "s1"}]})
    plain = client.get(f"/api/wordlists/{wid}/export")
    assert plain.mimetype == "text/plain"
    assert plain.get_data(as_text=True) == "win\tn. 勝利"
    assert "attachment" in plain.headers["Content-Disposition"]
    with_example = client.get(f"/api/wordlists/{wid}/export?with_example=1")
    assert with_example.get_data(as_text=True) == "win\tn. 勝利｜例：We win here."
    assert client.get("/api/wordlists/wl-9/export").status_code == 404


def grammar_attempt(client, choice):
    payload = {"slug": None, "mode": "grammar", "timed": False,
               "duration_sec": 40, "overtime": False,
               "answers": [{"slug": None, "qid": "g1", "choice": choice}]}
    return client.post("/api/attempts", json=payload).get_json()


def test_favorites_toggle_and_survive_in_grammar_payload(client):
    assert client.get("/api/grammar").get_json()["favorites"] == []
    body = client.post("/api/favorites", json={"qid": "g1", "on": True}).get_json()
    assert body["favorites"] == ["g1"]
    favorites = client.get("/api/grammar").get_json()["favorites"]
    assert [q["id"] for q in favorites] == ["g1"]
    assert favorites[0]["sentence"]  # 給的是題目本體，收藏輪直接拿去出題
    assert client.post("/api/favorites",
                       json={"qid": "g1", "on": False}).get_json()["favorites"] == []


def test_favorite_of_unknown_question_is_404(client):
    assert client.post("/api/favorites", json={"qid": "g99", "on": True}).status_code \
        == 404


def test_favorites_ignore_the_asked_filter(client):
    client.post("/api/favorites", json={"qid": "g1", "on": True})
    grammar_attempt(client, 0)  # 抽過了
    body = client.get("/api/grammar").get_json()
    assert body["questions"] == []  # 抽過的不再出
    assert [q["id"] for q in body["favorites"]] == ["g1"]  # 收藏照樣練得到


def test_favorite_round_is_graded_and_kept_out_of_trend(client):
    payload = {"slug": None, "mode": "favorite", "timed": False,
               "duration_sec": 40, "overtime": False,
               "answers": [{"slug": None, "qid": "g1", "choice": 0}]}
    attempt = client.post("/api/attempts", json=payload).get_json()["attempt"]
    assert attempt["score"] == 100 and attempt["slug"] is None
    analysis = client.get("/api/analysis").get_json()
    assert analysis["trend"] == []
    assert analysis["by_point"]["分詞構句"]["total"] == 1


def test_vocab_bank_endpoint_and_asked_filter(client):
    body = client.get("/api/vocab").get_json()
    assert body["total"] == 1 and body["questions"][0]["id"] == "v1"
    assert "level" not in body["questions"][0]
    payload = {"slug": None, "mode": "vocab", "timed": False,
               "duration_sec": 30, "overtime": False,
               "answers": [{"slug": None, "qid": "v1", "choice": 0}]}
    assert client.post("/api/attempts", json=payload).get_json()["attempt"]["score"] \
        == 100
    after = client.get("/api/vocab").get_json()
    assert after["questions"] == [] and after["total"] == 1


def test_vocab_wrong_answer_reaches_wrong_bank_without_leaking_the_word(client):
    payload = {"slug": None, "mode": "vocab", "timed": False,
               "duration_sec": 30, "overtime": False,
               "answers": [{"slug": None, "qid": "v1", "choice": 1}]}
    client.post("/api/attempts", json=payload)
    qs = client.get("/api/wrong-questions").get_json()["questions"]
    assert [q["id"] for q in qs] == ["v1"]
    assert qs[0]["type"] == "vocab" and qs[0]["slug"] is None
    # 出處標籤印在題目後面，印出單字就等於送答案
    assert qs[0]["article_title"] == "單字題"


def test_quizlet_parse_endpoint(client):
    body = client.post("/api/quizlet/parse",
                       json={"text": "spur\tv. 刺激\nobstacle\t障礙"}).get_json()
    assert [i["word"] for i in body["items"]] == ["spur", "obstacle"]
    assert body["items"][0]["pos"] == "v."
    # 只解析不寫檔，寫入走既有的 items 端點
    assert client.get("/api/wordlists").get_json()["wordlists"] == []


def test_builtin_wordlist_is_listed_and_read_only(tmp_path):
    seed(tmp_path)
    (tmp_path / "builtin").mkdir()
    (tmp_path / "builtin" / "托福.txt").write_text(
        "spur\tv. 刺激｜例：Hunger spurred him on.\nobstacle\t障礙\n", encoding="utf-8")
    client = create_app(data_dir=tmp_path,
                        builtin_dir=tmp_path / "builtin").test_client()
    [summary] = client.get("/api/wordlists").get_json()["wordlists"]
    assert summary == {"id": "builtin-托福", "name": "托福", "created_at": None,
                       "count": 2, "builtin": True}
    wid = summary["id"]
    assert [i["word"] for i in client.get(f"/api/wordlists/{wid}").get_json()["items"]] \
        == ["spur", "obstacle"]
    export = client.get(f"/api/wordlists/{wid}/export")
    assert export.get_data(as_text=True) == "spur\tv. 刺激\nobstacle\t障礙"
    assert client.get(f"/api/wordlists/{wid}/export?with_example=1").get_data(
        as_text=True) == "spur\tv. 刺激｜例：Hunger spurred him on.\nobstacle\t障礙"
    # test_client 不檢查標頭編碼，真的 server 遇到非 latin-1 的標頭會直接斷線
    export.headers["Content-Disposition"].encode("latin-1")
    assert client.post(f"/api/wordlists/{wid}/items",
                       json={"items": [{"word": "x"}]}).status_code == 403
    assert client.delete(f"/api/wordlists/{wid}/items/spur").status_code == 403
    assert client.patch(f"/api/wordlists/{wid}", json={"name": "y"}).status_code == 403
    assert client.delete(f"/api/wordlists/{wid}").status_code == 403
    assert client.delete("/api/wordlists/builtin-沒有這份").status_code == 404
    assert client.post("/api/wordlists", json={"name": "托福"}).status_code == 400
