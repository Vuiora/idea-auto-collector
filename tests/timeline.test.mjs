// Run with node --test tests/timeline.test.mjs. Optional: THEME_CHROME_CHANNEL=chrome.
import assert from "node:assert/strict";
import {createRequire} from "node:module";
import {fileURLToPath} from "node:url";
import test from "node:test";

let chromium;
try { ({chromium} = createRequire(import.meta.url)("playwright")); }
catch (error) { if (error.code !== "MODULE_NOT_FOUND") throw error; }

test("same-day timeline updates expose every source after zooming and panning across years", {
  skip: !chromium && "Requires optional Playwright", timeout: 30000
}, async t => {
  let browser;
  try { browser = await chromium.launch({channel: process.env.THEME_CHROME_CHANNEL}); }
  catch (error) {
    if (!error.message.includes("Executable doesn't exist")) throw error;
    return t.skip("Install the Playwright browser or set THEME_CHROME_CHANNEL");
  }
  t.after(() => browser.close());
  const page = await browser.newPage({locale: "en-US", timezoneId: "America/Los_Angeles"});
  page.setDefaultTimeout(4000);
  const repo = "https://github.com/sample/tool";
  const updates = [
    {at:"2026-01-12", kind:"commit", text:"January", url:repo+"/commit/a"},
    {at:"2025-12-31", kind:"commit", text:"Fix <export>", url:repo+"/commit/b"},
    {at:"2025-12-31", kind:"release", text:"v2.1.0", url:repo+"/releases/tag/v2.1.0"},
    {at:"2025-12-31", kind:"commit", text:"Add tests", url:repo+"/commit/c"}
  ];
  const paperUrl = "https://doi.org/10.1234/demo";
  const state = {today:"2026-02-01", projects:[{
    full_name:"sample/tool", url:repo, stars:23, events:updates, ideas:[], stage:"待评估"
  }], papers:[{
    title:"Sample paper", doi:"10.1234/demo", url:paperUrl, published:"2025-12-31", ideas:[],
    events:["published","metadata","citations"].map(kind => ({
      at:"2025-12-31", kind, text:kind, url:paperUrl
    }))
  }]};
  // Serve only the dashboard assets and a fixed state. No external requests or local database.
  const base = "http://127.0.0.1/";
  await page.route("**/*", route => {
    const url = route.request().url();
    if (!url.startsWith(base)) return route.abort();
    const name = url.slice(base.length) || "ideas.html";
    if (name === "api/state") return route.fulfill({json: state});
    if (name.startsWith("api/")) return route.fulfill({json: {configured: true}});
    return route.fulfill({path: fileURLToPath(new URL("../idea_collector/static/" + name, import.meta.url))});
  });
  await page.addInitScript(() => {
    localStorage.setItem("ideaCollector.guide.seen", "1");
    window.open = url => { window.lastOpened = url; };
  });
  await page.goto(base + "#projects");
  await page.click('[data-view="timeline"]');
  await page.selectOption("#scale", "3");
  assert.match(await page.innerText(".axis"), /2025–26/);
  const day = page.locator('.lane [data-node][aria-label*="2025-12-31"]');
  assert.equal(await day.count(), 1, "overlapping updates must share a clickable marker");
  await page.click("#prev");
  assert.equal(await day.count(), 0);
  await page.click("#today");
  await page.selectOption("#scale", "6");
  assert.match(await day.innerText(), /v2\.1\.0/);
  assert.match(await day.innerText(), /×3/);
  await day.hover();
  assert.match(await page.innerText("#tip"), /2025-12-31 · 3 updates/);
  await day.click();
  const links = page.locator("#drawer a.event");
  assert.deepEqual(await links.evaluateAll(nodes => nodes.map(a => a.href)), updates.slice(1).map(e => e.url));
  assert.match(await links.first().innerText(), /Fix <export>/);
  await page.click("#drawer [data-close]");
  await page.click('.lane [data-node][aria-label*="2026-01-12"]');
  assert.equal(await page.evaluate(() => window.lastOpened), updates[0].url);
  await page.click("#language");
  await day.press("Enter");
  assert.equal(await page.innerText("#drawerTitle"), "2025-12-31 · 3 条记录");
  assert.equal(await links.count(), 3);
  await page.click("#drawer [data-close]");
  // Paper event types occupy distinct vertical positions on the same date.
  await page.click('nav a[href="#papers"]');
  await page.click('[data-view="timeline"]');
  await page.waitForSelector(".lane .node.published");
  assert.equal(await day.count(), 3);
  await page.click(".lane .node.metadata");
  assert.equal(await page.evaluate(() => window.lastOpened), paperUrl);
});
