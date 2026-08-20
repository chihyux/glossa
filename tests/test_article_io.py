from pathlib import Path

from fetcher import article_io


def test_make_slug_kebab_with_date_prefix():
    slug = article_io.make_slug("OpenAI Releases: New Model!", "2026-08-19")
    assert slug == "2026-08-19-openai-releases-new-model"


def test_make_slug_truncates_long_titles():
    slug = article_io.make_slug("word " * 40, "2026-08-19")
    assert len(slug) <= 71  # 日期前綴 11 + 標題 60


def test_write_then_read_roundtrip(tmp_path: Path):
    meta = {"title": "T: subtitle", "url": "https://x", "published": "2026-08-19",
            "fetched_at": "2026-08-20T10:00:00+08:00", "status": "fetched"}
    md = article_io.write_article(tmp_path / "slug-a", meta, "Body para.\n\nSecond para.")
    got_meta, got_body = article_io.read_article(md)
    assert got_meta == meta
    assert got_body == "Body para.\n\nSecond para."
