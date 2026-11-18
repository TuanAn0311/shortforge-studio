/* Facebook posting tab. All displayed times use GMT+7. */
const posting = { sources: [], posts: [], selected: new Set(), mode: "single", filter: "all",
  preview: [], configured: false, busy: false, confirmAction: null, opener: null };
const postEsc = (v) => escapeHtml(String(v ?? ""));
const postJson = (body) => ({ method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
const postNow = () => new Date(Date.now() + 7 * 3600000);
const postIso = (value) => value ? value + ":00+07:00" : "";
const postFmt = (iso) => iso ? new Intl.DateTimeFormat("vi-VN", {
  weekday: "long", day: "2-digit", month: "2-digit", year: "numeric",
  hour: "2-digit", minute: "2-digit", timeZone: "Asia/Ho_Chi_Minh"
}).format(new Date(iso)) + " (GMT+7)" : "Chưa đặt giờ";
const postError = (message) => '<div class="post-empty">⚠ ' + postEsc(message) +
  ' <button class="btn secondary small" onclick="loadPosting()">Thử lại</button></div>';
const postStatus = { pending: ["⏳", "Chờ"], scheduled: ["✓", "Đã lên lịch"],
  published: ["✓", "Đã đăng"],
  remote_missing: ["↷", "Không còn lịch Facebook"],
  failed: ["!", "Lỗi"], skipped: ["↷", "Bỏ qua"], submitting: ["…", "Đang gửi"],
  needs_review: ["?", "Cần kiểm tra"] };

async function loadPosting() {
  $("postSources").innerHTML = $("postQueue").innerHTML = '<div class="post-skeleton">Đang tải…</div>';
  try {
    const [s, p, c] = await Promise.all([api("/api/posts/sources"), api("/api/posts"), api("/api/posts/status")]);
    posting.sources = s.sources; posting.posts = p.posts.filter(x => !x.hidden); posting.configured = c.configured;
    posting.selected = new Set([...posting.selected].filter(v => posting.sources.some(x => x.filename === v)));
    $("postConnection").innerHTML = c.configured
      ? '<span class="pill ok">✓ Đã kết nối Facebook</span>'
      : '<span class="pill warn">⚠ Chưa kết nối Facebook</span> Bạn vẫn có thể xếp lịch, nhưng không gửi được. Xem hướng dẫn trong Cài đặt.';
    renderPostSources(); renderPostQueue(); renderPostPlanner();
    $("postSync").disabled = !posting.configured || postSyncBusy;
    if (posting.configured && Date.now() - postLastSync > 60000 && !postSyncBusy) syncPostSchedule();
  } catch (err) {
    $("postSources").innerHTML = postError(err.message);
    $("postQueue").innerHTML = postError(err.message);
    toast("Không tải được tab Đăng bài. Hãy thử lại.", "err");
  }
}

let postLastSync = 0, postSyncBusy = false;
async function syncPostSchedule() {
  if (postSyncBusy) return;
  postSyncBusy = true; postLastSync = Date.now();
  const btn = $("postSync");
  btn.disabled = true; btn.textContent = "Đang đọc lịch Facebook…";
  $("postSyncStatus").textContent = "Đang đối chiếu lịch trên Facebook với hàng đợi…";
  try {
    const result = await api("/api/posts/sync", postJson({}));
    $("postSyncStatus").textContent = `Facebook có ${result.remote_total || 0} bài đang lên lịch. Đã đối chiếu ${result.checked} bản ghi, khôi phục ${result.restored || 0}, cập nhật ${result.updated} giờ đăng, gỡ ${result.removed || 0} bài khỏi lịch giữ chỗ.` +
      (result.warnings.length ? " " + result.warnings.join(" ") : "");
    posting.posts = (await api("/api/posts")).posts.filter(x => !x.hidden);
    renderPostQueue();
    if (posting.mode === "batch") refreshPostPreview();
  } catch (err) {
    $("postSyncStatus").textContent = err.message + " Lịch trong Studio chưa được cập nhật.";
  } finally {
    postSyncBusy = false; btn.disabled = !posting.configured;
    btn.textContent = "↻ Đồng bộ lịch từ Facebook";
  }
}
$("postSync").onclick = syncPostSchedule;

function renderPostSources() {
  const term = $("postSearch").value.toLocaleLowerCase("vi");
  const rows = posting.sources.filter(x => x.filename.toLocaleLowerCase("vi").includes(term));
  $("postSelectedCount").textContent = `Đã chọn ${posting.selected.size} video`;
  $("postSources").innerHTML = !posting.sources.length
    ? '<div class="post-empty">▣ Chưa có video mới. Render video có caption để bắt đầu.</div>'
    : !rows.length ? '<div class="post-empty">Không tìm thấy video phù hợp.</div>'
    : rows.map(x => `<label class="post-source"><input type="checkbox" data-post-select="${postEsc(x.filename)}" ${posting.selected.has(x.filename) ? "checked" : ""}>
      <span class="post-thumb">▶</span><span><strong>${postEsc(x.filename)}</strong><small>Mới · ${x.duration_sec == null ? "Chưa rõ thời lượng" : x.duration_sec + " giây"} · ${postFmt(x.created_at)}</small></span></label>`).join("");
  $("postSources").querySelectorAll("[data-post-select]").forEach(el => el.onchange = () => {
    el.checked ? posting.selected.add(el.dataset.postSelect) : posting.selected.delete(el.dataset.postSelect);
    renderPostSources(); renderPostPlanner();
  });
}

const postCaptionDrafts = new Map();
let postCaptionSource = null;
$("postCaption").addEventListener("input", () => {
  if (postCaptionSource) postCaptionDrafts.set(postCaptionSource, $("postCaption").value);
});

function renderPostPlanner() {
  const chosen = [...posting.selected];
  const one = posting.sources.find(x => x.filename === chosen[0]);
  $("postSingleName").textContent = one ? one.filename : "Chọn một video ở cột bên trái.";
  $("postPlayer").classList.toggle("hidden", !one);
  const videoSrc = one ? "/api/outputs/" + encodeURIComponent(one.filename) : "";
  if ($("postPlayer").getAttribute("src") !== videoSrc) $("postPlayer").src = videoSrc;
  $("postSaveSingle").disabled = chosen.length !== 1 || posting.busy;
  $("postScheduleFacebook").disabled = chosen.length !== 1 || !posting.configured || posting.busy;
  $("postScheduleFacebook").title = posting.configured ? "Gửi lịch lên Facebook sau khi xác nhận" : "Chưa cấu hình Facebook";
  $("postPublishNow").disabled = chosen.length !== 1 || !posting.configured || posting.busy;
  if (one) {
    const filename = one.filename;
    postCaptionSource = filename;
    $("postCaption").value = postCaptionDrafts.has(filename) ? postCaptionDrafts.get(filename) : one.caption_preview || "";
    if (!postCaptionDrafts.has(filename)) {
      fetch("/api/posts/source_caption/" + encodeURIComponent(filename)).then(r => r.ok ? r.text() : Promise.reject())
        .then(text => {
          if (!postCaptionDrafts.has(filename)) postCaptionDrafts.set(filename, text);
          if (postCaptionSource === filename) $("postCaption").value = postCaptionDrafts.get(filename);
        }).catch(() => {});
    }
  } else { postCaptionSource = null; $("postCaption").value = ""; }
  renderPostWhen();
  if (posting.mode === "batch") refreshPostPreview();
}

function renderPostWhen() {
  const value = $("postWhen").value, dt = value ? new Date(postIso(value)) : null;
  let message = value ? "Sẽ đăng vào " + postFmt(postIso(value)) : "Chọn ngày và giờ đăng.";
  const delta = dt ? dt.getTime() - Date.now() : 0;
  const invalid = !dt || delta < 15 * 60000 || delta > 30 * 86400000;
  if (dt && invalid) message = delta < 15 * 60000 ? "Giờ đăng phải cách hiện tại ít nhất 15 phút." : "Chỉ xếp lịch trong 30 ngày tới.";
  $("postWhenHint").textContent = message;
  $("postWhenHint").classList.toggle("post-error", invalid && !!dt);
  $("postSaveSingle").disabled = posting.selected.size !== 1 || invalid || posting.busy;
  $("postScheduleFacebook").disabled = posting.selected.size !== 1 || invalid || !posting.configured || posting.busy;
}

let postPreviewTimer;
function refreshPostPreview() {
  clearTimeout(postPreviewTimer);
  postPreviewTimer = setTimeout(async () => {
    const videos = [...posting.selected];
    if (!videos.length) { posting.preview = []; $("postPreview").innerHTML = '<div class="post-empty">Chọn video để xem lịch.</div>'; $("postApply").disabled = true; return; }
    $("postPreview").innerHTML = '<div class="post-skeleton">Đang tạo lịch xem trước…</div>';
    try {
      const data = await api("/api/posts/preview", postJson({ videos,
        start_date: $("postStart").value, slots: $("postSlots").value.split(/\s+/).filter(Boolean),
        skip_weekends: $("postSkipWeekend").checked }));
      posting.preview = data.rows;
      renderPostPreview();
    } catch (err) { posting.preview = []; $("postPreview").innerHTML = postError(err.message); $("postApply").disabled = true; }
  }, 220);
}

function renderPostPreview() {
  const rows = posting.preview, times = rows.map(r => r.publish_at);
  let errors = 0;
  $("postPreview").innerHTML = rows.map((r, i) => {
    const dup = times.indexOf(r.publish_at) !== i;
    const occupied = posting.posts.some(x => ["pending","scheduled","submitting","needs_review","failed"].includes(x.status) && x.publish_at === r.publish_at);
    const warning = r.warning || (dup ? "Trùng giờ trong bản xem trước" : occupied ? "Khung giờ đã có video" : "");
    if (warning) errors++;
    return `<div class="post-preview-row ${warning ? "post-error" : ""}">
      <span>${i + 1}. ${postEsc(r.video)}</span>
      <input type="datetime-local" data-row-time="${i}" value="${postEsc(r.publish_at.slice(0,16))}" aria-label="Giờ đăng video ${i+1}">
      <span>${postEsc(warning)}</span>
      <button class="btn secondary small" data-row-up="${i}" aria-label="Đưa video lên">↑ Lên</button>
      <button class="btn secondary small" data-row-down="${i}" aria-label="Đưa video xuống">↓ Xuống</button></div>`;
  }).join("");
  $("postBatchSummary").textContent = `${rows.length} video, ${rows.length ? postFmt(rows[0].publish_at) : ""} đến ${rows.length ? postFmt(rows.at(-1).publish_at) : ""}, ${errors} cảnh báo`;
  $("postApply").disabled = !rows.length || errors > 0 || posting.busy;
  $("postApplyFacebook").disabled = !rows.length || errors > 0 || !posting.configured || posting.busy;
  $("postApplyFacebook").title = posting.configured ? "Gửi tất cả lịch này lên Facebook sau khi xác nhận" : "Chưa cấu hình Facebook";
  $("postPreview").querySelectorAll("[data-row-time]").forEach(el => el.onchange = () => {
    const row = posting.preview[Number(el.dataset.rowTime)];
    row.publish_at = postIso(el.value);
    const ms = new Date(row.publish_at).getTime() - Date.now();
    row.warning = ms < 15*60000 ? "Giờ quá gần" : ms > 30*86400000 ? "Giờ quá xa" : "";
    renderPostPreview();
  });
  for (const dir of ["up", "down"]) $("postPreview").querySelectorAll("[data-row-" + dir + "]").forEach(el => el.onclick = () => {
    const i = Number(el.dataset["row" + dir[0].toUpperCase() + dir.slice(1)]), j = i + (dir === "up" ? -1 : 1);
    if (j < 0 || j >= rows.length) return;
    [rows[i].video, rows[j].video] = [rows[j].video, rows[i].video];
    renderPostPreview();
  });
}

function eligiblePosts() {
  return posting.posts.filter(x => x.status === "pending" && x.publish_at &&
    new Date(x.publish_at).getTime() - Date.now() >= 15*60000 &&
    new Date(x.publish_at).getTime() - Date.now() <= 30*86400000);
}

function renderPostQueue() {
  const cats = [["all","Tất cả"],["pending","Chờ"],["scheduled","Đã lên lịch"],
    ["failed","Lỗi"],["skipped","Bỏ qua"],["remote_missing","Lưu trữ"]];
  $("postFilters").innerHTML = cats.map(([key,label]) => `<button class="btn secondary small ${posting.filter===key?"active":""}" data-filter="${key}">${label} (${key==="all"?posting.posts.filter(x=>x.status!=="remote_missing").length:posting.posts.filter(x=>x.status===key).length})</button>`).join("");
  $("postFilters").querySelectorAll("[data-filter]").forEach(el => el.onclick = () => { posting.filter=el.dataset.filter; renderPostQueue(); });
  const ready = eligiblePosts();
  $("postSubmit").textContent = `Gửi ${ready.length} video đến hạn`;
  $("postSubmit").disabled = !ready.length || !posting.configured || posting.busy;
  $("postSubmit").title = posting.configured ? (!ready.length ? "Chưa có video đủ điều kiện" : "") : "Chưa cấu hình Facebook";
  const rows = [...posting.posts].filter(x => posting.filter === "all" ? x.status !== "remote_missing" : x.status === posting.filter)
    .sort((a,b) => (a.publish_at || "").localeCompare(b.publish_at || ""));
  $("postQueue").innerHTML = !posting.posts.length
    ? '<div class="post-empty">▣ Chưa có video nào được xếp lịch. Chọn video ở cột bên trái để bắt đầu.</div>'
    : !rows.length ? '<div class="post-empty">Không có bài ở trạng thái này.</div>'
    : rows.map(x => {
      const [icon,label] = postStatus[x.status] || ["?","Không rõ"];
      const actions = x.status === "pending" || x.status === "failed"
        ? `<button class="btn secondary small" data-post-action="reschedule" data-idx="${x.idx}">Sửa giờ</button>
           ${x.status==="failed"?`<button class="btn secondary small" data-post-action="retry" data-idx="${x.idx}">Thử lại</button>`:""}
           <button class="btn secondary small" data-post-action="skip" data-idx="${x.idx}">Bỏ qua</button>`
        : x.status === "skipped" ? `<button class="btn secondary small" data-post-action="restore" data-idx="${x.idx}">Khôi phục</button>` : "";
      return `<article class="post-item" data-list-id="${x.idx}" data-list-status="${x.status}"><div><span class="pill ${x.status==="scheduled"?"ok":x.status==="failed"?"err":"muted"}">${icon} ${label}</span> #${x.idx+1}</div>
        <strong>${postEsc(x.video)}</strong><small>${postFmt(x.publish_at)}</small>
        ${x.error ? `<p class="post-error">${postEsc(x.error)}</p>` : ""}
        ${x.sync_error ? `<p class="small muted">${postEsc(x.sync_error)}</p>` : ""}
        ${x.fb_video_id ? `<a href="https://www.facebook.com/watch/?v=${encodeURIComponent(x.fb_video_id)}" target="_blank" rel="noopener">Mở trên Facebook</a>` : ""}
        <div class="btn-row">${actions}</div></article>`;
    }).join("");
  $("postQueue").querySelectorAll("[data-post-action]").forEach(el => el.onclick = () => postChange(el));
}

async function postChange(button) {
  const idx = Number(button.dataset.idx), action = button.dataset.postAction;
  const originalLabel = button.textContent;
  let body = {};
  if (action === "reschedule") {
    const old = posting.posts.find(x => x.idx === idx);
    openPostTimeEditor(old, button);
    return;
  }
  button.disabled = true; button.textContent = "Đang lưu…";
  try {
    await api(`/api/posts/${idx}/${action}`, postJson(body));
    toast("Đã cập nhật hàng đợi."); await loadPosting();
  } catch (err) {
    toast(err.message, "err");
    button.disabled = false;
    button.textContent = originalLabel;
  }
}

let postTimeTarget = null, postTimeOpener = null;
function openPostTimeEditor(item, opener) {
  postTimeTarget = item.idx;
  postTimeOpener = opener;
  $("postEditTimeVideo").textContent = item.video;
  $("postEditTimeValue").value = (item.publish_at || "").slice(0,16);
  $("postEditTimeHint").textContent = "Chọn thời điểm cách hiện tại ít nhất 15 phút và trong 30 ngày tới.";
  $("postEditTime").showModal();
  $("postEditTimeValue").focus();
}
$("postEditTimeCancel").onclick = () => $("postEditTime").close();
$("postEditTime").addEventListener("close", () => postTimeOpener?.focus());
$("postEditTimeSave").onclick = async () => {
  const btn = $("postEditTimeSave"), value = $("postEditTimeValue").value;
  const when = postIso(value), delta = new Date(when).getTime() - Date.now();
  if (!value || !Number.isFinite(delta) || delta < 900000 || delta > 30*86400000) {
    $("postEditTimeHint").textContent = "Giờ chưa hợp lệ. Hãy chọn trong khoảng 15 phút đến 30 ngày tới.";
    $("postEditTimeValue").focus(); return;
  }
  btn.disabled = true; btn.textContent = "Đang lưu…";
  try {
    await api("/api/posts/" + postTimeTarget + "/reschedule", postJson({publish_at:when}));
    $("postEditTime").close(); toast("Đã cập nhật giờ đăng."); await loadPosting();
  } catch (err) { $("postEditTimeHint").textContent = err.message; }
  finally { btn.disabled = false; btn.textContent = "Lưu thay đổi"; }
};

function postConfirm(title, html, label, action) {
  if (posting.busy) { toast("Đang gửi video. Hãy đợi kết quả trước khi gửi tiếp.", "err"); return; }
  posting.opener = document.activeElement; posting.confirmAction = action;
  $("postConfirmTitle").textContent = title;
  $("postConfirmBody").innerHTML = html;
  $("postConfirmGo").textContent = label;
  $("postUploadStatus").classList.add("hidden");
  $("postCancel").textContent = "Hủy";
  $("postConfirm").showModal();
  $("postCancel").focus();
}

$("postCancel").onclick = () => $("postConfirm").close();
$("postConfirm").addEventListener("close", () => { posting.confirmAction=null; posting.opener?.focus(); });
$("postConfirmGo").onclick = async () => {
  if (posting.busy) return;
  const action = posting.confirmAction;
  if (!action) return;
  posting.busy = true;
  const started = Date.now();
  $("postCancel").textContent = "Đóng cửa sổ";
  $("postUploadStatus").classList.remove("hidden");
  function showElapsed() {
    const seconds = Math.floor((Date.now() - started) / 1000);
    $("postUploadStatus").textContent = `Đang tải video và chờ phản hồi Facebook · ${Math.floor(seconds/60)} phút ${seconds%60} giây. ` +
      (seconds >= 60 ? "Thời gian phụ thuộc dung lượng video, tốc độ upload và phản hồi của Facebook. " : "Studio đang gửi cả file video, không chỉ giờ đăng. ") +
      "Đóng cửa sổ này không hủy upload. Giữ Studio và máy đang chạy đến khi có kết quả; không gửi lại video.";
  }
  showElapsed();
  const timer = setInterval(showElapsed, 1000);
  $("postConfirmGo").disabled = true; $("postConfirmGo").textContent = "Đang gửi…";
  try { await action(); $("postConfirm").close(); }
  catch (err) { toast(err.message + " Hãy kiểm tra Page và thử lại.", "err"); }
  finally {
    clearInterval(timer); posting.busy = false;
    $("postConfirmGo").disabled = false;
    $("postUploadStatus").classList.add("hidden");
    $("postCancel").textContent = "Hủy";
    $("postConfirmGo").textContent = "Đã xử lý · đóng và kiểm tra hàng đợi";
    posting.confirmAction = null;
    renderPostQueue(); renderPostWhen();
  }
};
$("postSearch").oninput = renderPostSources;
$("postSelectAll").onclick = () => { posting.sources.forEach(x=>posting.selected.add(x.filename)); renderPostSources(); renderPostPlanner(); };
$("postClear").onclick = () => { posting.selected.clear(); renderPostSources(); renderPostPlanner(); };
document.querySelectorAll(".post-mode").forEach(btn => btn.onclick = () => {
  posting.mode=btn.dataset.mode;
  document.querySelectorAll(".post-mode").forEach(b=>b.classList.toggle("active", b===btn));
  $("postSingle").classList.toggle("hidden", posting.mode!=="single");
  $("postBatch").classList.toggle("hidden", posting.mode!=="batch");
  renderPostPlanner();
});
$("postWhen").oninput = renderPostWhen;
document.querySelectorAll(".post-quick").forEach(btn => btn.onclick = () => {
  const now=postNow(), d=new Date(now);
  if (btn.dataset.quick==="hour") d.setUTCHours(d.getUTCHours()+1);
  else if (btn.dataset.quick==="tonight") { d.setUTCHours(20,0,0,0); if (d<=now) d.setUTCDate(d.getUTCDate()+1); }
  else { d.setUTCDate(d.getUTCDate()+1); d.setUTCHours(7,30,0,0); }
  $("postWhen").value=d.toISOString().slice(0,16); renderPostWhen();
});
$("postCopy").onclick = async () => { await navigator.clipboard.writeText($("postCaption").value); toast("Đã sao chép caption."); };
$("postSaveSingle").onclick = async () => {
  const button=$("postSaveSingle"); button.disabled=true; button.textContent="Đang lưu…";
  try {
    const result=await api("/api/posts/schedule", postJson({ videos:[...posting.selected], publish_at:[postIso($("postWhen").value)] }));
    if (result.errors.length) throw new Error(result.errors[0].error);
    toast("Đã lưu lịch đăng."); await loadPosting();
  } catch (err) { toast(err.message + " Hãy chỉnh giờ và thử lại.", "err"); }
  finally { button.textContent="Chỉ lưu hàng đợi"; renderPostWhen(); }
};
async function postScheduleAndSend(videos, times) {
  try {
    const scheduled = await api("/api/posts/schedule", postJson({videos, publish_at:times}));
    if (scheduled.errors.length) throw new Error(scheduled.errors.map(x=>x.video+": "+x.error).join("; "));
    const sent = await api("/api/posts/submit_selected", postJson({
      indices: scheduled.created.map(x=>x.idx), confirmed:true
    }));
    const ok = sent.results.filter(x=>x.status==="scheduled").length;
    const review = sent.results.filter(x=>x.status==="needs_review").length;
    toast(`Facebook đã nhận lịch ${ok}/${videos.length} video${review ? "; " + review + " video cần kiểm tra trên Page" : ""}.`,
      ok===videos.length ? "ok" : "err");
  } finally { await loadPosting(); }
}
$("postScheduleFacebook").onclick = () => {
  const video=[...posting.selected][0], when=postIso($("postWhen").value);
  postConfirm("Xác nhận lên lịch trên Facebook",
    `<p>Gửi video <strong>${postEsc(video)}</strong> lên Facebook ngay và đặt giờ đăng <strong>${postFmt(when)}</strong>. Khi Facebook nhận lịch, máy có thể tắt.</p>`,
    "Gửi lịch lên Facebook", async () => { await postScheduleAndSend([video],[when]); });
};
$("postPublishNow").onclick = () => {
  const video=[...posting.selected][0];
  postConfirm("Đăng video ngay", `<p>Đăng công khai ngay video <strong>${postEsc(video)}</strong> lên Facebook Page?</p>`,
    "Đăng ngay", async () => {
      const result=await api("/api/posts/publish_now",postJson({video,confirmed:true}));
      toast(result.post.status==="published"?"Đã đăng video.":"Kết quả chưa rõ; kiểm tra Page trước khi thử lại.");
      await loadPosting();
    });
};
for (const id of ["postStart","postSlots","postSkipWeekend"]) $(id).addEventListener("input", refreshPostPreview);
$("postStart").value=postNow().toISOString().slice(0,10);
$("postApply").onclick = async () => {
  const button=$("postApply"); button.disabled=true; button.textContent="Đang lưu…";
  try {
    const result=await api("/api/posts/schedule",postJson({videos:posting.preview.map(x=>x.video),publish_at:posting.preview.map(x=>x.publish_at)}));
    if (result.errors.length) throw new Error(result.errors.map(x=>x.video+": "+x.error).join("; "));
    toast(`Đã xếp lịch ${result.created.length} video.`); await loadPosting();
  } catch(err) { toast(err.message+" Hãy xem lại lịch.", "err"); }
  finally { button.textContent="Chỉ lưu hàng đợi"; renderPostPreview(); }
};
$("postApplyFacebook").onclick = () => {
  const rows=posting.preview;
  if (!rows.length) return;
  postConfirm("Xác nhận lên lịch hàng loạt trên Facebook",
    `<p>Gửi ${rows.length} video lên Facebook ngay, lịch từ ${postFmt(rows[0].publish_at)} đến ${postFmt(rows.at(-1).publish_at)}. Khi Facebook nhận lịch, máy có thể tắt.</p>
     <ol>${rows.slice(0,5).map(x=>`<li>${postEsc(x.video)} — ${postFmt(x.publish_at)}</li>`).join("")}</ol>`,
    `Gửi lịch ${rows.length} video`, async () => {
      await postScheduleAndSend(rows.map(x=>x.video), rows.map(x=>x.publish_at));
    });
};
$("postDryRun").onclick = async () => {
  try {
    const data=await api("/api/posts/submit",postJson({dry_run:true}));
    $("postDryResult").classList.remove("hidden");
    $("postDryResult").textContent=data.results.length
      ? data.results.map(x=>x.video+" → "+postFmt(x.publish_at)).join("\n")
      : "Không có video đủ điều kiện gửi.";
  } catch(err) { toast(err.message+" Hãy tải lại hàng đợi.", "err"); }
};
$("postSubmit").onclick = () => {
  const rows=eligiblePosts().sort((a,b)=>a.publish_at.localeCompare(b.publish_at));
  if (!rows.length) return;
  postConfirm("Xác nhận gửi lên Facebook",
    `<p>Sẽ gửi ${rows.length} video, từ ${postFmt(rows[0].publish_at)} đến ${postFmt(rows.at(-1).publish_at)}.</p>
      <ol>${rows.slice(0,5).map(x=>`<li>${postEsc(x.video)} — ${postFmt(x.publish_at)}</li>`).join("")}</ol>
      ${rows.length>5?"<p>Và "+(rows.length-5)+" video khác.</p>":""}`,
    `Gửi ${rows.length} video`, async () => {
      const result=await api("/api/posts/submit",postJson({dry_run:false,confirmed:true}));
      toast(`Đã xử lý ${result.results.length} video. Kiểm tra trạng thái hàng đợi.`);
      await loadPosting();
    });
};
