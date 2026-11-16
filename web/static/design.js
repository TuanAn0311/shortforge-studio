/* Workspace orientation and accessible navigation. */
(() => {
  const pages = {
    studio: ["Không gian sáng tạo", "Từ ý tưởng đến video", "Viết kịch bản, tinh chỉnh từng cảnh và hoàn thiện video của bạn.", "01 · Sản xuất"],
    outputs: ["Thư viện", "Video đã hoàn thành", "Xem lại, tải xuống và chọn nội dung sẵn sàng xuất bản.", "02 · Thành phẩm"],
    posting: ["Xuất bản", "Lên lịch cho nội dung của bạn", "Chọn video, kiểm tra lịch và gửi lên Facebook. Lịch đã được Facebook nhận sẽ chạy ngay cả khi máy tắt.", "03 · Phân phối"],
    automatic: ["Tự động hóa", "Một ý tưởng. Một quy trình.", "Theo dõi kịch bản, render và xuất bản trong cùng một nơi. Bạn luôn có thể dừng để duyệt nội dung.", "Quy trình xuyên suốt"],
    audio: ["Tài nguyên", "Âm thanh tạo nên nhịp điệu", "Quản lý nhạc nền và hiệu ứng để video có màu sắc riêng.", "Thư viện âm thanh"],
    settings: ["Thiết lập", "Studio theo cách của bạn", "Cấu hình AI, giọng đọc, chất lượng render và các kết nối xuất bản.", "Cấu hình hệ thống"]
  };
  const tabs = [...document.querySelectorAll(".nav-btn[data-tab]")];
  for (const [key, copy] of Object.entries(pages)) {
    const panel = document.getElementById("tab-" + key);
    if (!panel) continue;
    const heading = document.createElement("div");
    heading.className = "workspace-heading";
    heading.innerHTML = '<div><span class="workspace-eyebrow"></span><h1></h1><p></p></div><span class="workspace-marker"></span>';
    [".workspace-eyebrow", "h1", "p", ".workspace-marker"].forEach((selector, i) => heading.querySelector(selector).textContent = copy[i]);
    panel.prepend(heading);
    panel.setAttribute("role", "tabpanel");
    panel.setAttribute("aria-labelledby", "nav-" + key);
  }
  function sync() {
    tabs.forEach(tab => {
      const active = tab.classList.contains("active");
      tab.setAttribute("aria-selected", String(active));
      tab.tabIndex = active ? 0 : -1;
    });
  }
  tabs.forEach((tab, i) => {
    tab.id = "nav-" + tab.dataset.tab;
    tab.setAttribute("role", "tab");
    tab.setAttribute("aria-controls", "tab-" + tab.dataset.tab);
    tab.addEventListener("click", sync);
    tab.addEventListener("keydown", event => {
      let next;
      if (event.key === "ArrowRight") next = (i + 1) % tabs.length;
      if (event.key === "ArrowLeft") next = (i - 1 + tabs.length) % tabs.length;
      if (event.key === "Home") next = 0;
      if (event.key === "End") next = tabs.length - 1;
      if (next !== undefined) { event.preventDefault(); tabs[next].click(); tabs[next].focus(); }
    });
  });
  sync();
  document.addEventListener('keydown', event => {
    const item = event.target.closest('.job-item');
    if (item && (event.key === 'Enter' || event.key === ' ')) { event.preventDefault(); item.click(); }
  });
  const jobs = document.getElementById('jobsList');
  const markJobs = () => jobs?.querySelectorAll('.job-item').forEach(item => { item.tabIndex = 0; item.setAttribute('role', 'button'); });
  if (jobs) new MutationObserver(markJobs).observe(jobs, {childList:true});
  markJobs();
})();
