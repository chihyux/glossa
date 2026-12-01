"""可調參數的單一來源。fetcher 與 server 都讀這裡，避免各自複製一份預設值。"""
import json
from pathlib import Path

DEFAULT_DATA_DIR = Path(__file__).resolve().parent / "data"

DEFAULTS = {
    "exam_style": "entrance",
    "categories": ["tech"],
    "current_level": "B2",
    "promote_threshold": 85,
    "demote_threshold": 60,
    "window_size": 3,
    "seconds_per_reading": 75,
    "seconds_per_cloze": 45,
    "seconds_per_grammar": 40,
    "seconds_per_vocab": 30,
    "graduate_correct_count": 2,
    "vocab_batch_size": 20,
}


def load_settings(data_dir: Path) -> dict:
    path = data_dir / "settings.json"
    stored = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    return {**DEFAULTS, **stored}


def save_settings(data_dir: Path, values: dict) -> None:
    (data_dir / "settings.json").write_text(
        json.dumps(values, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
