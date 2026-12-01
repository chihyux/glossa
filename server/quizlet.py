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
# 兩種寫法：「n.」或方括號列多個詞性「[v, n]」。方括號整段原樣保留，
# 匯出時才寫得回同一個樣子。方括號只認詞性縮寫，[UK]、[informal] 這類標籤留在中文裡
_POS = r"(?:n|v|vt|vi|adj|adv|prep|conj|pron|phr|idiom|art|aux|int|num)"
POS_PREFIX = re.compile(
    rf"^({_POS}\.|\[{_POS}(?:\s*,\s*{_POS})*\])\s*", re.I)
TAG_PREFIX = re.compile(r"^[\[(][^\])]*[\])]\s*")
# 從網頁或聊天視窗複製出來的文字，Tab 常被換成一串空白
SPACE_SEP = re.compile(r" {2,}")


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


def _split_definition(definition: str) -> tuple[str, str]:
    definition = definition.strip()
    match = POS_PREFIX.match(definition)
    pos = match.group(1) if match else ""  # 照使用者原本的大小寫，匯出才寫得回原樣
    zh = definition[match.end():] if match else definition
    return pos, zh.strip()


def _looks_like_definition(text: str) -> bool:
    """詞性前綴，或中日韓與全形字元開頭。開頭的 [UK]、(informal) 這類標籤先跳過再判斷"""
    text = TAG_PREFIX.sub("", text.lstrip())
    return bool(text) and bool(POS_PREFIX.match(text) or ord(text[0]) >= 0x2E80)


def _split_without_tab(card: str) -> tuple[str, str, str]:
    """沒有 Tab 時，連續空白與逗號都可能是分隔，挑後面像釋義的那一個。

    `word,n.  意思` 切在逗號；`apple, fruit  n. 蘋果` 的逗號屬於單字、
    `word  中文, 甲` 的逗號在釋義裡，這兩種切在空白。兩邊都不像釋義（英文釋義）
    時照舊以逗號為準，`obstacle,a thing  that blocks` 才不會被空白切開。
    逗號前面已經有連續空白，就表示逗號落在釋義裡，不採用。
    """
    term, comma, definition = card.partition(",")
    comma_ok = bool(comma) and not SPACE_SEP.search(term)
    parts = SPACE_SEP.split(card, maxsplit=1)
    space_ok = len(parts) == 2
    if comma_ok and _looks_like_definition(definition):
        return term, comma, definition
    if space_ok and _looks_like_definition(parts[1]):
        return parts[0], " ", parts[1]
    if comma_ok:
        return term, comma, definition
    if space_ok:
        return parts[0], " ", parts[1]
    return card, "", ""


def from_quizlet(text: str) -> list[dict]:
    """把 Quizlet 匯出的文字解析成單字表的 items。

    切不乾淨的行照樣收下來（zh 會是空的），由匯入前的預覽讓使用者自己看到。
    """
    items = []
    for line in (text or "").splitlines():
        # 先切掉例句再找分隔：例句裡的連續空白或逗號不能被當成單字與釋義的分隔。
        # 開頭的空白與 Tab 也先去掉，否則會切出空的單字，整行被當成空行略過
        card, _, example = line.partition(EXAMPLE_PREFIX)
        card = card.strip(" \t")
        term, sep, definition = card.partition(TERM_SEP)
        if not sep:
            # 中文釋義用的是全形「，」，半形逗號才會被當成分隔
            term, sep, definition = _split_without_tab(card)
        word = _flatten(term)
        if not word:
            continue
        pos, zh = _split_definition(definition)
        items.append({"word": word, "pos": pos, "zh": zh,
                      "example": example.strip(), "source_slug": None})
    return items
