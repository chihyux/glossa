import pytest

from server import wordlists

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
