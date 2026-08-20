from server import analysis

QUIZ = {"exam_style": "entrance",
        "reading": [{"id": "r1", "question": "Q", "options": list("abcd"),
                     "answer": 0, "explanation": "E", "paragraph": 0,
                     "difficulty": "medium"}],
        "cloze": [{"id": "c1", "sentence": "The ___.",
                   "options": ["win", "w2", "w3", "w4"], "answer": 0,
                   "hint_zh": "提示", "explanation": "E", "paragraph": 0,
                   "difficulty": "hard"}]}
BUNDLE = {"meta": {"cefr": "B2", "title": "T"}, "quiz": QUIZ,
          "vocab": [{"word": "win", "pos": "n.", "zh": "勝利", "example": "x"}],
          "content": {"paragraphs": []}}


def get_bundle(slug):
    return BUNDLE


def make_attempt(score, cefr="B2", mode="reading", items=None):
    return {"slug": "s", "date": "2026-08-20T10:00:00+08:00", "mode": mode,
            "cefr": cefr, "score": score, "total": 2,
            "duration_sec": 100, "timed": False, "overtime": False,
            "items": items or []}


def item(qid, correct, used_hint=False, typ="cloze", word="win", diff="hard"):
    return {"slug": "s", "qid": qid, "type": typ, "difficulty": diff,
            "word": word, "choice": 0, "answer": 0, "correct": correct,
            "used_hint": used_hint}


def test_score_is_plain_accuracy():
    # 提示只在交卷後的檢討畫面出現，所以答對就是答對，沒有折分
    items = [item("c1", True, used_hint=True), item("c2", True), item("c3", False)]
    assert analysis.score_percent(items) == 67


def test_score_of_empty_attempt_is_zero():
    assert analysis.score_percent([]) == 0


def test_grade_attempt_marks_correctness_and_word():
    payload = {"slug": "s", "mode": "reading", "timed": False,
               "duration_sec": 60, "overtime": False,
               "answers": [{"slug": "s", "qid": "r1", "choice": 1, "used_hint": False},
                           {"slug": "s", "qid": "c1", "choice": 0, "used_hint": True}]}
    attempt = analysis.grade_attempt(payload, get_bundle)
    r1, c1 = attempt["items"]
    assert r1["correct"] is False and r1["answer"] == 0
    assert c1["correct"] is True and c1["word"] == "win"
    assert attempt["cefr"] == "B2"
    assert attempt["score"] == 50  # 一對一錯
    # 作答期間拿不到提示，所以交卷 payload 說用了提示也不採信
    assert c1["used_hint"] is False


def test_level_suggestion_up_at_threshold():
    settings = {"current_level": "B2", "promote_threshold": 85,
                "demote_threshold": 60, "window_size": 3}
    results = [make_attempt(85), make_attempt(85), make_attempt(85)]
    assert analysis.level_suggestion(results, settings) == {"direction": "up", "to": "C1"}


def test_level_suggestion_down_below_threshold():
    settings = {"current_level": "B2", "promote_threshold": 85,
                "demote_threshold": 60, "window_size": 3}
    results = [make_attempt(59), make_attempt(59), make_attempt(59)]
    assert analysis.level_suggestion(results, settings) == {"direction": "down", "to": "B1"}


def test_level_suggestion_ignores_retry_and_needs_window():
    settings = {"current_level": "B2", "promote_threshold": 85,
                "demote_threshold": 60, "window_size": 3}
    results = [make_attempt(90), make_attempt(90),
               make_attempt(90, mode="wrong-retry")]
    assert analysis.level_suggestion(results, settings) is None  # 有效只有 2 次


def test_wrong_bank_graduates_after_two_corrects():
    results = [
        make_attempt(0, items=[item("c1", False)]),
        make_attempt(100, items=[item("c1", True)]),
        make_attempt(0, items=[item("c2", False)]),
        make_attempt(100, items=[item("c1", True), item("c2", True)]),
    ]
    assert analysis.wrong_bank(results, graduate_count=2) == [("s", "c2")]


def test_wrong_word_zh_lookup_ignores_case():
    # 克漏字挖的字可能是句首大寫（Proceeds），vocab 存的是小寫
    results = [make_attempt(0, items=[item("c1", False, word="Win")])]
    settings = {"current_level": "B2", "promote_threshold": 85,
                "demote_threshold": 60, "window_size": 3,
                "graduate_correct_count": 2}
    out = analysis.build_analysis(results, settings, get_bundle)
    assert out["wrong_words"][0]["zh"] == "勝利"


def test_build_analysis_shape():
    results = [make_attempt(80, items=[item("c1", False)])]
    settings = {"current_level": "B2", "promote_threshold": 85,
                "demote_threshold": 60, "window_size": 3,
                "graduate_correct_count": 2}
    out = analysis.build_analysis(results, settings, get_bundle)
    assert set(out) >= {"by_type", "by_difficulty", "by_cefr", "trend",
                        "wrong_words", "suggestion", "current_level"}
    assert out["wrong_words"][0]["word"] == "win"
    assert out["wrong_words"][0]["zh"] == "勝利"
    # 走勢圖要畫升降級門檻線，門檻是 server 端的規則，所以由 server 給
    assert out["thresholds"] == {"promote": 85, "demote": 60, "window": 3}
