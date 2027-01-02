// Run with node --test tests/demo.test.mjs. Optional: THEME_CHROME_CHANNEL=chrome.
import assert from "node:assert/strict";
import {createRequire} from "node:module";
import test from "node:test";

let chromium;
try { ({chromium} = createRequire(import.meta.url)("playwright")); }
catch (error) { if (error.code !== "MODULE_NOT_FOUND") throw error; }

test("offline demo keeps dragged stages across filters and reload, then resets the tab", {
  skip: !chromium && "Requires optional Playwright", timeout: 30000
}, async t => {
  let browser;
  try { browser = await chromium.launch({channel: process.env.THEME_CHROME_CHANNEL}); }
  catch (error) {
    if (!error.message.includes("Executable doesn't exist")) throw error;
    return t.skip("Install the Playwright browser or set THEME_CHROME_CHANNEL");
  }
  t.after(() => browser.close());
  const page = await browser.newPage({offline: true, viewport: {width: 800, height: 1000}});
  page.setDefaultTimeout(4000);
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  await page.goto(new URL("../docs/demo/index.html", import.meta.url).href);
  const allProjects = async () => {
    assert.equal(await page.inputValue("#keyword"), "");
    assert.equal(await page.inputValue("#area"), "All areas");
    assert.ok(await page.isHidden("#selection"));
    assert.equal(await page.locator(".kanbanCard").count(), 8);
  };
  const card = page.locator('[data-key="pulse-mail"]');
  const stage = card.locator("select");
  await allProjects();
  assert.equal(await stage.inputValue(), "Validating");
  await page.click("#example");
  await page.click('#form [type="submit"]');
  await page.click("[data-idea]");
  assert.equal(await page.locator(".kanbanCard").count(), 3);
  await page.selectOption("#area", "Operations and growth");
  await page.fill("#keyword", "pulse");
  assert.equal(await page.locator(".kanbanCard").count(), 1);
  await page.click('[data-group="stage"]');
  const adopted = page.locator('.column[data-stage="Adopted"]');
  await adopted.scrollIntoViewIfNeeded();
  assert.ok(await adopted.evaluate(el => el.closest(".board").scrollLeft > 0));
  await card.locator(".grip").dragTo(adopted);
  assert.ok(await adopted.locator('[data-key="pulse-mail"]').isVisible());
  assert.equal(await stage.inputValue(), "Adopted");
  assert.ok(await card.evaluate(el => {
    const box = el.getBoundingClientRect(), board = el.closest(".board").getBoundingClientRect();
    return box.left >= board.left && box.right <= board.right;
  }), "the drop must not scroll the destination column off screen");
  await page.fill("#keyword", "no such repository");
  assert.equal(await page.locator(".kanbanCard").count(), 0);
  await page.click("#selectionButton");
  await allProjects();
  await page.reload();
  assert.equal(await stage.inputValue(), "Adopted");
  await stage.selectOption("To assess");
  await card.locator(".project-name").click();
  assert.equal(await page.inputValue("#drawerStage"), "To assess");
  await page.selectOption("#drawerStage", "Researching");
  await page.keyboard.press("Escape");
  assert.equal(await stage.inputValue(), "Researching");
  await page.click('nav a[href="#ideas"]');
  await page.click("[data-idea]");
  await page.fill("#keyword", "pulse");
  await page.click("#reset");
  await page.click("#restore");
  await allProjects();
  assert.equal(await stage.inputValue(), "Validating");
  await page.reload();
  assert.equal(await stage.inputValue(), "Validating");
  await page.click('nav a[href="#ideas"]');
  await page.waitForSelector("#emptyAdd");
  assert.deepEqual(errors, []);
});
