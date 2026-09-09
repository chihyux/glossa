import json
import re
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

LEVELS = ["B1", "B2", "C1", "C2"]
DIFFICULTY = {"enum": ["easy", "medium", "hard"]}
ANSWER = {"type": "integer", "minimum": 0, "maximum": 3}
OPTIONS = {"type": "array", "items": {"type": "string"}, "minItems": 4, "maxItems": 4}

CONTENT_SCHEMA = {
    "type": "object", "required": ["paragraphs"],
    "properties": {"paragraphs": {"type": "array", "minItems": 1, "items": {
        "type": "object", "required": ["sentences"],
        "properties": {"sentences": {"type": "array", "minItems": 1, "items": {
            "type": "object", "required": ["en", "zh"],
            "properties": {"en": {"type": "string", "minLength": 1},
                           "zh": {"type": "string", "minLength": 1}}}}}}}},
}

VOCAB_SCHEMA = {
    "type": "array", "minItems": 15, "maxItems": 25,
    "items": {"type": "object", "required": ["word", "pos", "zh", "example"],
              "properties": {k: {"type": "string", "minLength": 1}
                             for k in ["word", "pos", "zh", "example"]}},
}

QUIZ_SCHEMA = {
    "type": "object", "required": ["exam_style", "reading", "cloze"],
    "properties": {
        "exam_style": {"enum": ["entrance", "toefl"]},
        "reading": {"type": "array", "minItems": 20, "maxItems": 20, "items": {
            "type": "object",
            "required": ["id", "question", "options", "answer", "explanation",
                         "paragraph", "difficulty"],
            "properties": {"id": {"type": "string"},
                           "question": {"type": "string", "minLength": 1},
                           "options": OPTIONS, "answer": ANSWER,
                           "explanation": {"type": "string", "minLength": 1},
                           "paragraph": {"type": "integer", "minimum": 0},
                           "difficulty": DIFFICULTY}}},
        "cloze": {"type": "array", "minItems": 20, "maxItems": 20, "items": {
            "type": "object",
            "required": ["id", "sentence", "options", "answer", "hint_zh",
                         "explanation", "paragraph", "difficulty"],
            "properties": {"id": {"type": "string"},
                           "sentence": {"type": "string", "minLength": 1},
                           "options": OPTIONS, "answer": ANSWER,
                           "hint_zh": {"type": "string", "minLength": 1},
                           "explanation": {"type": "string", "minLength": 1},
                           "paragraph": {"type": "integer", "minimum": 0},
                           "difficulty": DIFFICULTY}}},
    },
}

GRAMMAR_SCHEMA = {
    "type": "array", "items": {
        "type": "object",
        "required": ["id", "level", "kind", "point", "sentence", "options",
                     "answer", "explanation", "difficulty", "created_at"],
        # point 不設 enum：文法點清單只留在 /grammar skill 一份，
        # 抄一份進來就會有兩份不同步的清單
        "properties": {"id": {"type": "string", "minLength": 1},
                       "level": {"enum": LEVELS},
                       "kind": {"enum": ["fill", "error"]},
                       "point": {"type": "string", "minLength": 1},
                       "sentence": {"type": "string", "minLength": 1},
                       "options": OPTIONS, "answer": ANSWER,
                       "explanation": {"type": "string", "minLength": 1},
                       "difficulty": DIFFICULTY,
                       "created_at": {"type": "string", "minLength": 1}},
        "if": {"properties": {"kind": {"const": "fill"}}, "required": ["kind"]},
        "then": {"properties": {"sentence": {"pattern": "___"}}}},
}

# 單字題庫。沒有 level：題目的難度來自單字表裡的字，不來自 CEFR 等級，
# 而且文法題那個 level 也沒有任何讀取端在用
VOCAB_BANK_SCHEMA = {
    "type": "array", "items": {
        "type": "object",
        "required": ["id", "word", "sentence", "options", "answer", "hint_zh",
                     "explanation", "difficulty", "created_at"],
        "properties": {"id": {"type": "string", "minLength": 1},
                       "word": {"type": "string", "minLength": 1},
                       "sentence": {"type": "string", "pattern": "___"},
                       "options": OPTIONS, "answer": ANSWER,
                       "hint_zh": {"type": "string", "minLength": 1},
                       "explanation": {"type": "string", "minLength": 1},
                       "difficulty": DIFFICULTY,
                       "created_at": {"type": "string", "minLength": 1}}},
}

FILES = {"content.json": CONTENT_SCHEMA, "vocab.json": VOCAB_SCHEMA,
         "quiz.json": QUIZ_SCHEMA}


def validate_article_dir(article_dir: Path) -> list[str]:
    errors: list[str] = []
    for name, schema in FILES.items():
        path = article_dir / name
        if not path.exists():
            errors.append(f"{name}: 檔案不存在")
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"{name}: JSON 解析失敗 {exc}")
            continue
        for err in Draft202012Validator(schema).iter_errors(data):
            loc = "/".join(str(p) for p in err.absolute_path)
            errors.append(f"{name} {loc}: {err.message}")
    return errors


def validate_grammar_bank(bank) -> list[str]:
    errors = [f"grammar.json {'/'.join(str(p) for p in err.absolute_path)}: {err.message}"
              for err in Draft202012Validator(GRAMMAR_SCHEMA).iter_errors(bank)]
    # 改錯題的選項是句中片段，作答者要自己在句子裡找；同一片段出現兩次題目就有歧義
    for item in bank if isinstance(bank, list) else []:
        if not isinstance(item, dict) or item.get("kind") != "error":
            continue
        sentence = item.get("sentence") or ""
        for opt in item.get("options") or []:
            times = sentence.count(opt) if isinstance(opt, str) else 0
            if times != 1:
                errors.append(f"grammar.json {item.get('id')}: 改錯題片段"
                              f"「{opt}」在句中出現 {times} 次，必須恰好一次")
    return errors


def validate_vocab_bank(bank) -> list[str]:
    errors = [f"vocab.json {'/'.join(str(p) for p in err.absolute_path)}: {err.message}"
              for err in Draft202012Validator(VOCAB_BANK_SCHEMA).iter_errors(bank)]
    for item in bank if isinstance(bank, list) else []:
        if not isinstance(item, dict):
            continue
        word = item.get("word") or ""
        options = item.get("options") or []
        answer = item.get("answer")
        if isinstance(answer, int) and 0 <= answer < len(options):
            # 正解就是這個字，不然題目挖的空跟考的字是兩回事
            if str(options[answer]).casefold() != word.casefold():
                errors.append(f"vocab.json {item.get('id')}: 正解選項"
                              f"「{options[answer]}」不是這一題的字「{word}」")
        if word and re.search(rf"\b{re.escape(word)}\b",
                              item.get("sentence") or "", re.I):
            errors.append(f"vocab.json {item.get('id')}: 句子裡出現了「{word}」，"
                          f"答案會直接被看到")
    return errors


BANK_VALIDATORS = {"--grammar": ("grammar.json", validate_grammar_bank),
                   "--vocab": ("vocab.json", validate_vocab_bank)}

if __name__ == "__main__":
    data_root = Path(__file__).resolve().parent.parent / "data"
    if len(sys.argv) > 1 and sys.argv[1] in BANK_VALIDATORS:
        name, validate = BANK_VALIDATORS[sys.argv[1]]
        bank_path = data_root / name
        errs = validate(json.loads(bank_path.read_text(encoding="utf-8"))) \
            if bank_path.exists() else [f"{name}: 檔案不存在"]
    else:
        errs = validate_article_dir(data_root / "articles" / sys.argv[1])
    for e in errs:
        print(e, file=sys.stderr)
    print("驗證通過" if not errs else f"共 {len(errs)} 個錯誤")
    sys.exit(1 if errs else 0)
