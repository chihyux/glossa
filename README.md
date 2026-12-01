# glossa

個人英語學習工具：抓取 CNN 新聞作為閱讀教材，產生逐句中英對照、生字註解與
測驗題（閱讀理解＋克漏字），並記錄成績、分析程度、建議調整難度。
抓哪些分類（科技、科學、健康等）可自行設定。

## 功能

- 抓取 CNN 文章存成 Markdown（僅存於本機，不進版控）
- 抓取分類可設定：tech、science、health、business、climate、world、politics、
  style、travel、sport、entertainment，設多類時輪流各抓幾篇；文章會記下自己的
  分類，列表可依分類篩選
- 逐句中英對照（繁體中文）＋生字片語註解
- 每篇 40 題：閱讀理解 20 題＋克漏字選擇 20 題，可重複測驗隨機抽題
- 文法題庫：不綁文章的單句填空與句子改錯，依目前等級累積，每題標記文法點，
  學習分析會列出各文法點的正確率；改錯題檢討時會把正解那段劃在句子裡，
  想再練的題目可以按星星收藏，之後只練收藏
- 單字題庫：拿單字表的字出克漏字選擇題，選項是容易混淆的字（拼字近、詞意近、
  詞性易誤用）
- 限時模擬考、錯題重練、成績歷史與升降級建議（CEFR B1 到 C2）
- 出題風格可切換：台灣研究所入學考（entrance）／托福學術閱讀（toefl）
- 單字表：閱讀頁生字、測驗錯的字、常錯字清單都能收進多份命名單字表，
  與 Quizlet 雙向：匯出成 Quizlet 匯入格式（Tab 分隔、換行分卡），
  也能把 Quizlet 匯出的清單貼回來

## 使用方式

翻譯與出題由 [Claude Code](https://claude.com/claude-code) 在本機執行：

```
/fetch [N|url]      抓最新 N 篇（預設 5）或指定文章，接著自動翻譯出題
/process            處理已抓取但尚未翻譯出題的文章
/regen <slug>       依目前 exam_style 重新出題
/grammar [N]        依目前等級產生 N 題文法題（預設 10）併進題庫
/vocab [單字表名稱]  拿單字表還沒出過題的字出單字題併進題庫
/review-progress    產生質性學習分析報告
```

練習介面：

```
python server/app.py    # 開瀏覽器使用（純本機，不對外）
```

可調參數都在 `data/settings.json`，程式不必改。要換抓取分類就改 `categories`：

```json
{ "categories": ["tech", "science"] }
```

分類名稱以外的值會在抓取時直接報錯並列出可用分類。

單字表在瀏覽器的「單字表」頁管理，匯出的文字可直接貼進 Quizlet 的 Import
（分隔選 Tab 與 New line），或下載 `.txt`。反方向也在同一頁：把 Quizlet
Export 出來的文字貼進「從 Quizlet 匯入」，確認預覽切出來的欄位再寫進單字表，
之後跑 `/vocab` 就能拿這些字練單字題。

要固定帶著走的單字表放在 `wordlists/<名稱>.txt`（Quizlet 匯出格式，與上面的
匯入同一套解析），會進版控並以唯讀的內建單字表出現在同一頁。

內建單字表每行一張卡：`單字<Tab>[詞性] 中文｜例：英文例句`。例句的規則：

- 一句話，裡面要出現這個字（變化形也可以）
- 例句的意思要是中文列出的其中一個，詞性要在方括號裡
- 事實要正確，也不要跟別張卡的例句只差一個字
- 不要依賴前後文（「三年後」「那場爭論」這類指涉）

格式、一句話、含該字、跨檔不重複由 `tests/test_builtin_wordlists.py` 檢查；
意思、事實、例句只差一個字這三件事測不出來，改檔時自己核對。

## 免責聲明（Disclaimer）

- 本專案為**個人語言學習用途**的工具，與 CNN 及 Warner Bros. Discovery
  **無任何關聯**，非官方產品。
- 本 repo **不包含、也不散布**任何 CNN 文章內容。抓取的文章、翻譯與衍生題目
  一律只存在使用者本機（`data/` 已由 `.gitignore` 排除於版控之外）。
- 文章內容之著作權屬原權利人所有。使用者應自行遵守 CNN 使用條款
  （Terms of Use）與所在地著作權法，抓取內容僅限個人學習使用，
  不得公開轉載或再散布。
- 本軟體按「現狀」（AS IS）提供，不附任何明示或默示之擔保；
  使用本工具所生之任何後果由使用者自行承擔。

This is a personal language-learning tool, not affiliated with CNN.
It does not contain or redistribute any CNN content; fetched articles stay on
the user's machine only. Users are responsible for complying with CNN's Terms
of Use and applicable copyright law. Provided "AS IS", without warranty of any
kind.
