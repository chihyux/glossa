import pytest

from server import wordlists


@pytest.fixture(autouse=True)
def no_repo_builtins(tmp_path, monkeypatch):
    # 沒指定 builtin_dir 的測試不該讀到 repo 裡實際的內建單字表
    monkeypatch.setattr(wordlists, "BUILTIN_DIR", tmp_path / "no-builtin")

ITEM = {"word": "proliferation", "pos": "n.", "zh": "激增、擴散",
        "example": "The proliferation of AI tools.", "source_slug": "slug-a"}


def test_create_assigns_sequential_ids(tmp_path):
    first = wordlists.create_wordlist(tmp_path, "科技字彙")
    second = wordlists.create_wordlist(tmp_path, "研究所必背")
    assert first["id"] == "wl-1" and second["id"] == "wl-2"
    assert first["count"] == 0
    assert [w["name"] for w in wordlists.summaries(tmp_path)] == ["科技字彙", "研究所必背"]


def test_create_rejects_blank_and_duplicate_names(tmp_path):
    wordlists.create_wordlist(tmp_path, "科技字彙")
    with pytest.raises(ValueError):
        wordlists.create_wordlist(tmp_path, "   ")
    with pytest.raises(ValueError):
        wordlists.create_wordlist(tmp_path, "科技字彙")


def test_add_items_dedupes_case_insensitively(tmp_path):
    wid = wordlists.create_wordlist(tmp_path, "L")["id"]
    assert wordlists.add_items(tmp_path, wid, [ITEM]) == {"added": 1, "skipped": 0}
    again = [{**ITEM, "word": "Proliferation "}, {**ITEM, "word": "obstacle"}]
    assert wordlists.add_items(tmp_path, wid, again) == {"added": 1, "skipped": 1}
    assert [i["word"] for i in wordlists.get_wordlist(tmp_path, wid)["items"]] == \
        ["proliferation", "obstacle"]


def test_add_items_keeps_only_known_fields(tmp_path):
    wid = wordlists.create_wordlist(tmp_path, "L")["id"]
    wordlists.add_items(tmp_path, wid, [{**ITEM, "junk": "x"}])
    stored = wordlists.get_wordlist(tmp_path, wid)["items"][0]
    assert set(stored) == {"word", "pos", "zh", "example", "source_slug"}


def test_add_items_to_missing_list_raises(tmp_path):
    with pytest.raises(KeyError):
        wordlists.add_items(tmp_path, "wl-9", [ITEM])


def test_remove_item_by_word_case_insensitively(tmp_path):
    wid = wordlists.create_wordlist(tmp_path, "L")["id"]
    wordlists.add_items(tmp_path, wid, [ITEM, {**ITEM, "word": "poster child"}])
    assert wordlists.remove_item(tmp_path, wid, "POSTER CHILD") == 1
    with pytest.raises(KeyError):
        wordlists.remove_item(tmp_path, wid, "nope")


def test_rename_and_delete(tmp_path):
    wid = wordlists.create_wordlist(tmp_path, "舊名")["id"]
    other = wordlists.create_wordlist(tmp_path, "別的")["id"]
    assert wordlists.rename_wordlist(tmp_path, wid, "新名")["name"] == "新名"
    with pytest.raises(ValueError):
        wordlists.rename_wordlist(tmp_path, wid, "別的")
    wordlists.delete_wordlist(tmp_path, other)
    assert [w["id"] for w in wordlists.summaries(tmp_path)] == [wid]
    with pytest.raises(KeyError):
        wordlists.delete_wordlist(tmp_path, other)


def test_broken_file_gives_empty_list(tmp_path):
    (tmp_path / "wordlists.json").write_text("{ 壞掉的 json", encoding="utf-8")
    assert wordlists.summaries(tmp_path) == []


def test_saved_file_has_trailing_newline(tmp_path):
    wordlists.create_wordlist(tmp_path, "L")
    assert (tmp_path / "wordlists.json").read_text(encoding="utf-8").endswith("\n")


def _builtin(tmp_path, name, text):
    folder = tmp_path / "builtin"
    folder.mkdir(exist_ok=True)
    (folder / f"{name}.txt").write_text(text, encoding="utf-8")
    return folder


def test_builtin_lists_come_first_and_dedupe(tmp_path):
    folder = _builtin(tmp_path, "必背", "spur\tv. 刺激\nSpur\t重複\nobstacle,障礙\n")
    wordlists.create_wordlist(tmp_path, "自己的", builtin_dir=folder)
    names = [(w["name"], w["builtin"]) for w in
             wordlists.summaries(tmp_path, builtin_dir=folder)]
    assert names == [("必背", True), ("自己的", False)]
    items = wordlists.get_wordlist(tmp_path, "builtin-必背", builtin_dir=folder)["items"]
    assert [(i["word"], i["pos"], i["zh"]) for i in items] == \
        [("spur", "v.", "刺激"), ("obstacle", "", "障礙")]


def test_builtin_lists_reject_writes(tmp_path):
    folder = _builtin(tmp_path, "必背", "spur\t刺激\n")
    wid = "builtin-必背"
    with pytest.raises(wordlists.ReadOnlyError):
        wordlists.add_items(tmp_path, wid, [ITEM], builtin_dir=folder)
    with pytest.raises(wordlists.ReadOnlyError):
        wordlists.remove_item(tmp_path, wid, "spur", builtin_dir=folder)
    with pytest.raises(wordlists.ReadOnlyError):
        wordlists.rename_wordlist(tmp_path, wid, "新名", builtin_dir=folder)
    with pytest.raises(wordlists.ReadOnlyError):
        wordlists.delete_wordlist(tmp_path, wid, builtin_dir=folder)
    with pytest.raises(KeyError):
        wordlists.delete_wordlist(tmp_path, "builtin-沒有這份", builtin_dir=folder)
    assert not (tmp_path / "wordlists.json").exists()


def test_user_list_cannot_take_builtin_name(tmp_path):
    folder = _builtin(tmp_path, "必背", "spur\t刺激\n")
    with pytest.raises(ValueError):
        wordlists.create_wordlist(tmp_path, "必背", builtin_dir=folder)
    wid = wordlists.create_wordlist(tmp_path, "L", builtin_dir=folder)["id"]
    with pytest.raises(ValueError):
        wordlists.rename_wordlist(tmp_path, wid, "必背", builtin_dir=folder)


def test_unreadable_builtin_file_is_skipped(tmp_path):
    folder = _builtin(tmp_path, "好的", "spur\t刺激\n")
    (folder / "壞的.txt").write_bytes("spur\t刺激".encode("big5"))
    assert [w["name"] for w in wordlists.summaries(tmp_path, builtin_dir=folder)] \
        == ["好的"]


def test_pending_words_skips_quizzed_and_cross_list_duplicates(tmp_path):
    import json
    # 內建表依檔名排序，用 a、b 讓先後固定
    folder = _builtin(tmp_path, "a", "spur\t刺激｜例：Hunger spurred him on.\n"
                      "obstacle\t障礙\nabound\t大量存在\n")
    _builtin(tmp_path, "b", "Spur\t激勵\nzeal\t熱誠\n")
    (tmp_path / "vocab.json").write_text(json.dumps([{"id": "v1", "word": "OBSTACLE"}]),
                                         encoding="utf-8")
    result = wordlists.pending_words(tmp_path, 2, builtin_dir=folder)
    assert result["remaining"] == 3
    assert [i["word"] for i in result["items"]] == ["spur", "abound"]
    assert result["items"][0] == {"word": "spur", "pos": "", "zh": "刺激",
                                  "example": "Hunger spurred him on."}
    only = wordlists.pending_words(tmp_path, 10, name="b", builtin_dir=folder)
    assert [i["word"] for i in only["items"]] == ["Spur", "zeal"]
    with pytest.raises(wordlists.UnknownWordlistError):
        wordlists.pending_words(tmp_path, 10, name="沒有", builtin_dir=folder)


def test_pending_words_batch_size_is_at_least_one(tmp_path):
    folder = _builtin(tmp_path, "a", "spur\t刺激\nzeal\t熱誠\n")
    for limit in (0, -5):
        result = wordlists.pending_words(tmp_path, limit, builtin_dir=folder)
        assert result == {"remaining": 2, "items": [
            {"word": "spur", "pos": "", "zh": "刺激", "example": ""}]}


def test_pending_words_bad_item_is_not_reported_as_unknown_list(tmp_path):
    import json
    (tmp_path / "wordlists.json").write_text(json.dumps(
        [{"id": "wl-1", "name": "mine", "created_at": "2026-01-01",
          "items": [{"zh": "沒有單字"}]}]), encoding="utf-8")
    # 資料壞掉要照實噴錯，不能被 CLI 印成「找不到單字表」
    with pytest.raises(KeyError):
        wordlists.pending_words(tmp_path, 10, builtin_dir=tmp_path / "none")


def test_user_list_sharing_a_builtin_name(tmp_path):
    import json
    folder = _builtin(tmp_path, "托福", "spur\t刺激\n")
    # 模擬內建檔案晚於自建表加進 repo：直接寫檔，繞過建立時的名稱檢查
    (tmp_path / "wordlists.json").write_text(json.dumps(
        [{"id": "wl-1", "name": "托福", "created_at": "2026-01-01",
          "items": [{"word": "zeal", "pos": "", "zh": "熱誠"}]}]), encoding="utf-8")
    with pytest.raises(wordlists.AmbiguousWordlistError):
        wordlists.pending_words(tmp_path, 10, name="托福", builtin_dir=folder)
    # 改回原名照樣能存，改成別的名稱後兩份就分得開
    wordlists.rename_wordlist(tmp_path, "wl-1", "托福", builtin_dir=folder)
    wordlists.rename_wordlist(tmp_path, "wl-1", "我的托福", builtin_dir=folder)
    only = wordlists.pending_words(tmp_path, 10, name="托福", builtin_dir=folder)
    assert [i["word"] for i in only["items"]] == ["spur"]
