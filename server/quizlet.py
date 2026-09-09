"""單字表與 Quizlet 匯入格式的雙向轉換。

Quizlet 允許逗號、Tab 或破折號當詞義分隔，但中文釋義本身含「，」「、」，
所以匯出固定用 Tab；卡片之間用換行。匯入的檔案是使用者自己從 Quizlet
匯出的，分隔符號設過什麼我們不知道，所以解析要寬鬆。
"""
import re

TERM_SEP = "\t"
CARD_SEP = "\n"
EXAMPLE_PREFIX = "｜例："
# 卡背開頭若是詞性就切出來。Quizlet 卡片沒有詞性欄位，這些前綴是使用者
# （或 glossa 自己的匯出）寫在釋義前面的
POS_PREFIX = re.compile(
    r"^((?:n|v|vt|vi|adj|adv|prep|conj|pron|phr|idiom)\.)\s*", re.I)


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


def _split_definition(definition: str) -> tuple[str, str, str]:
    definition, _, example = definition.partition(EXAMPLE_PREFIX)
    match = POS_PREFIX.match(definition.strip())
    pos = match.group(1).lower() if match else ""
    zh = definition[match.end():] if match else definition
    return pos, zh.strip(), example.strip()


def from_quizlet(text: str) -> list[dict]:
    """把 Quizlet 匯出的文字解析成單字表的 items。

    切不乾淨的行照樣收下來（zh 會是空的），由匯入前的預覽讓使用者自己看到。
    """
    items = []
    for line in (text or "").splitlines():
        term, sep, definition = line.partition(TERM_SEP)
        if not sep:
            # 沒有 Tab 就退而用逗號。中文釋義用的是全形「，」，切不到半形逗號
            term, sep, definition = line.partition(",")
        word = _flatten(term)
        if not word:
            continue
        pos, zh, example = _split_definition(definition)
        items.append({"word": word, "pos": pos, "zh": zh, "example": example,
                      "source_slug": None})
    return items
