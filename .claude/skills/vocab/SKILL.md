---
name: vocab
description: 依單字表產生單字題（句子挖空選字）併進題庫。用法 /vocab [單字表名稱]，不給名稱就掃全部。
---

拿單字表裡還沒出過題的字出單字題，附加進 `data/vocab.json`。
句子自己寫，題目不綁任何文章。

## 1. 取得要出題的字

執行 `.venv/bin/python -m server.wordlists [名稱]`。給了名稱只看那一份，沒給就看全部
（repo `wordlists/` 的內建表加上 `data/wordlists.json` 自己收的表）。
名稱找不到或同時對到兩份表時，指令會印出原因並結束，照實回報給使用者，不要自己挑一份。

它已經扣掉題庫（`data/vocab.json`）出過的字（不看大小寫，跨表重複的字只算一次），
印出 `{"remaining": 還剩幾個字, "items": [...]}`，`items` 是這一批要出題的字
（`word`、`pos`、`zh`、`example`），一批幾個由 `data/settings.json` 的 `vocab_batch_size` 決定。
`example` 是單字表附的例句，可能是空字串。

一個字出一題，只出這一批。`items` 是空的就直接回報沒有新字，不要為了湊題數把出過的字再出一次。

## 2. 出題

每題欄位：`word`（照抄單字表的 `word`）、`sentence`、`options`（恰 4 個）、
`answer`（正解索引 0 到 3）、`hint_zh`（中文意思，單字表有就用它的 `zh`）、
`explanation`（繁體中文）、`difficulty`（easy/medium/hard，三種都要有）。
不要自己填 `id` 與 `created_at`，那是寫入時配的。

`sentence`：一句自己寫的完整句子，用 `___` 標挖空處。上下文要足以判斷該填哪個字，
不能四個選項填進去都通。**句子裡不可以出現這個字的任何形式**（原形、變化形、
複合詞都不行），出現就等於把答案送出去；寫入時會擋掉原形，變化形擋不到，要自己注意。

`example` 有內容時，用它判斷這張卡要考的是哪個意思與詞性（一個字有多個中文意思時，
照例句那個意思出題）。**不要照抄或只改幾個字沿用例句**：例句裡就有這個字，
而且 shone、sank 這類不規則變化形寫入時擋不到。

`options`：正解就是 `word` 本身，另外三個是**容易混淆的真字**，不要亂造。
誘答從這三種挑，同一批題目三種都要出現：

- 拼字相近：`spur` / `spare` / `spurn` / `sprout`
- 詞意相近但用法不同：`affect` / `influence` / `impact` / `effect`
- 詞性容易誤用：`succeed` / `success` / `successful` / `succession`

誘答不必來自單字表：同一份表裡的字未必混淆，硬湊會出爛誘答。

`explanation`：寫為什麼是這個字，以及三個誘答分別錯在哪（拼錯、意思不合、詞性不對）。

## 3. 寫入

把新題目（不含 `id`、`created_at`）寫成一個 JSON 陣列存到 `data/vocab-new.json`，
然後執行 `.venv/bin/python -m server.vocab add data/vocab-new.json`。

這支指令會配 id、跳過已經出過題的字、驗證整份題庫，全部通過才寫檔，
所以驗證失敗時題庫不會被寫壞：修好 `data/vocab-new.json` 再跑一次就好。
（暫存檔不用刪，下次執行會覆蓋。）

驗證除了 schema 還會擋兩件事：正解選項必須就是那一題的字、句子裡不能出現那個字。

要單獨重驗題庫：`.venv/bin/python -m server.schemas --vocab`。

## 4. 回報

這次出了哪些字、幾題（`vocab add` 若有略過的也一併說明）、題庫累積幾題，以及單字表還剩幾個字沒出過題（`remaining` 扣掉這次實際寫進題庫的題數）。
