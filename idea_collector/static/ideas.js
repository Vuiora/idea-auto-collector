// Idea Auto Collector dashboard
"use strict";
const $ = id => document.getElementById(id);
const paths = {
  board:"M3 4h18v16H3zM9 4v16m6-16v16M5.5 8h1m5 0h1m5 0h1m-13 4h1m5 0h1",
  check:"M4 12l5 5L20 6",
  grip:"M9 5h.1M15 5h.1M9 12h.1M15 12h.1M9 19h.1M15 19h.1",
  panels:"M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  bulb:"M9 18h6m-5 4h4M8 15c0-2-3-3-3-7a7 7 0 0 1 14 0c0 4-3 5-3 7ZM12 15v-4m-2-2 2 2 2-2",
  history:"M3 5v5h5m-5 0a9 9 0 1 1 1 7M12 7v5l3 2",
  plus:"M12 5v14M5 12h14", x:"M6 6l12 12M18 6 6 18",
  list:"M3 5h18v14H3zM3 10h18m-18 4h18M9 5v14",
  gantt:"M3 4v16h18M7 6h7M11 11h9M8 16h8",
  sync:"M20 7V3m0 4h-4m4 0a9 9 0 0 0-16 1m0 9v4m0-4h4m-4 0a9 9 0 0 0 16-1",
  search:"M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6",
  target:"M20 12a8 8 0 1 1-16 0 8 8 0 1 1 16 0M2 12h5m10 0h5M12 2v5m0 10v5m0-10h.1",
  left:"m15 6-6 6 6 6", right:"m9 6 6 6-6 6", move:"m6 8-4 4 4 4M2 12h20m-4-4 4 4-4 4",
  clock:"M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 6v6l4 2",
  github:"M9 22v-3c-4 1-4-2-6-2m12 5v-4c0-1-.5-2-1-2 3-.5 6-1.6 6-6 0-1.3-.5-2.6-1.5-3.5.4-1 .3-2.4 0-3.5-1.3 0-2.6.6-4 1.4a12 12 0 0 0-5 0C8 3.6 6.8 3 5.5 3c-.3 1-.4 2.4 0 3.5A5 5 0 0 0 4 10c0 4.4 3 5.5 6 6-.5 0-1 1-1 2v1",
  box:"m12 2 9 5v10l-9 5-9-5V7Zm0 10 9-5m-9 5L3 7m9 5v10M8 4l9 5",
  pulse:"M2 12h5l3-9 4 18 3-9h5",
  tag:"M3 3h9l10 10-9 9L3 12Zm6 5a1 1 0 1 0-2 0 1 1 0 1 0 2 0",
  spark:"m10 3 2.4 6.6L19 12l-6.6 2.4L10 21l-2.4-6.6L1 12l6.6-2.4ZM19 2v5m-2.5-2.5h5",
  star:"m12 2 3 6.5 7 1-5 5 1.3 7-6.3-3.4-6.3 3.4 1.3-7-5-5 7-1Z",
  open:"M13 4h7v7m0-7L9 15m0-10H4v15h15v-5",
  branch:"M6 3v12m2 3a2 2 0 1 1-4 0 2 2 0 1 1 4 0M6 15c0-5 12-1 12-8m2-2a2 2 0 1 1-4 0 2 2 0 1 1 4 0"
};
const icon = (name, size=16) => `<svg class="icon" aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[name]}"/></svg>`;
document.querySelectorAll("[data-i]").forEach(el => el.outerHTML=icon(el.dataset.i));
const esc = value => String(value??"").replace(/[&<>"']/g, c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const arrow = icon("open",13);
const safeUrl = value => {
  try {
    const url = new URL(String(value || ""), location.origin);
    return ["https:", "http:"].includes(url.protocol) ? url.href : "#";
  } catch { return "#"; }
};
const link = (url,text,cls="") => `<a class="${cls}" href="${esc(safeUrl(url))}" target="_blank" rel="noopener noreferrer">${esc(text)} ${arrow}</a>`;
const colors = {"产品设计":"#58b4ff","技术研究":"#45d5b1","市场研究":"#b497ff","用户体验":"#ffac61","运营增长":"#f28db8","其他":"#aabed8"};
const fallbackColor = "#a4b4c7";
const colorFor = value => colors[value] || fallbackColor;
const defaultCategories = ["产品设计","技术研究","市场研究","用户体验","运营增长","其他"];
const kinds = {commit:"代码提交",release:"版本发布",push:"仓库推送"};
const DAY = 86400000;
const stamp = s => s ? s.slice(5,16).replace("T"," ") : "";
const stars = n => n==null ? "–" : n < 1000 ? n : (n/1000).toFixed(1)+"k";
const option = v=>`<option>${esc(v)}</option>`;
const tag = (text,c=colorFor(text))=>`<span class="tag" style="--color:${c||fallbackColor}">${esc(text)}</span>`;
const matches = (haystack,q) => haystack.join(" ").toLowerCase().includes(q);
const labels={projects:"项目进度",ideas:"灵感库",runs:"采集记录",deployments:"部署比较"};
let db, section, selected=null, metric="", newsIndex=0, offset=0;
const views={projects:"board",ideas:"board"};
const grouping={projects:"auto",ideas:"auto"};
try {
  for(const page of Object.keys(grouping)) {
    if(localStorage.getItem("ideaCollector.group."+page)==="stage") grouping[page]="stage";
  }
} catch { /* The board also works without browser storage. */ }
let moving=null, savingStage=false;
let drawn=[], news=[], pending=null, loading=false, toastTimer;
const idea = id=>db?.ideas?.find(i=>i.id===id);
const related = id=>db.projects.filter(p=>p.ideas.includes(id));
const active = id=>db.runs.some(r=>!r.finished && r.idea_id===id);
const age = p=>p.last ? (Date.parse(db.today)-Date.parse(p.last.at))/DAY : Infinity;
const statusOf=p=>p.archived ? "已归档" : age(p)<7 ? "近 7 天活跃" : age(p)<30 ? "近 30 天活跃" : "近期未更新";
const isRelease = p => p.events.some(e=>e.kind==="release");
const statusTag = p=>tag(statusOf(p),!p.archived && age(p)<30?"#49d3a3":"#aab4c5");
const short = p=>p.full_name.split("/")[1];
const fmtDate = d=>new Date(d).toISOString().slice(0,10);
function toast(message) {
  clearTimeout(toastTimer);
  $("toast").textContent=message;
  $("toast").hidden=false;
  toastTimer=setTimeout(()=>$("toast").hidden=true,4200);
}
async function api(path, data) {
  const res=await fetch("/api/"+path,data ? {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)} : {});
  const result=await res.json();
  if (!res.ok) throw Error(result.error||"操作未完成");
  return result;
}
async function load(force=false) {
  if(moving && !force) return;
  if (loading) { if (force) setTimeout(()=>load(true),300); return; }
  loading=true;
  try {
    const next=await api("state");
    next.ideas=Array.isArray(next.ideas)?next.ideas:[];
    next.projects=Array.isArray(next.projects)?next.projects:[];
    next.runs=Array.isArray(next.runs)?next.runs:[];
    next.deployments=Array.isArray(next.deployments)?next.deployments:[];
    next.categories=Array.isArray(next.categories)&&next.categories.length?next.categories:defaultCategories;
    next.stages=Array.isArray(next.stages)&&next.stages.length?next.stages:["待评估","调研中","验证中","已采纳"];
    $("problem").hidden=true;
    if(moving && !force) return;
    const changed=!db || next.today!==db.today || next.schedule!==db.schedule || next.board_revision!==db.board_revision ||
      next.runs[0]?.id!==db.runs[0]?.id || db.runs.some(r=>!r.finished) ||
      JSON.stringify(next.deployments)!==JSON.stringify(db.deployments);
    if (!changed && !force) return;
    db=next;
    db.categories=db.categories.filter(c=>typeof c==="string"&&c.trim()).map(c=>c.trim());
    if(!db.categories.length) db.categories=defaultCategories;
    db.stages=db.stages.filter(s=>typeof s==="string"&&s.trim()).map(s=>s.trim());
    if(!db.stages.length) db.stages=["待评估","调研中","验证中","已采纳"];
    for(const p of db.projects) {
      p.ideas=Array.isArray(p.ideas)?p.ideas:[];
      p.events=Array.isArray(p.events)?p.events:[];
      p.group=idea(p.ideas.at(-1))?.category||db.categories[0]||"其他";
      p.last=p.events[0];
      updateModules(p);
    }
    if (!section) {
      $("direction").innerHTML=["全部方向",...db.categories].map(option).join("");
      $("category").innerHTML=db.categories.map(option).join("");
      navigate();
    } else render();
    if (pending) {
      const r=db.runs.find(r=>r.id===pending);
      if (r?.finished) {
        toast(r.error||r.summary);
        pending=null;
      }
    }
  } catch(e) {
    $("problem").hidden=false;
    $("problem").textContent="读取失败。请检查本机灵感雷达服务。"+e.message;
    console.error(e);
  } finally { loading=false; }
}
const moduleDefaults = `灵感管理：idea management, idea collector, backlog, 灵感管理
项目检索：github search, repository search, repo search, github api, 仓库检索
进展追踪：changelog, release notes, activity tracker, commit history, 进度追踪
模型搜集：web search, llm, openai, openrouter, 联网搜索
看板展示：kanban, project management, timeline, 看板, 时间轴
数据存储：sqlite, database migration, 本地数据库
定时采集：scheduler, cron, scheduled task, 定时任务`;
const moduleKey="ideaCollector.modules.v1";
function parseModules(text) {
  const names=new Set();
  const rows=text.split(/\r?\n/).map(s=>s.trim()).filter(Boolean);
  if(!rows.length || rows.length>30) throw Error("请填写 1 至 30 个模块");
  return rows.map((row,index)=>{
    const sep=row.search(/[:：]/);
    const name=row.slice(0,sep).trim();
    const terms=[...new Set(row.slice(sep+1).toLowerCase().split(/[,，、]/).map(s=>s.trim()).filter(Boolean))];
    if(sep<1 || !name || name.length>24 || !terms.length || names.has(name.toLowerCase()))
      throw Error("第 "+(index+1)+" 行请填写不重复的模块名（最多 24 字）和关键词");
    names.add(name.toLowerCase());
    return {name,terms};
  });
}
let moduleText=moduleDefaults;
try {
  const saved=localStorage.getItem(moduleKey);
  if(saved){parseModules(saved);moduleText=saved;}
} catch { /* Use defaults when browser storage is unavailable. */ }
let moduleRules=parseModules(moduleText);
function moduleMatches(p,ideas,rules) {
  const normalize=s=>String(s||"").toLowerCase().replace(/[-_\s]+/g," ");
  const fields=[
    ["仓库名", [p.full_name.split("/").pop()]],
    ["简介", [p.description]],
    ["近期进展", p.events.slice(0,5).map(e=>e.text)],
    ["关联灵感", ideas.flatMap(i=>[i.title,i.detail,i.query])]
  ].map(([name,values])=>[name,values.filter(Boolean).map(normalize)]);
  return rules.map(({name,terms})=>{
    const hits=[];
    for(const [source,values] of fields){
      const found=terms.filter(term=>{
        const word=normalize(term).trim();
        if(!word) return false;
        return values.some(value=>{
          let pos=value.indexOf(word);
          while(pos>=0){
            const before=value[pos-1]||"",after=value[pos+word.length]||"";
            if(!/^[a-z0-9]{2}$/.test(before+word[0])){
              if(!/^[a-z0-9]{2}$/.test(word.at(-1)+after)) return true;
            }
            pos=value.indexOf(word,pos+1);
          }
          return false;
        });
      });
      if(found.length) hits.push({source,found});
    }
    const direct=hits.filter(h=>h.source!=="关联灵感").length;
    return {name,hits,level:direct>=2?3:direct?2:hits.length?1:0};
  }).filter(m=>m.level).sort((a,b)=>b.level-a.level);
}
const comparisonKey="ideaCollector.comparison.v2";
let comparisons={};
try {
  comparisons=JSON.parse(localStorage.getItem(comparisonKey)||"{}")||{};
  $("projectBrief").value=localStorage.getItem(moduleKey+".brief")||"";
} catch {}
const snapshot=p=>JSON.stringify([p.description,p.events.slice(0,5).map(e=>e.text)]);
function updateModules(p){
  const saved=comparisons[p.full_name];
  p.comparison=null;
  if(saved && saved.snapshot===snapshot(p) && saved.rules===moduleText && saved.brief===$("projectBrief").value.trim()){
    p.comparison=saved;
    p.relevance=saved.level;
    p.modules=saved.matches;
    return;
  }
  p.modules=moduleMatches(p,p.ideas.map(idea).filter(Boolean),moduleRules);
  p.relevance=p.modules[0]?.level||0;
}
function moduleBadge(m,extra=0){
  const label=m?m.name+" · "+["","弱关联","中关联","强关联"][m.level]:"模块待判断";
  return `<span class="matchBadge level${m?.level||0}" title="${esc(label)}"><span class="ell">${esc(label)}</span>${extra?" +"+extra:""}</span>`;
}
function projectBadge(p){
  if(!p.comparison) return p.modules.length?"初筛 · "+moduleBadge(p.modules[0],p.modules.length-1):"待功能分析";
  const level=p.relevance;
  return `<span class="matchBadge level${Math.max(0,level)}">AI · ${["资料不足","无关联","弱关联","中关联","强关联"][level+1]}${p.modules.length?" · "+esc(p.modules[0].name):""}</span>`;
}
function moduleDetails(p){
  const c=p.comparison;
  if(c) return `<h4>主要功能对比 · ${projectBadge(p)}</h4>
    <p>${esc(c.reason)}</p><h4>本项目</h4><p>${esc(c.local)}</p>
    <h4>${esc(p.full_name)}</h4><p>${esc(c.external)}</p>
    <h4>可关联模块</h4>${p.modules.map(m=>`<div class="matchRow">${moduleBadge(m)}<p>${esc(m.reason)}</p></div>`).join("")||"暂无明确关联模块"}
    <p class="hint">${esc(c.provider)} · ${esc(c.model)}${c.effort==="low"?" · 轻度推理":""}</p><button data-configure>模块设置</button>`;

  return '<h4>本项目模块关联度</h4>'+p.modules.map(m=>
    `<div class="matchRow">${moduleBadge(m)}<p>${m.hits.map(h=>esc(h.source+"命中「"+h.found.join("、")+"」")).join(" · ")}</p></div>`
  ).join("")+(p.modules.length?"":"暂无关键词命中，请在模块设置中补充关键词。")+
    '<p class="hint">关键词匹配是本地初筛。大模型分析会依据公开简介和进展补充语义关联，并显示判断理由。</p><button data-configure>模块设置</button>';
}
function openModuleDialog(analysis){
  const busy=$("moduleAnalyze").disabled;
  if(!busy){
    $("moduleText").value=moduleText;
    $("moduleError").textContent="";
    $("moduleStatus").textContent="";
  }
  $("moduleTitle").textContent=analysis?"关联分析 · 全部 "+db.projects.length+" 个项目":"本项目的模块";
  $("moduleSettingsActions").hidden=analysis;
  $("moduleAnalyze").classList.toggle("primary",analysis);
  $("moduleAnalyze").textContent=analysis?"开始关联分析":"使用大模型分析关联";
  $("moduleDialog").showModal();
  if(analysis && !busy) $("moduleProvider").focus();
}
$("modules").onclick=()=>openModuleDialog(false);
$("preAnalyze").onclick=()=>openModuleDialog(true);
$("moduleDialog").onclose=()=>{
  $("moduleSettingsActions").hidden=false;
};
$("moduleDefaults").onclick=()=>$("moduleText").value=moduleDefaults;
$("moduleAnalyze").onclick=async()=>{
  let rules;
  try {rules=parseModules($("moduleText").value.trim());} catch(error){$("moduleError").textContent=error.message;return;}
  const status=$("moduleStatus"), provider=$("moduleProvider").value;
  const brief=$("projectBrief").value.trim(), value=$("moduleText").value.trim();
  const projects=db.projects.slice();
  if(!projects.length){status.textContent="暂无可分析的项目";return;}
  const controls=[...$("moduleForm").elements].filter(x=>!x.hasAttribute("data-close"));
  controls.forEach(x=>x.disabled=true);
  $("preAnalyze").textContent="分析中…";
  $("moduleError").textContent="";
  let done=0;
  try {
    for(let i=0;i<projects.length;i+=10){
      const batch=projects.slice(i,i+10);
      status.textContent=provider+" 正在总结并比较主要功能 · "+done+"/"+projects.length;
      const result=await api("module-comparisons",{provider,brief,projects:batch.map(p=>p.full_name),modules:rules});
      if(!result.comparisons) throw Error("请重启看板服务以启用两步分析");
      for(const p of batch){
        comparisons[p.full_name]={...result.comparisons[p.full_name],matches:result.results[p.full_name],
          provider,model:result.model,effort:result.effort,snapshot:snapshot(p),rules:value,brief};
      }
      moduleRules=rules; moduleText=value;
      localStorage.setItem(moduleKey,value);
      localStorage.setItem(moduleKey+".brief",brief);
      localStorage.setItem(comparisonKey,JSON.stringify(comparisons));
      db.projects.forEach(updateModules);
      results();
      done+=batch.length;
      status.textContent="已比较 "+done+" 个项目 · "+result.model+(result.effort==="low"?" · 轻度推理":"");
    }
    toast("功能对比完成，点击项目查看两份总结");
  } catch(error) {status.textContent="已完成 "+done+" 个项目。"+(error.message==="无此入口"?"请重启看板服务以启用两步分析":error.message);}
  finally {
    controls.forEach(x=>x.disabled=false);
    $("preAnalyze").innerHTML=icon("spark")+"关联分析";
    if(!$("moduleDialog").open) toast(status.textContent);
  }
};
$("moduleForm").onsubmit=e=>{
  e.preventDefault();
  const value=$("moduleText").value.trim();
  let rules;
  try {rules=parseModules(value);}
  catch(error){$("moduleError").textContent=error.message;return;}
  try {localStorage.setItem(moduleKey,value);localStorage.setItem(moduleKey+".brief",$("projectBrief").value.trim());localStorage.removeItem(comparisonKey);comparisons={};}
  catch {$("moduleError").textContent="浏览器无法保存设置，请允许本站使用本地存储。";return;}
  moduleText=value;
  moduleRules=rules;
  db.projects.forEach(updateModules);
  $("moduleDialog").close();
  results();
  toast("已重新匹配 "+db.projects.length+" 个项目");
};

function navigate(page=location.hash.slice(1)) {
  section=Object.hasOwn(labels,page)?page:"projects";
  const isIdea=section==="ideas";
  $("keyword").value=""; $("direction").selectedIndex=0;
  $("status").innerHTML=(isIdea ? ["全部来源","AI","手动","精选"] :
    ["全部状态","近 7 天活跃","近 30 天活跃","近期未更新","已归档"]).map(option).join("");
  $("order").innerHTML=(isIdea ? ["最新录入","最早录入","关联项目最多"] :
    ["最近更新","星标最多","最早更新","名称排序","功能关联度最高"]).map(option).join("");
  selected=null; metric=""; offset=0;
  if (db) render();
}
function go(page, id=null, name="") {
  history.pushState(null,"","#"+page);
  navigate(page);
  selected=id; metric=name;
  if (metric==="active") { $("status").selectedIndex=1; metric=""; }
  if ($("drawer").open) $("drawer").close();
  render();
  if (id || page!=="projects") $("workspace").scrollIntoView({block:"start"});
}
function render() {
  $("workspace").hidden=false;
  document.querySelectorAll("nav a").forEach(a=>a.classList.toggle("active",a.hash==="#"+section));
  const busy=db.runs.some(r=>!r.finished);
  $("schedule").textContent=busy?"正在采集…":db.schedule||"本机模式";
  const last=db.runs.find(r=>r.finished && r.label!=="首次载入");
  const latestSeedDate=db.projects.flatMap(p=>p.events||[]).map(e=>e.at||"").filter(Boolean).sort().at(-1);
  const metaText=last?"最近采集 "+stamp(last.finished):latestSeedDate?"已有记录至 "+latestSeedDate:"尚无记录 · 点击录入灵感即可开始";
  $("meta").innerHTML=icon("clock",14)+esc(metaText)+
    `<span class="wide"> &nbsp;·&nbsp; </span><span class="wide">${icon("github",15)} &nbsp; 公开项目源</span>`;
  $("metrics").innerHTML=[
    ["bulb","全部灵感",db.ideas.length,"ideas","#ffa660"],
    ["box","跟踪项目",db.projects.length,"projects","#71b5ff"],
    ["pulse","近 7 天活跃",db.projects.filter(p=>!p.archived && age(p)<7).length,"active","#49d3a3"],
    ["tag","版本发布",db.projects.reduce((n,p)=>n+p.events.filter(e=>e.kind==="release").length,0),"releases","#ba9aff"]
  ].map(([ic,text,n,key,c])=>`<button class="plain" data-metric="${key}" style="--color:${c}">${icon(ic)}<span>${text}</span><b>${n}</b></button>`).join("");
  news=db.ideas.filter(i=>i.origin==="AI");
  if (!news.length) news=db.ideas;
  if(news.length) {
    const newestDay=news[0].created?.slice(0,10);
    news=news.filter(i=>i.created?.slice(0,10)===newestDay);
  }
  drawNews();
  $("heading").innerHTML=icon({projects:"branch",ideas:"bulb",runs:"history",deployments:"box"}[section])+labels[section];
  $("modules").hidden=section!=="projects";
  $("preAnalyze").hidden=section!=="projects";
  $("preAnalyze").disabled=!db.projects.length;
  $("preAnalyze").title=db.projects.length?"比较全部项目与本项目的模块":"暂无可分析的项目";
  $("deploy").hidden=!["projects","deployments"].includes(section);
  $("sync").hidden=section==="deployments";
  $("view").hidden=!["projects","ideas"].includes(section);
  document.querySelector('[data-view="timeline"]').hidden=section!=="projects";
  document.querySelector('[data-view="table"]').innerHTML=icon("list")+(section==="ideas"?"列表":"表格");
  document.querySelector('[data-group="auto"]').textContent=section==="ideas"?"按灵感来源":"按更新时间";
  $("filters").hidden=!(["projects","ideas"].includes(section));
  $("sync").disabled=active(null);
  $("sync").classList.toggle("spin",active(null));
  $("sync").innerHTML=icon("sync")+(active(null)?"更新中":"更新项目");
  $("sync").setAttribute("aria-label",active(null)?"更新中":"更新项目");
  results();
}
function drawNews() {
  $("ticker").hidden=!news.length;
  if (!news.length) return;
  newsIndex=(newsIndex+news.length)%news.length;
  const item=news[newsIndex];
  const title=item.origin==="AI" ? (item.created.startsWith(db.today)?"今日灵感":"最近灵感") : "灵感推荐";
  $("ticker").innerHTML=`<strong>${icon("spark")}${title}</strong>
    <button class="plain news" data-idea="${item.id}">${esc(item.title)}</button>${tag(item.category)}
    <small>${newsIndex+1} / ${news.length}</small>
    <button class="plain" data-news="-1" aria-label="上一条灵感">${icon("left")}</button>
    <button class="plain" data-news="1" aria-label="下一条灵感">${icon("right")}</button>`;
}
function results() {
  if(!db) return;
  const view=views[section];
  const board=view==="board";
  const timeline=section==="projects"&&view==="timeline";
  const byStage=grouping[section]==="stage";
  $("grouping").hidden=!board;
  $("boardHint").hidden=!(board&&byStage);
  $("workspace").classList.toggle("kanban",board);
  const title=section==="projects" ? ({board:"项目看板",timeline:"项目活动时间轴",table:"项目表格"})[view] :
    section==="ideas"&&board?"灵感看板":labels[section];
  document.querySelector("h1").textContent=title;
  document.title=title+" · Idea Auto Collector";
  document.querySelector(".legend").hidden=!timeline;
  document.querySelector(".range").hidden=!timeline;
  document.querySelectorAll("[data-view],[data-group]").forEach(b=>{
    const on=b.dataset.view ? b.dataset.view===view : b.dataset.group===grouping[section];
    b.classList.toggle("active",on);
    b.setAttribute("aria-pressed",String(on));
  });
  const q=$("keyword").value.toLowerCase().trim();
  const cat=$("direction").selectedIndex?$("direction").value:"";
  const st=$("status").selectedIndex?$("status").value:"";
  const sort=$("order").selectedIndex;
  let html="",count=0;
  const filter=selected ? idea(selected)?.title : (metric?"有版本发布的项目":"");
  $("selection").hidden=!filter;
  $("selection").innerHTML=filter ? `<button data-reset>筛选 · ${esc(filter)} ${icon("x",14)}</button>` : "";
  if(section==="deployments") {
    count=db.deployments.length;
    html=deploymentResults();
  } else if(section==="projects"){
    drawn=db.projects.filter(p=>{
      const ideas=p.ideas.map(idea).filter(Boolean);
      if(selected&&!p.ideas.includes(selected) || metric&&!isRelease(p)) return false;
      if(cat&&!ideas.some(i=>i.category===cat))return false;
      if(st && !(st==="近 30 天活跃" ? !p.archived && age(p)<30 : statusOf(p)===st))return false;
      return matches([p.full_name,p.description,p.language,...p.modules.map(m=>m.name),...ideas.flatMap(i=>[i.title,i.detail,i.query,i.category])],q);
    }).sort([(a,b)=>age(a)-age(b)||b.stars-a.stars,(a,b)=>b.stars-a.stars,
      (a,b)=>age(b)-age(a),(a,b)=>short(a).localeCompare(short(b)),
      (a,b)=>b.relevance-a.relevance||age(a)-age(b)][sort]);
    count=drawn.length;
    if(count) html=board ? kanban(drawn,"project") : timeline ? chart() : table();
    if(selected && active(selected)) html=`<div class="empty spin">${icon("sync")} 正在 GitHub 匹配相关项目…</div>`+html;
    if(selected && !active(selected) && idea(selected)?.error) html=`<div class="empty warning">${esc(idea(selected).error)}<button data-idea="${selected}">修改关键词或重试</button></div>`+html;
    if(selected && !html && !related(selected).length) html=`<div class="empty">没有找到相关项目。试试两个英文关键词。<button data-idea="${selected}">调整检索条件</button></div>`;
  } else if(section==="ideas"){
    const items=db.ideas.filter(i=>(!cat||i.category===cat) && (!st||i.origin===st) &&
      matches([i.title,i.detail,i.query,i.category,...related(i.id).map(p=>p.full_name)],q));
    if(sort===1) items.reverse();
    if(sort===2) items.sort((a,b)=>related(b.id).length-related(a.id).length);
    count=items.length; html=board&&count ? kanban(items,"idea") : items.map(ideaRow).join("");
  } else {
    count=db.runs.length;
    html=db.runs.map(r=>`<div class="log"><time>${esc(r.started.slice(0,16).replace("T"," "))}</time>
      <div><h3>${esc(r.label)} ${esc(idea(r.idea_id)?.title)}</h3><p>${esc(r.summary||"正在更新，请稍候…")}</p>
      ${r.error?`<p class="warning">${esc(r.error)}</p>`:""}</div>
      <span class="tag ${r.error?"warning":""}">${r.error?"有异常":r.finished?"已完成":"采集中"}</span></div>`).join("");
  }
  $("count").textContent=count;
  const scrollLeft=$("results").querySelector(".board")?.scrollLeft||0;
  if(!html && section==="runs") {
    html='<div class="empty">还没有采集记录。</div>';
  } else if(!html && section==="deployments") {
    html='<div class="empty">还没有部署比较批次。请先在项目看板选择相似项目。</div>';
  } else if(!html && !db.ideas.length && !db.projects.length) {
    html='<div class="empty firstUse">录入一条灵感，自动查找相关公开项目并跟踪进展。<button class="primary" data-add>录入第一条灵感</button></div>';
  } else if(!html && section==="projects" && !db.projects.length && !selected) {
    const hint=db.runs.some(r=>!r.finished)?"正在匹配公开项目…":"尚未匹配到公开项目，可在灵感库中调整检索关键词。";
    html=`<div class="empty firstUse">${hint}<button data-metric="ideas">查看灵感库</button></div>`;
  }
  if(board && !count && html) html+=kanban([],section==="projects"?"project":"idea");
  $("results").innerHTML=html||'<div class="empty">没有符合当前条件的记录。<button data-reset>清除筛选</button></div>';
  if(scrollLeft && $("results").querySelector(".board")) $("results").querySelector(".board").scrollLeft=scrollLeft;
}
function planNote(batch) {
  const p=batch.plan;
  const messages=[p.engine_error];
  if(p.pressure==="critical") messages.push("swarm-it 检测到资源紧张，请释放内存或磁盘空间后重新预览");
  else if(p.deferred) messages.push(p.deferred+" 个任务暂缓，执行时按可用资源重新排程");
  return messages.filter(Boolean).map(m=>`<p class="warning">${esc(m)}</p>`).join("");
}
function deployTable(batch,preview=false) {
  const labels={passed:"通过",failed:"失败",running:"验证中",skipped:"跳过",cancelled:"已取消"};
  return `<div class="deployScroll"><table class="deployTable">
    <thead><tr><th>仓库与提交</th><th>验证环境</th><th>${preview?"预排批次":"结果"}</th><th>耗时</th><th>${preview?"检查方式":"验证记录"}</th></tr></thead>
    <tbody>${batch.items.map((item,index)=>{
      const task=batch.plan.execution_plan.find(t=>t.id==="deploy-"+(index+1));
      const timing=item.started && item.finished ? ((Date.parse(item.finished)-Date.parse(item.started))/1000).toFixed(1)+" s" : "—";
      const status=preview?(task?`第 ${task.wave+1} 组 · ${task.subwave+1}`:"暂缓"):labels[item.status]||item.status;
      const kind=item.profile==="Static"?"静态首页":item.profile==="Go"?"Go 测试":"首页或离线测试";
      return `<tr><td>${link("https://github.com/"+item.full_name+"/commit/"+item.sha,item.full_name)}
        <code title="${esc(item.sha)}">${esc(item.sha.slice(0,12))}</code></td>
        <td>${esc(batch.plan.images?.[item.profile]||item.profile)}</td>
        <td class="${item.status==="passed"?"deployPass":item.status==="failed"?"warning":""}">${esc(status)}</td>
        <td>${timing}</td><td>${esc(preview?kind:item.detail||"等待执行")}</td></tr>`;
    }).join("")}</tbody></table></div>`;
}
function deploymentResults() {
  return db.deployments.map(batch=>{
    const busy=["运行中","排队中"].includes(batch.status);
    const waiting=batch.status==="待批准";
    const finished=batch.items.filter(i=>i.finished).length;
    return `<article class="deployBatch">
      <div class="deployHead"><div><h3>批次 #${batch.id} · ${esc(batch.status)}</h3>
      <p>${esc(batch.created.slice(0,16).replace("T"," "))} · ${esc(batch.summary||(waiting?"仅预览，尚未下载代码":`已处理 ${finished}/${batch.items.length} 个项目`))}</p></div>
      ${busy?`<button data-stop-batch="${batch.id}">停止后续部署</button>`:`<button data-repeat="${batch.id}">${waiting?"复核计划":"重新比较"}</button>`}</div>
      ${waiting?planNote(batch):""}${deployTable(batch,waiting)}
      ${batch.error?`<p class="warning">${esc(batch.error)}</p>`:""}</article>`;
  }).join("");
}
let deployBatchId=null,previewVersion=0;
function clearPreview() {
  previewVersion++;
  deployBatchId=null;
  $("deployConfirm").value="";
  $("deployConfirmation").hidden=true;
  $("approveDeploy").disabled=true;
  $("deployPlan").replaceChildren();
  $("deployError").textContent="";
  $("makeDeployPlan").disabled=!$("deployProjects").querySelector("input:checked");
}
function openDeployDialog(ideaId=null,previous=null) {
  if(!db)return;
  if($("drawer").open)$("drawer").close();
  const names=previous?.items.map(i=>i.full_name);
  const candidates=names?db.projects.filter(p=>names.includes(p.full_name)):
    ideaId?related(ideaId):section==="projects"?drawn:db.projects;
  $("deployTitle").textContent=ideaId?"比较 · "+idea(ideaId).title:"批量部署比较";
  $("deployProjects").innerHTML=candidates.map(p=>{
    const eligible=!p.archived && p.events.some(e=>e.kind==="commit" && /\/commit\/[a-f0-9]{40}$/.test(e.url));
    const hint=p.archived?"已归档":!eligible?"缺少固定提交，请先更新项目":p.language||"静态页面检查";
    return `<label class="deployChoice"><input type="checkbox" value="${esc(p.full_name)}" ${!eligible?"disabled":names||ideaId?"checked":""}>
    <span><b>${esc(p.full_name)}</b><small>${esc(hint)} · ${esc(p.description||"暂无简介")}</small></span></label>`;
  }).join("")||'<p class="hint">没有符合条件的项目，请先在灵感库检索关联项目。</p>';
  clearPreview();
  $("deployDialog").showModal();
  if(previous?.status==="待批准" && !previous.plan.engine_error && previous.plan.execution_plan.length) showPreview(previous);
}
function showPreview(batch) {
  $("deployPlan").innerHTML=`<div class="planCard"><b>swarm-it · #${batch.id} · ${batch.items.length} 个项目</b>
    ${planNote(batch)}${deployTable(batch,true)}</div>`;
  if(batch.plan.engine_error || !batch.plan.execution_plan.length) {
    $("deployError").textContent="当前仅可预览，环境就绪后请重新排程。";
    return;
  }
  deployBatchId=batch.id;
  $("deployConfirmation").hidden=false;
}
$("deploy").onclick=()=>openDeployDialog(section==="projects"?selected:null);
$("deployProjects").onchange=clearPreview;
$("deployDialog").onclose=clearPreview;
$("deployForm").onsubmit=e=>e.preventDefault();
$("makeDeployPlan").onclick=async()=>{
  const names=[...$("deployProjects").querySelectorAll("input:checked")].map(el=>el.value);
  clearPreview();
  if(!names.length || names.length>30){$("deployError").textContent="请选择 1 至 30 个项目";return;}
  const version=previewVersion;
  $("makeDeployPlan").disabled=true;
  $("deployError").textContent="正在检查 Docker 和 swarm-it 资源余量…";
  try {
    const result=await api("deploy/plan",{projects:names});
    if(version!==previewVersion)return;
    $("deployError").textContent="";
    showPreview(result);
    await load(true);
  } catch(error) {if(version===previewVersion)$("deployError").textContent=error.message;}
  finally {if(version===previewVersion)$("makeDeployPlan").disabled=false;}
};
$("deployConfirm").oninput=e=>{$("approveDeploy").disabled=!deployBatchId||e.target.value!=="批准部署";};
$("approveDeploy").onclick=async()=>{
  if(!deployBatchId||$("deployConfirm").value!=="批准部署")return;
  const id=deployBatchId;
  $("approveDeploy").disabled=true;
  $("deployForm").inert=true;
  try {
    await api("deploy/approve",{id,confirmation:"批准部署"});
    $("deployDialog").close();
    go("deployments");
    toast("已批准批次 #"+id+"，正在检查执行条件");
    await load(true);
  } catch(error) {
    $("deployError").textContent=error.message;
    $("approveDeploy").disabled=false;
  } finally {$("deployForm").inert=false;}
};
async function stopBatch(id){
  try {
    await api("deploy/cancel",{id});
    toast("已请求停止，正在运行的容器将完成本轮检查");
    await load(true);
  } catch(error){toast(error.message);}
}
// Activity columns are calculated from evidence. Follow-up stages are user decisions.
const activityColumns=["今日更新","1–6 天前","7–29 天前","更早或已归档"];
const columnColors=["#53d6b2","#65afff","#b79aff","#94a6bd"];
const stageColors=["#9cacc1","#66afff","#ffab64","#4dd5a8"];
function activityColumn(p) {
  if(p.archived || !p.last) return 3;
  const days=age(p);
  return days<=0 ? 0 : days<7 ? 1 : days<30 ? 2 : 3;
}
function stageMenu(item) {
  const title=item.full_name||item.title;
  const color=stageColors[db.stages.indexOf(item.stage)] || fallbackColor;
  return `<select class="cardStage" aria-label="${esc(title)} 的跟进阶段" style="color:${color}">
    ${db.stages.map(s=>`<option ${s===item.stage?"selected":""}>${esc(s)}</option>`).join("")}
  </select>`;
}
function repoCard(p,idx) {
  const [owner,name]=p.full_name.split("/");
  const latest=p.last;
  const category=selected?idea(selected)?.category:$("direction").selectedIndex ? $("direction").value : p.group;
  return `<button class="cardTitle plain" data-project="${idx}" title="${esc(p.full_name)}">
    <span class="avatar">${esc(name[0].toUpperCase())}<img draggable="false" src="https://avatars.githubusercontent.com/${esc(owner)}?s=72" alt="" loading="lazy"></span>
    <span class="cardName"><b class="ell">${esc(name)}</b><small class="ell">${esc(owner)}</small></span>
    <span class="starCount">${icon("star",13)} ${stars(p.stars)}</span></button>
    <div class="cardMeta">${tag(category)}${p.archived?tag("已归档"):""}<time>${esc(latest?.at||"暂无活动")}</time></div>
    <button class="plain matchLink" data-project="${idx}" aria-label="查看模块关联依据">${projectBadge(p)}${icon("right",13)}</button>
    ${latest?`<a class="update" draggable="false" href="${esc(safeUrl(latest.url))}" target="_blank" rel="noopener noreferrer" title="${esc(latest.text)}">
      ${icon(latest.kind==="release"?"tag":"branch",13)} ${esc(latest.text)}</a>`:'<p class="update">暂无公开进展</p>'}
    <div class="cardFoot"><button class="plain" data-project="${idx}">${icon("bulb",14)}${p.ideas.length} 条灵感</button>${stageMenu(p)}</div>`;
}
function ideaCard(i) {
  const note=active(i.id)?"检索中":i.error?"检索失败":related(i.id).length+" 个项目";
  return `<div class="cardMeta">${tag(i.category)}<time>${esc(i.created.slice(0,10))}</time></div>
    <button class="plain ideaTitle" data-idea="${i.id}">${esc(i.title)}</button>
    <button class="plain update ideaText" data-idea="${i.id}">${esc(i.detail||i.query)}</button>
    <div class="links">${esc(i.origin)} ${sourceLink(i)}</div>
    <div class="cardFoot"><button class="plain" data-related="${i.id}">${icon("box",14)}${note}</button>${stageMenu(i)}</div>`;
}
function kanban(items,kind) {
  const staged=grouping[section]==="stage";
  const project=kind==="project";
  const columns=staged?db.stages:project?activityColumns:["AI","手动","精选"];
  const buckets=columns.map(()=>[]);
  items.forEach((item,idx)=>{
    const col=staged?columns.indexOf(item.stage):project?activityColumn(item):columns.indexOf(item.origin);
    const id=item.full_name||item.id;
    buckets[Math.max(0,col)].push(`<article class="kanbanCard" data-kind="${kind}" data-id="${esc(id)}" draggable="${staged}">
      ${staged?`<span class="grip" aria-hidden="true">${icon("grip",16)}</span>`:""}
      ${project?repoCard(item,idx):ideaCard(item)}</article>`);
  });
  const icons=staged?["bulb","search","pulse","check"]:project?["pulse","clock","history","box"]:["spark","bulb","star"];
  return `<div class="board" style="--cols:${columns.length}" role="region" tabindex="0" aria-label="${project?"项目":"灵感"}看板">
    ${columns.map((name,j)=>`<section class="column" style="--lane:${(staged?stageColors:columnColors)[j]}" ${staged?`data-stage="${esc(name)}"`:""}>
      <h3>${icon(icons[j],16)}${esc(name==="AI"?"AI 搜集":name==="手动"?"手动录入":name)}<span>${buckets[j].length}</span></h3>
      ${buckets[j].join("")||`<div class="dropSpace">${staged?"拖动卡片到这里":"暂无记录"}</div>`}
    </section>`).join("")}</div>`;
}
async function setStage(card,stage){
  const {kind,id}=card.dataset;
  const menu=card.querySelector(".cardStage");
  if(savingStage) {menu.value=menu.querySelector("[selected]").value;return;}
  savingStage=true;
  menu.disabled=true;
  try{
    await api("stage",{kind,id:kind==="idea"?Number(id):id,stage});
    await load(true);
    toast("跟进阶段已更新为「"+stage+"」");
  } catch(error) {
    menu.value=menu.querySelector("[selected]").value;
    toast(error.message);
  } finally {
    menu.disabled=false;
    savingStage=false;
  }
}
function clearDrag(){
  moving?.classList.remove("moving");
  moving=null;
  document.querySelector(".column.over")?.classList.remove("over");
}
document.addEventListener("change",e=>{
  if(e.target.matches(".cardStage")) setStage(e.target.closest(".kanbanCard"),e.target.value);
});
document.addEventListener("dragstart",e=>{
  const card=e.target.closest('.kanbanCard[draggable="true"]');
  if(!card)return;
  if(savingStage||e.target.closest("select, a")){e.preventDefault();return;}
  moving=card;
  e.dataTransfer.effectAllowed="move";
  e.dataTransfer.setData("text/plain",card.dataset.id);
  requestAnimationFrame(()=>{if(moving===card) card.classList.add("moving");});
});
document.addEventListener("dragover",e=>{
  if(!moving)return;
  const target=e.target.closest(".column[data-stage]");
  const prior=document.querySelector(".column.over");
  if(prior!==target)prior?.classList.remove("over");
  if(!target)return;
  e.preventDefault();
  const board=target.parentElement;
  const rect=board.getBoundingClientRect();
  if(e.clientX<rect.left+48) board.scrollLeft-=30;
  if(e.clientX>rect.right-48) board.scrollLeft+=30;
  if(!target.contains(moving)){
    e.dataTransfer.dropEffect="move";
    target.classList.add("over");
  }
});
document.addEventListener("drop",e=>{
  if(!moving)return;
  const target=e.target.closest(".column[data-stage]");
  e.preventDefault();
  const card=moving;
  clearDrag();
  if(target && !target.contains(card))setStage(card,target.dataset.stage);
});
document.addEventListener("dragend",clearDrag);
function identity(p,idx) {
  const owner=esc(p.full_name.split("/")[0]);
  return `<button class="plain identity" data-project="${idx}" title="${esc(p.full_name)}">
    <span class="avatar">${esc(short(p)[0].toUpperCase())}<img loading="lazy" alt="" src="https://avatars.githubusercontent.com/${owner}?s=72"></span>
    <span class="copy"><b>${esc(short(p))}</b><span class="subline"><i class="dot"></i>${esc(p.group)} ${icon("star",12)}${stars(p.stars)}</span>${projectBadge(p)}</span>
  </button>`;
}
function table(){
  return `<div class="columns"><span>项目</span><span>活跃状态</span><span>最新进展</span><span>关联灵感</span><span>最近更新</span></div>`+
    drawn.map((p,i)=>`<div class="dataRow" style="--color:${colorFor(p.group)}">${identity(p,i)}${statusTag(p)}
      ${p.last?link(p.last.url,p.last.text):"<span>暂无记录</span>"}<span>${p.ideas.length} 条灵感</span><time>${esc(p.last?.at||"–")}</time>
      <button class="plain" data-project="${i}" aria-label="项目详情">${icon("right")}</button></div>`).join("");
}
function sourceLink(i) {
  return i.source_url?link(i.source_url,"来源 · "+i.source_date):"";
}
function ideaRow(i){
  const projects=related(i.id),state=active(i.id)?"正在检索…":i.error||(!projects.length?"暂无匹配":"");
  return `<div class="idea"><div><h3>${esc(i.title)}</h3><p>${esc(i.detail||i.query)}</p>
    <div class="links">${tag(i.category)}<span>${esc(i.origin)} · ${stamp(i.created)}</span>${sourceLink(i)}<span class="warning">${esc(state)}</span></div></div>
    <div class="actions"><button data-idea="${i.id}">查看灵感</button><button data-related="${i.id}">${projects.length} 个项目 ${icon("right",12)}</button></div></div>`;
}
// Keep all dates in UTC days. Panning moves one shared window across every row.
function scale(){
  const months=Number($("scale").value);
  const span=months*365.25/12*DAY;
  const now=Date.parse(db.today);
  const end=now+span*.055+offset;
  const start=end-span;
  return {span,now,start,end,pos:ms=>100*(ms-start)/span};
}
function chart(){
  const {now,start,end,pos}=scale();
  const width=$("results").clientWidth;
  const mobile=width<720;
  const step=Math.max(1,Math.ceil(45*Number($("scale").value)/Math.max(120,width-(mobile?156:404))));
  const first=new Date(start);
  const year=first.getUTCFullYear();
  let month=first.getUTCMonth(), header="",stripes="";
  const yearText=fmtDate(start).slice(0,4)+(new Date(end).getUTCFullYear()===year?"":"–"+fmtDate(end).slice(2,4));
  for(;Date.UTC(year,month,1)<end;month+=step){
    const x=pos(Date.UTC(year,month,1)),w=pos(Date.UTC(year,month+step,1))-x;
    const col=`<span class="month" style="left:${x}%;width:${w}%">`;
    header+=col+((x+w/2>0 && (pos(now)>101||Math.abs(x+w/2-pos(now))>3))?((month%12)+1)+"月":"")+"</span>";
    stripes+=col+"</span>";
  }
  const todayMark=pos(now)>=0&&pos(now)<=100?`<span class="now" style="left:${pos(now)}%">`:"";
  const axis=`<div class="axis"><span>项目名称 &nbsp; · &nbsp; ${yearText}</span><div class="months">${header}${todayMark?todayMark+"<b>今天</b></span>":""}</div><span class="right">最近更新</span></div>`;
  const px=Math.max(100,width-(mobile?156:420));
  return axis+drawn.map((p,i)=>{
    const points=p.events.map(e=>pos(Date.parse(e.at)));
    const x1=Math.max(0,points.at(-1)),x2=Math.min(100,points[0]);
    const bar=x2>x1?`<span class="band" style="left:${x1}%;width:${x2-x1}%"></span>`:"";
    let lastLabel=Infinity;
    const nodes=points.map((x,j)=>{
      if(x<0||x>100) return "";
      const e=p.events[j];
      const version=e.kind==="release" && e.text.match(/^v?\d+(?:\.\d+){1,3}(?:-\w+)?/i);
      const label=version && (lastLabel-x)*px>6500 && Math.min(x,100-x)*px>3000 && px>375;
      if(label) lastLabel=x;
      return `<button class="plain node" data-node="${i},${j}" aria-label="${esc(short(p)+" "+e.at+" "+kinds[e.kind]+" "+e.text)}" style="left:${x}%">
        <b class="point ${e.kind}"></b>${label?`<small>${esc(version[0])}</small>`:""}</button>`;
    }).reverse().join("");
    return `<div class="track" style="--color:${colorFor(p.group)}">${identity(p,i)}
      <div class="lane">${stripes}${bar}${todayMark?todayMark+"</span>":""}${nodes}</div>
      <button class="right plain" data-project="${i}">${esc(p.last?.at||"–")}${icon("right")}</button></div>`;
  }).join("");
}
function drawer(title,html) {
  $("drawerTitle").textContent=title;
  $("detail").innerHTML=html;
  $("drawer").showModal();
  $("drawer").scrollTop=0;
}
function projectDetail(p) {
  drawer("项目详情",`<div style="--color:${colorFor(p.group)}">${statusTag(p)}
    <h3>${esc(p.full_name)}</h3><p>${esc(p.description)}</p>
    <div class="links">${link(p.url,"GitHub 仓库")}<span>${icon("star",13)} ${stars(p.stars)}</span>${esc(p.language)}</div>
    ${moduleDetails(p)}
    <h4>关联灵感 · ${p.ideas.length}</h4>
    ${p.ideas.map(id=>idea(id)).filter(Boolean).map(i=>`<button class="rowlink plain" data-idea="${i.id}">${esc(i.title)}${icon("right")}</button>`).join("")}
    <h4>进展记录 · ${p.events.length}</h4>
    ${p.events.map(e=>`<a class="event" href="${esc(safeUrl(e.url))}" target="_blank" rel="noopener noreferrer"><b class="point ${esc(e.kind)}"></b>
      <time>${esc(e.at)} · ${esc(kinds[e.kind]||e.kind||"活动")}</time>${esc(e.text)} ${arrow}</a>`).join("")||"暂无公开进展"}</div>`);
}
function ideaDetail(i){
  const projects=related(i.id);
  drawer("灵感详情",`${tag(i.category)}<h3>${esc(i.title)}</h3>
    <div class="links">${esc(i.origin)} · ${stamp(i.created)} ${sourceLink(i)}</div>
    <p>${esc(i.detail)}</p><h4>GitHub 检索关键词</h4>
    <input type="text" id="newQuery" aria-label="检索关键词" maxlength="100" value="${esc(i.query)}">
    <p class="hint">重新检索会保存关键词，已关联的项目将保留。</p>
    <p class="warning" id="queryError">${esc(i.error)}</p>
    <div class="links"><button data-rescan="${i.id}" ${active(i.id)?"disabled":""}>${icon("sync")}重新检索</button>
    <button data-related="${i.id}">${icon("board")}查看关联项目</button>${projects.length?`<button data-compare="${i.id}">部署比较</button>`:""}</div>
    <h4>关联项目 · ${projects.length}</h4>
    ${projects.map(p=>`<button data-name="${esc(p.full_name)}" class="rowlink plain">${esc(p.full_name)}${icon("right")}</button>`).join("")||"尚无匹配记录"}`);
}
async function sync(id=null) {
  try{
    const result=await api("sync",id?{id,query:$("newQuery").value}:{});
    pending=result.run;
    if(id) go("projects",id);
    toast(id?"正在重新检索…":"正在同步 GitHub 进展，可继续浏览");
    await load(true);
  }catch(e){
    if ($("drawer").open && $("queryError")) $("queryError").textContent=e.message;
    else toast(e.message);
  }
}
// Read the same fenced text blocks that readers can copy on GitHub.
const promptChoice=$("promptChoice"), promptText=$("promptText");
const promptStatus=$("promptStatus"), copyPrompt=$("copyPrompt");
promptChoice.onchange=()=>{
  promptText.value=promptChoice.value;
  promptText.scrollTop=0;
  promptStatus.textContent="";
};
$("prompts").onclick=async()=>{
  $("promptDialog").showModal();
  promptStatus.textContent="";
  if(promptChoice.options.length) return;
  promptStatus.textContent="Loading prompts…";
  try {
    const response=await fetch("/prompts.md");
    if(!response.ok) throw Error();
    const guide=(await response.text()).replace(/\r\n/g,"\n");
    const blocks=guide.matchAll(/^## (.+)\n\n```text\n([\s\S]*?)\n```$/gm);
    const choices=Array.from(blocks,([,title,body])=>new Option(title,body));
    if(!choices.length) throw Error();
    promptChoice.replaceChildren(...choices);
    promptChoice.disabled=copyPrompt.disabled=false;
    promptChoice.onchange();
  } catch {
    promptStatus.textContent="Unable to load prompts. Restart the local collector and try again.";
  }
};
copyPrompt.onclick=async()=>{
  try {
    await navigator.clipboard.writeText(promptText.value);
    promptStatus.textContent="Copied. Paste it into your project chat.";
  } catch {
    promptText.focus();
    promptText.select();
    promptStatus.textContent="Text selected. Press Ctrl+C or ⌘C to copy.";
  }
};
$("add").onclick=()=>{
  $("formError").textContent="";
  $("editor").showModal();
  $("form").elements.title.focus();
};
$("form").onsubmit=async event=>{
  event.preventDefault();
  const submit=$("form").querySelector("[type=submit]");
  submit.disabled=true;
  try {
    const result=await api("ideas",Object.fromEntries(new FormData($("form"))));
    pending=result.run;
    $("editor").close();
    $("form").reset();
    await load(true);
    go("projects",result.idea);
    if(pending===result.run) toast("灵感已保存，正在检索相关项目");
  } catch(e){$("formError").textContent=e.message;}
  finally {submit.disabled=false;}
};
function pan(amount){
  const {span}=scale();
  offset=Math.min(.8*span,Math.max(-30*365.25*DAY,offset+amount));
  $("tip").hidden=true;
  results();
}
let drag, skip=false;
const grid=$("results");
grid.onpointerdown=e=>{
  if(e.button!==0||!e.target.closest(".lane,.months")) return;
  skip=false;
  drag={pointer:e.pointerId,x:e.clientX,initial:offset,w:e.target.closest(".lane,.months").clientWidth};
};
grid.onpointermove=e=>{
  if(!drag || drag.pointer!==e.pointerId) return;
  const dx=e.clientX-drag.x;
  if(Math.abs(dx)<5&&!skip) return;
  skip=true;
  grid.setPointerCapture(e.pointerId);
  pan(drag.initial-offset-dx/drag.w*scale().span);
};
grid.onpointerup=grid.onpointercancel=()=>{drag=null;setTimeout(()=>skip=false,0);};
function pointOf(el){
  const [i,j]=el.dataset.node.split(",").map(Number);
  return drawn[i].events[j];
}
function showTip(el){
  const t=$("tip"),e=pointOf(el), rect=el.getBoundingClientRect();
  t.innerHTML=`<b>${esc(e.at)} · ${esc(kinds[e.kind]||e.kind||"活动")} ${arrow}</b>${esc(e.text)}`;
  t.hidden=false;
  t.style.left=Math.max(6,Math.min(innerWidth-t.offsetWidth-8,rect.x-t.offsetWidth/2))+"px";
  t.style.top=(rect.y>t.offsetHeight+10?rect.y-t.offsetHeight-6:rect.bottom+6)+"px";
}
grid.onmouseover=grid.onfocusin=e=>{
  const el=e.target.closest("[data-node]");
  if(el&&!drag)showTip(el);
};
grid.onmouseout=grid.onfocusout=()=>{$("tip").hidden=true;};
window.addEventListener("scroll",()=>$("tip").hidden=true);
$("today").onclick=()=>pan(-offset);
$("prev").onclick=()=>pan(-scale().span*.65);
$("next").onclick=()=>pan(scale().span*.65);
$("sync").onclick=()=>sync();
$("filters").oninput=e=>{
  if(e.target===$("scale"))offset=0;
  results();
};
document.addEventListener("error",event=>{
  if(event.target.matches?.(".avatar img"))event.target.remove();
},true);
document.addEventListener("keydown",e=>{
  if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="k"&&!document.querySelector("dialog[open]")){
    e.preventDefault();
    if(section==="runs")go("projects");
    $("keyword").focus();
  }
});
document.addEventListener("click",e=>{
  const btn=e.target.closest("button");
  if(!btn||skip)return;
  const d=btn.dataset;
  if("close" in d)btn.closest("dialog").close();
  if("reset" in d)navigate(section);
  if("news" in d){newsIndex+=Number(d.news);drawNews();}
  if(d.view){views[section]=d.view; results();}
  if(d.group){
    grouping[section]=d.group;
    try {localStorage.setItem("ideaCollector.group."+section,d.group);} catch {}
    results();
    const board=$("results").querySelector(".board");
    if(board) board.scrollLeft=0;
  }
  if(d.metric)go(d.metric==="ideas"?"ideas":"projects",null,["active","releases"].includes(d.metric)?d.metric:"");
  if("configure" in d){$("drawer").close();$("modules").click();}
  if(d.project)projectDetail(drawn[Number(d.project)]);
  if(d.name)projectDetail(db.projects.find(p=>p.full_name===d.name));
  if(d.idea)ideaDetail(idea(Number(d.idea)));
  if(d.related)go("projects",Number(d.related));
  if(d.compare)openDeployDialog(Number(d.compare));
  if(d.repeat)openDeployDialog(null,db.deployments.find(b=>b.id===Number(d.repeat)));
  if(d.stopBatch)stopBatch(Number(d.stopBatch));
  if(d.rescan)sync(Number(d.rescan));
  if("add" in d)$("add").click();
  if(d.node)window.open(safeUrl(pointOf(btn).url),"_blank","noopener,noreferrer");
});
document.querySelectorAll("dialog").forEach(dialog=>dialog.addEventListener("click",e=>{
  const r=dialog.getBoundingClientRect();
  if(e.target===dialog&&(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom))dialog.close();
}));
window.addEventListener("hashchange",()=>navigate());
document.querySelectorAll('a[href^="#"]').forEach(a=>a.addEventListener("click",()=>{
  if(a.hash===location.hash)navigate();
}));
let resizeTimer;
window.onresize=()=>{clearTimeout(resizeTimer);resizeTimer=setTimeout(results,100);};
load();
setInterval(()=>{if(!document.hidden && !drag && (!db || db.runs.some(r=>!r.finished) || db.deployments?.some(b=>["排队中","运行中"].includes(b.status)) || pending))load();},1500);
setInterval(()=>{if(!document.hidden&&!drag)load();},30000);
document.addEventListener("visibilitychange",()=>{if(!document.hidden)load();});
