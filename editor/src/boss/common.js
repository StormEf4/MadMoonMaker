// What the boss, card, item, text and flag views share: makerkit's tables for them (app calls), the glyphs of the
// cards' kinds and the items' uses, a stepper and a slider, and the list of where a thing is used, each a link.
import { html, useEffect, useState } from "../lib/html.js";
import { get, parent } from "../lib/pointer.js";
import { kit } from "../kit.js";
import { navigate, select } from "../nav.js";
import { store } from "../store.js";
import { viewFor } from "../views.js";
import { nodeAt, trail } from "../app/outline.js";
import { NumberInput, SchemaForm } from "../forms/index.js";
import { Button } from "../ui/index.js";
import { Art, artSource } from "../ui/art.js";
import { useLook } from "../look/look.js";

// makerkit's tables for a part's view (parts/boss.py's and parts/items.py's `tables` app calls): null until makerkit
// has loaded in its worker
const tables = {};
const loading = {};
export function useTables(part) {
  const [, force] = useState(0);
  useEffect(() => {
    if (tables[part]) return;
    if (!loading[part]) {
      loading[part] = kit.ready.then(() => kit.call(`parts.${part}.tables`)).then((t) => {
        tables[part] = t;
        return t;
      });
    }
    let live = true;
    loading[part].then(() => live && force((n) => n + 1), () => {});
    return () => {
      live = false;
    };
  }, [part]);
  return tables[part] || null;
}

// The game's frames a second, and a count of frames in seconds, in words
export const FPS = 20;
export function seconds(frames, fps = FPS) {
  const s = frames / fps;
  const t = s >= 10 ? Math.round(s) : Math.round(s * 10) / 10;
  return `${t} second${t === 1 ? "" : "s"}`;
}

export const plural = (n, one, many = one + "s") => `${n} ${n === 1 ? one : many}`;

// Health in hearts (16 a heart), in words
export function hearts(n) {
  if (!n) return "no health";
  const h = n / 16;
  if (h === 0.25) return "a quarter of a heart";
  if (h === 0.5) return "half a heart";
  if (Number.isInteger(h)) return h === 1 ? "a heart" : `${h} hearts`;
  return `${Math.round(h * 100) / 100} hearts`;
}

// 16-unit line glyphs: the cards' kinds and the items' uses
const GLYPHS = {
  charge: "M2 8h9M8 4.5 11.5 8 8 11.5M12.5 4.5v7",
  slam: "M8 2v6M5.5 5.5 8 8l2.5-2.5M2 12.5h12M3.5 10.5l-1.5 2M12.5 10.5l1.5 2",
  volley: "M2 5h6M2 8h8M2 11h6M8 3.5 10 5 8 6.5M10 6.5 12 8 10 9.5M8 9.5 10 11 8 12.5",
  summon: "M8 2.5v3M8 10.5v3M2.5 8h3M10.5 8h3M4.2 4.2l2 2M9.8 9.8l2 2M11.8 4.2l-2 2M6.2 9.8l-2 2",
  grab: "M4 9V5a1 1 0 0 1 2 0v3M6 7.5V4a1 1 0 0 1 2 0v3.5M8 7V4.5a1 1 0 0 1 2 0V8M10 8V6.5a1 1 0 0 1 2 0V10" +
    "a4 4 0 0 1-4 4H7.5A3.5 3.5 0 0 1 4 10.5V9",
  none: "M5.5 9.5a3 3 0 1 1 2.1-.9L13 14M10.5 11.5l1.5-1.5M12 13l1.5-1.5",
  heal: "M8 13.5S2.5 10 2.5 6.2A2.7 2.7 0 0 1 8 5a2.7 2.7 0 0 1 5.5 1.2C13.5 10 8 13.5 8 13.5z",
  magic: "M6 2.5h4M6.5 2.5v3L3.5 12a1.2 1.2 0 0 0 1.1 1.5h6.8A1.2 1.2 0 0 0 12.5 12l-3-6.5v-3M5 10h6",
  rupees: "M8 1.5 12 5v6l-4 3.5L4 11V5zM8 1.5v13M4 5l4 3 4-3",
  flag: "M4 14V2.5M4 3h8l-2 3 2 3H4",
  shot: "M2 8h10M9 5l3 3-3 3M2 6l2 2-2 2",
  fire: "M8 14a4 4 0 0 0 4-4c0-3-2.5-4-2.5-7C7 4 6.5 6 6.5 7.5 5.5 7 5 6 5 5c-1 1.2-1 2.7-1 4.5A4 4 0 0 0 8 14z",
  swing: "M8 2.5A5.5 5.5 0 1 1 2.8 6.3M2.5 2.5v4h4",
  mask: "M2.5 4.5c3-1.5 8-1.5 11 0 0 5-2.5 9-5.5 9s-5.5-4-5.5-9zM5 7.5h2M9 7.5h2M6.5 10.5c1 .6 2 .6 3 0",
  throw: "M3 4c5-1.5 9 1 10 9l-2.5.5C9.5 8.5 7.5 6.5 3.5 7zM3 10.5 5.5 13M3 13.5h2.5",
  smash: "M7.5 2h6v4.5h-6zM8.5 6.5 3.5 12M8 14h6M10 11.5l.7-1.7M12.5 12l1.3-1.3",
  guard: "M8 2l5 2c0 5-2 8-5 10-3-2-5-5-5-10zM8 5v6",
  return: "M12.7 9.5A5 5 0 1 1 11 4.2M11.2 1.5v3.2H8",
  left: "M10 4 6 8l4 4",
  right: "M6 4l4 4-4 4",
  minus: "M3.5 8h9",
  plus: "M8 3.5v9M3.5 8h9",
};

// One of them, or where the editor wears a game's look, that game's own picture for it
export function Glyph({ name, size = 16, cls = "" }) {
  const { on } = useLook(), art = "glyph:" + name;
  if (on && artSource(art)) return html`<${Art} name=${art} size=${size} class=${"glyph " + cls} />`;
  return html`<svg class=${"glyph " + cls} width=${size} height=${size} viewBox="0 0 16 16" aria-hidden="true">
    <path d=${GLYPHS[name] || GLYPHS.none} /></svg>`;
}

// A whole number stepped down and up (and typed)
export function Stepper({ value, min, max, onChange, label, disabled }) {
  const v = typeof value === "number" ? value : min;
  return html`<span class=${"stepper" + (disabled ? " off" : "")} role="group" aria-label=${label}>
    <button type="button" class="st-b st-down" title=${"Less (" + min + " at least)"} aria-label=${"less " + label}
      disabled=${disabled || v <= min} onClick=${() => onChange(Math.max(min, v - 1))}><${Glyph} name="minus" />
    </button>
    <span class="st-v" aria-live="polite">${v}</span>
    <button type="button" class="st-b st-up" title=${"More (" + max + " at most)"} aria-label=${"more " + label}
      disabled=${disabled || v >= max} onClick=${() => onChange(Math.min(max, v + 1))}><${Glyph} name="plus" /></button>
  </span>`;
}

// A number on a slider over its range, with the number typed beside it
// (soft: the range is the slider's only, and a number past it is typed in)
export function Slider({ value, min, max, step = 1, onChange, label, fallback, soft = false }) {
  const v = typeof value === "number" ? value : fallback;
  const s = { type: Number.isInteger(step) ? "integer" : "number", minimum: min, maximum: soft ? undefined : max };
  return html`<span class="slider">
    <input type="range" min=${min} max=${max} step=${step} value=${Math.min(max, v)} aria-label=${label}
      onInput=${(e) => onChange(Number(e.currentTarget.value))} />
    <${NumberInput} small value=${value} s=${s} label=${label} placeholder=${fallback === undefined ? "" :
      String(fallback)} onChange=${onChange} />
  </span>`;
}

// A choice of a few, as a row of buttons, each its words
export function Choice({ options, value, onChange, label, cls = "" }) {
  return html`<div class=${"choice " + cls} role="radiogroup" aria-label=${label}>${options.map((o) => html`<button
    type="button" role="radio" aria-checked=${o.id === value} class=${o.id === value ? "on" : ""} data-choice=${o.id}
    title=${o.help || ""} disabled=${o.disabled} onClick=${() => o.id !== value && onChange(o.id)}>${o.glyph ?
    html`<${Glyph} name=${o.glyph} />` : null}<span>${o.label}</span></button>`)}</div>`;
}

// Where a use is: the nearest thing above it with a view of its own (a part's) or a place in the tree
function home(ptr) {
  for (let at = ptr; ; at = parent(at)) {
    const found = at === "" ? null : viewFor(at);
    if (at === "" || nodeAt(at) || (found && found.entry.priority > 0)) return at;
  }
}

// A thing in a room (or a place's), and the room's thing it's in: the inspector shows that thing
const THING = /^(.*\/(?:put|add)\/\d+)(?:\/|$)/;

export function goUse(ptr) {
  const at = home(ptr);
  navigate(at, { focus: ptr });
  const m = THING.exec(ptr);
  if (m && m[1] !== at && m[1].startsWith(at + "/")) select(m[1]);
}

// A room's thing with no name of its own, by its kind
const KIND_WORDS = { actor: "an actor", block: "a block", boss: "the boss", chest: "a chest", crate: "a crate",
                     enemy: "an enemy", event: "an event", item: "an item lying there", person: "a person",
                     pickup: "a pickup", pot: "a pot", sign: "a sign", switch: "a switch", thing: "a thing shown",
                     torch: "a torch" };

// A use's place, in words: the trail to its nearest thing, and the thing in a room it's in
export function whereOf(ptr, project = store.project) {
  const at = home(ptr);
  // (a scene's name is enough: its section's name, Scenes, is left out)
  const steps = trail(at, project).slice(1).filter((s) => s.ptr !== "/scenes" || at === "/scenes").map((s) => s.label);
  const m = THING.exec(ptr);
  const line = /^(\/talks\/[^/]+)\/(\d+)(?:\/|$)/.exec(ptr);
  if (line && line[1] === at) {
    // (a talk's line: its name, or its place in the talk)
    const node = get(project, line[0].replace(/\/$/, ""));
    steps.push(node && typeof node.name === "string" ? `its line "${node.name}"` : `its line ${+line[2] + 1}`);
  } else if (m && m[1] !== at) {
    const t = get(project, m[1]);
    const kind = t && t.kind;
    steps.push(t && t.name ? t.name : KIND_WORDS[kind] || (kind ? "a " + kind.replace(/_/g, " ") : "a thing"));
  } else if (!steps.length || at === "") steps.push("the project");
  else if (nodeAt(at, project) === null && at !== "") {
    const t = get(project, at);
    steps.push(t && t.name ? t.name : KIND_WORDS[t && t.kind] || "it");
  }
  return steps.join(" / ");
}

const ROLE_WORDS = { sets: "sets it", clears: "clears it", reads: "reads it", lies: "lies there", holds: "holds it",
                     sells: "sells it", gives: "gives it", needs: "needs it", names: "" };

// A list of uses, each a link to where it is
export function UseList({ list, empty = "Nothing names it yet.", roles = false, cls = "" }) {
  if (!list || !list.length) return html`<p class="uses-none">${empty}</p>`;
  return html`<ul class=${"uses " + cls}>${list.map((u) => html`<li key=${u.ptr}>
    <button type="button" class="use-link" data-use=${u.ptr} onClick=${() => goUse(u.ptr)}>
      <span class="use-where">${whereOf(u.ptr)}</span>
      <span class="use-what">${roles && ROLE_WORDS[u.role] ? ROLE_WORDS[u.role] + ": " : ""}${u.help}</span>
    </button></li>`)}</ul>`;
}

// A section of a view: its heading and what's in it
export function Section({ title, note, children, cls = "", actions }) {
  return html`<section class=${"bk-sec " + cls}>
    <header class="bk-sec-head"><h3>${title}</h3>${note ? html`<span class="bk-sec-note">${note}</span>` : null}
      ${actions ? html`<span class="bk-sec-actions">${actions}</span>` : null}</header>
    ${children}
  </section>`;
}

// The shell's form of the whole thing, for what a view doesn't show (closed until it's asked for)
export function FormFallback({ ptr }) {
  const [open, setOpen] = useState(false);
  return html`<details class="bk-form" open=${open} onToggle=${(e) => setOpen(e.currentTarget.open)}>
    <summary>Every field, as the project's format has it</summary>${open ? html`<${SchemaForm} ptr=${ptr} />` : null}
  </details>`;
}

export { Button };
