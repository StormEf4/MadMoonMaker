// The icon painter's dev page (icon.html): each item of the items sample in IconPainter; ?item=ID opens one, ?item=new
// one with no icon. window.__icon: {value (the last onChange gave), changes (how many)}.
import { html, render, useState } from "../src/lib/html.js";
import { IconPainter } from "../src/items/icon.js";

const q = new URLSearchParams(location.search);
const project = await (await fetch(q.get("project") || "../../samples/items.json")).json();
const items = [...(project.items || []).map((it) => ({ id: it.id || it.name, name: it.name, icon: it.icon })),
  { id: "new", name: "A new item", icon: undefined }];
window.__icon = { value: undefined, changes: 0 };

const form = (icon) => (typeof icon === "string" ? "game's" : icon ? Object.keys(icon)[0] : "none");

function shortly(v) {
  const s = JSON.stringify(v, null, 1);
  return s === undefined ? "(none)" : s.length > 1800 ? s.slice(0, 1800) + "\u2026" : s;
}

function App() {
  const [all, setAll] = useState(items);
  const [at, setAt] = useState(Math.max(0, items.findIndex((x) => x.id === q.get("item"))));
  const it = all[at];
  const change = (icon) => {
    window.__icon = { value: icon, changes: window.__icon.changes + 1 };
    setAll(all.map((x, i) => (i === at ? { ...x, icon } : x)));
  };
  return html`<div class="page">
    <nav>${all.map((x, i) => html`<button aria-current=${i === at} data-item=${x.id} onClick=${() => setAt(i)}>
      ${x.name} <small>(${form(x.icon)})</small></button>`)}</nav>
    <main>
      <h1>${it.name} <small>(${it.id})</small></h1>
      <${IconPainter} key=${it.id} value=${it.icon} onChange=${change} />
      <pre data-value>${shortly(it.icon)}</pre>
    </main>
  </div>`;
}
const app = document.getElementById("app");
app.textContent = "";
render(html`<${App} />`, app);
