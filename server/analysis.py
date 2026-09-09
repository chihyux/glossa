from collections import defaultdict
from datetime import datetime

from server.schemas import LEVELS

# 不綁任何文章的答題模式：沒有 slug 也沒有 cefr，不列入走勢圖與升降級判定。
# 值是學習分析的分桶名稱；收藏輪出的就是文法題，跟文法題同一桶
BANKLESS_MODES = {"wrong-retry": "retry", "grammar": "grammar",
                  "favorite": "grammar", "vocab": "vocab"}


def score_percent(items: list[dict]) -> int:
    if not items:
        return 0
    return round(100 * sum(1 for it in items if it["correct"]) / len(items))


def find_question(quiz: dict, qid: str) -> tuple[str, dict] | None:
    for typ in ("reading", "cloze"):
        for q in quiz[typ]:
            if q["id"] == qid:
                return typ, q
    return None


def grade_attempt(payload: dict, get_bundle, find_bankless=None) -> dict:
    items: list[dict] = []
    for ans in payload["answers"]:
        if ans.get("slug"):
            typ, q = find_question(get_bundle(ans["slug"])["quiz"], ans["qid"])
        else:
            # 文法題與單字題都不屬於任何文章，題型由題庫那端認
            typ, q = find_bankless(ans["qid"])
        items.append({
            "slug": ans.get("slug"), "qid": ans["qid"], "type": typ,
            "difficulty": q["difficulty"],
            "word": q["options"][q["answer"]] if typ == "cloze" else None,
            # 文法點要跟著紀錄存，不能事後回題庫查：題庫的題目日後可能被改掉
            "point": q.get("point"),
            "choice": ans["choice"], "answer": q["answer"],
            "correct": ans["choice"] == q["answer"],
            # 作答期間拿不到提示，欄位保留只為了讀得懂舊紀錄
            "used_hint": False,
        })
    bankless = payload["mode"] in BANKLESS_MODES
    cefr = None if bankless else get_bundle(payload["slug"])["meta"].get("cefr")
    return {
        "slug": None if bankless else payload["slug"],
        "date": datetime.now().astimezone().isoformat(),
        "mode": payload["mode"], "cefr": cefr,
        "score": score_percent(items), "total": len(items),
        "duration_sec": payload.get("duration_sec"),
        "timed": bool(payload.get("timed")),
        "overtime": bool(payload.get("overtime")),
        "items": items,
    }


def level_suggestion(results: list[dict], settings: dict) -> dict | None:
    level = settings["current_level"]
    scores = [r["score"] for r in results
              if r["mode"] != "wrong-retry" and r.get("cefr") == level]
    window = settings["window_size"]
    if len(scores) < window:
        return None
    avg = sum(scores[-window:]) / window
    idx = LEVELS.index(level)
    if avg >= settings["promote_threshold"] and idx < len(LEVELS) - 1:
        return {"direction": "up", "to": LEVELS[idx + 1]}
    if avg < settings["demote_threshold"] and idx > 0:
        return {"direction": "down", "to": LEVELS[idx - 1]}
    return None


def asked_qids(results: list[dict], typ: str) -> set[str]:
    """某個題型抽過的題目 id，含在錯題重練與收藏輪裡出過的。"""
    return {it["qid"] for r in results for it in r["items"]
            if it["type"] == typ}


def wrong_bank(results: list[dict], graduate_count: int) -> list[tuple[str, str]]:
    wrong_at_least_once: list[tuple[str, str]] = []
    corrects: dict[tuple[str, str], int] = defaultdict(int)
    for r in results:
        for it in r["items"]:
            key = (it["slug"], it["qid"])
            if it["correct"]:
                corrects[key] += 1
            elif key not in wrong_at_least_once:
                wrong_at_least_once.append(key)
    return [k for k in wrong_at_least_once if corrects[k] < graduate_count]


def _accuracy(bucket: dict) -> dict:
    return {k: {"correct": v[0], "total": v[1],
                "pct": round(100 * v[0] / v[1]) if v[1] else None}
            for k, v in bucket.items()}


def build_analysis(results: list[dict], settings: dict, get_bundle) -> dict:
    by_type = defaultdict(lambda: [0, 0])
    by_diff = defaultdict(lambda: [0, 0])
    by_cefr = defaultdict(lambda: [0, 0])
    by_point = defaultdict(lambda: [0, 0])
    wrong_counts: dict[tuple[str, str | None], int] = defaultdict(int)
    for r in results:
        # cefr 是空的代表這次不綁文章，各種不綁文章的模式要分桶不能混在一起
        cefr_key = r.get("cefr") or BANKLESS_MODES.get(r["mode"], "retry")
        for it in r["items"]:
            buckets = [(by_type, it["type"]), (by_diff, it["difficulty"]),
                       (by_cefr, cefr_key)]
            if it.get("point"):
                buckets.append((by_point, it["point"]))
            for bucket, key in buckets:
                bucket[key][1] += 1
                if it["correct"]:
                    bucket[key][0] += 1
            if not it["correct"] and it["word"]:
                wrong_counts[(it["slug"], it["word"])] += 1

    wrong_words = []
    for (slug, word), times in sorted(wrong_counts.items(), key=lambda x: -x[1]):
        zh = None
        bundle = get_bundle(slug)
        if bundle:
            # 克漏字挖的字可能是句首大寫，vocab 存的是原形，比對不看大小寫
            zh = next((v["zh"] for v in bundle["vocab"]
                       if v["word"].casefold() == word.casefold()), None)
        wrong_words.append({"word": word, "slug": slug, "times_wrong": times, "zh": zh})

    trend = [{"date": r["date"], "slug": r["slug"], "score": r["score"],
              "cefr": r.get("cefr"), "duration_sec": r.get("duration_sec")}
             for r in results if r["mode"] not in BANKLESS_MODES]

    return {
        "by_type": _accuracy(by_type), "by_difficulty": _accuracy(by_diff),
        "by_cefr": _accuracy(by_cefr), "by_point": _accuracy(by_point),
        "trend": trend,
        "wrong_words": wrong_words,
        "suggestion": level_suggestion(results, settings),
        "current_level": settings["current_level"],
        "thresholds": {"promote": settings["promote_threshold"],
                       "demote": settings["demote_threshold"],
                       "window": settings["window_size"]},
    }
