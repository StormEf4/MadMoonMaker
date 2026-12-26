// A room's piece in the inspector (README.md, "Rooms"): what it is, its kind's sizes in plain words (each a slider in
// the schema's range, with its default), the way it faces, where it stands, its look and its shape; the whole form a
// click away. Every change is one step of the undo (a slider's drag joins into one).
import { html } from "../lib/html.js";
import { join } from "../lib/pointer.js";
import { Field, NumberInput, PICKERS, Row, SchemaForm, Select, deref, schemaAt } from "../forms/index.js";
import { useProblems } from "../checks.js";
import { store, useProject } from "../store.js";
import { Button } from "../ui/index.js";
import { Fold } from "./panel.js";
import { LookPicker, lookParts } from "./look.js";
import { LOOK_DEFAULTS, PIECE_KINDS, PIECE_NOTES, PIECE_SECOND, PIECE_SIZES, PIECE_WORDS, SIZE_WORDS } from "./model.js";

function propsOf(kind) {
  try {
    return deref({ $ref: `#/$defs/${kind}` }, "room.schema.json").s.properties || {};
  } catch (e) {
    return {};
  }
}

const FRACTION = new Set(["broken", "chipped"]);
const WHOLE = new Set(["sides", "steps", "merlons", "count"]);

function Size({ ptr, label, s, value }) {
  const problems = useProblems(ptr);
  const lo = typeof s.minimum === "number" ? s.minimum : 0, hi = typeof s.maximum === "number" ? s.maximum : 100;
  const key = ptr.slice(ptr.lastIndexOf("/") + 1);
  const step = FRACTION.has(key) ? 0.05 : WHOLE.has(key) ? 1 : hi - lo > 300 ? 5 : 1;
  const shown = typeof value === "number" ? value : s.default;
  const set = (n) => store.set(ptr, FRACTION.has(key) ? Math.round(n * 100) / 100 : n, "edit " + label.toLowerCase());
  const range = (s.description || "").replace(/^Its \w+ \((.*)\)$/, "$1");
  const help = (SIZE_WORDS[key] ? SIZE_WORDS[key] + ", " : "") + range +
    (s.default !== undefined ? ` (${s.default} if not set)` : "");
  return html`<${Row} ptr=${ptr} label=${label} help=${help} problems=${problems}>
    <div class="rv-size-row"><input type="range" min=${lo} max=${hi} step=${step} value=${shown} aria-label=${label}
      onInput=${(e) => set(Number(e.currentTarget.value))} />
      <${NumberInput} small value=${value} s=${{ ...s, type: WHOLE.has(key) ? "integer" : "number" }} label=${label}
        onChange=${set} />
      ${typeof value === "number" ? html`<${Button} small icon="x" title=${"Back to " + s.default}
        onClick=${() => store.remove(ptr, "reset " + label.toLowerCase())} />` : null}</div><//>`;
}

export function PieceInspector({ ptr }) {
  const v = useProject((p) => {
    let x = p;
    for (const k of ptr.split("/").slice(1)) x = x && x[k];
    return x;
  });
  const roomPtr = ptr.split("/").slice(0, 5).join("/");
  const roomLook = useProject((p) => {
    let x = p;
    for (const k of roomPtr.split("/").slice(1)) x = x && x[k];
    return x && x.look;
  });
  const kindProblems = useProblems(join(ptr, "piece"), true);
  if (!v || typeof v !== "object") return null;
  const kind = v.piece;
  const props = propsOf(kind);
  const sizes = PIECE_SIZES[kind] || [];
  const changeKind = (k) => {
    const keep = Object.keys(propsOf(k));
    const out = {};
    for (const [key, x] of Object.entries(v)) if (keep.includes(key) || key === "piece") out[key] = x;
    out.piece = k;
    store.set(ptr, out, "make it a " + PIECE_WORDS[k].toLowerCase());
  };
  const Yaw = PICKERS.yaw, Cell = PICKERS.cell;
  return html`<div class="rv-insp form">
    <p class="rv-help">${PIECE_NOTES[kind] || "A ready piece."} It's solid, and stands on a flat, dry cell.</p>
    <${Row} ptr=${join(ptr, "piece")} label="What it is" problems=${kindProblems}>
      <${Select} options=${PIECE_KINDS} labels=${PIECE_KINDS.map((k) => PIECE_WORDS[k])} value=${kind}
        label="what it is" onChange=${changeKind} /><//>
    ${sizes.filter(([key]) => props[key]).map(([key, label]) => html`<${Size} key=${kind + key} ptr=${join(ptr, key)}
      label=${label} s=${props[key]} value=${v[key]} />`)}
    <${Row} ptr=${join(ptr, "yaw")} label="Facing" help="0 faces south (down the plan), 90 east; Q and E turn it">
      <${Yaw} value=${v.yaw} onChange=${(n) => store.set(join(ptr, "yaw"), n, "turn it")} /><//>
    ${Array.isArray(v.at) && !Array.isArray(v.cell) ? html`<${Field} sref=${schemaAt(join(ptr, "at"), store.project)}
      ptr=${join(ptr, "at")} label="Where (x, z)" />` : html`<${Row} ptr=${join(ptr, "cell")} label="Cell"
      help="Drag it on the plan, or the arrow keys"><${Cell} value=${v.cell}
      onChange=${(c) => store.set(join(ptr, "cell"), c, "move it")} /><//>`}
    ${["look", "second"].filter((key) => key === "look" || PIECE_SECOND[kind]).map((key) => {
      const own = props[key] && props[key].default, walls = lookParts(roomLook && roomLook.wall, LOOK_DEFAULTS.wall);
      return html`<${LookPicker} key=${key} ptr=${join(ptr, key)} value=${v[key]}
        label=${key === "look" ? "Its look" : PIECE_SECOND[kind]} inherit=${own ? "a new one" : "the room's walls"}
        fallback=${own ? lookParts(own, walls.colour).colour : walls.colour}
        onChange=${(look) => (look === undefined ? store.remove(join(ptr, key), "its look") :
          store.set(join(ptr, key), look, "its look"))} />`;
    })}
    <${Row} ptr=${join(ptr, "seed")} label="Shape" help="Which of its kind's shapes (its place in the list if not set)">
      <div class="rv-size-row"><${NumberInput} small value=${v.seed} s=${{ type: "integer" }} label="shape"
        onChange=${(n) => store.set(join(ptr, "seed"), n, "its shape")} />
        <${Button} small onClick=${() => store.set(join(ptr, "seed"), (typeof v.seed === "number" ? v.seed : 0) + 1,
          "another shape")}>Another shape<//></div><//>
    <${Fold} title="All its fields" initial=${false} id="piece-form"><${SchemaForm} ptr=${ptr} /><//>
  </div>`;
}
