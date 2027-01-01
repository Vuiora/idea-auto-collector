"use strict";

const guideLocales = window.GuideLocales || {};
const languageSelect = document.getElementById("manualLanguage");

function guideLanguage() {
  const current = window.IdeaI18n?.current?.() || "en";
  return guideLocales[current] ? current : "en";
}

function guideTokenHtml(template, node) {
  if (!node) return template;
  const tag = node.tagName.toLowerCase();
  const token = node.dataset.token;
  const value = node.outerHTML;
  let result = template.replaceAll(`{{${token}}}`, value).replaceAll("{{value}}", value).replaceAll("{{tag}}", tag);
  // Keep the source link when a locale uses the product name directly.
  if (token === "wiki" && tag === "a") {
    result = result.replace(/<code>OpenWiki<\/code>/g, value);
  }
  return result;
}

function setGuideLanguage(language) {
  const code = guideLocales[language] ? language : "en";
  const strings = guideLocales[code];
  document.documentElement.lang = window.IdeaI18n?.locale?.(code) || code;
  document.title = strings.metaTitle || "User guide · Idea Auto Collector";
  document.querySelectorAll("[data-copy]").forEach(node => {
    const key = node.dataset.copy;
    if (!Object.prototype.hasOwnProperty.call(strings, key)) return;
    const tokens = [...node.querySelectorAll("[data-token]")];
    let html = String(strings[key]);
    for (const token of tokens) html = guideTokenHtml(html, token);
    node.innerHTML = html;
  });
  if (languageSelect) {
    languageSelect.value = code;
    languageSelect.setAttribute("aria-label", window.IdeaI18n?.label?.(code) || "Language");
  }
}

if (languageSelect && window.IdeaI18n?.bind) {
  window.IdeaI18n.bind(languageSelect, setGuideLanguage);
  languageSelect.hidden = false;
  languageSelect.setAttribute("aria-label", window.IdeaI18n.label?.(guideLanguage()) || "Language");
}
setGuideLanguage(guideLanguage());
