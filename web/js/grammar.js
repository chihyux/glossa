// 文法題不綁文章：題目來自 data/grammar.json 的題庫，所以沒有原文對照欄，
// 也沒有題數下拉（跟錯題重練一致，每次固定抽一輪）
const GRAMMAR_COUNT = 10;

async function renderGrammar(el) {
  const [{ questions }, { settings }] = await Promise.all([
    apiGet("/api/grammar"),
    apiGet("/api/articles"),
  ]);

  if (!questions.length) {
    el.innerHTML = `<div class="card"><h2>文法題</h2>
      <p class="muted">題庫是空的。在 Claude Code 跑 /grammar 產生題目。</p></div>`;
    return;
  }

  el.innerHTML = `<div class="card"><h2>文法題</h2>
    <p>題庫累積 ${questions.length} 題，每次隨機抽 ${GRAMMAR_COUNT} 題。</p>
    <p><label><input type="checkbox" id="timed"> 限時模擬考</label></p>
    <p class="muted">題目不出自文章，所以不顯示原文。改錯題要從四個選項裡選出
      句中寫錯的片段。</p>
    <button class="btn" id="start">開始</button></div>`;

  el.querySelector("#start").addEventListener("click", () => {
    const pool = questions.map((q) => prepQuestion(q, null, "grammar"));
    runQuizSession(el, shuffle(pool).slice(0, GRAMMAR_COUNT), {
      mode: "grammar",
      settings,
      timed: el.querySelector("#timed").checked,
      backHash: "#/grammar",
      attemptSlug: null,
    });
  });
}

window.renderGrammar = renderGrammar;
