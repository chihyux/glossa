"""單字題庫。題目由 /vocab 依單字表出，跟文法題一樣不綁文章，自己一份 data/vocab.json。

形狀與 server/grammar.py 刻意保持一致：兩份題庫的差別只有檔名、id 前綴與去重鍵。
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import settings as settings_store
from server.schemas import validate_vocab_bank

# 新題目要帶的欄位；id 與 created_at 由這裡配，不由出題端自己填。
# 中文意思沿用 hint_zh 這個名字，前端的檢討畫面才不必為單字題多一條分支
NEW_ITEM_FIELDS = ["word", "sentence", "options", "answer", "hint_zh",
                   "explanation", "difficulty"]


def _path(data_dir: Path) -> Path:
    return data_dir / "vocab.json"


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
            if q["id"].startswith("v") and q["id"][1:].isdigit()]
    return max(used, default=0) + 1


def _key(item: dict) -> str:
    return (item.get("word") or "").strip().casefold()


def words(bank: list[dict]) -> set[str]:
    """題庫裡已經出過題的字，/vocab 用它跳過出過的字。"""
    return {_key(q) for q in bank}


def append_items(data_dir: Path, new_items: list[dict]) -> dict:
    """把新題目併進題庫，一個字只留一題。

    整份題庫驗證過才寫檔：題庫是逐次累積的，寫壞了連之前累積的一起賠掉。
    """
    bank = load_bank(data_dir)
    seen = words(bank)
    num = _next_num(bank)
    now = datetime.now().astimezone().isoformat()
    added: list[dict] = []
    for raw in new_items:
        item = {field: raw.get(field) for field in NEW_ITEM_FIELDS}
        if _key(item) in seen:
            continue
        seen.add(_key(item))
        item["id"] = f"v{num}"
        item["created_at"] = now
        num += 1
        added.append(item)
    errors = validate_vocab_bank(bank + added)
    if errors:
        raise ValueError("\n".join(errors))
    _save(data_dir, bank + added)
    return {"added": len(added), "skipped": len(new_items) - len(added)}


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "add":
        print("用法：python -m server.vocab add <新題目 json 檔>", file=sys.stderr)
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
