import json
from datetime import datetime
from pathlib import Path

ITEM_FIELDS = ["word", "pos", "zh", "example", "source_slug"]


def _path(data_dir: Path) -> Path:
    return data_dir / "wordlists.json"


def _load(data_dir: Path) -> list[dict]:
    path = _path(data_dir)
    if not path.exists():
        return []
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []  # 壞檔不讓整頁掛掉，與 store.load_results 一致


def _save(data_dir: Path, lists: list[dict]) -> None:
    _path(data_dir).write_text(
        json.dumps(lists, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def _key(word: str | None) -> str:
    return (word or "").strip().casefold()


def _find(lists: list[dict], wid: str) -> dict | None:
    return next((w for w in lists if w["id"] == wid), None)


def _next_id(lists: list[dict]) -> str:
    used = [int(w["id"].split("-")[1]) for w in lists
            if w["id"].startswith("wl-") and w["id"].split("-")[1].isdigit()]
    return f"wl-{max(used, default=0) + 1}"


def _summary(wordlist: dict) -> dict:
    return {"id": wordlist["id"], "name": wordlist["name"],
            "created_at": wordlist["created_at"], "count": len(wordlist["items"])}


def _clean_name(name: str | None, lists: list[dict], skip_id: str | None = None) -> str:
    name = (name or "").strip()
    if not name:
        raise ValueError("單字表名稱不可空白")
    if any(w["name"] == name and w["id"] != skip_id for w in lists):
        raise ValueError(f"已經有叫「{name}」的單字表")
    return name


def summaries(data_dir: Path) -> list[dict]:
    return [_summary(w) for w in _load(data_dir)]


def create_wordlist(data_dir: Path, name: str) -> dict:
    lists = _load(data_dir)
    wordlist = {"id": _next_id(lists), "name": _clean_name(name, lists),
                "created_at": datetime.now().astimezone().isoformat(), "items": []}
    lists.append(wordlist)
    _save(data_dir, lists)
    return _summary(wordlist)


def get_wordlist(data_dir: Path, wid: str) -> dict | None:
    return _find(_load(data_dir), wid)


def add_items(data_dir: Path, wid: str, items: list[dict]) -> dict:
    lists = _load(data_dir)
    wordlist = _find(lists, wid)
    if wordlist is None:
        raise KeyError(wid)
    seen = {_key(i["word"]) for i in wordlist["items"]}
    added = 0
    for raw in items:
        key = _key(raw.get("word"))
        if not key or key in seen:
            continue
        stored = {field: raw.get(field) for field in ITEM_FIELDS}
        stored["word"] = raw["word"].strip()
        wordlist["items"].append(stored)
        seen.add(key)
        added += 1
    _save(data_dir, lists)
    return {"added": added, "skipped": len(items) - added}


def remove_item(data_dir: Path, wid: str, word: str) -> int:
    lists = _load(data_dir)
    wordlist = _find(lists, wid)
    if wordlist is None:
        raise KeyError(wid)
    kept = [i for i in wordlist["items"] if _key(i["word"]) != _key(word)]
    if len(kept) == len(wordlist["items"]):
        raise KeyError(word)
    wordlist["items"] = kept
    _save(data_dir, lists)
    return len(kept)


def rename_wordlist(data_dir: Path, wid: str, name: str) -> dict:
    lists = _load(data_dir)
    wordlist = _find(lists, wid)
    if wordlist is None:
        raise KeyError(wid)
    wordlist["name"] = _clean_name(name, lists, skip_id=wid)
    _save(data_dir, lists)
    return _summary(wordlist)


def delete_wordlist(data_dir: Path, wid: str) -> None:
    lists = _load(data_dir)
    if _find(lists, wid) is None:
        raise KeyError(wid)
    _save(data_dir, [w for w in lists if w["id"] != wid])
