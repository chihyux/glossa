async function renderRetry(el) {
  const [{ questions }, { settings }] = await Promise.all([
    apiGet("/api/wrong-questions"), apiGet("/api/articles")]);
  if (!questions.length) {
    el.innerHTML = `<div class="card">錯題庫是空的，太強了。</div>`;
    return;
  }
  el.innerHTML = `<div class="card"><h2>錯題重練</h2>
    <p>目前累積 ${questions.length} 題未畢業錯題（答對 ${settings.graduate_correct_count} 次即畢業）。</p>
    <button class="btn" id="start">開始重練</button></div>`;
  el.querySelector("#start").addEventListener("click", () => {
    const prepped = questions.map(q => ({
      slug: q.slug, qid: q.id, type: q.type,
      prompt: `${q.type === "reading" ? q.question : q.sentence}
               <span class="muted">（${q.article_title}）</span>`,
      options: q.options, originalIndex: q.options.map((_, i) => i),
      hint_zh: q.hint_zh || null, explanation: q.explanation,
    }));
    runQuizSession(el, prepped, {
      mode: "wrong-retry", settings, showHints: false,
      timed: false, backHash: "#/retry", attemptSlug: null,
    });
  });
}

function accuracyTable(title, bucket) {
  const rows = Object.entries(bucket).map(([k, v]) => `
    <tr><td>${k}</td><td>${v.correct}/${v.total}</td>
    <td><div class="bar-track"><div class="bar" style="width:${v.pct ?? 0}%"></div></div>
    ${v.pct ?? "－"}%</td></tr>`).join("");
  return `<div class="card"><h3>${title}</h3>
    <table><tbody>${rows || "<tr><td>尚無資料</td></tr>"}</tbody></table></div>`;
}

async function renderAnalysis(el) {
  const a = await apiGet("/api/analysis");

  const sug = a.suggestion ? `<div class="card">
      <b>建議${a.suggestion.direction === "up" ? "升" : "降"}級 →
      ${a.suggestion.to}</b>
      <button class="btn" id="apply-level">確認變更目前等級</button></div>` : "";

  const trend = a.trend.slice(-20).map(t => `
    <tr><td>${t.date.slice(0, 10)}</td><td>${t.slug ?? ""}</td>
    <td>${t.cefr ?? ""}</td><td>${t.score}</td>
    <td>${t.duration_sec ?? "－"}s</td></tr>`).join("");

  const words = a.wrong_words.map(w => `
    <tr><td><b>${w.word}</b></td><td>${w.zh ?? ""}</td>
    <td>${w.times_wrong} 次</td>
    <td><a href="#/read/${w.slug}">出處</a></td>
    <td><button class="btn secondary add-wrong" data-word="${escapeAttr(w.word)}"
        data-slug="${escapeAttr(w.slug)}" data-zh="${escapeAttr(w.zh)}">加入</button></td>
    </tr>`).join("");

  el.innerHTML = `
    <div class="card">目前等級：<b>${a.current_level}</b></div>
    ${sug}
    ${accuracyTable("依題型", a.by_type)}
    ${accuracyTable("依題目難度", a.by_difficulty)}
    ${accuracyTable("依文章 CEFR", a.by_cefr)}
    <div class="card"><h3>成績走勢（最近 20 次）</h3>
      <table><thead><tr><th>日期</th><th>文章</th><th>CEFR</th>
      <th>分數</th><th>耗時</th></tr></thead><tbody>${trend}</tbody></table></div>
    <div class="card"><h3>常錯單字
      <button class="btn" id="add-all-wrong">全部加入單字表</button></h3>
      <table><tbody>${words || "<tr><td>尚無錯字</td></tr>"}</tbody></table></div>
    <div class="card"><h3>質性報告</h3><pre id="report">在 Claude Code 跑
/review-progress 產生報告後顯示於此。</pre></div>`;

  const btn = el.querySelector("#apply-level");
  if (btn) btn.addEventListener("click", async () => {
    await apiPost("/api/level", { level: a.suggestion.to });
    refreshLevel();
    renderAnalysis(el);
  });

  const wrongItem = (data) => vocabItemFor(data.slug, data.word, { zh: data.zh });
  el.querySelectorAll(".add-wrong").forEach(btn =>
    btn.addEventListener("click", async () =>
      addToWordlist([await wrongItem(btn.dataset)])));

  const addAll = el.querySelector("#add-all-wrong");
  if (addAll) addAll.addEventListener("click", async () => {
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
