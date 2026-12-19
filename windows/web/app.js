"use strict";

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmtSize = (n) => {
  if (!n) return "0 B";
  const u = ["B", "KiB", "MiB", "GiB", "TiB"];
  let i = 0, v = n;
  while (v >= 1024 && i < u.length - 1) { v /= 1024; i++; }
  return `${v.toFixed(v >= 10 || i === 0 ? 0 : 1)} ${u[i]}`;
};

let state = {};
let models = [];
let selected = null;
const queryPage = new URLSearchParams(location.search).get("page");
let page = ["models","chat","cluster","remote","api","market","terminal","settings"].includes(queryPage) ? queryPage : "models";
if (queryPage) localStorage.setItem("horn.page", queryPage);
let roleDraft = "master";
let logSeq = 0;
let streamAbort = null;
let pollTimer = null;
let toastTimer = null;

async function api(path, opts = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  const data = await res.json().catch(() => ({ ok: false, error: "响应不是 JSON" }));
  if (!res.ok || data.ok === false) throw new Error(data.error || `HTTP ${res.status}`);
  return data;
}
function toast(msg) {
  const el = $("#toast");
  el.textContent = msg;
  el.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove("show"), 3200);
}

// ------------------------------------------------------------------ navigation
function switchPage(next) {
  page = next;
  $$(".hs-nav-item").forEach(b => b.classList.toggle("active", b.dataset.page === next && !b.classList.contains("disabled")));
  $$(".hs-page").forEach(p => p.classList.toggle("active", p.id === `page-${next}`));
  const titles = { models: "模型", chat: "对话", cluster: "集群", remote: "远程连接", api: "API", market: "模型市场", terminal: "终端", settings: "设置" };
  const subtitles = {
    models: "管理本地 GGUF 模型、加载参数与运行状态",
    chat: "像 Android 端一样对话；支持 Markdown、思考过程与会话历史",
    cluster: "Android / Windows 任意主从，发现、分层与模型分发",
    remote: "把 PC 上的 GGUF 通过局域网 HTTP Range 流式提供给 Android",
    api: "本地 OpenAI / Anthropic 网关与 New API 渠道管理",
    market: "搜索、筛选并下载 GGUF 模型",
    terminal: "只读事件流与引擎 / 集群运行指标",
    settings: "路径、推理参数、外观与语言",
  };
  $("#pageTitle").textContent = titles[next] || next;
  if ($("#pageSubtitle")) $("#pageSubtitle").textContent = subtitles[next] || "";
  $("#crumb").textContent = `diskinfer / ${titles[next] || next}`;
  localStorage.setItem("horn.page", next);
  if (next === "market") refreshDownloads();
  renderTerminalMetrics();
}
$$(".hs-nav-item").forEach(b => {
  if (!b.classList.contains("disabled")) b.addEventListener("click", () => switchPage(b.dataset.page));
});
$$("[data-page-jump]").forEach(b => b.addEventListener("click", () => switchPage(b.dataset.pageJump)));

// ------------------------------------------------------------------ theme (auto follows Windows)
function themeMode() { return localStorage.getItem("horn.themeMode") || "auto"; }
function applyTheme() {
  const mode = themeMode();
  const systemDark = !!state?.system?.dark;
  const dark = mode === "auto" ? systemDark : mode === "dark";
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  const accent = state?.system?.accent || "#6750A4";
  applyAccent(accent, dark);
  const icon = $("#themeToggle .material-symbols-rounded");
  if (icon) icon.textContent = mode === "auto" ? "brightness_auto" : (dark ? "light_mode" : "dark_mode");
  const btn = $("#themeToggle");
  if (btn) btn.title = mode === "auto" ? "主题：自动跟随 Windows" : (dark ? "主题：深色" : "主题：浅色");
  if ($("#setThemeMode")) $("#setThemeMode").value = mode;
  if ($("#themeAccentSwatch")) $("#themeAccentSwatch").style.background = accent;
  if ($("#themeAccentText")) $("#themeAccentText").textContent = accent.toUpperCase();
  if ($("#setThemeHint")) $("#setThemeHint").textContent = `系统当前：${systemDark ? "深色" : "浅色"} · 主色 ${accent.toUpperCase()}${mode === "auto" ? "（自动）" : "（手动覆盖）"}`;
}
function hex2rgb(h) {
  h = String(h || "").replace("#", "");
  if (h.length === 3) h = h.split("").map(x => x + x).join("");
  if (!/^[0-9a-fA-F]{6}$/.test(h)) return [103, 80, 164];
  return [parseInt(h.slice(0,2),16), parseInt(h.slice(2,4),16), parseInt(h.slice(4,6),16)];
}
function mix(a, b, t) {
  const A = hex2rgb(a), B = hex2rgb(b);
  return "#" + A.map((v,i) => Math.round(v + (B[i]-v)*t).toString(16).padStart(2,"0")).join("");
}
function lum(hex) {
  const [r,g,b] = hex2rgb(hex).map(v => { v /= 255; return v <= .03928 ? v/12.92 : Math.pow((v+.055)/1.055, 2.4); });
  return .2126*r + .7152*g + .0722*b;
}
function applyAccent(accent, dark) {
  const root = document.documentElement.style;
  const on = lum(accent) > .55 ? "#000000" : "#FFFFFF";
  root.setProperty("--md-primary", dark ? mix(accent, "#ffffff", .38) : accent);
  root.setProperty("--md-on-primary", dark ? "#000000" : on);
  root.setProperty("--md-primary-container", dark ? mix(accent, "#000000", .55) : mix(accent, "#ffffff", .82));
  root.setProperty("--md-on-primary-container", dark ? mix(accent, "#ffffff", .82) : mix(accent, "#000000", .38));
  root.setProperty("--md-secondary", dark ? mix(accent, "#888888", .35) : mix(accent, "#666666", .55));
  root.setProperty("--md-on-secondary", dark ? "#101010" : "#FFFFFF");
  root.setProperty("--md-secondary-container", dark ? mix(accent, "#000000", .62) : mix(accent, "#ffffff", .88));
  root.setProperty("--md-on-secondary-container", dark ? mix(accent, "#ffffff", .85) : mix(accent, "#000000", .35));
  root.setProperty("--md-tertiary", dark ? mix(accent, "#ffbbee", .35) : mix(accent, "#7d5260", .75));
  root.setProperty("--md-surface-tint", dark ? mix(accent, "#ffffff", .38) : accent);
  root.setProperty("--md-outline", dark ? mix(accent, "#888888", .35) : mix(accent, "#777777", .45));
}
$("#setThemeMode")?.addEventListener("change", (e) => {
  localStorage.setItem("horn.themeMode", e.target.value);
  applyTheme();
});
$("#themeToggle")?.addEventListener("click", () => {
  const seq = ["auto", "light", "dark"];
  const cur = themeMode();
  localStorage.setItem("horn.themeMode", seq[(seq.indexOf(cur) + 1) % seq.length]);
  applyTheme();
});
if (window.matchMedia) {
  try { window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { if (themeMode() === "auto") applyTheme(); }); } catch {}
}
applyTheme();

// ------------------------------------------------------------------ state
function setClusterChip(c) {
  const chip = $("#clusterChip");
  const role = c?.role || "none";
  let text = "未组网";
  if (role === "master") text = `主设备 · ${(c.peers || []).length} 从设备`;
  else if (role === "worker") text = "副设备 · 已连接";
  chip.querySelector("span:last-child").textContent = text;
  if (role !== "none") chip.classList.add("selected"); else chip.classList.remove("selected");
  $("#chatCluster").textContent = `${text}${c?.message ? " · " + c.message : ""}`;
  $("#cfgCluster").textContent = text;
}
function setEngineChip(e) {
  const running = !!e?.running;
  const dot = $("#enginePill .hs-dot");
  dot.classList.toggle("on", running);
  dot.classList.toggle("warn", !running && !!e?.last_error);
  $("#enginePillText").textContent = running ? `引擎 :${e.port}` : (e?.last_error ? "引擎异常" : "引擎未加载");
  $("#chatEngineState").textContent = running ? "正在运行" : "未加载";
  $("#cfgEngine").textContent = running ? `运行中 :${e.port}` : "未运行";
}
async function refreshState() {
  try {
    const data = await api("/api/state");
    state = data;
    models = data.models || [];
    selected = data.selected || null;
    applyConfig(data.config || {});
    setEngineChip(data.engine || {});
    setClusterChip(data.cluster || {});
    applyTheme();
    renderTerminalMetrics(data);
    renderGateway(data.gateway || {});
    renderModels();
    renderCluster(data.cluster || {});
    renderChatHeader();
    renderWorker(data.worker || {});
    renderRemote(data.remote || {});
  } catch (e) {
    $("#enginePillText").textContent = "后端未连接";
    $("#enginePill .hs-dot").classList.remove("on");
  }
}
function schedulePoll() {
  clearTimeout(pollTimer);
  pollTimer = setTimeout(async () => { await refreshState(); schedulePoll(); }, 1800);
}

// ------------------------------------------------------------------ models
function renderModels() {
  const q = ($("#modelSearch").value || "").toLowerCase();
  const grid = $("#modelGrid");
  const arch = $("#modelArchFilter")?.value || "";
  const sort = $("#modelSort")?.value || "name";
  const list = models.filter(m => (!q || `${m.name} ${m.file} ${m.arch}`.toLowerCase().includes(q)) && (!arch || m.arch === arch))
    .sort((a, b) => sort === "size" ? (b.size || 0) - (a.size || 0) : sort === "mtime" ? (b.mtime || 0) - (a.mtime || 0) : String(a.name).localeCompare(String(b.name)));
  grid.innerHTML = "";
  $("#modelEmpty").hidden = list.length > 0;
  for (const m of list) {
    const card = document.createElement("div");
    card.className = "hs-model-card" + (selected && selected.id === m.id ? " selected" : "");
    card.innerHTML = `
      <div class="hs-model-top">
        <span class="material-symbols-rounded">deployed_code</span>
        <div style="min-width:0;flex:1">
          <div class="hs-model-name">${esc(m.name)}</div>
          <div class="body-small hs-muted">${esc(m.file)}</div>
        </div>
      </div>
      <div class="hs-model-meta">
        <span class="chip">${esc(m.arch || "unknown")}</span>
        <span class="chip">${m.layers ? m.layers + " 层" : "层?"}</span>
        <span class="chip">${fmtSize(m.size)}</span>
        ${m.context ? `<span class="chip">ctx ${m.context >= 1024 ? Math.round(m.context / 1024) + "K" : m.context}</span>` : ""}
      </div>
      <div class="hs-model-path">${esc(m.path)}</div>
      <div class="hs-model-actions">
        <button class="btn btn-tonal btn-sm" data-act="select">${selected && selected.id === m.id ? "已选择" : "选择"}</button>
        <button class="btn btn-outlined btn-sm" data-act="load">加载</button>
      </div>`;
    card.addEventListener("click", async (ev) => {
      if (ev.target.closest("button")) return;
      try { await api("/api/models/select", { method: "POST", body: JSON.stringify({ id: m.id }) }); toast("已选择 " + m.name); await refreshState(); }
      catch (e) { toast(e.message); }
    });
    card.querySelector('[data-act="select"]').addEventListener("click", async (ev) => {
      ev.stopPropagation();
      try { await api("/api/models/select", { method: "POST", body: JSON.stringify({ id: m.id }) }); toast("已选择 " + m.name); await refreshState(); }
      catch (e) { toast(e.message); }
    });
    card.querySelector('[data-act="load"]').addEventListener("click", async (ev) => {
      ev.stopPropagation(); await loadModel(m.id);
    });
    grid.appendChild(card);
  }
  $("#modelDirText").textContent = state?.config?.model_dir || "未设置";
  $("#cfgModels").textContent = String(models.length);
  const totalBytes = models.reduce((a, m) => a + (Number(m.size) || 0), 0);
  if ($("#modelCount")) $("#modelCount").textContent = String(models.length);
  if ($("#modelTotalSize")) $("#modelTotalSize").textContent = fmtSize(totalBytes);
  if ($("#modelEngineState")) $("#modelEngineState").textContent = state?.engine?.running ? "运行中" : "未加载";
}
async function loadModel(id) {
  try {
    toast("正在加载模型…");
    const ov = {};
    if ($("#loadCtx")?.value) ov.context = Number($("#loadCtx").value);
    if ($("#loadThreads")?.value) ov.threads = Number($("#loadThreads").value);
    if ($("#loadArena")?.value) ov.arena_mb = Number($("#loadArena").value);
    if (Object.keys(ov).length) await api("/api/config", { method: "POST", body: JSON.stringify(ov) });
    await api("/api/models/select", { method: "POST", body: JSON.stringify({ id }) });
    await api("/api/engine/load", { method: "POST", body: JSON.stringify({ id }) });
    toast("模型已加载"); await refreshState();
  } catch (e) { toast("加载失败: " + e.message); }
}
$("#scanModels").addEventListener("click", async () => { try { await api("/api/models/scan", { method: "POST", body: "{}" }); toast("模型扫描完成"); await refreshState(); } catch (e) { toast(e.message); } });
$("#openModelDir")?.addEventListener("click", async () => { try { await api("/api/models/open-dir", { method: "POST", body: "{}" }); } catch (e) { toast(e.message); } });
$("#modelArchFilter")?.addEventListener("change", renderModels);
$("#modelSort")?.addEventListener("change", renderModels);
$("#addModel").addEventListener("click", async () => {
  const path = prompt("输入 GGUF 绝对路径：", "F:\\Diskinfer\\models\\");
  if (!path) return;
  try { await api("/api/models/import", { method: "POST", body: JSON.stringify({ path }) }); toast("已导入"); await refreshState(); }
  catch (e) { toast("导入失败: " + e.message); }
});
$("#modelSearch").addEventListener("input", renderModels);

// ------------------------------------------------------------------ chat
function sessions() {
  try { return JSON.parse(localStorage.getItem("horn.sessions") || "[]"); } catch { return []; }
}
function saveSessions(ss = sessions()) { localStorage.setItem("horn.sessions", JSON.stringify(ss)); }
function persistCurrent(s) {
  const ss = sessions();
  const i = ss.findIndex(x => x.id === s.id);
  if (i >= 0) ss[i] = s; else ss.unshift(s);
  saveSessions(ss);
}
function currentSession() {
  const ss = sessions();
  let id = localStorage.getItem("horn.session");
  let s = ss.find(x => x.id === id);
  if (!s) {
    s = { id: crypto.randomUUID(), title: "新对话", messages: [], created: Date.now() };
    ss.unshift(s); saveSessions(ss); localStorage.setItem("horn.session", s.id);
  }
  return s;
}
function sessionPreview(s) {
  const m = [...(s.messages || [])].reverse().find(x => x.content);
  const clean = m ? String(m.content || "").replace(/```[\s\S]*?(```|$)/g, "[代码] ").replace(/[#*`>_\-]+/g, " ").replace(/\s+/g, " ").trim() : "";
  return clean ? clean.slice(0, 60) : "空对话";
}
function renderSessions() {
  const ss = sessions();
  const cur = currentSession();
  const box = $("#sessionList");
  if (!box) return;
  box.innerHTML = ss.map(s => `
    <button class="session-item ${s.id === cur.id ? "active" : ""}" data-id="${esc(s.id)}">
      <span class="material-symbols-rounded">chat_bubble</span>
      <span class="session-copy"><span class="session-title">${esc(s.title || "新对话")}</span>
      <span class="session-preview">${esc(sessionPreview(s))}</span></span>
    </button>`).join("") || `<div class="session-empty body-small hs-muted">还没有对话</div>`;
  $$("#sessionList .session-item").forEach(el => el.addEventListener("click", () => {
    localStorage.setItem("horn.session", el.dataset.id);
    renderSessions(); renderMessages(); renderChatHeader();
  }));
}
function renderChatHeader() {
  const cur = currentSession();
  $("#chatTitle").textContent = cur.title || "新对话";
  const modelText = selected ? `${selected.name} · ${selected.arch || "unknown"}` : "未选择模型";
  $("#chatModel").textContent = modelText;
  $("#chatModelPill").textContent = modelText;
  $("#chatCtx").textContent = state?.config?.context ?? "—";
  $("#chatCtx2").textContent = state?.config?.context ?? "—";
  const c = state?.cluster || {};
  const clusterText = c.role === "none" ? "未组网" : `${c.role === "master" ? "主设备" : "副设备"} · ${(c.peers || []).length} 台在线`;
  $("#chatCluster").textContent = clusterText;
  $("#chatClusterPill").textContent = clusterText;
  const running = !!state?.engine?.running;
  const es = running ? "运行中" : "未加载";
  $("#chatEngineState").textContent = es;
  const es2 = $("#chatEngineState2"); if (es2) es2.textContent = running ? `运行中 · :${state.engine.port}` : "未加载";
  $("#chatEngineDot").classList.toggle("ready", running);
}
function mdInline(s) {
  // s is already HTML-escaped.
  s = s.replace(/`([^`]+)`/g, '<code class="inline-code">$1</code>');
  s = s.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  s = s.replace(/(^|[^*])\*([^*\n]+)\*/g, "$1<em>$2</em>");
  s = s.replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
  return s;
}
function renderMarkdown(text) {
  const raw = String(text || "");
  const parts = [];
  let src = raw.replace(/\r\n/g, "\n");
  const codeBlocks = [];
  src = src.replace(/```([^\n`]*)\n([\s\S]*?)(?:```|$)/g, (_, lang, code) => {
    const i = codeBlocks.length;
    codeBlocks.push({ lang: String(lang || "").trim(), code: code.replace(/\n$/, "") });
    return `\u0000CODE${i}\u0000`;
  });
  const escaped = esc(src);
  const lines = escaped.split("\n");
  let out = [], list = null, para = [];
  const flushPara = () => {
    if (para.length) { out.push(`<p>${mdInline(para.join("<br>"))}</p>`); para = []; }
  };
  const closeList = () => { if (list) { out.push(`</${list}>`); list = null; } };
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const trim = line.trim();
    if (!trim) { flushPara(); closeList(); continue; }
    const mCode = trim.match(/^\u0000CODE(\d+)\u0000$/);
    if (mCode) {
      flushPara(); closeList();
      const b = codeBlocks[Number(mCode[1])];
      out.push(`<div class="code-block"><div class="code-head"><span>${esc(b.lang || "code")}</span><button class="code-copy" data-code="${Number(mCode[1])}" title="复制"><span class="material-symbols-rounded">content_copy</span></button></div><pre><code>${esc(b.code)}</code></pre></div>`);
      continue;
    }
    if (/^#{1,6}\s/.test(trim)) {
      flushPara(); closeList();
      const level = Math.min(4, trim.match(/^#+/)[0].length);
      out.push(`<h${level}>${mdInline(trim.replace(/^#+\s*/, ""))}</h${level}>`); continue;
    }
    if (/^---+$/.test(trim)) { flushPara(); closeList(); out.push("<hr>"); continue; }
    const bq = trim.match(/^&gt;\s?(.*)$/);
    if (bq) { flushPara(); closeList(); out.push(`<blockquote>${mdInline(bq[1])}</blockquote>`); continue; }
    if (trim.startsWith("|") && i + 1 < lines.length && /^\|?\s*:?-{2,}/.test(lines[i + 1].trim())) {
      flushPara(); closeList();
      const splitRow = (row) => row.replace(/^\||\|$/g, "").split("|").map(x => x.trim());
      const header = splitRow(trim);
      const rows = []; let j = i + 2;
      while (j < lines.length && lines[j].trim().startsWith("|")) { rows.push(splitRow(lines[j].trim())); j++; }
      out.push(`<div class="md-table-wrap"><table><thead><tr>${header.map(h => `<th>${mdInline(h)}</th>`).join("")}</tr></thead><tbody>${rows.map(r => `<tr>${r.map(c => `<td>${mdInline(c)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`);
      i = j - 1;
      continue;
    }
    const ul = trim.match(/^[-*+]\s+(.*)$/);
    const ol = trim.match(/^\d+[.)]\s+(.*)$/);
    if (ul || ol) {
      flushPara();
      const kind = ul ? "ul" : "ol";
      if (list !== kind) { closeList(); out.push(`<${kind}>`); list = kind; }
      out.push(`<li>${mdInline((ul || ol)[1])}</li>`); continue;
    }
    closeList(); para.push(trim);
  }
  flushPara(); closeList();
  return out.join("");
}
function messageBodyHTML(m, streaming = false) {
  const isUser = m.role === "user";
  if (isUser) {
    const attachments = m.attachment ? `<div class="msg-attachment"><span class="material-symbols-rounded">attach_file</span>${esc(m.attachment)}</div>` : "";
    return `${attachments}<div class="msg-text">${esc(m.display || m.content || "")}</div>`;
  }
  const parts = [];
  if (m.reasoning) {
    parts.push(`<details class="reasoning" ${streaming ? "" : ""}><summary><span class="material-symbols-rounded">psychology</span><span class="reasoning-title">思考过程</span><span class="reasoning-meta">${m.reasoning.length} 字</span><span class="material-symbols-rounded chevron">expand_more</span></summary><div class="reasoning-body">${esc(m.reasoning)}</div></details>`);
  }
  if (m.content) parts.push(`<div class="markdown-body">${renderMarkdown(m.content)}</div>`);
  else if (streaming) parts.push(`<div class="thinking-line"><span class="typing-dots"><i></i><i></i><i></i></span> 思考中…</div>`);
  return parts.join("");
}
function messageMetrics(m) {
  if (!m.tokens && !m.elapsedMs) return "";
  const bits = [];
  if (m.tokens) bits.push(`${m.tokens} tokens`);
  if (m.elapsedMs) bits.push(`${(m.elapsedMs / 1000).toFixed(1)} s`);
  if (m.sPerToken) bits.push(`${Number(m.sPerToken).toFixed(3)} s/token`);
  if (m.firstTokenMs) bits.push(`首 token ${(m.firstTokenMs / 1000).toFixed(1)} s`);
  if (m.stopped) bits.push("已停止");
  return bits.join(" · ");
}
function messageHTML(m, idx, streaming = false) {
  const isUser = m.role === "user";
  const name = isUser ? "你" : "Horn";
  const avatar = isUser ? "person" : "graphic_eq";
  const metrics = !isUser ? messageMetrics(m) : "";
  return `<div class="msg-row ${isUser ? "user" : "assistant"}" data-idx="${idx}" data-i18n-skip>
    ${isUser ? "" : `<div class="msg-avatar assistant"><span class="material-symbols-rounded">${avatar}</span></div>`}
    <div class="msg-column">
      <div class="msg-meta"><span class="msg-name">${esc(name)}</span></div>
      <div class="msg-bubble">
        ${messageBodyHTML(m, streaming)}
        ${metrics ? `<div class="msg-metrics">${esc(metrics)}</div>` : ""}
      </div>
      ${!isUser && !streaming ? `<div class="msg-actions"><button class="msg-action" data-copy="${idx}" title="复制"><span class="material-symbols-rounded">content_copy</span></button><button class="msg-action" data-retry="${idx}" title="重新生成"><span class="material-symbols-rounded">refresh</span></button></div>` : ""}
    </div>
    ${isUser ? `<div class="msg-avatar user"><span class="material-symbols-rounded">${avatar}</span></div>` : ""}
  </div>`;
}
function bindMessageActions() {
  $$("#messages [data-copy]").forEach(b => b.addEventListener("click", async () => {
    const cur = currentSession(); const m = cur.messages[Number(b.dataset.copy)];
    if (!m) return;
    try { await navigator.clipboard.writeText(m.content || ""); toast("已复制"); } catch { toast("复制失败"); }
  }));
  $$("#messages [data-retry]").forEach(b => b.addEventListener("click", () => regenerateMessage(Number(b.dataset.retry))));
  $$("#messages .code-copy").forEach(b => b.addEventListener("click", async () => {
    const code = b.closest(".code-block").querySelector("code").innerText;
    try { await navigator.clipboard.writeText(code); b.innerHTML = '<span class="material-symbols-rounded">check</span>'; setTimeout(() => b.innerHTML = '<span class="material-symbols-rounded">content_copy</span>', 1200); } catch { toast("复制失败"); }
  }));
}
function renderMessages() {
  const box = $("#messages"); const cur = currentSession();
  box.innerHTML = "";
  if (!cur.messages.length) {
    box.innerHTML = `<div class="chat-empty"><div class="chat-empty-icon"><span class="material-symbols-rounded">graphic_eq</span></div><div class="title-large">开始新的对话</div><div class="body-medium hs-muted">本地 / 集群推理 · 支持 Markdown 与思考过程</div><div class="chat-suggestions"><button data-suggest="用简洁的方式介绍一下 diskinfer">介绍一下 diskinfer</button><button data-suggest="帮我写一个 Python 快速排序">写一个 Python 快速排序</button><button data-suggest="解释一下集群推理的分层原理">解释集群推理原理</button></div></div>`;
    $$("#messages [data-suggest]").forEach(b => b.addEventListener("click", () => { $("#chatInput").value = b.dataset.suggest; updateComposerState(); $("#chatInput").focus(); }));
    return;
  }
  box.innerHTML = cur.messages.map((m, i) => messageHTML(m, i)).join("");
  bindMessageActions();
  scrollChatBottom(false);
}
function scrollChatBottom(animate = true) {
  const sc = $("#chatScroll");
  if (!sc) return;
  sc.scrollTo({ top: sc.scrollHeight, behavior: animate ? "smooth" : "auto" });
  $("#scrollBottom").hidden = true;
}
function updateStreamingBubble(el, assistant, n, started, firstTokenAt) {
  const body = el.querySelector(".msg-bubble");
  const metrics = [];
  const secs = Math.max(.001, (performance.now() - started) / 1000);
  metrics.push(`${n} tokens`, `${secs.toFixed(1)} s`);
  if (firstTokenAt) metrics.push(`首 token ${((firstTokenAt - started) / 1000).toFixed(1)} s`);
  body.innerHTML = messageBodyHTML(assistant, true) + `<div class="msg-metrics">${esc(metrics.join(" · "))}</div>`;
  const sc = $("#chatScroll");
  if (sc) sc.scrollTop = sc.scrollHeight;
}
function regenerateMessage(idx) {
  const cur = currentSession();
  const m = cur.messages[idx];
  if (!m || m.role !== "assistant") return;
  let ui = idx - 1;
  while (ui >= 0 && cur.messages[ui].role !== "user") ui--;
  if (ui < 0) return;
  cur.messages.splice(idx, 1);
  persistCurrent(cur); renderMessages(); renderChatHeader();
  const user = cur.messages[ui];
  $("#chatInput").value = user.content || "";
  updateComposerState();
  toast("已恢复上一条输入，可再次发送");
}
function updateComposerState() {
  const input = $("#chatInput");
  if (!input) return;
  input.style.height = "auto";
  input.style.height = Math.min(180, input.scrollHeight) + "px";
  const count = $("#chatCount"); if (count) count.textContent = String(input.value.length);
}
function newChat() {
  const ss = sessions();
  const s = { id: crypto.randomUUID(), title: "新对话", messages: [], created: Date.now() };
  ss.unshift(s); saveSessions(ss); localStorage.setItem("horn.session", s.id);
  renderSessions(); renderMessages(); renderChatHeader();
  if ($("#chatInput")) $("#chatInput").focus();
}
$("#newChat")?.addEventListener("click", newChat);

async function ensureEngine() {
  if (state?.cluster?.role === "worker") throw new Error("当前是副设备，不能在本机发起对话");
  if (state?.engine?.running) return;
  if (!selected) {
    const first = models[0]; if (!first) throw new Error("模型库为空");
    await api("/api/models/select", { method: "POST", body: JSON.stringify({ id: first.id }) });
    await refreshState();
  }
  toast("正在加载模型，首次可能需要几十秒…");
  await api("/api/engine/load", { method: "POST", body: JSON.stringify({ id: (selected || models[0]).id }) });
  await refreshState();
}
function setChatBusy(busy) {
  $("#sendChat").hidden = busy;
  $("#stopChat2").hidden = !busy;
  $("#stopChat").disabled = !busy;
  $("#chatInput").disabled = busy;
  $("#chatThinking").disabled = true;
}
async function sendChat() {
  const input = $("#chatInput");
  const text = input.value.trim();
  if (!text || streamAbort) return;
  const attachment = chatAttachment;
  const content = attachment ? `${text}\n\n[附件：${attachment.name}]\n\`\`\`\n${attachment.text}\n\`\`\`` : text;
  input.value = ""; chatAttachment = null; updateComposerState();
  const cur = currentSession();
  if (cur.title === "新对话") cur.title = text.slice(0, 32);
  cur.messages.push({ role: "user", content, display: text, attachment: attachment ? attachment.name : "" });
  const assistant = { role: "assistant", content: "", reasoning: "" };
  cur.messages.push(assistant);
  persistCurrent(cur); renderSessions(); renderMessages(); renderChatHeader();
  const box = $("#messages");
  const el = box.querySelector(`.msg-row[data-idx="${cur.messages.length - 1}"]`);
  streamAbort = new AbortController();
  setChatBusy(true);
  const started = performance.now();
  let n = 0, firstTokenAt = 0;
  try {
    await ensureEngine();
    const payload = {
      messages: cur.messages.filter(m => m !== assistant).map(m => ({ role: m.role, content: m.content })),
      settings: {
        max_tokens: Number($("#chatMaxTokens")?.value || state?.config?.max_tokens || 512),
        temperature: Number($("#chatTemp")?.value ?? state?.config?.temperature ?? 0.7),
        top_p: Number($("#chatTopP")?.value ?? 0.95),
        top_k: Number($("#chatTopK")?.value ?? 40),
        seed: Number($("#chatSeed")?.value ?? -1),
        repeat_penalty: Number($("#chatRepeat")?.value ?? 1),
      },
    };
    const res = await fetch("/api/chat/stream", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload), signal: streamAbort.signal,
    });
    if (!res.ok) throw new Error(await res.text());
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buf = "";
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += decoder.decode(value, { stream: true });
      let idx;
      while ((idx = buf.indexOf("\n\n")) >= 0) {
        const block = buf.slice(0, idx); buf = buf.slice(idx + 2);
        for (const line of block.split("\n")) {
          if (!line.startsWith("data:")) continue;
          let ev; try { ev = JSON.parse(line.slice(5).trim()); } catch { continue; }
          if (ev.type === "delta") {
            if (ev.reasoning) assistant.reasoning += ev.reasoning;
            if (ev.text) {
              if (!firstTokenAt) firstTokenAt = performance.now();
              assistant.content += ev.text; n++;
            }
            const secs = Math.max(.001, (performance.now() - started) / 1000);
            $("#chatTokens").textContent = String(n);
            $("#chatSpeed").textContent = `${(n / secs).toFixed(1)} tok/s`;
            updateStreamingBubble(el, assistant, n, started, firstTokenAt);
          } else if (ev.type === "error") {
            throw new Error(ev.error || "推理失败");
          }
        }
      }
    }
    if (!assistant.content) { assistant.content = "（没有返回内容）"; }
  } catch (e) {
    if (e.name === "AbortError") { assistant.stopped = true; if (!assistant.content) assistant.content = "已停止"; }
    else { assistant.content = (assistant.content || "") + `\n\n> 错误：${e.message}`; }
  } finally {
    streamAbort = null; setChatBusy(false);
    const secs = Math.max(.001, (performance.now() - started) / 1000);
    assistant.tokens = n;
    assistant.elapsedMs = Math.round(secs * 1000);
    assistant.firstTokenMs = firstTokenAt ? Math.round(firstTokenAt - started) : 0;
    assistant.sPerToken = n ? secs / n : 0;
    persistCurrent(cur); renderMessages(); renderSessions(); renderChatHeader();
    $("#chatSpeed").textContent = n ? `${(n / secs).toFixed(1)} tok/s` : "—";
  }
}
$("#sendChat")?.addEventListener("click", sendChat);
$("#stopChat")?.addEventListener("click", () => streamAbort?.abort());
$("#stopChat2")?.addEventListener("click", () => streamAbort?.abort());
$("#chatInput")?.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendChat(); }
});
$("#chatInput")?.addEventListener("input", updateComposerState);
$("#clearChat")?.addEventListener("click", () => {
  const cur = currentSession(); cur.messages = []; cur.title = "新对话"; persistCurrent(cur); renderMessages(); renderSessions(); renderChatHeader();
});
$("#chatScroll")?.addEventListener("scroll", () => {
  const sc = $("#chatScroll"); if (!sc) return;
  $("#scrollBottom").hidden = sc.scrollHeight - sc.scrollTop - sc.clientHeight < 80;
});
$("#scrollBottom")?.addEventListener("click", () => scrollChatBottom());
$("#chatAttachFile")?.addEventListener("click", () => $("#chatFileInput")?.click());
$("#chatAttachImage")?.addEventListener("click", () => toast("Windows 本地引擎暂未配置视觉投影；可在 API 页接远程视觉模型"));
$("#chatThinking")?.addEventListener("click", () => toast("当前引擎的思考过程由模型自动返回"));
let chatAttachment = null;
function setupAttachmentInput() {
  const input = document.createElement("input");
  input.type = "file"; input.id = "chatFileInput"; input.accept = ".txt,.md,.json,.csv,.log,.py,.js,.ts,.html,.css"; input.hidden = true;
  document.body.appendChild(input);
  input.addEventListener("change", async () => {
    const f = input.files?.[0]; if (!f) return;
    if (f.size > 200 * 1024) { toast("文件过大（上限 200 KiB）"); input.value = ""; return; }
    chatAttachment = { name: f.name, text: await f.text() };
    $("#chatAttachmentName").textContent = `已附加：${f.name} · `;
    input.value = "";
  });
}
setupAttachmentInput();

// ------------------------------------------------------------------ cluster
function renderCluster(c) {
  const role = c.role || "none";
  if (role !== "none") roleDraft = role;
  $$("#roleSwitch button").forEach(b => b.classList.toggle("active", b.dataset.role === (roleDraft === "none" ? "none" : role === "none" ? roleDraft : role)));
  $("#clusterGroup").value = c.group || $("#clusterGroup").value;
  $("#clusterPort").value = c.port || $("#clusterPort").value || 3249;
  $("#joinHostWrap").hidden = roleDraft !== "worker";
  $("#joinCodeWrap").hidden = roleDraft !== "worker";
  $("#clusterStart").textContent = role === "none" ? (roleDraft === "master" ? "创建协同组" : "加入主设备") : "重新组网";
  $("#clusterMessage").textContent = c.message || "未组网";
  $("#inferenceMessage").textContent = c.monitor ? "协同推理进行中" : (role === "none" ? "等待组网" : "等待主设备调度");
  $("#startInference").disabled = role !== "master";
  $("#distributeModel").disabled = role !== "master" || !(c.peers || []).length;
  $("#masterSplit").value = c.master_split || 0;
  const peers = c.peers || [];
  $("#peerList").innerHTML = peers.length ? peers.map(p => `
    <div class="hs-peer">
      <div class="avatar"><span class="material-symbols-rounded">smartphone</span></div>
      <div class="info"><div class="name">${esc(p.name || "副设备")}</div>
        <div class="meta">${esc(p.address || "")} · ${p.freeMem || 0} MiB · ${p.cores || 0} 核 · 负载 ${(p.load || 0).toFixed(2)}</div></div>
      <div class="layers">在线</div>
    </div>`).join("") : `<div class="hs-muted body-small" style="padding:10px 2px">暂无在线设备</div>`;
  const found = c.discovered || [];
  $("#discoveredList").innerHTML = found.length ? found.map(d => `<button class="chip" data-ip="${esc(d.address || "")}" data-port="${d.port || 3249}"><span class="material-symbols-rounded">radar</span>${esc(d.name || d.address || "设备")} · ${esc(d.address || "")}</button>`).join("") : "";
  $$("#discoveredList .chip").forEach(b => b.addEventListener("click", () => {
    $("#joinHost").value = b.dataset.ip; $("#clusterPort").value = b.dataset.port;
    roleDraft = "worker"; $$("#roleSwitch button").forEach(x => x.classList.toggle("active", x.dataset.role === "worker"));
    $("#joinHostWrap").hidden = false; $("#joinCodeWrap").hidden = false;
  }));
  const plans = estimatePlans(peers, Number($("#totalLayers").value) || 24);
  $("#planList").innerHTML = plans.length ? plans.map(p => `<div class="hs-plan-row"><span>${esc(p.name)}</span><span class="bar" style="flex:${p.count}"></span><b>${p.start}..${p.end}</b></div>`).join("") : `<div class="body-small hs-muted">暂无计划</div>`;
  const masterRange = plans.length ? `${plans[plans.length - 1].end + 1}..${Math.max(plans[plans.length - 1].end + 1, (Number($("#totalLayers").value) || 24) - 1)}` : "—";
  $("#topology").innerHTML = `<div class="hs-topology-node"><span class="badge"></span><div><b>Windows 主设备</b><div class="body-small hs-muted">层 ${masterRange} · 采样/输出</div></div></div>` +
    plans.map(p => `<div class="hs-topology-link"></div><div class="hs-topology-node worker"><span class="badge"></span><div><b>${esc(p.name)}</b><div class="body-small hs-muted">层 ${p.start}..${p.end}</div></div></div>`).join("");
  $("#distributeShard").disabled = role !== "master" || !peers.length;
  const pleMsg = c.ple_message || c.ple_error || "";
  const pleEl = $("#pleMessage");
  if (pleEl) {
    pleEl.hidden = !pleMsg;
    pleEl.textContent = pleMsg;
    pleEl.style.color = c.ple_error ? "var(--hs-error, #c62828)" : "";
  }
  const pleBox = $("#pleSplit");
  if (pleBox && role === "master") {
    if (c.ple_enabled && typeof c.ple_count === "number") pleBox.checked = true;
  }
  renderTransfer(c);
}
function estimatePlans(peers, total) {
  if (!peers.length) return [];
  const reserve = 3, available = Math.max(peers.length, total - reserve);
  const counts = peers.map(() => 1);
  let left = available - peers.length;
  while (left-- > 0) counts[counts.indexOf(Math.min(...counts))]++;
  let cur = 0;
  return peers.map((p, i) => { const start = cur, end = start + counts[i] - 1; cur = end + 1; return { name: p.name || p.address, start, end, count: counts[i] }; });
}
function renderTransfer(c) {
  const p = Math.max(0, Math.min(1, c.transfer_progress || 0));
  $("#transferFill").style.width = (p * 100).toFixed(1) + "%";
  $("#transferText").textContent = c.transfer_message || "";
  $("#localTransfer").textContent = c.transfer_error ? `错误: ${c.transfer_error}` : (c.transfer_message || "—");
}
$$("#roleSwitch button").forEach(b => b.addEventListener("click", () => {
  roleDraft = b.dataset.role;
  $("#joinHostWrap").hidden = roleDraft !== "worker";
  $("#joinCodeWrap").hidden = roleDraft !== "worker";
  $$("#roleSwitch button").forEach(x => x.classList.toggle("active", x === b));
}));
$("#clusterStart").addEventListener("click", async () => {
  try {
    if (roleDraft === "master") {
      await api("/api/cluster/master", { method: "POST", body: JSON.stringify({ group: $("#clusterGroup").value, port: Number($("#clusterPort").value) }) });
      toast("协同组已创建");
    } else if (roleDraft === "worker") {
      await api("/api/cluster/worker", { method: "POST", body: JSON.stringify({ host: $("#joinHost").value.trim(), port: Number($("#clusterPort").value), code: $("#joinCode").value.trim() }) });
      toast("已连接主设备");
    } else { await api("/api/cluster/stop", { method: "POST", body: "{}" }); }
    await refreshState();
  } catch (e) { toast(e.message); }
});
$("#clusterDiscover").addEventListener("click", async () => {
  try { const r = await api("/api/cluster/discover", { method: "POST", body: "{}" }); toast(`发现 ${r.found?.length || 0} 台设备`); await refreshState(); }
  catch (e) { toast(e.message); }
});
$("#clusterStop").addEventListener("click", async () => { try { await api("/api/cluster/stop", { method: "POST", body: "{}" }); toast("已停止组网"); await refreshState(); } catch (e) { toast(e.message); } });
$("#startInference").addEventListener("click", async () => {
  try {
    const ple = !!($("#pleSplit") && $("#pleSplit").checked);
    await api("/api/cluster/start", { method: "POST", body: JSON.stringify({ total_layers: Number($("#totalLayers").value) || 24, ple }) });
    toast(ple ? "已下发协同推理计划（PLE 词表拆分）" : "已下发协同推理计划");
    setTimeout(refreshState, 1500);
  }
  catch (e) { toast(e.message); }
});
$("#stopInference").addEventListener("click", async () => { try { await api("/api/cluster/stop-inference", { method: "POST", body: "{}" }); toast("已停止推理"); await refreshState(); } catch (e) { toast(e.message); } });
$("#distributeModel").addEventListener("click", async () => { try { toast("开始分发完整模型…"); await api("/api/cluster/distribute", { method: "POST", body: "{}" }); toast("模型分发完成"); await refreshState(); } catch (e) { toast("分发失败: " + e.message); } });
$("#distributeShard").addEventListener("click", async () => {
  try {
    const split = Number($("#masterSplit").value) || Number($("#totalLayers").value) - 3;
    toast("开始分发按层分片…");
    await api("/api/cluster/distribute-shard", { method: "POST", body: JSON.stringify({ split }) });
    toast("分片分发完成"); await refreshState();
  } catch (e) { toast("分片分发失败: " + e.message); }
});
$("#totalLayers").addEventListener("input", () => renderCluster(state?.cluster || {}));

function renderWorker(w) {
  const c = state?.cluster || {};
  $("#localRole").textContent = c.role === "master" ? "主设备" : c.role === "worker" ? "副设备" : "未组网";
  $("#localEngine").textContent = w.running ? "运行中" : (c.role === "none" ? "未运行" : "等待调度");
  $("#localLayers").textContent = w.running ? `${w.start} .. ${w.end}` : "—";
  $("#localTransfer").textContent = c.transfer_message || "—";
  $("#workerLog").textContent = (w.logs || []).slice(-14).join("\n") || "（暂无 worker 日志）";
}

// ------------------------------------------------------------------ remote connection
let remoteBusy = false;
let remoteListSig = "";
let remoteActiveSig = "";

function remoteSaved(key, fallback) {
  try { const v = localStorage.getItem(key); return v === null ? fallback : v; } catch { return fallback; }
}
function remoteDefaults(r) {
  r = r || {};
  const portEl = $("#remotePort"), tokenEl = $("#remoteToken");
  if (!portEl || !tokenEl) return;
  if (!portEl.value) portEl.value = String(remoteSaved("horn.remote.port", r.default_port || 8765));
  if (!tokenEl.value) tokenEl.value = remoteSaved("horn.remote.token", r.default_token || "");
}
function remoteStateChip(m) {
  if (m.missing) return `<span class="hs-remote-state error">文件不可用</span>`;
  return m.state === "serving" ? `<span class="hs-remote-state on">共享中</span>` : `<span class="hs-remote-state">未共享</span>`;
}
function remoteModelHTML(m) {
  const serving = m.state === "serving";
  const busy = remoteBusy ? " disabled" : "";
  const splitTitle = m.shard_count > 1 ? "已经是多分片 GGUF，无需拆分" : (m.missing ? "模型文件不可用" : "拆分为 llama.cpp 兼容的单文件分片");
  const splitDisabled = (m.shard_count > 1 || m.missing) ? ` disabled title="${splitTitle}"` : ` title="${splitTitle}"`;
  return `<div class="hs-remote-model${serving ? " serving" : ""}${m.missing ? " missing" : ""}">
    <div class="hs-remote-icon"><span class="material-symbols-rounded">${serving ? "podcasts" : "deployed_code"}</span></div>
    <div class="hs-remote-info">
      <div class="hs-remote-name">${esc(m.display_name || m.name || "GGUF")}<span class="chip">${esc(m.arch || "unknown")}</span></div>
      <div class="hs-remote-meta">
        ${remoteStateChip(m)}
        <span class="chip">${fmtSize(m.size)}</span>
        <span class="chip">${m.shard_count || 0} 分片</span>
        ${m.total_size && m.total_size !== m.size ? `<span class="chip">共 ${fmtSize(m.total_size)}</span>` : ""}
      </div>
      <div class="hs-remote-path" title="${esc(m.path || "")}">${esc(m.name || "")} · ${esc(m.path || "")}</div>
    </div>
    <div class="hs-remote-actions">
      ${serving
        ? `<button class="btn btn-tonal btn-sm" data-rstop="${esc(m.id)}"${busy}>停止</button>`
        : `<button class="btn btn-filled btn-sm" data-rstart="${esc(m.id)}"${busy}${m.missing ? " disabled" : ""}>开始</button>`}
      <button class="btn btn-outlined btn-sm" data-rsplit="${esc(m.id)}"${busy}${splitDisabled}>拆片</button>
      <button class="btn btn-text btn-sm" data-rremove="${esc(m.id)}"${busy}>移除</button>
    </div>
  </div>`;
}
function remoteActiveHTML(a) {
  const shards = a.shards || [];
  const qr = `/api/remote/qr?scale=6&border=2&data=${encodeURIComponent(a.base_url || "")}`;
  return `<div class="hs-remote-active">
    <div class="hs-remote-address">
      <div style="min-width:0">
        <div class="label-small hs-muted">连接地址</div>
        <div class="hs-remote-base">${esc(a.base_url || "")}</div>
      </div>
      <button class="btn btn-tonal btn-sm" data-rcopy="${esc(a.base_url || "")}"><span class="material-symbols-rounded">content_copy</span>复制</button>
    </div>
    <div class="hs-remote-connect">
      <div class="hs-remote-qr"><img src="${qr}" alt="连接地址二维码"></div>
      <div class="hs-remote-facts">
        <div class="hs-kv"><span>模型</span><b>${esc(a.display_name || "")}</b></div>
        <div class="hs-kv"><span>架构</span><b>${esc(a.arch || "unknown")}</b></div>
        <div class="hs-kv"><span>端口</span><b>${a.port ?? "—"}</b></div>
        <div class="hs-kv"><span>Token</span><b>${a.token ? esc(a.token) : "未启用"}</b></div>
        <div class="hs-kv"><span>分片</span><b>${a.shard_count || shards.length}</b></div>
        <div class="hs-kv"><span>LAN IP</span><b>${esc((a.lan_ips || []).join(" / "))}</b></div>
      </div>
    </div>
    <div class="hs-remote-manifest">
      <div class="label-small hs-muted">Manifest</div>
      <div class="hs-remote-url">${esc(a.manifest_url || "")}</div>
      <button class="btn btn-text btn-sm" data-rcopy="${esc(a.manifest_url || "")}"><span class="material-symbols-rounded">content_copy</span>复制清单地址</button>
    </div>
    <div class="hs-divider"></div>
    <div class="title-small">分片 URL（HTTP Range，支持 200 / 206 / 416）</div>
    <div class="hs-remote-shards">${shards.length ? shards.map(s => `
      <div class="hs-remote-shard">
        <div class="hs-remote-shard-top"><b>#${s.index}</b><span>${esc(s.name)}</span><span class="hs-muted">${fmtSize(s.size)}</span></div>
        <div class="hs-remote-url">${esc(s.url)}</div>
        <button class="icon-btn" title="复制分片地址" data-rcopy="${esc(s.url)}"><span class="material-symbols-rounded">content_copy</span></button>
      </div>`).join("") : `<div class="body-small hs-muted">正在解析分片…</div>`}</div>
    <div class="hs-button-row">
      <button class="btn btn-outlined btn-sm" data-rcopyall><span class="material-symbols-rounded">content_copy</span>复制全部地址</button>
      <button class="btn btn-tonal btn-sm" data-rastop><span class="material-symbols-rounded">stop_circle</span>停止共享</button>
    </div>
    <div class="hs-note">手机与 PC 需在同一 Wi-Fi；若手机打不开地址，请检查 Windows 防火墙是否放行 TCP ${a.port ?? ""}。</div>
  </div>`;
}
function remoteCopyText(text) {
  const value = String(text || "");
  navigator.clipboard.writeText(value).then(() => toast("已复制")).catch(() => toast(value));
}
function bindRemoteModelActions(models) {
  $$("#remoteModelList [data-rstart]").forEach(b => b.addEventListener("click", () => remoteStart(models, b.dataset.rstart)));
  $$("#remoteModelList [data-rstop]").forEach(b => b.addEventListener("click", () => remoteStopNow()));
  $$("#remoteModelList [data-rsplit]").forEach(b => b.addEventListener("click", () => remoteSplit(models, b.dataset.rsplit)));
  $$("#remoteModelList [data-rremove]").forEach(b => b.addEventListener("click", () => remoteRemove(models, b.dataset.rremove)));
}
function bindRemoteActiveActions(a) {
  if (!a) return;
  $$("#remoteActive [data-rcopy]").forEach(b => b.addEventListener("click", () => remoteCopyText(b.dataset.rcopy)));
  $$("#remoteActive [data-rastop]").forEach(b => b.addEventListener("click", () => remoteStopNow()));
  const all = $("#remoteActive [data-rcopyall]");
  if (all) all.addEventListener("click", () => {
    const lines = [a.base_url || "", a.manifest_url || ""].concat((a.shards || []).map(s => `${s.index}\t${s.name}\t${s.url}`));
    remoteCopyText(lines.join("\n"));
  });
}
function renderRemote(r) {
  r = r || {};
  state.remote = r;
  remoteDefaults(r);
  const models = r.models || [];
  const active = r.active || null;
  const split = r.split || null;
  const listSig = JSON.stringify(models) + "|" + (split ? `${split.model_id}:${split.progress}:${split.message}` : "") + "|" + remoteBusy;
  if (listSig !== remoteListSig) {
    remoteListSig = listSig;
    const box = $("#remoteModelList");
    if (box) {
      box.innerHTML = models.map(remoteModelHTML).join("");
      bindRemoteModelActions(models);
    }
    if ($("#remoteEmpty")) $("#remoteEmpty").hidden = models.length > 0;
  }
  const activeSig = JSON.stringify(active) + "|" + remoteBusy;
  if (activeSig !== remoteActiveSig) {
    remoteActiveSig = activeSig;
    const box = $("#remoteActive");
    if (box) box.innerHTML = active ? remoteActiveHTML(active)
      : `<div class="hs-empty"><span class="material-symbols-rounded">phonelink_off</span><div class="body-small hs-muted">开始共享后这里会显示连接地址、二维码与每个分片的 URL。</div></div>`;
    if (active) bindRemoteActiveActions(active);
  }
  const msg = $("#remoteMessage");
  if (msg) {
    if (split) msg.textContent = `正在拆分 ${split.display_name || ""}：${split.message || "处理中…"} ${Math.round((split.progress || 0) * 100)}%`;
    else if (remoteBusy) msg.textContent = "正在处理…";
    else if (active) msg.textContent = `共享中：${active.base_url} · ${active.shard_count} 个分片 · 端口 ${active.port}${active.token ? " · Token 已启用" : " · 无 Token"}`;
    else msg.textContent = "尚未开始共享。点击模型卡片上的「开始」按钮。";
  }
}
async function remoteStart(models, id) {
  if (remoteBusy) return;
  const m = models.find(x => x.id === id);
  if (!m) return;
  const active = state?.remote?.active;
  if (active && active.id !== id && !confirm("当前有模型正在共享，开始新模型会停止当前共享，继续？")) return;
  if (m.missing) { toast("模型文件不可用，无法共享"); return; }
  const port = Number($("#remotePort")?.value || 0);
  const token = String($("#remoteToken")?.value || "").trim();
  try { localStorage.setItem("horn.remote.port", String(port || 8765)); localStorage.setItem("horn.remote.token", token); } catch {}
  remoteBusy = true; remoteListSig = remoteActiveSig = ""; renderRemote(state.remote || {});
  try {
    const r = await api("/api/remote/start", { method: "POST", body: JSON.stringify({ id, port, token }) });
    toast(r.port_fallback ? `端口被占用，已改用 ${r.port}` : `已开始共享：${r.base_url}`);
    await refreshState();
  } catch (e) { toast("开始共享失败: " + e.message); }
  finally { remoteBusy = false; remoteListSig = remoteActiveSig = ""; renderRemote(state.remote || {}); }
}
async function remoteStopNow() {
  if (remoteBusy) return;
  remoteBusy = true; remoteListSig = remoteActiveSig = ""; renderRemote(state.remote || {});
  try { await api("/api/remote/stop", { method: "POST", body: "{}" }); toast("已停止远程共享"); await refreshState(); }
  catch (e) { toast("停止失败: " + e.message); }
  finally { remoteBusy = false; remoteListSig = remoteActiveSig = ""; renderRemote(state.remote || {}); }
}
async function remoteRemove(models, id) {
  if (remoteBusy) return;
  const m = models.find(x => x.id === id);
  if (!m) return;
  if (!confirm(`从远程共享列表移除「${m.display_name || m.name}」？不会删除磁盘文件。`)) return;
  remoteBusy = true; remoteListSig = ""; renderRemote(state.remote || {});
  try { await api("/api/remote/remove", { method: "POST", body: JSON.stringify({ id }) }); toast("已移除"); await refreshState(); }
  catch (e) { toast("移除失败: " + e.message); }
  finally { remoteBusy = false; remoteListSig = remoteActiveSig = ""; renderRemote(state.remote || {}); }
}
async function remoteSplit(models, id) {
  if (remoteBusy) return;
  const m = models.find(x => x.id === id);
  if (!m) return;
  if ((m.shard_count || 1) > 1) { toast("该模型已经是多分片 GGUF，无需拆分"); return; }
  if (m.missing) { toast("模型文件不可用"); return; }
  const mbRaw = prompt("每个分片的目标大小（MB，建议 2048）：", "2048");
  if (!mbRaw) return;
  const mb = Number(mbRaw);
  if (!Number.isFinite(mb) || mb < 1) { toast("目标大小不合法"); return; }
  const path = String(m.path || "");
  const sep = Math.max(path.lastIndexOf("\\"), path.lastIndexOf("/"));
  const parent = sep > 0 ? path.slice(0, sep) : "";
  const stem = String(m.name || "model").replace(/\.gguf$/i, "").replace(/-\d{5}-of-\d{5}$/i, "");
  const out = prompt("输出目录（必须为空或不存在，不会修改原文件）：", (parent ? parent + "\\" : "") + stem + "-split");
  if (!out) return;
  remoteBusy = true; remoteListSig = remoteActiveSig = ""; renderRemote(state.remote || {});
  toast("正在拆分，大模型可能需要数分钟…");
  try {
    const r = await api("/api/remote/split", { method: "POST", body: JSON.stringify({ id, shard_mb: mb, out_dir: out }) });
    toast(r.model ? `拆分完成：${r.shard_count} 个分片，已加入共享列表` : `拆分完成：${r.shard_count} 个分片（自动登记失败，请手动添加第一片）`);
    await refreshState();
  } catch (e) { toast("拆分失败: " + e.message); }
  finally { remoteBusy = false; remoteListSig = remoteActiveSig = ""; renderRemote(state.remote || {}); }
}
async function remoteAddPaths(paths) {
  const body = paths.length === 1 ? { path: paths[0] } : { paths };
  try {
    const r = await api("/api/remote/add", { method: "POST", body: JSON.stringify(body) });
    const added = r.models || (r.model ? [r.model] : []);
    const errs = r.errors || [];
    if (added.length) toast(added.length > 1 ? `已添加 ${added.length} 个模型` : `已添加 ${added[0].display_name || added[0].name}`);
    if (errs.length) toast(`部分失败：${errs[0].error || ""}`);
    remoteListSig = ""; await refreshState();
  } catch (e) { toast("添加失败: " + e.message); }
}
async function remotePickFile() {
  if (remoteBusy) return;
  remoteBusy = true; remoteListSig = remoteActiveSig = ""; renderRemote(state.remote || {});
  try {
    const r = await api("/api/remote/pick-file", { method: "POST", body: "{}" });
    const paths = (r.paths || []).filter(Boolean);
    if (!paths.length) { toast("未选择文件"); return; }
    await remoteAddPaths(paths);
  } catch (e) { toast("打开文件选择框失败: " + e.message); }
  finally { remoteBusy = false; remoteListSig = remoteActiveSig = ""; renderRemote(state.remote || {}); }
}
$("#remotePort")?.addEventListener("input", () => { try { localStorage.setItem("horn.remote.port", $("#remotePort").value); } catch {} });
$("#remoteToken")?.addEventListener("input", () => { try { localStorage.setItem("horn.remote.token", $("#remoteToken").value); } catch {} });
$("#remoteRefresh")?.addEventListener("click", () => refreshState().then(() => toast("状态已刷新")));
$("#remoteAddFile")?.addEventListener("click", remotePickFile);
$("#remoteAddPath")?.addEventListener("click", async () => {
  const raw = prompt("输入 GGUF 绝对路径（分片模型选第一片；多个路径用分号分隔）：", "F:\\Diskinfer\\models\\");
  if (!raw) return;
  const paths = raw.split(";").map(s => s.trim()).filter(Boolean);
  if (paths.length) await remoteAddPaths(paths);
});
(function setupRemoteDropHint() {
  const pageEl = $("#page-remote");
  if (!pageEl) return;
  pageEl.addEventListener("dragover", (ev) => { ev.preventDefault(); });
  pageEl.addEventListener("drop", (ev) => {
    ev.preventDefault();
    toast("浏览器拖拽只能拿到文件名/大小，无法直接共享；请使用「选择 GGUF 文件」按钮。");
  });
})();

// ------------------------------------------------------------------ config
let lastConfig = {};
function applyConfig(cfg) {
  lastConfig = cfg || {};
  $("#apiBase").value = `http://127.0.0.1:${cfg.web_port || 8765}`;
  $("#apiKey").value = cfg.api_key || "";
  $("#apiEnabled").checked = !!cfg.api_enabled;
  $("#apiLan").checked = !!cfg.api_lan;
  const c = cfg.cluster || {};
  $("#clusterGroup").value = c.group_name || "Horn Studio 集群";
  $("#clusterPort").value = c.control_port || 3249;
  $("#setModelDir").value = cfg.model_dir || "";
  $("#setEnginePath").value = cfg.engine_path || "";
  $("#setCtx").value = cfg.context ?? 2048;
  $("#setUbatch").value = cfg.ubatch ?? 128;
  $("#setThreads").value = cfg.threads ?? 8;
  $("#setArena").value = cfg.arena_mb ?? 0;
  $("#setMaxTokens").value = cfg.max_tokens ?? 512;
  $("#setTemp").value = cfg.temperature ?? 0.7;
  $("#setTemplate").checked = cfg.use_chat_template !== false;
  $("#setSystemPrompt").value = cfg.system_prompt || "";
  if ($("#chatTemp")) $("#chatTemp").value = cfg.temperature ?? 0.7;
  if ($("#chatMaxTokens")) $("#chatMaxTokens").value = cfg.max_tokens ?? 512;
  $("#cfgPath").textContent = cfg.config_path || "config.json";
}
async function patchConfig(patch) {
  await api("/api/config", { method: "POST", body: JSON.stringify(patch) });
  toast("设置已保存"); await refreshState();
}
$("#savePaths").addEventListener("click", () => patchConfig({ model_dir: $("#setModelDir").value, engine_path: $("#setEnginePath").value, onboarding_done: true }));
$("#saveInference").addEventListener("click", () => patchConfig({
  context: Number($("#setCtx").value), ubatch: Number($("#setUbatch").value),
  threads: Number($("#setThreads").value), arena_mb: Number($("#setArena").value),
  max_tokens: Number($("#setMaxTokens").value), temperature: Number($("#setTemp").value),
  use_chat_template: $("#setTemplate").checked, system_prompt: $("#setSystemPrompt").value,
}));
$("#saveApi").addEventListener("click", () => patchConfig({
  web_port: Number(state?.config?.web_port || 8765), api_key: $("#apiKey").value,
  api_enabled: $("#apiEnabled").checked, api_lan: $("#apiLan").checked,
}));
// ------------------------------------------------------------------ New API gateway
let gatewayLoaded = 0;
async function gatewayCall(path, body = {}) {
  const r = await api(path, { method: "POST", body: JSON.stringify(body) });
  if (r.gateway) renderGateway(r.gateway);
  return r;
}
function renderGateway(g) {
  if (!g) return;
  state.gateway = g;
  $("#gwStatus").textContent = g.running ? "运行中" : (g.enabled ? "已停止" : "未运行");
  $("#gwAdmin").textContent = g.admin?.configured ? `管理员 ${g.admin.username}` : "管理员未初始化";
  $("#gwPort").value = g.port || 3001;
  const m = state.selected || {};
  $("#gwLocalModel").value = m.name || "未选择模型";
  if (g.running && page === "api" && Date.now() - gatewayLoaded > 5000) {
    gatewayLoaded = Date.now();
    loadGatewayManage();
  }
}
async function loadGatewayManage() {
  try {
    const [c, t] = await Promise.all([api("/api/gateway/channels"), api("/api/gateway/tokens")]);
    renderChannels(c.channels || []); renderTokens(t.tokens || []);
  } catch (e) { $("#channelList").innerHTML = `<div class="body-small hs-muted">${esc(e.message)}</div>`; }
}
function renderChannels(items) {
  $("#channelList").innerHTML = items.length ? items.map(c => `<div class="hs-manage-row"><div class="grow"><div class="name">${esc(c.name || "渠道")}</div><div class="meta">type=${esc(c.type)} · ${esc(c.models || "")} · ${esc(c.base_url || "")}</div></div><button class="icon-btn" data-ch-del="${esc(c.id)}"><span class="material-symbols-rounded">delete</span></button></div>`).join("") : `<div class="body-small hs-muted">还没有上游渠道</div>`;
  $$("#channelList [data-ch-del]").forEach(b => b.addEventListener("click", async () => { if (!confirm("删除这个渠道？")) return; try { await gatewayCall("/api/gateway/channel", { delete: true, id: Number(b.dataset.chDel) }); loadGatewayManage(); } catch (e) { toast(e.message); } }));
}
function renderTokens(items) {
  $("#tokenList").innerHTML = items.length ? items.map(t => `<div class="hs-manage-row"><div class="grow"><div class="name">${esc(t.name || "Token")}</div><div class="meta">${t.unlimited_quota ? "无限额度" : "剩余 " + (t.remain_quota || 0)} · ${esc(t.group || "default")}</div><div class="meta" style="font-family:monospace">${esc(t.key || "")}</div></div><button class="icon-btn" title="复制完整 Key" data-copy-key="${esc(t.key || "")}"><span class="material-symbols-rounded">content_copy</span></button><button class="icon-btn" data-tok-del="${esc(t.id)}"><span class="material-symbols-rounded">delete</span></button></div>`).join("") : `<div class="body-small hs-muted">还没有 Token</div>`;
  $$("#tokenList [data-copy-key]").forEach(b => b.addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(b.dataset.copyKey); toast("Token Key 已复制"); }
    catch { toast("Key: " + b.dataset.copyKey); }
  }));
  $$("#tokenList [data-tok-del]").forEach(b => b.addEventListener("click", async () => { if (!confirm("删除这个 Token？")) return; try { await gatewayCall("/api/gateway/token", { delete: true, id: Number(b.dataset.tokDel) }); loadGatewayManage(); } catch (e) { toast(e.message); } }));
}
$("#gwStart")?.addEventListener("click", async () => { try { toast("启动 New API…"); const r = await gatewayCall("/api/gateway/start"); toast(r.gateway?.running ? "New API 已启动" : "启动完成"); await refreshState(); } catch (e) { toast("启动失败: " + e.message); } });
$("#gwStop")?.addEventListener("click", async () => { try { await gatewayCall("/api/gateway/stop"); toast("New API 已停止"); await refreshState(); } catch (e) { toast(e.message); } });
$("#gwSetup")?.addEventListener("click", async () => { try { const r = await gatewayCall("/api/gateway/setup"); toast("管理员已就绪: " + (r.admin?.username || "")); loadGatewayManage(); } catch (e) { toast("初始化失败: " + e.message); } });
$("#gwSyncLocal")?.addEventListener("click", async () => { try { await gatewayCall("/api/gateway/sync-local"); toast("本地引擎渠道已同步"); loadGatewayManage(); } catch (e) { toast(e.message); } });
$("#gwSelfUse")?.addEventListener("click", async () => { try { await gatewayCall("/api/gateway/self-use", { enabled: true }); toast("已开启自用模式（免模型倍率）"); } catch (e) { toast(e.message); } });
$("#addChannel")?.addEventListener("click", async () => {
  try {
    await gatewayCall("/api/gateway/channel", { name: $("#chName").value, type: Number($("#chType").value), base_url: $("#chBase").value, key: $("#chKey").value, models: $("#chModels").value, group: $("#chGroup").value, priority: Number($("#chPriority").value) });
    toast("渠道已添加"); loadGatewayManage();
  } catch (e) { toast(e.message); }
});
$("#addToken")?.addEventListener("click", async () => {
  try {
    const r = await gatewayCall("/api/gateway/token", { name: $("#tokName").value, remain_quota: Number($("#tokQuota").value), unlimited: $("#tokUnlimited").checked, model_limits: $("#tokModels").value, group: $("#tokGroup").value, allow_ips: $("#tokIps").value });
    toast("Token 已创建"); loadGatewayManage();
  } catch (e) { toast(e.message); }
});
$("#scanFromSettings").addEventListener("click", async () => { try { await api("/api/models/scan", { method: "POST", body: "{}" }); toast("扫描完成"); await refreshState(); } catch (e) { toast(e.message); } });
$("#quickModelDir")?.addEventListener("click", async () => { try { await api("/api/models/open-dir", { method: "POST", body: "{}" }); } catch (e) { toast(e.message); } });
$("#quickApiPage")?.addEventListener("click", () => switchPage("api"));
$("#quickTerminalPage")?.addEventListener("click", () => switchPage("terminal"));
$("#quickCopyConfig")?.addEventListener("click", async () => { try { await navigator.clipboard.writeText(state?.config?.config_path || ""); toast("配置路径已复制"); } catch { toast(state?.config?.config_path || ""); } });

// ------------------------------------------------------------------ terminal / market
function renderTerminalMetrics(data = state) {
  if (!data) return;
  const e = data.engine || {}, c = data.cluster || {};
  $("#termEngine").textContent = e.running ? "运行中" : "未运行";
  $("#termPort").textContent = e.running ? String(e.port) : "—";
  $("#termCluster").textContent = c.role === "none" ? "未组网" : (c.role === "master" ? "主设备" : "副设备");
  $("#termPeers").textContent = String((c.peers || []).length);
  $("#termTokens").textContent = $("#chatTokens")?.textContent || "0";
  $("#termSpeed").textContent = $("#chatSpeed")?.textContent || "—";
}
$("#termRefresh")?.addEventListener("click", async () => { await refreshState(); toast("状态已刷新"); });
$("#termClear")?.addEventListener("click", () => { $("#terminalView").textContent = ""; });
$("#marketSearchBtn")?.addEventListener("click", () => searchMarket());
$("#marketSearch")?.addEventListener("keydown", (e) => { if (e.key === "Enter") searchMarket(); });
$("#marketOpenDir")?.addEventListener("click", () => toast("模型目录: " + (state?.config?.model_dir || "")));
$("#marketSource")?.addEventListener("change", () => searchMarket());
$("#marketQuant")?.addEventListener("change", () => searchMarket());
$("#marketSort")?.addEventListener("change", () => searchMarket());
async function searchMarket() {
  const q = ($("#marketSearch").value || "").trim();
  if (!q) return toast("请输入关键词");
  const src = $("#marketSource").value;
  $("#marketResults").innerHTML = `<div class="hs-empty"><span class="material-symbols-rounded">hourglass_top</span><div class="body-small hs-muted">正在查询 ${esc(src)}…</div></div>`;
  try {
    const quant = $("#marketQuant")?.value || "";
    const sort = $("#marketSort")?.value || "downloads";
    const r = await api(`/api/market/search?source=${encodeURIComponent(src)}&q=${encodeURIComponent(q)}&quant=${encodeURIComponent(quant)}&sort=${encodeURIComponent(sort)}`);
    renderMarket(r.results || []);
  } catch (e) {
    $("#marketResults").innerHTML = `<div class="hs-empty"><span class="material-symbols-rounded">error</span><div class="body-small hs-muted">${esc(e.message)}</div></div>`;
  }
}
function renderMarket(items) {
  if (!items.length) { $("#marketResults").innerHTML = `<div class="hs-empty"><span class="material-symbols-rounded">search_off</span><div class="body-small hs-muted">没有结果</div></div>`; return; }
  $("#marketResults").innerHTML = items.map((m, i) => `
    <div class="hs-market-card">
      <div class="name">${esc(m.name || m.id || "模型")}</div>
      <div class="meta">${(m.tags || []).slice(0,4).map(t => `<span class="chip">${esc(t)}</span>`).join("")}</div>
      <div class="desc">${esc(m.description || "")}</div>
      <div class="body-small hs-muted">${fmtSize(m.size || 0)} · ${esc(m.source || $("#marketSource").value)}</div>
      <div class="actions"><button class="btn btn-filled btn-sm" data-dl="${i}"><span class="material-symbols-rounded">download</span>下载</button>
      <button class="btn btn-text btn-sm" data-open="${i}">详情</button></div>
    </div>`).join("");
  $$("#marketResults [data-dl]").forEach(b => b.addEventListener("click", () => downloadMarket(items[Number(b.dataset.dl)])));
  $$("#marketResults [data-open]").forEach(b => b.addEventListener("click", () => showMarketFiles(items[Number(b.dataset.open)])));
}
async function showMarketFiles(item) {
  $("#marketDetail").style.display = "block";
  $("#marketDetailTitle").textContent = item.name || item.repo || "模型详情";
  $("#marketDetailMeta").textContent = `${item.repo || ""} · ${item.downloads || 0} 次下载`;
  $("#marketFileList").innerHTML = `<div class="body-small hs-muted">正在读取文件列表…</div>`;
  try {
    const r = await api(`/api/market/files?source=${encodeURIComponent(item.source)}&repo=${encodeURIComponent(item.repo || item.id)}`);
    const files = r.files || [];
    if (!files.length) { $("#marketFileList").innerHTML = `<div class="body-small hs-muted">没有可下载的 GGUF 文件</div>`; return; }
    $("#marketFileList").innerHTML = files.map((f, i) => `<div class="hs-download-row"><div class="info"><div class="name">${esc(f.filename)}</div><div class="body-small hs-muted">${fmtSize(f.size || 0)}${f.sha256 ? " · SHA-256 已提供" : ""}</div></div><button class="btn btn-filled btn-sm" data-file="${i}">下载</button></div>`).join("");
    $$("#marketFileList [data-file]").forEach(b => b.addEventListener("click", () => downloadMarket({ ...item, filename: files[Number(b.dataset.file)].filename, download_url: files[Number(b.dataset.file)].url, size: files[Number(b.dataset.file)].size })));
  } catch (e) { $("#marketFileList").innerHTML = `<div class="body-small hs-muted">${esc(e.message)}</div>`; }
}
$("#marketDetailClose")?.addEventListener("click", () => { $("#marketDetail").style.display = "none"; });
async function downloadMarket(item) {
  try {
    const r = await api("/api/market/download", { method: "POST", body: JSON.stringify(item) });
    toast("已加入下载队列"); renderDownloads(r.downloads || []);
  } catch (e) { toast("下载失败: " + e.message); }
}
function renderDownloads(items) {
  const box = $("#downloadQueue");
  if (!items?.length) { box.innerHTML = `<div class="body-small hs-muted">暂无下载任务</div>`; return; }
  box.innerHTML = items.map(d => `<div class="hs-download-row"><div class="info"><div class="name">${esc(d.name)}</div><div class="bar"><div style="width:${Math.round((d.progress||0)*100)}%"></div></div><div class="body-small hs-muted">${esc(d.status || "")} ${d.error ? "· " + esc(d.error) : ""}</div></div><button class="icon-btn" data-cancel="${esc(d.id)}"><span class="material-symbols-rounded">close</span></button></div>`).join("");
  $$("#downloadQueue [data-cancel]").forEach(b => b.addEventListener("click", async () => { try { await api("/api/market/cancel", { method: "POST", body: JSON.stringify({ id: b.dataset.cancel }) }); await refreshDownloads(); } catch (e) { toast(e.message); } }));
}
async function refreshDownloads() { try { const r = await api("/api/market/downloads"); renderDownloads(r.downloads || []); } catch {} }

// ------------------------------------------------------------------ logs
$("#logToggle").addEventListener("click", () => $("#logDrawer").classList.toggle("open"));
$("#logClose").addEventListener("click", () => $("#logDrawer").classList.remove("open"));
async function pollLogs() {
  try {
    const r = await api(`/api/logs?since=${logSeq}`);
    if (r.logs?.length) {
      logSeq = r.logs[r.logs.length - 1].id;
      const view = $("#logView");
      const block = r.logs.map(x => `[${x.stream}] ${x.text}`).join("\n") + "\n";
      view.textContent += block;
      view.scrollTop = view.scrollHeight;
      const term = $("#terminalView");
      if (term) { term.textContent += block; if ($("#termAutoscroll")?.checked) term.scrollTop = term.scrollHeight; }
      if (view.textContent.length > 120000) view.textContent = view.textContent.slice(-90000);
    }
  } catch {}
  setTimeout(pollLogs, 1200);
}

// ------------------------------------------------------------------ boot
(async function boot() {
  const stored = localStorage.getItem("horn.page");
  switchPage(stored || "models");
  try { await refreshState(); } catch (e) { toast(e.message); }
  if (state?.config && state.config.onboarding_done === false) {
    switchPage("settings");
    toast("首次启动：请在「设置」里确认模型目录，保存后生效");
  }
  renderSessions(); renderMessages(); renderChatHeader();
  pollLogs(); schedulePoll();
})();
// ------------------------------------------------------------------ i18n resource packs
let langMap = {};
const queryLang = new URLSearchParams(location.search).get("lang");
if (queryLang && ["zh-CN", "en", "zh-TW"].includes(queryLang)) localStorage.setItem("horn.lang", queryLang);
let langCode = localStorage.getItem("horn.lang") || "zh-CN";
function tr(text) { return langMap[String(text)] ?? text; }
function inSkip(node) {
  let el = node.nodeType === 1 ? node : node.parentElement;
  return !!(el && el.closest("[data-i18n-skip]"));
}
function translateNode(node) {
  if (!node || inSkip(node)) return;
  const raw = node.nodeValue || "";
  if (!raw || !/[\u4e00-\u9fff]/.test(raw)) return;
  const key = raw.trim();
  const val = langMap[key];
  if (!val) return;
  const lead = raw.match(/^\s*/)[0], trail = raw.match(/\s*$/)[0];
  node.nodeValue = lead + val + trail;
}
function translateAttrs(el) {
  if (!el || el.nodeType !== 1 || inSkip(el)) return;
  for (const attr of ["title", "placeholder", "aria-label"]) {
    const cur = el.getAttribute(attr);
    if (cur && langMap[cur.trim()]) el.setAttribute(attr, langMap[cur.trim()]);
  }
}
function translateDom(root = document.body) {
  if (!root || !Object.keys(langMap).length) return;
  if (root.nodeType === 3) { translateNode(root); return; }
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
  let n;
  while ((n = walker.nextNode())) {
    if (n.nodeType === 3) translateNode(n); else translateAttrs(n);
  }
}
function watchI18n() {
  let timer = 0;
  const queue = () => { clearTimeout(timer); timer = setTimeout(() => translateDom(document.body), 60); };
  new MutationObserver(queue).observe(document.body, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ["title", "placeholder", "aria-label"] });
}
async function loadLanguage(code) {
  langCode = code;
  localStorage.setItem("horn.lang", code);
  if (code === "zh-CN") { langMap = {}; return; }
  try {
    const r = await fetch(`/lang/${code}.json`, { cache: "no-store" });
    if (!r.ok) throw new Error("language pack not found");
    langMap = await r.json();
    translateDom(document.body);
    const title = document.querySelector("#pageTitle")?.textContent;
    if (title) document.title = tr(title) + " · diskinfer";
  } catch (e) {
    console.warn("language pack", e);
    langMap = {};
  }
}
$("#uiLang")?.addEventListener("change", (e) => {
  localStorage.setItem("horn.lang", e.target.value);
  location.reload();
});
window.addEventListener("DOMContentLoaded", async () => {
  const sel = $("#uiLang");
  if (sel) sel.value = langCode;
  await loadLanguage(langCode);
  watchI18n();
});

