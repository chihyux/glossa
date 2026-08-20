// 值要插進 HTML 屬性時一律先轉義：單字表名稱是使用者輸入、例句來自新聞原文，
// 出現引號或角括號會把標籤切斷，按鈕的 dataset 就會讀到半截值
function escapeAttr(text) {
  return String(text ?? "").replace(/[&"'<>]/g, c => ({
    "&": "&amp;", '"': "&quot;", "'": "&#39;", "<": "&lt;", ">": "&gt;",
  }[c]));
}

// 插進 HTML 內容的值也要轉義：文章標題來自新聞來源，含角括號會被當成標籤
function escapeHtml(text) {
  return String(text ?? "").replace(/[&<>]/g, c => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;",
  }[c]));
}
