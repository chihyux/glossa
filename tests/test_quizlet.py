from server import quizlet

ITEM = {"word": "proliferation", "pos": "n.", "zh": "激增、擴散",
        "example": "The proliferation of AI tools has grown.",
        "source_slug": "a-slug"}


def test_tab_between_term_and_definition():
    assert quizlet.to_quizlet([ITEM]) == "proliferation\tn. 激增、擴散"


def test_newline_between_cards():
    out = quizlet.to_quizlet([ITEM, {**ITEM, "word": "obstacle", "zh": "障礙"}])
    assert out.split("\n") == ["proliferation\tn. 激增、擴散", "obstacle\tn. 障礙"]


def test_with_example_appends_sentence():
    out = quizlet.to_quizlet([ITEM], with_example=True)
    assert out == ("proliferation\tn. 激增、擴散｜例："
                   "The proliferation of AI tools has grown.")


def test_empty_pos_leaves_no_leading_space():
    assert quizlet.to_quizlet([{**ITEM, "pos": ""}]) == "proliferation\t激增、擴散"


def test_tabs_and_newlines_inside_fields_are_flattened():
    # 一張卡不能跨行，否則 Quizlet 會把它誤切成兩張
    messy = {**ITEM, "word": "poster\tchild", "zh": "典型\n代表"}
    out = quizlet.to_quizlet([messy])
    assert out == "poster child\tn. 典型 代表"
    assert out.count("\t") == 1


def test_missing_example_with_flag_on_is_ignored():
    assert quizlet.to_quizlet([{**ITEM, "example": ""}], with_example=True) == \
        "proliferation\tn. 激增、擴散"


def test_empty_list_is_empty_string():
    assert quizlet.to_quizlet([]) == ""


def test_from_quizlet_splits_term_and_definition():
    items = quizlet.from_quizlet("proliferation\tn. 激增、擴散")
    assert items == [{"word": "proliferation", "pos": "n.", "zh": "激增、擴散",
                      "example": "", "source_slug": None}]


def test_from_quizlet_without_pos_prefix():
    items = quizlet.from_quizlet("obstacle\t障礙")
    assert items[0]["pos"] == "" and items[0]["zh"] == "障礙"


def test_from_quizlet_falls_back_to_comma():
    # 使用者在 Quizlet 選的分隔可能是逗號；中文釋義用的是全形「，」，切不到
    items = quizlet.from_quizlet("obstacle,障礙，阻礙")
    assert items[0]["word"] == "obstacle" and items[0]["zh"] == "障礙，阻礙"


def test_from_quizlet_skips_blank_lines():
    assert len(quizlet.from_quizlet("a\t甲\n\n   \nb\t乙\n")) == 2


def test_from_quizlet_keeps_lines_it_cannot_split():
    # 切不乾淨照樣收，中文留空由匯入前的預覽讓使用者看到
    items = quizlet.from_quizlet("obstacle")
    assert items == [{"word": "obstacle", "pos": "", "zh": "", "example": "",
                      "source_slug": None}]


def test_round_trip_recovers_example():
    out = quizlet.to_quizlet([ITEM], with_example=True)
    back = quizlet.from_quizlet(out)[0]
    assert back["word"] == ITEM["word"] and back["pos"] == ITEM["pos"]
    assert back["zh"] == ITEM["zh"] and back["example"] == ITEM["example"]
