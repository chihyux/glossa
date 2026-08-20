import json

import settings


def test_defaults_merge(tmp_path):
    (tmp_path / "settings.json").write_text(json.dumps({"current_level": "C1"}))
    s = settings.load_settings(tmp_path)
    assert s["current_level"] == "C1"
    assert s["promote_threshold"] == 85  # 缺的欄位補預設


def test_defaults_include_categories():
    assert settings.DEFAULTS["categories"] == ["tech"]


def test_hint_weight_is_retired():
    # 提示改成只在檢討畫面出現，折分機制不存在了
    assert "hint_weight" not in settings.DEFAULTS


def test_save_keeps_trailing_newline(tmp_path):
    # settings.json 進版控，少了結尾換行每次存檔都會多出無意義 diff
    settings.save_settings(tmp_path, {"current_level": "C1"})
    assert (tmp_path / "settings.json").read_text(encoding="utf-8").endswith("\n")


def test_missing_file_gives_defaults(tmp_path):
    assert settings.load_settings(tmp_path) == settings.DEFAULTS
