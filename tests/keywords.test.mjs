// Run with node --test tests/keywords.test.mjs. Set THEME_CHROME_CHANNEL=chrome for installed Chrome.
import assert from "node:assert/strict";
import {spawn} from "node:child_process";
import {once} from "node:events";
import {createRequire} from "node:module";
import {createInterface} from "node:readline";
import test from "node:test";

let chromium;
try { ({chromium} = createRequire(import.meta.url)("playwright")); }
catch (error) { if (error.code !== "MODULE_NOT_FOUND") throw error; }

// Run the local keyword endpoint and persistence code, replacing both public searches.
const server = `
import sys, tempfile, threading
from pathlib import Path
from idea_collector import app, github, literature, model, reposim
from idea_collector.store import Radar

def offline(event, args):
    if event == "socket.connect":
        raise AssertionError("Unexpected outbound connection")

sys.addaudithook(offline)
model.public_model_config = lambda key: {"configured": False}
reposim.configured = lambda: False
github._get = lambda path: {"items": []}
literature._get = lambda query: {"message": {"items": []}}
with tempfile.TemporaryDirectory() as folder:
    with app.make_server(Radar(Path(folder) / "board.sqlite3", seed=False)) as dashboard:
        threading.Thread(target=dashboard.serve_forever, daemon=True).start()
        print(dashboard.server_port, flush=True)
        sys.stdin.readline()
        dashboard.shutdown()
`;

test("local keyword suggestions preserve manual rules and ignore late replies in the idea form", {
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
  const url = `http://127.0.0.1:${port}/`, endpoint = url + "api/keywords";
  const page = await browser.newPage({viewport: {width: 390, height: 820}});
  page.setDefaultTimeout(6000);
  const errors = [], requests = [];
  page.on("pageerror", error => errors.push(error.message));
  await page.addInitScript(() => {
    localStorage.setItem("ideaCollector.guide.seen", "1");
    localStorage.setItem("ideaCollector.openrouter.skipped", "1");
    localStorage.setItem("ideaCollector.language", "zh");
  });
  const title = "研究计划", detail = "用时间序列预测销量，监测传感器数据。";
  const delayed = "跟踪论文引用和分析摘要。", rules = '+forecasting "time series" -finance';
  await page.route("**/*", async route => {
    const request = route.request();
    if (!request.url().startsWith(url)) return route.abort();
    if (request.url() === endpoint) requests.push(request.postDataJSON());
    return route.continue();
  });
  await page.clock.install();
  await page.goto(url + "#projects");
  await page.waitForSelector("#workspace");
  const query = "#editor [name=query]", description = "#editor [name=detail]";
  const waitValue = (selector, value) => page.waitForFunction(
    ([key, expected]) => document.querySelector(key)?.value === expected, [selector, value]);
  const settle = async () => {
    await page.clock.fastForward(1200); // Let the description debounce elapse.
    await page.waitForLoadState("networkidle");
  };
  const delaySuggestion = async action => {
    let release;
    const held = new Promise(resolve => { release = resolve; });
    await page.route(endpoint, async route => {
      await held;
      return route.fulfill({json: {query: "stale", terms: ["stale"]}});
    }, {times: 1});
    const pending = page.waitForRequest(endpoint);
    await action();
    const request = await pending;
    return async () => {
      release();
      await (await request.response())?.finished();
      await settle();
    };
  };
  await page.click("#add");
  await page.fill("#editor [name=title]", title);
  await page.fill(description, "利用计算机视觉做目标检测和图像分类。");
  await waitValue(query, "computer vision object detection");
  await page.click("#editor [data-rules] summary");
  assert.equal(await page.locator("#editor [data-rules]").evaluate(el => el.open), true);
  assert.ok(await page.locator("#editor").evaluate(el => el.scrollWidth <= el.clientWidth));

  const save = page.locator("#editor [type=submit]");
  await page.route(endpoint, route => route.fulfill({status: 503, json: {error: "offline"}}), {times: 1});
  await page.fill(description, "无法提炼的新描述");
  await page.locator("#editor .keywordStatus").filter({hasText: "暂时无法提炼"}).waitFor();
  assert.equal(await page.inputValue(query), "");
  assert.ok(await save.isEnabled());

  const finishAuto = await delaySuggestion(() => page.fill(description, delayed));
  await page.fill(query, rules);
  await finishAuto();
  assert.equal(await page.inputValue(query), rules);
  const finishForced = await delaySuggestion(() => page.click("#editor [data-suggest]"));
  assert.ok(await save.isDisabled());
  await page.fill(description, detail);
  assert.ok(await save.isEnabled());
  await finishForced();
  assert.ok(await save.isEnabled());
  assert.equal(await page.inputValue(query), rules);
  await page.click("#editor [data-suggest]");
  await waitValue(query, "time series forecasting");
  assert.deepEqual(requests.at(-1), {title, detail});
  await page.locator("#editor [data-term]").filter({hasText: "sales"}).click();
  assert.match(await page.inputValue(query), /^time series forecasting.*sales/);

  const submit = async (button, path, expected) => {
    const sent = page.waitForResponse(url + "api/" + path);
    await page.click(button);
    const response = await sent;
    assert.equal(response.status(), 202);
    assert.equal(response.request().postDataJSON().query, expected);
    const {run} = await response.json();
    await page.waitForFunction(async id => {
      const state = await (await fetch("/api/state")).json();
      return state.runs.find(r => r.id === id)?.finished;
    }, run);
    const state = await (await page.request.get(url + "api/state")).json();
    assert.equal(state.runs[0].error, null);
    assert.equal(state.ideas[0].query, expected);
  };
  await page.fill(query, "");
  for (const [mode, terms] of [
    ["+", "forecasting"],
    ['"', "time series"],
    ["-", "finance，bank、stock"],
    ["|", "energy, weather"],
    ["?", "foo，bar、baz"]
  ]) {
    await page.selectOption("#editor [data-rules] select", mode);
    await page.fill("#editor [data-rules] input", terms);
    await page.click("#editor [data-insert]");
  }
  const advanced = rules + " -bank -stock energy|weather ?foo ?bar ?baz";
  assert.equal(await page.inputValue(query), advanced);
  await submit("#editor [type=submit]", "ideas", advanced);
  await page.waitForSelector("#editor", {state: "hidden"});
  await page.click("#add");
  for (const name of ["title", "detail", "query"]) assert.equal(await page.inputValue(`#editor [name=${name}]`), "");
  assert.equal(await page.locator("#editor [data-term]").count(), 0);
  await page.click("#editor [data-close]");

  const count = requests.length;
  await page.reload();
  await page.click("#ticker [data-idea]");
  await settle();
  assert.equal(requests.length, count, "opening saved ideas must not request suggestions");
  assert.equal(await page.inputValue("#drawer #newQuery"), advanced);
  await page.click("#drawer [data-suggest]");
  await waitValue("#drawer #newQuery", "time series forecasting");
  assert.deepEqual(requests.at(-1), {title, detail});
  await submit("#drawer [data-rescan]", "sync", "time series forecasting");
  await page.waitForSelector("#drawer", {state: "hidden"});

  await page.click("#add");
  const fallback = "Public forecast";
  await page.fill("#editor [name=title]", fallback);
  await page.fill(description, detail);
  await waitValue(query, "time series forecasting");
  await page.fill(query, "");
  await submit("#editor [type=submit]", "ideas", fallback);
  await page.waitForSelector("#editor", {state: "hidden"});

  // A slow save must not unlock on a query edit or clear a newer draft.
  const ideas = url + "api/ideas";
  let releaseSave;
  const held = new Promise(resolve => { releaseSave = resolve; });
  await page.route(ideas, async route => {
    await held;
    await route.continue();
  }, {times: 1});
  await page.click("#add");
  await page.fill("#editor [name=title]", "First draft");
  await page.fill(query, "first");
  const sending = page.waitForRequest(ideas);
  await save.click();
  const request = await sending;
  try {
    await page.fill(query, "next");
    assert.ok(await save.isDisabled(), "editing keywords must not re-enable an in-flight save");
    await page.click("#editor [data-close]");
    await page.click("#add");
    await page.fill("#editor [name=title]", "Next draft");
    assert.ok(await save.isDisabled());
  } finally {
    releaseSave();
  }
  assert.equal((await request.response()).status(), 202);
  await page.waitForSelector("#editor [type=submit]:enabled");
  assert.equal(await page.inputValue("#editor [name=title]"), "Next draft");
  assert.equal(await page.inputValue(query), "next");
  assert.deepEqual(errors, []);
});
