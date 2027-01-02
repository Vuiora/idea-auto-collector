// Paper similarity, neighborhood pruning and path costs adapted from Agentero
// (c) 2026 poco-ai, MIT. See NOTICE. The SVG renderer uses the local dashboard.
import {translate as translateGraph} from "./graph-locales.mjs";

const LIMIT = 120, EXTERNAL_LIMIT = 12;
const clamp = (x, min, max) => Math.max(min, Math.min(max, x));
const doiUrl = doi => "https://doi.org/"+doi.split("/").map(encodeURIComponent).join("/");

function overlap(a, b) {
  if (a.size > b.size) return overlap(b, a);
  let count = 0;
  for (const key of a) if (b.has(key)) count++;
  return count;
}

// Reference targets can be outside the library. Citing works are only known
// from saved lists, including papers currently hidden by the user's filters.
export function network(papers, references, direct = false, includeIdeas = true) {
  const index = new Map(papers.map((paper, i) => [paper.doi, i]));
  const refs = papers.map(p => new Set(references[p.doi]));
  const citers = papers.map(() => new Set());
  const ideas = papers.map(p => new Set(p.ideas));
  for (const [doi, targets] of Object.entries(references)) {
    for (const target of targets) citers[index.get(target)]?.add(doi);
  }
  const candidates = [];
  for (let a = 0; a < papers.length; a++) {
    for (let b = a + 1; b < papers.length; b++) {
      if (direct) {
        const ab = refs[a].has(papers[b].doi), ba = refs[b].has(papers[a].doi);
        if (ab || ba) candidates.push({a:ab ? a : b, b:ab ? b : a, both:ab && ba, score:1});
        continue;
      }
      // Average cosine overlap across channels observed on both sides.
      const shared = overlap(refs[a], refs[b]);
      const citing = overlap(citers[a], citers[b]);
      if (shared || citing) {
        const r = Math.sqrt(refs[a].size * refs[b].size);
        const c = Math.sqrt(citers[a].size * citers[b].size);
        const score = ((r ? shared/r : 0) + (c ? citing/c : 0)) / (Number(!!r) + Number(!!c));
        candidates.push({a, b, shared, citing, score});
      } else if (includeIdeas && overlap(ideas[a], ideas[b])) {
        // An explicitly optional local link, never a measured citation.
        candidates.push({a, b, local:true, score:0.05});
      }
    }
  }
  // Preserve a maximum spanning forest, even when thinning dense clusters.
  const adjacent = papers.map(() => new Map()), edges = [];
  const parent = papers.map((_, i) => i);
  const root = i => parent[i] === i ? i : (parent[i] = root(parent[i]));
  const weights = papers.map(() => 0);
  // Prioritize measured links even if the shared fraction is very small.
  for (const edge of candidates.sort((x, y) => Number(!!x.local) - Number(!!y.local) || y.score - x.score)) {
    const {a, b, score} = edge, x = root(a), y = root(b);
    if (!direct && x === y && adjacent[a].size >= 5 && adjacent[b].size >= 5) continue;
    parent[x] = y;
    edges.push(edge);
    adjacent[a].set(b, edge);
    adjacent[b].set(a, edge);
    weights[a] += score;
    weights[b] += score;
  }
  // In sparse libraries, break ties in favor of a paper the user can explore.
  const hub = weights.reduce((best, w, i) => {
    if (w === weights[best]) return refs[i].size > refs[best].size ? i : best;
    return w > weights[best] ? i : best;
  }, 0);
  return {papers, edges, adjacent, hub};
}

// Routes are for the similarity view only. Never traverse a citation backwards
// and present the result as a chain of references.
export function route(adjacent, start, end) {
  const pending = new Set(adjacent.keys()), cost = adjacent.map(() => Infinity), via = [];
  cost[start] = 0;
  while (pending.size) {
    let best = Infinity, current;
    for (const i of pending) if (cost[i] < best) {
      current = i;
      best = cost[i];
    }
    if (current == null) break;
    if (current === end) {
      const path = [end];
      while (path[0] !== start) path.unshift(via[path[0]]);
      return path;
    }
    pending.delete(current);
    for (const [i, edge] of adjacent[current]) {
      const next = best + 1 / edge.score;
      if (next < cost[i]) {
        cost[i] = next;
        via[i] = current;
      }
    }
  }
  return [];
}

// Deterministic initial positions and a bounded relaxation, not a permanent
// animation loop. Keep the origin fixed and leave room for the labels.
export function layout({papers, edges, adjacent}, origin, width, height) {
  const size = papers.length;
  const spacing = clamp(Math.sqrt(width * height / size) * .78, 30, 175);
  const largest = Math.log1p(Math.max(1, ...papers.map(p => p.citations || 0)));
  const points = papers.map((p, i) => {
    const j = (i - origin + size) % size, angle = j * 2.4;
    const d = .4 * Math.sqrt(j / size);
    const radius = (8 + 13 * Math.log1p(p.citations || 0) / largest) * clamp(spacing / 100, .33, 1);
    return {x:width*(.5 + d*Math.cos(angle)), y:height*(.5 + d*Math.sin(angle)), radius};
  });
  // Keep unrelated library nodes out of the spokes when expanding references.
  if (size <= 24 && papers.some(p => p.external)) {
    const neighbors = adjacent[origin];
    const others = points.map((_,i) => i).filter(i => i !== origin && !neighbors.has(i));
    function ring(ids, fraction, offset) {
      ids.forEach((id, i) => {
        const angle = 2 * Math.PI * (i + offset) / ids.length - Math.PI / 2;
        points[id].x = width/2 + fraction * (width/2 - 54) * Math.cos(angle);
        points[id].y = height/2 + fraction * (height/2 - 48) * Math.sin(angle);
      });
    }
    ring([...neighbors.keys()], others.length ? .62 : 1, .5);
    ring(others, 1, 0);
    return points;
  }
  function push(a, b, spring) {
    const x = b.x - a.x, y = b.y - a.y;
    const dist = Math.max(.1, Math.hypot(x, y));
    const force = spring ? (spring - dist) * .13 : Math.min(30, 3 * (spacing / dist) ** 2);
    a.dx -= force*x/dist;
    a.dy -= force*y/dist;
    b.dx += force*x/dist;
    b.dy += force*y/dist;
  }
  for (let step = 0; step < 100; step++) {
    for (const p of points) {
      p.dx = (width/2 - p.x) * .032;
      p.dy = (height/2 - p.y) * .032;
    }
    for (let a = 0; a < size; a++) {
      for (let b = a + 1; b < size; b++) push(points[a], points[b], 0);
    }
    for (const {a, b, score} of edges) push(points[a], points[b], spacing * (.84 - .35 * score));
    points.forEach((p, i) => {
      if (i === origin) return;
      const speed = (1 - step / 100) * .85;
      p.x += clamp(p.dx,-24,24)*speed;
      p.y += clamp(p.dy,-24,24)*speed;
    });
  }
  // Fit after relaxation: clamping each iteration stacks isolated nodes at
  // identical corner coordinates on narrow screens.
  const fit = (key, mid, pad) => Math.min(1, (mid-pad)/Math.max(1,...points.map(p => Math.abs(p[key]-mid))));
  const sx = fit("x",width/2,size>24?20:54), sy = fit("y",height/2,size>24?20:48);
  for (const p of points) {
    p.x = width/2 + (p.x-width/2)*sx;
    p.y = height/2 + (p.y-height/2)*sy;
  }
  return points;
}

let direct = false, includeIdeas = true, explore = false, originDoi, selectedDoi;

export function mount(root, filtered, stored, ui) {
  const {t: baseT, language, esc, icon, link, citationCount, library} = ui;
  const t = (zh, en) => {
    if (!language || language === "zh" || language === "en") return baseT(zh, en);
    const localized = translateGraph(language, zh, en);
    return localized === en ? baseT(zh, en) : localized;
  };
  const papers = filtered.slice(0, LIMIT), refs = stored || {};
  const covered = papers.filter(p => refs[p.doi]?.length).length;
  const years = papers.map(p => Number(p.published.slice(0, 4)));
  const first = Math.min(...years), last = Math.max(...years);
  const colors = years.map(y => {
    const age = first === last ? 1 : (y - first)/(last - first);
    // Keep the year scale live when the palette changes without resetting the viewport.
    return `color-mix(in hsl,var(--purple),var(--green) ${age * 100}%)`;
  });
  const find = doi => papers.findIndex(p => p.doi === doi);
  const centerIndex = find(originDoi);
  if (centerIndex < 0) explore = false;
  const outside = doi => (refs[doi] || []).filter(id => !library.has(id));
  const extra = explore ? outside(originDoi) : [];
  const count = papers.length;
  for (const doi of extra.slice(0, EXTERNAL_LIMIT)) {
    papers.push({doi,title:doi,url:doiUrl(doi),external:true});
    colors.push("var(--neutral)");
  }
  const graph = network(papers, refs, direct, includeIdeas);
  const {edges, adjacent, hub} = graph;
  const origin = centerIndex < 0 ? hub : centerIndex;
  let current = find(selectedDoi) < 0 ? origin : find(selectedDoi);
  originDoi = papers[origin].doi;
  const $ = selector => root.querySelector(selector);
  const redraw = () => mount(root, filtered, stored, ui);
  const mode = (value, label) => `<button data-map-mode="${value}" aria-pressed="${value===direct}" class="${value===direct?"active":""}">${label}</button>`;
  const tool = (id, label, symbol) => `<button class="plain" data-map-tool="${id}" title="${label}" aria-label="${label}">${symbol}</button>`;
  root.className = "paperMap";
  root.innerHTML = `
    <div class="mapToolbar">
      <div class="switch" role="group" aria-label="${t("连线类型","Link type")}">
        ${mode(false,t("相似文献","Similar papers"))}${mode(true,t("直接引用","Direct citations"))}
      </div>
      ${direct ? `<span>${t("引用方 → 被引用方","Citing → cited")}</span>
        ${explore ? `<button class="mapCollapse">${t("收起库外参考","Hide external DOIs")} · ${papers.length-count}/${extra.length}</button>`:""}` :
        `<span class="mapKey">${t("共同参考或共同施引","Shared references or citers")}</span>
         <label class="mapKey dashed"><input type="checkbox" ${includeIdeas?"checked":""}>${t("同一灵感","Same idea")}</label>`}
      <span class="mapCoverage">${filtered.length>LIMIT?t(`仅展示前 ${LIMIT} 篇 · `,`First ${LIMIT} only · `):""}
        ${t(`${edges.length} 条连线`,`${edges.length} links`)} · ${t("含参考 DOI","With reference DOIs")} ${covered}/${count}</span>
    </div>
    <div class="mapBody">
      <div class="mapField">
        <svg class="mapSvg" aria-label="${t("文献关系图","Paper network")}" role="group"></svg>
        <div class="mapFooter">
          <span>${t("圆越大，被引越多","Size = citations")}</span>
          <span class="mapYears">${first}${first!==last?`<i></i>${last}`:""}</span>
          <div class="mapTools">
            ${tool("out",t("缩小","Zoom out"),"−")}${tool("in",t("放大","Zoom in"),"+")}
            ${tool("fit",t("适应窗口","Fit to view"),icon("target"))}
          </div>
        </div>
      </div>
      <aside class="mapPanel" aria-live="polite"></aside>
    </div>
    <div class="mapNote"><span>${!stored ? t("无法读取本地引用数据，请刷新页面。","Cannot read local references. Refresh the page.") :
      !covered ? t("点击「更新文献」获取 Crossref 参考 DOI。没有公开参考列表的文献可能没有连线。","Refresh papers to retrieve reference DOIs. Not all works have public references.") :
      t("引用来自 Crossref，施引限本库。缺少连线不代表没有引用。","Crossref references and in-library citing papers only. Some links may be missing.")}</span>
      ${link("https://github.com/poco-ai/Agentero","Agentero")}</div>`;
  root.querySelectorAll("[data-map-mode]").forEach(b => b.onclick = () => {
    direct = b.dataset.mapMode === "true";
    explore = false;
    redraw();
  });
  if (explore) $(".mapCollapse").onclick = () => {explore=false; redraw();};
  if (!direct) $("input").onchange = e => { includeIdeas = e.target.checked; redraw(); };

  const svg = $(".mapSvg"), panel = $(".mapPanel");
  const width = svg.clientWidth || 760, height = svg.clientHeight || 500;
  const points = layout(graph, origin, width, height);
  const shortLabel = (paper, i) => {
    if (paper.external) return t("库外 ","External ")+(i-count+1);
    const name = paper.authors?.split(/[,;]/)[0].trim().split(/\s+/).at(-1) || paper.title;
    return esc((name.length > 12 ? name.slice(0,11)+"…" : name)+" · "+years[i]);
  };
  svg.innerHTML = `<defs><marker id="mapArrow" viewBox="0 0 8 8" refX="8" refY="4" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
    <path d="M0 0 8 4 0 8Z" fill="var(--cyan)"/></marker></defs>
    <g class="mapViewport">
      ${edges.map(e => `<line class="mapEdge${e.local?" local":""}" ${direct?'marker-end="url(#mapArrow)"':""} ${e.both?'marker-start="url(#mapArrow)"':""}/>`).join("")}
      ${papers.map((p,i) => {
        const r = points[i].radius;
        return `<g class="mapNode${i===origin?" origin":""}${p.external?" external":""}" data-map-node="${i}" style="--bubble:${colors[i]}" tabindex="0" role="button" aria-label="${esc(p.title)}">
          <title>${esc(p.title)}${p.external?"":` · ${years[i]} · ${citationCount(p.citations)}`}</title>
          <circle r="${Math.max(17,r+7)}" fill="transparent"/>
          <circle class="mapHalo" r="${r+5}"/><circle class="mapBubble" r="${r}"/>
          <text y="${r+20}">${shortLabel(p,i)}</text></g>`;
      }).join("")}
    </g>`;
  const nodes = [...svg.querySelectorAll(".mapNode")], lines = [...svg.querySelectorAll(".mapEdge")];
  function reason(edge) {
    if (direct) return edge.both ? t("相互引用","Mutual citations") :
      edge.a===current ? t("所选文献引用了","Cited by selection") : t("引用了所选文献","Cites selection");
    if (edge.local) return t("同一灵感 · 非引用证据","Same idea · not citation evidence");
    return [edge.shared && t(`共同参考 ${edge.shared} 篇`,`${edge.shared} shared references`),
      edge.citing && t(`共同施引 ${edge.citing} 篇`,`${edge.citing} shared citers`)].filter(Boolean).join(" · ");
  }
  function select(i) {
    current = i;
    const p = papers[i], center = i===origin;
    selectedDoi = p.doi;
    const path = direct ? [] : route(adjacent,origin,i);
    const highlight = new Set(path.slice(1).map((next,k) => adjacent[path[k]].get(next)));
    nodes.forEach((node,k) => node.setAttribute("aria-pressed",String(k===i)));
    edges.forEach((e,k) => {
      lines[k].classList.toggle("near",e.a===i || e.b===i);
      lines[k].classList.toggle("path",highlight.has(e));
    });
    const neighbors = [...adjacent[i]];
    const targets = refs[p.doi] || [];
    panel.innerHTML = `
      <div class="mapHeading">${icon(center?"target":"book",15)}${p.external?t("库外参考文献","External reference"):center?t("中心文献","Center paper"):t("选中文献","Selected paper")}
        ${path.length>1?`<span>${t(`距中心 ${path.length-1} 步`,`${path.length-1} hops`)}</span>`:""}</div>
      <h3>${esc(p.title)}</h3>
      ${p.external ? link(p.url,t("通过 DOI 打开","Open via DOI")) : `<p class="mapByline">${esc([p.authors,p.venue].filter(Boolean).join(" · "))}</p>
      <p class="mapFacts">${esc(p.published)} · ${citationCount(p.citations)} ${link(p.url,"DOI")}</p>
      <div class="mapActions"><button data-paper="${esc(p.doi)}">${icon("book",14)}${t("文献详情","Paper details")}</button>
        ${center?"":`<button data-center>${icon("target",14)}${t("设为中心","Recenter")}</button>`}
        ${(!explore || !center) && outside(p.doi).length?`<button data-explore>${icon("graph",14)}${t("探索库外","Explore references")}</button>`:""}</div>`}
      <h4>${direct?t("引用关系","Citation links"):t("相连文献","Connected papers")} · ${neighbors.length}</h4>
      ${neighbors.map(([k,edge]) => `<button class="plain mapNeighbor" data-pick="${k}">
        <i style="--bubble:${colors[k]}"></i><span><b>${esc(papers[k].title)}</b><small>${reason(edge)}</small></span>${icon("right",14)}</button>`).join("") ||
        `<p>${papers.length===1?t("当前只有一篇文献，可放宽筛选条件。","Only one paper in view. Try removing filters."):
          direct?t("在当前范围内未找到直接引用。","No direct citations in this selection."):t("当前范围内未找到相连文献。","No connected papers in this selection.")}</p>`}
      ${targets.length?`<details><summary>${t("参考文献 DOI","Reference DOIs")} · ${targets.length}</summary></details>`:""}`;
    if ($("[data-center]")) $("[data-center]").onclick = () => {originDoi=p.doi; explore=false; redraw();};
    if ($("[data-explore]")) $("[data-explore]").onclick = () => {
      originDoi=p.doi;
      direct=explore=true;
      redraw();
    };
    const details = $("details");
    if (details) details.ontoggle = () => {
      if (!details.open || details.querySelector("a")) return;
      details.insertAdjacentHTML("beforeend",targets.map(doi => link(doiUrl(doi),doi)).join(""));
    };
    panel.scrollTop = 0;
  }
  const focus = mapControls(root, points, edges, select, redraw);
  panel.onclick = e => {
    const button = e.target.closest("[data-pick]");
    if (button) focus(Number(button.dataset.pick));
  };
  select(current);
}

// Both graph views share the same keyboard, drag, zoom and pan behavior.
function mapControls(root, points, edges, select, redraw) {
  const $ = selector => root.querySelector(selector);
  const svg = $(".mapSvg"), width = svg.clientWidth, height = svg.clientHeight;
  const viewport = $(".mapViewport");
  const nodes = [...svg.querySelectorAll(".mapNode")], lines = [...svg.querySelectorAll(".mapEdge")];
  const labelLimit = clamp(width * height / 12000, 10, root.classList.contains("projectMap") ? 42 : 24);
  let scale = 1, x = 0, y = 0;
  function transform() {
    viewport.setAttribute("transform", `translate(${x} ${y}) scale(${scale})`);
    svg.classList.toggle("dense", points.length > labelLimit * scale * scale);
  }
  function position() {
    points.forEach((p,i) => nodes[i].setAttribute("transform", `translate(${p.x} ${p.y})`));
    edges.forEach(({a,b,offset=0},i) => {
      const left = points[a], right = points[b];
      const dx = right.x-left.x, dy = right.y-left.y, distance = Math.hypot(dx,dy) || 1;
      const start = Math.min(.5,(left.radius+6)/distance), end = Math.min(.5,(right.radius+6)/distance);
      const line = lines[i];
      const ox = -dy*offset/distance, oy = dx*offset/distance;
      line.setAttribute("x1",left.x+dx*start+ox);
      line.setAttribute("y1",left.y+dy*start+oy);
      line.setAttribute("x2",right.x-dx*end+ox);
      line.setAttribute("y2",right.y-dy*end+oy);
    });
  }
  svg.onkeydown = e => {
    if (e.target.dataset.mapNode != null && (e.key==="Enter" || e.key===" ")) {
      e.preventDefault();
      select(Number(e.target.dataset.mapNode));
    }
  };
  function zoom(factor, px = width/2, py = height/2) {
    const next = clamp(scale*factor,.45,4);
    x = px - (px-x)*next/scale;
    y = py - (py-y)*next/scale;
    scale = next;
    transform();
  }
  $("[data-map-tool=in]").onclick = () => zoom(1.25);
  $("[data-map-tool=out]").onclick = () => zoom(.8);
  $("[data-map-tool=fit]").onclick = redraw;
  svg.addEventListener("wheel", e => {
    e.preventDefault();
    const box = svg.getBoundingClientRect();
    zoom(e.deltaY<0?1.12:1/1.12,e.clientX-box.left,e.clientY-box.top);
  }, {passive:false});
  let drag;
  svg.onpointerdown = e => {
    if (e.button!==0 || drag) return;
    const i = Number(e.target.closest("[data-map-node]")?.dataset.mapNode);
    drag = {id:e.pointerId,i,px:e.clientX,py:e.clientY,x,y,point:{...points[i]}};
    svg.setPointerCapture(e.pointerId);
  };
  svg.onpointermove = e => {
    if (drag?.id!==e.pointerId) return;
    const dx = e.clientX-drag.px, dy = e.clientY-drag.py;
    if (!drag.moved && Math.hypot(dx,dy)<4) return;
    drag.moved = true;
    const p = points[drag.i];
    if (p) {
      p.x = drag.point.x+dx/scale;
      p.y = drag.point.y+dy/scale;
      position();
    } else {
      x = drag.x+dx;
      y = drag.y+dy;
      transform();
    }
  };
  svg.onpointerup = e => {
    if (drag?.id===e.pointerId && !drag.moved && points[drag.i]) select(drag.i);
    if (drag?.id===e.pointerId) drag=null;
  };
  svg.onlostpointercapture = () => {drag=null;};
  position();
  transform();
  return i => {
    select(i);
    x = width/2 - points[i].x*scale;
    y = height/2 - points[i].y*scale;
    transform();
  };
}

const projectColors = {
  project:"var(--project-mark)", fork:"var(--blue)", reference:"var(--purple)",
  dependency:"var(--green)", idea:"var(--neutral)"
};
let projectMode = "all", referenceDirection = "both", projectIncludeIdeas = true;
let analyzedId, projectOriginId, projectSelectedId;

// GitHub returns a star-shaped sample for a single repository. Local overlap
// stays separate from directed evidence and never enters the GitHub request.
export function projectGraph(projects, focus, data={}, mode="all", includeIdeas=true, direction="both") {
  const id = focus.full_name.toLowerCase();
  const tracked = new Map(projects.map(p => [p.full_name.toLowerCase(), p]));
  const records = new Map((data.nodes || []).map(p => [p.id, p]));
  const groups = {fork:[], reference:[], dependency:[], idea:[]};
  const seen = new Set(), linked = new Set();
  for (const edge of data.edges || []) {
    const {source, target, kind} = edge;
    if (!["fork","reference","dependency"].includes(kind) || source===target ||
        (source!==id && target!==id) || !records.has(source) || !records.has(target)) continue;
    const key = [source,target,kind].join("|");
    if (seen.has(key)) continue;
    seen.add(key);
    linked.add(source===id ? target : source);
    groups[kind].push(edge);
  }
  const ideas = new Set(focus.ideas);
  for (const [other, project] of tracked) {
    if (other!==id && !linked.has(other) && project.ideas?.some(i=>ideas.has(i))) {
      groups.idea.push({source:id, target:other, kind:"idea"});
      if (groups.idea.length===EXTERNAL_LIMIT) break;
    }
  }
  const nodes = [], index = new Map(), edges = [], byNeighbor = new Map();
  function add(key,kind) {
    if (!index.has(key)) {
      const saved = tracked.get(key), remote = records.get(key);
      const item = {...saved, ...remote, id:key, kind, tracked:saved?.full_name};
      item.stars = remote?.stars ?? saved?.stars;
      index.set(key,nodes.length);
      nodes.push(item);
    }
    return index.get(key);
  }
  add(id,"project");
  for (const [kind, items] of Object.entries(groups)) {
    if ((mode!=="all" && mode!==kind) || (kind==="idea" && !includeIdeas)) continue;
    for (const edge of items) {
      if (mode==="reference" && direction!=="both" && (edge.source===id?"out":"in")!==direction) continue;
      const line = {...edge, a:add(edge.source,kind), b:add(edge.target,kind)};
      edges.push(line);
      const neighbor = line.a || line.b; // The analyzed repository always has index 0.
      if (!byNeighbor.has(neighbor)) byNeighbor.set(neighbor, []);
      byNeighbor.get(neighbor).push(line);
    }
  }
  // A README link and a dependency (or a reciprocal mention) can coexist.
  for (const lines of byNeighbor.values()) {
    if (lines.length<2) continue;
    lines.forEach((line,i)=>{line.offset=(i-(lines.length-1)/2)*(line.a===0?5:-5);});
  }
  return {nodes, edges, groups, index};
}

export function projectStats({nodes,groups}, data, today) {
  const key=nodes[0].id, now=Date.parse(today);
  const records=new Map((data.nodes||[]).map(n=>[n.id,n]));
  const failed=new Set((data.errors||[]).map(e=>e.source));
  const ages=groups.fork.filter(e=>e.source===key)
    .map(e=>(now-Date.parse(records.get(e.target)?.pushed_at?.slice(0,10)))/86400000)
    .filter(age=>age>=0 && Number.isFinite(age));
  const incoming=groups.reference.filter(e=>e.target===key).length;
  const outgoing=groups.reference.length-incoming;
  // A failed lookup is not evidence that no repository mentions this project.
  return {
    sampled:ages.length, active:ages.filter(age=>age<30).length,
    incoming:incoming || (data.nodes && !failed.has("mentions") && !failed.has("code") ? 0 : null),
    outgoing:outgoing || (nodes[0].readme_repos===0 ? 0 : null),
    forks:groups.fork.length || (data.nodes && !failed.has("forks") ? 0 : null),
    dependencies:groups.dependency.length || (nodes[0].dependency_repos===0 ? 0 : null)
  };
}

export function projectLayout({nodes,edges}, origin, width, height) {
  const largest = Math.log1p(Math.max(1,...nodes.map(p=>p.stars||0)));
  const count = nodes.length-1;
  // Alternate the radius on dense maps to leave room for the repository names.
  // Re-centering a leaf instead uses the same force layout as the paper map.
  const positions = origin ? layout({
    papers:nodes.map(p=>({citations:p.stars})),edges:edges.map(e=>({...e,score:.35}))
  },origin,width,height) : null;
  return nodes.map((p,i)=>{
    const angle = 2*Math.PI*(i-1)/Math.max(1,count) - (count%2 ? Math.PI/2 : 0);
    const d = !i ? 0 : count>14 && i%2===0 ? .6 : count<=5 ? .75 : .95;
    const size = p.stars==null ? 7 : 8+12*Math.log1p(p.stars)/largest;
    return {
      x:positions?.[i].x ?? width/2 + (width/2-56)*d*Math.cos(angle),
      y:positions?.[i].y ?? height/2 + (height/2-45)*d*Math.sin(angle),
      radius:size*(i===0?1:clamp(Math.sqrt(width*height/nodes.length)/110,.5,1))
    };
  });
}

export function mountProjects(root, projects, focus, data, ui) {
  const {t: baseT, language, esc, icon, link, stars, feedback, change, today} = ui;
  const t = (zh, en) => {
    if (!language || language === "zh" || language === "en") return baseT(zh, en);
    const localized = translateGraph(language, zh, en);
    return localized === en ? baseT(zh, en) : localized;
  };
  const key = focus.full_name.toLowerCase();
  if (analyzedId!==key) {
    analyzedId=projectOriginId=projectSelectedId=key;
    projectMode="all";
    referenceDirection="both";
  }
  const graph = projectGraph(projects,focus,data,projectMode,projectIncludeIdeas,referenceDirection);
  const {nodes, edges, groups, index} = graph;
  const stats=projectStats(graph,data,today);
  const origin = index.get(projectOriginId) ?? 0, current = index.get(projectSelectedId) ?? 0;
  const redraw = ()=>mountProjects(root,projects,focus,data,ui);
  const $ = selector=>root.querySelector(selector);
  const names = {all:t("项目全景","Overview"),fork:"Fork",reference:t("引用仓库","References"),
    dependency:t("依赖","Dependencies"),idea:t("同一灵感","Same idea")};
  const sources = {forks:"Fork",readme:"README",code:t("代码搜索","Code search"),
    mentions:t("提及搜索","README search"),dependencies:"SBOM"};
  const missing = (data.errors||[]).map(e=>sources[e.source]+" · "+feedback(e.error));
  const count=n=>n==null?"—":Number(n).toLocaleString();
  const sample=n=>data.loading&&!data.nodes?"…":count(n);
  const sizes={fork:stats.forks, dependency:stats.dependencies,
    reference:groups.reference.length || (stats.incoming===0 && stats.outgoing===0 ? 0 : null)};
  const mode = kind=>`<button data-project-mode="${kind}" aria-pressed="${kind===projectMode}" class="${kind===projectMode?"active":""}">${names[kind]}${kind==="all"?"":` <span style="color:${projectColors[kind]}">${sample(sizes[kind])}</span>`}</button>`;
  const loading = t("正在读取 GitHub…","Reading GitHub…");
  const description = {
    all:t("箭头表示 Fork、引用或依赖方向，虚线仅表示同一灵感。","Arrows show forks, references or dependencies. Dashes mean a shared idea only."),
    fork:t("上游仓库 → Fork。按 Star 从高到低抽样。","Upstream → fork. Sampled by descending stars."),
    reference:t("提及方 → 被提及方。搜索命中不代表依赖。","Mentioning → mentioned. Search matches do not prove a dependency.")+
      (data.code_search===false?t(" 未配置 GitHub 凭据，仅检索 README。"," No GitHub credentials: README search only."):""),
    dependency:t("项目 → 直接依赖。只画 GitHub SBOM 中能定位到仓库的直接依赖。","Project → direct dependency. Only direct GitHub SBOM entries with identifiable repositories are plotted.")
  };
  root.className="paperMap projectMap";
  root.innerHTML=`
    <div class="mapToolbar">
      <select class="projectPicker" aria-label="${t("分析仓库","Analyze repository")}">${projects.map(p=>`<option ${p===focus?"selected":""}>${esc(p.full_name)}</option>`).join("")}</select>
      <div class="switch projectModes" role="group" aria-label="${t("仓库关系","Repository relationships")}">${["all","fork","reference","dependency"].map(mode).join("")}</div>
      ${projectMode==="reference"?`<select class="referenceDirection" aria-label="${t("引用方向","Reference direction")}">
        <option value="both">${t("全部方向","Both directions")}</option>
        <option value="in" ${referenceDirection==="in"?"selected":""}>${t("提及本项目","Mentions this project")} · ${sample(stats.incoming)}</option>
        <option value="out" ${referenceDirection==="out"?"selected":""}>${t("本项目提及","Mentioned by this project")} · ${sample(stats.outgoing)}</option>
      </select>`:""}
      ${projectMode==="all"?`<label class="mapKey dashed projectKey"><input type="checkbox" ${projectIncludeIdeas?"checked":""}>${names.idea}</label>`:""}
      <button data-network-refresh ${data.loading?"disabled":""}>${icon("sync",14)}${data.loading?loading:t("更新关系","Refresh graph")}</button>
    </div>
    <div class="mapBody">
      <div class="mapField">
        <svg class="mapSvg" aria-label="${t("开源项目关系图","Repository network")}" role="group"></svg>
        <div class="mapFooter">
          <span>${t("圆越大，Star 越多","Size = stars")}</span>
          <span class="projectLegend">${["fork","reference","dependency"].map(k=>`<i style="background:${projectColors[k]}"></i>${names[k]}`).join("")}</span>
          <div class="mapTools">
            <button class="plain" data-map-tool="out" aria-label="${t("缩小","Zoom out")}">−</button>
            <button class="plain" data-map-tool="in" aria-label="${t("放大","Zoom in")}">+</button>
            <button class="plain" data-map-tool="fit" aria-label="${t("适应窗口","Fit to view")}">${icon("target")}</button>
          </div>
        </div>
      </div>
      <aside class="mapPanel" aria-live="polite"></aside>
    </div>
    <div class="mapNote"><span>${description[projectMode]} ${t("每组最多展示 12 条样本，引用按方向分组。空心点表示 Star 未知。","Up to 12 per sample, separately for each reference direction. Hollow = unknown stars.")}</span>
      ${data.fetched_at?`<time>${esc(data.fetched_at.slice(0,16).replace("T"," "))} UTC</time>`:""}</div>
    ${data.stale?`<p class="networkWarning" role="alert">${t(data.nodes?"更新失败，正在显示缓存：":"仅显示本地信息：",data.nodes?"Refresh failed, showing cached data: ":"Local data only: ")}${esc(feedback(data.stale))}</p>`:""}
    ${missing.length?`<details class="networkWarning"><summary>${t("部分来源不可用","Some sources unavailable")} · ${missing.length}</summary>${missing.map(msg=>`<p>${esc(msg)}</p>`).join("")}</details>`:""}`;
  $(".projectPicker").onchange=e=>change(e.target.value);
  $("[data-network-refresh]").onclick=()=>change(focus.full_name,true);
  root.querySelectorAll("[data-project-mode]").forEach(b=>b.onclick=()=>{
    projectMode=b.dataset.projectMode;
    referenceDirection="both";
    projectSelectedId=projectOriginId=key;
    redraw();
  });
  if ($(".referenceDirection")) $(".referenceDirection").onchange=e=>{
    referenceDirection=e.target.value;
    projectSelectedId=projectOriginId=key;
    redraw();
  };
  if ($(".projectKey input")) $(".projectKey input").onchange=e=>{projectIncludeIdeas=e.target.checked;redraw();};
  const svg=$(".mapSvg"), panel=$(".mapPanel");
  const points=projectLayout(graph,origin,svg.clientWidth||760,svg.clientHeight||500);
  const short = p=>{
    const [owner,repo]=p.full_name.split("/");
    const label=p.kind==="fork"?owner:repo;
    return esc(label.length>16?label.slice(0,15)+"…":label);
  };
  svg.innerHTML=`<defs>${["fork","reference","dependency"].map(kind=>`<marker id="arrow-${kind}" viewBox="0 0 8 8" refX="8" refY="4" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0 8 4 0 8Z" fill="${projectColors[kind]}"/></marker>`).join("")}</defs>
    <g class="mapViewport">
      ${edges.map(e=>`<line class="mapEdge projectEdge project-${e.kind}" style="--edge:${projectColors[e.kind]}" ${e.kind==="idea"?"":`marker-end="url(#arrow-${e.kind})"`}/>`).join("")}
      ${nodes.map((p,i)=>{
        const r=points[i].radius;
        return `<g class="mapNode projectNode${i===origin?" origin":""}${p.stars==null?" unknown":""}" data-map-node="${i}" data-project-node="${i}" style="--bubble:${projectColors[p.kind]}" tabindex="0" role="button" aria-label="${esc(p.full_name)}">
          <title>${esc(p.full_name)}${p.stars==null?"":" · ★ "+stars(p.stars)}</title>
          <circle r="${Math.max(15,r+6)}" fill="transparent"/><circle class="mapHalo" r="${r+5}"/>
          <circle class="mapBubble" r="${r}"/><text y="${r+18}">${short(p)}</text></g>`;
      }).join("")}
    </g>`;
  const bubbles=[...svg.querySelectorAll(".mapNode")], lines=[...svg.querySelectorAll(".mapEdge")];
  function summary(p) {
    if (data.loading&&!data.nodes) return loading;
    if (!data.nodes) return "";
    const {sampled,active,incoming}=stats;
    const notes=[];
    if (sampled && ["all","fork"].includes(projectMode)) notes.push(t(
      `抽样的 ${sampled} 个 Fork 中，${active} 个近 30 天有推送。`,
      `${active} of ${sampled} sampled forks had pushes in the last 30 days.`));
    if (projectMode==="all" || (projectMode==="reference" && referenceDirection!=="out")) {
      if (incoming) notes.push(t(`检索到 ${incoming} 个仓库提及本项目。`,
        `Found mentions in ${incoming} ${incoming===1?"repository":"repositories"}.`));
      else if (incoming===0 && projectMode==="reference") notes.push(t(
        "本次检索未发现提及本项目的仓库。","No incoming mentions found in this search."));
    }
    if (projectMode==="all" || (projectMode==="reference" && referenceDirection!=="in")) {
      if (p.readme_repos) notes.push(t(`README 链接到 ${p.readme_repos} 个仓库。`,
        `README links to ${p.readme_repos} ${p.readme_repos===1?"repository":"repositories"}.`));
    }
    if (p.direct_packages!=null && ["all","dependency"].includes(projectMode)) notes.push(t(
      `SBOM 列出 ${p.direct_packages} 个直接依赖项，可定位到 ${p.dependency_repos} 个仓库。`,
      `${p.direct_packages} direct SBOM packages map to ${p.dependency_repos} identifiable repositories.`));
    return notes.join(" ");
  }
  function reason(edge,i) {
    const outbound=edge.a===i;
    if(edge.kind==="idea") return t("同一灵感 · 非 GitHub 证据","Shared idea · not GitHub evidence");
    if(edge.kind==="fork") {
      if (!outbound) return t("上游仓库","Forked from");
      const pushed=nodes[edge.b].pushed_at;
      return t("从此项目 Fork","Fork of this project")+(pushed?t(" · 推送于 "," · Pushed ")+pushed.slice(0,10):"");
    }
    if(edge.kind==="dependency") return (outbound?t("直接依赖","Depends on"):t("依赖此仓库","Depends on this repository"))+" · "+edge.text;
    const via=edge.via==="link"?t("README 链接","README link"):edge.via==="mentions"?t("README 搜索命中","README match"):edge.text;
    return (outbound?t("提及了","Mentions"):t("提及此仓库","Mentions this repository"))+" · "+via;
  }
  function select(i) {
    const node=nodes[i];
    projectSelectedId=node.id;
    bubbles.forEach((el,j)=>el.setAttribute("aria-pressed",String(i===j)));
    edges.forEach((e,j)=>lines[j].classList.toggle("near",e.a===i||e.b===i));
    const neighbors=edges.filter(e=>e.a===i||e.b===i);
    const info=[node.language,node.license,node.archived?t("已归档","Archived"):"",
      node.pushed_at?t("推送于 ","Pushed ")+node.pushed_at.slice(0,10):""].filter(Boolean);
    const facts=[["Stars",node.stars],["Forks",node.forks],[t("未关议题及 PR","Open issues + PRs"),node.open_issues],[t("订阅者","Subscribers"),node.watchers]];
    const note=i===0?summary(node):"";
    panel.innerHTML=`
      <div class="mapHeading">${icon(i===origin?"target":"branch",15)}${node.tracked?t("跟踪项目","Tracked project"):t("关联仓库","Related repository")} ${link(node.url,"GitHub")}</div>
      <h3>${esc(node.full_name)}</h3>
      ${info.length?`<p>${esc(info.join(" · "))}</p>`:""}
      ${node.description?`<p class="mapByline">${esc(node.description)}</p>`:""}
      ${facts.some(([,n])=>n!=null)?`<dl class="repoFacts">${facts.map(([label,n])=>`<div><dt>${label}</dt><dd>${count(n)}</dd></div>`).join("")}</dl>`:""}
      ${note?`<p class="repoSummary">${esc(note)}</p>`:""}
      <div class="mapActions">
        ${node.tracked?`<button data-project-detail data-name="${esc(node.tracked)}">${icon("box",14)}${t("项目详情","Project details")}</button>`:""}
        ${i!==origin?`<button data-project-center>${icon("target",14)}${t("设为中心","Recenter")}</button>`:""}
        ${i&&node.tracked?`<button data-analyze-repo>${t("分析此项目","Analyze this project")}</button>`:""}
      </div>
      <h4>${t("可见关系","Visible links")} · ${neighbors.length}</h4>
      ${neighbors.map(edge=>{
        const j=edge.a===i?edge.b:edge.a, other=nodes[j];
        return `<div class="repoNeighbor"><button class="plain mapNeighbor" data-project-pick="${j}">
          <i style="--bubble:${projectColors[edge.kind]}"></i><span><b>${esc(other.full_name)}</b><small>${esc(reason(edge,i))}${other.stars!=null?" · ★ "+stars(other.stars):""}</small></span>${icon("right",14)}</button>
          ${edge.url?link(edge.url,edge.via==="sbom"?"SBOM":t("证据","Source")):""}</div>`;
      }).join("")||`<p>${data.loading?loading:t("未找到可显示的关系，可切换类型或更新关系。","No links to show. Switch types or refresh the graph.")}</p>`}`;
    if ($("[data-project-center]")) $("[data-project-center]").onclick=()=>{projectOriginId=node.id;redraw();};
    if ($("[data-analyze-repo]")) $("[data-analyze-repo]").onclick=()=>change(node.tracked);
    panel.scrollTop=0;
  }
  const focusNode=mapControls(root,points,edges,select,redraw);
  panel.onclick=e=>{
    const button=e.target.closest("[data-project-pick]");
    if(button) focusNode(Number(button.dataset.projectPick));
  };
  select(current);
}
