function shuffle(arr) {
  const a = [...arr];
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

// 洗選項並記住正解新位置，交卷時把使用者選的「原始索引」送後端
function prepQuestion(q, slug, type) {
  const order = shuffle(q.options.map((_, i) => i));
  return {
    slug, qid: q.id, type,
    prompt: type === "reading" ? q.question : q.sentence,
    options: order.map(i => q.options[i]),
    originalIndex: order,           // 顯示位置 -> 原始索引
    hint_zh: q.hint_zh || null,
    explanation: q.explanation,
  };
}

async function renderQuiz(el, slug) {
  const [{ quiz }, { settings }] = await Promise.all([
    apiGet(`/api/articles/${slug}`), apiGet("/api/articles")]);

  el.innerHTML = `<div class="card"><h2>測驗設定</h2>
    <p>題型：<select id="qtype">
      <option value="mixed">混合</option>
      <option value="reading">閱讀</option>
      <option value="cloze">克漏字</option></select>
    題數：<select id="qcount"><option>10</option><option>20</option>
      <option>40</option></select></p>
    <p><label><input type="checkbox" id="show-hints" checked> 預設顯示中文提示</label>
    <label><input type="checkbox" id="timed"> 限時模擬考</label></p>
    <button class="btn" id="start">開始</button></div>`;

  el.querySelector("#start").addEventListener("click", () => {
    const qtype = el.querySelector("#qtype").value;
    const count = parseInt(el.querySelector("#qcount").value, 10);
    const pool = [];
    if (qtype !== "cloze") pool.push(...quiz.reading.map(q => prepQuestion(q, slug, "reading")));
    if (qtype !== "reading") pool.push(...quiz.cloze.map(q => prepQuestion(q, slug, "cloze")));
    const questions = shuffle(pool).slice(0, count);
    runQuizSession(el, questions, {
      mode: qtype === "mixed" ? "mixed" : qtype,
      settings,
      showHints: el.querySelector("#show-hints").checked,
      timed: el.querySelector("#timed").checked,
      backHash: `#/read/${slug}`,
      attemptSlug: slug,
    });
  });
}

function runQuizSession(el, questions, opts) {
  const { settings } = opts;
  const answers = new Map();   // qid -> 顯示位置索引
  const hintsUsed = new Set();
  const startedAt = Date.now();
  let overtime = false;

  const limitSec = opts.timed ? questions.reduce((s, q) =>
    s + (q.type === "reading" ? settings.seconds_per_reading
                              : settings.seconds_per_cloze), 0) : null;

  const qHtml = questions.map((q, n) => `
    <div class="card" data-qid="${q.qid}">
      <b>${n + 1}. ${q.prompt}</b>
      ${q.hint_zh ? (opts.showHints
        ? `<div class="muted">提示：${q.hint_zh}</div>`
        : `<div><button class="btn secondary hint-btn" data-qid="${q.qid}">顯示提示</button>
           <span class="muted hint-text" hidden>提示：${q.hint_zh}</span></div>`) : ""}
      ${q.options.map((o, i) =>
        `<label class="option" data-q="${q.qid}" data-i="${i}">${o}</label>`).join("")}
    </div>`).join("");

  el.innerHTML = `<div id="timer-box" class="card" ${opts.timed ? "" : "hidden"}>
      剩餘 <span class="timer" id="timer"></span></div>
    ${qHtml}<button class="btn" id="submit">交卷</button>`;

  el.querySelectorAll(".option").forEach(opt => opt.addEventListener("click", () => {
    const { q, i } = opt.dataset;
    answers.set(q, parseInt(i, 10));
    el.querySelectorAll(`.option[data-q="${q}"]`)
      .forEach(o => o.classList.toggle("selected", o === opt));
  }));

  el.querySelectorAll(".hint-btn").forEach(btn => btn.addEventListener("click", () => {
    hintsUsed.add(btn.dataset.qid);
    btn.nextElementSibling.hidden = false;
    btn.remove();
  }));

  let tick = null;
  if (opts.timed) {
    const timerEl = el.querySelector("#timer");
    tick = setInterval(() => {
      const remain = limitSec - Math.floor((Date.now() - startedAt) / 1000);
      // 歸零不自動交卷：轉紅顯示超時，計時繼續
      if (remain < 0) { overtime = true; timerEl.classList.add("overtime"); }
      const shown = Math.abs(remain);
      timerEl.textContent = `${remain < 0 ? "超時 " : ""}${Math.floor(shown / 60)}:${String(shown % 60).padStart(2, "0")}`;
    }, 500);
  }

  el.querySelector("#submit").addEventListener("click", async () => {
    if (tick) clearInterval(tick);
    const payload = {
      slug: opts.attemptSlug || null, mode: opts.mode, timed: !!opts.timed,
      duration_sec: Math.floor((Date.now() - startedAt) / 1000), overtime,
      answers: questions.map(q => ({
        slug: q.slug, qid: q.qid,
        choice: answers.has(q.qid) ? q.originalIndex[answers.get(q.qid)] : -1,
        used_hint: hintsUsed.has(q.qid),
      })),
    };
    const { attempt } = await apiPost("/api/attempts", payload);
    showResults(el, questions, attempt, opts);
  });
}

function showResults(el, questions, attempt, opts) {
  const byQid = new Map(attempt.items.map(it => [it.qid, it]));
  el.innerHTML = `<div class="card"><h2>得分 ${attempt.score} 分</h2>
    <div class="muted">耗時 ${attempt.duration_sec} 秒
      ${attempt.overtime ? "（超時）" : ""}</div></div>
    ${questions.map((q, n) => {
      const it = byQid.get(q.qid);
      const cls = it.correct ? "result-ok" : "result-bad";
      return `<div class="card">
        <b class="${cls}">${n + 1}. ${it.correct ? "✓" : "✗"}</b> ${q.prompt}
        <div>${q.options.map((o, i) => {
          const orig = q.originalIndex[i];
          let c = "option";
          if (orig === it.answer) c += " correct";
          else if (orig === it.choice) c += " wrong";
          return `<span class="${c}">${o}</span>`;
        }).join("")}</div>
        <div class="muted">${q.explanation || ""}</div>
        ${q.slug ? `<a href="#/read/${q.slug}">回原文對照</a>` : ""}
        ${(!it.correct && it.type === "cloze" && it.word) ? `
          <button class="btn secondary add-word" data-word="${escapeAttr(it.word)}"
            data-slug="${escapeAttr(q.slug)}" data-zh="${escapeAttr(q.hint_zh)}"
            data-sentence="${escapeAttr(q.prompt)}">加入單字表</button>` : ""}
      </div>`;
    }).join("")}
    <a class="btn" href="${opts.backHash || "#/"}">返回</a>`;

  el.querySelectorAll(".add-word").forEach(btn =>
    btn.addEventListener("click", async () => {
      const { word, slug, zh, sentence } = btn.dataset;
      // vocab 對不到就退回題目自帶的中文提示與句子
      const item = await vocabItemFor(slug, word, { zh, example: sentence });
      addToWordlist([item]);
    }));
}

window.renderQuiz = renderQuiz;
window.runQuizSession = runQuizSession;
