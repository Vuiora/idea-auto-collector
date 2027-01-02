// Run with node --test tests/association.test.mjs. Set THEME_CHROME_CHANNEL=chrome for installed Chrome.
import assert from "node:assert/strict";
import {spawn} from "node:child_process";
import {once} from "node:events";
import {mkdtemp, realpath, rm, writeFile} from "node:fs/promises";
import {createRequire} from "node:module";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {createInterface} from "node:readline";
import test from "node:test";

let chromium;
try { ({chromium} = createRequire(import.meta.url)("playwright")); }
catch (error) { if (error.code !== "MODULE_NOT_FOUND") throw error; }

// Exercise the real store, HTTP handlers, extraction, cosine scoring and UI.
const server = `
import sys, tempfile, threading
from pathlib import Path
from idea_collector import github, model, reposim
from idea_collector.app import make_server
from idea_collector.store import Radar

def offline(event, args):
    if event == "socket.connect":
        raise AssertionError("Unexpected outbound connection")

sys.addaudithook(offline)
model.public_model_config = lambda key: {"configured": False}
reposim.configured = lambda: True
reposim.embed = lambda texts: [[0, 1] if "docs" in text else [1, 0] for text in texts]
github.public_snapshot = lambda name, sha: {"README.md": "docs" if name == "demo/a" else "tasks"}

def project(letter, score):
    name = "demo/" + letter
    url = "https://github.com/" + name
    return dict(full_name=name, url=url, description=letter, stars=1, language="Python",
                pushed_at="", archived=False, similarity=dict(score=score, basis="repository"),
                events=[dict(at="2025-01-01", text="update", url=url+"/commit/"+letter*40)])

with tempfile.TemporaryDirectory() as folder:
    store = Radar(Path(folder) / "board.sqlite3", seed=False)
    run, first = store.start("录入", manual=dict(title="Tasks", category="产品设计"))
    store.save_search(first, [project("a", .2), *[project(c, .5) for c in "bcde"]])
    store.save_paper_search(first, [
        dict(doi="10.1234/a", title="Task planning", published="2025"),
        dict(doi="10.1234/b", title="Documentation", abstract="docs", published="2025"),
    ])
    store.finish(run, "匹配 5 个项目，匹配 2 篇文献 · 暂缓 2 次文献检索")
    run, second = store.start("录入", manual=dict(title="Docs", category="技术研究"))
    store.save_search(second, [project("a", .9)])
    store.finish(run, "匹配 1 个项目，匹配 0 篇文献 · 暂缓 1 次文献检索")
    with make_server(store) as app:
        threading.Thread(target=app.serve_forever, daemon=True).start()
        print(app.server_port, flush=True)
        sys.stdin.readline()
        app.shutdown()
`;

const options = {skip: !chromium && "Requires optional Playwright", timeout: 45000};

async function startBoard(t, {section = "projects"} = {}) {
  let browser;
  try { browser = await chromium.launch({channel: process.env.THEME_CHROME_CHANNEL}); }
  catch (error) {
    if (!error.message.includes("Executable doesn't exist")) throw error;
    return t.skip("Install the Playwright browser or set THEME_CHROME_CHANNEL");
  }
  t.after(() => browser.close());
  const child = spawn(process.env.IDEA_COLLECTOR_PYTHON || "python", ["-B", "-X", "utf8", "-c", server], {
    cwd: new URL("../", import.meta.url), stdio: ["pipe", "pipe", "inherit"], windowsHide: true
  });
  const exit = once(child, "exit");
  t.after(async () => { child.stdin.end(); assert.equal((await exit)[0], 0); });
  const {value: port} = await createInterface({input: child.stdout})[Symbol.asyncIterator]().next();
  assert.match(port || "", /^\d+$/);
  const url = `http://127.0.0.1:${port}/`;
  const page = await browser.newPage();
  page.setDefaultTimeout(5000);
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  t.after(() => assert.deepEqual(errors, []));
  await page.route("**/*", route => route.request().url().startsWith(url) ? route.continue() : route.abort());
  await page.addInitScript(() => {
    localStorage.setItem("ideaCollector.guide.seen", "1");
    localStorage.setItem("ideaCollector.quickSetup.version", "2");
    localStorage.setItem("ideaCollector.compactTools", "0");
    localStorage.setItem("ideaCollector.language", "zh");
  });
  const card = id => page.locator(`.kanbanCard[data-id="${id}"] .matchLink`);
  const open = async () => {
    await page.click(".toolbarActions > #preAnalyze:first-child");
    assert.equal(await page.inputValue("#moduleProvider"), "RepoSim4Py");
  };
  const compare = async expected => {
    await page.click("#moduleAnalyze");
    await page.waitForSelector("#moduleAnalyze:enabled");
    assert.match(await page.innerText("#moduleStatus"), expected);
    await page.click("#moduleDialog [data-close]");
  };
  const detail = async (id, expected) => {
    await card(id).click();
    assert.match(await page.innerText("#detail"), expected);
    await page.click("#drawer [data-close]");
  };

  await page.goto(url + "#" + section);
  return {page, card, open, compare, detail, url, endpoint: url + "api/module-comparisons"};
}

test("a filtered Kanban keeps a confirmed stage across a failed refresh and rolls back a rejected move", options, async t => {
  const board = await startBoard(t);
  if (!board) return;
  const {page, url} = board;
  await page.click('nav a[href="#ideas"]');
  await page.click('.groupLink[data-related="2"]');
  await page.click('[data-group="stage"]');
  const menu = page.locator('[data-id="demo/a"] .cardStage');
  const column = () => menu.evaluate(el => el.closest("[data-stage]").dataset.stage);
  assert.equal(await page.innerText("#count"), "1");
  assert.equal(await column(), "待评估");

  // The write reaches SQLite, but the subsequent read fails.
  await page.route(url + "api/state", route => route.fulfill({status: 503, json: {error: "offline"}}), {times: 1});
  await menu.selectOption("调研中");
  await page.waitForSelector("#problem");
  assert.equal(await column(), "调研中");
  await page.click('#selection [data-papers="2"]');
  assert.equal(await page.innerText("#count"), "0");
  await page.click('#selection [data-related="2"]');
  assert.equal(await page.innerText("#count"), "1");
  assert.equal(await column(), "调研中");

  await page.route(url + "api/stage", route => route.fulfill({status: 503, json: {error: "move rejected"}}), {times: 1});
  await menu.selectOption("已采纳");
  await page.locator("#toast").filter({hasText: "move rejected"}).waitFor();
  assert.equal(await menu.inputValue(), "调研中");
  assert.equal(await column(), "调研中");
  assert.match(await page.innerText("#selection"), /Docs/);
});

test("Markdown notes stay linked across edits and Kanban moves", options, async t => {
  const board = await startBoard(t, {section:"ideas"});
  if (!board) return;
  const {page} = board;
  const folder = await mkdtemp(join(await realpath(tmpdir()), "iac-notes-"));
  t.after(() => rm(folder, {recursive:true, force:true}));
  const file = join(folder, "邮件 & 更新.md");
  await writeFile(file, "# 版本周报\n#idea\n汇总 GitHub 上的新版本");
  await writeFile(join(folder,"other.md"), "# Other\nUnrelated note");
  await page.click("#knowledgeButton");
  await page.fill("#kbForm [name=root]", folder);
  await page.click("#kbForm [type=submit]");
  await page.waitForSelector('[data-kb="view"]');
  assert.equal(await page.locator(".kbNote").count(), 1);
  await page.click('[data-kb="view"]');
  const source = page.locator(".kbOrigin a");
  const uri = new URL(await source.getAttribute("href"));
  assert.equal(uri.protocol, "obsidian:");
  assert.equal(uri.host, "open");
  assert.deepEqual([...uri.searchParams], [["path", file]]);
  assert.equal(await page.inputValue("#newQuery"), "");
  await page.click("#drawer [data-close]");
  await page.click('[data-group="stage"]');
  await page.locator(".kanbanCard").filter({hasText:"版本周报"}).locator(".cardStage").selectOption("调研中");
  await page.locator('[data-stage="调研中"] .kbBadge').waitFor();
  await writeFile(file, "# 自动生成周报\n#idea\n每周一发送邮件");
  await page.click("#knowledgeButton");
  await page.click('[data-kb="sync"]');
  await page.locator(".kbNote").filter({hasText:"自动生成周报"}).waitFor();
  await page.setViewportSize({width:390, height:844});
  assert.ok(await page.locator("#knowledgeDialog").evaluate(e => e.scrollWidth <= e.clientWidth));
  await page.click("#knowledgeDialog [data-close]");
  await page.selectOption("#order", "最近跟进");
  await page.click('[data-stage="调研中"] .kbBadge');
  await page.waitForSelector("#ideaTracking li");
  assert.match(await page.innerText("#ideaTracking"), /待评估 → 调研中/);
  assert.match(await page.innerText("#ideaTracking"), /笔记已更新/);
  assert.match(await page.innerText("#detail"), /每周一发送邮件/);
  assert.doesNotMatch(await page.innerText("#ticker"), /自动生成周报/);
});

test("Logseq can link a note to an existing idea and copy its project and paper history", options, async t => {
  const board = await startBoard(t, {section:"ideas"});
  if (!board) return;
  const {page} = board;
  const folder = await mkdtemp(join(await realpath(tmpdir()), "iac-graph-"));
  t.after(() => rm(folder, {recursive:true, force:true}));
  await writeFile(join(folder,"Schedule.md"), "tags:: [[schedule]]\n- Weekly reminders");
  await page.evaluate(() => {
    Object.defineProperty(navigator,"clipboard",{value:{writeText:async text=>{window.copied=text;}}});
  });
  await page.click("#knowledgeButton");
  await page.selectOption("#kbForm [name=provider]", "logseq");
  await page.fill("#kbForm [name=tag]", "");
  assert.ok(await page.isDisabled("#kbForm [name=auto_import]"));
  await page.fill("#kbForm [name=root]", folder);
  await page.click("#kbForm [type=submit]");
  await page.click('[data-kb="pick"]');
  await page.fill("#kbPicker [name=filter]", "Tasks");
  await page.selectOption("#kbPicker [name=target]", "1");
  await page.click("#kbPicker [type=submit]");
  await page.click('[data-kb="view"]');
  assert.equal(await page.innerText("#detail h3"), "Tasks");
  assert.match(await page.innerText(".kbOrigin"), /Logseq.+Schedule\.md/);
  assert.equal(await page.locator(".kbOrigin a").count(), 0);
  await page.click("[data-copy-progress]");
  const copy = await page.evaluate(()=>window.copied);
  assert.match(copy, /https:\/\/github.com\/demo\/a/);
  assert.match(copy, /Task planning/);
  assert.doesNotMatch(copy, /Weekly reminders|Schedule\.md/);
});

test("RepoSim4Py keeps search areas, project baselines and papers separate after an interrupted comparison", options, async t => {
  const board = await startBoard(t);
  if (!board) return;
  const {page, card, open, compare, detail, endpoint} = board;
  let batches = 0;
  await page.route(endpoint, route => {
    if (route.request().postDataJSON().reference === "demo/b" && ++batches === 2)
      return route.fulfill({status: 502, json: {error: "test interruption"}});
    return route.continue();
  });
  await open();
  await page.click("#moduleSearch");
  assert.match(await page.innerText("#editor #rankNotice"), /RepoSim4Py/);
  await page.click("#editor [data-close]");
  await page.selectOption("#order", "检索相似度最高");
  assert.match(await card("demo/a").innerText(), /0\.9000/);
  await page.selectOption("#direction", "产品设计");
  assert.match(await card("demo/a").innerText(), /0\.2000/);
  assert.equal(await page.locator(".kanbanCard").last().getAttribute("data-id"), "demo/a");

  await page.click('nav a[href="#papers"]');
  await card("10.1234/a").waitFor();
  await open();
  assert.equal(await page.isVisible("#moduleReference"), false);
  await page.fill("#moduleText", "Tasks: tasks\nDocs: docs");
  await page.fill("#projectBrief", "tasks");
  await compare(/已比较 2 篇文献/);
  await detail("10.1234/a", /文献文本相似度 · 1\.0000[\s\S]*仅标题/);
  await detail("10.1234/b", /文献文本相似度 · 0\.0000[\s\S]*标题和摘要/);
  await open();
  await page.fill("#projectBrief", "unsaved draft");
  await page.click("#moduleDialog [data-close]");
  // Changing stage reloads the records while the discarded draft is still in the DOM.
  await page.selectOption('[data-id="10.1234/a"] .cardStage', "调研中");
  await page.waitForSelector('[data-id="10.1234/a"] option[selected][value="调研中"]', {state: "attached"});
  await detail("10.1234/a", /文献文本相似度 · 1\.0000/);
  await open();
  assert.equal(await page.inputValue("#projectBrief"), "tasks");
  await page.click("#moduleDialog [data-close]");

  await page.click('nav a[href="#projects"]');
  await card("demo/a").waitFor();
  await open();
  await page.selectOption("#moduleReference", "demo/a");
  await compare(/已比较 4 个项目/);
  await detail("demo/e", /仓库相似度 · 0\.0000[\s\S]*参考仓库 · demo\/a/);
  await open();
  await page.selectOption("#moduleReference", "demo/b");
  await compare(/已完成 3 个项目.*test interruption/);
  assert.equal(batches, 2);
  await page.reload();
  await detail("demo/c", /仓库相似度 · 1\.0000[\s\S]*参考仓库 · demo\/b/);
  await card("demo/e").click();
  assert.doesNotMatch(await page.innerText("#detail"), /仓库相似度|参考仓库 · demo\/a/);
  await page.click("#drawer [data-close]");
  await page.click('nav a[href="#papers"]');
  await detail("10.1234/a", /文献文本相似度 · 1\.0000/);
});

test("Saving settings preserves compatible comparisons, including pinned baselines", options, async t => {
  const board = await startBoard(t);
  if (!board) return;
  const {page, card, open, compare, detail} = board;
  const save = async () => {
    await page.click("#moduleSettingsActions [type=submit]");
    await page.reload();
  };
  await open();
  await page.fill("#moduleText", "Tasks: tasks");
  await page.selectOption("#moduleReference", "demo/a");
  await compare(/已比较 4 个项目/);
  await page.click('nav a[href="#papers"]');
  await card("10.1234/a").waitFor();
  await open();
  await page.fill("#projectBrief", "tasks");
  await compare(/已比较 2 篇文献/);
  await page.click("#modules");
  assert.match(await page.innerText("#moduleNotice"), /保留仍有效的分析/);
  await save();
  await detail("10.1234/a", /文献文本相似度 · 1\.0000/);

  await page.click("#modules");
  await page.fill("#projectBrief", "docs");
  await save();
  await card("10.1234/a").click();
  assert.doesNotMatch(await page.innerText("#detail"), /文献文本相似度/);
  await page.click("#drawer [data-close]");
  await page.click('nav a[href="#projects"]');
  await detail("demo/e", /参考仓库 · demo\/a/);

  await page.click("#modules");
  await page.fill("#moduleText", "Docs: docs");
  await save();
  await card("demo/e").click();
  assert.doesNotMatch(await page.innerText("#detail"), /参考仓库/);
});

test("A search-sorted card keeps its cloud comparison level in the details", options, async t => {
  const board = await startBoard(t);
  if (!board) return;
  const {page, card, open, compare, endpoint} = board;
  await page.route(endpoint, route => {
    const {projects} = route.request().postDataJSON();
    return route.fulfill({json: {
      provider: "OpenAI", model: "offline-test",
      comparisons: Object.fromEntries(projects.map(id => [id, {level: 3, reason: "same workflow", local: "a", external: "b"}])),
      results: Object.fromEntries(projects.map(id => [id, []]))
    }});
  });
  await open();
  await page.selectOption("#moduleProvider", "OpenAI");
  await compare(/已比较 5 个项目/);
  await page.click('nav a[href="#ideas"]');
  await page.click('.groupLink[data-related="1"]');
  assert.match(await card("demo/a").innerText(), /检索 0\.2000/);
  await card("demo/a").click();
  assert.match(await page.innerText("#detail h4 .matchBadge"), /OpenAI · 强关联/);
});

test("A new reference commit invalidates cached comparisons", options, async t => {
  const board = await startBoard(t);
  if (!board) return;
  const {page, card, open, compare, detail, url} = board;
  await open();
  await page.selectOption("#moduleReference", "demo/a");
  await compare(/已比较 4 个项目/);
  await detail("demo/e", /参考仓库 · demo\/a/);
  await page.route(url + "api/state", async route => {
    const response = await route.fetch();
    const state = await response.json();
    const ref = state.projects.find(p => p.full_name === "demo/a");
    ref.activity_url = ref.events[0].url = ref.url + "/commit/" + "f".repeat(40);
    return route.fulfill({response, json: state});
  });
  await page.reload();
  await card("demo/e").click();
  assert.doesNotMatch(await page.innerText("#detail"), /参考仓库/);
});

test("Unsearched ideas retain the Crossref retry action, and deferred runs explain the count", options, async t => {
  const board = await startBoard(t);
  if (!board) return;
  const {page} = board;
  await page.click('nav a[href="#ideas"]');
  await page.click('.ideaTitle[data-idea="2"]');
  assert.match(await page.innerText("#detail"), /Crossref · 尚未检索/);
  assert.ok(await page.isEnabled('#detail [data-retry-papers="2"]'));
  await page.click("#drawer [data-close]");
  await page.click('.ideaTitle[data-idea="1"]');
  assert.doesNotMatch(await page.innerText("#detail"), /Crossref · 尚未检索/);
  await page.click("#drawer [data-close]");
  await page.selectOption("#languageSelect", "en");
  await page.click('nav a[href="#runs"]');
  await page.locator("#results .log").first().waitFor();
  const runs = await page.innerText("#results");
  assert.match(runs, /1 Crossref search deferred/);
  assert.match(runs, /2 Crossref searches deferred/);
});

test("An active first search shows a pending status and disables duplicate requests", options, async t => {
  const board = await startBoard(t);
  if (!board) return;
  const {page, url} = board;
  await page.route(url + "api/state", async route => {
    const response = await route.fetch();
    const state = await response.json();
    state.runs.find(r => r.idea_id === 2).finished = null;
    return route.fulfill({response, json: state});
  });
  await page.reload();
  await page.click('nav a[href="#ideas"]');
  await page.click('.ideaTitle[data-idea="2"]');
  assert.match(await page.innerText("#detail"), /Crossref · 检索中/);
  assert.ok(await page.isDisabled('#detail [data-retry-papers="2"]'));
});
