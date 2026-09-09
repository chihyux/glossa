async function route() {
  const el = document.getElementById("app");
  el.classList.remove("wide");   // 只有測驗頁需要加寬
  markActiveNav();
  const [name, param] = location.hash.replace(/^#\/?/, "").split("/");
  const view = {
    "": window.renderList,
    "read": window.renderReader,
    "quiz": window.renderQuiz,
    "grammar": window.renderGrammar,
    "vocab": window.renderVocab,
    "retry": window.renderRetry,
    "analysis": window.renderAnalysis,
    "wordlists": window.renderWordlists,
  }[name || ""];
  if (!view) { el.textContent = "頁面不存在"; return; }
  el.textContent = "載入中…";
  try {
    await view(el, param);
  } catch (err) {
    el.textContent = `錯誤：${err.message}`;
  }
}

window.addEventListener("hashchange", route);
// hash 沒變就不會有 hashchange：連到目前這一頁的連結（檢討畫面的返回、
// 側欄的目前頁）要自己重繪，不然點下去像壞掉
document.addEventListener("click", (e) => {
  const a = e.target.closest('a[href^="#"]');
  if (a && a.getAttribute("href") === location.hash) route();
});
window.addEventListener("DOMContentLoaded", route);
