// 四個入口共用同一個加入流程，文案與去重回報只有一份。回傳的 promise 在面板
// 關閉時完成，單字表頁的匯入靠它決定什麼時候重繪
async function addToWordlist(items) {
  if (!items.length) return;
  // 內建單字表唯讀，不列進可加入的選項
  const wordlists = (await apiGet("/api/wordlists")).wordlists.filter(
    (w) => !w.builtin,
  );
  // 自己圈選的字不在文章 vocab 裡，沒有中文；卡背空白的卡片練不起來，就地補
  const needZh = items.filter((i) => !i.zh);
  const panel = document.createElement("div");
  panel.className = "overlay";
  panel.innerHTML = `<div class="card panel">
    <h3>加入單字表（${items.length} 個字）</h3>
    ${
      wordlists.length
        ? `<p>選擇單字表：
      <select id="wl-pick">${wordlists
        .map((w) => `<option value="${w.id}">${w.name}（${w.count}）</option>`)
        .join("")}
      </select></p>`
        : `<p class="muted">還沒有單字表，輸入名稱新建一份。</p>`
    }
    <p>或新建：<input id="wl-new" placeholder="單字表名稱"></p>
    ${
      needZh.length
        ? `<div class="zh-fill"><p class="muted">這些字在文章生字表裡查不到中文，
        要補就填，留空也可以加：</p>
      ${needZh
        .map(
          (i, n) => `<p><b>${escapeHtml(i.word)}</b>
        <input class="zh-input" data-n="${n}" placeholder="中文意思"></p>`,
        )
        .join("")}</div>`
        : ""
    }
    <p id="wl-msg" class="muted"></p>
    <p><button class="btn" id="wl-ok">加入</button>
       <button class="btn secondary" id="wl-cancel">關閉</button></p>
  </div>`;
  document.body.appendChild(panel);

  let done;
  const closed = new Promise((resolve) => (done = resolve));
  const close = () => {
    panel.remove();
    done();
  };
  panel.querySelector("#wl-cancel").addEventListener("click", close);
  panel.querySelector("#wl-ok").addEventListener("click", async () => {
    const msg = panel.querySelector("#wl-msg");
    // needZh 裡是 items 的同一批物件，改這裡等於改要送出的內容
    panel.querySelectorAll(".zh-input").forEach((input) => {
      needZh[Number(input.dataset.n)].zh = input.value.trim();
    });
    const newName = panel.querySelector("#wl-new").value.trim();
    const pick = panel.querySelector("#wl-pick");
    try {
      const target = newName
        ? await apiPost("/api/wordlists", { name: newName })
        : { id: pick && pick.value };
      if (!target.id) {
        msg.textContent = "請選一份單字表或輸入新名稱";
        return;
      }
      const res = await apiPost(`/api/wordlists/${target.id}/items`, { items });
      msg.textContent = `已加入 ${res.added} 筆，跳過 ${res.skipped} 筆重複`;
      panel.querySelector("#wl-ok").disabled = true;
      setTimeout(close, 1500);
    } catch (err) {
      msg.textContent = `失敗：${err.message}`;
    }
  });

  return closed;
}

// 批改頁與分析頁手上只有單字與中文提示，缺詞性與例句，用文章 vocab 補齊。
// 同一篇只抓一次，批次加入時等於按 slug 分組。
const bundleCache = new Map();
async function vocabItemFor(slug, word, fallback) {
  if (slug) {
    if (!bundleCache.has(slug)) {
      bundleCache.set(
        slug,
        apiGet(`/api/articles/${slug}`).catch(() => null),
      );
    }
    const bundle = await bundleCache.get(slug);
    const hit =
      bundle &&
      bundle.vocab.find((v) => v.word.toLowerCase() === word.toLowerCase());
    if (hit) return { ...hit, source_slug: slug };
  }
  return {
    word,
    pos: "",
    zh: fallback.zh || "",
    example: fallback.example || "",
    source_slug: slug || null,
  };
}

// 例句接在中文下方用淡色顯示，沒有例句就不佔一行
function exampleLine(item) {
  return item.example
    ? `<div class="muted">${escapeHtml(item.example)}</div>`
    : "";
}

// 就地二次確認，不用 window.confirm（瀏覽器 modal 會卡住自動化驗收）
function confirmOnce(btn, onConfirm) {
  const original = btn.textContent;
  let armed = false;
  let timer = null;
  btn.addEventListener("click", async () => {
    if (!armed) {
      armed = true;
      btn.textContent = "確定刪除？";
      timer = setTimeout(() => {
        armed = false;
        btn.textContent = original;
      }, 4000);
      return;
    }
    clearTimeout(timer);
    await onConfirm();
  });
}

async function renderWordlists(el, wid) {
  const { wordlists } = await apiGet("/api/wordlists");
  const opened = wid ? await apiGet(`/api/wordlists/${wid}`) : null;

  const cards = wordlists
    .map(
      (w) => `
    <article class="card list-card${opened && w.id === opened.id ? " on" : ""}">
      <div class="chips"><span class="chip">${w.count} 筆</span>
        <span class="chip plain">${
          w.builtin ? "內建" : escapeHtml(w.created_at.slice(0, 10))
        }</span></div>
      <h3><a href="#/wordlists/${encodeURIComponent(w.id)}">${escapeHtml(w.name)}</a></h3>
      ${
        w.builtin
          ? ""
          : `<div class="row-actions">
        <button class="btn secondary rename-btn" data-id="${escapeAttr(w.id)}"
          data-name="${escapeAttr(w.name)}">改名</button>
        <button class="btn danger del-list" data-id="${escapeAttr(w.id)}">刪除</button>
      </div>`
      }
    </article>`,
    )
    .join("");

  el.innerHTML = `
    <div class="page-head"><h1>單字表</h1>
      <div class="tools">
        <input id="new-name" placeholder="新單字表名稱">
        <button class="btn" id="create">建立</button>
        <span id="create-msg" class="muted"></span>
      </div>
    </div>
    <details class="card"><summary>從 Quizlet 匯入</summary>
      <p class="muted">在 Quizlet 開字卡集，Export 出來的文字整段貼進來。每行
        一張卡，第一個 Tab 前面當單字，後面是中文。沒有 Tab 就看連續兩個以上的空白
        或半形逗號，哪一個後面接著詞性或中文就切在哪裡。中文前面若是 n. adj. 或 [v, n] 這類，會切成詞性。</p>
      <textarea id="import-text" rows="6"
        placeholder="proliferation&#9;n. 激增、擴散"></textarea>
      <p><button class="btn secondary" id="import-parse">解析預覽</button></p>
      <div id="import-preview"></div>
    </details>
    ${
      cards
        ? `<div class="grid">${cards}</div>`
        : `<div class="card empty">
      還沒有單字表。閱讀頁的生字側欄、測驗批改頁、學習分析頁都可以加入單字。</div>`
    }
    ${
      opened
        ? `
    <h2>${escapeHtml(opened.name)}</h2>
    <div class="card">
      ${
        opened.items.length
          ? `<table><thead><tr><th>單字</th><th>詞性</th>
        <th>中文</th><th>出處</th><th></th></tr></thead><tbody>
        ${opened.items
          .map(
            (i) => `<tr>
          <td><b>${escapeHtml(i.word)}</b></td><td>${escapeHtml(i.pos)}</td>
          <td>${escapeHtml(i.zh)}${exampleLine(i)}</td>
          <td>${
            i.source_slug
              ? `<a href="#/read/${encodeURIComponent(i.source_slug)}">原文</a>`
              : "－"
          }</td>
          <td>${
            opened.builtin
              ? ""
              : `<button class="btn danger del-item"
            data-word="${escapeAttr(i.word)}">刪除</button>`
          }</td></tr>`,
          )
          .join("")}
        </tbody></table>`
          : `<p class="muted">這份還沒有單字。</p>`
      }
    </div>
    <div class="card">
      <h4>匯出到 Quizlet</h4>
      <p class="muted">全選複製下面的文字，貼進 Quizlet 的 Import 欄，
        分隔選「Tab」與「New line」。</p>
      <div class="reader-tools">
        <label><input type="checkbox" id="with-example"> 含例句</label>
        <a class="btn" id="download" href="/api/wordlists/${encodeURIComponent(opened.id)}/export"
           download>下載 .txt</a>
      </div>
      <textarea id="export-text" rows="8" readonly></textarea>
    </div>`
        : ""
    }`;

  el.querySelector("#import-parse").addEventListener("click", async () => {
    const box = el.querySelector("#import-preview");
    const { items } = await apiPost("/api/quizlet/parse", {
      text: el.querySelector("#import-text").value,
    });
    if (!items.length) {
      box.innerHTML = `<p class="muted">沒有解析到任何一行。</p>`;
      return;
    }
    // 格式不一定切得乾淨，先讓使用者看過再寫進單字表
    const rows = items
      .map(
        (i) => `<tr><td><b>${escapeHtml(i.word)}</b></td>
        <td>${escapeHtml(i.pos)}</td>
        <td>${escapeHtml(i.zh) || `<span class="muted">（空白）</span>`}${exampleLine(i)}</td></tr>`,
      )
      .join("");
    box.innerHTML = `<p class="muted">解析到 ${items.length} 筆，確認沒切錯再加入。
      重複的字會在加入時自動跳過。</p>
      <table><thead><tr><th>單字</th><th>詞性</th><th>中文</th></tr></thead>
      <tbody>${rows}</tbody></table>
      <button class="btn" id="import-add">加入單字表（${items.length}）</button>`;
    box.querySelector("#import-add").addEventListener("click", async () => {
      await addToWordlist(items);
      renderWordlists(el, wid);
    });
  });

  el.querySelector("#create").addEventListener("click", async () => {
    const name = el.querySelector("#new-name").value.trim();
    try {
      await apiPost("/api/wordlists", { name });
      renderWordlists(el, wid);
    } catch (err) {
      el.querySelector("#create-msg").textContent = err.message;
    }
  });

  el.querySelectorAll(".rename-btn").forEach((btn) =>
    btn.addEventListener("click", async () => {
      const input = document.createElement("input");
      input.value = btn.dataset.name;
      btn.replaceWith(input);
      input.focus();
      input.addEventListener("keydown", async (e) => {
        if (e.key !== "Enter") return;
        try {
          await apiSend(`/api/wordlists/${btn.dataset.id}`, "PATCH", {
            name: input.value.trim(),
          });
        } catch (err) {
          el.querySelector("#create-msg").textContent = err.message;
        }
        renderWordlists(el, wid);
      });
    }),
  );

  el.querySelectorAll(".del-list").forEach((btn) =>
    confirmOnce(btn, async () => {
      await apiSend(`/api/wordlists/${btn.dataset.id}`, "DELETE");
      location.hash = "#/wordlists";
      renderWordlists(el, null);
    }),
  );

  if (!opened) return;

  el.querySelectorAll(".del-item").forEach((btn) =>
    confirmOnce(btn, async () => {
      // 多詞條目（poster child）要編碼才不會把網址切斷
      await apiSend(
        `/api/wordlists/${opened.id}/items/` +
          encodeURIComponent(btn.dataset.word),
        "DELETE",
      );
      renderWordlists(el, wid);
    }),
  );

  const exportUrl = () =>
    `/api/wordlists/${encodeURIComponent(opened.id)}/export` +
    (el.querySelector("#with-example").checked ? "?with_example=1" : "");
  // 匯出框是附屬功能，抓不到只在框裡顯示失敗，不能讓例外冒到 router 把整頁換成錯誤。
  // 「含例句」連點時前一次的回應可能比較晚回來，只採用最後一次請求的結果
  let latest = 0;
  const refreshExport = async () => {
    const box = el.querySelector("#export-text");
    const mine = ++latest;
    el.querySelector("#download").href = exportUrl();
    let text;
    try {
      const res = await fetch(exportUrl());
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      text = await res.text();
    } catch (err) {
      text = `匯出失敗：${err.message}`;
    }
    if (mine === latest) box.value = text;
  };
  el.querySelector("#with-example").addEventListener("change", refreshExport);
  await refreshExport();
}

window.addToWordlist = addToWordlist;
window.vocabItemFor = vocabItemFor;
window.renderWordlists = renderWordlists;
