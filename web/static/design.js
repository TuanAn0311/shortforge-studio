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
  const icons = {
    studio:'<rect x="3" y="5" width="18" height="14" rx="3"/><path d="m10 9 5 3-5 3Z"/>',
    outputs:'<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
    posting:'<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 11h18m-13 5 3 3 5-5"/>',
    automatic:'<path d="m13 2-8 12h6l-1 8 9-12h-6Z"/>',
    audio:'<path d="M9 18V5l12-2v13M9 8l12-2"/><ellipse cx="6" cy="18" rx="3" ry="3"/><ellipse cx="18" cy="16" rx="3" ry="3"/>',
    settings:'<path d="M4 7h16M4 17h16"/><circle cx="9" cy="7" r="3"/><circle cx="15" cy="17" r="3"/>'
  };
  tabs.forEach(tab => {
    const icon = document.createElement('span'); icon.className = 'nav-icon'; icon.setAttribute('aria-hidden','true');
    icon.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">'+icons[tab.dataset.tab]+'</svg>';
    tab.prepend(icon);
  });
  document.querySelector('.nav-tabs').setAttribute('aria-label','Các khu vực của Studio');
  const toolbar = document.createElement('div'); toolbar.className = 'app-toolbar';
  toolbar.innerHTML = '<div class="app-breadcrumb"><span>Không gian làm việc</span><span aria-hidden="true">/</span><strong></strong></div><div class="toolbar-actions"><span class="local-indicator">Studio cục bộ</span><button type="button" class="btn primary" data-new-video>+ Tạo video</button></div>';
  document.querySelector('main').prepend(toolbar);
  const newVideo = () => { tabs.find(tab=>tab.dataset.tab==='studio').click(); if(document.getElementById('singleCreateBox').classList.contains('hidden'))document.getElementById('toggleBatchBtn').click(); document.getElementById('ideaInput').focus(); document.getElementById('ideaInput').scrollIntoView({block:'center',behavior:'smooth'}); };
  toolbar.querySelector('[data-new-video]').onclick = newVideo;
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
      if (active) toolbar.querySelector('strong').textContent = tab.textContent.trim();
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
      if (event.key === "ArrowDown") next = (i + 1) % tabs.length;
      if (event.key === "ArrowUp") next = (i - 1 + tabs.length) % tabs.length;
      if (event.key === "Home") next = 0;
      if (event.key === "End") next = tabs.length - 1;
      if (next !== undefined) { event.preventDefault(); tabs[next].click(); tabs[next].focus(); }
    });
  });
  sync();
  const navMedia = matchMedia('(max-width:900px)');
  const navOrientation = () => document.querySelector('.nav-tabs').setAttribute('aria-orientation', navMedia.matches?'horizontal':'vertical');
  navMedia.addEventListener('change',navOrientation);navOrientation();
  const overview = document.createElement('div'); overview.className = 'studio-overview';
  overview.setAttribute('aria-label','Tổng quan công việc');
  overview.innerHTML = '<div class="overview-card"><span>Tổng số job</span><strong data-stat="total">—</strong></div><div class="overview-card"><span>Đang xử lý</span><strong data-stat="running">—</strong></div><div class="overview-card"><span>Đã hoàn thành</span><strong data-stat="done">—</strong></div>';
  document.querySelector('#tab-studio .workspace-heading').after(overview);
  document.addEventListener('keydown', event => {
    const item = event.target.closest('.job-item');
    if (item && (event.key === 'Enter' || event.key === ' ')) { event.preventDefault(); item.click(); }
  });
  const jobs = document.getElementById('jobsList');
  const markJobs = () => {
    jobs?.querySelectorAll('.job-item').forEach(item => { item.tabIndex = 0; item.setAttribute('role', 'button'); });
    if (typeof state !== 'undefined' && state.jobsLoaded) {
      overview.querySelector('[data-stat=total]').textContent = state.jobs.length;
      overview.querySelector('[data-stat=running]').textContent = state.jobs.filter(job=>job.running || job.status==='running').length;
      overview.querySelector('[data-stat=done]').textContent = state.jobs.filter(job=>job.status==='done').length;
    }
  };
  if (jobs) new MutationObserver(markJobs).observe(jobs, {childList:true});
  markJobs();
  const emptyActions = [
    ['workspaceEmpty',null,'Bắt đầu một video',newVideo],
    ['outputsGrid','.output-card','Tạo video đầu tiên',newVideo],
    ['musicList','.asset-item','Tải nhạc lên',()=>document.getElementById('musicUploadInput').click()],
    ['autoJobs','.auto-job','Nhập ý tưởng',()=>document.getElementById('autoIdeas').focus()],
    ['postSources','.post-source','Tạo video để đăng',newVideo],
    ['postQueue','.post-item','Chọn video để lên lịch',()=>document.getElementById('postSearch').focus()]
  ];
  emptyActions.forEach(([id,row,label,action])=>{
    const list=document.getElementById(id); if(!list)return;
    const update=()=>{
      if(row && list.querySelector(row))return;
      if(list.querySelector('button') || list.querySelector('.post-skeleton'))return;
      const empty=list.querySelector('.post-empty,.empty-state,.muted') || (id==='workspaceEmpty'?list:null);
      if(!empty)return;
      empty.classList.add('ui-empty');
      const button=document.createElement('button');button.type='button';button.className='btn secondary';button.textContent=label;button.onclick=action;empty.appendChild(button);
    };
    new MutationObserver(update).observe(list,{childList:true});update();
  });
  const loading = button => {
    const iconLabels={'↑':'Di chuyển lên','↓':'Di chuyển xuống','✕':'Xóa cảnh','×':'Đóng','↻':'Làm mới'};
    const iconLabel=iconLabels[button.textContent.trim()];
    if(iconLabel && !button.hasAttribute('aria-label'))button.setAttribute('aria-label',button.title||iconLabel);
    const busy=button.disabled && /^Đang[\s…]/.test(button.textContent.trim());
    button.classList.toggle('is-loading',busy);
    if(busy)button.setAttribute('aria-busy','true');else button.removeAttribute('aria-busy');
  };
  new MutationObserver(records=>{
    const buttons=new Set();
    records.forEach(record=>{
      const target=record.target.nodeType===1?record.target:record.target.parentElement;
      const button=target?.closest('button');if(button)buttons.add(button);
      target?.querySelectorAll('button').forEach(button=>buttons.add(button));
    });
    buttons.forEach(loading);
  }).observe(document.body,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:['disabled']});

  function listFeedback(load, id) {
    const list=document.getElementById(id);
    return async function(...args) {
      let notice=document.getElementById(id+'-error');
      if(notice)notice.hidden=true;
      list.setAttribute('aria-busy','true');
      if(!list.children.length)list.innerHTML='<div class="ui-skeleton" role="status" aria-label="Đang tải danh sách"></div>';
      try { return await load(...args); }
      catch(error) {
        if(list.querySelector('.ui-skeleton'))list.replaceChildren();
        if(!notice){notice=document.createElement('div');notice.id=id+'-error';notice.className='list-error';notice.setAttribute('role','alert');list.before(notice);}
        notice.replaceChildren();notice.hidden=false;
        const text=document.createElement('span');text.textContent='Không tải được danh sách. '+error.message;
        const retry=document.createElement('button');retry.type='button';retry.className='btn secondary small';retry.textContent='Thử lại';
        retry.onclick=()=>{const handlers={jobsList:loadJobs,outputsGrid:loadOutputs,musicList:loadMusic,sfxList:loadSfx};handlers[id]();};
        notice.append(text,retry);
      } finally { list.setAttribute('aria-busy','false'); }
    };
  }
  const originalJobs=loadJobs, originalOutputs=loadOutputs;
  loadJobs=listFeedback(originalJobs,'jobsList');
  loadOutputs=listFeedback(originalOutputs,'outputsGrid');
  loadMusic=listFeedback(loadMusic,'musicList');
  loadSfx=listFeedback(loadSfx,'sfxList');
  document.getElementById('btnRefreshJobs').removeEventListener('click',originalJobs);
  document.getElementById('btnRefreshJobs').addEventListener('click',loadJobs);
  document.getElementById('btnRefreshOutputs').removeEventListener('click',originalOutputs);
  document.getElementById('btnRefreshOutputs').addEventListener('click',loadOutputs);
})();
