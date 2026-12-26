// The shared pieces (DESIGN.md, "The contract": ui/): Button, Icon, Panel, Tabs, List, Menu, Canvas (one that follows
// its box's size), toast and Toasts, and Badge (a count of problems). The look is ui/theme.css (CSS variables, light
// and dark).
import { html, useEffect, useLayoutEffect, useReducer, useRef, useState } from "../lib/html.js";
import { store } from "../store.js";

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
  play: "M5 3.2v9.6l7.6-4.8z",
  caret: "M5 6.5l3 3 3-3",
  flag: "M4.5 14V2.5M4.5 3h7.5l-2 2.75 2 2.75H4.5",
};

// The game's own pictures in their place, while the editor wears a game's look (look/look.js): {name: {url, ink}}
let glyphs = {};
let letters = "";
export function setGlyphs(them, family = "") {
  glyphs = them;
  letters = family ? `"${family}", ` : "";
}

// The letters a canvas or a measure is written in ("600 12px " + canvasFont()): the page's own
export const canvasFont = () => letters + "system-ui, sans-serif";

export function Icon({ name, size = 16, title }) {
  const g = glyphs[name];
  if (g) {
    const box = { width: `${size}px`, height: `${size}px` };
    const mask = `url(${g.url}) center / contain no-repeat`;
    return html`<span class=${"icon icon-game" + (g.ink ? "" : " icon-pic")} role=${title ? "img" : null} title=${title}
      aria-label=${title} aria-hidden=${title ? null : "true"} style=${g.ink ? { ...box, background: "currentColor",
      WebkitMask: mask, mask } : { ...box, background: mask }}></span>`;
  }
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

// The arrow keys in an open menu (on its list's onKeyDown): Up and Down, Home and End move between its items (its
// [role=menuitem] buttons, and any other control marked data-menu-stop); Tab leaves it as anywhere else
export function menuKeys(e) {
  const step = { ArrowDown: 1, ArrowUp: -1, Home: "first", End: "last" }[e.key];
  if (!step) return;
  const items = [...e.currentTarget.querySelectorAll("[role=menuitem], [data-menu-stop]")].filter((b) => !b.disabled);
  if (!items.length) return;
  e.preventDefault();
  const i = items.indexOf(document.activeElement);
  const n = items.length;
  const to = step === "first" ? 0 : step === "last" ? n - 1 : i < 0 ? (step > 0 ? 0 : n - 1) : (i + step + n) % n;
  items[to].focus();
}

// A menu's open and shut, shared by every drop-down: a click away or Escape shuts it (Escape gives the focus back to
// its button), and opened from the keyboard its first item takes the focus. Returns [open, toggle, shut, box, list]:
// the box holds the button and the list, the list gets onKeyDown={menuKeys}
export function useMenu() {
  const [open, setOpen] = useState(false);
  const box = useRef(null);
  const list = useRef(null);
  const byKey = useRef(false);
  useEffect(() => {
    if (!open) return undefined;
    const away = (e) => {
      if (box.current && !box.current.contains(e.target)) setOpen(false);
    };
    const esc = (e) => {
      if (e.key !== "Escape") return;
      setOpen(false);
      const b = box.current && box.current.querySelector("[aria-haspopup], [aria-expanded]");
      if (b && box.current.contains(document.activeElement)) b.focus();
    };
    document.addEventListener("pointerdown", away);
    document.addEventListener("keydown", esc);
    if (byKey.current && list.current) {
      const first = list.current.querySelector("[role=menuitem]:not(:disabled), [data-menu-stop]:not(:disabled)");
      if (first) first.focus();
    }
    return () => {
      document.removeEventListener("pointerdown", away);
      document.removeEventListener("keydown", esc);
    };
  }, [open]);
  const toggle = (e) => {
    byKey.current = !!e && e.detail === 0;  // (a click's detail is 0 when Enter or Space pressed the button)
    setOpen(!open);
  };
  return [open, toggle, () => setOpen(false), box, list];
}

// A drop-down of actions: items are {label, onClick, hint, disabled} (null: a divider). `kind` is its button's (plain,
// primary, or play: the accent's outline), `caret` a small chevron after its label
export function Menu({ label, icon, items, align = "left", title, id, kind = "plain", caret = false }) {
  const [open, toggle, shut, box, list] = useMenu();
  return html`<div class="menu" ref=${box}>
    <${Button} kind=${kind} icon=${icon} onClick=${toggle} aria-expanded=${open} aria-haspopup="menu" title=${title}
      id=${id} class=${caret ? "btn-caret" : ""}>${label}${caret ? html`<${Icon} name="caret" size=${14} />` : null}<//>
    ${open ? html`<div class=${"menu-list " + align} role="menu" ref=${list} onKeyDown=${menuKeys}>${items.map((it, i) =>
      (it === null ? html`<hr key=${i} />` : html`<button key=${i} type="button" role="menuitem" disabled=${it.disabled}
        data-item=${it.id || it.label} onClick=${() => {
          shut();
          it.onClick();
        }}>${it.icon ? html`<${Icon} name=${it.icon} />` : null}<span class="menu-words"><span>${it.label}</span>${
          it.hint ? html`<small>${it.hint}</small>` : null}</span></button>`))}</div>` : null}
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

// Toasts: a line at the bottom for a while, with an action. One called Undo is of the project's last step (shown once
// that's made), so the next step takes it down: it would undo that one
const toasts = [];
const toastListeners = new Set();
let toastId = 0;

export function toast(text, { action = null, ms = 6000, kind = "info" } = {}) {
  const t = { id: ++toastId, text, action, kind };
  toasts.push(t);
  toastListeners.forEach((fn) => fn());
  setTimeout(() => dismiss(t.id), ms);
  if (action && action.label === "Undo") t.off = store.subscribe(() => dismiss(t.id));
  return t.id;
}

function dismiss(id) {
  const i = toasts.findIndex((t) => t.id === id);
  if (i === -1) return;
  const [t] = toasts.splice(i, 1);
  if (t.off) t.off();
  toastListeners.forEach((fn) => fn());
}

// A toast taken down before its time (by toast()'s id: its offer no longer stands)
export function dismissToast(id) {
  if (id) dismiss(id);
}

// Where toasts show: at the foot of the window (above the room strip, or advanced mode's bottom panel), unless the
// view shown has a home for them, an element marked data-toast-home (the room views' line of words): then they sit
// on it, from its left, as wide as it is at most, and cover nothing the view keeps outside it; with a dialog open, at
// the window's foot, over it. Followed every frame a toast shows (a view changed, the window sized).
function placeToasts(el) {
  // (not under a dialog, which is over all of the view)
  const home = document.querySelector(".ez-backdrop:not(.ui-leaving)") ? null :
    [...document.querySelectorAll("[data-toast-home]")].find((h) => h.offsetWidth > 160 && h.offsetHeight);
  let style = "";
  if (home && el.lastElementChild) {
    const r = home.getBoundingClientRect(), th = el.lastElementChild.offsetHeight;
    const bottom = Math.max(0, window.innerHeight - r.bottom + Math.max(0, (r.height - th) / 2));
    style = `left:${Math.round(r.left)}px;bottom:${Math.round(bottom)}px;max-width:${Math.round(r.width)}px`;
  }
  // (the home's own words wait while a toast is on them)
  document.querySelectorAll("[data-toast-home]").forEach((h) => h.toggleAttribute("data-toasted", h === home && !!style));
  if (el.getAttribute("style") !== (style || null)) {
    if (style) el.setAttribute("style", style);
    else el.removeAttribute("style");
  }
  el.classList.toggle("homed", !!style);
}

export function Toasts() {
  const [, force] = useReducer((n) => n + 1, 0);
  const box = useRef(null);
  useLayoutEffect(() => {
    toastListeners.add(force);
    return () => toastListeners.delete(force);
  }, []);
  useLayoutEffect(() => {
    if (!toasts.length || !box.current) return undefined;
    let raf = 0;
    const follow = () => {
      if (box.current) placeToasts(box.current);
      raf = requestAnimationFrame(follow);
    };
    follow();
    return () => {
      cancelAnimationFrame(raf);
      document.querySelectorAll("[data-toasted]").forEach((h) => h.removeAttribute("data-toasted"));
    };
  });
  return html`<div class="toasts" ref=${box} aria-live="polite">${toasts.map((t) => html`<div key=${t.id}
    class=${"toast t-" + t.kind}><span>${t.text}</span>${t.action ? html`<button type="button" onClick=${() => {
      dismiss(t.id);
      t.action.fn();
    }}>${t.action.label}</button>` : null}</div>`)}</div>`;
}
