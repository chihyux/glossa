---
name: fetch
description: 抓最新 CNN 科技文章並自動翻譯出題。用法 /fetch [N|url]，預設 5 篇。
---

1. 執行 `.venv/bin/python fetcher/fetch.py $ARGUMENTS`（無參數則不帶）。
2. 若指令回報 0 篇待處理，直接回報結果結束。
3. 否則呼叫 process-article skill 處理所有 status: fetched 的文章。
4. 最後總結：新抓幾篇、處理成功幾篇、失敗清單與原因。
