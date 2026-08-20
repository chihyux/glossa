import json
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


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent / "data" / "articles"
    target = root / sys.argv[1]
    errs = validate_article_dir(target)
    for e in errs:
        print(e, file=sys.stderr)
    print("驗證通過" if not errs else f"共 {len(errs)} 個錯誤")
    sys.exit(1 if errs else 0)
