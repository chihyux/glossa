import json
from pathlib import Path

from fetcher import article_io

DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "data"

DEFAULTS = {
    "exam_style": "entrance",
    "current_level": "B2",
    "promote_threshold": 85,
    "demote_threshold": 60,
    "window_size": 3,
    "hint_weight": 0.5,
    "seconds_per_reading": 75,
    "seconds_per_cloze": 45,
    "graduate_correct_count": 2,
}


def load_settings(data_dir: Path) -> dict:
    path = data_dir / "settings.json"
    stored = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    return {**DEFAULTS, **stored}


def save_settings(data_dir: Path, settings: dict) -> None:
    (data_dir / "settings.json").write_text(
        json.dumps(settings, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_results(data_dir: Path) -> list[dict]:
    path = data_dir / "results.json"
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def append_result(data_dir: Path, attempt: dict) -> None:
    results = load_results(data_dir)
    results.append(attempt)
    (data_dir / "results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


BUNDLE_FILES = [("content", "content.json"), ("vocab", "vocab.json"),
                ("quiz", "quiz.json")]


def list_articles(data_dir: Path) -> list[dict]:
    articles_dir = data_dir / "articles"
    if not articles_dir.exists():
        return []
    results = load_results(data_dir)
    rows: list[dict] = []
    for md in sorted(articles_dir.glob("*/article.md"), reverse=True):
        try:
            meta, _ = article_io.read_article(md)
        except Exception:
            continue  # 壞資料直接略過，不讓整個列表掛掉
        if meta.get("status") != "ready":
            continue
        if any(not (md.parent / name).exists() for _, name in BUNDLE_FILES):
            continue  # 三個產出檔沒齊，點進去也讀不了，列表直接略過
        slug = md.parent.name
        scores = [r["score"] for r in results if r.get("slug") == slug]
        rows.append({
            "slug": slug, "title": meta["title"], "published": meta["published"],
            "cefr": meta.get("cefr"), "metrics": meta.get("metrics", {}),
            "best_score": max(scores) if scores else None,
            "last_score": scores[-1] if scores else None,
            "attempts": len(scores),
        })
    return rows


def load_bundle(data_dir: Path, slug: str) -> dict | None:
    d = data_dir / "articles" / slug
    if not (d / "article.md").exists():
        return None
    meta, _ = article_io.read_article(d / "article.md")
    bundle = {"meta": meta}
    for key, name in BUNDLE_FILES:
        try:
            bundle[key] = json.loads((d / name).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None  # 半套或壞掉的資料當成讀不到，呼叫端一律走缺資料的路徑
    return bundle
