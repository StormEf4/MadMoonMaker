// The shell's own view and inspector: the schema form of whatever is shown, at priority 0, so every pointer has one
// (views.js). The middle (the trail, the view, and the field a problem's click marks) and the inspector.
import { html, useEffect, useRef } from "../lib/html.js";
import { get, parent } from "../lib/pointer.js";
import { FormContext, KeyEdit, SchemaForm, summary } from "../forms/index.js";
import { navigate, select, useRouteState, useSelection } from "../nav.js";
import { store, useProject } from "../store.js";
import { Button } from "../ui/index.js";
import { inspectorFor, registerInspector, registerView, viewFor } from "../views.js";
import { adderFor, nodeAt, trail } from "./outline.js";
import { removeThing } from "./tree.js";

function FormView({ ptr }) {
  return html`<${SchemaForm} ptr=${ptr} />`;
}

registerView({ id: "form", priority: 0, match: () => ({}), component: FormView });
registerInspector({ id: "form", priority: 0, match: () => ({}), component: FormView });

export const formContext = { nodeAt: (ptr) => nodeAt(ptr), go: (ptr) => navigate(ptr), inspect: (ptr) => select(ptr),
                             adder: adderFor };

// The field at the route's focus (or the nearest one shown above it), scrolled to and marked
function mark(root, route) {
  let p = route.focus;
  let el = null;
  for (;;) {
    el = root.querySelector(`[data-ptr="${CSS.escape(p)}"]`);
    if (el || p === "" || p === route.ptr) break;
    p = parent(p);
  }
  return [el, p];
}

// The route's focus, scrolled to and marked in a view's body once it shows (a problem's click); the body scrolled to
// its top on another route. The middle's, in both modes
export function useMarkFocus(body, route) {
  useEffect(() => {
    if (route.focus === null) {
      if (body.current) body.current.scrollTop = 0;
      return undefined;
    }
    let tries = 0, raf = 0;
    const tick = () => {
      const root = body.current;
      if (!root) return;
      const [el, p] = mark(root, route);
      if ((!el || p !== route.focus) && tries++ < 12) {
        raf = requestAnimationFrame(tick);  // (sections open as the route reaches them)
        return;
      }
      root.querySelectorAll(".marked").forEach((e) => e.classList.remove("marked"));
      window.editor.marked = el ? el.getAttribute("data-ptr") : null;
      if (!el) return;
      el.classList.add("marked");
      el.scrollIntoView({ block: "center" });
      const input = el.querySelector("input:not([type=hidden]), select, textarea");
      if (input) input.focus({ preventScroll: true });
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [route.seq]);
}

export function Middle() {
  const route = useRouteState();
  const value = useProject((p) => get(p, route.ptr));
  const body = useRef(null);
  useMarkFocus(body, route);
  const found = viewFor(route.ptr);
  const node = route.ptr === "" ? { label: "Project" } : nodeAt(route.ptr);
  const steps = trail(route.ptr);
  const missing = value === undefined && route.ptr !== "" && route.ptr !== "/cutscenes";  // (none yet: the list)
  const View = found && found.entry.component;
  return html`<main class="middle">
    <div class="view-head">
      <nav class="trail" aria-label="where this is">${steps.map((s, i) => html`${i ? html`<span class="sep">/</span>` :
        null}<button type="button" class=${i === steps.length - 1 ? "here" : ""} onClick=${() => navigate(s.ptr)}>
        ${s.label}</button>`)}${node === null && route.ptr ? html`<span class="sep">/</span><span class="here">
        ${summary(value, false) || route.ptr.split("/").pop()}</span>` : null}</nav>
      <div class="view-actions">${/^\/(text|talks|cards)\/[^/]+$/.test(route.ptr) && !missing ? html`<label
        class="rename"><span>name</span><${KeyEdit} key=${route.ptr} ptr=${parent(route.ptr)}
        k=${route.ptr.slice(route.ptr.lastIndexOf("/") + 1).replace(/~1/g, "/").replace(/~0/g, "~")}
        onRenamed=${(p) => navigate(p, { replace: true })} /></label>` : null}
        ${node && node.kind && node.kind !== "group" && !missing ? html`<${Button} small
        icon="trash" title=${"Delete " + node.label} onClick=${() => removeThing(route.ptr, node.kind, node.label)}>
        Delete<//>` : null}</div>
    </div>
    <div class="view-body" ref=${body} data-view=${found ? found.entry.id : ""}>
      ${missing ? html`<div class="empty"><p>There's nothing here now (it was deleted, or moved).</p>
        <${Button} onClick=${() => navigate("")}>Show the project<//></div>` :
        html`<${FormContext.Provider} value=${formContext}><${View} ptr=${route.ptr} params=${found.params} /><//>`}
    </div>
  </main>`;
}

export function Inspector() {
  const sel = useSelection();
  const value = useProject((p) => (sel === null ? undefined : get(p, sel)));
  if (sel === null || value === undefined) return null;
  const found = inspectorFor(sel, value);
  const View = found.entry.component;
  return html`<aside class="inspector" aria-label="the chosen thing">
    <header class="panel-head"><h2>${(nodeAt(sel) || {}).label || summary(value) || sel.split("/").pop()}</h2>
      <${Button} small icon="x" title="Close" onClick=${() => select(null)} /></header>
    <div class="panel-body"><${FormContext.Provider} value=${formContext}><${View} ptr=${sel} value=${value}
      params=${found.params} /><//></div>
  </aside>`;
}

export { store };
