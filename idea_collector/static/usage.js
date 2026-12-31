"use strict";
const languages=["zh","en"];
const languageButton=document.getElementById("manualLanguage");
const tocLinks=[...document.querySelectorAll(".manualToc a")];
function selectedLanguage(){
  try { return localStorage.getItem("ideaCollector.language")==="en"?"en":"zh"; }
  catch { return "zh"; }
}
function setLanguage(language,persist=true){
  if(!languages.includes(language)) language="zh";
  document.documentElement.lang=language==="zh"?"zh-CN":"en";
  document.querySelectorAll("[data-language]").forEach(node=>{
    node.hidden=node.dataset.language!==language;
  });
  document.querySelectorAll("[data-zh]").forEach(node=>{
    if(node.dataset.language) return;
    const english=node.dataset.english||node.textContent;
    node.dataset.english=english;
    node.textContent=language==="zh"?node.dataset.zh:english;
  });
  tocLinks.forEach(link=>{
    const href=language==="en" ? (link.dataset.enHref||link.getAttribute("href")) : link.dataset.zhHref;
    if(href) link.setAttribute("href",href);
  });
  languageButton.textContent=language==="zh"?"English":"中文";
  languageButton.setAttribute("aria-label",language==="zh"?"Switch to English":"切换为中文");
  if(persist) try { localStorage.setItem("ideaCollector.language",language); } catch {}
}
languageButton.addEventListener("click",()=>setLanguage(selectedLanguage()==="zh"?"en":"zh"));
setLanguage(selectedLanguage(),false);
