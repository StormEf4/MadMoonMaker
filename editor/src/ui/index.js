// The shared pieces (DESIGN.md, "The contract": ui/): Button, Icon, Panel, Tabs, List, Menu, Canvas (one that follows
// its box's size), toast and Toasts, and Badge (a count of problems). The look is ui/theme.css (CSS variables, light
// and dark).
import { html, useEffect, useLayoutEffect, useReducer, useRef, useState } from "../lib/html.js";

// 16-unit line icons, drawn with the text's colour
const PATHS = {
  undo: "M6 4 2.5 7.5 6 11M3 7.5h6.5a3.5 3.5 0 0 1 0 7H8",
  redo: "M10 4l3.5 3.5L10 11M13 7.5H6.5a3.5 3.5 0 0 0 0 7H8",
  plus: "M8 3v10M3 8h10",
  x: "M4 4l8 8M12 4l-8 8",
  up: "M4 10l4-4 4 4",
  down: "M4 6l4 4 4-4",
  right: "M6 4l4 4-4 4",
  open: "M2 4.5h4l1.5 1.5H14v7H2zM2 6.5h12",
  save: "M3 2.5h8l2.5 2.5v8.5h-11zM5 2.5v3.5h5V2.5M5 13.5V9.5h6v4",
  build: "M8 2l5.5 3v6L8 14l-5.5-3V5zM2.5 5 8 8l5.5-3M8 8v6",
  chip: "M4 4h8v8H4zM6 2v2M10 2v2M6 12v2M10 12v2M2 6h2M2 10h2M12 6h2M12 10h2",
  ok: "M3.5 8.5 6.5 11.5 12.5 4.5",
  warn: "M8 2.5 14 13H2zM8 6.5v3M8 11.2v.3",
  error: "M8 2a6 6 0 1 0 0 12A6 6 0 0 0 8 2zM8 5v3.5M8 10.6v.4",
  trash: "M3 4.5h10M6.5 4.5V3h3v1.5M4.5 4.5l.7 9h5.6l.7-9",
  link: "M7 9l2-2M6 6.5 4.5 8a2 2 0 0 0 2.8 2.8L9 9.3M10 9.5 11.5 8A2 2 0 0 0 8.7 5.2L7 6.7",
  sun: "M8 5.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5zM8 1.5v1.5M8 13v1.5M1.5 8H3M13 8h1.5M3.4 3.4l1 1M11.6 11.6l1 1M3.4 12.6l1-1M11.6 4.4l1-1",
  moon: "M12.5 9.5A5 5 0 0 1 6.5 3.5a5 5 0 1 0 6 6z",
  inspect: "M7 2.5a4.5 4.5 0 1 0 0 9 4.5 4.5 0 0 0 0-9zM10.3 10.3 13.5 13.5",
  copy: "M5.5 5.5h7v7h-7zM3.5 10.5v-7h7",
  dot: "M8 6a2 2 0 1 0 0 4 2 2 0 0 0 0-4z",
  panel: "M2 3h12v10H2zM2 10h12",
};

export function Icon({ name, size = 16, title }) {
  return html`<svg class="icon" width=${size} height=${size} viewBox="0 0 16 16" aria-hidden=${title ? null : "true"}
    role=${title ? "img" : null}>${title ? html`<title>${title}</title>` : null}<path d=${PATHS[name] || PATHS.dot}
    /></svg>`;
}

export function Button({ kind = "plain", icon, small, children, class: cls = "", ...rest }) {
  return html`<button type="button" class=${`btn btn-${kind}${small ? " btn-s" : ""}${children ? "" : " btn-icon"} ${cls}`}
    ...${rest}>${icon ? html`<${Icon} name=${icon} />` : null}${children ? html`<span>${children}</span>` : null}</button>`;
}

export function Panel({ title, actions, children, class: cls = "" }) {
  return html`<section class=${"panel " + cls}>
    ${title || actions ? html`<header class="panel-head"><h2>${title}</h2><div class="panel-actions">${actions}</div>
      </header>` : null}
    <div class="panel-body">${children}</div>
  </section>`;
}

export function Tabs({ tabs, value, onChange }) {
  return html`<div class="tabs" role="tablist">${tabs.map((t) => html`<button type="button" role="tab"
    class=${"tab" + (t.id === value ? " on" : "")} aria-selected=${t.id === value} data-tab=${t.id}
    onClick=${() => onChange(t.id)}>${t.label}${t.badge ? html` <span class="tab-badge">${t.badge}</span>` : null}
    </button>`)}</div>`;
}

// A list to choose from: items are {id, label, note}; the arrow keys move the choice, Enter or a click picks it
export function List({ items, value, onPick, label }) {
  const keys = (e) => {
    const i = items.findIndex((it) => it.id === value);
    const step = e.key === "ArrowDown" ? 1 : e.key === "ArrowUp" ? -1 : 0;
    if (!step || !items.length) return;
    e.preventDefault();
    onPick(items[Math.max(0, Math.min(items.length - 1, i + step))].id);
  };
  return html`<ul class="list" role="listbox" tabindex="0" aria-label=${label} onKeyDown=${keys}>${items.map((it) =>
    html`<li key=${it.id} role="option" aria-selected=${it.id === value} class=${it.id === value ? "on" : ""}
      onClick=${() => onPick(it.id)}><span class="list-label">${it.label}</span>${it.note ? html`<span
      class="list-note">${it.note}</span>` : null}</li>`)}</ul>`;
}

// A count of errors and warnings, coloured by the worst
export function Badge({ problems }) {
  if (!problems || !problems.length) return null;
  const errors = problems.filter((d) => d.level === "error").length;
  const warnings = problems.length - errors;
  return html`<span class=${"badge " + (errors ? "b-error" : "b-warn")}
    title=${[errors && errors + " error" + (errors > 1 ? "s" : ""), warnings && warnings + " warning" +
    (warnings > 1 ? "s" : "")].filter(Boolean).join(", ")}>${errors || warnings}</span>`;
}

// A drop-down of actions: items are {label, onClick, hint, disabled} (null: a divider)
export function Menu({ label, icon, items, align = "left", title, id }) {
  const [open, setOpen] = useState(false);
  const box = useRef(null);
  useEffect(() => {
    if (!open) return undefined;
    const away = (e) => {
      if (box.current && !box.current.contains(e.target)) setOpen(false);
    };
    const esc = (e) => e.key === "Escape" && setOpen(false);
    document.addEventListener("pointerdown", away);
    document.addEventListener("keydown", esc);
    return () => {
      document.removeEventListener("pointerdown", away);
      document.removeEventListener("keydown", esc);
    };
  }, [open]);
  return html`<div class="menu" ref=${box}>
    <${Button} icon=${icon} onClick=${() => setOpen(!open)} aria-expanded=${open} title=${title} id=${id}>${label}<//>
    ${open ? html`<div class=${"menu-list " + align} role="menu">${items.map((it, i) => (it === null ?
      html`<hr key=${i} />` : html`<button key=${i} type="button" role="menuitem" disabled=${it.disabled}
        data-item=${it.id || it.label} onClick=${() => {
          setOpen(false);
          it.onClick();
        }}><span>${it.label}</span>${it.hint ? html`<small>${it.hint}</small>` : null}</button>`))}</div>` : null}
  </div>`;
}

// A canvas that follows its box's size (and the screen's pixel ratio): draw(ctx, width, height) on each change
export function Canvas({ draw, class: cls = "" }) {
  const ref = useRef(null);
  const [size, setSize] = useState([0, 0]);
  useLayoutEffect(() => {
    const el = ref.current.parentElement;
    const ro = new ResizeObserver(() => setSize([el.clientWidth, el.clientHeight]));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  useEffect(() => {
    const c = ref.current;
    const dpr = window.devicePixelRatio || 1;
    c.width = Math.max(1, Math.round(size[0] * dpr));
    c.height = Math.max(1, Math.round(size[1] * dpr));
    const ctx = c.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    if (draw && size[0] && size[1]) draw(ctx, size[0], size[1]);
  });
  return html`<canvas ref=${ref} class=${"canvas " + cls} style=${`width:${size[0]}px;height:${size[1]}px`} />`;
}

// Toasts: a line at the bottom for a while, with an action (Undo)
const toasts = [];
const toastListeners = new Set();
let toastId = 0;

export function toast(text, { action = null, ms = 6000, kind = "info" } = {}) {
  const t = { id: ++toastId, text, action, kind };
  toasts.push(t);
  toastListeners.forEach((fn) => fn());
  setTimeout(() => dismiss(t.id), ms);
  return t.id;
}

function dismiss(id) {
  const i = toasts.findIndex((t) => t.id === id);
  if (i !== -1) toasts.splice(i, 1);
  toastListeners.forEach((fn) => fn());
}

// A toast taken down before its time (by toast()'s id: its offer no longer stands)
export function dismissToast(id) {
  if (id) dismiss(id);
}

export function Toasts() {
  const [, force] = useReducer((n) => n + 1, 0);
  useLayoutEffect(() => {
    toastListeners.add(force);
    return () => toastListeners.delete(force);
  }, []);
  return html`<div class="toasts" aria-live="polite">${toasts.map((t) => html`<div key=${t.id}
    class=${"toast t-" + t.kind}><span>${t.text}</span>${t.action ? html`<button type="button" onClick=${() => {
      dismiss(t.id);
      t.action.fn();
    }}>${t.action.label}</button>` : null}</div>`)}</div>`;
}
