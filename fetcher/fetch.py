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

RSS_URL = "http://rss.cnn.com/rss/edition_technology.rss"
TECH_PAGE_URL = "https://edition.cnn.com/business/tech"
BASE = "https://edition.cnn.com"
MIN_BODY_CHARS = 1500
# rss.cnn.com 的舊 feed 還活著但停在 2016，只靠「抓得到」無法分辨，改用發布時間擋掉
MAX_RSS_AGE_DAYS = 30
DEFAULT_N = 5
DEFAULT_ARTICLES_DIR = Path(__file__).resolve().parent.parent / "data" / "articles"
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


def latest_article_urls(n: int, get=http_get) -> list[str]:
    try:
        feed = feedparser.parse(get(RSS_URL))
        urls = [e.link for e in feed.entries
                if getattr(e, "link", None) and _is_fresh(e)]
        if urls:
            return urls[:n]
        print("RSS 沒有近期文章，改抓科技版頁面", file=sys.stderr)
    except Exception as exc:
        print(f"RSS 失敗，改抓科技版頁面: {exc}", file=sys.stderr)
    html = get(TECH_PAGE_URL)
    # 科技版列表頁也會混進其他分類的連結，只收 tech 分類
    hrefs = re.findall(r'href="(/\d{4}/\d{2}/\d{2}/tech/[^"]+)"', html)
    seen: list[str] = []
    for h in hrefs:
        url = BASE + h
        if url not in seen:
            seen.append(url)
    return seen[:n]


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


def run(target: str | None, get=http_get, articles_dir: Path = DEFAULT_ARTICLES_DIR) -> list[str]:
    if target and target.startswith("http"):
        urls = [target]
    else:
        urls = latest_article_urls(int(target) if target else DEFAULT_N, get=get)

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
    slugs = run(arg)
    print(f"完成，共 {len(slugs)} 篇待處理")
