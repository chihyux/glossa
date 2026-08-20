import re
from pathlib import Path

import yaml

MAX_TITLE_LEN = 60


def make_slug(title: str, published: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return f"{published}-{base[:MAX_TITLE_LEN].rstrip('-')}"


def write_article(article_dir: Path, meta: dict, body: str) -> Path:
    article_dir.mkdir(parents=True, exist_ok=True)
    md_path = article_dir / "article.md"
    front = yaml.safe_dump(meta, allow_unicode=True, sort_keys=False)
    md_path.write_text(f"---\n{front}---\n\n{body}\n", encoding="utf-8")
    return md_path


def read_article(md_path: Path) -> tuple[dict, str]:
    text = md_path.read_text(encoding="utf-8")
    _, front, body = text.split("---", 2)
    return yaml.safe_load(front), body.strip()
