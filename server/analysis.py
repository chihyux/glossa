from collections import defaultdict
from datetime import datetime

from server.schemas import LEVELS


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


def grade_attempt(payload: dict, get_bundle) -> dict:
    items: list[dict] = []
    for ans in payload["answers"]:
        bundle = get_bundle(ans["slug"])
        typ, q = find_question(bundle["quiz"], ans["qid"])
        items.append({
            "slug": ans["slug"], "qid": ans["qid"], "type": typ,
            "difficulty": q["difficulty"],
            "word": q["options"][q["answer"]] if typ == "cloze" else None,
            "choice": ans["choice"], "answer": q["answer"],
            "correct": ans["choice"] == q["answer"],
            # 作答期間拿不到提示，欄位保留只為了讀得懂舊紀錄
            "used_hint": False,
        })
    retry = payload["mode"] == "wrong-retry"
    cefr = None if retry else get_bundle(payload["slug"])["meta"].get("cefr")
    return {
        "slug": None if retry else payload["slug"],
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
    wrong_counts: dict[tuple[str, str | None], int] = defaultdict(int)
    for r in results:
        for it in r["items"]:
            for bucket, key in [(by_type, it["type"]),
                                (by_diff, it["difficulty"]),
                                (by_cefr, r.get("cefr") or "retry")]:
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
             for r in results if r["mode"] != "wrong-retry"]

    return {
        "by_type": _accuracy(by_type), "by_difficulty": _accuracy(by_diff),
        "by_cefr": _accuracy(by_cefr), "trend": trend,
        "wrong_words": wrong_words,
        "suggestion": level_suggestion(results, settings),
        "current_level": settings["current_level"],
        "thresholds": {"promote": settings["promote_threshold"],
                       "demote": settings["demote_threshold"],
                       "window": settings["window_size"]},
    }
