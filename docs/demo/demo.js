"use strict";
const $ = id => document.getElementById(id);
const ICONS = {
  panels:"M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  pulse:"M2 12h5l3-9 4 18 3-9h5",
  grip:"M7 6h.1M12 6h.1M17 6h.1M7 12h.1M12 12h.1M17 12h.1",
  bulb:"M9 18h6m-5 4h4M8 15c0-2-3-3-3-7a7 7 0 0 1 14 0c0 4-3 5-7 0ZM12 15v-4m-2-2 2 2 2-2",
  github:"M9 22v-3c-4 1-4-2-6-2m12 5v-4c0-1-.5-2-1-2 3-.5 6-1.6 6-6 0-1.3-.5-2.6-1.5-3.5.4-1 .3-2.4 0-3.5-1.3 0-2.6.6-4 1.4a12 12 0 0 0-5 0C8 3.6 6.8 3 5.5 3c-.3 1-.4 2.4 0 3.5A5 5 0 0 0 4 10c0 4.4 3 5.5 6 6-.5 0-1 1-1 2v1",
  open:"M13 4h7v7m0-7L9 15m0-10H4v15h15v-5",
  plus:"M12 5v14M5 12h14", x:"M6 6l12 12M18 6 6 18",
  search:"M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6",
  spark:"m10 3 2.4 6.6L19 12l-6.6 2.4L10 21l-2.4-6.6L1 12l6.6-2.4ZM19 2v5m-2.5-2.5h5",
  board:"M3 4h18v16H3zM9 4v16m6-16v16m-9-9h1m5 0h1m5 0h1", gantt:"M3 4v16h18M7 6h7M11 11h9M8 16h8",
  table:"M3 5h18v14H3zM3 10h18m-18 4h18M9 5v14", right:"m9 6 6 6-6 6", reset:"M20 7V3m0 4h-4m4 0a9 9 0 0 0-16 1m0 9v4m0-4h4m-4 0a9 9 0 0 0 16-1",
  clock:"M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M12 6v6l4 2", star:"m12 2 3 6.5 7 1-5 5 1.3 7-6.3-3.4-6.3 3.4 1.3-7-5-5 7-1Z",
  sun:"M12 3v2m0 14v2M3 12h2m14 0h2M5.6 5.6 7 7m10 10 1.4 1.4M18.4 5.6 17 7M7 17l-1.4 1.4M16.5 12a4.5 4.5 0 1 1-9 0 4.5 4.5 0 0 1 9 0Z",
  moon:"M20.5 14.5A8.5 8.5 0 0 1 9.5 3.5a8.5 8.5 0 1 0 11 11Z",
  monitor:"M4 5h16v11H4zM8 21h8m-4-5v5",
  contrast:"M12 3a9 9 0 1 0 0 18V3Z"
};
document.querySelectorAll("[data-i]").forEach(el => {
  const path=ICONS[el.dataset.i]||ICONS.panels;
  el.outerHTML=`<svg aria-hidden="true" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${path}"/></svg>`;
});
const stages=["To assess","Researching","Validating","Adopted"];
const stageColors={"To assess":"var(--assess)","Researching":"var(--research)","Validating":"var(--validate)","Adopted":"var(--adopted)"};
const areas=["All areas","Product design","Technical research","Market research","User experience","Operations and growth","Other"];
const clone=x=>JSON.parse(JSON.stringify(x));
// The fictional snapshot spans 90 days. Use UTC so the labels are identical in every time zone.
const sampleToday=Date.UTC(2026,11,30), day=86400000;
const shortDate=new Intl.DateTimeFormat("en-US",{month:"short",day:"numeric",timeZone:"UTC"});
function eventDate(age){return age===0?"Today":shortDate.format(sampleToday-age*day)}
const defaults=[
  {key:"release-radar",repo:"papertrail-labs/release-radar",title:"Release radar",area:"Technical research",stars:3460,language:"Python",stage:"To assess",match:3,desc:"Track releases across GitHub repositories and build a digest.",events:[[36,"Refined release parsing",false],[12,"v1.12.0 · Release digest",true],[0,"Add per-repository release digests",false]]},
  {key:"boardkit",repo:"blueframe/boardkit",title:"Boardkit",area:"Product design",stars:1872,language:"TypeScript",stage:"Researching",match:2,desc:"A keyboard-friendly Kanban board.",events:[[10,"Added swimlane filters",false],[0,"v2.4.0 · Keyboard navigation",true]]},
  {key:"repo-lens",repo:"maple-dev/repo-lens",title:"Repo lens",area:"Market research",stars:898,language:"Go",stage:"Validating",match:1,desc:"Explore and rank public repositories.",events:[[14,"v1.8.0 · Search facets",true],[2,"Rank results by recent activity",false]]},
  {key:"feedback-hub",repo:"studio-elm/feedback-hub",title:"Feedback hub",area:"User experience",stars:621,language:"Python",stage:"Adopted",match:1,desc:"Organize feedback from support tickets.",events:[[19,"v1.4.0 · Saved views",true],[5,"Merge duplicate feedback threads",false]]},
  {key:"briefcase",repo:"inkwell-tools/briefcase",title:"Briefcase",area:"Product design",stars:2450,language:"TypeScript",stage:"To assess",match:1,desc:"Collect and export research notes.",events:[[30,"Added weekly templates",false],[8,"v1.12.0 · Export notes to Markdown",true]]},
  {key:"traceview",repo:"lighthouse-dev/traceview",title:"Traceview",area:"Technical research",stars:437,language:"Go",stage:"Researching",match:2,desc:"An interactive timeline for Git history.",events:[[54,"v1.10.0 · Timeline export",true],[19,"Group commits by release tag",false]]},
  {key:"pulse-mail",repo:"daylight-labs/pulse-mail",title:"Pulse mail",area:"Operations and growth",stars:990,language:"JavaScript",stage:"Validating",match:1,desc:"Build a weekly digest for your team.",events:[[73,"v1.10.0 · Weekly digests",true],[36,"Add weekly email templates",false]]},
  {key:"idea-shelf",repo:"orchard-dev/idea-shelf",title:"Idea shelf",area:"Product design",stars:318,language:"Python",stage:"Adopted",match:2,desc:"Turn ideas into a shared backlog.",events:[[75,"v1.8.0 · Labels",true],[53,"Support labels for saved ideas",false]]}
].map(p=>{
  const [age,update]=p.events.at(-1);
  return {...p,age,update};
});
let projects=clone(defaults), ideas=[], view="board", group="activity", activeIdea=null;
const esc=x=>String(x??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const github=x=>`https://github.com/${x}`;
const icon=(name)=>`<svg aria-hidden="true" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${ICONS[name]||ICONS.panels}"/></svg>`;
const themeStorageKey="ideaCollector.theme";
const themeModes=["system","light","dark","dimmed"];
const themeIcons={system:"monitor",light:"sun",dark:"moon",dimmed:"contrast"};
let themePreference="system";
try {
  const savedTheme=localStorage.getItem(themeStorageKey);
  if(themeModes.includes(savedTheme)) themePreference=savedTheme;
} catch {}
const systemTheme=()=>window.matchMedia?.("(prefers-color-scheme: light)").matches?"light":"dark";
const resolvedTheme=()=>themePreference==="system"?systemTheme():themePreference;
function updateThemeMenu(){
  const toggle=$("themeToggle"), menu=$("themeMenu");
  if(!toggle||!menu) return;
  const resolved=resolvedTheme(), toggleIcon=toggle.querySelector("svg");
  if(toggleIcon) toggleIcon.outerHTML=icon(themeIcons[themePreference]);
  toggle.setAttribute("aria-label","Change theme");
  toggle.title=`Current theme: ${themePreference[0].toUpperCase()+themePreference.slice(1)}`;
  menu.querySelectorAll("[data-mode]").forEach(button=>{
    const selected=button.dataset.mode===themePreference;
    button.setAttribute("aria-checked",String(selected));
    button.classList.toggle("active",selected);
    button.title=button.dataset.mode===resolved?"Active":"";
  });
}
function applyTheme(persist=false){
  const resolved=resolvedTheme();
  document.documentElement.dataset.theme=resolved;
  document.documentElement.style.colorScheme=resolved==="light"?"light":"dark";
  if(persist){
    try { localStorage.setItem(themeStorageKey,themePreference); } catch {}
  }
  updateThemeMenu();
}
function setThemeMenu(open,focus=false){
  const menu=$("themeMenu"), toggle=$("themeToggle");
  if(!menu||!toggle) return;
  menu.hidden=!open;
  toggle.setAttribute("aria-expanded",String(open));
  if(open&&focus) requestAnimationFrame(()=>$("themeMenu").querySelector('[aria-checked="true"]')?.focus());
}
function chooseTheme(mode){
  if(!themeModes.includes(mode)) return;
  themePreference=mode;
  applyTheme(true);
  setThemeMenu(false);
  $("themeToggle")?.focus();
}
applyTheme();
function save(){
  const progress=projects.map(({key,stage})=>({key,stage}));
  try{sessionStorage.setItem("iac-demo",JSON.stringify({projects:progress,ideas}))}catch{}
}
function load(){
  try{
    const data=JSON.parse(sessionStorage.getItem("iac-demo")||"null");
    if(!data)return;
    for(const p of projects){
      const saved=data.projects.find(x=>x.key===p.key);
      if(stages.includes(saved?.stage))p.stage=saved.stage;
    }
    ideas=(data.ideas||[]).map(withMatches);
  }catch{}
}
function initials(p){return p.repo.split("/")[1][0].toUpperCase()}
function metric(label,count,color,ico){return `<div class="metric" style="--color:${color}">${icon(ico)}<span>${label}</span><b>${count}</b></div>`}
function renderMetrics(){
  const active=projects.filter(p=>p.age<7).length;
  const releases=projects.reduce((total,p)=>total+p.events.filter(event=>event[2]).length,0);
  $("metrics").innerHTML=metric("Ideas saved",ideas.length,"var(--blue)","bulb")+metric("Projects tracked",projects.length,"var(--mint)","panels")+metric("Active this week",active,"var(--purple)","pulse")+metric("Releases recorded",releases,"var(--orange)","star");
}
function initSelects(){
  $("area").innerHTML=areas.map(x=>`<option>${x}</option>`).join("");
  $("category").innerHTML=areas.slice(1).map(x=>`<option>${x}</option>`).join("");
}
function projectText(p){
  return [p.repo,p.title,p.area,p.language,p.desc,p.update].join(" ").toLowerCase();
}
function words(text){
  return text.toLowerCase().match(/[\p{L}\p{N}]+/gu)||[];
}
function withMatches(idea){
  const terms=new Set(words(idea.query||idea.title).filter(w=>!["a","an","and","for","in","of","on","or","the","to","with"].includes(w)));
  const ranked=projects.map(p=>{
    const summary=new Set(words(projectText(p)));
    const history=new Set(words(p.events.map(e=>e[1]).join(" ")));
    let score=0;
    for(const term of terms){
      if(summary.has(term))score+=2;
      else if(history.has(term))score++;
    }
    return {key:p.key,score};
  });
  const matchKeys=ranked.filter(p=>p.score>0).sort((a,b)=>b.score-a.score).slice(0,3).map(p=>p.key);
  return {...idea,matchKeys};
}
function filtered(){
  const q=$("keyword").value.trim().toLowerCase(),area=$("area").value;
  const a=projects.filter(p=>{
    if(activeIdea&&!activeIdea.matchKeys.includes(p.key))return false;
    if(area!=="All areas"&&p.area!==area)return false;
    if(!q||projectText(p).includes(q)||p.events.some(e=>e[1].toLowerCase().includes(q)))return true;
    return ideas.some(i=>i.matchKeys.includes(p.key)&&[i.title,i.query,i.detail].some(text=>text?.toLowerCase().includes(q)));
  });
  const order=$("order").value;
  a.sort(order==="stars"?(x,y)=>y.stars-x.stars:order==="name"?(x,y)=>x.repo.localeCompare(y.repo):order==="match"?(x,y)=>y.match-x.match:(x,y)=>x.age-y.age);
  return a;
}
function card(p){
  const color=stageColors[p.stage], matches=p.match>=3?"Strong match":p.match===2?"Medium match":"Weak match";
  return `<article class="kanbanCard" data-key="${esc(p.key)}" draggable="${group==="stage"}" style="--color:${color}">
    ${group==="stage"?`<div class="grip">${icon("grip")}</div>`:""}
    <button class="project-name plain" data-open="${esc(p.key)}"><span class="avatar">${initials(p)}</span><span class="label"><b>${esc(p.title)}</b><small>${esc(p.repo.split("/")[0])}</small></span><span class="stars">${icon("star")}${p.stars<1000?p.stars:(p.stars/1000).toFixed(1)+"k"}</span></button>
    <div class="meta"><span class="tag" style="--color:${areaColor(p.area)}">${esc(p.area)}</span><time>${p.age===0?"Today":p.age+"d ago"}</time></div>
    <div class="match" style="--color:${matchColor(p.match)}"><span>${matches}</span></div>
    <button class="update plain" data-open="${esc(p.key)}">${icon(p.update.startsWith("v")?"star":"clock")}${esc(p.update)}</button>
    <div class="cardFoot"><button class="plain" data-open="${esc(p.key)}">View details ${icon("right")}</button><select class="cardStage" data-stage="${esc(p.key)}" style="--lane:${color}" aria-label="${esc(p.title)} stage">${stages.map(s=>`<option ${s===p.stage?"selected":""}>${s}</option>`).join("")}</select></div>
  </article>`;
}
function areaColor(a){return {"Technical research":"var(--mint)","Product design":"var(--blue)","Market research":"var(--purple)","User experience":"var(--orange)","Operations and growth":"var(--pink)",Other:"var(--neutral)"}[a]||"var(--neutral)"}
function matchColor(match){return match>=3?"var(--mint)":match===2?"var(--blue)":"var(--orange)"}
function byActivity(a){
  const buckets=[["Today",x=>x.age===0],["1–6 days ago",x=>x.age>0&&x.age<7],["7–29 days ago",x=>x.age>=7&&x.age<30],["Older or archived",x=>x.age>=30]];
  return buckets.map(([name,fn])=>({name,items:a.filter(fn)})).filter(x=>x.items.length);
}
function renderBoard(a){
  const data=group==="stage"?stages.map(name=>({name,items:a.filter(p=>p.stage===name)})):byActivity(a);
  const hint=group==="stage"?"Drag cards or use the stage menu to update progress.":"Use the stage menu or switch to By stage to drag cards.";
  const activityColors=["var(--mint)","var(--blue)","var(--purple)","var(--neutral)"];
  $("results").innerHTML=`<div class="board">${data.map((col,i)=>`<section class="column" data-stage="${esc(col.name)}" style="--lane:${group==="stage"?stageColors[col.name]||"var(--blue)":activityColors[i]}"><h3>${group==="stage"?icon("board"):icon("clock")}${col.name}<span>${col.items.length}</span></h3>${col.items.map(card).join("")||`<div class="drop">Drop cards here</div>`}</section>`).join("")}</div><div class="legend"><span><i class="point"></i> Latest update</span><span><i class="point release"></i> Release</span><span>${hint}</span></div>`;
  wireBoard();
}
function renderTable(a){
  $("results").innerHTML=`<div class="scroll"><table><thead><tr><th>Project</th><th>Area</th><th>Latest change</th><th>Stage</th><th>Stars</th></tr></thead><tbody>${a.map(p=>`<tr><td><button class="project-name plain" data-open="${esc(p.key)}"><span class="avatar" style="--color:${areaColor(p.area)}">${initials(p)}</span><span><b>${esc(p.repo)}</b><small>${esc(p.desc)}</small></span></button></td><td><span class="tag" style="--color:${areaColor(p.area)}">${esc(p.area)}</span></td><td>${esc(p.update)}</td><td><span class="tag" style="--color:color-mix(in srgb,${stageColors[p.stage]} 50%,var(--fg))">${esc(p.stage)}</span></td><td>${p.stars.toLocaleString()}</td></tr>`).join("")}</tbody></table></div>`;
  wireOpen();
}
function renderTimeline(a){
  const position=age=>100*(90-age)/90;
  const axis=[90,59,29,0].map(age=>`<span style="left:${position(age)}%">${eventDate(age)}</span>`).join("");
  const rows=a.map(p=>{
    const markers=p.events.map(([age,description,release],i)=>{
      const label=esc(`${eventDate(age)} ${description}`);
      const version=release?`<small>${esc(description.split(" ")[0])}</small>`:"";
      return `<button class="node plain" style="left:${position(age)}%" data-open="${esc(p.key)}" data-event="${i}" aria-label="${label}" title="${label}">
        <i class="point ${release?"release":""}"></i>${version}<time>${eventDate(age)}</time>
      </button>`;
    }).join("");
    return `<tr><th><button class="project-name plain" data-open="${esc(p.key)}"><span class="avatar" style="--color:${areaColor(p.area)}">${initials(p)}</span><span class="label"><b>${esc(p.repo)}</b><small>${esc(p.update)}</small></span></button></th><td><div class="lane" style="--color:${areaColor(p.area)};--start:${position(p.events[0][0])}%;--end:${100-position(p.age)}%">${markers}</div></td><td><time>${p.age===0?"Today":p.age+"d ago"}</time></td></tr>`;
  }).join("");
  $("results").innerHTML=`<div class="scroll"><table class="timeline"><thead><tr><th>Project</th><th><div class="axis">${axis}</div></th><th>Last update</th></tr></thead><tbody>${rows}</tbody></table></div><div class="legend"><span><i class="point"></i> Commit</span><span><i class="point release"></i> Release</span><span>Click a marker to review that sample event.</span></div>`;
  wireOpen();
}
function matchCount(idea){
  const count=idea.matchKeys.length;
  return `${count} matching project${count===1?"":"s"}`;
}
function renderIdeas(){
  if(!ideas.length){$("results").innerHTML=`<div class="empty">No ideas yet.<br><button class="primary" id="emptyAdd">Add your first idea</button></div>`;$("emptyAdd")?.addEventListener("click",openEditor);return}
  $("results").innerHTML=ideas.map(i=>`<article class="idea"><div><h3>${esc(i.title)}</h3><p>${esc(i.detail||"No description yet.")}</p><div class="flex"><span class="tag" style="--color:${areaColor(i.area)}">${esc(i.area)}</span><small>${matchCount(i)}</small></div></div><button class="primary" data-idea="${esc(i.id)}">View matches ${icon("right")}</button></article>`).join("");
  document.querySelectorAll("[data-idea]").forEach(b=>b.onclick=()=>{
    clearFilters();
    activeIdea=ideas.find(x=>x.id===b.dataset.idea);
    view="board";location.hash="#projects";render();toast(matchCount(activeIdea));
  });
}
function clearFilters(){
  activeIdea=null;
  $("keyword").value="";
  $("area").selectedIndex=0;
}
function render(){
  renderMetrics();
  const isIdeas=location.hash==="#ideas";
  const a=isIdeas?[]:filtered();
  $("heading").textContent=isIdeas?"Ideas board":"Project progress";
  $("count").textContent=isIdeas?ideas.length:a.length;
  document.querySelectorAll("nav a").forEach(a=>a.toggleAttribute("aria-current",a.getAttribute("href")===(isIdeas?"#ideas":"#projects")));
  document.querySelectorAll("#view button").forEach(x=>x.setAttribute("aria-pressed",x.dataset.view===view));
  document.querySelectorAll("#grouping button").forEach(x=>x.setAttribute("aria-pressed",x.dataset.group===group));
  document.querySelector(".tools").hidden=isIdeas;
  document.querySelector(".filters").hidden=isIdeas;
  $("grouping").hidden=view!=="board";
  if(isIdeas){$("selection").hidden=true;renderIdeas();return}
  $("preAnalyze").disabled=!a.length;
  const filters=[activeIdea?.title,$("keyword").value.trim(),$("area").selectedIndex?$("area").value:""].filter(Boolean);
  $("selection").hidden=!filters.length;
  $("selection").innerHTML=filters.length?`<button id="selectionButton">${icon("x")} <span>${esc(filters.join(" · "))}</span> <strong>Clear filters</strong></button>`:"";
  $("selectionButton")?.addEventListener("click",()=>{
    clearFilters();render();$("keyword").focus();
  });
  if(!a.length){
    const message=activeIdea&&!activeIdea.matchKeys.length
      ?"None of the eight sample projects matched this idea. Try adding an idea with “kanban” or “release”."
      :"No sample projects match these filters. Try another keyword or clear the filters.";
    $("results").innerHTML=`<div class="empty" role="status">${message}</div>`;
    return;
  }
  if(view==="timeline")renderTimeline(a);else if(view==="table")renderTable(a);else renderBoard(a);
}
function wireOpen(){document.querySelectorAll("[data-open]").forEach(x=>x.onclick=e=>{e.stopPropagation();openDetails(x.dataset.open,Number(x.dataset.event))})}
function changeStage(project,stage){
  if(!project||!stages.includes(stage))return;
  // Rebuilding a narrow board must not jump back to the first column.
  const left=$("results").querySelector(".board")?.scrollLeft;
  project.stage=stage;
  save();
  render();
  if(left)$("results").querySelector(".board").scrollLeft=left;
  toast(`Moved ${project.title} to ${stage}`);
}
function wireBoard(){
  wireOpen();
  document.querySelectorAll("select[data-stage]").forEach(sel=>{
    sel.onchange=()=>changeStage(projects.find(x=>x.key===sel.dataset.stage),sel.value);
  });
  if(group!=="stage")return;
  let moving=null;
  document.querySelectorAll(".kanbanCard").forEach(c=>{
    c.ondragstart=()=>{moving=c;c.classList.add("moving")};
    c.ondragend=()=>{moving?.classList.remove("moving");moving=null};
  });
  document.querySelectorAll(".column").forEach(col=>{
    col.ondragover=e=>{e.preventDefault();col.classList.add("over")};
    col.ondragleave=()=>col.classList.remove("over");
    col.ondrop=e=>{
      e.preventDefault();
      col.classList.remove("over");
      if(moving)changeStage(projects.find(x=>x.key===moving.dataset.key),col.dataset.stage);
    };
  });
}
function openEditor(){
  $("form").reset();$("category").value="Technical research";$("editor").showModal();
}
function fillExample(){document.querySelector("#form input[name=title]").value="Weekly release digest";document.querySelector("#form select[name=area]").value="Technical research";document.querySelector("#form textarea[name=detail]").value="Track releases across public GitHub repositories and quickly see what changed.";document.querySelector("#form input[name=query]").value="github release digest"}
function addIdea(e){
  e.preventDefault();const f=new FormData(e.currentTarget),title=String(f.get("title")).trim(),query=String(f.get("query")).trim();
  if(!title)return;
  const idea=withMatches({id:Date.now().toString(),title,area:f.get("area"),detail:f.get("detail"),query});
  ideas.push(idea);
  save();$("editor").close();location.hash="#ideas";render();toast(`Idea saved · ${matchCount(idea)}`);
}
function openDetails(key,selectedEvent){
  const p=projects.find(x=>x.key===key);if(!p)return;
  const compareOptions=[p,...filtered().filter(x=>x.key!==p.key)];
  $("drawerTitle").textContent=p.repo;
  $("detail").innerHTML=`<section><div class="flex spread"><span class="tag" style="--color:${areaColor(p.area)}">${esc(p.area)}</span><span class="stars">${icon("star")}${p.stars.toLocaleString()} stars</span></div><span class="idea-link">${esc(github(p.repo))}</span><small>Fictional repository · Sample data</small></section>
  <section><h3>Feature relevance</h3><p class="notice">Simulation only. This demo uses sample comparisons. The installed app can use OpenRouter.</p><select id="compareChoice" aria-label="Choose comparison">${compareOptions.map(x=>`<option value="${esc(x.key)}">${esc(x.repo)}</option>`).join("")}</select><div class="match" style="--color:${matchColor(p.match)}"><span>${p.match>=3?"Strong match":p.match===2?"Medium match":"Weak match"}</span></div><h4>Idea Auto Collector</h4><p>Find GitHub projects for an idea and track their commits, releases and follow-up stages on a local board.</p><h4>${esc(p.title)}</h4><p>${esc(p.desc)}</p><h4>Why it matters</h4><p>${esc(compareReason(p))}</p></section>
  <section><div class="flex spread"><h3>Project progress</h3><select class="cardStage" id="drawerStage" style="--lane:${stageColors[p.stage]}" aria-label="Project stage">${stages.map(s=>`<option ${s===p.stage?"selected":""}>${s}</option>`).join("")}</select></div><div>${p.events.map(([age,description,release],i)=>`<div class="event flex${i===selectedEvent?" selected":""}"><time>${eventDate(age)}</time><i class="point ${release?"release":""}" style="--color:${areaColor(p.area)}"></i><span>${esc(description)}</span></div>`).join("")}</div></section>
  <section><h3>Latest update</h3><p>${esc(p.update)}<br><small>Sample activity from a fictional repository.</small></p></section>`;
  if(!$("drawer").open)$("drawer").showModal();
  $("drawer").scrollTop=0;
  $("detail").querySelector(".selected")?.scrollIntoView({block:"center"});
  $("compareChoice").onchange=()=>openDetails($("compareChoice").value);
  $("drawerStage").onchange=()=>{
    changeStage(p,$("drawerStage").value);
    $("drawerStage").style.setProperty("--lane",stageColors[p.stage]);
  };
}
function compareReason(p){
  if(p.key==="release-radar")return "Both track releases across repositories. Release radar added a digest in v1.12.0. The release notes leave one question open. Can it send the digest every week?";
  if(p.key==="traceview")return "Both products make project activity easier to inspect. Traceview focuses on timelines, while Idea Auto Collector connects activity to an idea and follow-up stage.";
  if(p.key==="pulse-mail")return "Pulse mail builds weekly digests for teams. Its sample history mentions email templates but gives no evidence that it can collect releases from GitHub.";
  return "This project shares part of the workflow, but its primary function differs from idea tracking and repository comparison.";
}
function openCompare(){
  const first=$("results").querySelector("[data-open]");
  if(first)openDetails(first.dataset.open);
}
function toast(msg){$("toast").textContent=msg;$("toast").hidden=false;clearTimeout(toast.timer);toast.timer=setTimeout(()=>$("toast").hidden=true,2800)}
function reset(){
  projects=clone(defaults);ideas=[];view="board";group="activity";clearFilters();
  $("order").selectedIndex=0;
  try{sessionStorage.removeItem("iac-demo")}catch{}
  $("confirm").close();location.hash="#projects";render();toast("Demo reset");
}
function bind(){
  load();initSelects();
  $("add").onclick=openEditor;$("example").onclick=()=>{openEditor();fillExample()};$("prefill").onclick=fillExample;$("form").onsubmit=addIdea;
  $("preAnalyze").onclick=openCompare;$("reset").onclick=()=>$("confirm").showModal();$("restore").onclick=reset;
  $("themeToggle").onclick=()=>setThemeMenu($("themeMenu").hidden,true);
  $("themeMenu").onclick=event=>{const button=event.target.closest("[data-mode]");if(button)chooseTheme(button.dataset.mode)};
  $("themeMenu").onkeydown=event=>{
    if(event.key==="Tab"){
      event.preventDefault();setThemeMenu(false);
      (event.shiftKey?$("themeToggle"):$("reset"))?.focus();
      return;
    }
    const buttons=[...$("themeMenu").querySelectorAll("[data-mode]")], index=buttons.indexOf(document.activeElement);
    if(index<0)return;
    let next=index;
    if(event.key==="ArrowDown")next=(index+1)%buttons.length;
    else if(event.key==="ArrowUp")next=(index-1+buttons.length)%buttons.length;
    else if(event.key==="Home")next=0;
    else if(event.key==="End")next=buttons.length-1;
    else return;
    event.preventDefault();buttons[next].focus();
  };
  function dismissThemeMenu(event){
    if(!$("themeMenu").hidden&&!$("themePicker").contains(event.target))setThemeMenu(false);
  }
  document.addEventListener("click",dismissThemeMenu,true);
  document.addEventListener("focusin",dismissThemeMenu);
  document.addEventListener("keydown",event=>{
    if(event.key==="Escape"&&!$("themeMenu").hidden){setThemeMenu(false);$("themeToggle").focus()}
  });
  const colorScheme=window.matchMedia?.("(prefers-color-scheme: light)");
  colorScheme?.addEventListener?.("change",()=>{if(themePreference==="system")applyTheme()});
  window.addEventListener("storage",event=>{
    if(event.key!==themeStorageKey&&event.key!==null)return;
    themePreference=themeModes.includes(event.newValue)?event.newValue:"system";
    applyTheme();
  });
  document.querySelectorAll("[data-close]").forEach(b=>b.onclick=()=>b.closest("dialog").close());
  $("keyword").oninput=render;$("area").onchange=render;$("order").onchange=render;
  document.querySelectorAll("#view button").forEach(b=>b.onclick=()=>{view=b.dataset.view;render()});
  document.querySelectorAll("#grouping button").forEach(b=>b.onclick=()=>{group=b.dataset.group;render()});
  window.onhashchange=render;document.addEventListener("keydown",e=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="k"&&!document.querySelector("dialog[open]")&&location.hash!=="#ideas"){e.preventDefault();$("keyword").focus()}});
  render();
}
bind();
