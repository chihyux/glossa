"""把單字表轉成 Quizlet 匯入用的文字。

Quizlet 允許逗號、Tab 或破折號當詞義分隔，但中文釋義本身含「，」「、」，
所以固定用 Tab；卡片之間用換行。
"""
import re

TERM_SEP = "\t"
CARD_SEP = "\n"
EXAMPLE_PREFIX = "｜例："


def _flatten(text: str) -> str:
    # 卡片內出現 Tab 或換行會被 Quizlet 誤切成兩張卡
    return re.sub(r"[\t\r\n]+", " ", (text or "").strip())


def _definition(item: dict, with_example: bool) -> str:
    parts = [_flatten(item.get("pos", "")), _flatten(item.get("zh", ""))]
    definition = " ".join(p for p in parts if p)
    example = _flatten(item.get("example", "")) if with_example else ""
    if example:
        definition = f"{definition}{EXAMPLE_PREFIX}{example}"
    return definition


def to_quizlet(items: list[dict], with_example: bool = False) -> str:
    lines = [f"{_flatten(item['word'])}{TERM_SEP}{_definition(item, with_example)}"
             for item in items]
    return CARD_SEP.join(lines)
