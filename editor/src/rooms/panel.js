// The room view's side panel (README.md, "Rooms"): the brushes (the legend as a palette, each in words, and the chosen
// one's small form), the room (its size, edge by edge, its heights, its ceiling, its kind), its looks from swatches,
// and what's in it (the pieces, the things, the spawns, the exit pads). Every field writes its own pointer through the
// store; the forms' own fields are used where they say it well, with their problems.
import { html, useEffect, useState } from "../lib/html.js";
import { get, join, under } from "../lib/pointer.js";
import { Check, Field, NumberInput, Row, Select, deref, schemaAt } from "../forms/index.js";
import { useRouteState } from "../nav.js";
import { useProblems } from "../checks.js";
import { store, useProject } from "../store.js";
import { Badge, Button, Icon, Menu, toast } from "../ui/index.js";
import { LookPicker, fromHex, hex, isColour, lookParts } from "./look.js";
import { BRUSH_KINDS, BRUSH_WORDS, DIR_WORDS, EDGE_WORDS, GRID_MAX, KIND_LETTER, LOOK_DEFAULTS, SOLID, SURFACES,
         brushAs, brushParts, brushValue, brushWords, freeLetter, gridOf, heightRange, isCell, letterCounts,
         spawnHere } from "./model.js";
import { brushColour, MAP } from "./plan.js";

// A section of the panel in the forms' look, opened when a problem's click goes to something inside it
export function Fold({ title, ptrs = [], initial = true, children, head = null, cls = "", id }) {
  const route = useRouteState();
  const [open, setOpen] = useState(initial);
  useEffect(() => {
    if (route.focus && ptrs.some((p) => under(route.focus, p)) && !open) setOpen(true);
  }, [route.seq]);
  return html`<section class=${`f-sec rv-fold${open ? " open" : ""} ${cls}`} data-fold=${id}>
    <div class="f-sec-head"><button type="button" class="f-toggle" aria-expanded=${open} onClick=${() => setOpen(!open)}>
      <${Icon} name="right" size=${12} /><span class="f-sec-label">${title}</span></button>${head}</div>
    ${open ? html`<div class="f-sec-body">${children}</div>` : null}
  </section>`;
}

const fieldOf = (ptr, label) => html`<${Field} sref=${schemaAt(ptr, store.project)} ptr=${ptr} label=${label} />`;

// The keys of a room the format knows (its schema's), so the ones it doesn't are shown as the forms show them
function knownKeys(kind) {
  try {
    return Object.keys(deref({ $ref: `#/$defs/${kind}` }, "room.schema.json").s.properties || {});
  } catch (e) {
    return [];
  }
}

export function Unknowns({ ptr, room, kind }) {
  const known = knownKeys(kind);
  const extra = Object.keys(room).filter((k) => !known.includes(k));
  return extra.map((k) => html`<${Field} key=${k} sref=${null} ptr=${join(ptr, k)} label=${k}
    onRemove=${() => store.remove(join(ptr, k), "remove " + k)} />`);
}

// ---------------------------------------------------------------------------------------------------------------------
// The brushes

export function BrushList({ ptr, room, brush, onBrush }) {
  const legend = room.legend && typeof room.legend === "object" ? room.legend : {};
  const g = gridOf(room);
  const counts = letterCounts(g.cells);
  const [lo, hi] = heightRange(legend);
  const missing = Object.keys(counts).filter((ch) => isCell(ch) && !(ch in legend));
  const problems = useProblems(join(ptr, "legend"));
  const add = (kind) => {
    const letter = freeLetter(legend, g.cells, KIND_LETTER[kind] || "a");
    if (!letter) {
      toast("Every letter is taken");
      return;
    }
    const h = kind === "slope" || kind === "stairs" ? 0 : 0;
    const v = brushValue(brushAs({ kind: "floor", floor: h }, kind));
    if (room.legend && typeof room.legend === "object") store.insert(join(ptr, "legend", letter), v, "add brush " + letter);
    else store.set(join(ptr, "legend"), { [letter]: v }, "add brush " + letter);
    onBrush(letter);
  };
  const entry = (ch, words, colour, count, cls = "", extra = null) => html`<li key=${ch}>
    <button type="button" class=${"rv-brush" + (brush === ch ? " on" : "") + cls} data-letter=${ch}
      data-ptr=${ch === SOLID ? null : join(ptr, "legend", ch)} aria-pressed=${brush === ch}
      title=${`Paint with ${ch === SOLID ? "solid wall" : ch} (${words})`} onClick=${() => onBrush(ch)}>
      <span class="rv-chip" style=${`background:${colour}`}>${ch === SOLID ? html`<i class="rv-hatch" />` : null}</span>
      <kbd class="rv-key">${ch}</kbd><span class="rv-bname">${words}</span>
      <span class="rv-count" title=${count + " cells"}>${count || ""}</span></button>${extra}</li>`;
  return html`<div class="rv-brushes">
    <ul class="rv-palette" aria-label="the room's brushes">
      ${Object.keys(legend).map((ch) => entry(ch, brushWords(legend[ch]), brushColour(legend[ch], lo, hi),
        counts[ch] || 0, "", html`<${Badge} problems=${problems.filter((d) => under(d.path, join(ptr, "legend", ch)))} />`))}
      ${entry(SOLID, "solid wall", MAP.solid, (counts["."] || 0) + (counts[" "] || 0), " solid")}
      ${missing.map((ch) => entry(ch, "not in the legend", MAP.unknown, counts[ch], " missing", html`<${Button} small
        icon="plus" title=${`Add "${ch}" to the legend, as a floor`} onClick=${() => store.set(join(ptr, "legend"),
          { ...legend, [ch]: 0 }, "add brush " + ch)} />`))}
    </ul>
    <div class="rv-row-actions"><${Menu} id="rv-add-brush" icon="plus" label="Add a brush" items=${BRUSH_KINDS.map((k) => (
      { id: "brush-" + k, label: BRUSH_WORDS[k], hint: KIND_HINTS[k], onClick: () => add(k) }))} /></div>
    ${brush && brush !== SOLID && brush in legend ? html`<${BrushEditor} ptr=${ptr} room=${room} letter=${brush}
      onBrush=${onBrush} count=${counts[brush] || 0} />` : brush === SOLID ? html`<p class="rv-help">Solid wall: no
      floor at all. The room's walls go round it, so it makes the room's outline: paint it to cut the room's
      shape.</p>` : null}
  </div>`;
}

const KIND_HINTS = {
  floor: "A floor at a height", pit: "A hole Link falls into", slope: "A ramp from one height to another",
  stairs: "Steps from one height to another", water: "Water to swim in", exit: "A way out of the scene",
};

function BrushEditor({ ptr, room, letter, onBrush, count }) {
  const bptr = join(ptr, "legend", letter);
  const v = room.legend[letter];
  const p = brushParts(v);
  const label = "edit brush " + letter;
  const set = (parts) => store.set(bptr, brushValue(parts), label);
  const [draft, setDraft] = useState(null);  // (what's typed, until it's kept; null: the brush's letter)
  const name = draft !== null ? draft : letter;
  const rename = (e) => {  // (the input's own letter: a blur can come before the render that saw the last key)
    const n = e.currentTarget.value;
    setDraft(null);
    if (n === letter) return;
    if (n.length !== 1 || n === "." || n === " " || n in room.legend) {
      toast(n.length !== 1 ? "A brush is one letter" : `"${n}" is ${n in room.legend ? "taken" : "not a letter a brush can be"}`);
      return;
    }
    store.batch(`rename brush ${letter} to ${n}`, () => {
      store.move(bptr, join(ptr, "legend", n));
      store.set(join(ptr, "cells"), gridOf(room).cells.map((row) => row.split(letter).join(n)));
    });
    onBrush(n);
  };
  const remove = () => {
    const legend = room.legend;
    const counts = letterCounts(gridOf(room).cells);
    const others = Object.keys(legend).filter((k) => k !== letter);
    const instead = others.sort((a, b) => (counts[b] || 0) - (counts[a] || 0))[0] || SOLID;
    store.batch("delete brush " + letter, () => {
      if (count) store.set(join(ptr, "cells"), gridOf(room).cells.map((row) => row.split(letter).join(instead)));
      store.remove(bptr);
    });
    onBrush(instead);
    toast(count ? `Brush ${letter} deleted: its ${count} cells are ${instead === SOLID ? "solid wall" : instead} now` :
      `Brush ${letter} deleted`, { action: { label: "Undo", fn: () => store.undo() } });
  };
  const n = (key, lbl, help, min, max) => html`<${Row} ptr=${join(bptr, key)} label=${lbl} help=${help}>
    <${NumberInput} value=${p[key]} s=${{ type: "number", minimum: min, maximum: max }} label=${lbl}
      onChange=${(x) => set({ ...p, [key]: x })} /><//>`;
  const kind = p.kind;
  return html`<div class="rv-bedit" data-ptr=${bptr}>
    <div class="rv-bedit-head">
      <label class="rv-letter" title="The letter its cells have"><span>Letter</span><input class="in mono rv-letter-in"
        maxlength="1" value=${name} aria-label="the brush's letter" onInput=${(e) => setDraft(e.currentTarget.value)}
        onBlur=${rename} onKeyDown=${(e) => e.key === "Enter" && e.currentTarget.blur()} /></label>
      <span class="rv-bedit-count">${count === 1 ? "1 cell" : count + " cells"}</span>
      <${Button} small icon="trash" title=${`Delete brush ${letter}${count ? ": its cells take the room's most used brush"
        : ""}`} onClick=${remove}>Delete<//>
    </div>
    ${kind === "unknown" ? html`<p class="rv-help">This isn't a brush the editor knows: its fields are below.</p>` :
      html`<div class="rv-seg" role="radiogroup" aria-label="what it is">${BRUSH_KINDS.map((k) => html`<button
        type="button" key=${k} role="radio" aria-checked=${kind === k} class=${kind === k ? "on" : ""}
        data-kind=${k} title=${KIND_HINTS[k]} onClick=${() => kind !== k && set(brushAs(p, k))}>${BRUSH_WORDS[k]}
        </button>`)}</div>`}
    ${kind === "floor" || kind === "exit" ? n("floor", "Height", "Above the room's floor (a step is about 20, Link " +
      "about 50 tall; he climbs up about his height)", -20000, 20000) : null}
    ${kind === "slope" || kind === "stairs" ? html`
      <${Row} ptr=${join(bptr, kind)} label="Rises toward" help="Up the plan is north">
        <div class="rv-compass" role="radiogroup" aria-label="the way it rises">${["n", "w", "e", "s"].map((d) => html`
          <button type="button" key=${d} class=${"d-" + d + (p.dir === d ? " on" : "")} role="radio"
            aria-checked=${p.dir === d} data-dir=${d} title=${"Rising toward the " + DIR_WORDS[d]}
            onClick=${() => set({ ...p, dir: d })}>${d.toUpperCase()}</button>`)}</div><//>
      ${n("from", "From", "Its height at the end it rises from, above the room's floor", -20000, 20000)}
      ${n("to", "To", "Its height at the high end (at most 3 up for 4 along the run of its cells)", -20000, 20000)}`
      : null}
    ${kind === "water" ? html`${n("floor", "Bottom", "The pool's floor, above the room's floor", -20000, 20000)}
      ${n("water", "Surface", "60 or more over the bottom to swim in; a floor beside it at most 14 over it, to " +
        "climb out onto", -20000, 20000)}` : null}
    ${kind === "exit" ? fieldOf(join(bptr, "exit"), "Leads to") : null}
    ${kind !== "unknown" ? html`
      <${LookPicker} ptr=${join(bptr, "look")} part="floor" label="Its floor" value=${p.look} inherit="the room's floor"
        fallback=${lookParts((room.look || {}).floor, LOOK_DEFAULTS.floor).colour}
        onChange=${(look) => set({ ...p, look })} />
      <${LookPicker} ptr=${join(bptr, "wall")} label="Its sides" value=${p.wall} inherit="the room's walls"
        fallback=${lookParts((room.look || {}).wall, LOOK_DEFAULTS.wall).colour}
        onChange=${(wall) => set({ ...p, wall })} />
      ${kind !== "pit" ? html`<${Row} ptr=${join(bptr, "surface")} label="Underfoot" help="Ice: Link slides; hot: it
        burns"><${Select} options=${SURFACES} value=${p.surface} blank="as its look" label="underfoot"
        onChange=${(s) => set({ ...p, surface: s })} /><//>` : null}` : null}
    <${Fold} title="All its fields" initial=${kind === "unknown"} ptrs=${[]} id="brush-form">
      ${fieldOf(bptr, "Brush " + letter)}<//>
  </div>`;
}

// ---------------------------------------------------------------------------------------------------------------------
// The room's size: a row or a column added or taken away at an edge

export function EdgeSize({ room, onEdge }) {
  const g = gridOf(room);
  const btn = (edge, delta) => {
    const size = edge === "e" || edge === "w" ? g.cols : g.rows;
    const what = edge === "e" || edge === "w" ? "column" : "row";
    const dis = delta > 0 ? size >= GRID_MAX : size <= 1;
    return html`<button type="button" class="rv-edge-btn" data-edge=${edge + (delta > 0 ? "+" : "-")} disabled=${dis}
      title=${`${delta > 0 ? "Add a" : "Take away the"} ${what} ${delta > 0 ? "along" : "on"} the ${EDGE_WORDS[edge]} edge`}
      onClick=${() => onEdge(edge, delta)}><${Icon} name=${delta > 0 ? "plus" : "x"} size=${11} /></button>`;
  };
  const W = 92, H = 64, k = Math.min(W / Math.max(1, g.cols), H / Math.max(1, g.rows));
  return html`<div class="rv-size">
    <div class="rv-edge-grid">
      <div class="rv-edge n">${btn("n", 1)}${btn("n", -1)}</div>
      <div class="rv-edge w">${btn("w", 1)}${btn("w", -1)}</div>
      <div class="rv-edge-room"><span style=${`width:${Math.max(6, g.cols * k)}px;height:${Math.max(6, g.rows * k)}px`}>
        </span></div>
      <div class="rv-edge e">${btn("e", 1)}${btn("e", -1)}</div>
      <div class="rv-edge s">${btn("s", 1)}${btn("s", -1)}</div>
    </div>
    <p class="rv-size-words"><strong>${g.cols}</strong> by <strong>${g.rows}</strong> cells,
      ${g.cols * g.cell} by ${g.rows * g.cell} units</p>
  </div>`;
}

export function Ceiling({ ptr, room }) {
  return html`<${Row} ptr=${join(ptr, "ceiling")} label="Ceiling" help="Untick it for a room open to the sky">
    <label class="check"><input type="checkbox" checked=${room.ceiling !== false} aria-label="a ceiling"
      onChange=${(e) => (e.currentTarget.checked ? store.remove(join(ptr, "ceiling"), "a ceiling") :
        store.set(join(ptr, "ceiling"), false, "no ceiling"))} /><span>${room.ceiling !== false ? "yes" :
      "open to the sky"}</span></label><//>`;
}

export function GridRoomFields({ ptr, room, onEdge }) {
  return html`
    ${fieldOf(join(ptr, "name"), "Name")}
    <${Row} ptr=${join(ptr, "cells")} label="Size"><${EdgeSize} room=${room} onEdge=${onEdge} /><//>
    ${fieldOf(join(ptr, "cell"), "Cell size")}
    ${fieldOf(join(ptr, "floor"), "Floor height")}
    ${fieldOf(join(ptr, "height"), "Wall height")}
    <${Ceiling} ptr=${ptr} room=${room} />
    ${fieldOf(join(ptr, "kind"), "Kind of room")}
    <${Unknowns} ptr=${ptr} room=${room} kind="gridRoom" />`;
}

// A box room's size: wide and deep, its north-west corner kept
function BoxSize({ ptr, room }) {
  const b = Array.isArray(room.box) && room.box.length === 4 ? room.box : [0, 0, 600, 600];
  const x0 = Math.min(b[0], b[2]), z0 = Math.min(b[1], b[3]);
  const wide = Math.abs(b[2] - b[0]), deep = Math.abs(b[3] - b[1]);
  const s = { type: "number", minimum: 120, maximum: 6000 };
  return html`<${Row} ptr=${join(ptr, "box")} label="Size" help="Or drag its edges on the plan (120 to 6000 a side)">
    <div class="tuple"><label class="ax"><span>wide</span><${NumberInput} small value=${wide} s=${s} label="wide"
      onChange=${(w) => store.set(join(ptr, "box"), [x0, z0, x0 + w, z0 + deep], "size the room")} /></label>
    <label class="ax"><span>deep</span><${NumberInput} small value=${deep} s=${s} label="deep"
      onChange=${(d) => store.set(join(ptr, "box"), [x0, z0, x0 + wide, z0 + d], "size the room")} /></label></div><//>`;
}

// A colour in one line: its well, its numbers in words, and back to the kit's own (a value that isn't a colour keeps
// the forms' field, with its problem, to be put right there)
function ColourRow({ ptr, label, value, fallback }) {
  if (value !== undefined && !isColour(value)) return fieldOf(ptr, label);
  const c = value === undefined ? fallback : value;
  return html`<${Row} ptr=${ptr} label=${label} help=${value === undefined ? "The kit's own" : null}>
    <div class="rv-colour-row"><label class="rv-colour"><input type="color" value=${hex(c)} aria-label=${label}
      onInput=${(e) => store.set(ptr, fromHex(e.currentTarget.value), label.toLowerCase())} /></label>
      <span class="rv-dim">${c.map((n) => n | 0).join(", ")}</span>
      ${value !== undefined ? html`<${Button} small icon="x" title="Back to the kit's own"
        onClick=${() => store.remove(ptr, label.toLowerCase())} />` : null}</div><//>`;
}

export function BoxRoomFields({ ptr, room }) {
  return html`
    ${fieldOf(join(ptr, "name"), "Name")}
    <${BoxSize} ptr=${ptr} room=${room} />
    ${fieldOf(join(ptr, "floor"), "Floor height")}
    ${fieldOf(join(ptr, "height"), "Wall height")}
    <${Ceiling} ptr=${ptr} room=${room} />
    ${fieldOf(join(ptr, "kind"), "Kind of room")}
    <${ColourRow} ptr=${join(ptr, "floor_color")} label="Floor colour" value=${room.floor_color}
      fallback=${LOOK_DEFAULTS.floor} />
    <${ColourRow} ptr=${join(ptr, "wall_color")} label="Wall colour" value=${room.wall_color}
      fallback=${LOOK_DEFAULTS.wall} />
    <${Unknowns} ptr=${ptr} room=${room} kind="boxRoom" />`;
}

// The room's looks: its floor's, its walls' and its ceiling's
export function Looks({ ptr, room }) {
  const look = room.look && typeof room.look === "object" && !Array.isArray(room.look) ? room.look : null;
  const put = (part, v) => {
    const label = "the room's " + part + " look";
    if (v === undefined) {
      if (look && part in look) store.remove(join(ptr, "look", part), label);
    } else if (look) store.set(join(ptr, "look", part), v, label);
    else store.set(join(ptr, "look"), { [part]: v }, label);
  };
  const words = { floor: "Floor", wall: "Walls", ceiling: "Ceiling" };
  return ["floor", "wall", "ceiling"].map((part) => html`<${LookPicker} key=${part} part=${part} ptr=${join(ptr, "look", part)}
    label=${words[part]} value=${look ? look[part] : undefined} fallback=${LOOK_DEFAULTS[part]}
    inherit=${"the kit's " + (part === "wall" ? "walls" : part)} onChange=${(v) => put(part, v)} />`);
}

// The spawns in this room (the scene's list), each chosen with a click
export function Spawns({ si, ri, room, selected, onSelect }) {
  const spawns = useProject((p) => get(p, `/scenes/${si}/spawns`));
  const here = (Array.isArray(spawns) ? spawns : []).map((s, i) => [s, i]).filter(([s]) => spawnHere(s, room, ri));
  if (!here.length) return html`<p class="rv-help">No spawn here: Link comes in at a spawn. Add one with the
    toolbar's Spawn.</p>`;
  return html`<ul class="rv-rows">${here.map(([s, i]) => {
    const p = `/scenes/${si}/spawns/${i}`;
    return html`<li key=${i}><button type="button" class=${"rv-rowbtn" + (selected === p ? " on" : "")} data-ptr=${p}
      onClick=${() => onSelect(p)}><span class="rv-spawn-mark" />Spawn ${i}${s.name ? " " + s.name : ""}
      <span class="rv-dim">${Array.isArray(s.cell) ? `cell ${s.cell.join(", ")}` : Array.isArray(s.pos) ?
        `at ${s.pos.join(", ")}` : ""}${typeof s.yaw === "number" ? `, facing ${s.yaw}°` : ""}</span></button></li>`;
  })}</ul>`;
}

export { fieldOf };
