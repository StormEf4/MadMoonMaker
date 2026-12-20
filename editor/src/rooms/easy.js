// The room in simple mode (EASY.md, "The screen": the palette, the room, the 3D peek). The palette down the left
// (rooms/palette-view.js), the plan as big as it fits (rooms/plan.js, drawing things as their pictures), the 3D peek in
// a corner (swapped with the plan, or hidden), and the room's own settings behind its Room button. The maker chooses a
// part and clicks the room to put it (Shift keeps putting, Escape stops), or a ground tool and paints with it
// (rooms/ground.js: heights as steps, the letters kept out of sight); drags a part to move it, turns it with Q and E,
// and takes it away with Delete or the eraser, Undo in the toast. Each is one step of the undo, through the store.
import { html, useEffect, useLayoutEffect, useMemo, useRef, useState } from "../lib/html.js";
import { get, join } from "../lib/pointer.js";
import { currentSelection, navigate, select, useSelection } from "../nav.js";
import { store, useProject } from "../store.js";
import { Icon, toast } from "../ui/index.js";
import { Art } from "../ui/art.js";
import { sfx } from "../ui/sfx.js";
import { useMode } from "../mode.js";
import { Room3D } from "./room3d.js";
import { Plan, rampColour } from "./plan.js";
import { roomOverlays } from "./overlays.js";
import { palettePart } from "./palette.js";
import { RIcon } from "./icons.js";
import { LookPicker } from "./look.js";
import { usePreview } from "./view.js";
import { FLOOR_STEPS, STEP, STEPS_MAX, Stroke, dirArrow, groundTool, groundWords, stepsWords, turned } from "./ground.js";
import { artOf, fitsMove, wordsOf } from "./easy-parts.js";
import { Palette, remember, showCategory } from "./palette-view.js";
import { GRID_MAX, LOOK_DEFAULTS, gridOf, heightIn, heightRange, resized, spawnHere } from "./model.js";
import { pretty, sceneTitle } from "../easy/words.js";
import { lists } from "../manifest.js";

const ROOM = /^\/scenes\/(\d+)\/rooms\/(\d+)$/;
const RANGE = [0, STEPS_MAX * STEP];  // (the plan's colours run over the Floor tool's steps at least)
const SNAP = 10;
const snap = (v) => Math.round(v / SNAP) * SNAP;
const EDGES = { n: "top", s: "bottom", w: "left", e: "right" };
// What the maker last chose, kept from room to room
const prefs = { steps: 1, depth: "deep", dir: "n", peek: "corner", exitTo: "back" };

const TOOL_SAYS = {
  floor: "Drag on the room to paint floor",
  raise: "Click or drag: the ground goes up a step",
  lower: "Click or drag: the ground goes down a step",
  pit: "Drag on the room to dig a pit",
  water: "Drag on the room to fill it with water",
  stairs: "Drag the way the stairs go up",
  slope: "Drag the way the slope goes up",
  wall: "Drag on the room to build solid wall",
  exit: "Paint where Link steps to leave",
  eraser: "Click a part to take it away, or drag over ground to make it plain floor",
};

// Whether a side of the room may move to make it the rect [x0, z0, x1, z1]: never a side that meets another room (a
// door joins them there: moved, the door would hang in the air), and never into another room or nearer one than the
// game allows (rooms.py, check_touching: walls back to back under Link's push send him through them)
const PUSH = 38, MEETS = 41;
const rectOf = (room) => {
  if (Array.isArray(room.box) && room.box.length === 4) {
    const b = room.box;
    return [Math.min(b[0], b[2]), Math.min(b[1], b[3]), Math.max(b[0], b[2]), Math.max(b[1], b[3])];
  }
  const g = gridOf(room);
  return [g.at[0], g.at[1], g.at[0] + g.cols * g.cell, g.at[1] + g.rows * g.cell];
};
const spanOf = (room) => {
  const y = typeof room.floor === "number" ? room.floor : 0;
  return [y - 480, y + (typeof room.height === "number" ? room.height : 240)];
};
export function sideWhy(rooms, ri, edge, next) {
  const me = rooms[ri], was = rectOf(me), [y0, y1] = spanOf(me);
  const near = (a, b, by) => Math.min(a[2], b[2]) - Math.max(a[0], b[0]) > -by && Math.min(a[3], b[3]) - Math.max(a[1], b[1]) > -by;
  for (let i = 0; i < rooms.length; i++) {
    const o = rooms[i];
    if (i === ri || !o || typeof o !== "object" || (!Array.isArray(o.cells) && !Array.isArray(o.box))) continue;
    const [b0, b1] = spanOf(o);
    if (b1 <= y0 || y1 <= b0) continue;
    const r = rectOf(o);
    const name = typeof o.name === "string" && o.name ? pretty(o.name) : "the room next to it";
    const horiz = edge === "e" || edge === "w";
    const along = horiz ? Math.min(was[3], r[3]) - Math.max(was[1], r[1]) : Math.min(was[2], r[2]) - Math.max(was[0], r[0]);
    const gap = edge === "e" ? r[0] - was[2] : edge === "w" ? was[0] - r[2] : edge === "s" ? r[1] - was[3] : was[1] - r[3];
    if (along > 0 && gap > -1 && gap < MEETS) return `This side meets ${name}, so it stays where it is`;
    if (near(next, r, PUSH) && !near(was, r, PUSH)) return `That's too close to ${name}`;
  }
  return null;
}

export function EasyRoomView({ ptr }) {
  const room = useProject((p) => get(p, ptr));
  if (!room || typeof room !== "object" || Array.isArray(room)) {
    return html`<p class="rc-gone">This room isn't here any more.</p>`;
  }
  const [, si, ri] = ROOM.exec(ptr);
  return html`<${EasyRoom} key=${ptr} ptr=${ptr} si=${+si} ri=${+ri} />`;
}

const typeOf = (p) => (/\/pieces\/\d+$/.test(p) ? "piece" : /\/spawns\/\d+$/.test(p) ? "spawn" : "thing");

// Pointers taken out of their lists, the last of each list first (so the others keep their places)
function removeAll(ptrs) {
  const index = (p) => +p.slice(p.lastIndexOf("/") + 1);
  for (const p of [...ptrs].sort((a, b) => index(b) - index(a))) store.remove(p);
}

// A room renamed, and everything in its scene that names it (its ways, its start points, a room to clear)
function renameRoom(si, ri, name) {
  const scene = store.get(`/scenes/${si}`);
  const room = scene.rooms[ri];
  const old = typeof room.name === "string" ? room.name : null;
  const fix = (v) => {
    if (Array.isArray(v)) return v.map(fix);
    if (!v || typeof v !== "object") return v;
    const o = {};
    for (const [k, x] of Object.entries(v)) o[k] = (k === "room" || k === "cleared") && x === old ? name : fix(x);
    return o;
  };
  store.batch("name the room", () => {
    store.set(`/scenes/${si}/rooms/${ri}/name`, name);
    if (old === null) return;
    if (Array.isArray(scene.doors)) {
      store.set(`/scenes/${si}/doors`, scene.doors.map((d) => (d && Array.isArray(d.rooms) ?
        { ...d, rooms: d.rooms.map((r) => (r === old ? name : r)) } : d)));
    }
    if (Array.isArray(scene.spawns)) store.set(`/scenes/${si}/spawns`, fix(scene.spawns));
    store.set(`/scenes/${si}/rooms`, store.get(`/scenes/${si}/rooms`).map((r) => fix(r)));
  });
}

// ---------------------------------------------------------------------------------------------------------------------
// The hover line: what's under the pointer, in words (its own state, so a hover renders only it)

function Status({ bind, hint, room }) {
  const [info, setInfo] = useState(null);
  bind.current = setInfo;
  let text = "";
  if (info && info.hit) text = info.hit.words;
  else if (info && info.edge) text = "Drag the edge to make the room bigger or smaller";
  else if (info && info.cell) {  // (the room as it is now: a stroke or an undo under a still pointer changes it)
    const row = Array.isArray(room.cells) ? room.cells[info.cell[1]] : null;
    const letter = typeof row === "string" && info.cell[0] < row.length ? row[info.cell[0]] : info.letter;
    text = groundWords(letter, (room.legend || {})[letter], dungeonTitle);
  }
  return html`<div class="rv-status rc-status"><span class="rv-where" data-toast-home="room">${text}</span>
    <span class="rv-hint">${hint}</span></div>`;
}

// ---------------------------------------------------------------------------------------------------------------------
// What the maker holds: its picture, what to do with it, its choices, and Stop

// A dungeon of the project's by its title card's words, by its name
function dungeonTitle(name) {
  const scenes = Array.isArray(store.project.scenes) ? store.project.scenes : [];
  const i = scenes.findIndex((sc) => sc && sc.name === name);
  return i < 0 ? null : sceneTitle(store.project, i);
}

// Where the Exit tool's way out leads: back where Link came in (the default), another dungeon of the project's (its
// first start point), or a place of the game's (its entrance's first spawn), in words
const PLACES_SKIP = /^(MOD_MAKER_|UNSET_)|CUTSCENE|^OPENING_DUNGEON$|^GROTTOS$/;
const exitKey = (to) => (to && typeof to.game === "string" ? "game:" + to.game : to && typeof to.scene === "string" ?
  "scene:" + to.scene : "back");
const exitOf = (key) => (key.startsWith("scene:") ? { scene: key.slice(6), spawn: 0 } : key.startsWith("game:") ?
  { game: key.slice(5), spawn: 0 } : "back");
const placeWords = (n) => n.toLowerCase().replace(/_+/g, " ").replace(/\b[a-z]/g, (c) => c.toUpperCase());

function ExitPicker({ to, si, onTo }) {
  const scenes = useProject((p) => p.scenes);
  const others = (Array.isArray(scenes) ? scenes : []).map((sc, i) => ({ sc, i }))
    .filter(({ sc, i }) => i !== si && sc && typeof sc.name === "string" && Array.isArray(sc.spawns) && sc.spawns.length);
  const places = lists.entrances.filter((n) => !PLACES_SKIP.test(n));
  return html`<label class="rc-hand-opt"><span class="rc-opt-words rc-leads">Leads</span>
    <select class="in rc-select" data-exit-to aria-label="where the way out leads" value=${exitKey(to)}
      onChange=${(e) => onTo(exitOf(e.currentTarget.value))}>
      <option value="back">Back where Link came in</option>
      ${others.length ? html`<optgroup label="Your other dungeons">${others.map(({ sc, i }) => html`<option key=${i}
        value=${"scene:" + sc.name}>${sceneTitle(store.project, i)}</option>`)}</optgroup>` : null}
      ${places.length ? html`<optgroup label="Places in the game">${places.map((n) => html`<option key=${n}
        value=${"game:" + n}>${placeWords(n)}</option>`)}</optgroup>` : null}
    </select></label>`;
}

function StairPicker({ steps, onSteps, lo, hi }) {
  return html`<div class="rc-stair" role="radiogroup" aria-label="How high">${FLOOR_STEPS.map(({ steps: n, height }) =>
    html`<button type="button" key=${n} role="radio" aria-checked=${n === steps} data-steps=${n}
      class=${"rc-step" + (n === steps ? " on" : "")} title=${n ? stepsWords(height) : "Ground level"}
      onClick=${() => onSteps(n)}><span style=${`height:${7 + n * 4}px;background:${rampColour(height, lo, hi)}`} />
    </button>`)}</div>`;
}

function Hand({ armed, tile, steps, depth, dir, exitTo, si, range, onSteps, onDepth, onDir, onExitTo, onStop }) {
  if (!armed || !tile) return null;
  const tool = armed.type === "tool" ? armed.id : null;
  const says = tool ? TOOL_SAYS[tool] : `Click the room to put ${/^[aeiou]/i.test(tile.label) ? "an" : "a"} ` +
    tile.label.toLowerCase();
  return html`<div class="rc-hand" data-hand=${armed.id}>
    <${Art} name=${tile.art} size=${34} title=${tile.label} />
    <div class="rc-hand-words"><strong>${tile.label}</strong><span>${says}</span></div>
    ${tool === "floor" ? html`<div class="rc-hand-opt"><${StairPicker} steps=${steps} onSteps=${onSteps}
      lo=${range[0]} hi=${range[1]} /><span class="rc-opt-words">${steps ? stepsWords(steps * STEP) : "Ground level"}
      </span></div>` : null}
    ${tool === "water" ? html`<div class="rc-seg" role="radiogroup" aria-label="How deep">${[["shallow", "Shallow",
      "Link wades through it"], ["deep", "Deep", "Link swims in it"]].map(([id, label, tip]) => html`<button type="button"
      key=${id} role="radio" aria-checked=${depth === id} class=${depth === id ? "on" : ""} data-depth=${id}
      title=${tip} onClick=${() => onDepth(id)}>${label}</button>`)}</div>` : null}
    ${tool === "stairs" || tool === "slope" ? html`<div class="rc-hand-opt"><span class="rc-arrow"
      title="The way it goes up">${dirArrow(dir)}</span><button type="button" class="rc-btn" data-turn="1"
      title="Turn the way it goes up (a drag sets it too)" onClick=${() => onDir(turned(dir))}>Turn</button></div>` :
      null}
    ${tool === "exit" ? html`<${ExitPicker} to=${exitTo} si=${si} onTo=${onExitTo} />` : null}
    <button type="button" class="rc-stop" title="Put it down (Esc)" aria-label="Put it down" onClick=${onStop}>
      <${Icon} name="x" size=${16} /></button>
  </div>`;
}

// A room with nothing in it yet (no part, no scenery, its floor all one): an invitation in the held part's place, and
// the button that picks up a first part (Things, Chest), so the next click on the floor puts it
const arr = (v) => (Array.isArray(v) ? v : []);
function untouched(room) {
  if (arr(room.put).length || arr(room.pieces).length) return false;
  const rows = arr(room.cells);
  const first = rows.length && typeof rows[0] === "string" ? rows[0][0] : null;
  return rows.every((row) => typeof row === "string" && [...row].every((c) => c === first));
}

function Invite({ onStart }) {
  return html`<div class="rc-invite" data-invite="empty-room">
    <${Art} name="chest" size=${34} />
    <span class="rc-invite-words">This room is empty: choose a part on the left, then click the floor.</span>
    <button type="button" class="rc-btn rc-invite-go" data-invite-go onClick=${onStart}>Start with a chest</button>
  </div>`;
}

// ---------------------------------------------------------------------------------------------------------------------
// The room's own settings: its name, its size, its ceiling, its looks

function SizeEdges({ room, grid, onEdge }) {
  const g = grid ? gridOf(room) : null;
  const b = !grid && Array.isArray(room.box) ? room.box : [0, 0, 600, 600];
  const cols = grid ? g.cols : Math.round(Math.abs(b[2] - b[0]) / 100);
  const rows = grid ? g.rows : Math.round(Math.abs(b[3] - b[1]) / 100);
  const k = Math.min(96 / Math.max(1, cols), 64 / Math.max(1, rows));
  const btn = (edge, delta) => html`<button type="button" class="rc-edge-btn" data-edge=${edge + (delta > 0 ? "+" : "-")}
    title=${`${delta > 0 ? "Bigger" : "Smaller"} on the ${EDGES[edge]}`} aria-label=${`${delta > 0 ? "bigger" :
    "smaller"} on the ${EDGES[edge]}`} onClick=${() => onEdge(edge, delta)}>${delta > 0 ? "+" : "−"}</button>`;
  return html`<div class="rc-size">
    <div class="rc-size-grid">
      <div class="rc-edge n">${btn("n", -1)}${btn("n", 1)}</div>
      <div class="rc-edge w">${btn("w", -1)}${btn("w", 1)}</div>
      <div class="rc-size-room"><span style=${`width:${Math.max(8, cols * k)}px;height:${Math.max(8, rows * k)}px`} />
      </div>
      <div class="rc-edge e">${btn("e", -1)}${btn("e", 1)}</div>
      <div class="rc-edge s">${btn("s", -1)}${btn("s", 1)}</div>
    </div>
    <p class="rc-size-words">${grid ? `${cols} by ${rows} squares` : `About ${cols} by ${rows} squares`}. Or drag its
      edges on the plan.</p>
  </div>`;
}

// A choice's sound, once for a run of them (a colour dragged in its picker changes it at every move)
let lastPick = 0;
const pickSound = () => {
  const t = Date.now();
  if (t - lastPick > 400) sfx("pick");
  lastPick = t;
};

function RoomSettings({ ptr, si, ri, room, grid, onEdge, onClose }) {
  const box = useRef(null);
  // What's typed, until it's kept (null: the room's own name, shown as the maker reads it everywhere else: "Room 1" for
  // room1, kept as it is unless it's changed). No effect copies the name in: one run a frame after the box opens would
  // wipe what was typed in that frame.
  const [draft, setDraft] = useState(null);
  const shown = typeof room.name === "string" ? pretty(room.name) : "";
  const name = draft !== null ? draft : shown;
  useEffect(() => {
    const away = (e) => {
      if (box.current && !box.current.contains(e.target) && !e.target.closest("[data-room-button]")) onClose();
    };
    document.addEventListener("pointerdown", away);
    return () => document.removeEventListener("pointerdown", away);
  }, []);
  const rename = (typed) => {  // (the input's own words: a blur can come before the render that saw the last key)
    const n = String(typed).trim();
    setDraft(null);
    if (n === (room.name || "") || n === shown) return;
    const rooms = store.get(`/scenes/${si}/rooms`) || [];
    if (!n || rooms.some((r, i) => i !== ri && r && r.name === n)) {
      toast(n ? "Another room has that name" : "A room needs a name");
      return;
    }
    renameRoom(si, ri, n);
    sfx("done");
  };
  const look = room.look && typeof room.look === "object" && !Array.isArray(room.look) ? room.look : null;
  const setLook = (part, v) => pickSound() || store.batch("the room's look", () => {
    if (v === undefined) {
      if (look && part in look) store.remove(join(ptr, "look", part));
    } else if (look) store.set(join(ptr, "look", part), v);
    else store.set(join(ptr, "look"), { [part]: v });
  });
  const setColour = (key, v) => pickSound() || store.batch("the room's colour", () => (v === undefined ?
    (room[key] !== undefined && store.remove(join(ptr, key))) : store.set(join(ptr, key), v)));
  const outdoor = !!store.get(`/scenes/${si}/outdoor`);  // (a room under the sky is open unless it says otherwise)
  const open = room.ceiling === false || (room.ceiling === undefined && outdoor);
  const setCeiling = (on) => sfx("pick") || store.batch(on ? "a ceiling" : "open to the sky", () => (on === !outdoor ?
    room.ceiling !== undefined && store.remove(join(ptr, "ceiling")) : store.set(join(ptr, "ceiling"), on)));
  return html`<div class="rc-pop" ref=${box} role="dialog" aria-label="The room">
    <label class="rc-field"><span>Name</span><input class="in" value=${name} aria-label="the room's name"
      onInput=${(e) => setDraft(e.currentTarget.value)} onBlur=${(e) => rename(e.currentTarget.value)}
      onKeyDown=${(e) => e.key === "Enter" && e.currentTarget.blur()} /></label>
    <div class="rc-field"><span>Size</span><${SizeEdges} room=${room} grid=${grid} onEdge=${onEdge} /></div>
    <div class="rc-field"><span>Above</span><div class="rc-seg" role="radiogroup" aria-label="its ceiling">
      <button type="button" role="radio" aria-checked=${!open} class=${!open ? "on" : ""} data-ceiling="on"
        onClick=${() => open && setCeiling(true)}>A ceiling</button>
      <button type="button" role="radio" aria-checked=${open} class=${open ? "on" : ""} data-ceiling="off"
        onClick=${() => !open && setCeiling(false)}>
        Open sky</button></div></div>
    ${grid ? html`
      <${LookPicker} ptr=${join(ptr, "look", "floor")} label="Floor" value=${look ? look.floor : undefined}
        fallback=${LOOK_DEFAULTS.floor} inherit="the usual floor" onChange=${(v) => setLook("floor", v)} />
      <${LookPicker} ptr=${join(ptr, "look", "wall")} label="Walls" value=${look ? look.wall : undefined}
        fallback=${LOOK_DEFAULTS.wall} inherit="the usual walls" onChange=${(v) => setLook("wall", v)} />` : html`
      <${LookPicker} colourOnly ptr=${join(ptr, "floor_color")} label="Floor" value=${room.floor_color}
        fallback=${LOOK_DEFAULTS.floor} inherit="the usual floor" onChange=${(v) => setColour("floor_color", v)} />
      <${LookPicker} colourOnly ptr=${join(ptr, "wall_color")} label="Walls" value=${room.wall_color}
        fallback=${LOOK_DEFAULTS.wall} inherit="the usual walls" onChange=${(v) => setColour("wall_color", v)} />`}
  </div>`;
}

// ---------------------------------------------------------------------------------------------------------------------
// The room

function EasyRoom({ ptr, si, ri }) {
  const editorMode = useMode();
  const room = useProject((p) => get(p, ptr));
  const project = useProject((p) => p);
  const grid = Array.isArray(room.cells) || !Array.isArray(room.box);
  const spawns = useProject((p) => get(p, `/scenes/${si}/spawns`));
  const selected = useSelection();
  const [armed, setArmed0] = useState(null);  // what the maker holds: {type: "tool" | "part", id}
  const [steps, setSteps0] = useState(prefs.steps);
  const [depth, setDepth0] = useState(prefs.depth);
  const [dir, setDir0] = useState(prefs.dir);
  const [exitTo, setExitTo0] = useState(prefs.exitTo);
  const [peek, setPeek0] = useState(prefs.peek);
  const [settings, setSettings] = useState(false);
  const [marked, setMarked] = useState(null);
  const setSteps = (n) => setSteps0((prefs.steps = n));
  const setDepth = (d) => setDepth0((prefs.depth = d));
  const setDir = (d) => setDir0((prefs.dir = d));
  const setExitTo = (to) => {
    sfx("pick");
    setExitTo0((prefs.exitTo = to));
  };
  const setPeek = (p) => setPeek0((prefs.peek = p));
  const setArmed = (a) => {
    setArmed0(a);
    if (a) {
      sfx("pick");
      if (currentSelection()) select(null);  // (a part picked up: the chosen one's bubble goes)
    }
  };
  const preview = usePreview(si, ri, "room", peek !== "hidden");
  const canvas = useRef(null);
  const planBox = useRef(null);
  const plan = useRef(null);
  const three = useRef(null);
  const status = useRef(() => {});
  const S = useRef({});

  // What's drawn on the plan: the pieces, the things and the start points here, each with its pointer
  const things = useMemo(() => {
    const out = [];
    (Array.isArray(room.pieces) ? room.pieces : []).forEach((v, i) => out.push({ ptr: join(ptr, "pieces", i), type: "piece", value: v }));
    (Array.isArray(room.put) ? room.put : []).forEach((v, i) => out.push({ ptr: join(ptr, "put", i), type: "thing", value: v }));
    (Array.isArray(spawns) ? spawns : []).forEach((s, i) => spawnHere(s, room, ri) &&
      out.push({ ptr: `/scenes/${si}/spawns/${i}`, type: "spawn", value: s }));
    return out;
  }, [room, spawns]);
  const ways = useMemo(() => ((preview.answer && preview.answer.markers) || []).filter((m) => m.type === "way" &&
    Array.isArray(m.rooms) && m.rooms.includes(ri)), [preview.answer]);
  const [lo, hi] = grid ? heightRange(room.legend || {}, { dry: true }) : [0, 0];
  const range = [Math.min(lo, RANGE[0]), Math.max(hi, RANGE[1])];

  // What a part's place and fits are given: where the maker clicked, in the game's terms
  const ctxAt = ({ cell, x, z }) => {
    const r = S.current.room;
    let y = typeof r.floor === "number" ? r.floor : 0;
    if (cell && S.current.grid) y += heightIn(gridOf(r).cells, r.legend || {}, cell[0], cell[1]) || 0;
    return { ptr, si, ri, room: r, project: store.project, at: [x, z], cell: cell || null, y };
  };
  const part = armed && armed.type === "part" ? palettePart(armed.id) : null;
  const placing = useMemo(() => (part ? { art: part.art, label: part.label,
    fits: (at) => (part.fits ? part.fits(ctxAt(at)) : null) } : null), [part, room, spawns]);
  const tile = armed ? (armed.type === "tool" ? groundTool(armed.id) : part) : null;
  useEffect(() => {  // (a part another lane took away, a room with no ground: put it down)
    if (armed && (!tile || (armed.type === "tool" && !grid && armed.id !== "eraser"))) setArmed0(null);
  });

  // The actions, kept in a ref so the plan's calls and the keys always see the latest
  const A = S.current;
  A.room = room;
  A.grid = grid;
  A.armed = armed;
  A.things = things;
  A.ways = ways;
  // The cells a way out keeps off, each with its reason (rooms.py's rules): a start point's (Link would come in on it),
  // a scenery piece's (it stands on plain floor), and the floor in front of a door, on this side (a way's floor is dry
  // and plain DOOR_FLOOR out from it)
  A.exitAvoid = () => {
    const out = new Map();
    const g = gridOf(A.room);
    const cellOf = (x, z) => [Math.floor((x - g.at[0]) / g.cell), Math.floor((z - g.at[1]) / g.cell)];
    for (const w of A.ways || []) {
      if (!Array.isArray(w.pos)) continue;
      const half = Math.max((w.wide || 120) / 2, 70) + g.cell / 2;
      for (let r = 0; r < g.rows; r++) {
        for (let c = 0; c < g.cols; c++) {
          const x = g.at[0] + (c + 0.5) * g.cell, z = g.at[1] + (r + 0.5) * g.cell;
          if (Math.abs(x - w.pos[0]) < half && Math.abs(z - w.pos[2]) < half) {
            out.set(c + "," + r, "A door needs plain floor in front of it: put the way out further off");
          }
        }
      }
    }
    for (const t of A.things || []) {
      if (t.type !== "spawn" && t.type !== "piece") continue;
      const v = t.value || {};
      const at = Array.isArray(v.cell) ? v.cell : Array.isArray(v.pos) ? cellOf(v.pos[0], v.pos[2]) :
        Array.isArray(v.at) ? cellOf(v.at[0], v.at[1]) : null;
      if (at) out.set(at.join(), t.type === "spawn" ? "Link starts there: a way out can't go under a start point" :
        "Scenery stands there: a way out goes on open floor");
    }
    return out;
  };
  A.floorY = (cell) => (cell ? heightIn(gridOf(A.room).cells, A.room.legend || {}, cell[0], cell[1]) : null);
  // Where a part can be moved: where it could be put (a drag shows why not as it goes; a nudge says it)
  A.moveWhy = (p, cell) => {
    const v = store.get(p);
    return A.grid && cell && v && typeof v === "object" ?
      fitsMove({ ...ctxAt({ cell, x: 0, z: 0 }), self: v }, typeOf(p)) : null;
  };
  A.move = (p, m) => {
    const v = store.get(p);
    if (!v || typeof v !== "object") return;
    const why = A.moveWhy(p, m.cell);
    if (why) {
      toast(why);
      sfx("hint");
      return;
    }
    let next = null;
    if (m.cell && Array.isArray(v.cell)) next = { ...v, cell: m.cell };
    else if (Array.isArray(v.pos)) {
      const a = A.floorY(m.from), b = A.floorY(m.cell);
      next = { ...v, pos: [v.pos[0] + m.dx, v.pos[1] + (a !== null && b !== null ? b - a : 0), v.pos[2] + m.dz] };
    } else if (Array.isArray(v.at)) next = { ...v, at: [v.at[0] + m.dx, v.at[1] + m.dz] };
    else if (m.cell) next = { ...v, cell: m.cell };
    if (!next) return;
    store.batch("move " + wordsOf(v, typeOf(p)).toLowerCase(), () => store.set(p, next));
    sfx("place");
  };
  A.place = (at) => {
    const pt = A.armed && A.armed.type === "part" ? palettePart(A.armed.id) : null;
    if (!pt) return;
    let made = null;
    try {
      made = pt.place(ctxAt(at));
    } catch (e) {
      console.error(`the ${pt.id} part's place failed:`, e);
    }
    if (!at.shift) setArmed0(null);
    if (made) {
      remember(pt.id);
      select(made);
      setMarked(null);
      sfx("place");
    }
  };
  A.ground = (stroke, erased) => {
    const res = stroke ? stroke.result() : null;
    if (stroke && stroke.problem && !res) toast(stroke.problem);
    if (!res && !erased.length) return;
    if (stroke && stroke.problem) {  // (too steep: put, and said, with its undo at hand)
      toast(stroke.problem, { action: { label: "Undo", fn: () => store.undo() && sfx("undo") } });
    }
    const tool = stroke ? stroke.tool : "eraser";
    const names = erased.map((p) => wordsOf(store.get(p), typeOf(p)));
    store.batch(erased.length && !res ? "take away " + names.join(", ").toLowerCase() : "the " + tool, () => {
      if (res && res.legend) store.set(join(ptr, "legend"), res.legend);
      if (res && res.cells) store.set(join(ptr, "cells"), res.cells);
      if (res && typeof res.height === "number") store.set(join(ptr, "height"), res.height);
      removeAll(erased);
    });
    remember(tool);
    if (stroke && (tool === "stairs" || tool === "slope")) setDir(stroke.dir);
    if (erased.includes(currentSelection())) select(null);
    sfx(tool === "eraser" ? "erase" : "place");
    if (erased.length) {
      toast(erased.length === 1 ? `${names[0]} taken away` : `${erased.length} parts taken away`,
            { action: { label: "Undo", fn: () => store.undo() && sfx("undo") } });
    }
  };
  A.edge = (edge, delta) => {
    if (!A.grid) {  // (a box room: a square, 100, a side at a time)
      const b = A.room.box.slice();
      const [x0, z0, x1, z1] = [Math.min(b[0], b[2]), Math.min(b[1], b[3]), Math.max(b[0], b[2]), Math.max(b[1], b[3])];
      const next = [x0, z0, x1, z1];
      const lim = (v) => Math.max(120, Math.min(6000, v));
      if (edge === "w") next[0] = x1 - lim(x1 - x0 + delta * 100);
      if (edge === "e") next[2] = x0 + lim(x1 - x0 + delta * 100);
      if (edge === "n") next[1] = z1 - lim(z1 - z0 + delta * 100);
      if (edge === "s") next[3] = z0 + lim(z1 - z0 + delta * 100);
      if (next.join() === [x0, z0, x1, z1].join()) return;
      const why = sideWhy(store.get(`/scenes/${si}/rooms`), ri, edge, next);
      if (why) {
        toast(why);
        sfx("hint");
        return;
      }
      store.batch("size the room", () => store.set(join(ptr, "box"), next));
      sfx("place");
      return;
    }
    if (delta > 0) {
      const g = gridOf(A.room);
      const [x0, z0, x1, z1] = [g.at[0], g.at[1], g.at[0] + g.cols * g.cell, g.at[1] + g.rows * g.cell];
      const n = delta * g.cell;
      const why = sideWhy(store.get(`/scenes/${si}/rooms`), ri, edge, edge === "w" ? [x0 - n, z0, x1, z1] :
        edge === "e" ? [x0, z0, x1 + n, z1] : edge === "n" ? [x0, z0 - n, x1, z1] : [x0, z0, x1, z1 + n]);
      if (why) {
        toast(why);
        sfx("hint");
        return;
      }
    } else {
      const why = sideWhy(store.get(`/scenes/${si}/rooms`), ri, edge, rectOf(A.room));
      if (why) {
        toast(why);
        sfx("hint");
        return;
      }
    }
    let r = A.room, sp = store.get(`/scenes/${si}/spawns`);
    for (let i = 0; i < Math.abs(delta); i++) {
      const res = resized(r, sp, ri, edge, Math.sign(delta));
      if (res.error) {
        toast(res.error[0].toUpperCase() + res.error.slice(1));
        break;
      }
      r = res.room;
      sp = res.spawns;
    }
    if (r === A.room) return;
    store.batch(`make the room ${delta > 0 ? "bigger" : "smaller"}`, () => {
      store.set(ptr, r);
      if (Array.isArray(sp)) store.set(`/scenes/${si}/spawns`, sp);
    });
    sfx("place");
  };
  A.deletable = (p) => !!p && (new RegExp(`^${ptr}/(pieces|put)/\\d+$`).test(p) ||
    (new RegExp(`^/scenes/${si}/spawns/\\d+$`).test(p) && spawnHere(store.get(p), A.room, ri)));
  A.del = () => {
    const p = currentSelection();
    if (!A.deletable(p)) return false;
    const name = wordsOf(store.get(p), typeOf(p));
    store.batch("take away " + name.toLowerCase(), () => store.remove(p));
    select(null);
    sfx("erase");
    toast(`${name} taken away`, { action: { label: "Undo", fn: () => store.undo() && sfx("undo") } });
    return true;
  };
  A.turn = (deg) => {
    const p = currentSelection();
    if (!A.deletable(p)) return false;
    const v = store.get(p);
    store.batch("turn it", () => store.set(join(p, "yaw"), (((typeof v.yaw === "number" ? v.yaw : 0) + deg) % 360 +
      360) % 360));
    sfx("pick");
    return true;
  };
  A.nudge = (dc, dr) => {
    const p = currentSelection();
    if (!A.deletable(p)) return false;
    const v = store.get(p);
    if (A.grid) {
      const gg = gridOf(A.room);
      let from = Array.isArray(v.cell) ? v.cell : null;
      if (!from && Array.isArray(v.pos)) from = [Math.floor((v.pos[0] - gg.at[0]) / gg.cell), Math.floor((v.pos[2] - gg.at[1]) / gg.cell)];
      if (!from && Array.isArray(v.at)) from = [Math.floor((v.at[0] - gg.at[0]) / gg.cell), Math.floor((v.at[1] - gg.at[1]) / gg.cell)];
      if (!from) return false;
      const to = [Math.max(0, Math.min(gg.cols - 1, from[0] + dc)), Math.max(0, Math.min(gg.rows - 1, from[1] + dr))];
      A.move(p, { cell: to, from, dx: (to[0] - from[0]) * gg.cell, dz: (to[1] - from[1]) * gg.cell });
    } else A.move(p, { cell: null, dx: dc * SNAP, dz: dr * SNAP });
    return true;
  };

  // The plan, made once a mount
  useLayoutEffect(() => {
    const calls = {
      onSelect: (p) => {
        select(p);
        setMarked(null);
      },
      onMove: (hit, m) => S.current.move(hit.ptr, m),
      onBox: (b) => store.batch("size the room", () => store.set(join(ptr, "box"), b)),
      onPlace: (at) => S.current.place(at),
      onGround: (stroke, erased) => S.current.ground(stroke, erased),
      onGridEdge: (edge, delta) => S.current.edge(edge, delta),
      onRefused: (why, what) => {
        sfx("hint");
        if (what === "side" || what === "move") toast(why);
      },
      onCells: () => {},
      onPick: () => {},
      onHover: (info) => status.current(info && { ...info, legend: S.current.room.legend }),
    };
    const p = new Plan(canvas.current, calls);
    plan.current = p;
    const box = planBox.current;
    const ro = new ResizeObserver(() => {
      keepClear();
      p.resize(box.clientWidth, box.clientHeight, window.devicePixelRatio || 1);
    });
    ro.observe(box);
    if (roomBtn.current) ro.observe(roomBtn.current);  // (its name's width)
    window.editor.roomView = {
      ptr, plan: p, easy: true, get three() {
        return three.current;
      },
      get preview() {
        return S.current.preview;
      },
      clientOfCell: (c, r) => p.clientOfCell(c, r), clientOf: (x, z) => p.clientOf(x, z),
    };
    return () => {
      ro.disconnect();
      p.dispose();
      if (window.editor.roomView && window.editor.roomView.plan === p) window.editor.roomView = null;
    };
  }, []);
  S.current.preview = preview;

  const ground = armed && armed.type === "tool" ? { tool: armed.id, height: steps * STEP,
    start: (cell) => new Stroke(armed.id, { height: steps * STEP, depth, dir, to: exitTo,
      avoid: armed.id === "exit" ? S.current.exitAvoid() : null }, S.current.room, cell) } : null;
  // The room fitted clear of the stage's own things: the 3D peek in its corner, the Room button, and the foot (the
  // zoom, the line of words and the toasts)
  const peekBox = useRef(null);
  const roomBtn = useRef(null);
  const footBox = useRef(null);
  const keepClear = () => {
    const p = plan.current, box = planBox.current, el = peekBox.current;
    if (!p || !box) return;
    const corner = el && S.current.peek === "corner";
    p.keepClear(corner ? box.clientWidth - el.offsetLeft : 0, corner ? box.clientHeight - el.offsetTop : 0);
    const at = box.getBoundingClientRect(), btn = roomBtn.current, foot = footBox.current;
    const b = btn && btn.offsetWidth ? btn.getBoundingClientRect() : null;
    p.keepOff({ foot: foot ? foot.offsetHeight : 0,
                boxes: b ? [[b.left - at.left, b.top - at.top, b.right - at.left, b.bottom - at.top]] : [] });
  };
  S.current.peek = peek;
  useLayoutEffect(keepClear, [peek]);
  useLayoutEffect(() => {  // (before the next event reaches the plan: an effect would wait for a frame)
    plan.current.setData({ simple: true, kind: grid ? "grid" : "box", ptr, room, opened: store.opened, tool: "choose",
                           ground, placing, selected, things, ways, problems: null, marked, range: RANGE, edges: grid,
                           artOf, wordsOf, moveWhy: (hit, cell) => S.current.moveWhy(hit.ptr, cell),
                           sideWhy: (edge, rect) => sideWhy(store.get(`/scenes/${si}/rooms`), ri, edge, rect) });
  });

  // The keys: Escape stops, Delete takes the chosen part away, Q and E turn it, the arrows nudge it, F fits the room
  useEffect(() => {
    const keys = (e) => {
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      const t = e.target;
      if (t && (/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName) || t.isContentEditable)) return;
      if (t && t.closest && t.closest(".menu-list, .rc-pop")) return;
      const A = S.current;
      const k = e.key.length === 1 ? e.key.toLowerCase() : e.key;
      let done = true;
      if (k === "Escape") {
        if (plan.current.cancel()) { /* a gesture dropped */ } else if (A.armed) setArmed0(null);
        else if (currentSelection()) select(null);
        else done = false;
      } else if (k === "Delete" || k === "Backspace") done = A.del();
      else if (k === "f") plan.current.fit();
      else if (k === "q" || k === "e") done = A.turn(k === "q" ? -45 : 45);
      else if (k.startsWith("Arrow")) {
        done = A.nudge(k === "ArrowLeft" ? -1 : k === "ArrowRight" ? 1 : 0, k === "ArrowUp" ? -1 : k === "ArrowDown" ? 1 : 0);
      } else done = false;
      if (done) e.preventDefault();
    };
    window.addEventListener("keydown", keys);
    return () => window.removeEventListener("keydown", keys);
  }, []);

  // A click in the 3D view chooses the part there (a cell of another room goes there)
  const pick3d = (pk) => {
    if (!pk || (!pk.ptr && pk.type !== "cell")) {
      select(null);
      return;
    }
    if (pk.type === "cell") {
      if (pk.room === ri) {
        if (pk.cell) setMarked({ ptr: null, cell: pk.cell });
        select(null);
      } else if (pk.room !== null && pk.room !== undefined) navigate(`/scenes/${si}/rooms/${pk.room}`);
      return;
    }
    if (/\/legend\//.test(pk.ptr)) return;
    select(pk.ptr);
    setMarked(null);
  };

  const hint = armed ? (armed.type === "part" ? "Hold Shift to put more. Esc puts it down." :
    "Esc puts it down. The wheel zooms, a right drag moves the view.") :
    "Choose something on the left, then click the room. Drag a part to move it.";
  const swapped = peek === "swap";
  const peekBar = (what) => html`<div class="rc-peek-bar"><span>${what}</span>
    <button type="button" class="rc-peek-btn" data-peek="swap" title=${swapped ? "Make the plan big again" :
      "Make the 3D view big"} aria-label="swap the plan and the 3D view" onClick=${() => setPeek(swapped ? "corner" :
      "swap")}><svg class="icon" width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path
      d="M3 5.5h9.5M10 3l2.5 2.5L10 8M13 10.5H3.5M6 8l-2.5 2.5L6 13" /></svg></button>
    <button type="button" class="rc-peek-btn" data-peek="hide" title="Hide the 3D view" aria-label="hide the 3D view"
      onClick=${() => setPeek("hidden")}><${Icon} name="x" size=${16} /></button></div>`;

  return html`<div class="rc" data-room-view=${grid ? "grid" : "box"} data-easy="1">
    <${Palette} project=${project} room=${room} grid=${grid} armed=${armed} onArm=${setArmed} />
    <div class=${"rc-stage peek-" + peek}>
      <div class="rc-plan" ref=${planBox} data-ptr=${grid ? join(ptr, "cells") : join(ptr, "box")}>
        <canvas ref=${canvas} class="rv-canvas" tabindex="0" aria-label="the room, from above" />
        ${swapped ? peekBar("Plan") : null}
        <div class="rc-top">
          <button type="button" class=${"rc-room-btn" + (settings ? " on" : "")} data-room-button="1" ref=${roomBtn}
            aria-expanded=${settings} title="The room's name, size, ceiling and look"
            onClick=${() => {
              if (!settings) sfx("open");
              setSettings(!settings);
            }}><svg class="icon" width="18" height="18" viewBox="0 0 16 16"
            aria-hidden="true"><path d="M2.5 2.5h11v11h-11zM2.5 9.5h4M9.5 2.5v4" /></svg>
            <span>${typeof room.name === "string" && room.name ? pretty(room.name) : "This room"}</span>
            <${Icon} name="down" size=${14} /></button>
          ${settings ? html`<${RoomSettings} ptr=${ptr} si=${si} ri=${ri} room=${room} grid=${grid}
            onEdge=${(e, d) => A.edge(e, d)} onClose=${() => setSettings(false)} />` : null}
        </div>
        <${Hand} armed=${armed} tile=${tile} steps=${steps} depth=${depth} dir=${dir} exitTo=${exitTo} si=${si}
          range=${range} onSteps=${setSteps} onDepth=${setDepth} onDir=${setDir} onExitTo=${setExitTo}
          onStop=${() => setArmed0(null)} />
        ${!armed && !settings && untouched(room) ? html`<${Invite} onStart=${() => {
          showCategory("things");
          setArmed({ type: "part", id: "chest" });
        }} />` : null}
        <div class="rc-foot" ref=${footBox}>
          <div class="rc-zoom" role="group" aria-label="the plan's zoom">
            <button type="button" title="Zoom in (the wheel)" aria-label="zoom in"
              onClick=${() => plan.current.zoomBy(1.25)}><${Icon} name="plus" size=${16} /></button>
            <button type="button" title="Zoom out (the wheel)" aria-label="zoom out"
              onClick=${() => plan.current.zoomBy(0.8)}><${RIcon} name="minus" size=${16} /></button>
            <button type="button" id="rc-fit" title="Fit the room (F)" aria-label="fit the room"
              onClick=${() => plan.current.fit()}><${RIcon} name="fit" size=${16} /></button>
            ${peek === "hidden" ? html`<button type="button" class="rc-show3d" data-peek="show"
              title="Show the room in 3D" onClick=${() => setPeek("corner")}>3D</button>` : null}
          </div>
          <${Status} bind=${status} hint=${hint} room=${room} />
        </div>
        ${swapped ? null : roomOverlays().map((o) => html`<${o.component} key=${o.id} ptr=${ptr} si=${si} ri=${ri}
          room=${room} planRef=${plan} selected=${selected} select=${select} mode=${editorMode} holding=${!!armed} />`)}
      </div>
      ${peek !== "hidden" ? html`<div class="rc-peek" ref=${peekBox}>
        ${!swapped ? peekBar("3D") : null}
        <${Room3D} preview=${preview.answer} room=${ri} selected=${selected} onPick=${pick3d}
          onReady=${(h) => (three.current = h)} />
        ${!preview.answer || preview.error ? html`<div class=${"rc-peek-state" + (preview.error ? "" : " busy")}>${
          preview.error ? "The 3D view will catch up once the room can be built" : "Making the 3D view..."}</div>` : null}
      </div>` : null}
    </div>
  </div>`;
}
