// Run with node --test tests/agentero.test.mjs. Optional: THEME_CHROME_CHANNEL=chrome.
import assert from "node:assert/strict";
import {createRequire} from "node:module";
import {fileURLToPath} from "node:url";
import test from "node:test";
import {layout, network, projectGraph, projectLayout, projectStats, route} from "../idea_collector/static/agentero.mjs";
import {translate as translateGraph} from "../idea_collector/static/graph-locales.mjs";

const papers = ["a","b","c","d"].map(doi => ({doi, ideas:[], citations:5}));

test("similarity counts shared references and hidden in-library citing papers", () => {
  const graph = network(papers, {a:["outside","outside","x"], b:["outside","y"], hidden:["a","b"]});
  assert.equal(graph.edges.length, 1);
  assert.deepEqual(graph.edges[0], {a:0,b:1,shared:1,citing:1,score:.75});
  assert.equal(network(papers, {a:["b"]}).edges.length, 0);
  assert.equal(network(papers, {a:["x"],b:["x"]}).edges[0].score, 1);
});

test("direct arrows use DOI direction, never citation counts or shared ideas", () => {
  const group = papers.map(p => ({...p, ideas:[2]}));
  assert.equal(network(group, {}).edges.every(e => e.local), true);
  assert.equal(network(group, {}, false, false).edges.length, 0);
  const direct = network(group, {b:["a","c"], c:["b"]}, true);
  assert.deepEqual(direct.edges, [
    {a:1,b:0,both:false,score:1},
    {a:1,b:2,both:true,score:1}
  ]);
});

test("weighted paths can cross a bridge and preserve isolated nodes", () => {
  const graph = network(papers, {a:["x"], b:["x","y"], c:["y"]});
  assert.equal(graph.hub, 1);
  assert.deepEqual(route(graph.adjacent, 0, 2), [0,1,2]);
  assert.deepEqual(route(graph.adjacent, 2, 3), []);
  assert.deepEqual(route(graph.adjacent, 1, 1), [1]);
});

test("sparse maps open on a paper with references and keep unrelated papers outside its arrows", () => {
  const refs = {b:["x","y","z"]};
  const {hub} = network(papers, refs);
  assert.equal(hub, 1);
  const expanded = papers.concat(refs.b.map(doi => ({doi,external:true})));
  const points = layout(network(expanded, refs, true), hub, 500, 500);
  const distance = p => Math.hypot(p.x - points[hub].x, p.y - points[hub].y);
  const unrelated = [0,2,3].map(i => distance(points[i]));
  assert.ok(Math.min(...unrelated) > Math.max(...points.slice(papers.length).map(distance)));
});

test("a narrow map fits isolated nodes without stacking them at the edges", () => {
  const many = Array.from({length:120}, (_, i) => ({doi:`id${i}`,citations:i}));
  const graph = network(many, {});
  const points = layout(graph, graph.hub, 320, 300);
  assert.equal(new Set(points.map(p => `${p.x},${p.y}`)).size, many.length);
  assert.ok(points.every(p => p.x>0 && p.x<320 && p.y>0 && p.y<300));
  assert.ok(points[0].radius < points.at(-1).radius);
});

const project = (full_name, fields={}) => ({id:full_name.toLowerCase(), full_name, ...fields});
const focus = project("Example/Tool", {ideas:[1], stars:42});
const tracked = [focus, project("Other/Doc", {ideas:[1],stars:7}), project("Local/Kit", {ideas:[1]})];
const edge = (source,target,kind) => ({source,target,kind});
const snapshot = {
  nodes:[project("example/tool",{stars:50,readme_repos:1}), project("other/doc"),
    project("up/tool"), project("new/tool",{pushed_at:"2026-12-31T01:00:00Z"})],
  edges:[
    edge("up/tool",focus.id,"fork"), edge(focus.id,"new/tool","fork"),
    edge(focus.id,"other/doc","reference"), edge("other/doc",focus.id,"reference"),
    edge("other/doc",focus.id,"reference"), edge(focus.id,"other/doc","dependency"),
    edge(focus.id,focus.id,"fork"), edge("new/tool","other/doc","reference"),
    edge("not/resolved",focus.id,"reference"), edge("up/tool",focus.id,"idea")
  ]
};

test("project edges retain direction and distinct evidence, never duplicate local context", () => {
  const {nodes,edges,index}=projectGraph(tracked,focus,snapshot);
  assert.equal(nodes.length,5);
  assert.equal(nodes[0].stars,50);
  assert.equal(nodes[index.get("other/doc")].stars,7);
  assert.equal(nodes[index.get("other/doc")].tracked,"Other/Doc");
  assert.deepEqual(edges.map(e=>[nodes[e.a].id,nodes[e.b].id,e.kind]), [
    ["up/tool",focus.id,"fork"], [focus.id,"new/tool","fork"],
    [focus.id,"other/doc","reference"], ["other/doc",focus.id,"reference"],
    [focus.id,"other/doc","dependency"], [focus.id,"local/kit","idea"]
  ]);
  const offsets=edges.slice(2,5).map(e=>e.a===0?e.offset:-e.offset);
  assert.equal(new Set(offsets).size,3);
  assert.equal(projectGraph(tracked,focus,snapshot,"all",false).nodes.length,4);
});

test("reference filters and dependency view do not change underlying counts", () => {
  for (const [mode,direction,source] of [
    ["reference","in","other/doc"], ["reference","out",focus.id], ["dependency","both",focus.id]
  ]) {
    const {nodes,edges,groups}=projectGraph(tracked,focus,snapshot,mode,true,direction);
    assert.equal(nodes.length,2);
    assert.equal(edges.length,1);
    assert.equal(edges[0].source,source);
    assert.equal(edges[0].kind,mode);
    assert.equal(groups.reference.length,2);
    assert.equal(groups.fork.length,2);
  }
});

test("the project panel follows the visible reference direction and selected repository", async t => {
  let browser;
  try {
    const {chromium} = createRequire(import.meta.url)("playwright");
    browser = await chromium.launch({channel:process.env.THEME_CHROME_CHANNEL});
  } catch (error) {
    if (error.code==="MODULE_NOT_FOUND" || error.message.includes("Executable doesn't exist"))
      return t.skip("Requires optional Playwright and Chromium");
    throw error;
  }
  t.after(()=>browser.close());
  const page=await browser.newPage({offline:true});
  page.setDefaultTimeout(4000);
  await page.route("**/*", route=>{
    const name = new URL(route.request().url()).pathname;
    if (name==="/") return route.fulfill({contentType:"text/html",body:"<main></main>"});
    if (!["/agentero.mjs","/graph-locales.mjs"].includes(name)) return route.abort();
    const path=fileURLToPath(new URL("../idea_collector/static"+name,import.meta.url));
    return route.fulfill({path,contentType:"text/javascript"});
  });
  await page.goto("http://localhost/");
  await page.evaluate(async ({tracked,snapshot})=>{
    const {mountProjects}=await import("/agentero.mjs");
    for (const edge of snapshot.edges) {
      if (edge.kind==="reference") edge.via=edge.source===tracked[0].id?"link":"mentions";
    }
    mountProjects(document.querySelector("main"),tracked,tracked[0],snapshot,{
      t:(_,en)=>en,esc:String,icon:()=>"",link:()=>"",stars:String,today:"2026-12-31"
    });
  },{tracked,snapshot});
  const panel=page.locator(".mapPanel");
  await page.click('[data-project-mode="reference"]');
  assert.equal(await page.locator(".mapEdge").count(),2);
  assert.equal(await panel.locator(".repoSummary").innerText(),
    "Found mentions in 1 repository. README links to 1 repository.");
  for (const [direction,note] of [["in","Found mentions in 1 repository."],["out","README links to 1 repository."]]) {
    await page.selectOption(".referenceDirection",direction);
    assert.equal(await page.locator(".mapNode").count(),2);
    assert.equal(await page.locator(".mapEdge").count(),1);
    assert.equal(await panel.locator("h3").innerText(),"example/tool");
    assert.equal(await panel.locator(".repoSummary").innerText(),note);
    await panel.locator("[data-project-pick]").click();
    await panel.locator("[data-project-center]").click();
    assert.equal(await page.locator(".mapNode.origin").getAttribute("aria-label"),"other/doc");
    assert.equal(await panel.locator("h3").innerText(),"other/doc");
    assert.equal(await panel.locator(".repoNeighbor").count(),1);
    assert.equal(await panel.locator(".repoNeighbor small").innerText(),direction==="in"
      ? "Mentions · README match · ★ 50" : "Mentions this repository · README link · ★ 50");
  }
});

test("no GitHub data keeps the tracked repository and optional local links only", () => {
  const graph=projectGraph(tracked,focus);
  assert.equal(graph.nodes[0].full_name,"Example/Tool");
  assert.equal(graph.edges.length,2);
  assert.ok(graph.edges.every(e=>e.kind==="idea"));
  assert.equal(projectGraph(tracked,focus,{},"fork").nodes.length,1);
  const stats=projectStats(graph,{}, "2026-12-31");
  assert.equal(stats.incoming,null);
  assert.equal(stats.outgoing,null);
  assert.equal(stats.forks,null);
  assert.equal(stats.dependencies,null);
});

test("fork activity excludes the parent, missing dates, future dates and the 30-day boundary", () => {
  const forks=["2026-12-01","2026-12-02","2027-01-01",null,"invalid"]
    .map((pushed_at,i)=>project(`user${i}/tool`,{pushed_at}));
  const data={nodes:[...snapshot.nodes,...forks],
    edges:[...snapshot.edges,...forks.map(p=>edge(focus.id,p.id,"fork"))]};
  const graph=projectGraph(tracked,focus,data,"fork");
  const stats=projectStats(graph,data,"2026-12-31");
  assert.equal(stats.sampled,3);
  assert.equal(stats.active,2);
  assert.equal(stats.incoming,1);
  assert.equal(stats.outgoing,1);
});

test("missing reference sources stay unknown rather than becoming zero", () => {
  const data={nodes:[focus], errors:[{source:"readme"},{source:"mentions"}]};
  const stats=projectStats(projectGraph(tracked,focus,data),data,"2026-12-31");
  assert.equal(stats.incoming,null);
  assert.equal(stats.outgoing,null);
  const empty={nodes:[{...focus,readme_repos:0,dependency_repos:0}]};
  const known=projectStats(projectGraph(tracked,focus,empty),empty,"2026-12-31");
  assert.equal(known.incoming,0);
  assert.equal(known.outgoing,0);
  assert.equal(known.dependencies,0);
});

test("project map can recenter an external neighbor on narrow screens", () => {
  const graph=projectGraph(tracked,focus,snapshot);
  for (const origin of [0,graph.index.get("new/tool")]) {
    const points=projectLayout(graph,origin,320,340);
    assert.equal(points[origin].x,160);
    assert.equal(points[origin].y,170);
    assert.ok(points.every(p=>p.x>0 && p.x<320 && p.y>0 && p.y<340 && p.radius>0));
    assert.ok(points[0].radius>points[graph.index.get("other/doc")].radius);
  }
});

test("graph copy supports all nine dashboard languages and preserves dynamic values", () => {
  const languages = ["en", "zh", "ja", "ko", "de", "fr", "es", "pt", "ru"];
  for (const language of languages) {
    const value = translateGraph(language, "共同参考 4 篇", "4 shared references");
    assert.ok(value.includes("4"), `${language} should retain the count`);
    assert.notEqual(value, undefined);
  }
  assert.equal(translateGraph("ja", "未配置", " No GitHub credentials: README search only.").includes("README"), true);
});
