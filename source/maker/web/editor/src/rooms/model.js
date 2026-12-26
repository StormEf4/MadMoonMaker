// The room view's model (README.md, "Rooms"): pure functions on a room's JSON, no store and no page. What a brush of
// the legend is in words and colours, a cell's floor height (a ramp's along its run), the grid's changes (a stroke, a
// rectangle, a fill, a row or a column added or taken away at an edge, everything placed by cell kept where it is),
// and the defaults of a piece, a thing and a spawn dropped on a cell. makerkit/rooms.py's notes are the vocabulary.
import { modelName } from "../models/catalog.js";
import { enemyWords } from "../people/enemies.js";


export const DIRS = { n: [0, -1], e: [1, 0], s: [0, 1], w: [-1, 0] };  // [column, row] steps toward where it rises
export const DIR_WORDS = { n: "north", e: "east", s: "south", w: "west" };
export const EDGE_WORDS = { n: "north", e: "east", s: "south", w: "west" };
export const BRUSH_KINDS = ["floor", "pit", "slope", "stairs", "water", "exit"];
export const BRUSH_WORDS = { floor: "Floor", pit: "Pit", slope: "Slope", stairs: "Stairs", water: "Water",
                             exit: "Exit" };
export const SOLID = ".";  // no cell: inside the outline, a solid block walled round
export const GRID_MAX = 64;
export const CELL_DEFAULT = 100;
export const LOOK_DEFAULTS = { floor: [110, 110, 100], wall: [120, 110, 100], ceiling: [60, 54, 48] };  // rooms.py
export const TEXTURE_WORDS = { rock: "rock", strata: "layered rock", roots: "roots", sinew: "sinew", bone: "bone",
                               mire: "mire", masonry: "masonry", glyphs: "glyphs", tiles: "tiles", planks: "planks",
                               grass: "grass", bricks: "bricks", cobbles: "cobblestones", hexes: "six-sided tiles",
                               mosaic: "mosaic", knots: "carved knots", plates: "riveted metal", scales: "scales",
                               crystal: "crystal", bark: "bark", ivy: "ivy", weave: "woven straw", sand: "rippled sand",
                               snow: "snow" };
export const SURFACES = ["stone", "wood", "plank", "grass", "dirt", "sand", "snow", "ice", "hot"];

const num = (v, d = 0) => (typeof v === "number" && Number.isFinite(v) ? v : d);
const KNOWN = ["floor", "pit", "slope", "stairs", "from", "to", "water", "look", "wall", "surface", "exit"];
export const isCell = (ch) => typeof ch === "string" && ch !== "." && ch !== " " && ch !== "";
export const words = (s) => String(s).replace(/_/g, " ");
const title = (s) => words(s).toLowerCase().replace(/\b[a-z]/g, (c) => c.toUpperCase());

// ---------------------------------------------------------------------------------------------------------------------
// A brush: a legend entry (a number, "pit", or an object) in parts, and back

export function brushParts(v) {
  if (typeof v === "number") return { kind: "floor", floor: v };
  if (v === "pit") return { kind: "pit" };
  if (!v || typeof v !== "object" || Array.isArray(v)) return { kind: "unknown", raw: v };
  let kind = "floor";
  if (v.pit === true) kind = "pit";
  else if (typeof v.slope === "string") kind = "slope";
  else if (typeof v.stairs === "string") kind = "stairs";
  else if (v.exit !== undefined) kind = "exit";
  else if (v.water !== undefined) kind = "water";
  const extra = {};
  for (const [k, x] of Object.entries(v)) if (!KNOWN.includes(k)) extra[k] = x;
  return { kind, floor: num(v.floor), dir: v.slope || v.stairs || "n", from: num(v.from), to: num(v.to),
           water: v.water, exit: v.exit, look: v.look, wall: v.wall, surface: v.surface, extra };
}

// The simplest value for the parts: a plain floor is its number, a plain pit "pit"
export function brushValue(p) {
  if (p.kind === "unknown") return p.raw;
  const o = {};
  if (p.kind === "pit") o.pit = true;
  else {
    if (p.kind === "slope" || p.kind === "stairs") {
      o[p.kind] = p.dir || "n";
      o.from = num(p.from);
      o.to = num(p.to);
    } else o.floor = num(p.floor);
    if (p.water !== undefined && (p.kind === "water" || p.kind === "slope" || p.kind === "stairs" ||
                                  p.kind === "floor" || p.kind === "exit")) o.water = p.water;
  }
  for (const k of ["look", "wall", "surface"]) if (p[k] !== undefined) o[k] = p[k];
  if (p.kind === "exit" || (p.exit !== undefined && p.kind !== "pit")) o.exit = p.exit === undefined ? "back" : p.exit;
  Object.assign(o, p.extra || {});
  const keys = Object.keys(o);
  if (keys.length === 1 && keys[0] === "floor") return o.floor;
  if (keys.length === 1 && keys[0] === "pit") return "pit";
  return o;
}

// The parts as another kind, keeping what it can (its height, its looks)
export function brushAs(p, kind) {
  const h = p.kind === "slope" || p.kind === "stairs" ? num(p.from) : p.kind === "water" ? num(p.water, num(p.floor)) :
    num(p.floor);
  const keep = { look: p.look, wall: p.wall, surface: p.surface, extra: p.extra };
  if (kind === "pit") return { kind, ...keep };
  if (kind === "slope" || kind === "stairs") {
    return { kind, dir: p.dir || "n", from: h, to: p.kind === "slope" || p.kind === "stairs" ? num(p.to) : h + 40,
             ...keep };
  }
  if (kind === "water") return { kind, floor: h - 120, water: h, ...keep };
  if (kind === "exit") return { kind, floor: h, exit: p.exit === undefined ? "back" : p.exit, ...keep };
  return { kind: "floor", floor: h, ...keep };
}

export function exitWords(to) {
  if (to === undefined || to === "back") return "back the way Link came in";
  if (typeof to === "string") return title(to);
  if (to && typeof to === "object") {
    if (typeof to.scene === "string") return `scene ${to.scene}, spawn ${num(to.spawn)}`;
    if (typeof to.game === "string") return title(to.game) + (to.spawn ? `, spawn ${to.spawn}` : "");
  }
  return "somewhere";
}

// A brush in a few words: "floor at 80", "pit", "slope north, 0 to 80", "water 120 deep", "exit: back"
export function brushWords(v) {
  const p = brushParts(v);
  switch (p.kind) {
    case "floor": return `floor at ${p.floor}` + (p.water !== undefined ? `, water ${p.water - p.floor} deep` : "");
    case "pit": return "pit";
    case "slope": case "stairs": return `${p.kind} ${DIR_WORDS[p.dir] || p.dir}, ${p.from} to ${p.to}`;
    case "water": return `water ${num(p.water) - p.floor} deep`;
    case "exit": return "exit: " + (p.exit === "back" ? "back" : exitWords(p.exit));
    default: return "not a brush makerkit reads";
  }
}

// The sentence the hover line says about a cell
export function cellSentence(letter, v) {
  if (!isCell(letter)) return "solid wall (no floor)";
  if (v === undefined) return `"${letter}" isn't in the legend`;
  const p = brushParts(v);
  if (p.kind === "floor") return p.floor ? `a floor ${p.floor} up` : "the floor";
  if (p.kind === "exit") return `an exit (${exitWords(p.exit)}), its floor at ${p.floor}`;
  if (p.kind === "water") return `water ${num(p.water) - p.floor} deep, its surface at ${num(p.water)}`;
  if (p.kind === "pit") return "a pit: Link falls in and comes back where he came in";
  return `${p.kind === "slope" ? "a slope" : "stairs"} rising ${DIR_WORDS[p.dir] || p.dir}, ${p.from} to ${p.to}`;
}

// ---------------------------------------------------------------------------------------------------------------------
// The grid

export function gridOf(room) {
  const raw = room && room.cells;  // (the room's own array where it's all rows, so a change is told by identity)
  const cells = !Array.isArray(raw) ? [] : raw.every((r) => typeof r === "string") ? raw :
    raw.map((r) => (typeof r === "string" ? r : ""));
  const cols = cells.reduce((n, r) => Math.max(n, r.length), 0);
  return { cells, cols, rows: cells.length, cell: num(room && room.cell, CELL_DEFAULT),
           at: Array.isArray(room && room.at) ? [num(room.at[0]), num(room.at[1])] : [0, 0] };
}

export const letterAt = (cells, c, r) => (r >= 0 && r < cells.length && c >= 0 ? cells[r][c] : undefined);

// The cells with these [column, row]s set to a letter (only the rows changed are new strings); the same array if none
export function withLetters(cells, list, letter) {
  const rows = new Map();
  for (const [c, r] of list) {
    if (r < 0 || r >= cells.length || c < 0) continue;
    const row = rows.get(r) || cells[r].split("");
    if (c >= row.length) continue;
    if (row[c] !== letter) {
      row[c] = letter;
      rows.set(r, row);
    } else if (!rows.has(r)) rows.set(r, row);
  }
  let changed = false;
  const out = cells.map((row, r) => {
    if (!rows.has(r)) return row;
    const s = rows.get(r).join("");
    if (s !== row) changed = true;
    return s;
  });
  return changed ? out : cells;
}

// The cells on a line from one to another (Bresenham's), so a quick stroke leaves no gap
export function lineCells(c0, r0, c1, r1) {
  const out = [];
  const dc = Math.abs(c1 - c0), dr = -Math.abs(r1 - r0), sc = c0 < c1 ? 1 : -1, sr = r0 < r1 ? 1 : -1;
  let err = dc + dr, c = c0, r = r0;
  for (let i = 0; i < 4096; i++) {
    out.push([c, r]);
    if (c === c1 && r === r1) break;
    const e2 = 2 * err;
    if (e2 >= dr) {
      err += dr;
      c += sc;
    }
    if (e2 <= dc) {
      err += dc;
      r += sr;
    }
  }
  return out;
}

export function rectCells(c0, r0, c1, r1) {
  const out = [];
  for (let r = Math.min(r0, r1); r <= Math.max(r0, r1); r++) {
    for (let c = Math.min(c0, c1); c <= Math.max(c0, c1); c++) out.push([c, r]);
  }
  return out;
}

// The cells joined to this one by sides, all of its letter
export function fillCells(cells, c, r) {
  const want = letterAt(cells, c, r);
  if (want === undefined) return [];
  const seen = new Set([r * 4096 + c]);
  const out = [];
  const todo = [[c, r]];
  while (todo.length) {
    const [x, y] = todo.pop();
    out.push([x, y]);
    for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      const nx = x + dx, ny = y + dy, k = ny * 4096 + nx;
      if (!seen.has(k) && letterAt(cells, nx, ny) === want) {
        seen.add(k);
        todo.push([nx, ny]);
      }
    }
  }
  return out;
}

// How many cells each letter has
export function letterCounts(cells) {
  const out = {};
  for (const row of cells) for (const ch of row) out[ch] = (out[ch] || 0) + 1;
  return out;
}

// A letter a new brush can have: the one asked for (or its other case), else the first free one
export function freeLetter(legend, cells, prefer = "a") {
  const used = new Set([...Object.keys(legend || {}), ...cells.join(""), ".", " "]);
  const tries = [prefer, prefer.toUpperCase(), ..."abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"];
  return tries.find((ch) => !used.has(ch)) || null;
}
export const KIND_LETTER = { floor: "f", pit: "p", slope: "r", stairs: "s", water: "w", exit: "x" };

// The run of a letter's cells along an axis through a cell: [index within it, its length]
function runAt(cells, c, r, dir) {
  const ch = letterAt(cells, c, r);
  const [dc, dr] = DIRS[dir] || DIRS.n;
  const ax = dc !== 0 ? [1, 0] : [0, 1];
  let lo = 0, hi = 0;
  while (letterAt(cells, c - ax[0] * (lo + 1), r - ax[1] * (lo + 1)) === ch) lo++;
  while (letterAt(cells, c + ax[0] * (hi + 1), r + ax[1] * (hi + 1)) === ch) hi++;
  const len = lo + hi + 1;
  // (index counted from the end it rises from)
  const rising = dc + dr > 0;  // e or s: rises as the index grows
  return [rising ? lo : hi, len];
}

// A cell's floor height over the room's floor at a point of it (u, v in 0..1 east and south), or null: no floor
export function heightIn(cells, legend, c, r, u = 0.5, v = 0.5) {
  const ch = letterAt(cells, c, r);
  if (!isCell(ch)) return null;
  const b = legend ? legend[ch] : undefined;
  if (b === undefined) return null;
  const p = brushParts(b);
  if (p.kind === "pit" || p.kind === "unknown") return null;
  if (p.kind === "slope" || p.kind === "stairs") {
    const [i, len] = runAt(cells, c, r, p.dir);
    const along = { e: u, w: 1 - u, s: v, n: 1 - v }[p.dir] ?? 0;
    return p.from + (p.to - p.from) * ((i + along) / len);  // (a ramp's own heights: its "floor" isn't read)
  }
  return p.floor;
}

// Every height the room's brushes have (the map's colours run from the lowest to the highest)
export function heightRange(legend, { dry = false } = {}) {  // (dry: water's floors left out, its colour its own)
  let lo = Infinity, hi = -Infinity;
  for (const v of Object.values(legend || {})) {
    const p = brushParts(v);
    const hs = p.kind === "slope" || p.kind === "stairs" ? [p.from, p.to] :
      p.kind === "pit" || p.kind === "unknown" || (dry && p.kind === "water") ? [] : [p.floor];
    for (const h of hs) {
      lo = Math.min(lo, h);
      hi = Math.max(hi, h);
    }
  }
  return lo === Infinity ? [0, 0] : [lo, hi];
}

// ---------------------------------------------------------------------------------------------------------------------
// Where things are

export const cellMiddle = (g, c, r) => [g.at[0] + (c + 0.5) * g.cell, g.at[1] + (r + 0.5) * g.cell];
export const cellOfPoint = (g, x, z) => [Math.floor((x - g.at[0]) / g.cell), Math.floor((z - g.at[1]) / g.cell)];

// Whether a spawn is in this room (by its name, or its place in the scene's list)
export const spawnHere = (s, room, index) => !!s && typeof s === "object" &&
  (s.room === index || (typeof s.room === "string" && room && s.room === room.name));

// A row or a column added (delta 1) or taken away (-1) at an edge: the cells kept where they are (the grid's corner
// moved when the north or the west edge moves), and everything placed by cell with them; things placed by pos, pieces
// at a spot and exit pads stay put in the world. A new row or column copies the edge's. Answers {room, spawns} or
// {error}
export function resized(room, spawns, index, edge, delta) {
  const g = gridOf(room);
  const horiz = edge === "e" || edge === "w";
  const size = horiz ? g.cols : g.rows;
  if (delta > 0 && size >= GRID_MAX) return { error: `a room is at most ${GRID_MAX} cells a side` };
  if (delta < 0 && size <= 1) return { error: "a room has at least one row and one column" };
  const pad = g.cells.map((row) => row.padEnd(g.cols, "."));
  let cells, at = g.at.slice(), shift = [0, 0];
  if (edge === "w") {
    cells = delta > 0 ? pad.map((row) => row[0] + row) : pad.map((row) => row.slice(1));
    at[0] += delta > 0 ? -g.cell : g.cell;
    shift = [delta, 0];
  } else if (edge === "e") {
    cells = delta > 0 ? pad.map((row) => row + row[row.length - 1]) : pad.map((row) => row.slice(0, -1));
  } else if (edge === "n") {
    cells = delta > 0 ? [pad[0], ...pad] : pad.slice(1);
    at[1] += delta > 0 ? -g.cell : g.cell;
    shift = [0, delta];
  } else {
    cells = delta > 0 ? [...pad, pad[pad.length - 1]] : pad.slice(0, -1);
  }
  const cols = horiz ? g.cols + delta : g.cols, rows = horiz ? g.rows : g.rows + delta;
  const move = (cell) => (Array.isArray(cell) && cell.length === 2 ?
    [Math.max(0, Math.min(cols - 1, cell[0] + shift[0])), Math.max(0, Math.min(rows - 1, cell[1] + shift[1]))] : cell);
  const out = { ...room, cells };
  if (edge === "w" || edge === "n" || Array.isArray(room.at)) out.at = at;
  const kept = (t) => {  // (its cell, and those of its path's points or a boss's stands that are cells)
    if (!t || typeof t !== "object") return t;
    const v = Array.isArray(t.cell) ? { ...t, cell: move(t.cell) } : { ...t };
    for (const key of ["path", "stands"]) if (Array.isArray(t[key])) v[key] = t[key].map(move);
    return v;
  };
  for (const key of ["pieces", "put"]) if (Array.isArray(room[key])) out[key] = room[key].map(kept);
  const sp = Array.isArray(spawns) ? spawns.map((s) => (spawnHere(s, room, index) && Array.isArray(s.cell) ?
    { ...s, cell: move(s.cell) } : s)) : spawns;
  return { room: orderLike(room, out), spawns: sp };
}

// (a new key, "at", put where a room has it: before "cell")
function orderLike(room, out) {
  if ("at" in room || !("at" in out)) return out;
  const o = {};
  for (const [k, v] of Object.entries(out)) {
    if (k === "cell" || k === "cells") if (!("at" in o)) o.at = out.at;
    if (k !== "at") o[k] = v;
  }
  if (!("at" in o)) o.at = out.at;
  return o;
}

// ---------------------------------------------------------------------------------------------------------------------
// Pieces and things dropped on a cell

export const PIECE_KINDS = ["column", "broken_column", "block", "wall", "arch", "stairs", "spire", "hut",
                            "statue", "obelisk", "pedestal", "fountain", "well", "pavilion", "tree", "boulder", "crystals",
                            "mushroom", "fence", "lamp", "table", "bookcase"];
export const PIECE_WORDS = { column: "Column", broken_column: "Broken column", block: "Block", wall: "Wall",
                             arch: "Arch", stairs: "Stairs", spire: "Spire", hut: "Hut", statue: "Statue",
                             obelisk: "Obelisk", pedestal: "Pedestal", fountain: "Fountain", well: "Well",
                             pavilion: "Pavilion", tree: "Tree", boulder: "Boulder", crystals: "Crystals",
                             mushroom: "Giant mushroom", fence: "Fence", lamp: "Lamp post", table: "Table",
                             bookcase: "Bookcase" };
// What a kind's second part is, for the kinds that have one (its look: "second")
export const PIECE_SECOND = { statue: "Its sword", fountain: "Its water", well: "Its roof", pavilion: "Its roof",
                              tree: "Its leaves", mushroom: "Its cap", lamp: "Its light", bookcase: "Its books" };
// Each kind's sizes in plain words (its ranges and defaults are the schema's)
export const PIECE_SIZES = {
  column: [["height", "Height"], ["radius", "Thickness"], ["sides", "Sides"], ["broken", "Broken"]],
  broken_column: [["height", "Height"], ["radius", "Thickness"], ["sides", "Sides"], ["broken", "Broken"]],
  block: [["wide", "Width"], ["deep", "Depth"], ["tall", "Height"], ["chipped", "Chipped"]],
  wall: [["length", "Length"], ["tall", "Height"], ["thick", "Thickness"], ["broken", "Ruined"],
         ["merlons", "Battlements"]],
  arch: [["span", "Opening"], ["tall", "Height"], ["thick", "Piers"], ["deep", "Depth"]],
  stairs: [["steps", "Steps"], ["rise", "Step height"], ["run", "Step depth"], ["wide", "Width"]],
  spire: [["height", "Height"], ["radius", "Thickness"]],
  hut: [["radius", "Size"], ["tall", "Wall height"], ["roof", "Roof"], ["door", "Door"]],
  statue: [["height", "Height"]],
  obelisk: [["height", "Height"], ["wide", "Width"]],
  pedestal: [["tall", "Height"], ["wide", "Width"]],
  fountain: [["radius", "Size"], ["tall", "Height"]],
  well: [["radius", "Size"], ["tall", "Wall height"], ["roof", "Roof"]],
  pavilion: [["radius", "Size"], ["tall", "Column height"], ["roof", "Roof"], ["sides", "Columns"]],
  tree: [["height", "Height"], ["radius", "Trunk"], ["leaves", "Leaves"]],
  boulder: [["wide", "Width"], ["tall", "Height"]],
  crystals: [["height", "Height"], ["radius", "Spread"], ["count", "Crystals"]],
  mushroom: [["height", "Height"], ["radius", "Cap"]],
  fence: [["length", "Length"], ["tall", "Height"]],
  lamp: [["height", "Height"]],
  table: [["wide", "Length"], ["deep", "Depth"], ["tall", "Height"]],
  bookcase: [["wide", "Width"], ["tall", "Height"], ["deep", "Depth"]],
};
// What each size is, in a few words (its range follows it)
export const SIZE_WORDS = {
  radius: "its radius", height: "how tall", sides: "its faces round", broken: "0 whole, more for snapped off",
  wide: "east to west, before it's turned", deep: "north to south, before it's turned", tall: "how tall",
  chipped: "0 sharp, 1 worn", length: "east to west, before it's turned", thick: "how thick",
  merlons: "the gaps along its top", span: "the gap between its piers", steps: "how many",
  rise: "each one's height", run: "each one's depth", roof: "its roof's height over its walls",
  door: "its doorway's width (0: none)", leaves: "how far its leaves spread (0: a bare, dead tree)", count: "how many",
};
export const PIECE_NOTES = {
  column: "A column.",
  broken_column: "A column snapped off.",
  block: "A block of stone.",
  wall: "A ruined stretch of wall, east to west before it's turned.",
  arch: "An arch, its two piers solid: Link walks under it.",
  stairs: "A flight of steps rising toward the way it faces.",
  spire: "A twisting spire.",
  hut: "A squat round hut, its door toward the way it faces.",
  statue: "A hooded watcher of stone, leaning on a sword.",
  obelisk: "A tapering stone needle, carved all over.",
  pedestal: "A carved stand of stone.",
  fountain: "A fountain, water in its bowl and its basin.",
  well: "A round well under a small roof.",
  pavilion: "A ring of columns under a roof: Link walks in between them.",
  tree: "A tree. Another shape gives it other boughs.",
  boulder: "A boulder. Another shape gives it other lumps.",
  crystals: "Crystals growing out of the floor.",
  mushroom: "A giant mushroom.",
  fence: "A wooden fence, east to west before it's turned.",
  lamp: "A lamp on an iron post.",
  table: "A wooden table.",
  bookcase: "A bookcase full of books, its front toward the way it faces.",
};

export const THING_WORDS = {
  pot: "Pot", crate: "Crate", chest: "Chest", pickup: "Pickup (a rupee, a heart, a key)", switch: "Switch (floor, crystal or eye)",
  torch: "Torch", block: "Push block", enemy: "Enemy", person: "Person", sign: "Signpost",
  thing: "Thing (spins, bobs, heals...)", prop: "One of the game's own things (a lift, a boulder, a tree...)", event: "Event (when something happens, set a flag)",
  item: "One of the project's items", boss: "Boss", creature: "Creature (any body, any attacks)", actor: "An actor of the game's (by name)",
};
export const THING_ORDER = ["pot", "crate", "chest", "pickup", "switch", "torch", "block", "enemy", "creature", "person", "sign",
                            "thing", "prop", "event", "item", "boss", "actor"];

function numbersAt(v, keys, out = new Set()) {
  if (Array.isArray(v)) v.forEach((x) => numbersAt(x, keys, out));
  else if (v && typeof v === "object") {
    for (const [k, x] of Object.entries(v)) {
      if (keys.includes(k) && typeof x === "number") out.add(x);
      else numbersAt(x, keys, out);
    }
  }
  return out;
}

// The scene's switch flags in use: its switches', torches', events', locks', a chest's appearing, a gate's opening...
const FLAGGED = ["switch", "torch", "thing", "creature"];
function switchFlags(scene) {
  const used = numbersAt(scene, ["switch", "key", "gone_on", "appears_on", "moves_on", "stops_on", "sets", "need"]);
  for (const r of (scene && scene.rooms) || []) {
    for (const t of (r && r.put) || []) {
      if (t && FLAGGED.includes(t.kind) && typeof t.flag === "number") used.add(t.flag);
    }
  }
  return used;
}

const free = (used, lo, hi) => {
  for (let n = lo; n <= hi; n++) if (!used.has(n)) return n;
  return lo;
};
const freshName = (taken, stem) => {
  for (let i = 1; ; i++) if (!taken.includes(stem + i)) return stem + i;
};

// A thing of a kind dropped at a spot: {thing, text: {name: message} | null, flags: [...], cards: {...}}, the
// project's other additions it needs (a sign's message, a boss's flag and card)
export function newThing(kind, project, sceneIndex, where, cellSize = CELL_DEFAULT) {
  const scene = (project.scenes || [])[sceneIndex] || {};
  const t = { kind, ...where };
  const extra = { text: null, flags: [], cards: null };
  const items = Array.isArray(project.items) ? project.items : [];
  if (kind === "chest") {
    const used = new Set();
    for (const r of scene.rooms || []) for (const x of (r && r.put) || []) if (x && x.kind === "chest") used.add(x.flag);
    Object.assign(t, { item: "GI_RUPEE_BLUE", flag: free(used, 0, 31) });
  } else if (kind === "switch") t.flag = free(switchFlags(scene), 1, 127);
  else if (kind === "torch") t.lit = "lit";
  else if (kind === "pickup") t.item = "rupee_green";
  else if (kind === "enemy") t.enemy = "chuchu";
  else if (kind === "creature") t.creature = "stalfos";
  else if (kind === "person") t.look = "man";
  else if (kind === "prop") t.prop = "barrel";
  else if (kind === "thing") Object.assign(t, { color: [255, 200, 40], motion: "spin", speed: 600 });
  else if (kind === "model") t.kind = "thing";  // (one of the game's models, still: src/models/)
  else if (kind === "item") t.item = items.length && items[0] && items[0].id !== undefined ? items[0].id :
    items.length && items[0] && items[0].name ? items[0].name : "";
  else if (kind === "actor") Object.assign(t, { actor: "ACTOR_OBJ_TSUBO", params: 0 });
  else if (kind === "event") {
    const [x, z] = where.pos ? [where.pos[0], where.pos[2]] : where.middle || [0, 0];
    const h = cellSize / 2;
    Object.assign(t, { when: { inside: [x - h, z - h, x + h, z + h] },
                       then: { set: { switch: free(switchFlags(scene), 1, 127) } } });
  } else if (kind === "sign") {
    const name = freshName(Object.keys(project.text || {}), "sign");
    t.text = name;
    extra.text = { [name]: { text: "A sign.", box: "sign" } };
  } else if (kind === "boss") {
    const cards = Object.keys(project.cards || {});
    const card = cards[0] || "charge";
    if (!cards.length) extra.cards = { charge: { kind: "charge" } };
    const flags = (project.flags || []).map((f) => (typeof f === "string" ? f : f && f.name));
    const flag = flags.includes("boss_beaten") ? freshName(flags, "boss_beaten") : "boss_beaten";
    extra.flags.push(flag);
    Object.assign(t, { look: "flame", health: 8, phases: [{ cards: [card] }], reward: { flag } });
  }
  delete t.middle;
  return { thing: t, ...extra };
}

// What a thing is, for its mark on the plan and the hover line
export function thingWords(t) {
  if (!t || typeof t !== "object") return "a thing";
  const kind = typeof t.kind === "string" ? t.kind : "thing";
  const bits = [typeof t.name === "string" && t.name ? `${t.name} (${words(kind)})` : words(kind)];
  if (kind === "chest" && t.item) bits.push(String(t.item).replace(/^GI_/, "").toLowerCase().replace(/_/g, " "));
  if ((kind === "pickup" || kind === "item") && t.item !== undefined) bits.push(words(t.item));
  if (kind === "enemy" && t.enemy) bits.push(enemyWords(t));
  if (kind === "creature" && typeof t.creature === "string") bits.push(words(t.creature));
  if (kind === "switch" && t.flag !== undefined) bits.push("switch flag " + t.flag);
  if (kind === "thing" && t.model) bits.push(modelName(t.model));
  if (kind === "prop" && t.prop !== undefined) bits.push(words(t.prop));
  if (kind === "actor" && t.actor) bits.push(String(t.actor).replace(/^ACTOR_/, ""));
  return bits.join(": ");
}

// The problems' cells: makerkit's words name a cell as "cell (column, row)"
export function cellOfMessage(message) {
  const m = /\bcell \((\d+), (\d+)\)/.exec(message || "");
  return m ? [+m[1], +m[2]] : null;
}
