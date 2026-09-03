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
window.addEventListener("DOMContentLoaded", route);
