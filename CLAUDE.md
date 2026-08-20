# glossa

英語練習工具：抓 CNN 科技文章、逐句翻譯、出題測驗、分析程度。

## 指令

- `/fetch [N|url]`：跑 `fetcher/fetch.py` 抓文章，接著自動執行 /process
- `/process`：對所有 `status: fetched` 的文章翻譯＋出題＋難度標記
- `/regen <slug>`：依目前 `exam_style` 重新出題（覆蓋 quiz.json，不動翻譯）
- `/review-progress`：讀作答紀錄產質性報告，存 `data/reports/`

## 慣例與底線

- 中文輸出一律繁體中文
- `data/`（文章、成績、報告、單字表）與 `docs/superpowers/specs/` 不進 git
- process 產出的 JSON 必須通過 `tests/` 的 schema 驗證才能把文章標為 `ready`
- 可調參數（升降級門檻、提示權重、exam_style、抓取分類 categories、
  每題秒數、錯題畢業次數）集中在 `data/settings.json`，不要寫死在程式裡；
  讀寫一律走根目錄的 `settings.py`（fetcher 與 server 共用同一份預設值）
- server 是純本機工具，不對外開放、不呼叫外部 API

## 開發

```
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest
.venv/bin/python server/app.py
```
