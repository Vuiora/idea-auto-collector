// Node 22.12+. From a temporary tools directory install marked@17 and playwright@1,
// run npx playwright install chromium and set NODE_PATH to its node_modules.
// Run node tools/render_feature_comparison.cjs to regenerate both README charts.
const {readFileSync} = require("node:fs");
const {join} = require("node:path");
const {marked} = require("marked");
const {chromium} = require("playwright");

const root = join(__dirname, "..");
const source = marked.lexer(readFileSync(join(root, "docs/feature-comparison.md"), "utf8"));
const titles = source.filter(t => t.type === "heading");
const tables = source.filter(t => t.type === "table");
const brand = readFileSync(join(root, "idea_collector/static/brand.svg"), "utf8");

const symbols = [
  "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6",
  "M12 6c-3-2-6-2-10-1v14c4-1 7-1 10 1 3-2 6-2 10-1V5c-4-1-7-1-10 1Zm0 0v14",
  "M3 5v5h5m-5 0a9 9 0 1 1 1 7M12 7v5l3 2",
  "M9 7 4 12l5 5m6-10 5 5-5 5M13 4l-2 16",
  "M3 4h18v16H3zM9 4v16m6-16v16M5.5 8h1m5 0h1m5 0h1m-13 4h1m5 0h1"
];

const style = `
* {box-sizing: border-box}
body {margin: 0; color: #f0f5fd; background: #0c131f;
  font: 21px/1.38 "Segoe UI", "Noto Sans SC", "Microsoft YaHei", sans-serif}
main {padding: 40px 44px 44px; background: radial-gradient(ellipse at 90% 0%, #1b2b40, transparent 43%)}
header {position: relative; padding-bottom: 32px}
header b {color: #94bfed; font-size: 16px; letter-spacing: 2.4px}
h1 {font-size: 46px; line-height: 1.19; margin: 10px 230px 0 0; letter-spacing: -1.4px}
header svg {position: absolute; top: 3px; right: 0; width: 218px}
table {width: 100%; border-collapse: separate; border-spacing: 0; table-layout: fixed;
  border-radius: 18px; overflow: hidden; background: #111c2b; border: 1px solid #324159}
th, td {padding: 19px 24px; text-align: left; text-wrap: pretty}
th {background: #1c293a; font-size: 21px; color: #cedbec; font-weight: 600}
th:first-child {width: 23%}
th:nth-child(2) {width: 36%}
th:last-child {color: #ffae72; background: #362820; box-shadow: inset 0 3px #ff9955; font-size: 23px}
th svg {width: 27px; vertical-align: -6px; margin-right: 12px}
td {border-top: 1px solid #2b394d; height: 104px; color: #bdcadb}
td:first-child {color: #f4f7fc; font-weight: 600; padding-right: 0}
td svg {width: 27px; color: #7ebafb; margin-right: 14px; vertical-align: -6px}
td:last-child {background: #1c1f28; color: #f5f6fb; border-left: 1px solid #373741}
strong {font-weight: 650; color: #ebf1ff}
:lang(zh) h1 {letter-spacing: 0}
:lang(zh) td {line-height: 1.55; text-wrap: balance}
:lang(zh) span {white-space: nowrap}
`;

// The PNG shows tool names. Their links are accessible in the Markdown source.
function cell({tokens}) {
  return tokens.map(({type, text}) => {
    let value = text.replaceAll("&", "&amp;").replaceAll("<", "&lt;");
    if (/\p{Script=Han}/u.test(value)) {
      const words = new Intl.Segmenter("zh", {granularity: "word"});
      value = Array.from(words.segment(value), ({segment, isWordLike}) =>
        isWordLike ? `<span>${segment}</span>` : segment).join("");
    }
    return type === "link" || type === "strong" ? `<strong>${value}</strong>` : value;
  }).join("");
}

function comparison(index) {
  const {header, rows} = tables[index];
  if (rows.length !== symbols.length || header.length !== 3) throw Error("Check the chart layout");
  return `<!doctype html><html lang="${index ? "zh" : "en"}"><meta charset="utf-8">
    <style>${style}</style><main><header>
    <b>${index ? "工具对比" : "WORKFLOW COMPARISON"}</b>
    <h1>${titles[index].text}</h1>
    <svg viewBox="0 0 220 88" fill="none" stroke-width="2.5">
      <path stroke="#79baff" d="M8 13h45c32 0 30 31 62 31h93"/>
      <path stroke="#63d8bd" d="M8 75h45c32 0 30-31 62-31"/>
      <path stroke="#ff9a56" d="M115 44h93"/>
      <g fill="#152134" stroke="#79baff"><circle cx="18" cy="13" r="6"/><circle cx="54" cy="13" r="6"/></g>
      <circle cx="40" cy="75" r="6" fill="#152134" stroke="#63d8bd"/>
      <circle cx="115" cy="44" r="8" fill="#152134" stroke="#ff9a56"/>
      <circle cx="202" cy="44" r="15" fill="#ff9a56" opacity=".15"/>
      <circle cx="202" cy="44" r="7" fill="#ff9a56"/>
    </svg></header><table><thead><tr>
    ${header.map((h, i) => `<th>${i === 2 ? brand : ""}${cell(h)}</th>`).join("")}
    </tr></thead><tbody>${rows.map(([task, other, ours], i) => `<tr>
      <td><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"
        stroke-linecap="round" stroke-linejoin="round"><path d="${symbols[i]}"/></svg>${cell(task)}</td>
      <td>${cell(other)}</td><td>${cell(ours)}</td></tr>`).join("")}
    </tbody></table></main></html>`;
}

async function render() {
  // Use software rasterization so the background gradient is stable across reruns.
  const browser = await chromium.launch({channel: process.env.THEME_CHROME_CHANNEL, args: ["--disable-gpu"]});
  try {
    const page = await browser.newPage({viewport: {width: 1200, height: 850}, deviceScaleFactor: 2});
    for (const [index, suffix] of ["", ".zh-CN"].entries()) {
      await page.setContent(comparison(index));
      await page.evaluate(() => document.fonts.ready);
      const overflow = await page.evaluate(() => [...document.querySelectorAll("th,td,h1")]
        .some(node => node.scrollWidth > node.clientWidth || node.clientHeight > 145));
      if (overflow) throw Error("Check the comparison text and fonts before exporting");
      const file = `feature-comparison${suffix}.png`;
      await page.locator("main").screenshot({path: join(root, "docs/screenshots", file)});
      console.log(file);
    }
  } finally {
    await browser.close();
  }
}
render().catch(error => { console.error(error); process.exitCode = 1; });
