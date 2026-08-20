---
name: review-progress
description: 讀作答紀錄產出質性學習分析報告。/review-progress 觸發。
---

1. 讀 `data/results.json`；空的就回報「還沒有作答紀錄」並停止。
2. 讀錯題對應的 quiz.json 題目內容，分析：
   - 弱點題型（哪類閱讀題、哪類克漏字常錯）
   - 常錯的字彙或句構模式（從錯題歸納，不只列單字）
   - 是否用提示過度依賴（used_hint 比例）
   - 限時測驗的超時情況與作答速度
   - 具體建議：接下來精讀方向、該複習的字、建議難度
3. 寫成繁體中文報告存 `data/reports/YYYY-MM-DD-review.md`（今天日期），
   結構：總覽、強弱項、錯誤模式、建議。
4. 回報存檔路徑與三行摘要。
