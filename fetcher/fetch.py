import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import feedparser
import requests
import trafilatura

# 直接用 python fetcher/fetch.py 執行時，sys.path 只有 fetcher/，補上 repo root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fetcher import article_io, metrics
from settings import DEFAULT_DATA_DIR, DEFAULTS, load_settings

BASE = "https://edition.cnn.com"

# 分類名同時是文章網址裡的區段（/2026/08/18/tech/...），列表頁網址則有例外
CATEGORY_PAGES = {
    "tech": f"{BASE}/business/tech",
    "science": f"{BASE}/science",
    "health": f"{BASE}/health",
    "business": f"{BASE}/business",
    "climate": f"{BASE}/climate",
    "world": f"{BASE}/world",
    "politics": f"{BASE}/politics",
    "style": f"{BASE}/style",
    "travel": f"{BASE}/travel",
    "sport": f"{BASE}/sport",
    "entertainment": f"{BASE}/entertainment",
}

# 只有 tech 有實測過的 feed 網址，其他分類一律直接抓列表頁
CATEGORY_FEEDS = {"tech": "http://rss.cnn.com/rss/edition_technology.rss"}

MIN_BODY_CHARS = 1500
# rss.cnn.com 的舊 feed 還活著但停在 2016，只靠「抓得到」無法分辨，改用發布時間擋掉
MAX_RSS_AGE_DAYS = 30
DEFAULT_N = 5
DEFAULT_ARTICLES_DIR = DEFAULT_DATA_DIR / "articles"
UA = {"User-Agent": "Mozilla/5.0 (personal language-learning tool)"}


def http_get(url: str) -> str:
    resp = requests.get(url, headers=UA, timeout=30)
    resp.raise_for_status()
    return resp.text


def _is_fresh(entry) -> bool:
    stamp = getattr(entry, "published_parsed", None) or getattr(entry, "updated_parsed", None)
    if stamp is None:
        return False
    published = datetime(*stamp[:6], tzinfo=timezone.utc)
    return datetime.now(timezone.utc) - published <= timedelta(days=MAX_RSS_AGE_DAYS)


def category_of(url: str) -> str | None:
    """從文章網址的 /YYYY/MM/DD/<區段>/ 取出分類，認不出來就回 None。"""
    m = re.search(r"/\d{4}/\d{2}/\d{2}/([^/]+)/", url)
    if m and m.group(1) in CATEGORY_PAGES:
        return m.group(1)
    return None


def category_article_urls(category: str, n: int, get=http_get) -> list[str]:
    feed_url = CATEGORY_FEEDS.get(category)
    if feed_url:
        try:
            feed = feedparser.parse(get(feed_url))
            urls = [e.link for e in feed.entries
                    if getattr(e, "link", None) and _is_fresh(e)]
            if urls:
                return urls[:n]
            print(f"{category} RSS 沒有近期文章，改抓分類頁", file=sys.stderr)
        except Exception as exc:
            print(f"{category} RSS 失敗，改抓分類頁: {exc}", file=sys.stderr)
    html = get(CATEGORY_PAGES[category])
    # 分類列表頁也會混進其他分類的連結，只收本分類的
    hrefs = re.findall(rf'href="(/\d{{4}}/\d{{2}}/\d{{2}}/{category}/[^"]+)"', html)
    seen: list[str] = []
    for h in hrefs:
        url = BASE + h
        if url not in seen:
            seen.append(url)
    return seen[:n]


def latest_article_urls(n: int, categories: list[str] | None = None,
                        get=http_get) -> list[str]:
    categories = categories or DEFAULTS["categories"]
    unknown = [c for c in categories if c not in CATEGORY_PAGES]
    if unknown:
        raise ValueError(f"不認得的分類：{', '.join(unknown)}；"
                         f"可用分類：{', '.join(CATEGORY_PAGES)}")
    pools = [category_article_urls(c, n, get=get) for c in categories]
    # 各分類輪流出一篇，某類不夠就由其他類補滿 n 篇
    merged: list[str] = []
    for i in range(n):
        for pool in pools:
            if i < len(pool) and pool[i] not in merged:
                merged.append(pool[i])
    return merged[:n]


def extract(html: str, url: str) -> dict | None:
    raw = trafilatura.extract(html, url=url, output_format="json", with_metadata=True)
    if not raw:
        return None
    data = json.loads(raw)
    text = (data.get("text") or "").strip()
    if not text:
        return None
    published = (data.get("date") or datetime.now().date().isoformat())[:10]
    return {"title": data.get("title") or url, "published": published, "text": text}


def run(target: str | None, get=http_get, articles_dir: Path = DEFAULT_ARTICLES_DIR,
        categories: list[str] | None = None) -> list[str]:
    if target and target.startswith("http"):
        urls = [target]
    else:
        urls = latest_article_urls(int(target) if target else DEFAULT_N,
                                   categories=categories, get=get)

    written: list[str] = []
    for url in urls:
        try:
            art = extract(get(url), url)
        except Exception as exc:
            print(f"跳過 {url}: {exc}", file=sys.stderr)
            continue
        if art is None:
            print(f"跳過 {url}: 抽不到正文", file=sys.stderr)
            continue
        slug = article_io.make_slug(art["title"], art["published"])
        if (articles_dir / slug).exists():
            print(f"已存在，跳過: {slug}")
            continue
        ok = len(art["text"]) >= MIN_BODY_CHARS
        meta = {
            "title": art["title"], "url": url, "published": art["published"],
            "fetched_at": datetime.now().astimezone().isoformat(),
            "status": "fetched" if ok else "failed",
            "category": category_of(url),
            "metrics": metrics.compute_metrics(art["text"]),
        }
        article_io.write_article(articles_dir / slug, meta, art["text"])
        if ok:
            written.append(slug)
            print(f"抓到: {slug}")
        else:
            print(f"正文過短標記 failed: {slug}", file=sys.stderr)
    return written


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else None
    picked = load_settings(DEFAULT_DATA_DIR)["categories"]
    print(f"分類：{', '.join(picked)}")
    slugs = run(arg, categories=picked)
    print(f"完成，共 {len(slugs)} 篇待處理")
