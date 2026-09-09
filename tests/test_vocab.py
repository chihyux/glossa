import pytest

from server import vocab


def item(word="spur", sentence="The subsidy will ___ demand for cars.",
         options=None):
    return {"word": word, "sentence": sentence,
            "options": options or [word, "spare", "spurn", "sprout"],
            "answer": 0, "hint_zh": "刺激、促進", "explanation": "說明",
            "difficulty": "medium"}


def test_append_assigns_v_prefixed_ids_and_keeps_earlier_batches(tmp_path):
    vocab.append_items(tmp_path, [item(), item(word="commodity",
                                              options=["commodity", "comedy",
                                                       "commotion", "committee"])])
    vocab.append_items(tmp_path, [item(word="underpin",
                                       options=["underpin", "undermine",
                                                "underline", "undertake"])])
    bank = vocab.load_bank(tmp_path)
    assert [q["id"] for q in bank] == ["v1", "v2", "v3"]
    assert all(q["created_at"] for q in bank)


def test_same_word_is_skipped(tmp_path):
    vocab.append_items(tmp_path, [item()])
    result = vocab.append_items(tmp_path, [
        item(sentence="Tax cuts ___ consumer spending."),  # 同一個字換句子也不收
        item(word="commodity", options=["commodity", "comedy", "commotion",
                                        "committee"]),
    ])
    assert result == {"added": 1, "skipped": 1}
    assert vocab.words(vocab.load_bank(tmp_path)) == {"spur", "commodity"}


def test_answer_option_must_be_the_word(tmp_path):
    with pytest.raises(ValueError, match="不是這一題的字"):
        vocab.append_items(tmp_path, [
            {**item(), "options": ["spare", "spurn", "sprout", "spur"]}])
    assert vocab.load_bank(tmp_path) == []


def test_word_visible_in_sentence_rejected(tmp_path):
    with pytest.raises(ValueError, match="答案會直接被看到"):
        vocab.append_items(tmp_path, [
            item(sentence="A spur is what a subsidy gives: it will ___ demand.")])
    assert vocab.load_bank(tmp_path) == []


def test_inflected_form_in_sentence_is_allowed(tmp_path):
    # 比對看的是完整詞：spurred 不是 spur，不算洩答案
    vocab.append_items(tmp_path, [
        item(sentence="Last year's cuts spurred sales, and this one will ___ more.")])
    assert len(vocab.load_bank(tmp_path)) == 1


def test_sentence_without_blank_rejected(tmp_path):
    with pytest.raises(ValueError):
        vocab.append_items(tmp_path, [item(sentence="The subsidy will help.")])
    assert vocab.load_bank(tmp_path) == []


def test_find_by_id(tmp_path):
    vocab.append_items(tmp_path, [item()])
    bank = vocab.load_bank(tmp_path)
    assert vocab.find(bank, "v1")["word"] == "spur"
    assert vocab.find(bank, "v99") is None


def test_broken_bank_file_reads_as_empty(tmp_path):
    (tmp_path / "vocab.json").write_text("{壞檔", encoding="utf-8")
    assert vocab.load_bank(tmp_path) == []
