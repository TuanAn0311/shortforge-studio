/* Studio extensions use the same draft and save/render actions as the main editor. */
const studio = { mascots: [], selected: 0, job: null, timer: null, controller: null, imageUrl: null, request: 0 };
studio.scenePageSize = 1;

function renderScenePagination() {
  const count=state.scriptDraft?.scenes?.length||0;
  const size=studio.scenePageSize || Math.max(1,count);
  const page=Math.floor(studio.selected/size);
  const pages=Math.max(1,Math.ceil(count/size));
  const start=page*size,end=Math.min(count,start+size);
  document.querySelectorAll('#scenesContainer .scene-card').forEach(card=>{
    const index=Number(card.dataset.idx);
    card.classList.toggle('scene-page-hidden',index<start||index>=end);
  });
  document.querySelector('[data-scenes-page-info]').textContent=count?`Cảnh ${start+1}–${end}/${count} · Trang ${page+1}/${pages}`:'Chưa có cảnh';
  document.getElementById('scenePageSize').value=String(studio.scenePageSize);
  document.querySelectorAll('[data-scene-page]').forEach(button=>{
    const previous=button.dataset.scenePage==='prev';
    button.disabled=!count || (previous?page===0:page>=pages-1);
    button.onclick=()=>selectStudioScene(previous?Math.max(0,start-size):Math.min(count-1,start+size),true);
  });
}

document.getElementById('scenePageSize').addEventListener('change',event=>{
  studio.scenePageSize=Number(event.target.value);
  renderScenePagination();
});
const studioTransitions = { none: "Cắt cảnh", whip_pan: "Whip Pan", zoom_blur: "Zoom Blur", slide_down: "Slide Down" };
const studioLayouts = ["figure", "card", "pills", "icons", "bignum", "bars", "steps", "compare", "checklist", "quote", "timeline", "ranking", "progress", "grid", "versus", "myth", "question", "bubble", "highlight"];
const layoutFields = {
  cycle: ["nodes", "center"], stack: ["tiers"], calendar: ["days", "marked", "label"],
  typewriter: ["text"], chapter: ["chapter", "title"],
  figure: [], icons: ["left", "right_label"], card: ["card.author", "card.handle", "card.text", "card.highlight", "card.footer"],
  pills: ["pills"], bignum: ["big", "unit", "caption"], bars: ["bars", "unit"], steps: ["steps"],
  compare: ["left.title", "left.items", "right.title", "right.items"], checklist: ["checks"], quote: ["quote", "who"],
  timeline: ["items"], ranking: ["items"], progress: ["value", "label"], grid: ["cells"], versus: ["a", "b"],
  myth: ["rows"], question: ["question", "answer"], bubble: ["text"], highlight: ["text", "mark"],
};
studioLayouts.push("cycle", "stack", "calendar", "typewriter", "chapter");
const studioLabels = { big: "Số lớn", unit: "Đơn vị", caption: "Chú thích", bars: "Thanh số liệu (nhãn | số, mỗi dòng một mục)",
  pills: "Nhãn (mỗi dòng một mục)", steps: "Các bước (mỗi dòng một bước)", checks: "Checklist (mỗi dòng một mục)",
  quote: "Trích dẫn", who: "Tác giả / nguồn", text: "Nội dung", mark: "Từ đánh dấu", question: "Câu hỏi", answer: "Trả lời",
  value: "Phần trăm (0–100)", label: "Nhãn", a: "Bên A", b: "Bên B", left: "Emoji bên trái", right_label: "Nhãn bên phải",
  cells: "Ô thông tin (chữ lớn | chú thích, mỗi dòng một ô)", rows: "Hiểu lầm | sự thật (mỗi dòng một cặp)",
  "left.title": "Tiêu đề cột trái", "right.title": "Tiêu đề cột phải", "left.items": "Ý bên trái (mỗi dòng một ý)",
  "right.items": "Ý bên phải (mỗi dòng một ý)", "card.author": "Tên tác giả", "card.handle": "Tài khoản", "card.text": "Nội dung thẻ",
  "card.highlight": "Cụm từ nhấn", "card.footer": "Chân thẻ" };

function studioOptions(values, current) {
  const entries = Array.isArray(values) ? values.map(v => [v, v]) : Object.entries(values);
  if (current && !entries.some(([v]) => v === current)) entries.push([current, current]);
  return entries.map(([v, label]) => `<option value="${escapeHtml(v)}" ${v === current ? "selected" : ""}>${escapeHtml(label)}</option>`).join("");
}

function mascotOptions(current) {
  return studioOptions(Object.fromEntries([["none", "Không có mascot"], ...studio.mascots.map(m => [m.id, m.name])]), current);
}

function loadStudioSettings(s, mascots) {
  studio.mascots = mascots;
  $("setRenderMode").value = s.render_mode || "visual";
  $("setDefaultMascot").innerHTML = mascotOptions(s.default_mascot);
  $("setTransition").innerHTML = studioOptions(studioTransitions, s.scene_transition || "none");
  $("setTransitionDuration").value = s.transition_duration ?? 0.24;
  $("setVideoEncoder").value = s.video_encoder || "libx264";
  $("setRenderWorkers").value = s.render_workers || 1;
  $("setExportSyncDir").value = s.export_sync_dir || "";
  $("setWebhookEnabled").checked = !!s.webhook_enabled;
  $("setWebhookKind").value = s.webhook_kind || "generic";
  $("setWebhookUrl").value = "";
  $("setWebhookUrl").placeholder = s.has_webhook_url ? "Đã lưu URL · để trống để giữ nguyên" : "https://...";
  $("setClearWebhook").checked = false;
  $("setPublicBaseUrl").value = s.public_base_url || "";
}

function studioSettingsPayload() {
  return { render_mode: $("setRenderMode").value, default_mascot: $("setDefaultMascot").value,
    scene_transition: $("setTransition").value, transition_duration: Number($("setTransitionDuration").value),
    video_encoder: $("setVideoEncoder").value, render_workers: Number($("setRenderWorkers").value),
    export_sync_dir: $("setExportSyncDir").value, webhook_enabled: $("setWebhookEnabled").checked,
    webhook_kind: $("setWebhookKind").value, webhook_url: $("setWebhookUrl").value,
    clear_webhook_url: $("setClearWebhook").checked, public_base_url: $("setPublicBaseUrl").value };
}

function newStudioScene() {
  return { visual: { emoji: "💡" }, keywords: ["Ý CHÍNH"], layout: "figure",
    mascot: state.scriptDraft?.mascot || state.settings?.default_mascot || "cu-thong-minh", mascot_pose: "talk_normal" };
}

function readStudioField(sc, key) {
  return key.split(".").reduce((value, part) => value?.[part], sc);
}

function layoutFieldText(sc, key) {
  const value = readStudioField(sc, key);
  if (key === "bars") return Array.isArray(value) ? value.map(row => Array.isArray(row) ? row.join(" | ") : "").join("\n") : "";
  const pairs = key === "cells" ? ["big", "small"] : key === "rows" ? ["myth", "fact"] : key === "items" && sc.layout === "timeline" ? ["when", "text"] : null;
  if (pairs && Array.isArray(value)) return value.map(row => pairs.map(k => row?.[k] || "").join(" | ")).join("\n");
  return Array.isArray(value) ? value.join("\n") : typeof value === "object" ? "" : String(value ?? "");
}

function studioField(sc, key, label) {
  const newLabels = { nodes: "Nút vòng lặp (mỗi dòng một nút, 2–4 nút)", center: "Chữ giữa vòng lặp", tiers: "Các tầng từ đáy lên (2–4 dòng)", days: "Nhãn ngày (1–7 dòng)", marked: "Ngày đánh dấu (chỉ số từ 0, cách nhau bằng dấu phẩy hoặc xuống dòng)", chapter: "Nhãn phần", title: "Tiêu đề phần (tối đa 40 ký tự)" };
  label ||= newLabels[key];
  return `<div class="field"><label>${escapeHtml(label || studioLabels[key] || key)}</label><textarea rows="2" data-studio-field="${escapeHtml(key)}">${escapeHtml(layoutFieldText(sc, key))}</textarea></div>`;
}

function studioSceneControls(sc, idx) {
  const mode = state.scriptDraft?.render_mode || state.settings?.render_mode || "visual";
  let result = `<div class="btn-row"><button type="button" class="btn secondary small" data-studio-preview="${idx}">Xem trước cảnh ${idx + 1}</button><label class="small">Chuyển cảnh <select data-studio-field="transition">${studioOptions({ "": "Theo mặc định", ...studioTransitions }, sc.transition || "")}</select></label></div>`;
  if (mode === "cream") {
    const mascot = sc.mascot || state.scriptDraft.mascot || state.settings?.default_mascot || "cu-thong-minh";
    const pack = studio.mascots.find(m => m.id === mascot);
    result += `<div class="scene-controls"><div class="field"><label>Layout</label><select data-studio-field="layout">${studioOptions(studioLayouts, sc.layout || "figure")}</select></div>
      <div class="field"><label>Mascot</label><select data-studio-field="mascot">${mascotOptions(mascot)}</select></div>
      <div class="field"><label>Pose mascot</label><select data-studio-field="mascot_pose">${studioOptions(pack?.poses || ["talk_normal"], sc.mascot_pose || pack?.default_pose || "talk_normal")}</select></div></div>`;
    result += `<div class="scene-controls">${(layoutFields[sc.layout || "figure"] || []).map(key => studioField(sc, key, key === "items" ? sc.layout === "timeline" ? "Mốc thời gian | nội dung (mỗi dòng một mốc)" : "Xếp hạng (mỗi dòng một mục)" : null)).join("")}</div>`;
  }
  if (mode !== "stick") {
    result += studioField(sc, "visual.emoji", "Emoji chính");
    if (mode === "visual") result += studioField(sc, "keywords", "Từ khóa (mỗi dòng một cụm)");
    result += `<label><input type="checkbox" data-studio-field="sfx" ${sc.sfx !== false ? "checked" : ""} /> Âm thanh SFX</label>`;
  }
  return result;
}

function writeStudioField(sc, key, raw) {
  let value = raw;
  const lines = String(raw).split("\n").map(v => v.trim()).filter(Boolean);
  if (["nodes", "tiers", "days", "pills", "steps", "checks", "keywords", "left.items", "right.items"].includes(key) || key === "items" && sc.layout === "ranking") value = lines;
  if (key === "marked") value = raw.trim() ? raw.split(/[\s,]+/).map(Number) : [];
  if (key === "bars") value = lines.map(line => { const [label, amount] = line.split("|"); return [label.trim(), Number(amount) || 0]; });
  const pairs = key === "cells" ? ["big", "small"] : key === "rows" ? ["myth", "fact"] : key === "items" && sc.layout === "timeline" ? ["when", "text"] : null;
  if (pairs) value = lines.map(line => { const parts = line.split("|"); return Object.fromEntries(pairs.map((k, i) => [k, (parts[i] || "").trim()])); });
  if (["big", "value"].includes(key)) value = Number(raw) || 0;
  if (key === "value") value = Math.max(0, Math.min(100, value));
  const parts = key.split(".");
  let target = sc;
  for (const part of parts.slice(0, -1)) {
    if (!target[part] || typeof target[part] !== "object") target[part] = {};
    target = target[part];
  }
  if (key === "transition" && !value) delete sc.transition;
  else target[parts.at(-1)] = value;
}

function ensureStudioLayout(sc) {
  if (sc.layout === "calendar") { sc.days ??= ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]; sc.marked ??= []; }
  if (sc.layout === "compare") {
    for (const side of ["left", "right"]) {
      if (!sc[side] || typeof sc[side] !== "object" || Array.isArray(sc[side])) sc[side] = { title: "", items: [] };
      if (!Array.isArray(sc[side].items)) sc[side].items = [];
    }
  }
  if (sc.layout === "icons" && typeof sc.left !== "string") sc.left = sc.visual?.emoji || "💡";
  if (sc.layout === "timeline") sc.items = (Array.isArray(sc.items) ? sc.items : []).map(item => typeof item === "object" && item ? item : { when: "", text: String(item) });
  if (sc.layout === "ranking") sc.items = (Array.isArray(sc.items) ? sc.items : []).map(item => typeof item === "object" && item ? String(item.text || "") : String(item));
  if (sc.layout === "card" && (!sc.card || typeof sc.card !== "object")) sc.card = {};
}

function studioSceneDuration(sc) {
  return String(sc.voice_text || "").trim().split(/\s+/).filter(Boolean).length / Math.max(0.5, state.settings?.words_per_sec || 3.2) + (state.settings?.pad ?? 0.4);
}

function renderTimeline() {
  const scenes = state.scriptDraft?.scenes || [];
  studio.selected = Math.max(0, Math.min(studio.selected, scenes.length - 1));
  let start = 0;
  $("sceneTimeline").innerHTML = scenes.map((sc, idx) => {
    const duration = studioSceneDuration(sc), offset = start;
    start += duration;
    return `<button type="button" draggable="true" data-timeline-scene="${idx}" class="timeline-block ${studio.selected === idx ? "selected" : ""}" style="flex-grow:${Math.max(1, duration)}" aria-pressed="${studio.selected === idx}" title="${escapeHtml(sc.voice_text || '')}"><b>Cảnh ${idx + 1}</b><span>${offset.toFixed(1)}s · ${duration.toFixed(1)}s</span></button>`;
  }).join("");
  $("sceneTimeline").querySelectorAll("[data-timeline-scene]").forEach(block => {
    const idx = Number(block.dataset.timelineScene);
    block.addEventListener("click", () => selectStudioScene(idx, true));
    block.addEventListener("dragstart", event => event.dataTransfer.setData("text/plain", String(idx)));
    block.addEventListener("dragover", event => { event.preventDefault(); event.dataTransfer.dropEffect = "move"; });
    block.addEventListener("drop", event => {
      event.preventDefault();
      const raw = event.dataTransfer.getData("text/plain");
      if (!/^\d+$/.test(raw)) return;
      const from = Number(raw);
      if (from === idx || from >= scenes.length) return;
      const [moved] = scenes.splice(from, 1);
      scenes.splice(idx, 0, moved);
      studio.selected = idx;
      renderScriptEditor();
    });
  });
}

function selectStudioScene(idx, scroll = false) {
  studio.selected = idx;
  renderTimeline();
  renderScenePagination();
  document.querySelectorAll(".scene-card").forEach(card => card.classList.toggle("scene-selected", Number(card.dataset.idx) === idx));
  if (scroll) document.querySelector(`.scene-card[data-idx="${idx}"]`)?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  $("scenePreviewTitle").textContent = `Xem trước cảnh ${idx + 1}`;
  if(!state.scriptDraft?.scenes?.[idx])return;
  const duration = studioSceneDuration(state.scriptDraft.scenes[idx]);
  $("scenePreviewTime").max = Math.max(0, duration - 0.033).toFixed(3);
  $("scenePreviewTime").value = Math.min(Number($("scenePreviewTime").value), Number($("scenePreviewTime").max));
  $("scenePreviewTimeLabel").textContent = Number($("scenePreviewTime").value).toFixed(2) + "s";
  scheduleScenePreview();
}

function renderStudioEditor() {
  const cfg = state.scriptDraft;
  if (!cfg) return;
  if (studio.job !== state.activeSlug) {
    clearScenePreview();
    studio.job = state.activeSlug;
    studio.selected = 0;
  }
  $("scRenderMode").value = cfg.render_mode || state.settings?.render_mode || "visual";
  $("scDefaultMascot").innerHTML = mascotOptions(cfg.mascot || state.settings?.default_mascot || "cu-thong-minh");
  $("scTransition").innerHTML = studioOptions({ "": "Theo cài đặt hệ thống", ...studioTransitions }, cfg.transition || "");
  const meta = cfg.publishing || state.activeJob?.metadata || {};
  $("scPublishTitles").value = (meta.titles || []).join("\n");
  $("scPublishDescription").value = meta.description || cfg.caption || "";
  $("scPublishTags").value = (meta.hashtags || cfg.hashtags || []).join(" ");
  $("btnDownloadMetadata").href = `/api/jobs/${encodeURIComponent(state.activeSlug)}/metadata`;
  const status = state.activeJob?.export_status;
  $("exportStatus").textContent = status ? `Lần xuất gần nhất · Đồng bộ: ${status.sync} · Webhook: ${status.webhook}${status.errors?.length ? " · " + status.errors.join("; ") : ""}` : "";
  document.querySelectorAll(".scene-card").forEach(card => {
    const idx = Number(card.dataset.idx), sc = cfg.scenes[idx];
    card.querySelector("[data-studio-preview]").addEventListener("click", () => { selectStudioScene(idx); requestScenePreview(); });
    card.querySelectorAll("[data-studio-field]").forEach(input => {
      input.addEventListener(input.tagName === "TEXTAREA" ? "input" : "change", () => {
        const field = input.dataset.studioField;
        writeStudioField(sc, field, input.type === "checkbox" ? input.checked : input.value);
        if (field === "layout") ensureStudioLayout(sc);
        studio.selected = idx;
        if (field === "mascot") sc.mascot_pose = studio.mascots.find(m => m.id === input.value)?.default_pose || "talk_normal";
        if (["layout", "mascot"].includes(field)) renderScriptEditor();
        else { renderTimeline(); scheduleScenePreview(); }
      });
    });
  });
  selectStudioScene(studio.selected);
}

function clearScenePreview() {
  clearTimeout(studio.timer);
  studio.controller?.abort();
  studio.request++;
  if (studio.imageUrl) URL.revokeObjectURL(studio.imageUrl);
  studio.imageUrl = null;
  $("scenePreviewImage").removeAttribute("src");
  $("scenePreviewImage").classList.add("hidden");
  $("scenePreviewEmpty").classList.remove("hidden");
  $("scenePreviewStatus").textContent = "Ảnh dùng cùng engine với video.";
}

function scheduleScenePreview() {
  clearTimeout(studio.timer);
  if ($("scenePreviewAuto").checked && state.scriptDraft && !state.rawMode) studio.timer = setTimeout(requestScenePreview, 450);
}

async function requestScenePreview() {
  clearTimeout(studio.timer);
  if (!state.activeSlug || !state.scriptDraft) return;
  studio.controller?.abort();
  studio.controller = new AbortController();
  const request = ++studio.request;
  $("scenePreviewStatus").textContent = "Đang dựng ảnh...";
  try {
    const start = performance.now();
    const response = await fetch(`/api/jobs/${encodeURIComponent(state.activeSlug)}/preview`, {
      method: "POST", headers: { "Content-Type": "application/json" }, signal: studio.controller.signal,
      body: JSON.stringify({ script: state.scriptDraft, scene: studio.selected, time: Number($("scenePreviewTime").value) }),
    });
    if (!response.ok) throw new Error((await response.json()).error || "Lỗi preview");
    const blob = await response.blob();
    if (request !== studio.request) return;
    if (studio.imageUrl) URL.revokeObjectURL(studio.imageUrl);
    studio.imageUrl = URL.createObjectURL(blob);
    $("scenePreviewImage").src = studio.imageUrl;
    $("scenePreviewImage").classList.remove("hidden");
    $("scenePreviewEmpty").classList.add("hidden");
    $("scenePreviewTime").max = Math.max(0, Number(response.headers.get("X-Scene-Duration")) - 0.033).toFixed(3);
    $("scenePreviewStatus").textContent = `${Math.round(performance.now() - start)} ms · ${response.headers.get("X-Preview-Timing") === "tts" ? "Thời gian TTS đã render" : "Thời gian ước tính, chưa có âm thanh"}`;
  } catch (error) {
    if (error.name !== "AbortError" && request === studio.request) $("scenePreviewStatus").textContent = error.message;
  }
}

function initStudio() {
  $("btnScenePreview").addEventListener("click", requestScenePreview);
  $("scenePreviewAuto").addEventListener("change", scheduleScenePreview);
  $("scenePreviewTime").addEventListener("input", () => { $("scenePreviewTimeLabel").textContent = Number($("scenePreviewTime").value).toFixed(2) + "s"; scheduleScenePreview(); });
  $("scRenderMode").addEventListener("change", () => {
    const cfg = state.scriptDraft;
    cfg.render_mode = $("scRenderMode").value;
    cfg.scenes.forEach(sc => {
      sc.pose ||= "stand"; sc.face ||= "happy"; sc.zoom ||= "in";
      sc.visual ||= { emoji: "💡" }; sc.keywords ||= ["Ý CHÍNH"];
      sc.layout ||= "figure";
    });
    renderScriptEditor();
  });
  $("scDefaultMascot").addEventListener("change", () => {
    const cfg = state.scriptDraft;
    cfg.mascot = $("scDefaultMascot").value;
    const pose = studio.mascots.find(m => m.id === cfg.mascot)?.default_pose || "talk_normal";
    cfg.scenes.forEach(sc => { sc.mascot = cfg.mascot; sc.mascot_pose = pose; });
    cfg.title = { ...(cfg.title || {}), mascot: cfg.mascot, mascot_pose: pose };
    if (cfg.mascot !== "cu-thong-minh" && cfg.outro?.file === "cu_outro.mp4") delete cfg.outro.file;
    renderScriptEditor();
  });
  $("scTransition").addEventListener("change", () => {
    if ($("scTransition").value) state.scriptDraft.transition = $("scTransition").value;
    else delete state.scriptDraft.transition;
    scheduleScenePreview();
  });
  ["scPublishTitles", "scPublishDescription", "scPublishTags"].forEach(id => $(id).addEventListener("input", () => {
    state.scriptDraft.publishing = { titles: $("scPublishTitles").value.split("\n").filter(Boolean).slice(0, 3),
      description: $("scPublishDescription").value, hashtags: $("scPublishTags").value.split(/\s+/).filter(Boolean) };
  }));
  $("btnGenerateMetadata").addEventListener("click", async () => {
    const button = $("btnGenerateMetadata"), slug = state.activeSlug, draft = state.scriptDraft;
    button.disabled = true;
    try {
      const data = await api(`/api/jobs/${encodeURIComponent(slug)}/metadata`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ script: draft }) });
      if (state.activeSlug === slug && state.scriptDraft === draft) { draft.publishing = data.metadata; renderScriptEditor(); toast("Đã tạo metadata. Lưu kịch bản để giữ thay đổi."); }
    } catch (error) { toast(error.message, "err"); }
    finally { button.disabled = false; }
  });
    $("btnRefreshMascots").addEventListener("click", async () => {
    try { const data = await api("/api/mascots"); studio.mascots = data.mascots; $("setDefaultMascot").innerHTML = mascotOptions($("setDefaultMascot").value); if (state.scriptDraft) renderScriptEditor(); toast("Đã quét lại mascot"); }
    catch (error) { toast(error.message, "err"); }
  });
  $("btnCheckEncoders").addEventListener("click", async () => {
    $("btnCheckEncoders").disabled = true;
    $("encoderStatus").textContent = "Đang encode thử trên từng thiết bị...";
    try { const data = await api("/api/encoders"); $("encoderStatus").textContent = Object.entries(data.encoders).map(([name, ok]) => `${name}: ${ok ? "OK" : "không khả dụng"}`).join(" · "); }
    catch (error) { $("encoderStatus").textContent = error.message; }
    finally { $("btnCheckEncoders").disabled = false; }
  });
}
