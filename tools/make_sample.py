"""產生一篇原創樣本文章供 UI 手動驗收，不含任何 CNN 內容。"""
import json
import sys
from pathlib import Path

# 直接用 python tools/make_sample.py 執行時，sys.path 只有 tools/，補上 repo root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fetcher import article_io

DATA = Path(__file__).resolve().parent.parent / "data" / "articles"
SLUG = "2026-08-20-sample-quantum-chips"

meta = {"title": "Sample: Quantum Chips Move Closer to Market",
        "url": "local://sample", "published": "2026-08-20",
        "fetched_at": "2026-08-20T09:00:00+08:00", "status": "ready",
        "cefr": "B2",
        "metrics": {"avg_sentence_len": 18.0, "rare_word_ratio": 0.12,
                    "fk_grade": 11.5}}

sents = [("Researchers unveiled a prototype quantum chip this week.",
          "研究人員本週發表了一款量子晶片原型。"),
         ("The device operates at room temperature, a longstanding obstacle.",
          "這個裝置能在室溫下運作，這是長期以來的障礙。"),
         ("Analysts caution that commercial deployment remains years away.",
          "分析師提醒，商業部署仍需數年時間。")]

content = {"paragraphs": [{"sentences": [{"en": e, "zh": z} for e, z in sents]}]}
vocab = [{"word": w, "pos": p, "zh": z, "example": ex} for w, p, z, ex in [
    ("prototype", "n.", "原型", sents[0][0]),
    ("obstacle", "n.", "障礙", sents[1][0]),
    ("deployment", "n.", "部署", sents[2][0]),
]] + [{"word": f"filler{i}", "pos": "n.", "zh": "佔位",
       "example": "Filler."} for i in range(12)]


def q_reading(i):
    return {"id": f"r{i}", "question": f"Reading question {i}: what was unveiled?",
            "options": ["A quantum chip", "A phone", "A car", "A satellite"],
            "answer": 0, "explanation": "首段明講 quantum chip。",
            "paragraph": 0, "difficulty": ["easy", "medium", "hard"][i % 3]}


def q_cloze(i):
    return {"id": f"c{i}",
            "sentence": "Analysts caution that commercial ___ remains years away.",
            "options": ["deployment", "prototype", "obstacle", "temperature"],
            "answer": 0, "hint_zh": "部署",
            "explanation": "搭配 commercial 的是 deployment。",
            "paragraph": 0, "difficulty": ["easy", "medium", "hard"][i % 3]}


quiz = {"exam_style": "entrance",
        "reading": [q_reading(i) for i in range(20)],
        "cloze": [q_cloze(i) for i in range(20)]}

d = DATA / SLUG
article_io.write_article(d, meta, " ".join(e for e, _ in sents))
for name, obj in [("content.json", content), ("vocab.json", vocab),
                  ("quiz.json", quiz)]:
    (d / name).write_text(json.dumps(obj, ensure_ascii=False, indent=1),
                          encoding="utf-8")
print(f"樣本已建立: {SLUG}")
