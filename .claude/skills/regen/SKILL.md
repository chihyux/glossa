---
name: regen
description: 依目前 exam_style 對指定文章重新出題（只覆蓋 quiz.json）。用法 /regen <slug>。
---

1. 參數必須是 `data/articles/` 下存在且 `status: ready` 的 slug，否則回報並停止。
2. 讀 article.md 正文、content.json、vocab.json 與 settings.json 的 exam_style。
3. 依 process-article skill 第 4 節的規格重新產生 quiz.json（覆蓋舊檔）。
4. 執行 `.venv/bin/python -m server.schemas <slug>`，不通過就修到通過。
5. 回報新 exam_style 與題目摘要。翻譯與生字不動。
