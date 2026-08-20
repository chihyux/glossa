// 外框行為：主題切換與側欄的目前等級。各 view 只負責 #app 內容。
const THEME_KEY = "glossa-theme";

function systemPrefersDark() {
  return window.matchMedia("(prefers-color-scheme: dark)").matches;
}

function currentTheme() {
  return document.documentElement.dataset.theme
    || (systemPrefersDark() ? "dark" : "light");
}

function paintThemeButton() {
  const btn = document.getElementById("theme-toggle");
  btn.textContent = currentTheme() === "dark" ? "☾ 深色" : "☀ 淺色";
}

function initShell() {
  const btn = document.getElementById("theme-toggle");
  paintThemeButton();
  btn.addEventListener("click", () => {
    const next = currentTheme() === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem(THEME_KEY, next); } catch (e) { /* 存不了就只影響這次 */ }
    paintThemeButton();
  });
  // 沒有手動指定過的話，跟著系統偏好即時變
  window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => {
    if (!document.documentElement.dataset.theme) paintThemeButton();
  });
  refreshLevel();
}

async function refreshLevel() {
  try {
    const { settings } = await apiGet("/api/articles");
    document.getElementById("level").textContent = settings.current_level;
  } catch (err) {
    document.getElementById("level").textContent = "－";
  }
}

function markActiveNav() {
  const name = location.hash.replace(/^#\/?/, "").split("/")[0];
  document.querySelectorAll(".sidebar nav a").forEach(a =>
    a.classList.toggle("on", a.dataset.route === name));
}

window.refreshLevel = refreshLevel;
window.markActiveNav = markActiveNav;
window.addEventListener("DOMContentLoaded", initShell);
