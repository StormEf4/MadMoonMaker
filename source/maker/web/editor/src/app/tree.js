// The left side: the project's tree (app/outline.js), each thing with its problems' count; a click shows it, a
// section's + adds one, a thing's x deletes it (with Undo).
import { html, useState } from "../lib/html.js";
import { parent, under } from "../lib/pointer.js";
import { currentRoute, navigate, useRouteState } from "../nav.js";
import { useProblems } from "../checks.js";
import { store, useProject } from "../store.js";
import { Badge, Button, Icon, toast } from "../ui/index.js";
import { nodeAt, outline } from "./outline.js";

export function removeThing(ptr, kind, label) {
  const route = currentRoute();
  store.remove(ptr, "delete " + label);
  if (under(route.ptr, ptr)) navigate(parent(ptr) === "/scenes/" + ptr.split("/")[2] + "/rooms" ?
    parent(parent(ptr)) : nodeAbove(ptr), { replace: true });
  toast(`Deleted ${kind || "it"} ${label}.`, { action: { label: "Undo", fn: () => store.undo() } });
}

const nodeAbove = (ptr) => {
  let at = parent(ptr);
  while (at !== "" && !nodeAt(at)) at = parent(at);
  return at;
};

function Row({ n, depth, route }) {
  const [open, setOpen] = useState(true);
  const problems = useProblems(n.focus || n.ptr || "\u0000");
  const kids = n.children || [];
  const here = n.focus ? route.focus === n.focus : n.ptr !== null && route.ptr === n.ptr;
  const go = () => {
    if (n.ptr === null) setOpen(!open);
    else navigate(n.ptr, { focus: n.focus || null });
  };
  const add = n.add ? async (e) => {
    e.stopPropagation();
    const ptr = await n.add.fn();
    if (ptr) navigate(ptr, { focus: ptr === "/flags" ? `/flags/${(store.get("/flags") || []).length - 1}` : null });
  } : null;
  const deletable = n.kind && !["group"].includes(n.kind);
  return html`<li class=${"t-node" + (depth === 0 ? " t-section" : "")}>
    <div class=${"t-row" + (here ? " here" : "")} style=${`--depth:${depth}`} data-tree=${n.kind === "group" ? "group:" + n.label : n.focus || (n.ptr !== null ? n.ptr : n.label)}>
      ${kids.length ? html`<button type="button" class=${"t-fold" + (open ? " open" : "")} aria-label="fold"
        aria-expanded=${open} onClick=${() => setOpen(!open)}><${Icon} name="right" size=${11} /></button>` :
        html`<span class="t-fold" />`}
      <button type="button" class="t-go" onClick=${go} title=${n.note || ""}>
        <span class="t-label">${n.label}</span>${n.note && depth > 0 ? html`<span class="t-note">${n.note}</span>` :
        null}${depth === 0 && (n.count ?? kids.length) ? html`<span class="t-count">${n.count ?? kids.length}</span>` :
        null}</button>
      <${Badge} problems=${problems} />
      ${add ? html`<${Button} small icon="plus" class="t-act" title=${n.add.label} onClick=${add} />` : null}
      ${deletable ? html`<${Button} small icon="x" class="t-act t-del" title=${"Delete " + n.label}
        onClick=${(e) => {
          e.stopPropagation();
          removeThing(n.focus || n.ptr, n.kind, n.label);
        }} />` : null}
    </div>
    ${open && kids.length ? html`<ul>${kids.map((k, i) => html`<${Row} key=${(k.focus || k.ptr || k.label) + i} n=${k}
      depth=${depth + 1} route=${route} />`)}</ul>` : null}
  </li>`;
}

export function Tree() {
  const project = useProject();
  const route = useRouteState();
  const sections = outline(project);
  return html`<nav class="tree" aria-label="the project">
    <ul>${sections.map((n) => html`<${Row} key=${n.id} n=${n} depth=${0} route=${route} />`)}</ul>
  </nav>`;
}
