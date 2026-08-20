// 作答期間只給英文；withZh 只有檢討畫面會用
function articleHtml(content, withZh) {
  return content.paragraphs.map(p => `<p>${p.sentences.map(s =>
    `<span class="pane-sent">${s.en}${withZh
      ? `<span class="pane-zh">${s.zh}</span>` : ""}</span>`).join(" ")}</p>`).join("");
}

const FILL_NOTICE = `<p class="muted">填空題不提供原文：答案字原封不動在原文裡，
  對照著看就沒有測驗意義了。交卷後這一欄會解鎖，並附上中譯。</p>`;

// 捲到哪一題就決定原文欄給不給看。用捲動位置直接算，不用 IntersectionObserver：
// 它的 callback 只會給「狀態改變」的項目，當成「目前可見的全部」用會漏。
function watchPane(el, content) {
  const title = el.querySelector("#pane-title");
  const body = el.querySelector("#pane-body");
  const article = articleHtml(content, false);
  const cards = [...el.querySelectorAll(".card[data-qid]")];
  let locked = null;

  const setPane = (isFill) => {
    if (isFill === locked) return;
    locked = isFill;
    title.textContent = isFill ? "原文（填空題作答中鎖定）" : "原文";
    body.innerHTML = isFill ? FILL_NOTICE : article;
  };

  const update = () => {
    // 越過視窗上方 30% 那條線的最後一題，就是目前在作答的題目
    const line = window.innerHeight * 0.3;
    let current = cards[0];
    for (const card of cards) {
      if (card.getBoundingClientRect().top <= line) current = card;
    }
    setPane(current.dataset.fill === "1");
  };

  // 不用 requestAnimationFrame 節流：背景分頁不會執行 rAF，這欄就永遠不更新。
  // 幾十個 getBoundingClientRect 直接算就好。
  const onScroll = () => {
    if (!document.body.contains(cards[0])) {   // 換頁後就不必再算
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
      return;
    }
    update();
  };
  window.addEventListener("scroll", onScroll, { passive: true });
  window.addEventListener("resize", onScroll);
  update();
}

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
  const prompt = type === "reading" ? q.question : q.sentence;
  return {
    slug, qid: q.id, type,
    // 填空題的答案字原封不動在原文裡，作答時不能給原文看。
    // 閱讀題也有填空型的文法題，所以判準是題目本身而不是題型。
    fill: type === "cloze" || prompt.includes("___"),
    prompt,
    options: order.map(i => q.options[i]),
    originalIndex: order,           // 顯示位置 -> 原始索引
    hint_zh: q.hint_zh || null,
    explanation: q.explanation,
  };
}

async function renderQuiz(el, slug) {
  const [{ quiz, content }, { settings }] = await Promise.all([
    apiGet(`/api/articles/${slug}`), apiGet("/api/articles")]);

  el.innerHTML = `<div class="card"><h2>測驗設定</h2>
    <p>題型：<select id="qtype">
      <option value="mixed">混合</option>
      <option value="reading">閱讀</option>
      <option value="cloze">克漏字</option></select>
    題數：<select id="qcount"><option>10</option><option>20</option>
      <option>40</option></select></p>
    <p><label><input type="checkbox" id="timed"> 限時模擬考</label></p>
    <p class="muted">作答時閱讀題會同時顯示原文；克漏字不顯示原文，
      中譯與中文提示都要交卷後才出現。</p>
    <button class="btn" id="start">開始</button></div>`;

  el.querySelector("#start").addEventListener("click", () => {
    const qtype = el.querySelector("#qtype").value;
    const count = parseInt(el.querySelector("#qcount").value, 10);
    const reading = shuffle(quiz.reading.map(q => prepQuestion(q, slug, "reading")));
    const cloze = shuffle(quiz.cloze.map(q => prepQuestion(q, slug, "cloze")));
    let picked;
    if (qtype === "reading") picked = reading.slice(0, count);
    else if (qtype === "cloze") picked = cloze.slice(0, count);
    else {
      const half = Math.ceil(count / 2);
      const readingPart = reading.slice(0, Math.min(half, reading.length));
      picked = [...readingPart, ...cloze.slice(0, count - readingPart.length)];
    }
    // 給原文看的題目排前面，原文欄只在中間切換一次，不會邊捲邊閃
    const questions = [...picked.filter(q => !q.fill), ...picked.filter(q => q.fill)];
    runQuizSession(el, questions, {
      mode: qtype === "mixed" ? "mixed" : qtype,
      settings,
      timed: el.querySelector("#timed").checked,
      backHash: `#/read/${slug}`,
      attemptSlug: slug,
      content,
    });
  });
}

function runQuizSession(el, questions, opts) {
  const { settings } = opts;
  const answers = new Map();   // qid -> 顯示位置索引
  const startedAt = Date.now();
  let overtime = false;

  const limitSec = opts.timed ? questions.reduce((s, q) =>
    s + (q.type === "reading" ? settings.seconds_per_reading
                              : settings.seconds_per_cloze), 0) : null;

  const qHtml = questions.map((q, n) => `
    <div class="card" data-qid="${q.qid}" data-fill="${q.fill ? "1" : "0"}">
      <b>${n + 1}. ${q.prompt}</b>
      ${q.options.map((o, i) =>
        `<label class="option" data-q="${q.qid}" data-i="${i}">${o}</label>`).join("")}
    </div>`).join("");

  const pane = opts.content && questions.some(q => !q.fill);
  if (pane) document.getElementById("app").classList.add("wide");
  el.innerHTML = `<div id="timer-box" class="card" ${opts.timed ? "" : "hidden"}>
      剩餘 <span class="timer" id="timer"></span></div>
    <div class="quiz-layout${pane ? "" : " single"}">
      ${pane ? `<aside class="quiz-pane card"><h4 id="pane-title">原文</h4>
        <div id="pane-body">${articleHtml(opts.content, false)}</div></aside>` : ""}
      <div>${qHtml}<button class="btn" id="submit">交卷</button></div>
    </div>`;

  if (pane) watchPane(el, opts.content);

  el.querySelectorAll(".option").forEach(opt => opt.addEventListener("click", () => {
    const { q, i } = opt.dataset;
    answers.set(q, parseInt(i, 10));
    el.querySelectorAll(`.option[data-q="${q}"]`)
      .forEach(o => o.classList.toggle("selected", o === opt));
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
      })),
    };
    const { attempt } = await apiPost("/api/attempts", payload);
    showResults(el, questions, attempt, opts);
  });
}

function showResults(el, questions, attempt, opts) {
  const byQid = new Map(attempt.items.map(it => [it.qid, it]));
  document.getElementById("app").classList.remove("wide");
  el.innerHTML = `${opts.content ? `<details class="card"><summary>原文與中譯（交卷後解鎖）</summary>
      <div class="pane-review">${articleHtml(opts.content, true)}</div></details>` : ""}
    <div class="card"><h2>得分 ${attempt.score} 分</h2>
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
        ${q.hint_zh ? `<div class="muted">中文提示：${q.hint_zh}</div>` : ""}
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
