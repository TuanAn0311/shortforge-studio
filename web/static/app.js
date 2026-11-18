const state = {
  jobs: [],
  jobsLoaded: false,
  activeSlug: null,
  activeJob: null,
  scriptDraft: null,
  rawMode: false,
  settings: null,
  voices: [],
  music: [],
  eventSource: null,
  batchScripts: [],
};

const SPEED_OPTIONS = [
  { val: "0.75", label: "0.75x" },
  { val: "1", label: "1.0x (Gốc)" },
  { val: "1.1", label: "1.1x" },
  { val: "1.25", label: "1.25x" },
  { val: "1.5", label: "1.5x" },
  { val: "1.75", label: "1.75x" },
  { val: "2", label: "2.0x" },
];

function speedOptionsHtml(selected = "1") {
  return SPEED_OPTIONS.map(
    (o) => `<option value="${o.val}" ${o.val === String(selected) ? "selected" : ""}>${o.label}</option>`
  ).join("");
}

const $ = (id) => document.getElementById(id);

function toast(msg, type = "ok") {
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.setAttribute("role", type === "err" ? "alert" : "status");
  const message = document.createElement("span"); message.textContent = msg;
  const close = document.createElement("button"); close.type = "button";
  close.className = "toast-close"; close.textContent = "×"; close.setAttribute("aria-label", "Đóng thông báo");
  close.onclick = () => el.remove(); el.append(message, close);
  $("toastContainer").appendChild(el);
  let timer;
  const start = () => { clearTimeout(timer); timer = setTimeout(() => el.remove(), type === "err" ? 12000 : 5000); };
  el.onmouseenter = el.onfocusin = () => clearTimeout(timer);
  el.onmouseleave = el.onfocusout = start; start();
}

async function api(url, opts = {}) {
  const res = await fetch(url, opts);
  const ct = res.headers.get("content-type") || "";
  const data = ct.includes("application/json") ? await res.json() : null;
  if (!res.ok) {
    throw new Error((data && data.error) || `HTTP ${res.status}`);
  }
  return data;
}

function fmtSize(bytes) {
  if (!bytes) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  let i = 0;
  let v = bytes;
  while (v >= 1024 && i < units.length - 1) {
    v /= 1024;
    i++;
  }
  return `${v.toFixed(i ? 1 : 0)} ${units[i]}`;
}

function statusPill(status) {
  const map = {
    done: ["ok", "Xong"],
    running: ["run", "Đang chạy"],
    script_ready: ["warn", "Có kịch bản"],
    brief_ready: ["warn", "Có brief"],
    error: ["err", "Lỗi"],
    draft: ["muted", "Nháp"],
  };
  const [cls, label] = map[status] || ["muted", status];
  return `<span class="pill ${cls}">${label}</span>`;
}

// ---------- NAVIGATION ----------
document.querySelectorAll(".nav-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".nav-btn").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    const tab = btn.dataset.tab;
    $(`tab-${tab}`).classList.add("active");
    if (tab === "outputs") loadOutputs();
    if (tab === "posting") loadPosting();
    if (tab === "automatic") loadAutomatic();
    if (tab === "audio") { loadMusic(); loadSfx(); }
    if (tab === "settings" && !state.settings) loadSettings();
  });
});

document.querySelectorAll(".subtab").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".subtab").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".subtab-panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    $(`subtab-${btn.dataset.subtab}`).classList.add("active");
  });
});

// ---------- HEALTH & SETTINGS ----------
async function loadHealth() {
  try {
    const h = await api("/api/health");
    const hasKey = h.ai_provider === "anthropic" ? h.has_anthropic_key : h.has_openai_key;
    $("healthBar").innerHTML = `
      <span class="pill ${h.ffmpeg ? "ok" : "err"}">FFmpeg: ${h.ffmpeg ? "OK" : "Thiếu"}</span>
      <span class="pill ${hasKey ? "ok" : "warn"}">AI: ${h.ai_provider} ${hasKey ? "✓" : "(Chưa có key)"}</span>
    `;
  } catch (e) {
    $("healthBar").innerHTML = `<span class="pill err">Mất kết nối server</span>`;
  }
}

async function loadSettings() {
  const data = await api("/api/settings");
  state.settings = data.settings;
  state.voices = data.voices || [];
  const s = state.settings;

  $("setAiProvider").value = s.ai_provider;
  $("setModelWrite").value = s.model_write;
  $("setModelReview").value = s.model_review;
  $("setOpenaiBaseUrl").value = s.openai_base_url || "";
  $("setMaxAttempts").value = s.max_attempts;
  $("setWebSearch").checked = !!s.use_web_search;
  $("anthropicKeyStatus").textContent = s.has_anthropic_key ? `(Đã lưu: ${s.anthropic_key_hint})` : "(Chưa có)";
  $("openaiKeyStatus").textContent = s.has_openai_key ? `(Đã lưu: ${s.openai_key_hint})` : "(Chưa có)";
  $("setAnthropicKey").value = "";
  $("setOpenaiKey").value = "";

  const voiceGroup = (title, prefix, voices) => `<optgroup label="${title}">${voices.map(v => `<option value="${escapeHtml(prefix + ':' + v.id)}">${escapeHtml(v.label)}</option>`).join('')}</optgroup>`;
  $("setVoice").innerHTML = voiceGroup("VieNeu · Trên máy", "vieneu", data.vieneu_voices || []) + voiceGroup("Edge-TTS · Trực tuyến", "edge", state.voices);
  $("setVoice").value = s.tts_engine === "vieneu" ? `vieneu:${s.vieneu_voice}` : `edge:${s.default_voice}`;
  if (!$("setVoice").value) {
    const value = s.tts_engine === "vieneu" ? `vieneu:${s.vieneu_voice}` : `edge:${s.default_voice}`;
    $("setVoice").add(new Option(`${s.tts_engine}: ${s.vieneu_voice || s.default_voice} (cần kiểm tra nguồn giọng)`, value));
    $("setVoice").value = value;
  }
  $("setRate").value = s.default_rate;
  $("setMinSec").value = s.min_sec;
  $("setMaxSec").value = s.max_sec;
  $("setWps").value = s.words_per_sec;
  $("setPad").value = s.pad;
  $("setBgmVol").value = s.bgm_vol;
  $("setSfxVol").value = s.sfx_vol;
  loadStudioSettings(s, data.mascots || []);

  toggleProviderFields();
}

function toggleProviderFields() {
  const p = $("setAiProvider").value;
  $("anthropicFields").classList.toggle("hidden", p !== "anthropic");
  $("openaiFields").classList.toggle("hidden", p !== "openai_compatible");
}
$("setAiProvider").addEventListener("change", toggleProviderFields);

document.querySelectorAll("[data-preset]").forEach((btn) => {
  btn.addEventListener("click", () => {
    const p = btn.dataset.preset;
    const presets = {
      openai: { url: "", write: "gpt-4o-mini", review: "gpt-4o-mini" },
      gemini: { url: "https://generativelanguage.googleapis.com/v1beta/openai/", write: "gemini-2.5-flash", review: "gemini-2.5-flash" },
      deepseek: { url: "https://api.deepseek.com/v1", write: "deepseek-chat", review: "deepseek-chat" },
      ollama: { url: "http://localhost:11434/v1", write: "qwen2.5:14b", review: "qwen2.5:7b" },
    }[p];
    if (presets) {
      $("setOpenaiBaseUrl").value = presets.url;
      $("setModelWrite").value = presets.write;
      $("setModelReview").value = presets.review;
    }
  });
});

$("settingsForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const payload = {
      ai_provider: $("setAiProvider").value,
      model_write: $("setModelWrite").value,
      model_review: $("setModelReview").value,
      anthropic_api_key: $("setAnthropicKey").value,
      openai_api_key: $("setOpenaiKey").value,
      openai_base_url: $("setOpenaiBaseUrl").value,
      max_attempts: Number($("setMaxAttempts").value),
      use_web_search: $("setWebSearch").checked,
      default_voice: $("setVoice").value.startsWith("edge:") ? $("setVoice").value.slice(5) : state.settings.default_voice,
      default_rate: $("setRate").value,
      tts_engine: $("setVoice").value.startsWith("vieneu:") ? "vieneu" : "edge",
      vieneu_voice: $("setVoice").value.startsWith("vieneu:") ? $("setVoice").value.slice(7) : state.settings.vieneu_voice,
      min_sec: Number($("setMinSec").value),
      max_sec: Number($("setMaxSec").value),
      words_per_sec: Number($("setWps").value),
      pad: Number($("setPad").value),
      bgm_vol: Number($("setBgmVol").value),
      sfx_vol: Number($("setSfxVol").value),
      ...studioSettingsPayload(),
    };
    await api("/api/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    toast("Đã lưu cài đặt hệ thống");
    await loadSettings();
    await loadHealth();
  } catch (err) {
    toast(err.message, "err");
  }
});

// ---------- JOBS LIST & CREATE ----------
$("toggleBatchBtn").addEventListener("click", () => {
  $("singleCreateBox").classList.toggle("hidden");
  $("batchCreateBox").classList.toggle("hidden");
  $("toggleBatchBtn").textContent = $("batchCreateBox").classList.contains("hidden") ? "+ Hàng loạt" : "← Tạo đơn";
});

document.querySelectorAll("[data-batch-tab]").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("[data-batch-tab]").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    const tab = btn.dataset.batchTab;
    $("batchIdeasPane").classList.toggle("hidden", tab !== "ideas");
    $("batchScriptsPane").classList.toggle("hidden", tab !== "scripts");
  });
});

async function createJob(mode) {
  const idea = $("ideaInput").value.trim();
  if (!idea) {
    toast("Vui lòng nhập ý tưởng video", "err");
    return;
  }
  try {
    const res = await api("/api/jobs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ idea, mode }),
    });
    $("ideaInput").value = "";
    toast(mode === "manual" ? "Đã tạo kịch bản thủ công mẫu" : "Đã tạo job mới");
    await loadJobs();
    await selectJob(res.slug);
  } catch (err) {
    toast(err.message, "err");
  }
}

$("btnCreateAuto").addEventListener("click", () => createJob("full_auto"));
$("btnCreateScript").addEventListener("click", () => createJob("script_only"));
$("btnCreateManual").addEventListener("click", () => createJob("manual"));

$("btnLoadTopics").addEventListener("click", async () => {
  try {
    const data = await api("/api/topics");
    if (!data.topics.length) {
      toast("topics.txt đang trống", "err");
      return;
    }
    $("batchInput").value = data.topics.join("\n");
    toast(`Đã nạp ${data.topics.length} chủ đề từ topics.txt`);
  } catch (err) {
    toast(err.message, "err");
  }
});

$("btnRunBatch").addEventListener("click", async () => {
  const ideas = $("batchInput").value.split("\n").map((s) => s.trim()).filter(Boolean);
  if (!ideas.length) {
    toast("Chưa có ý tưởng nào", "err");
    return;
  }
  try {
    const res = await api("/api/jobs/batch", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ideas, mode: "full_auto" }),
    });
    $("batchInput").value = "";
    toast(`Đã đưa ${res.created.length} job vào hàng đợi`);
    await loadJobs();
    if (res.created[0]) await selectJob(res.created[0]);
  } catch (err) {
    toast(err.message, "err");
  }
});

async function loadJobs() {
  const data = await api("/api/jobs");
  state.jobs = data.jobs || [];
  state.jobsLoaded = true;
  renderJobsList();
}

function renderJobsList() {
  const q = $("jobSearch").value.trim().toLowerCase();
  const filtered = state.jobs.filter(
    (j) => !q || j.idea.toLowerCase().includes(q) || j.slug.toLowerCase().includes(q)
  );
  if (!filtered.length) {
    $("jobsList").innerHTML = `<div class="muted small" style="padding:12px;">Chưa có job nào.</div>`;
    return;
  }
  $("jobsList").innerHTML = filtered
    .map((j) => `
      <div class="job-item ${j.slug === state.activeSlug ? "active" : ""}" data-slug="${j.slug}" data-list-status="${escapeHtml(j.status)}">
        <div class="job-item-title">${escapeHtml(j.idea)}</div>
        <div class="job-item-meta">
          <span>${j.scene_count ? `${j.scene_count} cảnh` : j.slug.slice(0, 15)}</span>
          ${statusPill(j.status)}
        </div>
      </div>
    `)
    .join("");

  document.querySelectorAll(".job-item").forEach((el) => {
    el.addEventListener("click", () => selectJob(el.dataset.slug));
  });
}

$("jobSearch").addEventListener("input", renderJobsList);
$("btnRefreshJobs").addEventListener("click", loadJobs);

// ---------- JOB WORKSPACE ----------
async function selectJob(slug) {
  state.activeSlug = slug;
  renderJobsList();
  try {
    const detail = await api(`/api/jobs/${encodeURIComponent(slug)}`);
    state.activeJob = detail;
    renderWorkspace(detail);
    connectEvents(slug);
  } catch (err) {
    toast(err.message, "err");
  }
}

function connectEvents(slug) {
  if (state.eventSource) {
    state.eventSource.close();
    state.eventSource = null;
  }
  const es = new EventSource(`/api/jobs/${encodeURIComponent(slug)}/events`);
  state.eventSource = es;

  es.addEventListener("log", (ev) => {
    const { line } = JSON.parse(ev.data);
    const box = $("logOutput");
    box.textContent += (box.textContent ? "\n" : "") + line;
    box.scrollTop = box.scrollHeight;
  });

  es.addEventListener("status", (ev) => {
    const rt = JSON.parse(ev.data);
    updateProgressBar(rt);
  });

  es.addEventListener("done", async (ev) => {
    const res = JSON.parse(ev.data);
    updateProgressBar(res);
    await loadJobs();
    if (state.activeSlug === slug) {
      const detail = await api(`/api/jobs/${encodeURIComponent(slug)}`);
      state.activeJob = detail;
      renderWorkspace(detail);
    }
    toast(res.ok ? "Job đã hoàn tất!" : `Job gặp lỗi: ${res.error || "xem nhật ký"}`, res.ok ? "ok" : "err");
  });
}

function updateProgressBar(rt) {
  const wrap = $("wsProgressWrap");
  if (rt && rt.running) {
    wrap.classList.remove("hidden");
    $("wsProgressStage").textContent = rt.stage || "Đang xử lý...";
    $("wsProgressPct").textContent = `${rt.progress || 0}%`;
    $("wsProgressFill").style.width = `${rt.progress || 0}%`;
  } else {
    wrap.classList.add("hidden");
  }
}

function renderWorkspace(job) {
  $("workspaceEmpty").classList.add("hidden");
  $("workspaceContent").classList.remove("hidden");

  $("wsIdeaTitle").textContent = job.idea || job.slug;
  $("wsSlug").textContent = job.slug;
  updateProgressBar(job.runtime);

  $("captionTextarea").value = job.caption || "";
  $("briefTextarea").value = job.brief ? JSON.stringify(job.brief, null, 2) : "";
  $("logOutput").textContent = job.log || "";
  $("logOutput").scrollTop = $("logOutput").scrollHeight;

  state.scriptDraft = job.script ? structuredClone(job.script) : null;
  renderScriptEditor();

  // Video preview
  if (job.has_video) {
    $("videoPlaceholder").classList.add("hidden");
    $("jobVideoPlayer").classList.remove("hidden");
    $("jobDownloadGroup").classList.remove("hidden");
    const vUrl = `/api/jobs/${encodeURIComponent(job.slug)}/video?t=${Date.now()}`;
    $("jobVideoPlayer").src = vUrl;
    updateJobDownloadLink(job.slug);
    $("videoMeta").textContent = `Dung lượng: ${fmtSize(job.video_size)}${job.est_duration ? ` • Ước tính: ${job.est_duration}s` : ""}`;
  } else {
    $("videoPlaceholder").classList.remove("hidden");
    $("jobVideoPlayer").classList.add("hidden");
    $("jobVideoPlayer").removeAttribute("src");
    $("jobDownloadGroup").classList.add("hidden");
    $("videoMeta").textContent = "";
  }
}

function updateJobDownloadLink(slug) {
  if (!slug) return;
  const speed = $("jobDownloadSpeed").value || "1";
  const player = $("jobVideoPlayer");
  player.playbackRate = Number(speed) || 1;
  const dlUrl = `/api/jobs/${encodeURIComponent(slug)}/video?speed=${encodeURIComponent(speed)}&download=1`;
  $("btnDownloadJobVideo").href = dlUrl;
  $("btnDownloadJobVideo").download = speed === "1" ? `${slug}.mp4` : `${slug}_${speed}x.mp4`;
}

$("jobDownloadSpeed").addEventListener("change", () => {
  if (state.activeSlug) updateJobDownloadLink(state.activeSlug);
});

$("btnDownloadJobVideo").addEventListener("click", () => {
  const speed = $("jobDownloadSpeed").value || "1";
  if (speed !== "1") {
    toast(`Đang xuất video tốc độ ${speed}x để tải về...`);
  }
});

// ---------- SCRIPT EDITOR ----------
function computeEstimatedDuration(cfg) {
  if (!cfg || !Array.isArray(cfg.scenes)) return 0;
  const s = state.settings || { words_per_sec: 3.2, pad: 0.4 };
  const words = cfg.scenes.reduce((acc, sc) => acc + (String(sc.voice_text || "").trim().split(/\s+/).filter(Boolean).length), 0);
  const body = words / Math.max(s.words_per_sec, 0.5) + s.pad * cfg.scenes.length;
  const rawIntroD = Number(cfg.title?.duration ?? 3.0);
  const introD = cfg.title && cfg.title.text && rawIntroD > 0 ? rawIntroD : 0;
  const rawOutroD = Number(cfg.outro?.duration ?? 2.5);
  const outroD = cfg.outro && rawOutroD > 0 ? rawOutroD : 0;
  return body + introD + outroD;
}

function updateDurationMetrics() {
  const cfg = state.scriptDraft;
  if (!cfg) {
    $("estDurationPill").textContent = "Chưa có kịch bản";
    $("sceneCountPill").textContent = "0 cảnh";
    return;
  }
  const sec = computeEstimatedDuration(cfg);
  const count = (cfg.scenes || []).length;
  $("estDurationPill").textContent = `Ước tính: ${sec.toFixed(1)}s`;
  $("sceneCountPill").textContent = `${count} cảnh`;
  renderTimeline();
}

function renderScriptEditor() {
  const cfg = state.scriptDraft;
  const warnBox = $("scriptWarnings");
  if (state.activeJob && state.activeJob.warnings && state.activeJob.warnings.length && cfg) {
    warnBox.classList.remove("hidden");
    warnBox.textContent = "Lưu ý: " + state.activeJob.warnings.join(" | ");
  } else {
    warnBox.classList.add("hidden");
  }

  if (!cfg) {
    clearScenePreview();
    $("visualScriptEditor").classList.add("hidden");
    $("rawJsonEditor").classList.add("hidden");
    updateDurationMetrics();
    return;
  }

  $("visualScriptEditor").classList.toggle("hidden", state.rawMode);
  $("rawJsonEditor").classList.toggle("hidden", !state.rawMode);
  $("rawScriptTextarea").value = JSON.stringify(cfg, null, 2);

  // Music options
  const musicSel = $("scMusicSelect");
  const curMusic = (cfg.music && cfg.music.file) || "";
  musicSel.innerHTML = `<option value="">Tự động (ngẫu nhiên trong music/)</option>` +
    state.music.map((m) => `<option value="music/${escapeHtml(m.filename)}">${escapeHtml(m.filename)}</option>`).join("");
  musicSel.value = curMusic;

  const defaultStyle = cfg.render_mode === "cream" ? "hook" : cfg.render_mode === "stick" ? "stick" : "simple";
  const title = cfg.title || { text: "", duration: 0, style: defaultStyle };
  const outro = cfg.outro || { text: "", duration: 0 };
  $("scTitleText").value = title.text || "";
  $("scTitleDur").value = title.duration ?? 3.0;
  $("scTitleStyle").value = title.style || defaultStyle;
  $("scOutroText").value = outro.text || "";
  $("scOutroDur").value = outro.duration ?? 2.5;

  const scenes = cfg.scenes || [];
  $("scenesContainer").innerHTML = scenes.map((sc, idx) => {
    const propKind = sc.prop ? (sc.prop.kind === "number" ? "number" : sc.prop.name) : "none";
    const propText = sc.prop && sc.prop.kind === "number" ? (sc.prop.text || "") : "";
    const words = String(sc.voice_text || "").trim().split(/\s+/).filter(Boolean).length;

    return `
      <div class="scene-card" data-idx="${idx}">
        <div class="scene-top">
          <span class="scene-badge">Cảnh ${idx + 1} <span class="muted small">(${words} từ)</span></span>
          <div class="btn-row">
            <button class="btn secondary small" data-act="up" ${idx === 0 ? "disabled" : ""}>↑</button>
            <button class="btn secondary small" data-act="down" ${idx === scenes.length - 1 ? "disabled" : ""}>↓</button>
            <button class="btn danger small" data-act="del" ${scenes.length <= 1 ? "disabled" : ""}>✕</button>
          </div>
        </div>
        <textarea data-field="voice_text" rows="2" placeholder="Lời thoại tiếng Việt...">${escapeHtml(sc.voice_text || "")}</textarea>
        ${studioSceneControls(sc, idx)}
        <div class="${(cfg.render_mode || state.settings?.render_mode || 'visual') === 'stick' ? '' : 'hidden'}">
        <div class="scene-controls">
          <div class="field">
            <label>Tư thế (Pose)</label>
            <select data-field="pose">
              ${["stand", "wave", "point", "cheer", "walk"].map((p) => `<option value="${p}" ${sc.pose === p ? "selected" : ""}>${p}</option>`).join("")}
            </select>
          </div>
          <div class="field">
            <label>Biểu cảm (Face)</label>
            <select data-field="face">
              ${["happy", "surprised", "sad"].map((f) => `<option value="${f}" ${sc.face === f ? "selected" : ""}>${f}</option>`).join("")}
            </select>
          </div>
          <div class="field">
            <label>Camera Zoom</label>
            <select data-field="zoom">
              <option value="in" ${sc.zoom === "in" ? "selected" : ""}>in (phóng vào)</option>
              <option value="out" ${sc.zoom === "out" ? "selected" : ""}>out (lùi ra)</option>
            </select>
          </div>
          <div class="field">
            <label>Đạo cụ (Prop)</label>
            <select data-field="prop_type">
              <option value="none" ${propKind === "none" ? "selected" : ""}>Không có</option>
              <option value="number" ${propKind === "number" ? "selected" : ""}>Số liệu (number)</option>
              <option value="question" ${propKind === "question" ? "selected" : ""}>Dấu hỏi (?)</option>
              <option value="check" ${propKind === "check" ? "selected" : ""}>Dấu tích (✓)</option>
              <option value="warning" ${propKind === "warning" ? "selected" : ""}>Cảnh báo (!)</option>
            </select>
          </div>
        </div>
        <div class="inline-checks">
          <div class="${propKind === "number" ? "" : "hidden"}" style="width:110px;">
            <input type="text" maxlength="4" data-field="prop_text" value="${escapeHtml(propText)}" placeholder="Số (<=4)" />
          </div>
          <div class="${sc.pose === "walk" ? "" : "hidden"}" style="width:120px;">
            <input type="number" step="0.05" data-field="move_x" value="${sc.move_x || 0}" placeholder="move_x" title="Tốc độ di chuyển ngang khi walk" />
          </div>
          <div class="color-row">
            <span class="small muted">Nền:</span>
            <input type="color" data-field="bg" value="${/^#[0-9a-fA-F]{6}$/.test(sc.bg || "") ? sc.bg : "#FFF4E0"}" />
            <button type="button" class="btn-link" data-act="clear_bg">Mặc định</button>
          </div>
          <label><input type="checkbox" data-field="shake" ${sc.shake ? "checked" : ""} /> Rung (shake)</label>
          <label><input type="checkbox" data-field="sfx" ${sc.sfx !== false ? "checked" : ""} /> Âm thanh SFX</label>
        </div>
        </div>
      </div>
    `;
  }).join("");

  bindSceneEvents();
  updateDurationMetrics();
  renderStudioEditor();
}

function bindSceneEvents() {
  document.querySelectorAll(".scene-card").forEach((card) => {
    const idx = Number(card.dataset.idx);
    const sc = state.scriptDraft.scenes[idx];

    card.querySelectorAll("[data-field]").forEach((inp) => {
      const evName = inp.tagName === "TEXTAREA" || inp.type === "text" || inp.type === "number" ? "input" : "change";
      inp.addEventListener(evName, () => {
        const f = inp.dataset.field;
        if (f === "voice_text") {
          delete sc.duration;
          delete sc._words;
          sc.voice_text = inp.value;
          updateDurationMetrics();
        } else if (f === "pose") {
          sc.pose = inp.value;
          renderScriptEditor();
        } else if (f === "face" || f === "zoom") {
          sc[f] = inp.value;
        } else if (f === "shake" || f === "sfx") {
          sc[f] = inp.checked;
        } else if (f === "move_x") {
          sc.move_x = Number(inp.value || 0);
        } else if (f === "bg") {
          sc.bg = inp.value;
        } else if (f === "prop_type") {
          if (inp.value === "none") sc.prop = null;
          else if (inp.value === "number") sc.prop = { kind: "number", text: "1" };
          else sc.prop = { kind: "icon", name: inp.value };
          renderScriptEditor();
        } else if (f === "prop_text") {
          sc.prop = { kind: "number", text: inp.value.slice(0, 4) };
        }
        selectStudioScene(idx);
      });
    });

    card.querySelectorAll("[data-act]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const act = btn.dataset.act;
        const arr = state.scriptDraft.scenes;
        if (act === "up" && idx > 0) {
          [arr[idx - 1], arr[idx]] = [arr[idx], arr[idx - 1]];
          studio.selected = idx - 1;
        } else if (act === "down" && idx < arr.length - 1) {
          [arr[idx + 1], arr[idx]] = [arr[idx], arr[idx + 1]];
          studio.selected = idx + 1;
        } else if (act === "del" && arr.length > 1) {
          arr.splice(idx, 1);
          studio.selected = Math.min(idx, arr.length - 1);
        } else if (act === "clear_bg") {
          arr[idx].bg = "";
        }
        renderScriptEditor();
      });
    });
  });
}

// Header meta inputs sync
["scTitleText", "scTitleDur", "scTitleStyle", "scOutroText", "scOutroDur", "scMusicSelect"].forEach((id) => {
  $(id).addEventListener("input", syncMetaToDraft);
  $(id).addEventListener("change", syncMetaToDraft);
});

function syncMetaToDraft() {
  if (!state.scriptDraft) return;
  state.scriptDraft.title = {
    ...(state.scriptDraft.title || {}),
    text: $("scTitleText").value,
    duration: Number($("scTitleDur").value || 0),
    style: $("scTitleStyle").value,
  };
  state.scriptDraft.outro = {
    ...(state.scriptDraft.outro || {}),
    text: $("scOutroText").value,
    duration: Number($("scOutroDur").value || 0),
  };
  const m = $("scMusicSelect").value;
  if (m) state.scriptDraft.music = { file: m };
  else delete state.scriptDraft.music;
  updateDurationMetrics();
}

$("btnAddScene").addEventListener("click", () => {
  if (!state.scriptDraft) return;
  state.scriptDraft.scenes.push({
    ...newStudioScene(),
    pose: "stand",
    face: "happy",
    zoom: state.scriptDraft.scenes.length % 2 === 0 ? "in" : "out",
    shake: false,
    bg: "",
    move_x: 0,
    prop: null,
    sfx: true,
    voice_text: "Lời thoại cho cảnh mới.",
  });
  studio.selected = state.scriptDraft.scenes.length - 1;
  renderScriptEditor();
});

$("btnToggleRawJson").addEventListener("click", () => {
  if (!state.scriptDraft) return;
  if (state.rawMode) {
    try {
      state.scriptDraft = JSON.parse($("rawScriptTextarea").value);
    } catch (e) {
      toast("JSON chưa hợp lệ, hãy sửa trước khi chuyển về giao diện trực quan", "err");
      return;
    }
  }
  state.rawMode = !state.rawMode;
  $("btnToggleRawJson").textContent = state.rawMode ? "Trình sửa trực quan" : "JSON thô";
  renderScriptEditor();
});

$("btnCreateStarterScript").addEventListener("click", () => {
  if (!state.activeJob) return;
  const idea = (state.activeJob.idea || "Video mới").slice(0, 60);
  state.scriptDraft = {
    title: { text: idea, duration: 2.5, style: "stick" },
    outro: { text: "Theo dõi thêm nhé!", duration: 2.0 },
    scenes: [
      { pose: "wave", face: "surprised", zoom: "in", shake: true, bg: "#FFF4E0", move_x: 0, prop: { kind: "icon", name: "question" }, sfx: true, voice_text: "Bạn có biết điều thú vị này không?" },
      { pose: "point", face: "happy", zoom: "out", shake: false, bg: "#E6F3FF", move_x: 0, prop: { kind: "number", text: "3" }, sfx: true, voice_text: "Chỉ cần áp dụng ba bước đơn giản sau đây." },
      { pose: "cheer", face: "happy", zoom: "in", shake: false, bg: "#EAF8E6", move_x: 0, prop: { kind: "icon", name: "check" }, sfx: true, voice_text: "Hãy thử ngay hôm nay để thấy hiệu quả nhé!" },
    ],
    caption: state.activeJob.idea || "",
    hashtags: ["#shorts", "#nguoique"],
  };
  renderScriptEditor();
  toast("Đã tạo kịch bản mẫu, hãy chỉnh sửa và bấm Lưu");
});

async function saveScript() {
  if (!state.activeSlug) return false;
  let cfg = state.scriptDraft;
  if (state.rawMode) {
    cfg = JSON.parse($("rawScriptTextarea").value);
    state.scriptDraft = cfg;
  }
  if (!cfg) throw new Error("Chưa có kịch bản để lưu");
  const res = await api(`/api/jobs/${encodeURIComponent(state.activeSlug)}/script`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ script: cfg }),
  });
  state.scriptDraft = res.script;
  if (state.activeJob) state.activeJob.warnings = res.warnings || [];
  renderScriptEditor();
  await loadJobs();
  toast("Đã lưu kịch bản");
  return true;
}

$("btnSaveScript").addEventListener("click", async () => {
  try { await saveScript(); } catch (e) { toast(e.message, "err"); }
});

$("btnSaveAndRender").addEventListener("click", async () => {
  try {
    await saveScript();
    await triggerStage("render", true);
  } catch (e) {
    toast(e.message, "err");
  }
});

async function triggerStage(stage, force = true) {
  if (!state.activeSlug) return;
  try {
    await api(`/api/jobs/${encodeURIComponent(state.activeSlug)}/run`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ stage, force }),
    });
    toast(`Đã bắt đầu bước: ${stage}`);
    await loadJobs();
  } catch (e) {
    toast(e.message, "err");
  }
}

$("btnRunAnalyze").addEventListener("click", () => triggerStage("analyze", true));
$("btnRunScript").addEventListener("click", () => triggerStage("script", true));
$("btnRunRender").addEventListener("click", () => triggerStage("render", true));

$("btnDeleteJob").addEventListener("click", async () => {
  if (!state.activeSlug || !await studioConfirm("Xóa job", `Xóa job "${state.activeSlug}" và file trung gian. Video đã xuất vẫn được giữ.`, "Xóa job")) return;
  try {
    await api(`/api/jobs/${encodeURIComponent(state.activeSlug)}`, { method: "DELETE" });
    state.activeSlug = null;
    state.activeJob = null;
    $("workspaceContent").classList.add("hidden");
    $("workspaceEmpty").classList.remove("hidden");
    await loadJobs();
    toast("Đã xóa job");
  } catch (e) {
    toast(e.message, "err");
  }
});

$("btnSaveCaption").addEventListener("click", async () => {
  try {
    await api(`/api/jobs/${encodeURIComponent(state.activeSlug)}/caption`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ caption: $("captionTextarea").value }),
    });
    toast("Đã lưu caption");
  } catch (e) { toast(e.message, "err"); }
});

$("btnCopyCaption").addEventListener("click", async () => {
  await navigator.clipboard.writeText($("captionTextarea").value);
  toast("Đã copy caption");
});

$("btnSaveBrief").addEventListener("click", async () => {
  try {
    const brief = JSON.parse($("briefTextarea").value);
    await api(`/api/jobs/${encodeURIComponent(state.activeSlug)}/brief`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ brief }),
    });
    toast("Đã lưu brief.json");
    await loadJobs();
  } catch (e) { toast(e.message, "err"); }
});

$("btnRefreshLog").addEventListener("click", () => {
  if (state.activeSlug) selectJob(state.activeSlug);
});

// ---------- OUTPUTS, MUSIC, SFX ----------
async function loadOutputs() {
  const data = await api("/api/outputs");
  const items = data.outputs || [];
  if (!items.length) {
    $("outputsGrid").innerHTML = `<div class="muted">Chưa có video nào trong output/.</div>`;
    return;
  }
  $("outputsGrid").innerHTML = items.map((it) => {
    const stem = it.filename.replace(/\.mp4$/i, "");
    return `
    <div class="output-card" data-filename="${escapeHtml(it.filename)}" data-stem="${escapeHtml(stem)}">
      <video controls preload="none" poster="/api/outputs/${encodeURIComponent(it.filename)}/thumbnail" src="/api/outputs/${encodeURIComponent(it.filename)}"></video>
      <div class="mono small">${escapeHtml(it.filename)}</div>
      <div class="small muted">${fmtSize(it.size)}</div>
      ${it.caption ? `<div class="small" style="white-space:pre-wrap;max-height:68px;overflow:auto;">${escapeHtml(it.caption)}</div>` : ""}
      <div class="btn-row">
        <select class="speed-select output-speed-select" title="Tốc độ video khi tải về">
          ${speedOptionsHtml("1")}
        </select>
        <a class="btn secondary small output-dl-btn" href="/api/outputs/${encodeURIComponent(it.filename)}" download="${escapeHtml(it.filename)}">Tải xuống</a>
        <button class="btn danger small" data-del-output="${escapeHtml(it.filename)}">Xóa</button>
      </div>
    </div>
  `;
  }).join("");

  document.querySelectorAll(".output-card").forEach((card) => {
    const fn = card.dataset.filename;
    const stem = card.dataset.stem;
    const sel = card.querySelector(".output-speed-select");
    const dl = card.querySelector(".output-dl-btn");
    const vid = card.querySelector("video");
    sel.addEventListener("change", () => {
      const speed = sel.value || "1";
      vid.playbackRate = Number(speed) || 1;
      dl.href = `/api/outputs/${encodeURIComponent(fn)}?speed=${encodeURIComponent(speed)}`;
      dl.download = speed === "1" ? fn : `${stem}_${speed}x.mp4`;
    });
    dl.addEventListener("click", () => {
      const speed = sel.value || "1";
      if (speed !== "1") {
        toast(`Đang xuất video tốc độ ${speed}x để tải về...`);
      }
    });
  });

  document.querySelectorAll("[data-del-output]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const f = btn.dataset.delOutput;
      if (!await studioConfirm("Xóa video", `Xóa ${f} và caption trên máy. Bài trên Facebook vẫn được giữ.`, "Xóa video")) return;
      await api(`/api/outputs/${encodeURIComponent(f)}`, { method: "DELETE" });
      loadOutputs();
      toast("Đã xóa file output");
    });
  });
}
$("btnRefreshOutputs").addEventListener("click", loadOutputs);

async function loadMusic() {
  const data = await api("/api/music");
  state.music = data.music || [];
  if (!$("musicList")) return;
  $("musicList").innerHTML = state.music.length
    ? state.music.map((m) => `
      <div class="asset-item" data-list-id="${escapeHtml(m.filename)}" data-list-status="${escapeHtml(m.filename.split('.').pop().toLowerCase())}">
        <div>
          <div><b>${escapeHtml(m.filename)}</b></div>
          <div class="small muted">${fmtSize(m.size)}</div>
        </div>
        <audio controls src="/api/music/${encodeURIComponent(m.filename)}"></audio>
        <button class="btn danger small" data-del-music="${escapeHtml(m.filename)}">Xóa</button>
      </div>
    `).join("")
    : `<div class="muted small">Chưa có nhạc nền trong music/.</div>`;

  document.querySelectorAll("[data-del-music]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const f = btn.dataset.delMusic;
      if (!await studioConfirm("Xóa nhạc", `Xóa file nhạc ${f} khỏi thư viện trên máy.`, "Xóa nhạc")) return;
      await api(`/api/music/${encodeURIComponent(f)}`, { method: "DELETE" });
      await loadMusic();
      toast("Đã xóa nhạc nền");
    });
  });
}

$("musicUploadInput").addEventListener("change", async (e) => {
  const file = e.target.files[0];
  if (!file) return;
  const fd = new FormData();
  fd.append("file", file);
  try {
    await api("/api/music/upload", { method: "POST", body: fd });
    toast(`Đã tải lên ${file.name}`);
    await loadMusic();
  } catch (err) {
    toast(err.message, "err");
  } finally {
    e.target.value = "";
  }
});

async function loadSfx() {
  const data = await api("/api/sfx");
  $("sfxList").innerHTML = (data.sfx || []).map((x) => `
    <div class="asset-item" data-list-id="${escapeHtml(x.filename)}" data-list-status="wav">
      <div><b>${escapeHtml(x.filename)}</b> <span class="small muted">(${fmtSize(x.size)})</span></div>
      <audio controls src="/api/sfx/${encodeURIComponent(x.filename)}?t=${Date.now()}"></audio>
    </div>
  `).join("");
}

$("btnRegenSfx").addEventListener("click", async () => {
  await api("/api/sfx/regenerate", { method: "POST" });
  await loadSfx();
  toast("Đã tạo lại hiệu ứng SFX");
});

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

// ---------- BATCH SCRIPTS MODAL ----------
function openBatchScriptsModal() {
  $("batchScriptsModal").classList.remove("hidden");
  if (!state.batchScripts.length) {
    addScriptSlot();
  } else {
    renderBatchScriptsList();
  }
}

function closeBatchScriptsModal() {
  $("batchScriptsModal").classList.add("hidden");
}

function makeSampleCreamScript(idx = 1) {
  return {
    render_mode: "cream",
    title: { text: `Chủ đề ${idx}`, duration: 2.5, style: "simple" },
    outro: { file: "cu_outro.mp4", text: "Theo dõi Cú Thông Minh nhé!", duration: 4.0 },
    scenes: [
      {
        layout: "figure",
        tag: "Mở đầu",
        mascot: "cu-thong-minh",
        mascot_pose: "react_surprised",
        emphasis: ["bí mật"],
        visual: { emoji: "🤯" },
        sfx: true,
        voice_text: "Bạn có biết bí mật nhỏ này giúp làm việc hiệu quả hơn mỗi ngày không?",
      },
      {
        layout: "pills",
        mascot: "cu-thong-minh",
        mascot_pose: "idea_bulb",
        pills: ["BƯỚC 1", "BẮT ĐẦU NGAY"],
        emphasis: ["đơn giản"],
        sfx: true,
        voice_text: "Cách làm vô cùng đơn giản, chỉ cần chia nhỏ mục tiêu và tập trung hai mươi phút.",
      },
    ],
    caption: `Chủ đề ${idx}`,
    hashtags: ["#shorts", "#cuthongminh"],
  };
}

function addScriptSlot(idea = "", scriptObj = null) {
  const rawJson = scriptObj ? JSON.stringify(scriptObj, null, 2) : "";
  state.batchScripts.push({ idea, rawJson });
  renderBatchScriptsList();
}

function extractConcatJsonObjects(text) {
  const items = [];
  let i = 0;
  const n = text.length;
  while (i < n) {
    while (i < n && text[i] !== "{") i++;
    if (i >= n) break;
    let depth = 0;
    let inStr = false;
    let esc = false;
    const start = i;
    for (; i < n; i++) {
      const ch = text[i];
      if (inStr) {
        if (esc) esc = false;
        else if (ch === "\\") esc = true;
        else if (ch === '"') inStr = false;
      } else {
        if (ch === '"') inStr = true;
        else if (ch === "{") depth++;
        else if (ch === "}") {
          depth--;
          if (depth === 0) {
            items.push(JSON.parse(text.slice(start, i + 1)));
            i++;
            break;
          }
        }
      }
    }
    if (depth !== 0) {
      throw new Error("Dấu ngoặc nhọn { } chưa cân đối trong JSON");
    }
  }
  return items;
}

function parseScriptsText(rawText, fallbackIdea = "") {
  const trimmed = String(rawText || "").trim();
  if (!trimmed) return [];
  let parsedList = [];
  try {
    const parsed = JSON.parse(trimmed);
    parsedList = Array.isArray(parsed) ? parsed : [parsed];
  } catch (e) {
    parsedList = extractConcatJsonObjects(trimmed);
    if (!parsedList.length) throw e;
  }

  return parsedList.map((entry, idx) => {
    if (!entry || typeof entry !== "object" || Array.isArray(entry)) {
      throw new Error(`Phần tử #${idx + 1} không phải JSON object`);
    }
    let idea = "";
    let scriptObj = entry;
    if (entry.script && typeof entry.script === "object" && !Array.isArray(entry.scenes)) {
      idea = String(entry.idea || "").trim();
      scriptObj = entry.script;
    } else {
      idea = String(entry.idea || (scriptObj.title && scriptObj.title.text) || "").trim();
    }
    if (!idea && fallbackIdea) {
      idea = parsedList.length > 1 ? `${fallbackIdea} #${idx + 1}` : fallbackIdea;
    }
    return { idea, scriptObj };
  });
}

function inspectBatchScriptSlot(slot) {
  const raw = String(slot.rawJson || "").trim();
  if (!raw) return { ok: false, msg: "Chưa nhập JSON" };
  let cfg;
  try {
    cfg = JSON.parse(raw);
  } catch (e) {
    return { ok: false, msg: `Lỗi JSON: ${e.message}` };
  }
  if (!cfg || typeof cfg !== "object" || Array.isArray(cfg)) {
    return { ok: false, msg: "Script phải là JSON object" };
  }
  if (cfg.script && typeof cfg.script === "object" && !Array.isArray(cfg.scenes)) {
    cfg = cfg.script;
  }
  const scenes = cfg.scenes;
  if (!Array.isArray(scenes) || !scenes.length) {
    return { ok: false, msg: "Thiếu danh sách scenes[]" };
  }
  for (let i = 0; i < scenes.length; i++) {
    if (!String((scenes[i] && scenes[i].voice_text) || "").trim()) {
      return { ok: false, msg: `Cảnh ${i + 1} thiếu voice_text` };
    }
  }
  const mode = cfg.render_mode || (state.settings && state.settings.render_mode) || "visual";
  const est = computeEstimatedDuration(cfg);
  const autoIdea = String(slot.idea || (cfg.title && cfg.title.text) || "").trim();
  return {
    ok: true,
    cfg,
    idea: autoIdea,
    label: `${mode} • ${scenes.length} cảnh • ~${est.toFixed(1)}s`,
  };
}

function updateBatchScriptsSummary() {
  const results = state.batchScripts.map(inspectBatchScriptSlot);
  const validCount = results.filter((r) => r.ok).length;
  const total = results.length;
  const sumEl = $("batchScriptsSummary");
  sumEl.textContent = `${validCount}/${total} script hợp lệ`;
  sumEl.className = `pill ${total > 0 && validCount === total ? "ok" : validCount > 0 ? "warn" : "muted"}`;
  $("btnSubmitBatchScripts").disabled = total === 0 || validCount !== total;
}

function renderBatchScriptsList() {
  const listEl = $("batchScriptsList");
  if (!state.batchScripts.length) {
    listEl.innerHTML = `<div class="muted small" style="padding:12px;text-align:center;">Chưa có script nào. Chọn file .json, dán JSON ở trên hoặc bấm "+ Thêm ô Script mới".</div>`;
    updateBatchScriptsSummary();
    return;
  }

  listEl.innerHTML = state.batchScripts
    .map((slot, idx) => {
      const info = inspectBatchScriptSlot(slot);
      return `
        <div class="batch-script-card" data-bidx="${idx}">
          <div class="batch-script-head">
            <div class="batch-script-meta">
              <span class="scene-badge">Script #${idx + 1}</span>
              <span class="pill ${info.ok ? "ok" : "err"}" data-bstatus>${escapeHtml(info.ok ? info.label : info.msg)}</span>
            </div>
            <button type="button" class="btn danger small" data-bdel="${idx}">Xóa</button>
          </div>
          <input type="text" class="batch-script-idea" data-bidea="${idx}" value="${escapeHtml(slot.idea || "")}" placeholder="Tên job / ý tưởng (bỏ trống sẽ tự lấy từ title.text)..." />
          <textarea class="code-area" rows="6" data-bjson="${idx}" placeholder='Dán JSON script vào đây (gồm "title", "scenes": [...])...'>${escapeHtml(slot.rawJson || "")}</textarea>
        </div>
      `;
    })
    .join("");

  listEl.querySelectorAll("[data-bidea]").forEach((inp) => {
    inp.addEventListener("input", () => {
      const idx = Number(inp.dataset.bidea);
      state.batchScripts[idx].idea = inp.value;
    });
  });

  listEl.querySelectorAll("[data-bjson]").forEach((ta) => {
    ta.addEventListener("input", () => {
      const idx = Number(ta.dataset.bjson);
      state.batchScripts[idx].rawJson = ta.value;
      const card = ta.closest(".batch-script-card");
      const badge = card.querySelector("[data-bstatus]");
      const info = inspectBatchScriptSlot(state.batchScripts[idx]);
      badge.className = `pill ${info.ok ? "ok" : "err"}`;
      badge.textContent = info.ok ? info.label : info.msg;
      updateBatchScriptsSummary();
    });
  });

  listEl.querySelectorAll("[data-bdel]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const idx = Number(btn.dataset.bdel);
      state.batchScripts.splice(idx, 1);
      renderBatchScriptsList();
    });
  });

  updateBatchScriptsSummary();
}

async function handleBatchScriptFiles(fileList) {
  const files = Array.from(fileList || []);
  if (!files.length) return;
  let added = 0;
  for (const file of files) {
    try {
      const text = await file.text();
      const stem = file.name.replace(/\.json$/i, "");
      const parsed = parseScriptsText(text, stem);
      for (const item of parsed) {
        if (state.batchScripts.length === 1 && !state.batchScripts[0].rawJson.trim()) {
          state.batchScripts[0] = { idea: item.idea, rawJson: JSON.stringify(item.scriptObj, null, 2) };
        } else {
          state.batchScripts.push({ idea: item.idea, rawJson: JSON.stringify(item.scriptObj, null, 2) });
        }
        added++;
      }
    } catch (err) {
      toast(`File ${file.name}: ${err.message}`, "err");
    }
  }
  if (added > 0) {
    openBatchScriptsModal();
    toast(`Đã nạp ${added} script từ file`);
  }
}

$("btnOpenBatchScriptsModal").addEventListener("click", openBatchScriptsModal);
$("btnCloseBatchScriptsModal").addEventListener("click", closeBatchScriptsModal);
$("btnCancelBatchScripts").addEventListener("click", closeBatchScriptsModal);
$("batchScriptsModal").addEventListener("click", (e) => {
  if (e.target === $("batchScriptsModal")) closeBatchScriptsModal();
});

$("quickBatchScriptFiles").addEventListener("change", async (e) => {
  await handleBatchScriptFiles(e.target.files);
  e.target.value = "";
});
$("modalBatchScriptFiles").addEventListener("change", async (e) => {
  await handleBatchScriptFiles(e.target.files);
  e.target.value = "";
});

$("btnAddScriptSlot").addEventListener("click", () => addScriptSlot("", null));
$("btnAddSampleScriptSlot").addEventListener("click", () => {
  const idx = state.batchScripts.length + 1;
  const sample = makeSampleCreamScript(idx);
  if (state.batchScripts.length === 1 && !state.batchScripts[0].rawJson.trim()) {
    state.batchScripts[0] = { idea: sample.title.text, rawJson: JSON.stringify(sample, null, 2) };
    renderBatchScriptsList();
  } else {
    addScriptSlot(sample.title.text, sample);
  }
});

$("btnParseBulkScripts").addEventListener("click", () => {
  const raw = $("bulkScriptPasteInput").value.trim();
  if (!raw) {
    toast("Hãy dán JSON script vào ô trước", "err");
    return;
  }
  try {
    const parsed = parseScriptsText(raw);
    if (!parsed.length) {
      toast("Không tìm thấy script JSON nào", "err");
      return;
    }
    for (const item of parsed) {
      if (state.batchScripts.length === 1 && !state.batchScripts[0].rawJson.trim()) {
        state.batchScripts[0] = { idea: item.idea, rawJson: JSON.stringify(item.scriptObj, null, 2) };
      } else {
        state.batchScripts.push({ idea: item.idea, rawJson: JSON.stringify(item.scriptObj, null, 2) });
      }
    }
    $("bulkScriptPasteInput").value = "";
    renderBatchScriptsList();
    toast(`Đã nạp ${parsed.length} script vào danh sách`);
  } catch (err) {
    toast(`Lỗi phân tích JSON: ${err.message}`, "err");
  }
});

$("btnClearBatchScripts").addEventListener("click", () => {
  state.batchScripts = [];
  renderBatchScriptsList();
});

$("btnSubmitBatchScripts").addEventListener("click", async () => {
  const items = [];
  for (let i = 0; i < state.batchScripts.length; i++) {
    const info = inspectBatchScriptSlot(state.batchScripts[i]);
    if (!info.ok) {
      toast(`Script #${i + 1}: ${info.msg}`, "err");
      return;
    }
    items.push({
      idea: info.idea || `Script ${i + 1}`,
      script: info.cfg,
    });
  }
  if (!items.length) {
    toast("Chưa có script nào để render", "err");
    return;
  }

  const autoRender = $("batchScriptsAutoRender").checked;
  $("btnSubmitBatchScripts").disabled = true;
  try {
    const res = await api("/api/jobs/batch_scripts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ items, auto_render: autoRender }),
    });
    state.batchScripts = [];
    closeBatchScriptsModal();
    toast(
      autoRender
        ? `Đã tạo ${res.count} job và đưa vào hàng đợi Render!`
        : `Đã tạo ${res.count} job sẵn sàng render`
    );
    await loadJobs();
    if (res.created && res.created[0]) {
      await selectJob(res.created[0]);
    }
  } catch (err) {
    toast(err.message, "err");
  } finally {
    updateBatchScriptsSummary();
  }
});

// ---------- INIT ----------
(async function init() {
  initStudio();
  await Promise.all([loadHealth(), loadSettings(), loadMusic(), loadJobs()]);
  if (state.jobs.length > 0) {
    await selectJob(state.jobs[0].slug);
  }
})();
