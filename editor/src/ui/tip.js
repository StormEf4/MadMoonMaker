// A tip (EASY.md, "The rules": a one-line tip on every picture): a picture's or a button's few words, shown beside it
// on hover (after a short pause) and at once on keyboard focus; gone on leave, blur, a press, a scroll or Escape. One
// tip on the page at a time, in a box of its own on the page's body, so a panel's overflow never clips it. Use it in
// place of a title (a title would show a second tip):
//
//   html`<${Tip} text="Undo the last change"><button ...>Undo</button><//>`  // wraps its children in a span
//   html`<button ...${tipProps("Undo the last change")}>Undo</button>`       // or spread on any element
//   tipProps(text, "above")                                                  // where: below (the default), above,
//                                                                            // right or left of it
//
// The text is also the element's data-tip (what a test reads). The box is .ui-tip (theme.css).
import { html } from "../lib/html.js";

const WAIT = 380;   // ms of hover before it shows (keyboard focus shows it at once)
const GAP = 8;      // px between the element and its tip
let box = null;
let host = null;
let timer = 0;
let watch = 0;

function ensure() {
  if (box && box.isConnected) return box;
  box = document.createElement("div");
  box.className = "ui-tip";
  box.id = "ui-tip";
  box.setAttribute("role", "tooltip");
  document.body.appendChild(box);
  const away = () => hideTip();
  window.addEventListener("pointerdown", away, true);
  window.addEventListener("wheel", away, { passive: true, capture: true });
  window.addEventListener("scroll", away, true);
  window.addEventListener("resize", away);
  window.addEventListener("keydown", (e) => e.key === "Escape" && hideTip(), true);
  return box;
}

function place(el, where) {
  const b = ensure();
  const r = el.getBoundingClientRect();
  const w = b.offsetWidth, h = b.offsetHeight;
  const vw = window.innerWidth, vh = window.innerHeight;
  let x, y;
  if (where === "right" || where === "left") {
    x = where === "right" ? r.right + GAP : r.left - GAP - w;
    if (x + w > vw - 4) x = r.left - GAP - w;
    if (x < 4) x = r.right + GAP;
    y = r.top + r.height / 2 - h / 2;
  } else {
    x = r.left + r.width / 2 - w / 2;
    y = where === "above" ? r.top - GAP - h : r.bottom + GAP;
    if (y + h > vh - 4) y = r.top - GAP - h;
    if (y < 4) y = r.bottom + GAP;
  }
  b.style.left = Math.round(Math.max(4, Math.min(vw - w - 4, x))) + "px";
  b.style.top = Math.round(Math.max(4, Math.min(vh - h - 4, y))) + "px";
}

export function showTip(el, text, where = "below") {
  if (!el || !text) return;
  clearTimeout(timer);
  const b = ensure();
  if (host && host !== el) host.removeAttribute("aria-describedby");
  host = el;
  b.textContent = text;
  b.classList.add("on");
  el.setAttribute("aria-describedby", "ui-tip");
  place(el, where);
  clearInterval(watch);
  // (an element taken off the page while its tip shows, or the pointer gone with no leave: the tip goes too)
  watch = setInterval(() => {
    if (!host || !host.isConnected || !(host.matches(":hover") || host.matches(":focus-visible") ||
                                        host.matches(":focus-within"))) hideTip();
  }, 250);
}

export function hideTip() {
  clearTimeout(timer);
  clearInterval(watch);
  if (host) host.removeAttribute("aria-describedby");
  host = null;
  if (box) box.classList.remove("on");
}

function later(el, text, where) {
  clearTimeout(timer);
  if (host === el) return;
  ensure();   // (its press, scroll and Escape listeners from the first hover, so a press cancels the first tip too)
  timer = setTimeout(() => showTip(el, text, where), WAIT);
}

const keyboard = (el) => {
  try {
    return el.matches(":focus-visible") || el.matches(":has(:focus-visible)");
  } catch (e) {
    return false;
  }
};

// The props that give an element its tip: spread them on it (its own onMouseEnter, onFocus... are replaced)
export function tipProps(text, where = "below") {
  if (!text) return {};
  return {
    "data-tip": text,
    onMouseEnter: (e) => later(e.currentTarget, text, where),
    onMouseLeave: () => hideTip(),
    onFocus: (e) => keyboard(e.currentTarget) && showTip(e.currentTarget, text, where),
    onBlur: () => hideTip(),
  };
}

// Its children with a tip: a span round them (inline-flex), so a group of things can share one
export function Tip({ text, where = "below", children, class: cls = "" }) {
  if (!text) return children;
  return html`<span class=${"tip-host " + cls} data-tip=${text}
    onMouseEnter=${(e) => later(e.currentTarget, text, where)} onMouseLeave=${() => hideTip()}
    onFocusIn=${(e) => keyboard(e.currentTarget) && showTip(e.currentTarget, text, where)}
    onFocusOut=${() => hideTip()}>${children}</span>`;
}
