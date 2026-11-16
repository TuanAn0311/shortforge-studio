/* Keep local development assets fresh without discarding edits. */
(() => {
  const key = "shortforge.activeTab";
  let baseline = null, edited = false, disabled = false, banner = null;
  document.querySelectorAll(".nav-btn[data-tab]").forEach(button => {
    button.addEventListener("click", () => { try { sessionStorage.setItem(key, button.dataset.tab); } catch (_) {} });
  });
  try {
    const tab = sessionStorage.getItem(key);
    const button = [...document.querySelectorAll(".nav-btn[data-tab]")].find(b => b.dataset.tab === tab);
    if (button && !button.classList.contains("active")) button.click();
  } catch (_) {}
  document.addEventListener("input", event => {
    if (event.isTrusted && event.target.matches("input,textarea,select,[contenteditable]")) edited = true;
  });
  function refresh() {
    const busy = (typeof posting !== "undefined" && posting.busy) ||
      (typeof autoUI !== "undefined" && autoUI.busy) || document.querySelector("dialog[open]");
    if (!edited && !busy) { location.reload(); return; }
    if (banner) return;
    banner = document.createElement("div");
    banner.className = "live-update-banner";
    banner.setAttribute("role", "status");
    const text = document.createElement("span");
    text.textContent = "Studio có bản cập nhật. Hoàn tất hoặc lưu nội dung đang sửa trước khi tải lại.";
    const button = document.createElement("button");
    button.className = "btn primary small"; button.textContent = "Tải bản mới";
    button.onclick = () => location.reload();
    banner.append(text, button); document.body.appendChild(banner);
  }
  async function check() {
    try {
      if (!document.hidden) {
        const response = await fetch("/api/dev/revision", {cache:"no-store"});
        if (response.ok) {
          const data = await response.json();
          if (!data.enabled) { disabled = true; return; }
          if (baseline && data.revision !== baseline) refresh();
          baseline = data.revision;
        }
      }
    } catch (_) { /* Allow the server time to restart. */ }
    finally { if (!disabled) setTimeout(check, 2500); }
  }
  check();
})();
