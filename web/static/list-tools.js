/* Shared filtering and explicit deletion for local lists. */
const pageSizes={jobsList:10,outputsGrid:6,musicList:10,sfxList:10,autoJobs:8,postQueue:8,postSources:8};
(() => {
  const labels = {all:"Tất cả",done:"Hoàn tất",running:"Đang chạy",draft:"Bản nháp",error:"Lỗi",failed:"Lỗi",
    pending:"Chờ",rendering:"Đang render",needs_review:"Chờ duyệt",scheduled:"Đã lên lịch",published:"Đã đăng",
    skipped:"Bỏ qua",remote_missing:"Lưu trữ",submitting:"Đang gửi",script_ready:"Có kịch bản",brief_ready:"Có brief"};
  const definitions = [
    ["jobsList", ".job-item", el=>el.dataset.slug, "/api/jobs/", loadJobs, "Xóa thư mục job và file trung gian. Video đã xuất vẫn nằm trong thư viện."],
    ["outputsGrid", ".output-card", el=>el.dataset.filename, "/api/outputs/", loadOutputs, "Xóa video và caption trong thư viện trên máy. Bài đã gửi lên Facebook vẫn được giữ."],
    ["musicList", ".asset-item", el=>el.dataset.listId, "/api/music/", loadMusic, "Xóa file nhạc khỏi thư viện trên máy."],
    ["sfxList", ".asset-item", el=>el.dataset.listId, "/api/sfx/", loadSfx, "Xóa file SFX trên máy. SFX mặc định có thể được tạo lại khi render hoặc bấm Tạo lại SFX."],
    ["autoJobs", ".auto-job", el=>el.dataset.listId, "/api/jobs/", loadAutomatic, "Xóa job, trạng thái và file trung gian. Video đã xuất và bài trên Facebook vẫn được giữ."],
    ["postQueue", ".post-item", el=>el.dataset.listId, null, loadPosting, "Gỡ bản ghi khỏi danh sách Studio, giữ lịch sử. Bài đang chờ sẽ bị bỏ qua; bài đã gửi lên Facebook không bị xóa hay hủy lịch."],
    ["postSources", ".post-source", el=>el.querySelector("[data-post-select]")?.dataset.postSelect, "/api/outputs/", loadPosting, "Xóa video và caption trên máy khỏi danh sách nguồn."]
  ];
  const dialog=document.createElement("dialog");
  dialog.className="post-dialog";
  dialog.innerHTML='<h2 id="listDeleteTitle">Xác nhận xóa</h2><p class="list-delete-note"></p><ol></ol><p class="list-delete-result" role="status"></p><div class="btn-row"><button class="btn secondary" data-cancel>Hủy</button><button class="btn danger" data-confirm>Xóa mục đã chọn</button></div>';
  dialog.setAttribute("aria-labelledby","listDeleteTitle");document.body.appendChild(dialog);
  let activeAction=null,opener=null,busy=false;
  dialog.querySelector("[data-cancel]").onclick=()=>{if(!busy)dialog.close();};
  dialog.addEventListener("cancel",e=>{if(busy)e.preventDefault();});
  dialog.addEventListener("close",()=>opener?.focus());
  dialog.querySelector("[data-confirm]").onclick=async()=>{
    if(busy || !activeAction)return;
    busy=true;const button=dialog.querySelector("[data-confirm]");button.disabled=true;button.textContent="Đang xóa…";
    try { await activeAction();dialog.close(); }
    catch(error){dialog.querySelector(".list-delete-result").textContent=error.message;}
    finally{busy=false;button.disabled=false;button.textContent="Xóa mục đã chọn";}
  };
  for(const [id,selector,getId,prefix,reload,note] of definitions){
    const list=document.getElementById(id);if(!list)continue;
    const toolbar=document.createElement("div");toolbar.className="list-toolbar";
    toolbar.innerHTML='<input type="search" placeholder="Tìm trong danh sách…" aria-label="Tìm trong danh sách"><select aria-label="Lọc danh sách"><option value="all">Tất cả</option></select><div class="list-actions"><button class="btn secondary small" data-all>Chọn kết quả</button><button class="btn secondary small" data-clear>Bỏ chọn</button><button class="btn danger small" data-delete disabled>Xóa đã chọn</button><span class="small muted" role="status"></span></div>';
    list.before(toolbar);
    const nativeSearch=document.getElementById(id==='jobsList'?'jobSearch':id==='postSources'?'postSearch':'');
    const search=nativeSearch||toolbar.querySelector("input"),filter=toolbar.querySelector("select"),summary=toolbar.querySelector("span"),del=toolbar.querySelector("[data-delete]");
    if(nativeSearch){toolbar.querySelector('input').remove();toolbar.classList.add('native-search');}
    if(id==='postSources')toolbar.querySelectorAll('[data-all],[data-clear]').forEach(button=>button.hidden=true);
    const selected=new Set();let updating=false;
    let page=1,pageSize=pageSizes[id]||10;
    const rows=()=>[...list.querySelectorAll(selector)];
    const pager=document.createElement("nav");pager.className="list-pagination";pager.setAttribute("aria-label","Phân trang danh sách");
    pager.innerHTML='<span class="list-page-summary" aria-live="polite"></span><div class="list-page-controls"><label>Số mục <select aria-label="Số mục mỗi trang"><option>6</option><option>8</option><option>10</option><option>20</option><option>50</option></select></label><button class="btn secondary small" data-prev>← Trước</button><button class="btn secondary small" data-next>Tiếp →</button></div>';
    list.after(pager);
    const pageSizeInput=pager.querySelector("select");
    const pageSummary=pager.querySelector(".list-page-summary"),prev=pager.querySelector("[data-prev]"),next=pager.querySelector("[data-next]");
    pageSizeInput.value=String(pageSize);
    function status(el){return el.dataset.listStatus || (id==="outputsGrid"?(el.querySelector("video")?"video":"all"):"all");}
    function update(){
      if(updating)return;updating=true;
      try{
        const items=rows(),keys=new Set(items.map(getId));
        if(id==="postSources"){selected.clear();posting.selected.forEach(key=>selected.add(key));}
        for(const key of selected)if(!keys.has(key))selected.delete(key);
        const values=[...new Set(items.map(status))].filter(x=>x!=="all").sort();
        filter.hidden=values.length<=1 || id==='postQueue';
        toolbar.classList.toggle('only-search',filter.hidden);
        const old=filter.value;
        if(filter.dataset.values!==values.join("|")){
          filter.replaceChildren(new Option("Tất cả","all"),...values.map(v=>new Option(labels[v]||v.toUpperCase(),v)));
          filter.value=values.includes(old)?old:"all";filter.dataset.values=values.join("|");
        }
        const matching=[];
        for(const el of items){
          const key=getId(el);if(key==null)continue;
          let box=el.querySelector(".list-check");
          if(id==="postSources")box=el.querySelector("[data-post-select]");
          if(!box){
            box=document.createElement("input");box.type="checkbox";box.className="list-check";
            box.setAttribute("aria-label","Chọn "+key);
            box.onclick=e=>e.stopPropagation();
            box.onchange=()=>{box.checked?selected.add(key):selected.delete(key);update();};
            el.prepend(box);
          }
          box.checked=selected.has(key);
          const match=(nativeSearch||el.textContent.toLocaleLowerCase("vi").includes(search.value.toLocaleLowerCase("vi")))&&(filter.value==="all"||status(el)===filter.value);
          el.classList.toggle("list-filtered-out",!match);el.classList.remove("list-page-hidden");if(match)matching.push(el);
        }
        const pages=Math.max(1,Math.ceil(matching.length/pageSize));page=Math.min(page,pages);
        const start=(page-1)*pageSize,end=Math.min(start+pageSize,matching.length);
        matching.forEach((el,index)=>el.classList.toggle("list-page-hidden",index<start||index>=end));
        summary.textContent=`${matching.length}/${items.length} mục · chọn ${selected.size}`;
        pageSummary.textContent=matching.length?`Trang ${page}/${pages} · ${start+1}–${end} trong ${matching.length} mục`:`0 mục phù hợp`;
        pager.hidden=matching.length<=pageSize;
        prev.disabled=page<=1;next.disabled=page>=pages;
        del.disabled=!selected.size;del.textContent=`Xóa đã chọn${selected.size?" ("+selected.size+")":""}`;
      }finally{updating=false;}
    }
    search.addEventListener('input',()=>{page=1;update();});filter.onchange=()=>{page=1;update();};
    pageSizeInput.onchange=()=>{pageSize=Number(pageSizeInput.value)||10;page=1;update();};
    prev.onclick=()=>{if(page>1){page--;update();list.scrollIntoView({behavior:"smooth",block:"start"});}};
    next.onclick=()=>{page++;update();list.scrollIntoView({behavior:"smooth",block:"start"});};
    toolbar.querySelector("[data-all]").onclick=()=>{rows().filter(el=>!el.classList.contains("list-filtered-out")).forEach(el=>selected.add(getId(el)));if(id==="postSources"){posting.selected=new Set(selected);renderPostPlanner();}update();};
    toolbar.querySelector("[data-clear]").onclick=()=>{selected.clear();if(id==="postSources"){posting.selected.clear();renderPostPlanner();}update();};
    del.onclick=()=>{
      const ids=[...selected];opener=del;
      dialog.querySelector(".list-delete-note").textContent=`Xóa ${ids.length} mục? ${note}`;
      const ol=dialog.querySelector("ol");ol.replaceChildren();
      ids.slice(0,10).forEach(key=>{const li=document.createElement("li");li.textContent=key;ol.appendChild(li);});
      dialog.querySelector(".list-delete-result").textContent="";
      activeAction=async()=>{
        let done=0;const errors=[];
        for(const key of ids){
          try{
            if(prefix)await api(prefix+encodeURIComponent(key),{method:"DELETE"});
            else await api("/api/posts/"+key+"/hide",{method:"POST",headers:{"Content-Type":"application/json"},body:"{}"});
            selected.delete(key);done++;
            if(id==="autoJobs"){autoUI.streams.get(key)?.close();autoUI.streams.delete(key);}
            if((id==="jobsList"||id==="autoJobs")&&state.activeSlug===key){state.activeSlug=null;state.activeJob=null;state.eventSource?.close();}
          }catch(error){errors.push(key+": "+error.message);}
        }
        await reload();update();toast(`Đã xóa ${done}/${ids.length} mục.`,errors.length?"err":"ok");
        if(errors.length)throw new Error(errors.slice(0,3).join("; "));
      };
      dialog.showModal();dialog.querySelector("[data-cancel]").focus();
    };
    new MutationObserver(update).observe(list,{childList:true});update();
  }
})();
