async function renderReader(el, slug) {
  const { meta, content, vocab } = await apiGet(`/api/articles/${slug}`);

  const paras = content.paragraphs.map(p => `<p>${p.sentences.map(s => `
    <span class="sent"><span class="en">${s.en}</span>
    <span class="zh">${s.zh}</span></span>`).join(" ")}</p>`).join("");

  const vocabHtml = vocab.map((v, i) => `<div class="vocab-item">
    <label><input type="checkbox" class="vocab-pick" data-i="${i}">
    <b>${v.word}</b></label> <i>${v.pos}</i> ${v.zh}
    <div class="muted">${v.example}</div></div>`).join("");

  el.innerHTML = `
    <h2>${meta.title}</h2>
    <div class="muted">${meta.published}｜CEFR ${meta.cefr}
      ｜<a href="${meta.url}" target="_blank" rel="noreferrer">原文</a></div>
    <p>
      <button class="btn" id="toggle-all">展開全部中文</button>
      <a class="btn secondary" href="#/quiz/${slug}">開始測驗</a>
    </p>
    <div class="layout">
      <div class="card" id="article-body">${paras}</div>
      <aside class="card"><h3>生字</h3>
        <p><button class="btn" id="add-vocab" disabled>加入單字表</button></p>
        ${vocabHtml}</aside>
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
    c.addEventListener("change", () => { addBtn.disabled = picks().length === 0; }));
  addBtn.addEventListener("click", () => addToWordlist(
    picks().map(v => ({ word: v.word, pos: v.pos, zh: v.zh, example: v.example,
                        source_slug: slug }))));
}
window.renderReader = renderReader;
