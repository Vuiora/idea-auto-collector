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

const options = {skip: !chromium && "Requires optional Playwright", timeout: 45000};

async function launchBrowser(t) {
  let browser;
  try { browser = await chromium.launch({channel: process.env.THEME_CHROME_CHANNEL}); }
  catch (error) {
    if (!error.message.includes("Executable doesn't exist")) throw error;
    return t.skip("Install the Playwright browser or set THEME_CHROME_CHANNEL");
  }
  t.after(() => browser.close());
  return browser;
}

async function openMobileMenu(page, width, lang = "en") {
  await page.setViewportSize({width, height: 800});
  await page.click("#themeToggle");
  const menu = page.locator("#themeMenu");
  assert.match(await menu.innerText(), lang === "en" ? /System/ : /跟随系统/);
  assert.ok(await menu.evaluate(el => {
    const box = el.getBoundingClientRect();
    return box.width > 0 && box.left >= 0 && box.right <= innerWidth && box.top >= 0 && box.bottom <= innerHeight
      && document.documentElement.scrollWidth <= innerWidth;
  }), `Theme picker overflows at ${width}px in ${lang}`);
}

async function dashboard(t, browser, settings = {}) {
  const child = spawn(process.env.IDEA_COLLECTOR_PYTHON || "python", ["-B", "-X", "utf8", "-c", server], {
    cwd: new URL("../", import.meta.url), stdio: ["pipe", "pipe", "inherit"], windowsHide: true
  });
  const exit = once(child, "exit");
  t.after(async () => { child.stdin.end(); assert.equal((await exit)[0], 0); });
  const lines = createInterface({input: child.stdout});
  const {value: port} = await lines[Symbol.asyncIterator]().next();
  assert.match(port || "", /^\d+$/);
  const base = `http://127.0.0.1:${port}/`;
  const context = await browser.newContext({colorScheme: "light", ...settings});
  context.setDefaultTimeout(5000);
  await context.route("**/*", route => route.request().url().startsWith(base)
    ? route.continue() : route.abort());
  await context.route("**/api/model-config", route => route.fulfill({json: {configured: true}}));
  return {context, base};
}

test("dashboard actions stay centered and the local status light fits at 150% scale", options, async t => {
  const browser = await launchBrowser(t);
  if (!browser) return;
  const {context, base} = await dashboard(t, browser, {deviceScaleFactor: 1.5});
  const page = await context.newPage();
  await page.addInitScript(() => localStorage.setItem("ideaCollector.guide.seen", "1"));
  await page.goto(base + "#projects");
  await page.waitForSelector("#guide");
  for (const desktop of [true, false]) {
    await page.evaluate(on => document.documentElement.classList.toggle("desktop-window", on), desktop);
    for (const lang of ["zh", "en", "fr"]) {
      await page.selectOption("#languageSelect", lang);
      for (const width of [1366, 1536]) {
        await page.setViewportSize({width, height: 800});
        const label = `${desktop ? "desktop" : "web"} ${lang} ${width}px`;
        const controls = await page.locator(".heroTitle > :is(button, a):visible").evaluateAll(items =>
          items.map(item => {
            const center = rect => rect.top + rect.height / 2;
            const box = item.getBoundingClientRect();
            const icon = item.querySelector("svg").getBoundingClientRect();
            const text = item.querySelector("span").getBoundingClientRect();
            return [item.id, center(icon) - center(box), center(text) - center(box), text.left - icon.right];
          }));
        assert.ok(controls.some(([id]) => id === "manual"), label);
        for (const [id, iconY, textY, gap] of controls) {
          assert.ok(Math.abs(iconY) < 1 && Math.abs(textY) < 1 && gap === 8, `${label} #${id}`);
        }
        assert.ok(await page.locator("#schedule").evaluate(status => {
          const light = getComputedStyle(status, "::before");
          const diameter = parseFloat(light.width) + 2 * parseFloat(light.borderLeftWidth);
          return diameter === 14 && status.clientHeight >= diameter &&
            status.clientWidth >= status.scrollWidth && document.documentElement.scrollWidth <= innerWidth;
        }), label);
      }
    }
  }
});

test("theme follows the OS, persists, syncs tabs and tolerates unavailable storage", options, async t => {
  const browser = await launchBrowser(t);
  if (!browser) return;
  const {context, base} = await dashboard(t, browser);
  const url = base + "#runs";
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
    const marks = await tab.evaluate(() => {
      const colors = getComputedStyle(document.documentElement);
      return ["--project-mark", "--paper-mark", "--assess", "--research", "--validate", "--adopted"]
        .map(name => colors.getPropertyValue(name).trim());
    });
    assert.deepEqual(marks, ["#22bfa4", "#9380e8", "#818894", "#2495c2", "#9380e8", "#07977f"]);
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
  for (const [key, target] of [["Escape", "#themeToggle"], ["Tab", "#language"], ["Shift+Tab", "#themeToggle"]]) {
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
    for (const width of [1024, 1280, 1400]) {
      await page.setViewportSize({width, height: 768});
      const right = await page.locator("#add").evaluate(button =>
        button.getBoundingClientRect().right - document.documentElement.clientWidth);
      assert.ok(right <= 0, `add button exceeds the ${lang} viewport at ${width}px`);
    }
    for (const width of [320, 390]) {
      await openMobileMenu(page, width, lang);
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

for (const file of ["index.html", "Idea-Auto-Collector-Demo.html"]) {
  test(`${file} keeps the chosen theme after Reset demo and reload`, options, async t => {
    const browser = await launchBrowser(t);
    if (!browser) return;
    const page = await browser.newPage({colorScheme: "light", offline: true});
    page.setDefaultTimeout(5000);
    await page.goto(new URL(`../docs/demo/${file}`, import.meta.url).href);
    const check = async mode => {
      assert.equal(await page.getAttribute("html", "data-theme"), mode === "system" ? "light" : mode);
      assert.equal(await page.getAttribute('#themeMenu [aria-checked="true"]', "data-mode"), mode);
      assert.equal(await page.getAttribute("#themeToggle", "aria-expanded"), "false");
      assert.equal(await page.isVisible("#themeMenu"), false);
      assert.equal(await page.evaluate(() => localStorage.getItem("ideaCollector.theme")), mode);
    };
    const backgrounds = new Set();
    for (const [width, mode] of [[320, "dark"], [390, "system"], [390, "light"], [320, "dimmed"]]) {
      await openMobileMenu(page, width);
      await page.click(`#themeMenu [data-mode="${mode}"]`);
      await check(mode);
      backgrounds.add(await page.evaluate(() => getComputedStyle(document.body).backgroundColor));
    }
    assert.equal(backgrounds.size, 3);
    for (const [key, target] of [["Tab", "#reset"], ["Shift+Tab", "#themeToggle"], ["Control+k", "#keyword"]]) {
      await page.press("#themeToggle", "Enter");
      await page.waitForSelector('#themeMenu [data-mode="dimmed"]:focus');
      await page.keyboard.press(key);
      await page.waitForSelector(`${target}:focus`);
      await check("dimmed");
    }
    await page.click("#themeToggle");
    await page.locator(".kanbanCard .project-name").first().click();
    await page.waitForSelector("#drawer[open]");
    await check("dimmed");
    await page.keyboard.press("Escape");
    await page.fill("#keyword", "test");
    await page.click("#reset");
    await page.click("#restore");
    assert.equal(await page.inputValue("#keyword"), "");
    await check("dimmed");
    await page.reload();
    await check("dimmed");
  });
}
