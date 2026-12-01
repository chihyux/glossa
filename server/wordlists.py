"""單字表。兩種來源：

- 使用者自己收的：存 data/wordlists.json，不進版控，可增刪改名
- 內建的：repo 的 wordlists/*.txt，Quizlet 匯出格式，進版控，唯讀。
  檔名（不含副檔名）就是單字表名稱，要改內容直接改檔
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import settings as settings_store
from server import quizlet, vocab

ITEM_FIELDS = ["word", "pos", "zh", "example", "source_slug"]
BUILTIN_DIR = Path(__file__).resolve().parent.parent / "wordlists"
BUILTIN_PREFIX = "builtin-"


class ReadOnlyError(Exception):
    """對內建單字表做寫入。內建表的內容以 repo 裡的檔案為準"""


class UnknownWordlistError(Exception):
    """/vocab 指定的單字表名稱不存在。不用 KeyError，免得資料缺欄位也被當成找不到單字表"""


class AmbiguousWordlistError(Exception):
    """/vocab 指定的名稱對到不只一份表。名稱唯一只在建立與改名時檢查，
    repo 之後才加進同名的內建檔案，或手改 data/wordlists.json，都會撞名"""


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


def _load_builtin(builtin_dir: Path | None) -> list[dict]:
    builtin_dir = builtin_dir or BUILTIN_DIR
    if not builtin_dir.is_dir():
        return []
    lists = []
    for path in sorted(builtin_dir.glob("*.txt")):
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue  # 壞檔只少這一份，不讓整頁掛掉，與 _load 一致
        # 同一份檔案裡重複的字只留第一筆，與 add_items 的去重一致
        items, seen = [], set()
        for item in quizlet.from_quizlet(text):
            if _key(item["word"]) not in seen:
                seen.add(_key(item["word"]))
                items.append(item)
        lists.append({"id": BUILTIN_PREFIX + path.stem, "name": path.stem,
                      "created_at": None, "builtin": True, "items": items})
    return lists


def _writable(lists: list[dict], wid: str, builtin_dir: Path | None) -> dict:
    # 不存在的內建 id 要回「不存在」，不是「唯讀」
    if _find(_load_builtin(builtin_dir), wid) is not None:
        raise ReadOnlyError(wid)
    wordlist = _find(lists, wid)
    if wordlist is None:
        raise KeyError(wid)
    return wordlist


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
            "created_at": wordlist["created_at"], "count": len(wordlist["items"]),
            "builtin": wordlist.get("builtin", False)}


def _clean_name(name: str | None, lists: list[dict], builtin_dir: Path | None,
                skip_id: str | None = None) -> str:
    name = (name or "").strip()
    if not name:
        raise ValueError("單字表名稱不可空白")
    # /vocab 用名稱指定單字表，跟內建表同名會分不出是哪一份。
    # 改回自己原本的名稱不算衝突：內建表後來才加進同名檔案時，原名要能照樣存
    if any(w["id"] == skip_id and w["name"] == name for w in lists):
        return name
    taken = lists + _load_builtin(builtin_dir)
    if any(w["name"] == name and w["id"] != skip_id for w in taken):
        raise ValueError(f"已經有叫「{name}」的單字表")
    return name


def all_wordlists(data_dir: Path, builtin_dir: Path | None = None) -> list[dict]:
    return _load_builtin(builtin_dir) + _load(data_dir)


def summaries(data_dir: Path, builtin_dir: Path | None = None) -> list[dict]:
    return [_summary(w) for w in all_wordlists(data_dir, builtin_dir)]


def create_wordlist(data_dir: Path, name: str,
                    builtin_dir: Path | None = None) -> dict:
    lists = _load(data_dir)
    wordlist = {"id": _next_id(lists), "name": _clean_name(name, lists, builtin_dir),
                "created_at": datetime.now().astimezone().isoformat(), "items": []}
    lists.append(wordlist)
    _save(data_dir, lists)
    return _summary(wordlist)


def get_wordlist(data_dir: Path, wid: str,
                 builtin_dir: Path | None = None) -> dict | None:
    return _find(all_wordlists(data_dir, builtin_dir), wid)


def add_items(data_dir: Path, wid: str, items: list[dict],
              builtin_dir: Path | None = None) -> dict:
    lists = _load(data_dir)
    wordlist = _writable(lists, wid, builtin_dir)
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


def remove_item(data_dir: Path, wid: str, word: str,
                builtin_dir: Path | None = None) -> int:
    lists = _load(data_dir)
    wordlist = _writable(lists, wid, builtin_dir)
    kept = [i for i in wordlist["items"] if _key(i["word"]) != _key(word)]
    if len(kept) == len(wordlist["items"]):
        raise KeyError(word)
    wordlist["items"] = kept
    _save(data_dir, lists)
    return len(kept)


def rename_wordlist(data_dir: Path, wid: str, name: str,
                    builtin_dir: Path | None = None) -> dict:
    lists = _load(data_dir)
    wordlist = _writable(lists, wid, builtin_dir)
    wordlist["name"] = _clean_name(name, lists, builtin_dir, skip_id=wid)
    _save(data_dir, lists)
    return _summary(wordlist)


def delete_wordlist(data_dir: Path, wid: str,
                    builtin_dir: Path | None = None) -> None:
    lists = _load(data_dir)
    _writable(lists, wid, builtin_dir)
    _save(data_dir, [w for w in lists if w["id"] != wid])


def pending_words(data_dir: Path, limit: int, name: str | None = None,
                  builtin_dir: Path | None = None) -> dict:
    """還沒出過單字題的字，只回一批。

    /vocab 若整份讀入，內建表加起來數百 KB，工具輸出會被截斷，算不出哪些字還沒出過題。
    跨表重複的字只出一次，與題庫以單字去重一致。
    """
    lists = all_wordlists(data_dir, builtin_dir)
    if name is not None:
        lists = [w for w in lists if w["name"] == name]
        if not lists:
            raise UnknownWordlistError(name)
        if len(lists) > 1:
            raise AmbiguousWordlistError(name)
    seen = vocab.words(vocab.load_bank(data_dir))
    todo = []
    for wordlist in lists:
        for item in wordlist["items"]:
            if _key(item["word"]) not in seen:
                seen.add(_key(item["word"]))
                # 自己收的字可能缺欄位，用 get 補空字串。例句給 /vocab 判斷這張卡是哪個意思
                todo.append({k: item.get(k) or "" for k in ("word", "pos", "zh", "example")})
    # 設定檔手改成 0 會回空的一批，/vocab 會誤判成字都出完了；負數則等於不分批
    return {"remaining": len(todo), "items": todo[:max(1, int(limit))]}


if __name__ == "__main__":
    data_dir = settings_store.DEFAULT_DATA_DIR
    name = sys.argv[1] if len(sys.argv) > 1 else None
    limit = settings_store.load_settings(data_dir)["vocab_batch_size"]
    try:
        result = pending_words(data_dir, limit, name)
    except UnknownWordlistError:
        sys.exit(f"找不到叫「{name}」的單字表")
    except AmbiguousWordlistError:
        sys.exit(f"有不只一份單字表叫「{name}」，到單字表頁把自己的那份改名再試")
    print(json.dumps(result, ensure_ascii=False, indent=1))
