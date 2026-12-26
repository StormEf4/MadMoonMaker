// MadMoonMaker's site (maker/web/make-site.py): its pictures, the editor's own drawings, each put where a page names
// one (<span class="art" data-art="tour:chest">): the editor's art registry (editor/src/ui/art.js) with every lane's
// art.js that registers into it (LANES, written in by make-site.py from the editor's folder, never listed by hand). A
// name the registry hasn't is marked (.missing) and counted, for the site's test. And on a narrow window the manual's
// contents start folded, so the page comes first.
const editor = new URL("./editor/src/", import.meta.url);
const LANES = ["boss/art.js", "cutscenes/art.js", "easy/art.js", "items/art.js", "models/art.js", "people/art.js", "play/art.js", "props/art.js", "rooms/art.js", "text/art.js", "wires/art.js"];

async function draw() {
  await Promise.all(LANES.map((lane) => import(new URL(lane, editor).href)));
  const { artSvg } = await import(new URL("ui/art.js", editor).href);
  const missing = [];
  for (const el of document.querySelectorAll("[data-art]")) {
    const svg = artSvg(el.dataset.art);
    if (svg) {
      el.innerHTML = svg;
      el.classList.add("drawn");
    } else {
      el.classList.add("missing");
      missing.push(el.dataset.art);
    }
  }
  return missing;
}

const toc = document.querySelector(".toc details");
if (toc && window.matchMedia("(max-width: 900px)").matches) toc.open = false;

window.site = { art: "drawing", missing: [] };
draw().then((missing) => {
  window.site.missing = missing;
  window.site.art = "drawn";
}, (e) => {
  window.site.art = "failed: " + (e && e.message ? e.message : e);
});
