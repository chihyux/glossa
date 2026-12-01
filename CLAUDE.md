# glossa

英語練習工具：抓 CNN 科技文章、逐句翻譯、出題測驗、分析程度。

## 指令

- `/fetch [N|url]`：跑 `fetcher/fetch.py` 抓文章，接著自動執行 /process
- `/process`：對所有 `status: fetched` 的文章翻譯＋出題＋難度標記
- `/regen <slug>`：依目前 `exam_style` 重新出題（覆蓋 quiz.json，不動翻譯）
- `/grammar [N]`：依目前 `current_level` 產生 N 題文法題（預設 10，填空與改錯對半），附加進 `data/grammar.json`。文法題不綁文章，句子自己寫
- `/vocab [單字表名稱]`：拿單字表裡還沒出過題的字出單字題（句子挖空選字），附加進 `data/vocab.json`。不給名稱就掃全部單字表
- `/review-progress`：讀作答紀錄產質性報告，存 `data/reports/`

## 慣例與底線

- 中文輸出一律繁體中文
- `data/`（文章、成績、報告、單字表）與 `docs/superpowers/specs/` 不進 git
- process 產出的 JSON 必須通過 `tests/` 的 schema 驗證才能把文章標為 `ready`
- 文法題庫（`data/grammar.json`）一律走 `python -m server.grammar add` 附加寫入，不要直接改檔：id 配號、句子去重與整份驗證都在那裡，驗證不過就整批不寫
- 單字題庫（`data/vocab.json`）同理，走 `python -m server.vocab add`。兩份題庫都不綁文章，共用同一個 qid 空間，靠 id 前綴分流（文法題 `g`、單字題 `v`）
- 可調參數（升降級門檻、exam_style、抓取分類 categories、每題秒數、
  錯題畢業次數、/vocab 每批字數）集中在 `data/settings.json`，不要寫死在程式裡；
  讀寫一律走根目錄的 `settings.py`（fetcher 與 server 共用同一份預設值）
- server 是純本機工具，不對外開放、不呼叫外部 API

## 開發

```
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest
.venv/bin/python server/app.py
```
