import pytest

from server import grammar


def fill_item(sentence="___ the report, she left the office.", point="分詞構句"):
    return {"level": "B2", "kind": "fill", "point": point, "sentence": sentence,
            "options": ["Having finished", "Have finished", "Finished having",
                        "To have finish"],
            "answer": 0, "explanation": "說明", "difficulty": "medium"}


def error_item(sentence="The report were finished by the team last week.",
               options=None):
    return {"level": "B2", "kind": "error", "point": "被動語態",
            "sentence": sentence,
            "options": options or ["The report", "were finished", "by the team",
                                   "last week"],
            "answer": 1, "explanation": "說明", "difficulty": "easy"}


def test_append_assigns_ids_and_keeps_earlier_batches(tmp_path):
    grammar.append_items(tmp_path, [fill_item(), error_item()])
    grammar.append_items(tmp_path, [fill_item(sentence="___ it twice, he gave up.")])
    bank = grammar.load_bank(tmp_path)
    assert [q["id"] for q in bank] == ["g1", "g2", "g3"]
    assert all(q["created_at"] for q in bank)


def test_same_sentence_skipped_but_new_sentence_of_same_point_allowed(tmp_path):
    grammar.append_items(tmp_path, [fill_item()])
    result = grammar.append_items(tmp_path, [
        fill_item(),
        fill_item(sentence="___ the door, she realised the key was inside."),
    ])
    assert result == {"added": 1, "skipped": 1}
    assert len(grammar.load_bank(tmp_path)) == 2


def test_invalid_item_leaves_bank_untouched(tmp_path):
    grammar.append_items(tmp_path, [fill_item()])
    with pytest.raises(ValueError):
        # 填空題沒有挖空處
        grammar.append_items(tmp_path, [fill_item(sentence="She left the office.")])
    assert len(grammar.load_bank(tmp_path)) == 1


def test_error_item_with_repeated_segment_rejected(tmp_path):
    with pytest.raises(ValueError, match="恰好一次"):
        grammar.append_items(tmp_path, [error_item(
            sentence="She has been working and has been waiting.",
            options=["She", "has been", "working", "waiting"])])
    assert grammar.load_bank(tmp_path) == []


def test_find_by_id(tmp_path):
    grammar.append_items(tmp_path, [fill_item()])
    bank = grammar.load_bank(tmp_path)
    assert grammar.find(bank, "g1")["point"] == "分詞構句"
    assert grammar.find(bank, "g99") is None


def test_broken_bank_file_reads_as_empty(tmp_path):
    (tmp_path / "grammar.json").write_text("{壞檔", encoding="utf-8")
    assert grammar.load_bank(tmp_path) == []


def test_toggle_favorite_adds_and_removes(tmp_path):
    grammar.append_items(tmp_path, [fill_item(), error_item()])
    assert grammar.toggle_favorite(tmp_path, "g1", True) == ["g1"]
    assert grammar.toggle_favorite(tmp_path, "g2", True) == ["g1", "g2"]
    assert grammar.toggle_favorite(tmp_path, "g1", False) == ["g2"]
    assert grammar.load_favorites(tmp_path) == ["g2"]


def test_toggle_favorite_twice_does_not_duplicate(tmp_path):
    grammar.append_items(tmp_path, [fill_item()])
    grammar.toggle_favorite(tmp_path, "g1", True)
    assert grammar.toggle_favorite(tmp_path, "g1", True) == ["g1"]


def test_favorite_questions_returns_bodies_in_order(tmp_path):
    grammar.append_items(tmp_path, [fill_item(), error_item()])
    grammar.toggle_favorite(tmp_path, "g2", True)
    grammar.toggle_favorite(tmp_path, "g1", True)
    assert [q["id"] for q in grammar.favorite_questions(tmp_path)] == ["g2", "g1"]


def test_favorites_survive_new_questions_and_ignore_gone_ids(tmp_path):
    grammar.append_items(tmp_path, [fill_item()])
    grammar.toggle_favorite(tmp_path, "g1", True)
    grammar.toggle_favorite(tmp_path, "g9", True)  # 題庫裡沒有這一題
    grammar.append_items(tmp_path, [fill_item(sentence="___ it twice, he gave up.")])
    assert grammar.load_favorites(tmp_path) == ["g1", "g9"]
    assert [q["id"] for q in grammar.favorite_questions(tmp_path)] == ["g1"]


def test_broken_favorites_file_reads_as_empty(tmp_path):
    (tmp_path / "favorites.json").write_text("{壞檔", encoding="utf-8")
    assert grammar.load_favorites(tmp_path) == []
