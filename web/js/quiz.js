// 作答期間只給英文；withZh 只有檢討畫面會用
function articleHtml(content, withZh) {
  return content.paragraphs
    .map(
      (p) =>
        `<p>${p.sentences
          .map(
            (s) =>
              `<span class="pane-sent">${s.en}${
                withZh ? `<span class="pane-zh">${s.zh}</span>` : ""
              }</span>`,
          )
          .join(" ")}</p>`,
    )
    .join("");
}

// 作答時在原文上畫記。用 Custom Highlight API 上色而不是包 <mark>：包標籤會在
// 原文裡插進新節點，檢討畫面靠 .pane-sent 往上找出處的那段就會被打亂
const HIGHLIGHT_OK = typeof CSS !== "undefined" && !!CSS.highlights;

function bindPaneHighlight(pane, clearBtn) {
  const ranges = [];
  const paint = () => {
    const hl = new Highlight();
    ranges.forEach((r) => hl.add(r));
    CSS.highlights.set("note", hl);
  };

  // 畫記沒有對應的 DOM 節點，要靠 range 自己的矩形判斷點到了哪一筆
  const hitAt = (x, y) =>
    ranges.findIndex((r) =>
      [...r.getClientRects()].some(
        (b) => x >= b.left && x <= b.right && y >= b.top && y <= b.bottom,
      ),
    );

  pane.addEventListener("mouseup", (e) => {
    const sel = document.getSelection();
    const inside =
      sel &&
      sel.rangeCount &&
      pane.contains(sel.anchorNode) &&
      pane.contains(sel.focusNode);
    if (inside && sel.toString().trim()) {
      ranges.push(sel.getRangeAt(0).cloneRange());
      sel.removeAllRanges();
      paint();
      return;
    }
    // 沒選到字就是單純點一下，點在畫記上代表要取消那一筆
    const i = hitAt(e.clientX, e.clientY);
    if (i >= 0) {
      ranges.splice(i, 1);
      paint();
    }
  });

  clearBtn.addEventListener("click", () => {
    ranges.length = 0;
    paint();
  });
}

const SECONDS_KEY = {
  reading: "seconds_per_reading",
  cloze: "seconds_per_cloze",
  grammar: "seconds_per_grammar",
  vocab: "seconds_per_vocab",
};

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
    slug,
    qid: q.id,
    type,
    kind: q.kind || null, // 只有文法題有：檢討時要靠它決定要不要在句子裡劃線
    // 填空題的答案字原封不動在原文裡，作答時不能給原文看。舊資料的閱讀題
    // 可能還有填空題（現行規格已禁止），所以判準是題目本身而不是題型。
    fill: type === "cloze" || prompt.includes("___"),
    prompt,
    options: order.map((i) => q.options[i]),
    originalIndex: order, // 顯示位置 -> 原始索引
    hint_zh: q.hint_zh || null,
    explanation: q.explanation,
  };
}

async function renderQuiz(el, slug) {
  const [{ quiz, content }, { settings }] = await Promise.all([
    apiGet(`/api/articles/${slug}`),
    apiGet("/api/articles"),
  ]);

  el.innerHTML = `<div class="card"><h2>測驗設定</h2>
    <p>題型：<select id="qtype">
      <option value="reading">閱讀</option>
      <option value="cloze">克漏字</option></select>
    題數：<select id="qcount"><option>10</option><option>20</option></select></p>
    <p><label><input type="checkbox" id="timed"> 限時模擬考</label></p>
    <p class="muted">作答時閱讀題會同時顯示原文；克漏字不顯示原文，
      中譯與中文提示都要交卷後才出現。</p>
    <button class="btn" id="start">開始</button></div>`;

  el.querySelector("#start").addEventListener("click", () => {
    const qtype = el.querySelector("#qtype").value;
    const count = parseInt(el.querySelector("#qcount").value, 10);
    // 規格上閱讀題不含填空（填空一律歸克漏字）。舊資料若還有填空型閱讀題，
    // 這裡先濾掉，免得原文欄把答案送出去；跑過 /regen 後這個過濾不會攔到東西。
    const pool = quiz[qtype]
      .map((q) => prepQuestion(q, slug, qtype))
      .filter((q) => qtype === "cloze" || !q.fill);
    const questions = shuffle(pool).slice(0, count);
    runQuizSession(el, questions, {
      mode: qtype,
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
  const answers = new Map();
  const startedAt = Date.now();
  let overtime = false;

  const limitSec = opts.timed
    ? questions.reduce((s, q) => s + settings[SECONDS_KEY[q.type]], 0)
    : null;

  const qHtml = questions
    .map(
      (q, n) => `
    <div class="card">
      <b>${n + 1}. ${q.prompt}</b>
      ${q.options
        .map(
          (o, i) =>
            `<label class="option" data-q="${n}" data-i="${i}">${o}</label>`,
        )
        .join("")}
    </div>`,
    )
    .join("");

  // 閱讀題（理解題）可以對照原文；克漏字的答案字就在原文裡，一律不給
  const pane = opts.content && opts.mode === "reading";
  // 只有雙欄的閱讀題需要加寬，克漏字回到單欄寬度
  document.getElementById("app").classList.toggle("wide", pane);
  el.innerHTML = `<div id="timer-box" class="card" ${opts.timed ? "" : "hidden"}>
      剩餘 <span class="timer" id="timer"></span></div>
    <div class="quiz-layout${pane ? "" : " single"}">
      ${
        pane
          ? `<aside class="quiz-pane card">
        <div class="pane-head"><h4>原文</h4>
          ${HIGHLIGHT_OK ? `<button class="btn secondary" id="clear-hl">清除畫記</button>` : ""}</div>
        ${articleHtml(opts.content, false)}</aside>`
          : ""
      }
      <div>${qHtml}<button class="btn" id="submit">交卷</button></div>
    </div>`;

  if (pane && HIGHLIGHT_OK) {
    bindPaneHighlight(
      el.querySelector(".quiz-pane"),
      el.querySelector("#clear-hl"),
    );
  }

  el.querySelectorAll(".option").forEach((opt) =>
    opt.addEventListener("click", () => {
      const { q, i } = opt.dataset;
      answers.set(q, parseInt(i, 10));
      el.querySelectorAll(`.option[data-q="${q}"]`).forEach((o) =>
        o.classList.toggle("selected", o === opt),
      );
    }),
  );

  let tick = null;
  if (opts.timed) {
    const timerEl = el.querySelector("#timer");
    tick = setInterval(() => {
      const remain = limitSec - Math.floor((Date.now() - startedAt) / 1000);
      // 歸零不自動交卷：轉紅顯示超時，計時繼續
      if (remain < 0) {
        overtime = true;
        timerEl.classList.add("overtime");
      }
      // 剩不到兩成先變色，不然整段時間長得都一樣，很容易看過去就忘了
      timerEl.classList.toggle("warn", remain >= 0 && remain <= limitSec * 0.2);
      const shown = Math.abs(remain);
      timerEl.textContent = `${remain < 0 ? "超時 " : ""}${Math.floor(shown / 60)}:${String(shown % 60).padStart(2, "0")}`;
    }, 500);
  }

  el.querySelector("#submit").addEventListener("click", async () => {
    if (tick) clearInterval(tick);
    if (HIGHLIGHT_OK) CSS.highlights.delete("note");
    const payload = {
      slug: opts.attemptSlug || null,
      mode: opts.mode,
      timed: !!opts.timed,
      duration_sec: Math.floor((Date.now() - startedAt) / 1000),
      overtime,
      answers: questions.map((q, n) => {
        const pick = answers.get(String(n));
        return {
          slug: q.slug,
          qid: q.qid,
          choice: pick === undefined ? -1 : q.originalIndex[pick],
        };
      }),
    };
    const { attempt } = await apiPost("/api/attempts", payload);
    showResults(el, questions, attempt, opts);
  });
}

// 圈選來的字或片語要存進單字表，先擋掉不像詞條的選取（跨到中譯、整段、只選到
// 標點）。片語連著圈就好，上限六個詞，再長的通常是整句而不是詞條
function cleanSelection(text) {
  const term = (text || "")
    .replace(/\s+/g, " ")
    .trim()
    .replace(/^[^A-Za-z]+/, "")
    .replace(/[^A-Za-z]+$/, "");
  return /^[A-Za-z][A-Za-z'’-]*( [A-Za-z][A-Za-z'’-]*){0,5}$/.test(term)
    ? term
    : "";
}

// 錯題重練的題目字串夾了出處標籤的 HTML，當例句用要先去掉標籤
const plainText = (html) =>
  html
    .replace(/<[^>]*>/g, " ")
    .replace(/\s+/g, " ")
    .trim();

// 圈到的字要記出處：題目卡帶著自己的例句與 slug，原文面板則往上找句子
function contextOf(node, defaultSlug) {
  const start = node && (node.nodeType === 1 ? node : node.parentElement);
  // pane-sent 的第一個子節點是英文，中譯是後面另一個 span
  const sent = start && start.closest(".pane-sent");
  if (sent)
    return {
      example: sent.childNodes[0].textContent.trim(),
      slug: defaultSlug,
    };
  const card = start && start.closest("[data-example]");
  return {
    example: card ? card.dataset.example : "",
    slug: (card && card.dataset.slug) || defaultSlug,
  };
}

// 檢討畫面圈選生字：原文面板與題目卡都能圈，標注成 chip 後一次加進單字表。
// 自動產的 vocab 難免漏字，漏掉的字往往是看檢討時才發現
function bindWordMarking(root, defaultSlug) {
  const bar = root.querySelector(".mark-bar");
  const markBtn = root.querySelector("#mark-sel");
  const addBtn = root.querySelector("#add-marked");
  const chips = root.querySelector("#marked");
  const marked = new Map(); // 小寫的詞條 -> { word, example, slug }
  let pending = null;

  const paint = () => {
    chips.innerHTML = [...marked.values()]
      .map(
        (m) => `<span class="chip">${escapeHtml(m.word)}
        <button class="chip-x" data-key="${escapeAttr(m.word.toLowerCase())}"
          aria-label="移除 ${escapeAttr(m.word)}">×</button></span>`,
      )
      .join("");
    addBtn.disabled = marked.size === 0;
    addBtn.textContent = marked.size
      ? `加入單字表（${marked.size}）`
      : "加入單字表";
    chips.querySelectorAll(".chip-x").forEach((b) =>
      b.addEventListener("click", () => {
        marked.delete(b.dataset.key);
        paint();
      }),
    );
  };

  const readSelection = () => {
    const sel = document.getSelection();
    // 工具列自己的文字不算，其餘（原文面板、題目、選項、解釋）都可以圈
    const inside =
      sel &&
      sel.rangeCount &&
      root.contains(sel.anchorNode) &&
      root.contains(sel.focusNode) &&
      !bar.contains(sel.anchorNode);
    const word = inside ? cleanSelection(sel.toString()) : "";
    pending = word ? { word, ...contextOf(sel.anchorNode, defaultSlug) } : null;
    markBtn.disabled = !pending;
    // 長片語不完整顯示：工具列是黏在上緣的，按鈕變寬會把它擠成兩行、頁面跳動
    markBtn.textContent = pending
      ? `標注「${pending.word.length > 16 ? `${pending.word.slice(0, 16)}…` : pending.word}」`
      : "標注";
  };

  root.addEventListener("mouseup", readSelection);
  root.addEventListener("keyup", readSelection);

  markBtn.addEventListener("click", () => {
    if (!pending) return;
    marked.set(pending.word.toLowerCase(), pending);
    document.getSelection().removeAllRanges();
    readSelection();
    paint();
  });

  addBtn.addEventListener("click", async () => {
    const items = [];
    for (const m of marked.values()) {
      // vocab 有這個詞條就帶詞性、中文與例句，沒有就留空讓加入面板補中文
      items.push(await vocabItemFor(m.slug, m.word, { example: m.example }));
    }
    addToWordlist(items);
  });

  paint();
}

// 改錯題的四個選項是句中片段，題庫驗證保證每段在句中恰好出現一次。檢討時把正解
// 那段直接劃在句子裡，不然還要自己在句子裡找它在哪。錯題重練的題目字串後面夾了
// 出處標籤，只取代第一個出現處就不會劃到標籤上
function underlineAnswer(prompt, kind, segment) {
  if (kind !== "error" || !segment) return prompt;
  return prompt.replace(segment, () => `<u class="answer-seg">${segment}</u>`);
}

function showResults(el, questions, attempt, opts) {
  document.getElementById("app").classList.remove("wide");
  el.innerHTML = `
    <div class="card mark-bar">
      <div class="mark-tools">
        <span class="muted">不會的字或片語直接拉過去圈起來（片語連著圈），
          再按「標注」。題目、選項與原文都可以圈。</span>
        <button class="btn secondary" id="mark-sel" disabled>標注</button>
        <button class="btn" id="add-marked" disabled>加入單字表</button>
      </div>
      <div class="chips" id="marked"></div>
    </div>
    ${
      opts.content
        ? `<details class="card"><summary>原文與中譯（交卷後解鎖）</summary>
      <div class="pane-review">${articleHtml(opts.content, true)}</div></details>`
        : ""
    }
    <div class="card"><h2>得分 ${attempt.score} 分</h2>
    <div class="muted">耗時 ${attempt.duration_sec} 秒
      ${attempt.overtime ? "（超時）" : ""}</div></div>
    ${questions
      .map((q, n) => {
        const it = attempt.items[n]; // 後端逐題照送出的順序批改
        const cls = it.correct ? "result-ok" : "result-bad";
        // 正解在洗牌後的顯示位置，用來劃線與畫星星
        const answerText = q.options[q.originalIndex.indexOf(it.answer)];
        const starred = opts.favorites && opts.favorites.has(q.qid);
        // data-example／data-slug 是圈題目裡的字時要記的例句與出處
        return `<div class="card" data-example="${escapeAttr(plainText(q.prompt))}"
        data-slug="${escapeAttr(q.slug || "")}">
        ${
          // 收藏只做文法題：克漏字與閱讀題的錯題已經有錯題重練在管
          it.type === "grammar"
            ? `<button class="star" data-qid="${escapeAttr(q.qid)}"
          aria-pressed="${starred}" title="收藏這一題，之後可以只練收藏">
          ${starred ? "★" : "☆"}</button>`
            : ""
        }
        <b class="${cls}">${n + 1}. ${it.correct ? "✓" : "✗"}</b>
        ${underlineAnswer(q.prompt, q.kind, answerText)}
        <div>${q.options
          .map((o, i) => {
            const orig = q.originalIndex[i];
            let c = "option";
            if (orig === it.answer) c += " correct";
            else if (orig === it.choice) c += " wrong";
            return `<span class="${c}">${o}</span>`;
          })
          .join("")}</div>
        ${q.hint_zh ? `<div class="muted">中文提示：${q.hint_zh}</div>` : ""}
        <div class="muted">${q.explanation || ""}</div>
        ${q.slug ? `<a href="#/read/${q.slug}">回原文對照</a>` : ""}
        ${
          !it.correct && it.type === "cloze" && it.word
            ? `
          <button class="btn add-word" data-word="${escapeAttr(it.word)}"
            data-slug="${escapeAttr(q.slug)}" data-zh="${escapeAttr(q.hint_zh)}"
            data-sentence="${escapeAttr(q.prompt)}">加入單字表</button>`
            : ""
        }
      </div>`;
      })
      .join("")}
    <a class="btn" href="${opts.backHash || "#/"}">返回</a>`;

  el.querySelectorAll(".star").forEach((btn) =>
    btn.addEventListener("click", async () => {
      const on = btn.getAttribute("aria-pressed") !== "true";
      await apiPost("/api/favorites", { qid: btn.dataset.qid, on });
      btn.setAttribute("aria-pressed", String(on));
      btn.textContent = on ? "★" : "☆";
    }),
  );

  el.querySelectorAll(".add-word").forEach((btn) =>
    btn.addEventListener("click", async () => {
      const { word, slug, zh, sentence } = btn.dataset;
      // vocab 對不到就退回題目自帶的中文提示與句子
      const item = await vocabItemFor(slug, word, { zh, example: sentence });
      addToWordlist([item]);
    }),
  );

  bindWordMarking(el, opts.attemptSlug);
}

window.renderQuiz = renderQuiz;
window.runQuizSession = runQuizSession;
