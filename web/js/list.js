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

  const filter = `<div class="filter">等級篩選：
    <select id="cefr-filter"><option value="">全部</option>
    ${levels.map(l => `<option>${l}</option>`).join("")}</select>
    　分類篩選：
    <select id="category-filter"><option value="">全部</option>
    ${categories.map(c => `<option>${c}</option>`).join("")}</select>
    <span class="muted">目前等級 ${settings.current_level}</span></div>`;

  const rows = articles.map(a => `
    <tr data-cefr="${a.cefr}" data-category="${a.category ?? ""}">
      <td><a href="#/read/${a.slug}">${a.title}</a></td>
      <td>${a.published}</td><td>${a.cefr}</td>
      <td>${a.category ?? "－"}</td>
      <td>${a.best_score ?? "－"}</td><td>${a.last_score ?? "－"}</td>
      <td>${a.attempts}</td>
      <td><a class="btn" href="#/quiz/${a.slug}">測驗</a></td>
    </tr>`).join("");

  el.innerHTML = `${filter}
    <table><thead><tr><th>標題</th><th>日期</th><th>CEFR</th><th>分類</th>
    <th>最高分</th><th>最近</th><th>次數</th><th></th></tr></thead>
    <tbody>${rows || "<tr><td colspan=8>還沒有文章，先在 Claude Code 跑 /fetch</td></tr>"}</tbody></table>`;

  const applyFilters = () => {
    const wantCefr = el.querySelector("#cefr-filter").value;
    const wantCategory = el.querySelector("#category-filter").value;
    el.querySelectorAll("tbody tr[data-cefr]").forEach(tr => {
      tr.hidden = (wantCefr && tr.dataset.cefr !== wantCefr) ||
                  (wantCategory && tr.dataset.category !== wantCategory);
    });
  };
  el.querySelector("#cefr-filter").addEventListener("change", applyFilters);
  el.querySelector("#category-filter").addEventListener("change", applyFilters);
}
window.renderList = renderList;
