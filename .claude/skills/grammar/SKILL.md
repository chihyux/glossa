---
name: grammar
description: 產生不綁文章的文法題（單句填空＋句子改錯）併進題庫。用法 /grammar [N]，預設 10 題。
---

依 `data/settings.json` 的 `current_level` 出文法題，附加進 `data/grammar.json`。
題目不綁任何文章，句子自己寫。

## 1. 讀設定與現有題庫

- `data/settings.json` 的 `current_level`（B1/B2/C1/C2）
- `data/grammar.json`（不存在就當空題庫）：記下該等級已出過哪些 `(point, kind)`，
  以及每個 `point` 已經用過哪些句子

## 2. 挑文法點

N 題（預設 10）對半分：填空與改錯各 `N // 2` 題，N 為奇數時填空多一題。
優先挑下方清單裡該等級還沒出過的 `point`。清單全出過了就從出過的挑，但句子要跟
該 `point` 既有的句子明顯不同（換情境、換句型），不要只改幾個字。

## 3. 出題

每題共同欄位：`level`（就是 `current_level`）、`kind`、`point`（用清單裡的原字）、
`sentence`、`options`（恰 4 個）、`answer`（正解索引 0 到 3）、`explanation`
（繁體中文，說明為什麼）、`difficulty`（easy/medium/hard，三種都要有）。
不要自己填 `id` 與 `created_at`，那是寫入時配的。

`kind: "fill"`：`sentence` 用 `___` 標挖空處，四個選項是同一個文法點的不同形式，
例如考分詞構句就給 `Having finished` / `Have finished` / `Finished having` /
`To have finish`。三個誘答要是真的會犯的錯，不要放明顯不成句的亂寫。

`kind: "error"`：`sentence` 是一句含**一個**文法錯誤的完整句子，不加任何標記；
四個選項是句中四個片段的原字串，`answer` 指向寫錯的那個。
**四個片段必須各自在句中只出現一次**，出現兩次題目就有歧義，寫入時會被擋下來。
`explanation` 要寫錯在哪與正確寫法。

## 4. 寫入

把新題目（不含 `id`、`created_at`）寫成一個 JSON 陣列存到 `data/grammar-new.json`，
然後執行 `.venv/bin/python -m server.grammar add data/grammar-new.json`。

這支指令會配 id、去掉跟題庫重複的句子、驗證整份題庫，全部通過才寫檔，
所以驗證失敗時題庫不會被寫壞：修好 `data/grammar-new.json` 再跑一次就好。
（暫存檔不用刪，下次執行會覆蓋。）

要單獨重驗題庫：`.venv/bin/python -m server.schemas --grammar`。

## 5. 回報

這次出了哪些文法點、填空與改錯各幾題、題庫累積幾題。

## 文法點清單

這份清單是依 CEFR 各級常見的教學重點整理的，不是官方 CEFR 文法大綱；
要調整就直接改這裡，程式沒有第二份清單。

**B1**：現在完成式、過去完成式、被動語態、關係代名詞、動名詞與不定詞、
比較級與最高級、間接問句、附屬連接詞、現在假設語氣、時態一致

**B2**：分詞構句、過去假設語氣、關係副詞、名詞子句、使役動詞、感官動詞、
完成進行式、倒裝句、連接副詞、不定詞完成式

**C1**：分詞構句省略、假設語氣倒裝、複合關係代名詞、讓步子句、虛主詞結構、
強調句型、混合條件句、平行結構、同位語、獨立主格

**C2**：名詞化結構、省略與替代、後位修飾、讓步倒裝、假設語氣省略、
複雜名詞子句、主謂一致例外、雙重否定、分裂句、慣用虛擬語氣
