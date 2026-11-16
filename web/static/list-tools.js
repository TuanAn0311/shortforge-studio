/* Shared filtering and explicit deletion for local lists. */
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
    const search=toolbar.querySelector("input"),filter=toolbar.querySelector("select"),summary=toolbar.querySelector("span"),del=toolbar.querySelector("[data-delete]");
    const selected=new Set();let updating=false;
    const rows=()=>[...list.querySelectorAll(selector)];
    function status(el){return el.dataset.listStatus || (id==="outputsGrid"?(el.querySelector("video")?"video":"all"):"all");}
    function update(){
      if(updating)return;updating=true;
      try{
        const items=rows(),keys=new Set(items.map(getId));
        if(id==="postSources"){selected.clear();posting.selected.forEach(key=>selected.add(key));}
        for(const key of selected)if(!keys.has(key))selected.delete(key);
        const values=[...new Set(items.map(status))].filter(x=>x!=="all").sort();
        const old=filter.value;
        if(filter.dataset.values!==values.join("|")){
          filter.replaceChildren(new Option("Tất cả","all"),...values.map(v=>new Option(labels[v]||v.toUpperCase(),v)));
          filter.value=values.includes(old)?old:"all";filter.dataset.values=values.join("|");
        }
        let visible=0;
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
          const match=el.textContent.toLocaleLowerCase("vi").includes(search.value.toLocaleLowerCase("vi"))&&(filter.value==="all"||status(el)===filter.value);
          el.classList.toggle("list-filtered-out",!match);if(match)visible++;
        }
        summary.textContent=`${visible}/${items.length} mục · chọn ${selected.size}`;
        del.disabled=!selected.size;del.textContent=`Xóa đã chọn${selected.size?" ("+selected.size+")":""}`;
      }finally{updating=false;}
    }
    search.oninput=update;filter.onchange=update;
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
