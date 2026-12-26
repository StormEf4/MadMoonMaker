// The ground tools of simple mode (EASY.md, "Ground tools"): Floor at a height, Raise, Lower, Pit, Water, Stairs,
// Slope, Wall, Exit (a way out, on the floor as it is) and the Eraser's floor. Pure functions on a room's JSON, no store and no page: a stroke is made on the
// room's cells and legend as they were when it began, and gives back the cells, the legend and the room's height to
// write, one step of the undo (rooms/easy.js). The room's letters are made and reused here, behind the scenes: the
// maker sees heights as steps and never a letter. makerkit/rooms.py's notes are the rules kept (a ramp at most 3 up for
// 4 along, a floor at least 70 under the room's top, water deep enough to swim in at 60).
import { DIRS, KIND_LETTER, SOLID, brushParts, brushValue, freeLetter, gridOf, heightIn, isCell, letterAt,
         letterCounts, withLetters } from "./model.js";

export const STEP = 40;           // a step of height (Link climbs one; two need stairs or a slope)
export const STEPS_MAX = 6;       // the Floor tool's heights: 0 to 6 steps
export const LOW = -6 * STEP;     // how low Lower goes
export const HIGH = 12 * STEP;    // how high Raise goes
export const HEADROOM = 70;       // rooms.py: a floor at least this far under the room's top
export const SLOPE_MAX = 0.75;    // rooms.py: a ramp's rise over its run
export const DEPTHS = { shallow: 30, deep: 120 };  // water: waded (under 60), swum
export const HEIGHT_DEFAULT = 240;
export const HEIGHT_MAX = 2000;

// The tools, in the palette's order (their pictures: rooms/art.js)
export const GROUND_TOOLS = [
  { id: "floor", art: "ground:floor", label: "Floor", tip: "Paint floor at a height: pick how many steps up" },
  { id: "raise", art: "ground:raise", label: "Raise", tip: "Click or drag: the ground goes up a step" },
  { id: "lower", art: "ground:lower", label: "Lower", tip: "Click or drag: the ground goes down a step" },
  { id: "pit", art: "ground:pit", label: "Pit", tip: "A hole Link falls into" },
  { id: "water", art: "ground:water", label: "Water", tip: "Water to wade through (shallow) or to swim in (deep)" },
  { id: "stairs", art: "ground:stairs", label: "Stairs", tip: "Drag the way they go up, from a low floor to a high one" },
  { id: "slope", art: "ground:slope", label: "Slope", tip: "Drag the way it goes up, from a low floor to a high one" },
  { id: "wall", art: "ground:wall", label: "Wall", tip: "Solid wall: no floor there at all" },
  { id: "exit", art: "ground:exit", label: "Exit", tip: "A way out: Link steps on it to leave (back where he came " +
    "in, or where you pick)" },
  { id: "eraser", art: "tool:eraser", label: "Eraser", tip: "Takes away a part, or turns the ground back to plain floor" },
];
export const groundTool = (id) => GROUND_TOOLS.find((t) => t.id === id) || null;

// ---------------------------------------------------------------------------------------------------------------------
// Heights in words

const ARROWS = { n: "↑", e: "→", s: "↓", w: "←" };
export const DIR_ORDER = ["n", "e", "s", "w"];

export function stepsWords(h) {
  const n = Math.round((h / STEP) * 2) / 2;
  if (!n) return "at ground level";
  const whole = Math.floor(Math.abs(n)), half = Math.abs(n) % 1 ? "½" : "";
  const count = `${whole || ""}${half}`;
  return `${count} step${Math.abs(n) > 1 ? "s" : ""} ${n > 0 ? "up" : "down"}`;
}

// Where a way out leads, in plain words: "back where Link came in", "to The Old Keep" (a dungeon of the project's, by
// its title card's words where `title` gives them), "to South Clock Town" (a place of the game's)
const titled = (s) => String(s).toLowerCase().replace(/_+/g, " ").replace(/\b[a-z]/g, (c) => c.toUpperCase())
  .trim();
export function exitWords(to, title = null) {
  if (to === undefined || to === "back") return "back where Link came in";
  if (typeof to === "string") return "to " + titled(to);
  if (to && typeof to === "object" && typeof to.scene === "string") return "to " + ((title && title(to.scene)) ||
    titled(to.scene));
  if (to && typeof to === "object" && typeof to.game === "string") return "to " + titled(to.game);
  return "somewhere else";
}

// What a cell is, in a few plain words: "Floor, 2 steps up", "Water, deep", "Stairs going up ↑", "Wall", "A way out,
// back where Link came in" (`title`: a dungeon's words by its name, for a way out to it)
export function groundWords(letter, value, title = null) {
  if (!isCell(letter)) return "Wall";
  if (value === undefined) return "Ground of an unknown kind";
  const p = brushParts(value);
  if (p.kind === "pit") return "Pit";
  if (p.kind === "slope" || p.kind === "stairs") {
    return `${p.kind === "slope" ? "Slope" : "Stairs"} going up ${ARROWS[p.dir] || ""} (${stepsWords(Math.min(p.from,
      p.to)).replace("at ", "")} to ${stepsWords(Math.max(p.from, p.to)).replace("at ", "")})`;
  }
  if (p.water !== undefined) {
    const deep = p.water - p.floor;
    return `Water, ${deep >= 60 ? "deep" : "shallow"}`;
  }
  if (p.kind === "exit") return "A way out, " + exitWords(p.exit, title);
  if (p.kind === "unknown") return "Ground of an unknown kind";
  return "Floor, " + stepsWords(p.floor);
}

// A cell's height in steps (a ramp's at the point), or null: no floor
export function stepsAt(room, c, r) {
  const g = gridOf(room);
  const h = heightIn(g.cells, room.legend || {}, c, r);
  return h === null ? null : h / STEP;
}

// ---------------------------------------------------------------------------------------------------------------------
// The letters, made and reused

const shapeOf = (v) => {
  const p = brushParts(v);
  if (p.kind === "unknown") return null;
  const exit = p.exit === undefined ? null : JSON.stringify(p.exit);
  if (p.kind === "pit") return `pit|${exit}`;
  if (p.kind === "slope" || p.kind === "stairs") return `${p.kind}|${p.dir}|${p.from}|${p.to}|${p.water}|${exit}`;
  return `floor|${p.floor}|${p.water}|${exit}`;
};
// (ground with nothing of its own to lose: a letter no cell uses any more is dropped; a way out's too, its place gone)
const plain = (v) => {
  const p = brushParts(v);
  return p.kind !== "unknown" && p.look === undefined && p.wall === undefined && p.surface === undefined &&
    !Object.keys(p.extra || {}).length;
};

// The letter of a brush: one the legend has that is the very value (or, when loose, the same ground with a look of its
// own: the room's raised floor painted again is that floor), the most used first; else a new letter. Answers
// {letter, legend} (a new legend object only when a letter was added), or {letter: null} when every letter is taken
export function letterFor(legend, cells, value, { loose = true, prefer = null } = {}) {
  const want = JSON.stringify(value), shape = shapeOf(value);
  const counts = letterCounts(cells);
  const by = (list) => list.sort((a, b) => (counts[b] || 0) - (counts[a] || 0))[0];
  const keys = Object.keys(legend || {});
  const exact = by(keys.filter((k) => JSON.stringify(legend[k]) === want));
  if (exact) return { letter: exact, legend };
  if (loose && shape) {
    const same = by(keys.filter((k) => shapeOf(legend[k]) === shape));
    if (same) return { letter: same, legend };
  }
  const p = brushParts(value);
  const letter = freeLetter(legend, cells, prefer || KIND_LETTER[p.water !== undefined ? "water" : p.kind] || "a");
  if (!letter) return { letter: null, legend };
  return { letter, legend: { ...(legend || {}), [letter]: value } };
}

// The room's own floor: its most used plain floor at the base (0), made if it has none
export function floorLetter(legend, cells) {
  return letterFor(legend, cells, 0, { loose: true, prefer: "a" });
}

// The water's level a stroke of water starting at a cell takes: the water it starts in or beside, else the floor's
function waterLevel(cells, legend, c, r) {
  const here = letterAt(cells, c, r);
  const pv = isCell(here) && legend[here] !== undefined ? brushParts(legend[here]) : null;
  if (pv && pv.water !== undefined) return pv.water;
  for (const [dc, dr] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
    const ch = letterAt(cells, c + dc, r + dr);
    const p = isCell(ch) && legend[ch] !== undefined ? brushParts(legend[ch]) : null;
    if (p && p.water !== undefined) return p.water;
  }
  const h = heightIn(cells, legend, c, r);
  return h === null ? 0 : Math.round(h);
}

// A cell's brush one step up or down (raise: +1, lower: -1), or undefined: it stays as it is (a wall; a pit lowered).
// A ramp moves as a whole (its letter's from and to), so it's answered apart: {ramp: true}
function stepped(v, dir) {
  const p = brushParts(v);
  if (p.kind === "unknown") return undefined;
  if (p.kind === "pit") return dir > 0 ? { floorAt: 0 } : undefined;
  if (p.kind === "slope" || p.kind === "stairs") return { ramp: true };
  if (p.water !== undefined) {  // (the pool's bottom: up fills it in, down digs it deeper; its surface stays)
    const bottom = p.floor + dir * STEP;
    if (bottom >= p.water) {
      const q = { ...p, kind: "floor", floor: p.water };
      delete q.water;
      return { value: brushValue(q) };
    }
    if (bottom < p.water - 6 * STEP) return undefined;
    return { value: brushValue({ ...p, floor: bottom }) };
  }
  const h = p.floor + dir * STEP;
  if (h < LOW || h > HIGH) return undefined;
  return { value: brushValue({ ...p, floor: h }) };
}

// The highest floor the cells stand on (a ramp's high end; a pit has none), for the room's headroom
function highest(cells, legend) {
  let top = -Infinity;
  const seen = new Set();
  for (const row of cells) {
    for (const ch of row) {
      if (seen.has(ch) || !isCell(ch)) continue;
      seen.add(ch);
      if (legend[ch] === undefined) continue;
      const p = brushParts(legend[ch]);
      if (p.kind === "pit" || p.kind === "unknown") continue;
      top = Math.max(top, p.kind === "slope" || p.kind === "stairs" ? Math.max(p.from, p.to) : p.floor);
    }
  }
  return top;
}

// The cells of a room a way out keeps off, each with its reason, for a stroke's "avoid" (rooms.py's rules): a start
// point's (Link would come in on it), a scenery piece's (it stands on plain floor), and the floor in front of a door, on
// this side (a way's floor is dry and plain DOOR_FLOOR out from it). ways: [{at: [x, z], wide}]; things: [{type, value}]
export function exitAvoid(room, ways, things) {
  const out = new Map(), g = gridOf(room);
  const cellOf = (x, z) => [Math.floor((x - g.at[0]) / g.cell), Math.floor((z - g.at[1]) / g.cell)];
  for (const w of ways) {
    const half = Math.max((w.wide || 120) / 2, 70) + g.cell / 2;
    for (let r = 0; r < g.rows; r++) {
      for (let c = 0; c < g.cols; c++) {
        const x = g.at[0] + (c + 0.5) * g.cell, z = g.at[1] + (r + 0.5) * g.cell;
        if (Math.abs(x - w.at[0]) < half && Math.abs(z - w.at[1]) < half) {
          out.set(c + "," + r, "A door needs plain floor in front of it: put the way out further off");
        }
      }
    }
  }
  for (const t of things) {
    if (t.type !== "spawn" && t.type !== "piece") continue;
    const v = t.value || {};
    const at = Array.isArray(v.cell) ? v.cell : Array.isArray(v.pos) ? cellOf(v.pos[0], v.pos[2]) :
      Array.isArray(v.at) ? cellOf(v.at[0], v.at[1]) : null;
    if (at) out.set(at.join(), t.type === "spawn" ? "Link starts there: a way out can't go under a start point" :
      "Scenery stands there: a way out goes on open floor");
  }
  return out;
}

// The longest ramp a run of so many cells may rise, in whole steps (two at most), at least a step
export function rampRise(len, cellSize) {
  const most = Math.floor((SLOPE_MAX * len * cellSize + 1e-6) / STEP) * STEP;
  return Math.max(STEP, Math.min(2 * STEP, most));
}

// ---------------------------------------------------------------------------------------------------------------------
// A stroke: begun on a cell, added to cell by cell, its result written once

export class Stroke {
  // tool: a ground tool's id; opts: {height (Floor's, in units), depth ("shallow" | "deep"), dir (a ramp's, when the
  // drag gives none), to (Exit's: where it leads, "back" by default), avoid (Exit's: cells it keeps off, [column, row]
  // to the reason)}; room: the room as the stroke begins; start: [column, row]
  constructor(tool, opts, room, start) {
    const g = gridOf(room);
    this.tool = tool;
    this.opts = opts || {};
    this.room = room;
    this.size = g.cell;
    this.base = g.cells;
    this.baseLegend = room.legend && typeof room.legend === "object" ? room.legend : {};
    this.cells = this.base;
    this.legend = this.baseLegend;
    this.start = start;
    this.path = [];
    this.seen = new Set();
    this.moved = new Set();  // (ramp letters moved a step)
    this.problem = null;
    this.dir = this.opts.dir || "n";
    this.letter = undefined;
    if (tool === "floor") this.fixed(typeof this.opts.height === "number" ? this.opts.height : 0, true);
    else if (tool === "pit") this.fixed("pit", true);
    else if (tool === "wall") this.letter = SOLID;
    else if (tool === "exit") this.to = this.opts.to === undefined ? "back" : this.opts.to;
    else if (tool === "eraser") this.letter = this.take(floorLetter(this.legend, this.base));
    else if (tool === "water") {
      const level = waterLevel(this.base, this.baseLegend, start[0], start[1]);
      const deep = DEPTHS[this.opts.depth] || DEPTHS.deep;
      this.fixed({ floor: level - deep, water: level }, true);
    }
  }

  // A letter made: the stroke's legend takes it (null: none left, said once)
  take(answer) {
    if (!answer.letter) {
      this.problem = "This room has too many kinds of ground: erase some to make room";
      return null;
    }
    this.legend = answer.legend;
    return answer.letter;
  }

  fixed(value, loose) {
    this.letter = this.take(letterFor(this.legend, this.base, value, { loose }));
  }

  // A cell the pointer has passed: answers whether the draft changed
  add(c, r) {
    if (r < 0 || r >= this.base.length || c < 0 || c >= (this.base[r] || "").length) return false;
    const key = r * 4096 + c;
    if (this.seen.has(key)) return false;
    this.seen.add(key);
    this.path.push([c, r]);
    const before = this.cells, legendBefore = this.legend;
    if (this.tool === "raise" || this.tool === "lower") this.step(c, r, this.tool === "raise" ? 1 : -1);
    else if (this.tool === "stairs" || this.tool === "slope") this.ramp();
    else if (this.tool === "exit") this.exitAt(c, r);
    else if (this.letter) this.cells = withLetters(this.cells, [[c, r]], this.letter);
    return this.cells !== before || this.legend !== legendBefore;
  }

  step(c, r, dir) {
    const ch = letterAt(this.base, c, r);
    if (!isCell(ch) || this.baseLegend[ch] === undefined) return;
    const next = stepped(this.baseLegend[ch], dir);
    if (!next) return;
    if (next.ramp) {  // (the whole ramp a step up or down, once a stroke)
      if (this.moved.has(ch)) return;
      this.moved.add(ch);
      const p = brushParts(this.baseLegend[ch]);
      if (Math.min(p.from, p.to) + dir * STEP < LOW || Math.max(p.from, p.to) + dir * STEP > HIGH) return;
      this.legend = { ...this.legend, [ch]: brushValue({ ...p, from: p.from + dir * STEP, to: p.to + dir * STEP }) };
      return;
    }
    const letter = next.floorAt !== undefined ? this.take(floorLetter(this.legend, this.base)) :
      this.take(letterFor(this.legend, this.base, next.value, { loose: false }));
    if (letter) this.cells = withLetters(this.cells, [[c, r]], letter);
  }

  // A way out on a cell's floor as it is (its height and its look kept): only on flat, dry floor (a pit, a ramp, water
  // and a wall have none), and never where the stroke's avoid says (a start point, the floor in front of a door)
  exitAt(c, r) {
    const ch = letterAt(this.base, c, r);
    const v = isCell(ch) ? this.baseLegend[ch] : undefined;
    const p = v === undefined ? null : brushParts(v);
    const why = this.opts.avoid && this.opts.avoid.get(c + "," + r);
    if (why) {
      this.problem = why;
      return;
    }
    if (!p || p.kind === "pit" || p.kind === "unknown" || p.kind === "slope" || p.kind === "stairs" ||
        p.water !== undefined) {
      this.problem = "A way out goes on flat, dry floor";
      return;
    }
    if (JSON.stringify(p.exit) === JSON.stringify(this.to)) return;
    const value = brushValue({ ...p, kind: "exit", exit: this.to });
    const letter = this.take(letterFor(this.legend, this.base, value, { loose: false, prefer: KIND_LETTER.exit }));
    if (letter) this.cells = withLetters(this.cells, [[c, r]], letter);
  }

  // Stairs or a slope along the path: its uphill the drag's way (else the tool's), from the floor behind its low end
  // to the floor past its high end
  ramp() {
    const path = this.path;
    const [c0, r0] = path[0], [c1, r1] = path[path.length - 1];
    if (c1 !== c0 || r1 !== r0) {
      this.dir = Math.abs(c1 - c0) >= Math.abs(r1 - r0) ? (c1 > c0 ? "e" : "w") : (r1 > r0 ? "s" : "n");
    }
    const [dc, dr] = DIRS[this.dir];
    const t = ([c, r]) => c * dc + r * dr;
    const ts = path.map(t);
    const lo = Math.min(...ts), hi = Math.max(...ts);
    const len = hi - lo + 1;
    const on = new Set(path.map(([c, r]) => r * 4096 + c));
    const around = (sign) => {
      const hs = [];
      for (const [c, r] of path.filter((p) => t(p) === (sign < 0 ? lo : hi))) {
        const nc = c + sign * dc, nr = r + sign * dr;
        if (on.has(nr * 4096 + nc)) continue;
        const h = heightIn(this.base, this.baseLegend, nc, nr);
        if (h !== null) hs.push(Math.round(h));
      }
      return hs.length ? Math.max(...hs) : null;
    };
    const rise = rampRise(len, this.size);
    let from = around(-1), to = around(1);
    if (from === null) {
      const own = heightIn(this.base, this.baseLegend, c0, r0);
      from = to !== null && to - rise >= 0 ? to - rise : own === null ? 0 : Math.round(own);
    }
    if (to === null || to <= from) to = from + rise;
    this.problem = to - from > SLOPE_MAX * len * this.size + 1e-6 ?
      `Too steep for ${len === 1 ? "one square" : len + " squares"}: make it longer` : null;
    const value = { [this.tool]: this.dir, from, to };
    const answer = letterFor(this.baseLegend, this.base, value, { loose: true, prefer: KIND_LETTER[this.tool] });
    if (!answer.letter) {
      this.problem = "This room has too many kinds of ground: erase some to make room";
      return;
    }
    this.legend = answer.legend;
    this.cells = withLetters(this.base, path, answer.letter);
  }

  // What to write: {cells, legend, height}, each only where it changed (null: nothing did). Letters the stroke left
  // unused that were plain ground are taken out of the legend; the room grows taller where a floor rose too near its top
  result() {
    if (this.cells === this.base && this.legend === this.baseLegend) return null;
    let legend = this.legend;
    const before = letterCounts(this.base), after = letterCounts(this.cells);
    for (const k of Object.keys(legend)) {
      if (before[k] && !after[k] && plain(legend[k])) {
        if (legend === this.legend) legend = { ...legend };
        delete legend[k];
      }
    }
    const out = {};
    if (this.cells !== this.base) out.cells = this.cells;
    if (JSON.stringify(legend) !== JSON.stringify(this.baseLegend)) out.legend = legend;
    const height = typeof this.room.height === "number" ? this.room.height : HEIGHT_DEFAULT;
    const top = highest(this.cells, legend);
    if (top + HEADROOM > height) out.height = Math.min(HEIGHT_MAX, Math.ceil((top + HEADROOM + 30) / 20) * 20);
    return Object.keys(out).length ? out : null;
  }
}

// The Floor tool's steps, for its picture: [{steps, height}] from 0 to STEPS_MAX
export const FLOOR_STEPS = Array.from({ length: STEPS_MAX + 1 }, (_, i) => ({ steps: i, height: i * STEP }));

// The turn button's next way
export const turned = (dir) => DIR_ORDER[(DIR_ORDER.indexOf(dir) + 1) % 4];
export const dirArrow = (dir) => ARROWS[dir] || "↑";
