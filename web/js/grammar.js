// 文法題不綁文章：題目來自 data/grammar.json 的題庫，所以沒有原文對照欄，
// 也沒有題數下拉（跟錯題重練一致，每次固定抽一輪）
const GRAMMAR_COUNT = 10;

async function renderGrammar(el) {
  // questions 只有沒抽過的題目，total 才是整份題庫
  const [{ questions, total }, { settings }] = await Promise.all([
    apiGet("/api/grammar"),
    apiGet("/api/articles"),
  ]);

  if (!questions.length) {
    el.innerHTML = `<div class="card"><h2>文法題</h2>
      <p class="muted">${
        total
          ? `題庫 ${total} 題都抽過了。在 Claude Code 跑 /grammar 產生新題目；
           答錯的題目在「錯題重練」還練得到。`
          : "題庫是空的。在 Claude Code 跑 /grammar 產生題目。"
      }</p></div>`;
    return;
  }

  const count = Math.min(GRAMMAR_COUNT, questions.length);
  el.innerHTML = `<div class="card"><h2>文法題</h2>
    <p>題庫 ${total} 題，沒抽過的還有 ${questions.length} 題，這輪出 ${count} 題。</p>
    <p><label><input type="checkbox" id="timed"> 限時模擬考</label></p>
    <p class="muted">題目不出自文章，所以不顯示原文。改錯題要從四個選項裡選出
      句中寫錯的片段。</p>
    <button class="btn" id="start">開始</button></div>`;

  el.querySelector("#start").addEventListener("click", () => {
    const round = shuffle(questions)
      .slice(0, count)
      .map((q) => prepQuestion(q, null, "grammar"));
    runQuizSession(el, round, {
      mode: "grammar",
      settings,
      timed: el.querySelector("#timed").checked,
      backHash: "#/grammar",
      attemptSlug: null,
    });
  });
}

window.renderGrammar = renderGrammar;
