---
name: process-article
description: 對 status fetched 的文章產生逐句翻譯、生字、40 題測驗與 CEFR 分級。/process 觸發。
---

對 `data/articles/*/article.md` 中每篇 `status: fetched` 的文章，依序執行：

## 1. 讀文章
讀 article.md 的 frontmatter 與正文，並讀 `data/settings.json` 的 `exam_style`。

## 2. content.json（逐句中英對照）
- 依原文段落切段，段內切句（縮寫如 U.S. 不可誤切）。
- 每句翻成自然通順的繁體中文（不逐字直譯）。
- 格式：`{"paragraphs": [{"sentences": [{"en": "...", "zh": "..."}]}]}`
- en 串起來必須完整涵蓋原文內容，不得漏句。

## 3. vocab.json（15 至 25 個生字片語）
挑研究所程度該掌握、常見度較低的字。格式：
`[{"word": "...", "pos": "n.", "zh": "...", "example": "<原文中含該字的句子>"}]`

## 4. quiz.json（閱讀 20 題＋克漏字 20 題，皆 4 選 1）
頂層 `{"exam_style": "<目前設定>", "reading": [...], "cloze": [...]}`。

閱讀題（id r1 到 r20）：只出理解題，涵蓋主旨、細節、推論、字義猜測。
**題目不可含 `___` 填空**，文法與字彙辨析一律放到克漏字。原因是閱讀題作答時
畫面會同時顯示原文，填空題的答案字就在原文裡，等於送分。
- exam_style=entrance：台灣研究所入學考風格，字彙與句意辨析的比重高，
  但仍以理解題形式出題（問句而非填空）。
- exam_style=toefl：托福學術閱讀風格，推論與段落結構比重高。

克漏字題（id c1 到 c20）：從原文句子挖關鍵字（優先挖 vocab 裡的字），
`sentence` 用 `___` 標挖空處；options 四個選項含正解與三個同詞性、
形近或義近的誘答；`hint_zh` 為正解的中文意思。

每題必填：options 恰 4 個、answer 為正解索引(0-3)、explanation 繁中解釋、
paragraph 出處段落索引(從 0 起)、difficulty 取 easy/medium/hard（三種都要有）。

## 5. 驗證（不通過不得標 ready）
執行 `.venv/bin/python -m server.schemas <slug>`。有錯就修正 JSON 後重跑，
直到 exit 0。

## 6. 難度分級與收尾
綜合 frontmatter 的 metrics 與自己對詞彙深度、句構複雜度的判斷，
在 frontmatter 加 `cefr:`（B1/B2/C1/C2），並把 `status:` 改為 `ready`。

全部處理完，逐篇回報：標題、CEFR、驗證結果。
