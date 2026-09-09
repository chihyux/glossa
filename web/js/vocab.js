// 單字題不綁文章：題目由 /vocab 依單字表出，存在 data/vocab.json。
// 句子挖空、選項是容易混淆的字，形狀與文法題一致，所以共用 runQuizSession
const VOCAB_COUNT = 10;

async function renderVocab(el) {
  const [{ questions, total }, { settings }] = await Promise.all([
    apiGet("/api/vocab"),
    apiGet("/api/articles"),
  ]);

  if (!questions.length) {
    el.innerHTML = `<div class="card"><h2>單字題</h2>
      <p class="muted">${
        total
          ? `題庫 ${total} 題都抽過了。匯入新單字後在 Claude Code 跑 /vocab
           產生新題目；答錯的題目在「錯題重練」還練得到。`
          : `題庫是空的。先在「單字表」頁把 Quizlet 清單匯入，
           再到 Claude Code 跑 /vocab 出題。`
      }</p></div>`;
    return;
  }

  const count = Math.min(VOCAB_COUNT, questions.length);
  el.innerHTML = `<div class="card"><h2>單字題</h2>
    <p>題庫 ${total} 題，沒抽過的還有 ${questions.length} 題，這輪出 ${count} 題。</p>
    <p><label><input type="checkbox" id="timed"> 限時模擬考</label></p>
    <p class="muted">句子挖空，四個選項是容易混淆的字。中文意思交卷後才出現。</p>
    <button class="btn" id="start">開始</button></div>`;

  el.querySelector("#start").addEventListener("click", () => {
    const round = shuffle(questions)
      .slice(0, count)
      .map((q) => prepQuestion(q, null, "vocab"));
    runQuizSession(el, round, {
      mode: "vocab",
      settings,
      timed: el.querySelector("#timed").checked,
      backHash: "#/vocab",
      attemptSlug: null,
    });
  });
}

window.renderVocab = renderVocab;
