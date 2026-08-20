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
