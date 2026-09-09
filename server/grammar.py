"""文法題庫。題目不綁任何文章，所以不放在文章目錄下，自己一份 data/grammar.json。"""
import json
import sys
from datetime import datetime
from pathlib import Path

import settings as settings_store
from server.schemas import validate_grammar_bank

# 新題目要帶的欄位；id 與 created_at 由這裡配，不由出題端自己填
NEW_ITEM_FIELDS = ["level", "kind", "point", "sentence", "options", "answer",
                   "explanation", "difficulty"]


def _path(data_dir: Path) -> Path:
    return data_dir / "grammar.json"


def load_bank(data_dir: Path) -> list[dict]:
    path = _path(data_dir)
    if not path.exists():
        return []
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []  # 壞檔不讓整頁掛掉，與 store.load_results 一致


def _save(data_dir: Path, bank: list[dict]) -> None:
    _path(data_dir).write_text(
        json.dumps(bank, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def find(bank: list[dict], qid: str) -> dict | None:
    return next((q for q in bank if q["id"] == qid), None)


def _next_num(bank: list[dict]) -> int:
    used = [int(q["id"][1:]) for q in bank
            if q["id"].startswith("g") and q["id"][1:].isdigit()]
    return max(used, default=0) + 1


def _key(item: dict) -> tuple:
    # 缺欄位不在這裡爆，留給 schema 驗證報出人看得懂的訊息
    return (item.get("level"), item.get("kind"),
            (item.get("sentence") or "").strip().casefold())


def append_items(data_dir: Path, new_items: list[dict]) -> dict:
    """把新題目併進題庫，同一等級、同一題型、同一個句子只留一題。

    同一個文法點換句子再出是允許的，所以去重看句子而不是文法點。
    整份題庫驗證過才寫檔：題庫是逐次累積的，寫壞了連之前累積的一起賠掉。
    """
    bank = load_bank(data_dir)
    seen = {_key(q) for q in bank}
    num = _next_num(bank)
    now = datetime.now().astimezone().isoformat()
    added: list[dict] = []
    for raw in new_items:
        item = {field: raw.get(field) for field in NEW_ITEM_FIELDS}
        if _key(item) in seen:
            continue
        seen.add(_key(item))
        item["id"] = f"g{num}"
        item["created_at"] = now
        num += 1
        added.append(item)
    errors = validate_grammar_bank(bank + added)
    if errors:
        raise ValueError("\n".join(errors))
    _save(data_dir, bank + added)
    return {"added": len(added), "skipped": len(new_items) - len(added)}


# 收藏另存一份檔案，不寫回題庫：題庫每次 append 都要整份通過 schema 驗證，
# 把使用者狀態混進去，出新題就得順手保住舊欄位
def _favorites_path(data_dir: Path) -> Path:
    return data_dir / "favorites.json"


def load_favorites(data_dir: Path) -> list[str]:
    path = _favorites_path(data_dir)
    if not path.exists():
        return []
    try:
        ids = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return [i for i in ids if isinstance(i, str)]


def toggle_favorite(data_dir: Path, qid: str, on: bool) -> list[str]:
    ids = [i for i in load_favorites(data_dir) if i != qid]
    if on:
        ids.append(qid)
    _favorites_path(data_dir).write_text(
        json.dumps(ids, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return ids


def favorite_questions(data_dir: Path) -> list[dict]:
    """收藏的題目本體，依收藏順序。抽過的題不濾掉：收藏就是為了再練。"""
    bank = load_bank(data_dir)
    found = (find(bank, qid) for qid in load_favorites(data_dir))
    return [q for q in found if q is not None]


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "add":
        print("用法：python -m server.grammar add <新題目 json 檔>", file=sys.stderr)
        sys.exit(2)
    data_dir = settings_store.DEFAULT_DATA_DIR
    try:
        result = append_items(
            data_dir, json.loads(Path(sys.argv[2]).read_text(encoding="utf-8")))
    except ValueError as exc:
        print(exc, file=sys.stderr)
        print("題庫未變更")
        sys.exit(1)
    print(f"新增 {result['added']} 題，略過重複 {result['skipped']} 題，"
          f"題庫共 {len(load_bank(data_dir))} 題")
