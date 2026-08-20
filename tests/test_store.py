import json
from pathlib import Path

from fetcher import article_io
from server import store


def make_article(data_dir: Path, slug: str, status="ready", cefr="B2",
                 category="tech"):
    meta = {"title": slug, "url": "https://x", "published": "2026-08-19",
            "fetched_at": "t", "status": status, "category": category,
            "metrics": {"avg_sentence_len": 20.0, "rare_word_ratio": 0.1,
                        "fk_grade": 12.0}}
    if status == "ready":
        meta["cefr"] = cefr
    d = data_dir / "articles" / slug
    article_io.write_article(d, meta, "Body long enough.")
    for name, payload in [("content.json", {"paragraphs": []}),
                          ("vocab.json", []),
                          ("quiz.json", {"exam_style": "entrance",
                                         "reading": [], "cloze": []})]:
        (d / name).write_text(json.dumps(payload))


def test_list_articles_only_ready_with_scores(tmp_path):
    make_article(tmp_path, "a-ready")
    make_article(tmp_path, "b-fetched", status="fetched")
    store.append_result(tmp_path, {"slug": "a-ready", "score": 70, "mode": "reading"})
    store.append_result(tmp_path, {"slug": "a-ready", "score": 90, "mode": "reading"})
    arts = store.list_articles(tmp_path)
    assert [a["slug"] for a in arts] == ["a-ready"]
    assert arts[0]["best_score"] == 90
    assert arts[0]["last_score"] == 90
    assert arts[0]["attempts"] == 2


def test_load_bundle(tmp_path):
    make_article(tmp_path, "a-ready")
    b = store.load_bundle(tmp_path, "a-ready")
    assert b["meta"]["title"] == "a-ready"
    assert set(b) == {"meta", "content", "vocab", "quiz"}
    assert store.load_bundle(tmp_path, "nope") is None


def test_results_roundtrip(tmp_path):
    assert store.load_results(tmp_path) == []
    store.append_result(tmp_path, {"slug": "a", "score": 50})
    assert store.load_results(tmp_path)[0]["score"] == 50


def test_load_bundle_none_when_files_incomplete(tmp_path):
    make_article(tmp_path, "a-ready")
    (tmp_path / "articles" / "a-ready" / "vocab.json").unlink()
    assert store.load_bundle(tmp_path, "a-ready") is None


def test_list_articles_skips_incomplete_bundle(tmp_path):
    make_article(tmp_path, "a-ready")
    make_article(tmp_path, "b-broken")
    (tmp_path / "articles" / "b-broken" / "quiz.json").unlink()
    assert [a["slug"] for a in store.list_articles(tmp_path)] == ["a-ready"]


def test_list_articles_carries_category(tmp_path):
    make_article(tmp_path, "a-ready", category="science")
    assert store.list_articles(tmp_path)[0]["category"] == "science"


def test_list_articles_category_none_for_old_articles(tmp_path):
    # 分類功能之前抓下來的文章沒有這個欄位，不能因此壞掉
    make_article(tmp_path, "a-ready", category=None)
    meta_path = tmp_path / "articles" / "a-ready" / "article.md"
    meta_path.write_text(meta_path.read_text(encoding="utf-8").replace(
        "category: null\n", ""), encoding="utf-8")
    assert store.list_articles(tmp_path)[0]["category"] is None
