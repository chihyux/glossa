import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fetcher import article_io, fetch

def _rss(pubdate: str) -> str:
    return f"""<?xml version="1.0"?><rss><channel>
<item><link>https://edition.cnn.com/2026/08/19/tech/story-a/index.html</link>
<pubDate>{pubdate}</pubDate></item>
<item><link>https://edition.cnn.com/2026/08/18/tech/story-b/index.html</link>
<pubDate>{pubdate}</pubDate></item>
</channel></rss>"""


def _fresh_rss() -> str:
    recent = datetime.now(timezone.utc) - timedelta(days=1)
    return _rss(recent.strftime("%a, %d %b %Y %H:%M:%S GMT"))


# 2016 的舊 feed 仍活著但永遠不更新，抓到就是舊聞
STALE_RSS = _rss("Fri, 18 Nov 2016 15:21:18 GMT")

TECH_PAGE = ('<html><a href="/2026/08/19/tech/story-a">x</a>'
             '<a href="/2026/08/18/tech/story-b">y</a>'
             '<a href="/2026/08/20/business/money-thing">not tech</a>'
             '<a href="/about">nope</a></html>')

LONG_BODY = "This is a sentence about technology. " * 60  # > 1500 字元

ARTICLE_HTML = f"""<html><head><title>Story A</title>
<script type="application/ld+json">{json.dumps({
    "headline": "Story A", "datePublished": "2026-08-19T12:00:00Z"})}</script>
</head><body><article><p>{LONG_BODY}</p></article></body></html>"""


def test_latest_urls_from_fresh_rss():
    urls = fetch.latest_article_urls(2, get=lambda u: _fresh_rss())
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


def test_stale_rss_falls_back_to_tech_page():
    def get(url):
        return STALE_RSS if "rss" in url else TECH_PAGE
    urls = fetch.latest_article_urls(2, get=get)
    assert urls == ["https://edition.cnn.com/2026/08/19/tech/story-a",
                    "https://edition.cnn.com/2026/08/18/tech/story-b"]


def test_tech_page_skips_other_sections():
    def get(url):
        if "rss" in url:
            raise OSError("rss down")
        return TECH_PAGE
    urls = fetch.latest_article_urls(5, get=get)
    assert all("/tech/" in u for u in urls)


def test_run_writes_article_md(tmp_path: Path):
    def get(url):
        return _fresh_rss() if "rss" in url else ARTICLE_HTML
    slugs = fetch.run("1", get=get, articles_dir=tmp_path)
    assert len(slugs) == 1
    meta, body = article_io.read_article(tmp_path / slugs[0] / "article.md")
    assert meta["status"] == "fetched"
    assert meta["title"] == "Story A"
    assert "metrics" in meta
    assert len(body) > 1500


def test_run_skips_existing_slug(tmp_path: Path):
    def get(url):
        return _fresh_rss() if "rss" in url else ARTICLE_HTML
    first = fetch.run("1", get=get, articles_dir=tmp_path)
    second = fetch.run("1", get=get, articles_dir=tmp_path)
    assert first and second == []


def test_run_marks_short_body_failed(tmp_path: Path):
    short_html = "<html><body><article><p>Too short.</p></article></body></html>"
    def get(url):
        return _fresh_rss() if "rss" in url else short_html
    slugs = fetch.run("1", get=get, articles_dir=tmp_path)
    assert slugs == []
    dirs = list(tmp_path.iterdir())
    assert len(dirs) == 1
    meta, _ = article_io.read_article(dirs[0] / "article.md")
    assert meta["status"] == "failed"


SCIENCE_PAGE = ('<html><a href="/2026/08/20/science/story-s1">s1</a>'
                '<a href="/2026/08/19/science/story-s2">s2</a>'
                '<a href="/2026/08/18/tech/not-science">nope</a></html>')


def _page_get(url):
    if "rss" in url:
        raise AssertionError("非 tech 分類不該去打 RSS")
    return SCIENCE_PAGE if "science" in url else TECH_PAGE


def test_unknown_category_is_rejected_with_available_list():
    try:
        fetch.latest_article_urls(2, categories=["cooking"], get=_page_get)
    except ValueError as exc:
        assert "cooking" in str(exc) and "tech" in str(exc)
    else:
        raise AssertionError("未知分類應該要報錯")


def test_categories_are_interleaved():
    urls = fetch.latest_article_urls(4, categories=["science", "tech"], get=_page_get)
    sections = [u.split("/")[6] for u in urls]
    assert sections == ["science", "tech", "science", "tech"]


def test_non_tech_category_skips_rss():
    # _page_get 會在被要求抓 RSS 時炸掉，只有 tech 有已知 feed
    urls = fetch.latest_article_urls(2, categories=["science"], get=_page_get)
    assert all("/science/" in u for u in urls)


def test_short_category_pool_is_topped_up_by_others():
    def get(url):
        if "rss" in url:
            raise OSError("rss down")
        if "science" in url:
            return '<html><a href="/2026/08/20/science/only-one">x</a></html>'
        return TECH_PAGE
    urls = fetch.latest_article_urls(3, categories=["science", "tech"], get=get)
    assert len(urls) == 3
    assert sum("/science/" in u for u in urls) == 1


def test_run_records_category_in_frontmatter(tmp_path: Path):
    def get(url):
        # 只有分類列表頁回列表，文章網址要回文章
        return SCIENCE_PAGE if url.endswith("/science") else ARTICLE_HTML
    slugs = fetch.run("1", get=get, articles_dir=tmp_path, categories=["science"])
    meta, _ = article_io.read_article(tmp_path / slugs[0] / "article.md")
    assert meta["category"] == "science"


def test_run_records_none_for_unrecognised_url(tmp_path: Path):
    slugs = fetch.run("https://edition.cnn.com/somewhere/else",
                      get=lambda u: ARTICLE_HTML, articles_dir=tmp_path)
    meta, _ = article_io.read_article(tmp_path / slugs[0] / "article.md")
    assert meta["category"] is None
