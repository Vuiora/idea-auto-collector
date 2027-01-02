// Local Markdown libraries. Only explicit actions in this dialog can change a connection.
(() => {
  "use strict";
  const dialog = $("knowledgeDialog");
  const names = {obsidian:"Obsidian", logseq:"Logseq", markdown:"Markdown"};
  const messages = {
    "知识库目录无效":"Invalid library folder.",
    "请填写本地知识库目录的绝对路径":"Enter the absolute path to a local library folder.",
    "请选择本地磁盘上的知识库":"Choose a library on a local drive.",
    "请选择真实的知识库目录，不能使用链接":"Select an existing folder without symbolic links.",
    "知识库目录不能包含链接":"The library path cannot include symbolic links.",
    "无法访问知识库目录":"The library folder is inaccessible.",
    "无法读取知识库目录":"Could not read the library folder.",
    "知识库标签无效":"Invalid library tag.",
    "请填写单个标签，最多 64 个字符":"Enter a single tag of up to 64 characters.",
    "知识库目录已变化，请重试":"The folder changed. Try again.",
    "知识库目录项过多，请选择更小的子目录":"Too many entries. Choose a smaller subfolder.",
    "Markdown 笔记过多，请选择更小的子目录":"Too many Markdown notes. Choose a smaller subfolder.",
    "无法完整读取知识库目录，请检查权限后重试":"Could not finish scanning the folder. Check permissions and try again.",
    "不支持的知识库类型":"Unsupported library type.",
    "知识库内容过多，请选择更小的子目录":"The library is too large. Choose a smaller subfolder.",
    "编号无效":"Invalid ID.",
    "笔记标题无效或已有同名灵感，请关联已有灵感或修改笔记标题":"Invalid or duplicate title. Link an existing idea or rename the note.",
    "找不到知识库":"Library not found.",
    "找不到笔记":"Note not found.",
    "这条笔记已关联或暂不可用":"The note is already linked or unavailable.",
    "找不到这条灵感":"Idea not found.",
    "请先恢复知识库同步":"Resume syncing the library first.",
    "自动追踪需要指定标签":"Enter a tag for automatic tracking.",
    "已连接这个知识库目录":"This folder is already connected."
  };
  const explain = value => Object.hasOwn(messages,value) ? t(value,messages[value]) : feedback(value);
  function localDate(value) {
    const date = new Date(value);
    if (!value || !Number.isFinite(date.getTime())) return "—";
    return date.toLocaleString(IdeaI18n.locale(language), {dateStyle:"short",timeStyle:"short"});
  }
  const pageSize = 12;
  let libraries = [], notes = [], sourceId, page = 0, busy = false;
  const source = () => libraries.find(s => s.id === sourceId);
  const action = (key, label, id = "", css = "", glyph = "") =>
    `<button type="button" class="${css}" data-kb="${key}" data-kb-id="${esc(id)}">${glyph ? icon(glyph,15) : ""}${label}</button>`;

  function shell() {
    dialog.setAttribute("aria-labelledby", "kbTitle");
    dialog.innerHTML = `
      <div class="dialog-head">
        <h2 id="kbTitle">${icon("book",20)}${t("知识库","Knowledge bases")}</h2>
        <button class="plain" data-close aria-label="${t("关闭","Close")}">${icon("x")}</button>
      </div>
      <div id="kbNotice" role="status"></div>
      <div id="kbContent"></div>`;
  }

  function connectForm() {
    dialog.classList.add("kbSetup");
    $("kbContent").innerHTML = `
      <form id="kbForm">
        <h3>${t("从本地笔记追踪灵感","Track ideas from local notes")}</h3>
        <p class="kbIntro">${t("服务运行时每 5 分钟只读扫描一次。匹配笔记的标题和最多 500 字摘要保存在本机。不会改动原文或自动联网搜索。","While running, the app checks the folder every 5 minutes. It saves matching titles and up to 500 characters per note locally, without editing files or searching online.")}</p>
        <div class="kbFields">
          <label>${t("知识库类型","Library type")}
            <select name="provider">${Object.entries(names).map(([key,name]) => `<option value="${key}">${name}</option>`).join("")}</select>
          </label>
          <label>${t("笔记标签","Note tag")}
            <input name="tag" type="text" value="#idea" maxlength="65" placeholder="${t("全部笔记","All notes")}" aria-describedby="kbTagHint" spellcheck="false">
          </label>
        </div>
        <label>${t("根目录绝对路径","Absolute folder path")}
          <input name="root" type="text" required autocomplete="off" spellcheck="false" aria-describedby="kbPathHint">
        </label>
        <p id="kbPathHint"></p>
        <label class="kbCheck">
          <input name="auto_import" type="checkbox" checked>
          ${t("首次发现带标签的笔记时，自动创建灵感","Create an idea for each newly found tagged note")}
        </label>
        <p id="kbTagHint"></p>
        <div class="actions">
          ${libraries.length ? action("back",t("取消","Cancel")) : `<button type="button" data-close>${t("取消","Cancel")}</button>`}
          <button type="submit" class="primary">${icon("sync")}${t("连接并扫描","Connect and scan")}</button>
        </div>
      </form>`;

    const form = $("kbForm");
    const {provider,root,tag,auto_import:auto} = form.elements;
    function updatePath() {
      root.placeholder = /Win/i.test(navigator.platform) ? "D:\\Notes\\Ideas" : "/Users/me/Notes/Ideas";
      $("kbPathHint").textContent = {
        obsidian:t("填写 Obsidian 仓库所在文件夹，扫描其中的 .md 笔记。","Use the Obsidian vault folder containing your .md notes."),
        logseq:t("填写 Logseq 的本地 Markdown 图谱目录。","Use your local Logseq Markdown graph folder."),
        markdown:t("填写包含 .md 文件的本地文件夹，支持子目录。","Use a local folder of .md files. Subfolders are included.")
      }[provider.value];
    }
    function updateTag() {
      auto.disabled = !tag.value.trim().replace(/^#/, "");
      if (auto.disabled) auto.checked = false;
      $("kbTagHint").textContent = auto.disabled
        ? t("标签为空会收录目录内所有 Markdown 笔记的标题和摘要。你可以逐条选取要追踪的笔记。","With no tag, titles and excerpts from all Markdown notes in the folder are saved. Choose which ones to track individually.")
        : t("清空标签可浏览全部笔记。关闭自动创建后，可以手动追踪或关联已有灵感。","Clear the tag to list all notes. Turn off automatic creation to track notes individually or link existing ideas.");
    }
    provider.onchange = updatePath;
    tag.oninput = updateTag;
    updatePath();
    updateTag();
    form.onsubmit = event => {
      event.preventDefault();
      request({action:"connect", provider:provider.value, root:root.value.trim(), tag:tag.value.trim(),
        auto_import:auto.checked && !auto.disabled});
    };
    root.focus();
  }

  function overview(keep = false) {
    if (!libraries.length) return connectForm();
    const query = keep ? $("kbSearch").value : "";
    const filter = keep ? $("kbFilter").value : "all";
    const scroll = keep ? $("kbNotes").scrollTop : 0;
    if (!keep) page = 0;
    dialog.classList.remove("kbSetup");
    const s = source();
    const state = !s.enabled ? t("已暂停","Paused") : s.error ? t("同步异常","Sync failed") : t("每 5 分钟同步","Every 5 min");
    $("kbContent").innerHTML = `
      <section class="kbLibrary">
        <div class="kbRow">
          <select id="kbSource" title="${esc(s.root)}" aria-label="${t("切换知识库","Switch library")}">
            ${libraries.map(item => `<option value="${esc(item.id)}" ${item.id===s.id?"selected":""}>${esc(names[item.provider])} · ${esc(item.root)}</option>`).join("")}
          </select>
          ${action("add",t("添加库","Add library"),"","","plus")}
        </div>
        <div class="kbRow kbMeta">
          <span class="${s.enabled && !s.error ? "kbActive" : ""}">${state}</span>
          <span>${s.tag ? esc("#"+s.tag.replace(/^#/,"")) : t("全部笔记","All notes")}</span>
          <span>${s.auto_import ? t("自动创建灵感","Auto-create ideas") : t("手动追踪","Manual tracking")}</span>
          <span>${t("上次同步","Last sync")} ${esc(localDate(s.last_scan))}</span>
        </div>
        ${s.error ? `<p class="warning">${esc(explain(s.error))}</p>` : ""}
        ${s.skipped ? `<p class="warning">${t("跳过无法读取或过大的文件","Skipped unreadable or oversized files")} · ${esc(s.skipped)}</p>` : ""}
        <div class="kbRow">
          ${s.enabled ? action("sync",t("立即同步","Sync now"),s.id,"primary","sync") + action("pause",t("暂停","Pause"),s.id)
            : action("resume",t("恢复同步","Resume sync"),s.id,"primary","sync")}
          ${action("disconnect",t("断开连接","Disconnect"),s.id,"plain kbDanger")}
        </div>
      </section>
      <div class="kbRow kbFilters">
        <input type="search" id="kbSearch" placeholder="${t("搜索标题、摘要或路径","Search titles, excerpts or paths")}" aria-label="${t("搜索笔记","Search notes")}">
        <select id="kbFilter" aria-label="${t("追踪状态","Tracking status")}">
          <option value="all">${t("全部笔记","All notes")}</option>
          <option value="pending">${t("待追踪","Untracked")}</option>
          <option value="tracking">${t("已追踪","Tracked")}</option>
          <option value="unavailable">${t("未找到或不匹配","Missing or unmatched")}</option>
        </select>
      </div>
      <div id="kbNotes"></div>
      <div class="kbRow" id="kbPages"></div>`;
    $("kbSource").onchange = event => {
      sourceId = Number(event.target.value);
      overview();
      $("kbSource").focus();
    };
    $("kbSearch").oninput = $("kbFilter").onchange = () => { page = 0; list(); };
    $("kbSearch").value = query;
    $("kbFilter").value = filter;
    list();
    $("kbNotes").scrollTop = scroll;
  }

  function row(note) {
    const target = note.idea_id && idea(note.idea_id);
    const present = note.status === "present";
    const status = note.status === "missing" ? t("未找到或标签已移除","Missing or tag removed") : t("无法确认","Unable to verify");
    const linked = note.managed ? t("同步标题和摘要","Synced title and excerpt") : t("仅关联","Linked only");
    const needsReview = present && !note.idea_id && !note.ignored && source().auto_import;
    return `<article class="kbNote">
      <div>
        <h3>${esc(note.title)}</h3>
        <div class="kbMeta">${esc(note.path)} · ${esc(localDate(note.modified))}</div>
        ${!present ? `<span class="warning">${status}</span>` : ""}
        ${needsReview ? `<span class="warning">${t("标题重复或无效。请关联已有灵感，或改名同步后再追踪。","Duplicate or invalid title. Link an existing idea, or rename the note and sync before tracking.")}</span>` : ""}
        ${note.ignored ? `<span class="kbMeta">${t("已停止自动追踪","Automatic tracking stopped")}</span>` : ""}
        ${note.detail ? `<p>${esc(note.detail)}</p>` : ""}
        ${target ? `<div class="kbLinked">${icon("bulb",14)} ${esc(target.title)} · ${esc(tr(target.stage))} · ${linked}</div>` : ""}
      </div>
      <div class="kbRow">
        ${note.idea_id
          ? action("view",t("查看灵感","View idea"),note.idea_id,"","open") + action("unlink",t("停止追踪","Stop tracking"),note.id,"plain")
          : present ? action("track",t("追踪","Track"),note.id,"","plus") + action("pick",t("关联已有","Link existing"),note.id,"plain") : ""}
      </div>
    </article>`;
  }

  function list() {
    const query = $("kbSearch").value.trim().toLowerCase();
    const filter = $("kbFilter").value;
    const selected = notes.filter(note => note.source_id === sourceId &&
      (filter === "all" || (filter === "tracking" && note.idea_id) ||
       (filter === "unavailable" && note.status !== "present") ||
       (filter === "pending" && !note.idea_id && note.status === "present")) &&
      (!query || [note.title,note.path,note.detail].join(" ").toLowerCase().includes(query)));
    const total = selected.length;
    const last = Math.max(0,Math.ceil(total/pageSize)-1);
    page = Math.min(Math.max(page,0),last);
    const start = page * pageSize;
    const empty = query || filter !== "all" ? t("没有符合筛选条件的笔记。","No notes match this filter.")
      : t("未找到匹配的笔记。请检查目录和标签，再点击同步。","No matching notes. Check the folder and tag, then sync again.");
    $("kbNotes").innerHTML = total ? selected.slice(start,start+pageSize).map(row).join("") : `<p class="kbEmpty">${empty}</p>`;
    $("kbNotes").scrollTop = 0;
    $("kbPages").innerHTML = `<span role="status">${t("笔记","Notes")} · ${total ? start+1+"–"+Math.min(start+pageSize,total)+" / " : ""}${total}</span>
      ${page ? action("prev",t("上一页","Previous")) : ""}
      ${page < last ? action("next",t("下一页","Next")) : ""}`;
  }

  function pick(button,id) {
    $("kbPicker")?.remove();
    const form = document.createElement("form");
    form.id = "kbPicker";
    form.innerHTML = `<p>${t("仅建立关联，保留原灵感的标题、描述和跟进阶段。","Link this note without changing the existing title, description or stage.")}</p>
      <div class="kbRow">
        <input type="search" name="filter" placeholder="${t("名称或 #编号","Title or #ID")}" aria-label="${t("搜索灵感名称","Search ideas")}">
        <select name="target" aria-label="${t("选择灵感","Choose idea")}" required></select>
        <button type="submit" class="primary">${t("关联","Link")}</button>
        ${action("cancel",t("取消","Cancel"),id,"plain")}
      </div>`;
    button.closest("article").append(form);
    const {filter,target} = form.elements;
    filter.oninput = () => {
      const term = filter.value.trim().toLowerCase();
      const matches = db.ideas.filter(item => item.title.toLowerCase().includes(term) || "#"+item.id === term).slice(0,50);
      target.innerHTML = `<option value="">${matches.length ? t("选择灵感","Choose idea") : t("没有匹配的灵感","No matching ideas")}</option>`
        + matches.map(item => `<option value="${esc(item.id)}">#${esc(item.id)} · ${esc(item.title)}</option>`).join("");
    };
    filter.oninput();
    filter.focus();
    form.onsubmit = event => {
      event.preventDefault();
      request({action:"link", id, idea_id:Number(target.value)});
    };
  }

  async function request(data) {
    if (busy) return;
    busy = true;
    const notice = $("kbNotice");
    const content = $("kbContent");
    content.inert = true;
    notice.className = "";
    notice.textContent = t("正在读取知识库…","Reading library…");
    try {
      const result = await api("knowledge",data);
      if (data.action !== "list" || result.notes.some(n => n.idea_id && !idea(n.idea_id))) await load(true);
      if (!dialog.open) return;
      const added = data.action === "connect" && result.sources.find(s => !libraries.some(old => old.id === s.id));
      libraries = result.sources;
      notes = result.notes;
      sourceId = added?.id ?? source()?.id ?? libraries[0]?.id;
      content.inert = false;
      overview($("kbSource") && sourceId === Number($("kbSource").value));
      const done = {
        connect:t("已连接并扫描知识库。","Library connected and scanned."),
        sync:t("同步完成。","Sync complete."),
        track:t("已创建灵感，后续修改会同步到灵感库。","Created an idea. Future changes will sync to Ideas."),
        link:t("已关联到灵感，原有内容保持不变。","Linked the note and kept the original idea content."),
        unlink:t("已停止追踪，灵感仍在看板中。","Tracking stopped. The idea remains on your board."),
        disconnect:t("已断开连接。","Library disconnected.")
      };
      notice.textContent = source()?.error ? "" : done[data.action] || "";
    } catch (error) {
      notice.className = "warning";
      notice.textContent = explain(typeof error.cause === "string" ? error.cause : error.message);
      dialog.scrollTop = 0;
      if (data.action === "list") content.innerHTML = action("list",t("重试","Retry"));
    } finally {
      content.inert = false;
      busy = false;
    }
  }

  $("knowledgeButton").onclick = () => {
    if (!busy) shell();
    dialog.showModal();
    if (!busy) request({action:"list"});
  };
  dialog.addEventListener("click",event => {
    const button = event.target.closest("[data-kb]");
    if (!button || busy) return;
    const key = button.dataset.kb;
    const id = Number(button.dataset.kbId);
    $("kbNotice").textContent = "";
    if (key === "add") return connectForm();
    if (key === "back") return overview();
    if (key === "pick") return pick(button,id);
    if (key === "cancel") {
      $("kbPicker").remove();
      dialog.querySelector(`[data-kb="pick"][data-kb-id="${id}"]`)?.focus();
      return;
    }
    if (key === "prev" || key === "next") {
      page += key === "prev" ? -1 : 1;
      list();
      ($("kbNotes").querySelector("button") || $("kbFilter")).focus();
      return;
    }
    if (key === "view") {
      if (!idea(id)) return request({action:"list"});
      dialog.close();
      return ideaDetail(idea(id));
    }
    if (key === "disconnect" && !confirm(t("断开后将清除该库的笔记索引和关联。已收录的灵感和原文件都会保留。","Disconnect and clear this library’s note index and links? Existing ideas and original files will be kept."))) return;
    if (key === "unlink" && !confirm(t("停止追踪这篇笔记？灵感会保留，之后可手动重新关联。","Stop tracking this note? The idea will be kept and you can link it again manually."))) return;
    request(key === "list" ? {action:key} : {action:key,id});
  });
  // The same details are available for manually linked and imported ideas.
  window.renderIdeaTracking = async (panel, item) => {
    let result;
    try {
      result = await api("knowledge",{action:"history",idea_id:item.id});
    } catch (error) {
      panel.textContent = error.message;
      return;
    }
    if (!panel.isConnected) return;
    const events = result.events;
    const labels = {
      created:t("从笔记创建灵感","Created from note"), linked:t("关联笔记","Linked note"),
      unlinked:t("停止追踪","Stopped tracking"), moved:t("笔记已移动或改名","Note moved or renamed"),
      updated:t("笔记已更新","Note edited"), missing:t("笔记缺失或标签已移除","Note missing or untagged"),
      unknown:t("无法确认笔记状态","Note unavailable"), returned:t("重新找到笔记","Note found again")
    };
    const describe = e => e.kind === "stage" ? tr(e.previous)+" → "+tr(e.current) : labels[e.kind];
    panel.innerHTML = `<div class="kbHeading">
        <strong>${icon("history")}${t("跟进记录","Activity")}</strong>
        <span>${esc(tr(item.stage))}</span>
        <button class="plain" data-copy-progress>${t("复制 Markdown","Copy Markdown")}</button>
      </div>
      ${result.notes.map((n,index) => {
        const status = !n.enabled ? t("同步已暂停","Sync paused") : n.error ? t("同步失败","Sync failed") :
          n.status === "present" ? "" : labels[n.status];
        return `<div class="kbOrigin">
          <strong>${names[n.provider]}</strong> · ${esc(n.path)}
          ${status ? `<div class="warning">${status}</div>` : ""}
          ${n.title !== item.title ? `<b>${esc(n.title)}</b>` : ""}
          ${n.detail !== item.detail ? `<div>${esc(n.detail)}</div>` : ""}
          <div class="kbRow">
            <time>${t("笔记修改","Modified")} ${esc(localDate(n.modified))}</time>
            <button class="plain" data-copy-path="${index}">${t("复制路径","Copy path")}</button>
            ${n.uri ? `<a class="external" href="${esc(n.uri)}" target="_blank" rel="noopener noreferrer">${t("在 Obsidian 打开","Open in Obsidian")} ${arrow}</a>` : ""}
          </div></div>`;
      }).join("")}
      ${events.length ? `<details ${result.notes.length ? "open" : ""}>
        <summary>${t("最近动态","Recent changes")} · ${events.length}</summary>
        <ol>${events.map(e=>`<li><time>${esc(localDate(e.at))}</time>${esc(describe(e))}
          ${result.notes.length>1 && e.path ? " · "+esc(e.path) : ""}</li>`).join("")}</ol>
        </details>` : ""}`;
    panel.onclick = async event => {
      const button = event.target.closest("button");
      if (!button) return;
      let text;
      if (button.hasAttribute("data-copy-path")) {
        text = result.notes[Number(button.dataset.copyPath)].absolute_path;
      } else {
        // Escape untrusted titles so pasting the summary cannot embed live content.
        const md = value => String(value).replace(/\s+/g," ").replace(/[\\*_[\]<>#!|`~]/g,"\\$&");
        const record = p => `- [${md(p.full_name || p.title)}](<${safeUrl(p.url)}>) · ${tr(p.stage)}`;
        const projects = related(item.id), papers = relatedPapers(item.id);
        text = [`## ${md(item.title)} · ${tr(item.stage)}`,
          ...(projects.length ? ["", "### "+tr("关联项目"), ...projects.map(record)] : []),
          ...(papers.length ? ["", "### "+tr("关联文献"), ...papers.map(record)] : []),
          "", "### "+t("跟进记录","Activity"),
          ...events.map(e=>`- ${localDate(e.at)} · ${describe(e)}`),
          `- ${localDate(item.created)} · ${t("录入灵感","Idea added")}`].join("\n");
      }
      try {
        await navigator.clipboard.writeText(text);
        button.textContent = t("已复制","Copied");
        setTimeout(()=>{button.textContent = button.hasAttribute("data-copy-path")
          ? t("复制路径","Copy path") : t("复制 Markdown","Copy Markdown");},1500);
      } catch {
        let box = panel.querySelector("textarea");
        if (!box) {
          box = document.createElement("textarea");
          box.readOnly = true;
          box.setAttribute("aria-label",t("手动复制","Copy manually"));
          panel.append(box);
        }
        box.value = text;
        box.select();
      }
    };
  };
})();
