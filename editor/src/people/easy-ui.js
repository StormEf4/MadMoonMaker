// What simple mode's character views share (EASY.md; README.md, "Simple mode: characters"): picture tiles, a switch
// with a picture, a slider in plain words (one step of the undo as it's let go), a view's head (back to where it was
// opened from, its picture, its name typed in place, a sentence), a section, an undo toast, and the room a thing is
// in, in words. Their look is easy.css (theme.css's variables, light and dark).
import { html, useLayoutEffect, useRef, useState } from "../lib/html.js";
import { get } from "../lib/pointer.js";
import { navigate, onRoute, currentRoute, select } from "../nav.js";
import { store } from "../store.js";
import { Art } from "../ui/art.js";
import { sfx } from "../ui/sfx.js";
import { toast } from "../ui/index.js";
import { pretty } from "../easy/words.js";

if (typeof document !== "undefined" && !document.querySelector("link[data-part=characters]")) {
  const link = document.createElement("link");
  link.rel = "stylesheet";
  link.href = new URL("./easy.css", import.meta.url).href;
  link.dataset.part = "characters";
  document.head.appendChild(link);
}

export const arr = (v) => (Array.isArray(v) ? v : []);
export const obj = (v) => (v && typeof v === "object" && !Array.isArray(v) ? v : {});
export const capital = (s) => (typeof s === "string" && s ? s.charAt(0).toUpperCase() + s.slice(1) : s);
// A name as a stem for the names the editor makes from it ("Old Bram" -> "old_bram")
export const slug = (s, stem = "it") => String(s || "").toLowerCase().replace(/[^a-z0-9]+/g, "_")
  .replace(/^_+|_+$/g, "").slice(0, 24) || stem;

// A row of picture tiles, one of them chosen: options [{id, art, label, tip, disabled}]
export function Tiles({ options, value, onPick, label, size = 52, cls = "" }) {
  return html`<div class=${"ch-tiles " + cls} role="radiogroup" aria-label=${label}>${options.map((o) => html`<button
    type="button" key=${o.id} role="radio" aria-checked=${o.id === value} disabled=${o.disabled}
    class=${"ch-tile" + (o.id === value ? " on" : "")} data-pick=${o.id} title=${o.tip || o.label}
    onClick=${() => {
      if (o.id === value) return;
      onPick(o.id);
      sfx("pick");
    }}><${Art} name=${o.art} size=${size} /><span>${o.label}</span></button>`)}</div>`;
}

// A switch with a picture and its words
export function Toggle({ art, label, tip, on, onChange, name, disabled }) {
  return html`<button type="button" class=${"ch-toggle" + (on ? " on" : "")} aria-pressed=${!!on} title=${tip || label}
    data-toggle=${name} disabled=${disabled} onClick=${() => {
      onChange(!on);
      sfx(on ? "erase" : "place");
    }}>${art ? html`<${Art} name=${art} size=${34} />` : null}<span class="ch-toggle-words">${label}</span>
    <span class="ch-switch" aria-hidden="true"><i /></span></button>`;
}

// A number on a slider, in plain words at its ends and over it; written as it's let go (one step of the undo)
export function WordSlider({ label, value, min, max, step = 1, ends, words, onChange, name }) {
  const [draft, setDraft] = useState(null);
  const v = draft !== null ? draft : Math.max(min, Math.min(max, value));
  return html`<div class="ch-slider" data-slider=${name}>
    <div class="ch-slider-head"><span>${label}</span><strong>${words(v)}</strong></div>
    <div class="ch-slider-row"><span class="ch-end">${ends[0]}</span>
      <input type="range" min=${min} max=${max} step=${step} value=${v} aria-label=${label}
        onInput=${(e) => setDraft(Number(e.currentTarget.value))}
        onChange=${(e) => {
          const n = Number(e.currentTarget.value);
          setDraft(null);
          if (n !== value) {
            onChange(n);
            sfx("pick");
          }
        }} />
      <span class="ch-end">${ends[1]}</span></div>
  </div>`;
}

const BACK = html`<svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="M10 3 5 8l5 5"
  fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" /></svg>`;

// A view's head: where it goes back to ({label, go}), its picture, its name (typed in place when onName is given)
// and what it is in a sentence
export function EzHead({ art, name, placeholder, onName, say, back, children }) {
  // (the name is shown as a name, "Day"; a click types it in place, as the maker wrote it)
  const [typing, setTyping] = useState(false);
  const input = useRef(null);
  useLayoutEffect(() => {
    if (typing && input.current) input.current.focus();
  }, [typing]);
  return html`<header class="ch-head">
    ${back ? html`<button type="button" class="ch-back" data-back onClick=${back.go}>${BACK}<span>${back.label}</span>
      </button>` : null}
    <div class="ch-head-main">
      <span class="ch-avatar"><${Art} name=${art} size=${68} title=${name ? pretty(name) : placeholder || ""} /></span>
      <div class="ch-head-words">
        ${onName && (typing || !name) ? html`<input class="ch-name" ref=${input} value=${name || ""}
          placeholder=${placeholder} aria-label=${placeholder} title="Their name, for you: the game doesn't show it"
          onInput=${(e) => onName(e.currentTarget.value)} onBlur=${() => setTyping(false)}
          onKeyDown=${(e) => (e.key === "Enter" || e.key === "Escape") && e.currentTarget.blur()} />` : onName ?
          html`<h2 class="ch-name ch-name-shown"><button type="button" data-rename title="Click to change the name"
            onClick=${() => setTyping(true)}>${pretty(name)}<span class="ch-pen" aria-hidden="true">✎</span></button>
          </h2>` : html`<h2 class="ch-name">${name}</h2>`}
        ${say ? html`<p class="ch-say">${say}</p>` : null}
      </div>
      ${children || null}
    </div>
  </header>`;
}

export function EzSection({ title, help, children, cls = "", name, actions }) {
  return html`<section class=${"ch-sec " + cls} data-sec=${name}>
    <div class="ch-sec-head"><h3>${title}</h3>${actions || null}</div>
    ${help ? html`<p class="ch-help">${help}</p>` : null}
    ${children}
  </section>`;
}

// A big button with a picture
export function EzButton({ art, children, onClick, kind = "", title, name, disabled }) {
  return html`<button type="button" class=${"ch-btn " + kind} onClick=${onClick} title=${title} data-act=${name}
    disabled=${disabled}>${art ? html`<${Art} name=${art} size=${24} />` : null}<span>${children}</span></button>`;
}

// What was just done, with Undo (never "are you sure?": EASY.md's rule 5)
export function undoToast(text) {
  toast(text, { action: { label: "Undo", fn: () => {
    store.undo();
    sfx("undo");
  } } });
}

// ------------------------------------------------------------------------------------------------- rooms in words
export const THING = /^\/scenes\/(\d+)\/rooms\/(\d+)\/put\/(\d+)/;
const ROOM = /^\/scenes\/\d+\/rooms\/\d+$/;
export const roomOf = (ptr) => {
  const m = THING.exec(ptr || "");
  return m ? `/scenes/${m[1]}/rooms/${m[2]}` : null;
};
// The room's name as a name ("Plaza", "Old hall"), or "the room"
export function roomWords(project, room) {
  const r = room ? get(project, room) : null;
  return r && typeof r.name === "string" && r.name ? pretty(r.name) : "the room";
}

// The room the maker was last in (the item view's buttons put things there)
let lastRoom = ROOM.test(currentRoute().ptr) ? currentRoute().ptr : null;
onRoute((r) => {
  if (ROOM.test(r.ptr)) lastRoom = r.ptr;
  else if (roomOf(r.ptr)) lastRoom = roomOf(r.ptr);
});
export const lastRoomPtr = () => {
  const r = lastRoom ? store.get(lastRoom) : null;
  return r && typeof r === "object" && !Array.isArray(r) ? lastRoom : null;
};

// Back to the room a thing is in, the thing chosen there (its bubble)
export function backToRoom(project, thing) {
  const room = roomOf(thing);
  if (!room) return null;
  return { label: "Back to " + roomWords(project, room), go: () => {
    navigate(room);
    select(thing.replace(/(\/put\/\d+).*$/, "$1"));
    sfx("open");
  } };
}
