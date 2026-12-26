// The pieces the puzzles' and people's inspectors share: the frame (what it is, in a sentence; its fields in plain
// words; every field of the format's form one click away), a labelled line, a row of choices, where it stands, the
// half-days it's there, an item picked by its name in words, and a message picked or written in place with its
// preview.
import { html, useState } from "../lib/html.js";
import { get, join } from "../lib/pointer.js";
import { manifest } from "../manifest.js";
import { navigate } from "../nav.js";
import { useProblems } from "../checks.js";
import { store, useProject } from "../store.js";
import { Badge, Button, Icon } from "../ui/index.js";
import { NumberInput, PICKERS, SchemaForm } from "../forms/index.js";
import { MessageEditor } from "../text/editor.js";
import { messageBox, titleNames } from "../text/layout.js";
import { HALF_DAYS, HALF_DAYS_ALL, gameItems, giWords, textOf } from "./words.js";
import { ItemPic, itemRef, projectItem } from "../items/pics.js";
import { hangsAt, hungAt, isHung, wallsBy } from "../rooms/spots.js";

const arr = (v) => (Array.isArray(v) ? v : []);

// A thing's place: /scenes/S/rooms/R/put/K
export const THING = /^\/scenes\/(\d+)\/rooms\/(\d+)\/put\/(\d+)$/;
export function where(ptr) {
  const m = THING.exec(ptr);
  return m ? { si: +m[1], ri: +m[2], k: +m[3] } : null;
}

// The thing at ptr, its room and its scene (rendering again when any of them changes)
export function useThing(ptr) {
  const w = where(ptr) || { si: -1, ri: -1, k: -1 };
  const value = useProject((p) => get(p, ptr));
  const room = useProject((p) => get(p, `/scenes/${w.si}/rooms/${w.ri}`));
  const scene = useProject((p) => get(p, `/scenes/${w.si}`));
  return { ...w, value: value && typeof value === "object" ? value : {}, room: room || {}, scene: scene || {} };
}

// A change to one of its fields, one step of the undo (`undefined` takes the field away)
export function setter(ptr, label) {
  return (key, v, words = label) => {
    if (v === undefined) {
      if (store.get(join(ptr, key)) !== undefined) store.remove(join(ptr, key), words || "edit " + key);
    } else store.set(join(ptr, key), v, words || "edit " + key);
  };
}

// The frame: what it is in a sentence, its fields, and the format's whole form a click away
export function Insp({ ptr, kind, say, children, wide = false }) {
  const [form, setForm] = useState(false);
  const problems = useProblems(ptr);
  return html`<div class=${"pp-insp" + (wide ? " wide" : "")} data-kind=${kind} data-ptr=${ptr}>
    <p class="pp-say">${say}</p>
    ${problems.length ? html`<ul class="pp-problems">${problems.slice(0, 4).map((d, i) => html`<li key=${i}
      class=${d.level}><${Icon} name=${d.level === "error" ? "error" : "warn"} size=${13} /><span>${d.message}</span>
      </li>`)}${problems.length > 4 ? html`<li class="more">and ${problems.length - 4} more</li>` : null}</ul>` : null}
    <div class="pp-body">${children}</div>
    <div class="pp-more">
      <button type="button" class="pp-more-go" aria-expanded=${form} onClick=${() => setForm(!form)}>
        <${Icon} name="right" size=${12} /><span>${form ? "Hide every field" : "Every field, as the format has it"}</span>
      </button>
      ${form ? html`<div class="pp-form"><${SchemaForm} ptr=${ptr} /></div>` : null}
    </div>
  </div>`;
}

// A labelled line of the inspector (data-ptr: where a problem's click marks it)
export function Line({ label, help, children, ptr, cls = "" }) {
  const problems = useProblems(ptr || "\u0000", true);
  return html`<div class=${"pp-line " + cls} data-ptr=${ptr || null}>
    <span class="pp-label">${label}</span>
    <div class="pp-ctl">${children}${help ? html`<div class="pp-help">${help}</div>` : null}
      ${problems.length ? html`<div class=${"pp-also " + (problems.some((d) => d.level === "error") ? "bad" : "warn")}>
        ${problems.map((d) => d.message).join(" ")}</div>` : null}</div>
  </div>`;
}

// A few choices side by side: [[value, label, title]]
export function Seg({ options, value, onChange, label }) {
  return html`<div class="pp-seg" role="radiogroup" aria-label=${label}>${options.map(([v, l, t]) => html`<button
    type="button" key=${String(v)} role="radio" aria-checked=${v === value} class=${v === value ? "on" : ""}
    title=${t || ""} data-value=${String(v)} onClick=${() => v !== value && onChange(v)}>${l}</button>`)}</div>`;
}

// Where it stands: its cell in a room on a grid (on its floor, or the wall beside it), or its spot; how high it's raised
// over that; the way it faces
export function Where({ ptr, value, room, yaw = true }) {
  const set = setter(ptr, "move it");
  const Pos = PICKERS.pos, Cell = PICKERS.cell, Yaw = PICKERS.yaw;
  const onCell = Array.isArray(value.cell);
  return html`
    <${Line} label="Where" ptr=${join(ptr, onCell ? "cell" : "pos")}
      help=${onCell ? "Its cell: columns from the west, rows from the north" : "In the game's units: a step is about 40"}>
      ${onCell ? html`<${Cell} value=${value.cell} onChange=${(v) => set("cell", v)} />` :
        html`<${Pos} value=${value.pos} onChange=${(v) => set("pos", v)} />`}
    <//>
    ${onCell && value.kind !== "event" && (isHung(value) || wallsBy(room, value.cell).length) ? html`<${Line}
      label="On" ptr=${join(ptr, "on")} help="On the wall, its back is to the wall beside its cell"><${Seg}
      label="what it's on" value=${value.on || "floor"} options=${[["floor", "The floor"], ["wall", "The wall"]]}
      onChange=${(v) => {
        const { on, ...rest } = value;
        store.set(ptr, v === "wall" ? hungAt(room, { ...rest, on: v }, value.cell) : rest, "put it on the " + v);
      }} /><//>` : null}
    ${value.kind === "thing" || value.kind === "event" ? null : html`<${Line} label="Raised" ptr=${join(ptr, "raise")}
      help="How far over the floor"><${NumberInput} small value=${value.raise} s=${{ type: "number" }} label="raised"
      placeholder=${isHung(value) ? String(hangsAt(value)) : "0"} onChange=${(v) => set("raise", v || undefined,
      "raise it")} /><//>`}
    ${yaw ? html`<${Line} label="Facing" ptr=${join(ptr, "yaw")}><${Yaw} value=${value.yaw}
      onChange=${(v) => set("yaw", v, "turn it")} /><//>` : null}`;
}

// The half-days it's there: six ticks (all ticked: always, "half_days" 0)
export function HalfDays({ ptr, value }) {
  const v = typeof value.half_days === "number" && value.half_days ? value.half_days : HALF_DAYS_ALL;
  const toggle = (bit) => {
    let next = v ^ bit;
    if (!HALF_DAYS.some(([, b]) => next & b)) return;  // (never none: it'd never be there)
    if (HALF_DAYS.every(([, b]) => next & b)) next = 0;
    if (next === 0) {
      if (store.get(join(ptr, "half_days")) !== undefined) store.remove(join(ptr, "half_days"), "there always");
    } else store.set(join(ptr, "half_days"), next, "change when it's there");
  };
  const always = HALF_DAYS.every(([, b]) => v & b);
  return html`<${Line} label="There on" ptr=${join(ptr, "half_days")}
    help=${always ? "Every day and night of the three" : "Only on the ticked days and nights"}>
    <div class="pp-halfdays">${HALF_DAYS.map(([w, b]) => html`<label key=${b} class=${v & b ? "on" : ""}>
      <input type="checkbox" checked=${!!(v & b)} onChange=${() => toggle(b)} /><span>${w}</span></label>`)}</div>
  <//>`;
}

// One of the game's items (by its name in words), or one of the project's own (`own`: by its id, or its name where it
// has none; one named either way is shown as its own); `chest`: what a chest holds; `give`: what a person gives or sells
export function ItemPick({ value, onChange, chest = false, give = false, own = false, label = "item" }) {
  const items = useProject((p) => p && p.items);
  const groups = gameItems({ chest, give });
  const mine = own ? arr(items).map((it) => it && (it.id || it.name)).filter((x) => typeof x === "string") : [];
  const names = new Set([...groups.flatMap((g) => g.items.map((i) => i.id)), ...mine]);
  const ours = own ? projectItem({ items }, value) : null;
  const shown = ours ? itemRef(ours) : value;
  const known = typeof shown === "string" && names.has(shown);
  return html`<select class=${"in pp-item" + (value !== undefined && !known ? " bad" : "")} aria-label=${label}
    value=${typeof shown === "string" ? shown : ""} onChange=${(e) => onChange(e.currentTarget.value)}>
    ${!known ? html`<option value=${typeof value === "string" ? value : ""}>${value === undefined ? "(choose one)" :
      `${value} (not one the runtime has)`}</option>` : null}
    ${mine.length ? html`<optgroup label="The project's own items">${arr(items).filter((it) => it && (it.id ||
      it.name)).map((it) => html`<option value=${it.id || it.name}>${it.name || it.id}</option>`)}</optgroup>` : null}
    ${groups.map((g) => html`<optgroup label=${g.group}>${g.items.map((i) => html`<option value=${i.id}>${i.label}
      </option>`)}</optgroup>`)}
  </select>`;
}

// The project's own items to pick from by their pictures (each its icon, as the items part paints it; or the picture
// of what it does), the chosen one marked: beside an ItemPick where one of them fits (what a chest holds). None when
// the project has no items
export function OwnItems({ value, onChange, label = "your items" }) {
  const project = useProject((p) => p);
  const items = arr(project && project.items).filter((it) => it && itemRef(it));
  if (!items.length) return null;
  return html`<div class="pp-own" role="radiogroup" aria-label=${label}>${items.map((it) => {
    const ref = itemRef(it);
    const name = it.name || it.id;
    const on = typeof value === "string" && (value === it.id || value === it.name);
    return html`<button type="button" key=${ref} role="radio" aria-checked=${on} class=${"pp-own-item" + (on ? " on" :
      "")} data-item=${ref} title=${name} onClick=${() => !on && onChange(ref)}><${ItemPic} project=${project}
      item=${ref} size=${24} title=${name} /><span>${name}</span></button>`;
  })}</div>`;
}

// An item's name in words: one of the game's, or the project's own by its id or name
export function itemWords(project, ref) {
  if (typeof ref !== "string") return "an item";
  if (ref.startsWith("GI_")) return giWords(ref);
  const it = arr(project && project.items).find((x) => x && (x.id === ref || x.name === ref));
  return it ? it.name || it.id : ref;
}

// A message of the project's: picked by its name (or a new one), its words written here with the game's preview.
// onPick(name) writes the field that names it
export function MessageField({ name, onPick, base = "message", words = "", label = "message", open: initial = false,
                               scale = 1 }) {
  const text = useProject((p) => p && p.text);
  const project = useProject((p) => p);
  const [open, setOpen] = useState(initial);
  const names = Object.keys(text && typeof text === "object" ? text : {});
  const has = typeof name === "string" && names.includes(name);
  const make = () => {
    let n = base;
    for (let i = 2; names.includes(n); i++) n = base + i;
    store.batch("new message " + n, () => {
      if (!text || typeof text !== "object") store.set("/text", {});
      store.insert(join("/text", n), words);
      onPick(n);
    });
    setOpen(true);
  };
  return html`<div class="pp-msg">
    <div class="pp-inline">
      <select class=${"in" + (name !== undefined && !has ? " bad" : "")} aria-label=${label}
        value=${has ? name : ""} onChange=${(e) => e.currentTarget.value && onPick(e.currentTarget.value)}>
        ${!has ? html`<option value="">${name === undefined ? "(choose a message)" : `${name} (no such message)`}
          </option>` : null}
        ${names.map((n) => html`<option value=${n}>${n}</option>`)}
      </select>
      <${Button} small icon="plus" title="Write a new message for it" onClick=${make}>New<//>
      ${has ? html`<${Button} small icon=${open ? "up" : "down"} title=${open ? "Hide its words" : "Write its words here"}
        onClick=${() => setOpen(!open)}>${open ? "Hide" : "Edit"}<//>
        <${Button} small icon="link" title="Show the message in the text" onClick=${() => navigate(join("/text", name))} />`
        : null}
    </div>
    ${has && open ? html`<${MessageText} name=${name} project=${project} scale=${scale} />` : has ? html`<div
      class="pp-quote">${textOf(text[name]).replace(/\{[^{}]*\}/g, "") || "(nothing yet)"}</div>` : null}
  </div>`;
}

// One message's words, typed with its preview (MessageEditor), written to the project's text (a run of typing is one
// step of the undo)
export function MessageText({ name, project, scale = 1 }) {
  const m = project && project.text ? project.text[name] : undefined;
  const box = messageBox(project, name, titleNames(project));
  const ptr = join("/text", name);
  const onChange = (t) => {
    const cur = store.get(ptr);
    store.set(ptr, cur && typeof cur === "object" ? { ...cur, text: t } : t, "edit message " + name);
  };
  const onBoxChange = (b) => {
    const cur = store.get(ptr);
    const t = textOf(cur);
    const next = { ...(cur && typeof cur === "object" ? cur : {}), text: t, box: b };
    if (b === "plain" && Object.keys(next).length === 2) store.set(ptr, t, "change the box of " + name);
    else store.set(ptr, next, "change the box of " + name);
  };
  return html`<div class="pp-msgedit"><${MessageEditor} name=${name} text=${textOf(m)} box=${box} manifest=${manifest}
    onChange=${onChange} onBoxChange=${onBoxChange} scale=${scale} /></div>`;
}

export { Badge, Button, Icon, PICKERS };
