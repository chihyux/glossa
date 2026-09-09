async function renderRetry(el) {
  // 重練混了文法題，星星要顯示正確狀態就得知道哪些題目已經收藏
  const [{ questions }, { settings }, { favorites }] = await Promise.all([
    apiGet("/api/wrong-questions"),
    apiGet("/api/articles"),
    apiGet("/api/grammar"),
  ]);
  if (!questions.length) {
    el.innerHTML = `<div class="card">錯題庫是空的，太強了。</div>`;
    return;
  }
  el.innerHTML = `<div class="card"><h2>錯題重練</h2>
    <p>目前累積 ${questions.length} 題未畢業錯題（答對 ${settings.graduate_correct_count} 次即畢業）。</p>
    <p class="muted">只收克漏字、文法題與單字題。閱讀題要對著原文作答，
      回文章頁重測。</p>
    <button class="btn" id="start">開始重練</button></div>`;
  el.querySelector("#start").addEventListener("click", () => {
    const prepped = questions.map((q) => ({
      slug: q.slug,
      qid: q.id,
      type: q.type,
      kind: q.kind || null,
      prompt: `${q.sentence}
               <span class="muted">（${q.article_title}）</span>`,
      options: q.options,
      originalIndex: q.options.map((_, i) => i),
      hint_zh: q.hint_zh || null,
      explanation: q.explanation,
    }));
    runQuizSession(el, prepped, {
      mode: "wrong-retry",
      settings,
      showHints: false,
      timed: false,
      backHash: "#/retry",
      attemptSlug: null,
      favorites: new Set(favorites.map((q) => q.id)),
    });
  });
}

// 共用 tooltip：長條與折線都用同一個，位置跟著滑鼠
function tooltip() {
  let tip = document.getElementById("chart-tip");
  if (!tip) {
    tip = document.createElement("div");
    tip.id = "chart-tip";
    tip.className = "chart-tip";
    tip.hidden = true;
    document.body.append(tip);
  }
  return tip;
}

function bindTip(node, text) {
  const tip = tooltip();
  node.addEventListener("mousemove", (e) => {
    tip.textContent = text;
    tip.hidden = false;
    tip.style.left = `${e.clientX + 12}px`;
    tip.style.top = `${e.clientY + 12}px`;
  });
  node.addEventListener("mouseleave", () => {
    tip.hidden = true;
  });
}

// 單一系列的橫向長條：資料端圓角、起點貼齊基線、數值直接標在旁邊
function barChart(title, bucket, cls = "") {
  const rows = Object.entries(bucket)
    .map(
      ([label, v]) => `
    <div class="bar-row" data-tip="${escapeAttr(`${label}：${v.correct} / ${v.total} 題答對`)}">
      <span class="bar-label">${escapeHtml(label)}</span>
      <span class="bar-track"><span class="bar-fill" style="width:${v.pct ?? 0}%"></span></span>
      <span class="bar-value">${v.pct ?? "－"}%</span>
      <span class="bar-count muted">${v.correct}/${v.total}</span>
    </div>`,
    )
    .join("");
  return `<div class="card ${cls}"><h4>${escapeHtml(title)}</h4>
    ${rows || `<p class="muted">尚無資料</p>`}</div>`;
}

// 成績走勢：單一系列折線，畫出升降級門檻線，滑過顯示該次成績
function lineChart(trend, thresholds) {
  if (!trend.length) {
    return `<div class="card"><h4>成績走勢</h4><p class="muted">尚無資料</p></div>`;
  }
  const W = 720,
    H = 190,
    PAD = { top: 14, right: 16, bottom: 26, left: 34 };
  const plotW = W - PAD.left - PAD.right;
  const plotH = H - PAD.top - PAD.bottom;
  const x = (i) =>
    PAD.left +
    (trend.length === 1 ? plotW / 2 : (plotW * i) / (trend.length - 1));
  const y = (score) => PAD.top + plotH * (1 - score / 100);
  const pts = trend.map((t, i) => `${x(i)},${y(t.score)}`).join(" ");

  const gridline = (score, label, dashed) => `
    <line x1="${PAD.left}" y1="${y(score)}" x2="${W - PAD.right}" y2="${y(score)}"
      class="grid${dashed ? " dashed" : ""}"/>
    <text x="4" y="${y(score) + 4}" class="axis">${label}</text>`;

  const dots = trend
    .map(
      (t, i) => `<circle cx="${x(i)}" cy="${y(t.score)}" r="5"
    class="dot" data-tip="${escapeAttr(
      `${t.date.slice(0, 10)}｜${t.score} 分${t.cefr ? `｜${t.cefr}` : ""}`,
    )}"/>`,
    )
    .join("");

  const table = trend
    .map(
      (t) => `<tr><td>${escapeHtml(t.date.slice(0, 10))}</td>
    <td>${escapeHtml(t.cefr ?? "")}</td><td>${t.score}</td>
    <td>${t.duration_sec ?? "－"}s</td></tr>`,
    )
    .join("");

  return `<div class="card"><h4>成績走勢（最近 ${trend.length} 次，不含錯題重練）</h4>
    <svg class="line-chart" viewBox="0 0 ${W} ${H}" role="img"
      aria-label="成績走勢折線圖">
      ${gridline(0, "0", false)}
      ${gridline(thresholds.demote, String(thresholds.demote), true)}
      ${gridline(thresholds.promote, String(thresholds.promote), true)}
      ${gridline(100, "100", false)}
      <polyline class="line" points="${pts}"/>
      ${dots}
      <text x="${PAD.left}" y="${H - 6}" class="axis">第 1 次</text>
      <text x="${W - PAD.right}" y="${H - 6}" class="axis" text-anchor="end">
        第 ${trend.length} 次</text>
    </svg>
    <p class="muted">橫軸是第幾次測驗（不是等距時間，日期在滑過時顯示）。
      虛線是升降級門檻：同一等級最近
      ${thresholds.window} 次平均 ≥ ${thresholds.promote} 建議升級、<
      ${thresholds.demote} 建議降級。</p>
    <details><summary class="muted">看數字</summary>
      <table><thead><tr><th>日期</th><th>CEFR</th><th>分數</th><th>耗時</th></tr></thead>
      <tbody>${table}</tbody></table></details></div>`;
}

async function renderAnalysis(el) {
  const a = await apiGet("/api/analysis");

  const sug = a.suggestion
    ? `<div class="card">
      <b>建議${a.suggestion.direction === "up" ? "升" : "降"}級 →
      ${a.suggestion.to}</b>
      <button class="btn" id="apply-level">確認變更目前等級</button></div>`
    : "";

  const words = a.wrong_words
    .map(
      (w) => `
    <tr><td><b>${w.word}</b></td><td>${w.zh ?? ""}</td>
    <td>${w.times_wrong} 次</td>
    <td><a href="#/read/${w.slug}">出處</a></td>
    <td><button class="btn add-wrong" data-word="${escapeAttr(w.word)}"
        data-slug="${escapeAttr(w.slug)}" data-zh="${escapeAttr(w.zh)}">加入</button></td>
    </tr>`,
    )
    .join("");

  el.innerHTML = `
    <div class="card">目前等級：<b>${a.current_level}</b></div>
    ${sug}
    <div class="chart-row">
      ${barChart("依題型", a.by_type)}
      ${barChart("依題目難度", a.by_difficulty)}
      ${barChart("依文章 CEFR", a.by_cefr)}
    </div>
    ${
      // 沒做過文法題就不佔版面
      Object.keys(a.by_point).length
        ? barChart("依文法點", a.by_point, "wide-label")
        : ""
    }
    ${lineChart(a.trend.slice(-20), a.thresholds)}
    <div class="card"><h3>常錯單字
      <button class="btn" id="add-all-wrong">全部加入單字表</button></h3>
      <table><tbody>${words || "<tr><td>尚無錯字</td></tr>"}</tbody></table></div>
    <div class="card"><h3>質性報告</h3><pre id="report">在 Claude Code 跑
/review-progress 產生報告後顯示於此。</pre></div>`;

  const btn = el.querySelector("#apply-level");
  if (btn)
    btn.addEventListener("click", async () => {
      await apiPost("/api/level", { level: a.suggestion.to });
      refreshLevel();
      renderAnalysis(el);
    });

  el.querySelectorAll("[data-tip]").forEach((n) => bindTip(n, n.dataset.tip));

  const wrongItem = (data) =>
    vocabItemFor(data.slug, data.word, { zh: data.zh });
  el.querySelectorAll(".add-wrong").forEach((btn) =>
    btn.addEventListener("click", async () =>
      addToWordlist([await wrongItem(btn.dataset)]),
    ),
  );

  const addAll = el.querySelector("#add-all-wrong");
  if (addAll)
    addAll.addEventListener("click", async () => {
      // vocabItemFor 內部按 slug 快取，同一篇只會抓一次
      const items = [];
      for (const btn of el.querySelectorAll(".add-wrong")) {
        items.push(await wrongItem(btn.dataset));
      }
      addToWordlist(items);
    });

  const { report } = await apiGet("/api/report");
  if (report) el.querySelector("#report").textContent = report;
}
window.renderRetry = renderRetry;
window.renderAnalysis = renderAnalysis;
