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

  const filter = `<div class="filter">等級篩選：
    <select id="cefr-filter"><option value="">全部</option>
    ${levels.map(l => `<option>${l}</option>`).join("")}</select>
    <span class="muted">目前等級 ${settings.current_level}</span></div>`;

  const rows = articles.map(a => `
    <tr data-cefr="${a.cefr}">
      <td><a href="#/read/${a.slug}">${a.title}</a></td>
      <td>${a.published}</td><td>${a.cefr}</td>
      <td>${a.best_score ?? "－"}</td><td>${a.last_score ?? "－"}</td>
      <td>${a.attempts}</td>
      <td><a class="btn" href="#/quiz/${a.slug}">測驗</a></td>
    </tr>`).join("");

  el.innerHTML = `${filter}
    <table><thead><tr><th>標題</th><th>日期</th><th>CEFR</th>
    <th>最高分</th><th>最近</th><th>次數</th><th></th></tr></thead>
    <tbody>${rows || "<tr><td colspan=7>還沒有文章，先在 Claude Code 跑 /fetch</td></tr>"}</tbody></table>`;

  el.querySelector("#cefr-filter").addEventListener("change", (e) => {
    el.querySelectorAll("tbody tr[data-cefr]").forEach(tr => {
      tr.hidden = e.target.value && tr.dataset.cefr !== e.target.value;
    });
  });
}
window.renderList = renderList;
