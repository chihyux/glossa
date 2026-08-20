async function renderList(el) {
  const { articles, settings } = await apiGet("/api/articles");
  const levels = ["B1", "B2", "C1", "C2"];
  const mine = levels.indexOf(settings.current_level);
  // 目前等級正負一級的排前面
  articles.sort((a, b) => {
    const da = Math.abs(levels.indexOf(a.cefr) - mine);
    const db = Math.abs(levels.indexOf(b.cefr) - mine);
    return da - db || (a.published < b.published ? 1 : -1);
  });

  // 分類選項由現有文章推導，沒抓過的分類不用出現在篩選裡
  const categories = [...new Set(articles.map(a => a.category).filter(Boolean))].sort();

  const cards = articles.map(a => `
    <article class="card article-card" data-cefr="${escapeAttr(a.cefr)}"
             data-category="${escapeAttr(a.category)}">
      <div class="chips">
        <span class="chip">${escapeHtml(a.cefr ?? "未分級")}</span>
        ${a.category ? `<span class="chip plain">${escapeHtml(a.category)}</span>` : ""}
        <span class="chip plain">${escapeHtml(a.published)}</span>
      </div>
      <h3><a href="#/read/${encodeURIComponent(a.slug)}">${escapeHtml(a.title)}</a></h3>
      <div class="stats">${a.attempts
        ? `最高 <b>${a.best_score}</b>　最近 <b>${a.last_score}</b>　<b>${a.attempts}</b> 次`
        : "尚未測驗"}</div>
      <a class="btn" href="#/quiz/${encodeURIComponent(a.slug)}">開始測驗</a>
    </article>`).join("");

  el.innerHTML = `
    <div class="page-head">
      <h1>文章</h1>
      <div class="tools">
        等級
        <select id="cefr-filter"><option value="">全部</option>
          ${levels.map(l => `<option>${l}</option>`).join("")}</select>
        分類
        <select id="category-filter"><option value="">全部</option>
          ${categories.map(c => `<option>${escapeHtml(c)}</option>`).join("")}</select>
      </div>
    </div>
    ${cards
      ? `<div class="grid">${cards}</div>`
      : `<div class="card empty">還沒有文章。在 Claude Code 跑 <code>/fetch</code>
          抓文章，再跑 <code>/process-article</code> 翻譯出題。</div>`}`;

  const applyFilters = () => {
    const wantCefr = el.querySelector("#cefr-filter").value;
    const wantCategory = el.querySelector("#category-filter").value;
    el.querySelectorAll(".article-card").forEach(card => {
      card.hidden = (wantCefr && card.dataset.cefr !== wantCefr) ||
                    (wantCategory && card.dataset.category !== wantCategory);
    });
    const shown = [...el.querySelectorAll(".article-card")].some(c => !c.hidden);
    const grid = el.querySelector(".grid");
    if (grid) grid.classList.toggle("all-filtered", !shown);
  };
  el.querySelector("#cefr-filter").addEventListener("change", applyFilters);
  el.querySelector("#category-filter").addEventListener("change", applyFilters);
}
window.renderList = renderList;
