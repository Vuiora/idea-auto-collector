"use strict";

const $ = selector => document.querySelector(selector);
const $$ = selector => [...document.querySelectorAll(selector)];
const paths = {
  replay: "M3 10a9 9 0 1 1 2 8M3 4v6h6M10 8.5v7l6-3.5z",
  skip: "M5 4v16l11-8zM19 4v16",
  arrow: "M5 19 19 5M6 5h13v13",
  menu: "M3 6h18M3 12h18M3 18h18",
  github: "M9 22v-3c-4 1-4-2-6-2m12 5v-4c0-1.2-.4-2-1-2.4 3.2-.4 6.4-1.6 6.4-6.2 0-1.4-.5-2.5-1.5-3.5.3-1 .3-2.5-.1-3.7-1.4.1-2.8.8-4.1 1.6a12 12 0 0 0-5.5 0C8 3 6.5 2.3 5.2 2.2c-.4 1.2-.4 2.7-.1 3.7-1 1-1.5 2.1-1.5 3.5 0 4.6 3.2 5.8 6.4 6.2-.6.4-1 1.2-1 2.4v1",
  download: "M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",
  idea: "M9 18h6m-5 3.5h4M8 15c0-2-3-3-3-7a7 7 0 0 1 14 0c0 4-3 5-3 7ZM12 15v-4m-2-2 2 2 2-2",
  paper: "M6 3h8l5 5v13H5V3Zm8 0v6h5M8 13h8m-8 4h5",
  star: "m12 2 3 6.5 7 1-5 5 1.3 7-6.3-3.4-6.3 3.4 1.3-7-5-5 7-1Z",
  board: "M3 4h18v16H3zM9 4v16M15 4v16M6 8v5M12 8v2M18 8v4",
  time: "M4 4v16h16M8 7h6m-4 4h10M8 15h4",
  tag: "M3 3h9l9 9-9 9-9-9ZM7 7h1v1H7z",
  check: "m5 12 4 4L19 6",
  branch: "M7 8v8m0-8a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5Zm0 13a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5Zm10-13a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5Zm0 0v2c0 4-10 2-10 6",
  windows: "M2 2h9v9H2zM13 2h9v9h-9zM2 13h9v9H2zM13 13h9v9h-9z",
  macos: "M17.2 12.7c0-2 1.1-3.6 2.7-4.6-1-1.5-2.7-2.2-4.4-2.2-1.6 0-2.8.9-3.6.9-.9 0-2.2-.9-3.6-.9-3.6 0-6.1 3.3-5.6 7.5.4 3.1 2.9 8.6 5.5 8.6 1.3 0 2.1-.8 3.7-.8s2.4.8 3.7.8c1.9 0 4-3.5 4.8-5.2-2-.7-3.2-2.1-3.2-4.1ZM16.4 1c-2.8.2-4.8 2.5-4.7 4.8 2.6 0 4.8-2.3 4.7-4.8Z",
  linux: "M3 4h18v16H3ZM6 9l3 3-3 3m6 0h5"
};
function icon(key) {
  const solid = key === "windows" || key === "macos";
  return '<svg class="icon" aria-hidden="true" viewBox="0 0 24 24" fill="' + (solid ? "currentColor" : "none") +
    '" stroke="currentColor" stroke-width="' + (solid ? "0" : "1.75") +
    '" stroke-linejoin="round" stroke-linecap="round"><path d="' + paths[key] + '"/></svg>';
}
$$("[data-icon]").forEach(node => { node.outerHTML = icon(node.dataset.icon); });
const copy = $$("[data-zh]").map(node => [node, node.textContent]);
const preview = [
  ["capture", "Start with a question.", "从你的问题开始。", $("#feature-text").textContent, $("#feature-text").dataset.zh,
   "Idea form with a weekly release digest and suggested keywords", "录入 GitHub 版本周报的需求和检索关键词"],
  ["kanban", "Decide what to try next.", "决定下一步试什么。",
   "See which idea led you to a repository. Move its card from research to validation when you’re ready to test it. The stage records your decision, independent of the project’s release cycle.",
   "打开仓库卡片，回看当初关注它的原因。准备动手时，把它从「调研中」拖到「验证中」。仓库发布了新版本，你的跟进阶段仍由自己决定。",
   "Four repositories on a Kanban board, from To assess to Adopted", "四个仓库分别处于待评估、调研中、验证中和已采纳阶段"],
  ["timeline", "Check what actually shipped.", "确认功能何时发布。",
   "A commit can land weeks before a release. Check both on the timeline, then follow the source link to see exactly what changed.",
   "代码合并后，可能还要几周才会发版。在时间轴上对照提交和发布记录，点开原始链接核实具体变化。",
   "Timeline of commits and releases", "仓库提交和版本发布时间轴"]
];
let current = 0;
let zh = /^zh/i.test(navigator.language);
try {
  const pref = new URLSearchParams(location.search).get("lang") || localStorage.getItem("iac.home.language");
  if (pref) zh = pref.startsWith("zh");
} catch {}
function showShot(index) {
  current = index;
  const item = preview[index];
  $("#feature-title").textContent = item[zh ? 2 : 1];
  $("#feature-text").textContent = item[zh ? 4 : 3];
  const src = `screenshots/home-${item[0]}-${zh ? "zh" : "en"}.png`;
  $("#feature-image").src = src;
  $(".screenshot").href = src;
  $("#feature-image").alt = item[zh ? 6 : 5];
  $$("[data-shot]").forEach((button, i) => button.setAttribute("aria-pressed", i === index));
}
$$("[data-shot]").forEach(button => button.onclick = () => showShot(+button.dataset.shot));
function sizeTimeline() {
  if (!$("#board").hidden) $("#timeline").style.height = $("#board").offsetHeight + "px";
}
$$("[data-mode]").forEach(button => button.onclick = () => {
  sizeTimeline();
  const board = button.dataset.mode === "board";
  $("#board").hidden = !board;
  $("#timeline").hidden = board;
  $$("[data-mode]").forEach(item => item.setAttribute("aria-pressed", item === button));
});
window.addEventListener("resize", () => { $("#timeline").style.height = ""; sizeTimeline(); });
const menu = $(".mobile");
function menuState(open) {
  $("#nav").classList.toggle("open", open);
  menu.setAttribute("aria-expanded", open);
}
menu.onclick = () => menuState(!$("#nav").classList.contains("open"));
document.addEventListener("click", e => { if (!menu.contains(e.target)) menuState(false); });
document.addEventListener("keydown", e => {
  if (e.key === "Escape" && $("#nav").classList.contains("open")) { menuState(false); menu.focus(); }
});

const tracks = $("video").textTracks;
const subs = $("#subtitles select");
function setSubtitle(value) {
  for (const track of Array.from(tracks)) track.mode = track.language === value ? "showing" : "disabled";
  subs.value = value;
}
if (tracks?.length) {
  $("#subtitles").hidden = false;
  subs.onchange = () => setSubtitle(subs.value);
  tracks.addEventListener("change", () => {
    subs.value = Array.from(tracks).find(track => track.mode === "showing")?.language || "";
  });
}
const device = navigator.userAgentData?.platform || navigator.platform || "";
const mobile = /Android|iPhone|iPad|iPod/i.test(navigator.userAgent) ||
  (/Mac/.test(device) && navigator.maxTouchPoints > 1);
const os = mobile ? null : /Win/i.test(device) ? "Windows" : /Mac/i.test(device) ? "macOS" : /Linux/i.test(device) ? "Linux" : null;
const primary = $("#primary");
if (os) {
  primary.querySelector("svg").outerHTML = icon(os.toLowerCase());
  // When CPU architecture is unknown, keep the platform choices one click away.
  if (navigator.userAgentData?.getHighEntropyValues) {
    navigator.userAgentData.getHighEntropyValues(["architecture","bitness"]).then(({architecture,bitness}) => {
      if (bitness !== "64" || !["arm","x86"].includes(architecture)) return;
      const arch = architecture === "arm" ? "arm64" : "x64";
      primary.href = document.getElementById(os.toLowerCase()).querySelector('[data-arch="' + arch + '"]').href;
    }).catch(() => {});
  }
}
function localize() {
  document.documentElement.lang = zh ? "zh-CN" : "en";
  document.title = zh ? "Idea Auto Collector · 灵感收集器" : "Idea Auto Collector · Find projects and papers for your ideas";
  copy.forEach(([node,en]) => { node.textContent = zh ? node.dataset.zh : en; });
  const language = $("#language");
  language.textContent = zh ? "EN" : "中文";
  language.lang = zh ? "en" : "zh-CN";
  language.setAttribute("aria-label", zh ? "Switch to English" : "切换到中文");
  menu.setAttribute("aria-label", zh ? "导航菜单" : "Navigation menu");
  $("[data-guide]").href = "https://github.com/Vuiora/idea-auto-collector" + (zh ? "/blob/main/README.zh-CN.md#手动设置" : "#manual-setup");
  if (os) primary.querySelector("span").textContent = zh ? "下载 " + os + " 版" : "Download for " + os;
  showShot(current);
  if (tracks?.length) setSubtitle(zh ? "zh-CN" : "en");
  sizeTimeline();
}
$("#language").onclick = () => {
  zh = !zh;
  const url = new URL(location.href);
  if (url.searchParams.has("lang")) {
    url.searchParams.set("lang", zh ? "zh" : "en");
    history.replaceState(null, "", url);
  }
  try { localStorage.setItem("iac.home.language", zh ? "zh" : "en"); } catch {}
  localize();
};
localize();
