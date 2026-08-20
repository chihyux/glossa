// 原生 select 的下拉在 macOS 是 OS 層彈窗，位置由平台決定、我們控制不了。
// 保留原生 <select> 當狀態來源（各 view 仍讀 .value、聽 change），另外畫一個
// 位置自己算的 listbox 疊上去。
function enhanceSelect(select) {
  if (select.dataset.enhanced) return;
  select.dataset.enhanced = "1";

  const shell = document.createElement("div");
  shell.className = "select-shell";
  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = "select-btn";
  btn.setAttribute("aria-haspopup", "listbox");
  btn.setAttribute("aria-expanded", "false");
  const menu = document.createElement("div");
  menu.className = "select-menu";
  menu.setAttribute("role", "listbox");
  menu.hidden = true;

  select.parentNode.insertBefore(shell, select);
  shell.append(select, btn, menu);

  const paint = () => {
    btn.firstChild
      ? (btn.firstChild.textContent = select.selectedOptions[0]?.textContent ?? "")
      : btn.append(document.createTextNode(select.selectedOptions[0]?.textContent ?? ""));
    [...menu.children].forEach((item, i) => {
      const on = i === select.selectedIndex;
      item.setAttribute("aria-selected", on ? "true" : "false");
      item.classList.toggle("on", on);
    });
  };

  const close = (focusBtn = true) => {
    if (menu.hidden) return;
    menu.hidden = true;
    shell.classList.remove("open");
    btn.setAttribute("aria-expanded", "false");
    if (focusBtn) btn.focus();
  };

  const open = () => {
    if (!menu.hidden) return;
    menu.hidden = false;
    shell.classList.add("open");
    btn.setAttribute("aria-expanded", "true");
    (menu.children[select.selectedIndex] || menu.firstElementChild)?.focus();
  };

  const choose = (i) => {
    select.selectedIndex = i;
    select.dispatchEvent(new Event("change", { bubbles: true }));
    paint();
    close();
  };

  const move = (delta) => {
    const items = [...menu.children];
    const from = items.indexOf(document.activeElement);
    const start = from < 0 ? select.selectedIndex : from;
    items[Math.max(0, Math.min(items.length - 1, start + delta))]?.focus();
  };

  [...select.options].forEach((opt, i) => {
    const item = document.createElement("div");
    item.className = "select-opt";
    item.setAttribute("role", "option");
    item.tabIndex = -1;
    item.textContent = opt.textContent;
    item.addEventListener("click", () => choose(i));
    menu.append(item);
  });
  paint();

  btn.addEventListener("click", () => (menu.hidden ? open() : close()));
  shell.addEventListener("keydown", (e) => {
    if (e.key === "Escape") return close();
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      return menu.hidden ? open() : move(e.key === "ArrowDown" ? 1 : -1);
    }
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      if (menu.hidden) return open();
      const i = [...menu.children].indexOf(document.activeElement);
      if (i >= 0) choose(i);
    }
  });
  document.addEventListener("click", (e) => {
    if (!shell.contains(e.target)) close(false);
  });
  select.addEventListener("change", paint);
}

function enhanceSelects(root = document) {
  root.querySelectorAll("select:not([data-enhanced])").forEach(enhanceSelect);
}

// view 隨時會塞進新的 select（測驗設定、加入單字表面板），用 observer 免得每個
// 呼叫點都要記得手動增強
new MutationObserver(() => enhanceSelects()).observe(document.documentElement,
  { childList: true, subtree: true });
window.addEventListener("DOMContentLoaded", () => enhanceSelects());
window.enhanceSelects = enhanceSelects;
