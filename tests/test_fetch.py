import json
from pathlib import Path

from fetcher import article_io, fetch

RSS = """<?xml version="1.0"?><rss><channel>
<item><link>https://edition.cnn.com/2026/08/19/tech/story-a/index.html</link></item>
<item><link>https://edition.cnn.com/2026/08/18/tech/story-b/index.html</link></item>
</channel></rss>"""

TECH_PAGE = ('<html><a href="/2026/08/19/tech/story-a">x</a>'
             '<a href="/2026/08/18/tech/story-b">y</a>'
             '<a href="/about">nope</a></html>')

LONG_BODY = "This is a sentence about technology. " * 60  # > 1500 字元

ARTICLE_HTML = f"""<html><head><title>Story A</title>
<script type="application/ld+json">{json.dumps({
    "headline": "Story A", "datePublished": "2026-08-19T12:00:00Z"})}</script>
</head><body><article><p>{LONG_BODY}</p></article></body></html>"""


def test_latest_urls_from_rss():
    urls = fetch.latest_article_urls(2, get=lambda u: RSS)
    assert urls == ["https://edition.cnn.com/2026/08/19/tech/story-a/index.html",
                    "https://edition.cnn.com/2026/08/18/tech/story-b/index.html"]


def test_latest_urls_fallback_to_tech_page():
    def get(url):
        if "rss" in url:
            raise OSError("rss down")
        return TECH_PAGE
    urls = fetch.latest_article_urls(2, get=get)
    assert urls == ["https://edition.cnn.com/2026/08/19/tech/story-a",
                    "https://edition.cnn.com/2026/08/18/tech/story-b"]


def test_run_writes_article_md(tmp_path: Path):
    def get(url):
        return RSS if "rss" in url else ARTICLE_HTML
    slugs = fetch.run("1", get=get, articles_dir=tmp_path)
    assert len(slugs) == 1
    meta, body = article_io.read_article(tmp_path / slugs[0] / "article.md")
    assert meta["status"] == "fetched"
    assert meta["title"] == "Story A"
    assert "metrics" in meta
    assert len(body) > 1500


def test_run_skips_existing_slug(tmp_path: Path):
    def get(url):
        return RSS if "rss" in url else ARTICLE_HTML
    first = fetch.run("1", get=get, articles_dir=tmp_path)
    second = fetch.run("1", get=get, articles_dir=tmp_path)
    assert first and second == []


def test_run_marks_short_body_failed(tmp_path: Path):
    short_html = "<html><body><article><p>Too short.</p></article></body></html>"
    def get(url):
        return RSS if "rss" in url else short_html
    slugs = fetch.run("1", get=get, articles_dir=tmp_path)
    assert slugs == []
    dirs = list(tmp_path.iterdir())
    assert len(dirs) == 1
    meta, _ = article_io.read_article(dirs[0] / "article.md")
    assert meta["status"] == "failed"
