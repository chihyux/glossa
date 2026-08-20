async function renderReader(el, slug) {
  const { meta, content, vocab } = await apiGet(`/api/articles/${slug}`);

  const paras = content.paragraphs.map(p => `<p>${p.sentences.map(s => `
    <span class="sent"><span class="en">${escapeHtml(s.en)}</span>
    <span class="zh">${escapeHtml(s.zh)}</span></span>`).join(" ")}</p>`).join("");

  const vocabHtml = vocab.map((v, i) => `<li class="vocab-item">
    <label><input type="checkbox" class="vocab-pick" data-i="${i}">
      <b>${escapeHtml(v.word)}</b> <i>${escapeHtml(v.pos)}</i>
      ${escapeHtml(v.zh)}</label>
    <p class="muted">${escapeHtml(v.example)}</p></li>`).join("");

  el.innerHTML = `
    <div class="page-head"><h1>${escapeHtml(meta.title)}</h1></div>
    <div class="muted meta">${escapeHtml(meta.published)}
      ｜CEFR ${escapeHtml(meta.cefr)}
      ${meta.category ? `｜${escapeHtml(meta.category)}` : ""}
      ｜<a href="${escapeAttr(meta.url)}" target="_blank" rel="noreferrer">原文</a></div>
    <div class="reader-tools">
      <button class="btn secondary" id="toggle-all">展開全部中文</button>
      <a class="btn" href="#/quiz/${encodeURIComponent(slug)}">開始測驗</a>
    </div>
    <div class="layout">
      <article class="card article-body" id="article-body">${paras}</article>
      <aside class="card vocab-panel">
        <div class="vocab-head">
          <h4>生字 <span class="muted">${vocab.length}</span></h4>
          <button class="btn" id="add-vocab" disabled>加入單字表</button>
        </div>
        <ul class="vocab-list">${vocabHtml}</ul>
      </aside>
    </div>`;

  el.querySelectorAll(".sent").forEach(s =>
    s.addEventListener("click", () => s.classList.toggle("open")));

  let allOpen = false;
  el.querySelector("#toggle-all").addEventListener("click", (e) => {
    allOpen = !allOpen;
    el.querySelectorAll(".sent").forEach(s => s.classList.toggle("open", allOpen));
    e.target.textContent = allOpen ? "收合全部中文" : "展開全部中文";
  });

  const addBtn = el.querySelector("#add-vocab");
  const picks = () => [...el.querySelectorAll(".vocab-pick:checked")]
    .map(c => vocab[Number(c.dataset.i)]);
  el.querySelectorAll(".vocab-pick").forEach(c =>
    c.addEventListener("change", () => {
      const n = picks().length;
      addBtn.disabled = n === 0;
      addBtn.textContent = n ? `加入單字表（${n}）` : "加入單字表";
    }));
  addBtn.addEventListener("click", () => addToWordlist(
    picks().map(v => ({ word: v.word, pos: v.pos, zh: v.zh, example: v.example,
                        source_slug: slug }))));
}
window.renderReader = renderReader;
