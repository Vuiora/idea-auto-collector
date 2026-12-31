// Run with node --test tests/theme.test.mjs. Optional: set THEME_CHROME_CHANNEL=chrome.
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
import sys, tempfile, threading
from pathlib import Path
from idea_collector.app import make_server
from idea_collector.store import Radar
with tempfile.TemporaryDirectory() as folder:
    with make_server(Radar(Path(folder) / 'theme.sqlite3', seed=False)) as app:
        threading.Thread(target=app.serve_forever, daemon=True).start()
        print(app.server_port, flush=True)
        sys.stdin.readline()
        app.shutdown()
`;

test("theme follows the OS, persists, syncs tabs and tolerates unavailable storage", {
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
  const lines = createInterface({input: child.stdout});
  const {value: port} = await lines[Symbol.asyncIterator]().next();
  assert.match(port || "", /^\d+$/);
  const url = `http://127.0.0.1:${port}/#runs`;
  const context = await browser.newContext({colorScheme: "light"});
  context.setDefaultTimeout(5000);
  await context.route("**/*", route => route.request().url().startsWith(url.split("#")[0])
    ? route.continue() : route.abort());
  await context.route("**/api/model-config", route => route.fulfill({json: {configured: true}}));
  const errors = [], palettes = new Map();
  context.on("page", tab => tab.on("pageerror", e => errors.push(e.message)));
  const page = await context.newPage(), toggle = page.locator("#themeToggle");
  const check = async (tab, mode, theme = mode) => {
    await tab.waitForSelector(`html[data-theme="${theme}"]`);
    assert.equal(await tab.locator('#themeMenu [role="menuitemradio"][aria-checked="true"]').getAttribute("data-mode"), mode);
    assert.equal(await tab.getAttribute("#themeToggle", "aria-expanded"), "false");
    assert.equal(await tab.locator("#themeMenu").isVisible(), false);
    const [scheme, background, text] = await tab.evaluate(() => {
      const body = getComputedStyle(document.body);
      return [getComputedStyle(document.querySelector("select")).colorScheme, body.backgroundColor, body.color];
    });
    assert.equal(scheme, theme === "light" ? "light" : "dark");
    assert.notEqual(background, text);
    if (palettes.has(theme)) assert.equal(background, palettes.get(theme));
    palettes.set(theme, background);
  };
  const choose = async (mode, theme) => {
    await toggle.click();
    await page.click(`#themeMenu [data-mode="${mode}"]`);
    await check(page, mode, theme);
  };
  await page.goto(url);
  await page.waitForSelector("#workspace");
  await check(page, "system", "light");
  await page.emulateMedia({colorScheme: "dark"});
  await check(page, "system", "dark");
  await toggle.press("Enter");
  const modes = ["system", "light", "dark", "dimmed"];
  assert.deepEqual(await page.getByRole("menuitemradio").evaluateAll(items => items.map(el => el.dataset.mode)), modes);
  const focus = selector => page.waitForSelector(`${selector}:focus`);
  await focus('[data-mode="system"]');
  for (const [key, mode] of [["ArrowUp","dimmed"], ["ArrowDown","system"], ["End","dimmed"],
                            ["Home","system"], ["ArrowDown","light"]]) {
    await page.keyboard.press(key);
    await focus(`[data-mode="${mode}"]`);
  }
  await page.keyboard.press("Enter");
  await focus("#themeToggle");
  await check(page, "light");
  await page.reload();
  await check(page, "light");
  for (const [key, target] of [["Escape", "#themeToggle"], ["Tab", "#language"]]) {
    await toggle.press("Enter");
    await focus('[data-mode="light"]');
    if (key === "Tab") {
      await page.keyboard.press("End");
      await focus('[data-mode="dimmed"]');
    }
    await page.keyboard.press(key);
    await focus(target);
    await check(page, "light");
  }
  const second = await context.newPage();
  await second.goto(url);
  await check(second, "light");
  await choose("dimmed");
  await check(second, "dimmed");
  assert.equal(new Set(palettes.values()).size, 3);
  await second.evaluate(() => localStorage.removeItem("ideaCollector.theme"));
  await check(page, "system", "dark");
  await choose("dark");
  await page.emulateMedia({colorScheme: "light"});
  await check(page, "dark");
  await second.evaluate(() => localStorage.clear());
  await check(page, "system", "light");
  await choose("system", "light");
  for (const lang of ["en", "zh-CN"]) {
    if (lang !== "en") await page.click("#language");
    for (const width of [320, 390]) {
      await page.setViewportSize({width, height: 800});
      await toggle.click();
      const menu = page.locator("#themeMenu");
      assert.match(await menu.innerText(), lang === "en" ? /System/ : /跟随系统/);
      assert.ok(await menu.evaluate(el => {
        const box = el.getBoundingClientRect();
        return box.left >= 0 && box.right <= innerWidth && box.top >= 0 && box.bottom <= innerHeight
          && document.documentElement.scrollWidth <= innerWidth;
      }), `Theme picker overflows at ${width}px in ${lang}`);
      await page.keyboard.press("Escape");
      await check(page, "system", "light");
    }
  }
  await page.addInitScript(() => {
    for (const key of ["getItem", "setItem"]) Storage.prototype[key] = () => { throw new Error("Blocked"); };
  });
  await page.reload();
  await choose("dark");
  assert.deepEqual(errors, []);
});
