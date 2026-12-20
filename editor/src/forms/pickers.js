// A picker for each of common.schema.json's kinds (and a room's cell): pos, cell, color, yaw, time, actor, object,
// song, gi, item, message, flag, entrance. The game's lists are the runtime's manifest's (manifest.js); the project's
// (its scenes and their spawns, its text, flags and items) are read from the store. Each takes {value, onChange,
// ptr, sref, label} and answers through onChange.
import { html, useContext } from "../lib/html.js";
import { join } from "../lib/pointer.js";
import { lists } from "../manifest.js";
import { store, useProject } from "../store.js";
import { Button } from "../ui/index.js";
import { deref } from "./schema.js";
import { Combo, FormContext, NumberInput, Select, TextInput } from "./inputs.js";

const num = (v, d = 0) => (typeof v === "number" ? v : d);

function Axes({ value, names, integer, onChange, fill }) {
  const v = Array.isArray(value) ? value : [];
  return html`<div class="tuple">${names.map((a, i) => html`<label class="ax" key=${a}><span>${a}</span>
    <${NumberInput} small label=${a} value=${v[i]} s=${{ type: integer ? "integer" : "number" }}
      onChange=${(n) => onChange(names.map((_, k) => (k === i ? n : num(v[k], fill))))} /></label>`)}</div>`;
}

const Pos = ({ value, onChange }) => html`<${Axes} value=${value} names=${["x", "y", "z"]} onChange=${onChange} />`;
const Cell = ({ value, onChange }) => html`<${Axes} value=${value} names=${["column", "row"]} integer
  onChange=${onChange} />`;

function Color({ value, onChange }) {
  const v = Array.isArray(value) ? value : [];
  const hex = "#" + [0, 1, 2].map((i) => Math.max(0, Math.min(255, num(v[i], 200) | 0)).toString(16).padStart(2, "0"))
    .join("");
  return html`<div class="tuple"><input type="color" class="swatch" value=${hex} aria-label="colour"
    onInput=${(e) => {
      const h = e.currentTarget.value;
      onChange([1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)));
    }} />${["r", "g", "b"].map((a, i) => html`<label class="ax" key=${a}><span>${a}</span><${NumberInput} small
      label=${a} value=${v[i]} s=${{ type: "integer", minimum: 0, maximum: 255 }}
      onChange=${(n) => onChange([0, 1, 2].map((k) => (k === i ? n : num(v[k], 200))))} /></label>`)}</div>`;
}

// Degrees: 0 faces +z (south, down the map), 90 faces +x (east); the dial is the map's view, a click sets it (by 15)
function Yaw({ value, onChange }) {
  const rad = (num(value) * Math.PI) / 180;
  return html`<div class="tuple"><${NumberInput} value=${value} s=${{ type: "number" }} label="degrees"
    onChange=${onChange} /><svg class="dial" viewBox="0 0 20 20" role="img" aria-label="the way it faces"
    onClick=${(e) => {
      const r = e.currentTarget.getBoundingClientRect();
      const a = Math.atan2(e.clientX - r.left - r.width / 2, e.clientY - r.top - r.height / 2);
      onChange(((Math.round((a * 180) / Math.PI / 15) * 15) + 360) % 360);
    }}><circle cx="10" cy="10" r="8.5" /><line x1="10" y1="10" x2=${10 + Math.sin(rad) * 7.5}
      y2=${10 + Math.cos(rad) * 7.5} /><circle class="hub" cx="10" cy="10" r="1.6" /></svg><span class="unit">°
    </span></div>`;
}

const Time = ({ value, onChange }) => html`<${TextInput} value=${value} onChange=${onChange} placeholder="6:00"
  pattern="^[0-9]{1,2}:[0-9]{2}$" mono />`;

const Actor = ({ value, onChange }) => html`<${Combo} value=${value} onChange=${onChange} list=${lists.actors}
  listId="dl-actors" placeholder="ACTOR_..." />`;
const Obj = ({ value, onChange }) => html`<${Combo} value=${value} onChange=${onChange} list=${lists.objects}
  listId="dl-objects" placeholder="OBJECT_..." />`;
const Gi = ({ value, onChange }) => html`<${Combo} value=${value} onChange=${onChange} list=${lists.gis}
  listId="dl-gis" placeholder="GI_..." />`;

function Song({ value, onChange }) {
  return html`<${Select} options=${[null, ...lists.songs]} labels=${["(none)", ...lists.songs]} value=${value}
    onChange=${onChange} />`;
}

// An item: one of the game's by its GI_ name, or one of the project's by its id or name
function Item({ value, onChange }) {
  const items = useProject((p) => p && p.items);
  const own = (items || []).flatMap((it) => [it && it.id, it && it.name]).filter((x) => typeof x === "string" && x);
  const id = "dl-items-" + own.length;
  return html`<${Combo} value=${value} onChange=${onChange} listId=${id} placeholder="GI_... or an item of yours"
    known=${(t) => lists.gis.includes(t) || own.includes(t)} /><datalist id=${id}>${own.map((n) => html`<option
    value=${n} />`)}${lists.gis.map((n) => html`<option value=${n} />`)}</datalist>`;
}

export const fresh = (taken, stem) => {
  for (let i = 1; ; i++) if (!taken.includes(stem + i)) return stem + i;
};

const preview = (m) => (typeof m === "string" ? m : m && typeof m.text === "string" ? m.text : "");

// A message of the project's text, by its name; a new one made and chosen from here
function Message({ value, onChange, ptr }) {
  const ctx = useContext(FormContext);
  const text = useProject((p) => p && p.text);
  const names = Object.keys(text || {});
  const add = () => {
    const name = fresh(names, "message");
    store.batch("new message", () => {
      if (!text || typeof text !== "object") store.set("/text", {});
      store.insert(join("/text", name), "");
      store.set(ptr, name);
    });
  };
  const has = typeof value === "string" && names.includes(value);
  return html`<div class="pick"><${Select} options=${names} value=${value} onChange=${onChange}
    blank="(choose a message)" />
    <${Button} small icon="plus" title="Write a new message for this" onClick=${add} />
    ${has ? html`<${Button} small icon="link" title="Go to the message" onClick=${() => ctx.go(join("/text", value))} />
      <span class="pick-note">${preview(text[value]).slice(0, 80)}</span>` : null}</div>`;
}

const FLAG_MODES = ["name", "switch", "chest", "collectible", "cleared"];
const FLAG_WORDS = ["A flag of the project's", "A switch flag of the scene", "A chest flag of the scene",
                    "A collectible flag of the scene", "A room's cleared flag"];

// A flag: one of the project's by its name, or one of the scene's own by its number
function Flag({ value, onChange, sref }) {
  const flags = useProject((p) => p && p.flags);
  const names = (Array.isArray(flags) ? flags : []).map((f) => (typeof f === "string" ? f : f && f.name))
    .filter((n) => typeof n === "string");
  const mode = typeof value === "string" || value === undefined ? "name" :
    value && typeof value === "object" ? Object.keys(value)[0] : "name";
  // Each number's range from the format's own variants
  const range = (key) => {
    const d = deref(sref.s, sref.file).s;
    for (const v of d.anyOf || []) {
      const vs = deref(v, sref.file).s;
      if (vs.properties && vs.properties[key]) return deref(vs.properties[key], sref.file).s;
    }
    return { type: "integer", minimum: 0 };
  };
  const add = () => {
    const name = fresh(names, "flag");
    store.batch("new flag", () => {
      if (!Array.isArray(flags)) store.set("/flags", []);
      store.insert("/flags/-", name);
      onChange(name);
    });
  };
  return html`<div class="pick"><${Select} options=${FLAG_MODES} labels=${FLAG_WORDS}
    value=${FLAG_MODES.includes(mode) ? mode : undefined}
    onChange=${(m) => onChange(m === "name" ? names[0] || "" : { [m]: 0 })} />
    ${mode === "name" ? html`<${Select} options=${names} value=${value} onChange=${onChange} blank="(choose a flag)" />
      <${Button} small icon="plus" title="Make a new flag for this" onClick=${add} />` :
      html`<${NumberInput} value=${value && value[mode]} s=${range(mode)} label=${mode}
        onChange=${(n) => onChange({ [mode]: n })} />`}</div>`;
}

const ENTRANCE_MODES = ["back", "scene", "game"];
const ENTRANCE_WORDS = ["Back out the way Link came in", "A spawn of one of the project's scenes",
                        "An entrance of the game's"];

// Where a way leads: back out, a spawn of a scene of the project's, or an entrance of the game's
function Entrance({ value, onChange }) {
  const scenes = useProject((p) => p && p.scenes);
  const list = Array.isArray(scenes) ? scenes : [];
  const mode = value === "back" ? "back" : value && typeof value === "object" ? ("game" in value ? "game" : "scene") :
    undefined;
  const sc = mode === "scene" ? list.find((s) => s && s.name === value.scene) : null;
  const spawns = sc && Array.isArray(sc.spawns) ? sc.spawns : [];
  const spawn = value && typeof value === "object" ? value.spawn : undefined;
  const set = (k, v) => onChange({ ...value, [k]: v });
  const sceneNames = list.map((s) => s && s.name).filter((n) => typeof n === "string");
  return html`<div class="pick">
    <${Select} options=${ENTRANCE_MODES} labels=${ENTRANCE_WORDS} value=${mode}
      onChange=${(m) => onChange(m === "back" ? "back" : m === "scene" ? { scene: sceneNames[0] || "", spawn: 0 } :
        { game: "SOUTH_CLOCK_TOWN", spawn: 0 })} />
    ${mode === "scene" ? html`<${Select} options=${sceneNames} value=${value.scene} label="scene"
        onChange=${(n) => set("scene", n)} blank="(choose a scene)" />
      <${Select} label="spawn" options=${spawns.map((_, i) => i)} value=${spawn === undefined ? 0 : spawn}
        labels=${spawns.map((s, i) => `spawn ${i}${s && s.name ? " " + s.name : ""}${s && s.room !== undefined ?
          ", room " + s.room : ""}`)} onChange=${(n) => set("spawn", n)} />` : null}
    ${mode === "game" ? html`<${Combo} value=${value.game} list=${lists.entrances} listId="dl-entrances"
        onChange=${(n) => set("game", n)} placeholder="SOUTH_CLOCK_TOWN" />
      <${NumberInput} small value=${spawn} s=${{ type: "integer", minimum: 0, maximum: 31 }} label="spawn"
        placeholder="0" onChange=${(n) => set("spawn", n)} />` : null}
  </div>`;
}

export const PICKERS = { pos: Pos, cell: Cell, color: Color, yaw: Yaw, time: Time, actor: Actor, object: Obj,
                         song: Song, gi: Gi, item: Item, message: Message, flag: Flag, entrance: Entrance };

// The game's long lists as the browser's suggestions, once for the whole editor
export function Datalists() {
  const dl = (id, names) => html`<datalist id=${id}>${names.map((n) => html`<option value=${n} />`)}</datalist>`;
  return html`<div hidden>${dl("dl-actors", lists.actors)}${dl("dl-objects", lists.objects)}${dl("dl-gis", lists.gis)}
    ${dl("dl-entrances", lists.entrances)}${dl("dl-scenes", lists.scenes)}</div>`;
}
