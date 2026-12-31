// Run with node --test tests/association.test.mjs. Set THEME_CHROME_CHANNEL=chrome for installed Chrome.
import assert from "node:assert/strict";
import {spawn} from "node:child_process";
import {once} from "node:events";
import {createRequire} from "node:module";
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
    store.finish(run, "ok")
    run, second = store.start("录入", manual=dict(title="Docs", category="技术研究"))
    store.save_search(second, [project("a", .9)])
    store.finish(run, "ok")
    with make_server(store) as app:
        threading.Thread(target=app.serve_forever, daemon=True).start()
        print(app.server_port, flush=True)
        sys.stdin.readline()
        app.shutdown()
`;

test("RepoSim4Py keeps search areas, project baselines and papers separate after an interrupted comparison", {
  skip: !chromium && "Requires optional Playwright", timeout: 45000
}, async t => {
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
  let batches = 0;
  await page.route("**/*", route => {
    const request = route.request();
    if (!request.url().startsWith(url)) return route.abort();
    if (request.url() === url + "api/module-comparisons" &&
        request.postDataJSON().reference === "demo/b" && ++batches === 2)
      return route.fulfill({status: 502, json: {error: "test interruption"}});
    return route.continue();
  });
  await page.addInitScript(() => {
    localStorage.setItem("ideaCollector.guide.seen", "1");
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

  await page.goto(url + "#projects");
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
  assert.deepEqual(errors, []);
});
