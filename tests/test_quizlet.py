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


def test_from_quizlet_falls_back_to_run_of_spaces():
    # 方括號裡的半形逗號不能被當成分隔
    items = quizlet.from_quizlet("paddle    [v, n] 划槳；槳")
    assert (items[0]["word"], items[0]["pos"], items[0]["zh"]) == \
        ("paddle", "[v, n]", "划槳；槳")


def test_bracket_pos_round_trips():
    items = quizlet.from_quizlet("pact\t[n] 協定；條約")
    assert items[0]["pos"] == "[n]"
    assert quizlet.to_quizlet(items) == "pact\t[n] 協定；條約"


def test_single_space_term_is_not_split():
    items = quizlet.from_quizlet("poster child\t典型")
    assert items[0]["word"] == "poster child"


def test_indented_line_without_tab_is_kept():
    items = quizlet.from_quizlet("  paddle  [v, n] 划槳")
    assert (items[0]["word"], items[0]["pos"], items[0]["zh"]) == \
        ("paddle", "[v, n]", "划槳")


def test_spaces_inside_example_do_not_split_the_card():
    # 逗號分隔的卡片，例句裡的連續空白不能搶先被當成分隔
    items = quizlet.from_quizlet("obstacle,障礙｜例：A big  obstacle.")
    assert (items[0]["word"], items[0]["zh"], items[0]["example"]) == \
        ("obstacle", "障礙", "A big  obstacle.")


def test_comma_or_run_of_spaces_picks_the_clean_split():
    cases = {
        "word,n.  意思": ("word", "n.", "意思"),
        "word,意思  另一個": ("word", "", "意思  另一個"),
        "apple, fruit  n. 蘋果": ("apple, fruit", "n.", "蘋果"),
        "word  中文, 甲": ("word", "", "中文, 甲"),
        "word  [v, n] 意思": ("word", "[v, n]", "意思"),
        "word, [v, n] 意思": ("word", "[v, n]", "意思"),
        # 兩邊都不像中文釋義時照舊以逗號為準
        "obstacle,a thing  that blocks": ("obstacle", "", "a thing  that blocks"),
        # 空白後面先是 [UK] 這類標籤，再接中文，仍算釋義
        "apple, fruit  [UK] 蘋果": ("apple, fruit", "", "[UK] 蘋果"),
        "\tword\t意思": ("word", "", "意思"),
    }
    for line, expected in cases.items():
        [item] = quizlet.from_quizlet(line)
        assert (item["word"], item["pos"], item["zh"]) == expected, line


def test_bracket_tag_that_is_not_pos_stays_in_definition():
    for line, zh in {"word\t[UK] 英式": "[UK] 英式",
                     "word\t[informal] 隨便": "[informal] 隨便"}.items():
        [item] = quizlet.from_quizlet(line)
        assert (item["pos"], item["zh"]) == ("", zh)
        assert quizlet.to_quizlet([item]) == line


def test_pos_case_is_kept_for_round_trip():
    for line in ("word\tV. 意思", "word\t[V, N] 意思"):
        assert quizlet.to_quizlet(quizlet.from_quizlet(line)) == line
