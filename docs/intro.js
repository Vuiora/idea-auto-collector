"use strict";

(() => {
  const dialog = document.querySelector("#intro");
  if (!dialog?.showModal || !dialog.animate || typeof localize !== "function") return;
  const find = selector => dialog.querySelector(selector);
  const replay = document.querySelector("#replay-intro");
  const board = document.querySelector(".stage .instrument");
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  const sessionKey = "iac.home.intro";
  const ease = "cubic-bezier(.22,.72,.18,1)";
  const glide = "cubic-bezier(.68,0,.23,1)";
  let preview;
  let timeout;

  function animate(node, frames, delay, duration, easing = ease, fill = "both") {
    return node.animate(frames, { delay, duration, easing, fill });
  }

  function appear(node, start, duration = 450) {
    animate(node, [
      { opacity: 0, transform: "translateY(15px) scale(.94)" },
      { opacity: 1, transform: "translateY(0) scale(1)" }
    ], start, duration);
  }

  function fade(node, start, duration) {
    animate(node, [{ opacity: 1 }, { opacity: 0 }], start, duration, "ease-in-out", "forwards");
  }

  function center(node) {
    const { x, y, width, height } = node.getBoundingClientRect();
    return { x: x + width / 2, y: y + height / 2, width, height };
  }

  // Draw both bundles from the viewport edges to the ends of the wordmark.
  function illuminate() {
    const mark = find(".intro-mark");
    const from = center(mark);
    const to = center(document.querySelector("header .brand"));
    const traces = find(".intro-traces");
    const reach = Math.min(140, from.y * .32);
    for (const side of [-1, 1]) {
      const end = from.x + side * (from.width / 2 + 4);
      const start = from.x * (1 + side);
      const bend = Math.min(160, Math.abs(start - end) * .66);
      for (let i = -2; i <= 2; i++) {
        const y = from.y + i * reach / 2;
        const finish = from.y + i * from.height * .071;
        const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
        path.setAttribute("d", `M${start} ${y} C${start - side * bend} ${y} ${end + side * bend} ${finish} ${end} ${finish}`);
        path.setAttribute("stroke", side < 0 ? "#14bda2" : "#9082ea");
        path.setAttribute("stroke-width", i ? 1.25 : 2.5);
        path.setAttribute("opacity", 1 - .24 * Math.abs(i));
        path.setAttribute("pathLength", "1");
        traces.append(path);
        animate(path, [
          { strokeDashoffset: 1 }, { strokeDashoffset: 0, offset: .36 },
          { strokeDashoffset: 0, offset: .68 }, { strokeDashoffset: -1 }
        ], Math.abs(i) * 52, 1140, "linear");
      }
    }
    fade(traces, 1060, 190);
    animate(mark.querySelector("img"), [
      { opacity: .08, transform: "scale(.75)" },
      { opacity: 1, transform: "scale(1.07)" },
      { opacity: 1, transform: "scale(1)" }
    ], 150, 720);
    animate(mark.querySelector("span"), { backgroundPosition: ["89% 0", "0% 0"] }, 265, 800, "ease-in-out");
    animate(mark, [
      { transform: "none" },
      { transform: `translate(${to.x - from.x}px,${to.y - from.y}px) scale(${to.width / from.width})` }
    ], 1120, 770, glide);
  }

  // Use the localized board itself as the storyboard, including mobile lane positions.
  function prepare() {
    const rect = board.getBoundingClientRect();
    preview = board.cloneNode(true);
    preview.inert = true;
    preview.querySelector("#timeline").remove();
    preview.querySelector("#board").removeAttribute("id");
    preview.querySelectorAll("[data-mode]").forEach(node => node.removeAttribute("data-mode"));
    Object.assign(preview.style, {
      position: "absolute", left: rect.left + "px", top: rect.top + "px", width: rect.width + "px"
    });
    find(".intro-stage").append(preview);
    find(".intro-idea b").textContent = board.querySelector(".example-title b").textContent;
    const totals = board.querySelectorAll(".board-foot > span");
    const sources = dialog.querySelectorAll(".source-name span");
    sources.forEach((item, index) => { item.textContent = totals[index].textContent; });
    const pairs = [...preview.querySelectorAll(".ticket")].map(ticket => {
      const chip = ticket.querySelector("strong").cloneNode(true);
      find(ticket.hasAttribute("data-paper") ? ".papers .matches" : ".projects .matches").append(chip);
      return { ticket, chip };
    });

    const height = dialog.clientHeight;
    const map = find(".intro-map");
    // Leave room for the brand and captions on short landscape screens.
    const fit = h => Math.min(1, Math.max(.35, (height - 155) / h));
    const mapScale = fit(map.offsetHeight);
    map.style.transform = `scale(${mapScale})`;
    const origin = center(preview);
    const scale = fit(origin.height);
    const dy = height / 2 - origin.y;
    const moves = pairs.map(({ ticket, chip }) => {
      const src = center(chip);
      const icon = chip.querySelector(".icon");
      const dest = center(ticket.querySelector("strong .icon"));
      const x = origin.x + (dest.x - origin.x) * scale - src.x;
      const y = origin.y + dy + (dest.y - origin.y) * scale - src.y;
      return {
        ticket, chip, icon, x: x / mapScale, y: y / mapScale,
        inset: Math.max(0, (src.width - src.height) / (2 * mapScale)),
        shift: (src.x - center(icon).x) / mapScale
      };
    });
    // Let projects travel to the upper slots before papers sweep across below them.
    moves.sort((a, b) => a.ticket.hasAttribute("data-paper") - b.ticket.hasAttribute("data-paper"));
    return { moves, dy, scale };
  }

  function connect() {
    appear(find(".intro-idea"), 1440, 540);
    dialog.querySelectorAll(".intro-fork path").forEach((node, i) => {
      const start = 1830 + i * 85;
      animate(node, { strokeDashoffset: [1, 0] }, start, 600, "ease-in-out");
      const spark = node.cloneNode(false);
      spark.classList.add("spark");
      node.after(spark);
      animate(spark, [
        { strokeDashoffset: 0, opacity: 0 },
        { opacity: 1, offset: .15 },
        { opacity: 1, offset: .85 },
        { strokeDashoffset: -1, opacity: 0 }
      ], start, 650, "ease-in-out");
    });
    dialog.querySelectorAll(".source-name").forEach((node, i) => appear(node, 2230 + i * 110));
    dialog.querySelectorAll(".matches").forEach(group => {
      [...group.children].forEach((chip, i) => appear(chip, 2500 + i * 115));
    });
    dialog.querySelectorAll(".intro-idea, .intro-fork, .source-name").forEach(node => fade(node, 3680, 480));
  }

  function assemble({ moves, dy, scale }) {
    animate(preview, { opacity: [0, 1] }, 3900, 730);
    moves.forEach(({ ticket, chip, icon, x, y, inset, shift }, index) => {
      const start = 3730 + index * 80;
      // Collapse the label around its icon, then open the card at that same icon.
      animate(chip, { color: ["var(--ink)", "transparent"] }, start, 100);
      animate(chip, [
        { clipPath: "inset(0 0 round .8em)" },
        { clipPath: `inset(0 ${inset}px round 2em)` }
      ], start + 70, 255, ease, "forwards");
      animate(icon, [
        { transform: "none" },
        { transform: `translateX(${shift}px) scale(1.22)` }
      ], start + 70, 255);
      animate(chip, [
        { transform: "none" },
        { transform: `translate(${x}px,${y}px) scale(.66)` }
      ], start + 210, 590, glide, "forwards");
      fade(chip, start + 715, 125);
      ticket.style.transformOrigin = "1.45em 1.45em";
      animate(ticket, [
        { transform: "scale(.58)", opacity: 0 },
        { transform: "scale(1.025)", opacity: 1, offset: .7 },
        { transform: "none", opacity: 1 }
      ], start + 720, 370);
    });
    animate(preview, [
      { transform: `translateY(${dy}px) scale(${scale})` },
      { transform: "none" }
    ], 5460, 960, glide);
    fade(find(".intro-progress"), 5520, 300);
    fade(find("#skip-intro"), 5620, 300);
    fade(find(".intro-sky"), 5750, 650);
    fade(find(".intro-mark"), 5820, 420);
  }

  function finish() {
    if (dialog.hidden) return;
    clearTimeout(timeout);
    dialog.getAnimations({ subtree: true }).forEach(animation => animation.cancel());
    dialog.close();
    dialog.hidden = true;
    preview?.remove();
    find(".intro-traces").replaceChildren();
    dialog.querySelectorAll(".spark").forEach(node => node.remove());
    dialog.querySelectorAll(".matches").forEach(node => node.replaceChildren());
  }

  function play() {
    if (!dialog.hidden) return;
    if (document.querySelector("#board").hidden) document.querySelector('[data-mode="board"]').click();
    window.scrollTo({ top: 0, behavior: "instant" });
    try {
      dialog.hidden = false;
      dialog.showModal();
      const layout = prepare();
      illuminate();
      connect();
      assemble(layout);
      const captions = dialog.querySelectorAll(".intro-progress span");
      [1230, 2310, 3960].forEach((start, i) => appear(captions[i], start, 320));
      fade(captions[0], 2070, 235);
      fade(captions[1], 3700, 250);
      timeout = setTimeout(finish, 6550);
    } catch (error) {
      finish();
      console.warn("Could not play the homepage intro", error);
    }
  }

  find("#skip-intro").addEventListener("click", finish);
  dialog.addEventListener("cancel", event => { event.preventDefault(); finish(); });
  window.addEventListener("resize", finish);
  window.addEventListener("pagehide", finish);
  motion.addEventListener("change", finish);
  replay.hidden = false;
  replay.addEventListener("click", play);
  if (motion.matches || location.hash || window.scrollY > 0) return;
  const force = new URLSearchParams(location.search).get("intro") === "1";
  try {
    if (!force && sessionStorage.getItem(sessionKey)) return;
    sessionStorage.setItem(sessionKey, "seen");
  } catch { /* Private tabs may disable storage. */ }
  play();
})();
