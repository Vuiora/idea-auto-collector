// Run with node --test tests/home-intro.test.mjs. Optional: THEME_CHROME_CHANNEL=chrome.
import assert from "node:assert/strict";
import {spawn} from "node:child_process";
import {once} from "node:events";
import {createRequire} from "node:module";
import {createInterface} from "node:readline";
import test from "node:test";

let chromium;
try { ({chromium} = createRequire(import.meta.url)("playwright")); }
catch (error) { if (error.code !== "MODULE_NOT_FOUND") throw error; }

const server = `
import sys, threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass
with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as app:
    threading.Thread(target=app.serve_forever, daemon=True).start()
    print(app.server_port, flush=True)
    sys.stdin.readline()
    app.shutdown()
`;

test("homepage intro and Kanban handoff", {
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
    cwd: new URL("../docs/", import.meta.url), stdio: ["pipe", "pipe", "inherit"], windowsHide: true
  });
  const exit = once(child, "exit");
  t.after(async () => { child.stdin.end(); assert.equal((await exit)[0], 0); });
  const {value: port} = await createInterface({input: child.stdout})[Symbol.asyncIterator]().next();
  assert.match(port || "", /^\d+$/);
  const url = `http://127.0.0.1:${port}/`;

  async function open(t, query, settings = {}) {
    const page = await browser.newPage({reducedMotion: "no-preference", ...settings});
    const errors = [];
    page.on("pageerror", e => errors.push(e.message));
    t.after(async () => { await page.close(); assert.deepEqual(errors, []); });
    page.setDefaultTimeout(4000);
    await page.route("**/*", route => route.request().url().startsWith(url) ? route.continue() : route.abort());
    await page.goto(url + query);
    return page;
  }

  async function checkMatches(page, lang) {
    assert.equal(await page.getAttribute("html", "lang"), lang);
    assert.equal(await page.textContent("#intro .intro-idea b"), await page.textContent(".stage .example-title b"));
    for (const [source, selector, count] of [
      ["projects", ":not([data-paper])", 4],
      ["papers", "[data-paper]", 2]
    ]) {
      const titles = await page.locator(`#board .ticket${selector} strong`).allTextContents();
      const matches = await page.locator(`#intro .${source} .matches strong`).allTextContents();
      assert.equal(titles.length, count);
      assert.deepEqual(matches.sort(), titles.sort());
    }
  }

  await t.test("skip, switch to the timeline, then replay into the live board", async t => {
    const page = await open(t, "?lang=zh");
    const intro = page.locator("#intro");
    await intro.waitFor();
    await checkMatches(page, "zh-CN");
    await page.click("#skip-intro");
    await intro.waitFor({state: "hidden", timeout: 1800});
    await page.click('[data-mode="timeline"]');
    await page.waitForSelector("#timeline");
    await page.click("#replay-intro");
    await intro.waitFor();
    const started = Date.now();
    const width = await page.locator("#intro .instrument").evaluate(node => node.offsetWidth);
    await checkMatches(page, "zh-CN");
    await intro.waitFor({state: "hidden", timeout: 12000});
    assert.ok(Date.now() - started > 5000, "the replay should reach the assembled board");
    assert.equal(await page.locator(".stage .instrument").evaluate(node => node.offsetWidth), width);
    assert.equal(await page.locator("#intro .instrument, #intro .matches strong").count(), 0);
    assert.ok(await page.isVisible("#board"));
    assert.equal(await page.getAttribute('[data-mode="board"]', "aria-pressed"), "true");
    await page.click('[data-mode="timeline"]');
    await page.waitForSelector("#timeline");
  });

  await t.test("Escape dismisses the mobile intro for the session, with replay still available", async t => {
    const page = await open(t, "?lang=en", {viewport: {width: 390, height: 844}});
    await page.waitForSelector("#intro");
    await checkMatches(page, "en");
    await page.locator("#skip-intro").click({trial: true});
    await page.keyboard.press("Escape");
    await page.locator("#intro").waitFor({state: "hidden", timeout: 1800});
    assert.ok(await page.isVisible("#board"));
    await page.reload();
    assert.ok(await page.isHidden("#intro"));
    await page.click("#replay-intro");
    await page.waitForSelector("#intro");
    await checkMatches(page, "en");
    await page.click("#skip-intro");
    await page.goto(url + "?lang=zh&intro=1");
    await page.waitForSelector("#intro");
    await checkMatches(page, "zh-CN");
    await page.setViewportSize({width: 844, height: 390});
    await page.locator("#intro").waitFor({state: "hidden", timeout: 1800});
    assert.ok(await page.isVisible("#board"));
  });

  await t.test("feature tabs and full-size screenshots follow the selected language", async t => {
    const page = await open(t, "?lang=en#views", {reducedMotion: "reduce"});
    const image = page.locator("#feature-image");
    for (const [index, name] of ["capture", "kanban", "timeline"].entries()) {
      const tab = page.locator(`[data-shot="${index}"]`);
      await tab.click();
      for (const lang of ["en", "zh"]) {
        assert.equal(await tab.getAttribute("aria-pressed"), "true");
        const path = `screenshots/home-${name}-${lang}.png`;
        assert.equal(await image.getAttribute("src"), path);
        assert.equal(await page.getAttribute("#views .screenshot", "href"), path);
        await image.scrollIntoViewIfNeeded();
        const [width, height] = await image.evaluate(async img => {
          await img.decode();
          return [img.naturalWidth, img.naturalHeight];
        });
        assert.equal(width * 9, height * 16);
        await page.click("#language");
      }
    }
  });

  await t.test("reduced motion and direct download links bypass autoplay", async t => {
    const reduced = await open(t, "?lang=en", {reducedMotion: "reduce"});
    assert.ok(await reduced.isHidden("#intro"));
    await reduced.click('[data-mode="timeline"]');
    const deepLink = await open(t, "?lang=zh#download");
    assert.ok(await deepLink.isHidden("#intro"));
    await deepLink.locator("#download a").first().click({trial: true});
  });
});
