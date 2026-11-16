/* Resumable automation tab. Existing api() and toast() come from app.js. */
const autoUI = { jobs: [], streams: new Map(), status: null, selectedScript: null, confirm: null, opener: null, busy: false };
const autoStateLabels = {draft:"Bản nháp",generated:"Đã tạo",checked:"Đã kiểm tra",approved:"✓ Đã duyệt",
  rejected:"Đã từ chối",needs_review:"! Chờ duyệt",pending:"Chờ xử lý",rendering:"Đang render",
  done:"✓ Hoàn tất",failed:"! Cần xử lý",not_queued:"Chưa xếp lịch",queued:"Đang chờ gửi",
  scheduled:"✓ Facebook đã nhận lịch",skipped:"Đã bỏ qua"};
const autoEsc = (x) => escapeHtml(String(x ?? ""));
const autoBody = (x) => ({ method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(x) });
const autoIdeas = () => $("autoIdeas").value.split(/\r?\n/).map(x => x.trim()).filter(x => x && !x.startsWith("#"));
const autoMode = () => document.querySelector('input[name="autoMode"]:checked').value;

function autoConfirm(title, message, label, action) {
  autoUI.opener = document.activeElement; autoUI.confirm = action;
  $("autoDialogTitle").textContent = title;
  $("autoDialogBody").textContent = message;
  $("autoDialogGo").textContent = label;
  $("autoDialog").showModal(); $("autoDialogCancel").focus();
}
$("autoDialogCancel").onclick = () => $("autoDialog").close();
$("autoDialog").addEventListener("close", () => { autoUI.confirm = null; autoUI.opener?.focus(); });
$("autoDialogGo").onclick = async () => {
  const action = autoUI.confirm, btn = $("autoDialogGo");
  btn.disabled = true; btn.textContent = "Đang xử lý…";
  try { await action(); $("autoDialog").close(); }
  catch (err) { toast(err.message + " Hãy kiểm tra cài đặt và thử lại.", "err"); }
  finally { btn.disabled = false; }
};

async function loadAutomatic() {
  $("autoJobs").innerHTML = '<div class="post-skeleton">Đang tải job…</div>';
  try {
    const [s, j] = await Promise.all([api("/api/auto/status"), api("/api/auto/jobs")]);
    autoUI.status = s; autoUI.jobs = j.jobs;
    $("autoEnabled").checked = s.auto_publish_enabled;
    $("autoMax").value = s.max_posts_per_day;
    $("autoGap").value = s.min_gap_hours;
    $("autoBanned").value = s.auto_banned_keywords || "";
    $("autoStatus").innerHTML =
      `<span class="pill ${s.auto_publish_enabled ? "ok" : "warn"}">Đăng tự động: ${s.auto_publish_enabled ? "BẬT" : "TẮT"}</span>
       <span class="pill ${s.facebook_configured ? "ok" : "warn"}">Facebook: ${s.facebook_configured ? "đã cấu hình" : "chưa cấu hình"}</span>
       <p>Hôm nay đã xếp: ${s.today_scheduled}/${s.max_posts_per_day} video · Video tiếp theo: ${s.next_publish_at ? new Intl.DateTimeFormat("vi-VN", { timeZone:"Asia/Ho_Chi_Minh", dateStyle:"medium", timeStyle:"short" }).format(new Date(s.next_publish_at)) : "chưa có"}</p>`;
    renderAutoJobs();
  } catch(err) {
    $("autoStatus").textContent = "Không tải được trạng thái.";
    $("autoJobs").innerHTML = `<div class="post-empty">Lỗi tải: ${autoEsc(err.message)} <button class="btn secondary small" onclick="loadAutomatic()">Thử lại</button></div>`;
  }
}

function renderAutoJobs() {
  const jobs = autoUI.jobs;
  $("autoJobs").innerHTML = !jobs.length
    ? '<div class="post-empty">▣ Chưa có job tự động. Nhập một ý tưởng để bắt đầu.</div>'
    : jobs.map(j => {
      const statuses = [["Kịch bản",j.script],["Render",j.render],["Đăng",j.publish]];
      const progress = [j.script === "approved", j.render === "done", ["queued","scheduled"].includes(j.publish)];
      const actions = j.script === "needs_review"
        ? `<button class="btn secondary small" data-auto-script="${autoEsc(j.slug)}">Xem kịch bản</button>`
        : j.script !== "rejected" && j.publish !== "scheduled"
          ? `<button class="btn secondary small" data-auto-resume="${autoEsc(j.slug)}">${j.error ? "Thử lại" : "Tiếp tục"}</button>` : "";
      return `<article class="auto-job" data-list-id="${autoEsc(j.slug)}" data-list-status="${autoEsc(j.error ? 'failed' : j.script === 'needs_review' ? 'needs_review' : j.render)}"><h3>${autoEsc(j.idea)}</h3>
        <div class="auto-badges">${statuses.map(([name,value])=>`<span class="pill ${["approved","done","scheduled"].includes(value)?"ok":["failed","needs_review"].includes(value)?"warn":"muted"}">${autoEsc(name)}: ${autoEsc(autoStateLabels[value] || value)}</span>`).join("")}</div>
        <div class="auto-progress" aria-label="Tiến trình 3 giai đoạn">${progress.map(on=>`<span class="${on?"done":""}"></span>`).join("")}</div>
        <p class="small muted">${autoEsc(j.message || j.stage)} · ${Number(j.progress||0)}%</p>
        ${j.error ? `<p class="post-error">${autoEsc(j.error)}</p>` : ""}
        <div class="btn-row">${actions}</div></article>`;
    }).join("");
  $("autoJobs").querySelectorAll("[data-auto-resume]").forEach(btn => btn.onclick = () => autoAction(btn.dataset.autoResume, "resume", btn));
  $("autoJobs").querySelectorAll("[data-auto-script]").forEach(btn => btn.onclick = () => showAutoScript(btn.dataset.autoScript));
  jobs.filter(j => !["done","failed"].includes(j.render) && j.script !== "needs_review" && j.script !== "rejected")
    .forEach(j => watchAuto(j.slug));
}

function watchAuto(slug) {
  if (autoUI.streams.has(slug)) return;
  const stream = new EventSource("/api/auto/jobs/" + encodeURIComponent(slug) + "/events");
  autoUI.streams.set(slug, stream);
  stream.addEventListener("status", () => refreshAutoJobs());
  stream.addEventListener("done", () => { stream.close(); autoUI.streams.delete(slug); loadAutomatic(); });
  stream.onerror = () => { stream.close(); autoUI.streams.delete(slug); setTimeout(refreshAutoJobs, 3000); };
}

let autoRefreshTimer;
function refreshAutoJobs() {
  clearTimeout(autoRefreshTimer);
  autoRefreshTimer = setTimeout(async () => {
    try { autoUI.jobs = (await api("/api/auto/jobs")).jobs; renderAutoJobs(); }
    catch (err) { toast("Không cập nhật được tiến trình. Hãy mở lại tab Tự động.", "err"); }
  }, 350);
}

async function autoAction(slug, action, button) {
  button.disabled = true; button.textContent = "Đang xử lý…";
  try {
    await api(`/api/auto/jobs/${encodeURIComponent(slug)}/${action}`, autoBody({}));
    toast("Đã tiếp tục job."); await loadAutomatic(); watchAuto(slug);
  } catch(err) { toast(err.message + " Hãy kiểm tra job rồi thử lại.", "err"); button.disabled=false; }
}

async function showAutoScript(slug) {
  try {
    const result = await api("/api/auto/jobs/" + encodeURIComponent(slug) + "/script");
    autoUI.selectedScript = slug;
    $("autoScriptBody").textContent = JSON.stringify(result.script, null, 2);
    $("autoScriptDialog").showModal(); $("autoScriptClose").focus();
  } catch(err) { toast(err.message + " Hãy thử lại.", "err"); }
}
$("autoScriptClose").onclick = () => $("autoScriptDialog").close();
$("autoApprove").onclick = async () => { const slug=autoUI.selectedScript; $("autoScriptDialog").close(); await autoAction(slug,"approve",$("autoApprove")); };
$("autoReject").onclick = async () => {
  const slug=autoUI.selectedScript;
  $("autoScriptDialog").close();
  autoConfirm("Từ chối kịch bản", "Job này sẽ dừng ở trạng thái từ chối và không render.", "Từ chối", async () => {
    await api("/api/auto/jobs/" + encodeURIComponent(slug) + "/reject", autoBody({}));
    toast("Đã từ chối kịch bản."); await loadAutomatic();
  });
};

$("autoIdeas").oninput = () => {
  const n=autoIdeas().length;
  $("autoIdeaCount").textContent = n + " ý tưởng hợp lệ";
  $("autoRunSingle").disabled = !n || autoUI.busy;
  $("autoRunBatch").disabled = !n || autoUI.busy;
};
async function startAuto(single) {
  const ideas = single ? autoIdeas().slice(0,1) : autoIdeas(), mode=autoMode();
  if (!ideas.length) return;
  let script = null;
  try {
    if ($("autoManualScript").value.trim()) script = JSON.parse($("autoManualScript").value);
    if (script && ideas.length !== 1) throw new Error("Kịch bản JSON thủ công chỉ dùng cho một ý tưởng.");
  } catch(err) { toast("Kịch bản JSON chưa hợp lệ: " + err.message, "err"); return; }
  const run = async () => {
    autoUI.busy=true; $("autoRunSingle").disabled=$("autoRunBatch").disabled=true;
    try {
      const result=await api("/api/auto/run",autoBody({ideas,mode,script}));
      toast("Đã tạo " + result.job_ids.length + " job tự động.");
      $("autoIdeas").value=""; $("autoManualScript").value=""; $("autoIdeas").oninput(); await loadAutomatic();
      result.job_ids.forEach(watchAuto);
    } finally { autoUI.busy=false; $("autoIdeas").oninput(); }
  };
  if (ideas.length>5) {
    autoConfirm("Xác nhận chạy danh sách",
      `Sẽ tạo ${ideas.length} video. Giới hạn đăng là ${autoUI.status?.max_posts_per_day||3} video/ngày. Lượt gọi AI có thể phát sinh chi phí theo nhà cung cấp.`,
      `Chạy ${ideas.length} ý tưởng`, run);
  } else run().catch(err=>toast(err.message+" Hãy kiểm tra cấu hình AI.", "err"));
}
$("autoRunSingle").onclick=()=>startAuto(true);
$("autoRunBatch").onclick=()=>startAuto(false);
$("autoSaveSettings").onclick=async () => {
  const enabled=$("autoEnabled").checked, was=autoUI.status?.auto_publish_enabled;
  const save=async () => {
    const btn=$("autoSaveSettings"); btn.disabled=true; btn.textContent="Đang lưu…";
    try {
      await api("/api/auto/settings",autoBody({auto_publish_enabled:enabled,
        auto_max_posts_per_day:Number($("autoMax").value), auto_min_gap_hours:Number($("autoGap").value),
        auto_banned_keywords:$("autoBanned").value}));
      toast("Đã lưu cài đặt tự động."); await loadAutomatic();
    } finally { btn.disabled=false; btn.textContent="Lưu cài đặt tự động"; }
  };
  if (enabled && !was) autoConfirm("Bật đăng tự động",
    `Khi bật, các job chọn Render và xếp lịch có thể gửi video lên Facebook. Giới hạn ${$("autoMax").value} video/ngày.`,
    "Bật đăng tự động", save);
  else save().catch(err=>toast(err.message+" Hãy kiểm tra giá trị.", "err"));
};
