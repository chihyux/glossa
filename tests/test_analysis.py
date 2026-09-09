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


def item(qid, correct, used_hint=False, typ="cloze", word="win", diff="hard",
         point=None, slug="s"):
    return {"slug": slug, "qid": qid, "type": typ, "difficulty": diff,
            "word": word, "point": point, "choice": 0, "answer": 0,
            "correct": correct, "used_hint": used_hint}


GRAMMAR_Q = {"id": "g1", "kind": "fill", "point": "分詞構句",
             "sentence": "___ the report, she left.",
             "options": ["Having finished", "Have finished", "Finished having",
                         "To have finish"],
             "answer": 0, "explanation": "E", "difficulty": "hard"}


VOCAB_Q = {"id": "v1", "word": "spur",
           "sentence": "The subsidy will ___ demand for electric cars.",
           "options": ["spur", "spare", "spurn", "sprout"],
           "answer": 0, "hint_zh": "刺激、促進", "explanation": "E",
           "difficulty": "medium"}


def find_bankless(qid):
    """app.py 的同名函式做的事：依 id 前綴決定去哪一份題庫找，並回報題型。"""
    if qid == VOCAB_Q["id"]:
        return "vocab", VOCAB_Q
    return "grammar", GRAMMAR_Q if qid == GRAMMAR_Q["id"] else None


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


def test_grade_attempt_grades_grammar_without_article():
    payload = {"slug": None, "mode": "grammar", "timed": False,
               "duration_sec": 40, "overtime": False,
               "answers": [{"slug": None, "qid": "g1", "choice": 0}]}
    attempt = analysis.grade_attempt(payload, get_bundle, find_bankless)
    g1 = attempt["items"][0]
    assert g1["type"] == "grammar" and g1["correct"] is True
    assert g1["point"] == "分詞構句"
    assert g1["word"] is None  # 文法題的正解不是單字，不進單字表
    assert attempt["slug"] is None and attempt["cefr"] is None


def test_grade_attempt_grades_vocab_from_the_other_bank():
    payload = {"slug": None, "mode": "vocab", "timed": False,
               "duration_sec": 30, "overtime": False,
               "answers": [{"slug": None, "qid": "v1", "choice": 1}]}
    attempt = analysis.grade_attempt(payload, get_bundle, find_bankless)
    v1 = attempt["items"][0]
    assert v1["type"] == "vocab" and v1["correct"] is False
    assert v1["point"] is None
    # 單字題答錯的字已經在單字表裡，不必再進「常錯單字」的加入清單
    assert v1["word"] is None
    assert attempt["slug"] is None and attempt["cefr"] is None


def test_favorite_round_buckets_with_grammar_and_keeps_point_stats():
    settings = {"current_level": "B2", "promote_threshold": 85,
                "demote_threshold": 60, "window_size": 3,
                "graduate_correct_count": 2}
    results = [make_attempt(0, cefr=None, mode="favorite",
                            items=[item("g1", False, typ="grammar", word=None,
                                        point="分詞構句", slug=None)])]
    out = analysis.build_analysis(results, settings, get_bundle)
    assert out["trend"] == []  # 收藏輪不綁文章，不進成績走勢
    assert out["by_point"]["分詞構句"]["total"] == 1
    # 收藏輪出的就是文法題，不另立一桶
    assert set(out["by_cefr"]) == {"grammar"}


def test_asked_qids_split_by_type():
    results = [make_attempt(0, items=[
        item("g1", False, typ="grammar", slug=None),
        item("v1", True, typ="vocab", slug=None)])]
    assert analysis.asked_qids(results, "grammar") == {"g1"}
    assert analysis.asked_qids(results, "vocab") == {"v1"}


def test_grammar_results_stay_out_of_trend_and_have_own_buckets():
    settings = {"current_level": "B2", "promote_threshold": 85,
                "demote_threshold": 60, "window_size": 3,
                "graduate_correct_count": 2}
    results = [make_attempt(80, items=[item("c1", True)]),
               make_attempt(0, cefr=None, mode="grammar",
                            items=[item("g1", False, typ="grammar", word=None,
                                        point="分詞構句", slug=None)])]
    out = analysis.build_analysis(results, settings, get_bundle)
    assert len(out["trend"]) == 1  # 文法題不綁文章，不進成績走勢
    assert out["by_point"]["分詞構句"]["pct"] == 0
    # cefr 空的兩種模式要各自成一桶，文法題不能被算進錯題重練
    assert set(out["by_cefr"]) == {"B2", "grammar"}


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
