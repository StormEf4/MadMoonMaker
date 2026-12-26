// The plan: a room from above on a canvas, and what the maker does on it (README.md, "Rooms"). Drawn by hand, all of
// it each frame something changes, so painting a room of 64 by 64 cells keeps up with the pointer: a stroke is kept
// here as a draft and given to the view once, as the pointer comes up (one step of the undo). rooms/view.js gives it
// the room and what's in it (setData) and takes what the maker did through its calls:
//   onSelect(ptr | null), onCells(cells, label), onMove(marker, {cell, dx, dz}), onBox(box), onPlace({cell, x, z}),
//   onPick(letter), onHover(info | null)
// and in simple mode (EASY.md; rooms/easy.js), where things are drawn as their pictures and the ground is made by the
// ground tools' strokes (rooms/ground.js): onGround(stroke, erased pointers), onGridEdge(edge, cells), onRefused(why)
// The stage is dark in both themes, as the 3D view beside it and the game-room picker are: the map's own colours.
import { DIRS, GRID_MAX, LOOK_DEFAULTS, brushParts, fillCells, gridOf, heightIn, heightRange, isCell, letterAt,
         lineCells, rectCells, thingWords, withLetters } from "./model.js";
import { footprint, isGate, isPlatform } from "./movers.js";
import { hungAt, isHung, standsAt } from "./spots.js";
import { canvasFont } from "../ui/index.js";
import { material } from "./floors.js";
import { lookParts } from "./look.js";
import { picture } from "./pictures.js";

export const MAP = {
  ground: "#0d1815", solid: "#182a22", solidHatch: "#263d32", grid: "rgba(255, 255, 255, 0.07)",
  cliff: "rgba(4, 6, 8, 0.9)", wall: "#e6dfc4", pit: "#050607", pitHatch: "rgba(196, 72, 66, 0.6)",
  water: "rgba(48, 124, 222, 0.52)", waterLine: "rgba(176, 214, 255, 0.8)", exit: "#f2c14e", unknown: "#80293d",
  chevron: "rgba(255, 255, 255, 0.85)", letter: "rgba(255, 255, 255, 0.45)", hover: "rgba(255, 255, 255, 0.8)",
  select: "#ffd75e", error: "#ff6b61", warn: "#f2b84b", mark: "#5cd0c8", piece: "#e0c48f", pieceEdge: "#2e2414",
  spawn: "#3ddc84", ink: "#14180f", label: "#f5ecd0", labelPlate: "rgba(8, 16, 13, 0.88)",
  plate: "rgba(246, 236, 205, 0.97)", foot: "rgba(214, 198, 150, 0.55)",
  way: { door: "#b9793f", shutter: "#a8b4c4", boss: "#ff5a4f", hall: "#7f8cff", opening: "#7fe3ff" },
  thing: ["#f2c14e", "#4ea8f2", "#f25c8a", "#b48cf2", "#5cf2b0", "#f2884e", "#9ef24e", "#4ef2f2"],
};
// Floors by height, the room's lowest to its highest: deep teal, sage, sand
const RAMP = [[0, [44, 86, 96]], [0.5, [104, 140, 118]], [1, [204, 182, 132]]];
// A way's picture on simple mode's plan (an opening and a passage have none: a gap in the wall is what they are)
const WAY_ART = { door: "door:door", shutter: "door:bars", boss: "door:boss" };
const WAY_WIDE = { door: 60, shutter: 80, boss: 120, hall: 100, opening: 120 };
const PIECE_DEFAULTS = { radius: 24, height: 200, sides: 6, wide: 80, deep: 80, tall: 60, length: 200, thick: 30,
                         span: 100, steps: 4, run: 30 };
// The newer kinds from above: round (its radius's default, its sides) or square (its width's key and default, its
// depth's: a number alone where its kind has no size for it)
const PIECE_ROUND = { fountain: [110, 8], well: [50, 10], pavilion: [140, 8], crystals: [50, 6], tree: [22, 9],
                      mushroom: [70, 12], lamp: [14, 6] };
const PIECE_SQUARE = { obelisk: [["wide", 56], ["wide", 56]], pedestal: [["wide", 70], ["wide", 70]],
                       boulder: [["wide", 110], ["wide", 110]], fence: [["length", 200], [null, 12]],
                       table: [["wide", 120], ["deep", 70]], bookcase: [["wide", 110], ["deep", 40]] };
const SHORT = { pot: "Po", crate: "Cr", chest: "Ch", pickup: "Pk", switch: "Sw", torch: "To", block: "Bl",
                enemy: "En", person: "Pe", sign: "Si", thing: "Th", event: "Ev", item: "It", boss: "Bo", creature: "Cr", actor: "Ac" };
const CLICK = 4;  // px: a press that moves less is a click
const EDGE = 36, GAP = 14;  // px: a fitted room's margin to the canvas's edge, and to a thing of the stage's (keepOff)
const SNAP = 10;  // a box room's edges and things move in steps of this

// (the 3D view's colour for a thing's kind, so a thing is the same colour in both)
export function thingColour(kind) {
  let h = 0;
  for (const ch of String(kind)) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return MAP.thing[h % MAP.thing.length];
}

export function rampColour(h, lo, hi) {
  const t = hi - lo < 1 ? 0.3 : Math.max(0, Math.min(1, (h - lo) / (hi - lo)));
  let i = 0;
  while (i < RAMP.length - 2 && t > RAMP[i + 1][0]) i++;
  const [t0, a] = RAMP[i], [t1, b] = RAMP[i + 1];
  const k = (t - t0) / (t1 - t0);
  return `rgb(${a.map((v, j) => Math.round(v + (b[j] - v) * k)).join(", ")})`;
}

// What a floor's height washes over its own look with in simple mode: nothing on the ground, sand the higher it is, deep
// teal under it
function toneColour(h, lo, hi) {
  if (Math.abs(h) < 1) return "rgba(0, 0, 0, 0)";
  return h > 0 ? `rgba(255, 232, 170, ${(0.12 + 0.4 * Math.min(1, h / Math.max(1, hi))).toFixed(3)})` :
    `rgba(12, 46, 58, ${(0.3 + 0.3 * Math.min(1, h / Math.min(-1, lo))).toFixed(3)})`;
}

// A brush's colour on the map (and its palette swatch)
export function brushColour(v, lo, hi) {
  const p = brushParts(v);
  if (p.kind === "pit") return MAP.pit;
  if (p.kind === "unknown") return MAP.unknown;
  if (p.kind === "slope" || p.kind === "stairs") return rampColour((p.from + p.to) / 2, lo, hi);
  return rampColour(p.floor, lo, hi);
}

const snap = (v) => Math.round(v / SNAP) * SNAP;
// A part's moves in simple mode (theme.css's motion): one put lands with a little spring, one taken away shrinks and
// fades where it was. Keyed by what it is and where, so a part moved lands at its new spot and nothing leaves its old
// one, and a list renumbered by a removal isn't taken for parts put. None with prefers-reduced-motion.
const LAND_MS = 240, GO_MS = 200;
const partKey = (it) => {
  const v = it.value || {};
  return `${it.type}|${v.kind || v.piece || ""}|${JSON.stringify(v.cell || v.pos || v.at || null)}`;
};
const partKind = (key) => key.slice(0, key.lastIndexOf("|"));
const springOut = (t) => 1 + 2.70158 * (t - 1) ** 3 + 1.70158 * (t - 1) ** 2;  // (past 1 a little, then back)
const stillMotion = () => typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;

// A card (its left and top in a stage's pixels, w by h) moved off the stage's own things: Plan.clearOf, and the big 3D
// view's (rooms/build3d.js). The stage: {w, h, footTop, chrome: {boxes}, clear}
export function clearOf(stage, left, top, w, h) {
  let [l, t] = [left, top];
  const boxes = stage.chrome ? stage.chrome.boxes : [], on = (b) => l < b[2] && l + w > b[0] && t < b[3] && t + h > b[1];
  for (const b of boxes) if (on(b)) t = b[3] + 8;
  t = Math.max(8, Math.min(t, stage.footTop - h - 8));
  for (const b of boxes) if (on(b)) l = Math.max(8, Math.min(b[2] + 8, stage.w - w - 8));  // (too tall to go below it)
  if (!stage.clear) return [l, t];
  const [cw, ch] = stage.clear;
  if (l + w <= stage.w - cw || t + h <= stage.h - ch) return [l, t];
  if (stage.h - ch - h - 8 >= 8) return [l, stage.h - ch - h - 8];
  return [Math.max(8, stage.w - cw - w - 8), t];
}

export class Plan {
  constructor(canvas, calls) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
    this.calls = calls;
    this.d = null;
    this.scale = 1;
    this.cx = 0;
    this.cz = 0;
    this.w = 1;
    this.h = 1;
    this.dpr = 1;
    this.hover = null;
    this.drag = null;
    this.draft = null;
    this.terrain = null;
    this.fittedTo = null;
    this.raf = 0;
    this.hits = [];
    this.space = false;
    this.draws = 0;
    this.stroke = null;  // (simple mode: a ground tool's stroke, its cells and legend the draft)
    this.erased = null;  // (the eraser's: the parts it has passed over)
    this.fitNow = null;  // (the part being put: whether it fits where the pointer is)
    this.clear = null;  // (the 3D peek's corner, kept clear by a fit)
    this.chrome = null;  // (the stage's foot and boxes, kept clear by a fit: keepOff)
    this.parts = new Map();  // (simple mode: the parts drawn, by partKey, to tell those put and taken away)
    this.landing = new Map();  // (partKey: when it was put)
    this.going = [];  // ({it, t}: parts taken away, drawn going)
    this.onPicture = () => this.redraw();
    this.layers = [];  // (other parts' drawings over the plan: addLayer)
    this.watchers = new Set();  // (told of each draw: watch)
    this.far = null;  // (the pointer over the big 3D view: farOver)
    const on = (t, f, o) => canvas.addEventListener(t, f, o);
    on("pointerdown", (e) => this.down(e));
    on("pointermove", (e) => this.move(e));
    on("pointerup", (e) => this.up(e));
    on("pointercancel", () => this.cancel());
    on("pointerleave", () => this.leave());
    on("wheel", (e) => this.wheel(e), { passive: false });
    on("contextmenu", (e) => e.preventDefault());
    this.keys = (e) => {
      if (e.code !== "Space" || /^(INPUT|TEXTAREA|SELECT)$/.test((e.target && e.target.tagName) || "")) return;
      if (e.type === "keydown" && !this.hover) return;
      this.space = e.type === "keydown";
      this.cursor();
      if (this.space) e.preventDefault();
    };
    window.addEventListener("keydown", this.keys);
    window.addEventListener("keyup", this.keys);
  }

  // Other parts' drawings and overlays (src/rooms/overlays.js): a layer drawn on this canvas after the plan's things,
  // and a watcher told of every draw (a pan, a zoom, a change), so an overlay of elements follows the plan
  addLayer(layer) {
    this.layers = this.layers.filter((l) => l.id !== layer.id).concat([layer]);
    this.redraw();
    return () => {
      this.layers = this.layers.filter((l) => l !== layer);
      this.redraw();
    };
  }

  watch(fn) {
    this.watchers.add(fn);
    return () => this.watchers.delete(fn);
  }

  dispose() {
    this.watchers.clear();
    this.layers = [];
    cancelAnimationFrame(this.raf);
    window.removeEventListener("keydown", this.keys);
    window.removeEventListener("keyup", this.keys);
  }

  resize(w, h, dpr) {
    const w1 = Math.max(1, w), h1 = Math.max(1, h);
    if (this.drag && this.scale) {
      // (under a held pointer the room stays where it is on the screen: the canvas's top left keeps its spot in the
      // room as it grows or shrinks, so a part dragged lands where it's let go)
      this.cx += (w1 - this.w) / 2 / this.scale;
      this.cz += (h1 - this.h) / 2 / this.scale;
    }
    this.w = w1;
    this.h = h1;
    this.dpr = dpr;
    this.canvas.width = Math.round(this.w * dpr);
    this.canvas.height = Math.round(this.h * dpr);
    // (never under a held pointer: a drag's inspector changing the canvas's size would move the room under it, and
    // the part would land a cell off; fitted once the pointer's let go, after its drop: refitLater)
    if (this.d && (this.fittedTo !== this.d.ptr || !this.moved)) this.fitUnlessHeld();
    this.draw();
  }

  fitUnlessHeld() {
    if (this.drag) this.fitDue = true;
    else this.fit();
  }

  // A fit a drag held back, once the pointer's let go (after the drop has read where it was)
  refitLater() {
    if (!this.fitDue) return;
    this.fitDue = false;
    setTimeout(() => {
      if (!this.drag && this.d && (this.fittedTo !== this.d.ptr || !this.moved)) this.fit();
    }, 0);
  }

  setData(d) {
    const was = this.d;
    this.d = d;
    // (fitted again for another room, or the same place in another project: d.opened is the store's opened project)
    if (!was || d.ptr !== was.ptr || d.opened !== was.opened || !this.fittedTo) this.fitUnlessHeld();
    this.noteParts(was, d);
    if (!d.placing && this.drag && this.drag.type === "place") {
      this.drag = null;
      this.refitLater();
    }
    this.cursor();
    this.redraw();
  }

  // The parts put and taken away since the last data, in the same room of the same project (simple mode)
  noteParts(was, d) {
    const now = new Map();
    if (d.simple) for (const it of d.things || []) now.set(partKey(it), it);
    const same = was && was.simple && d.simple && d.ptr === was.ptr && d.opened === was.opened;
    if (!same) {
      this.landing.clear();
      this.going = [];
    } else if (was.things !== d.things && !stillMotion()) {
      const t = performance.now();
      const put = [...now.keys()].filter((k) => !this.parts.has(k));
      const moved = new Map();  // (a kind both taken and put: that part moved)
      for (const k of put) moved.set(partKind(k), (moved.get(partKind(k)) || 0) + 1);
      for (const [k, it] of this.parts) {
        if (now.has(k)) continue;
        const n = moved.get(partKind(k)) || 0;
        if (n) moved.set(partKind(k), n - 1);
        else this.going.push({ it, t });
      }
      for (const k of put) this.landing.set(k, t);
    }
    this.parts = now;
  }

  // ---------------------------------------------------------------------------------------------------------------
  // Where things are on the canvas

  bounds() {
    const d = this.d;
    if (!d) return [0, 0, 100, 100];
    if (d.kind === "box") {
      const b = Array.isArray(d.room.box) ? d.room.box : [0, 0, 100, 100];
      return [Math.min(b[0], b[2]), Math.min(b[1], b[3]), Math.max(b[0], b[2]), Math.max(b[1], b[3])];
    }
    const g = gridOf(d.room);
    return [g.at[0], g.at[1], g.at[0] + Math.max(1, g.cols) * g.cell, g.at[1] + Math.max(1, g.rows) * g.cell];
  }

  fit() {
    if (!this.d || this.w < 8 || this.h < 8) return;
    const [x0, z0, x1, z1] = this.bounds();
    const W = Math.max(1, x1 - x0), H = Math.max(1, z1 - z0);
    // (simple mode: clear of the stage's own things, and beside or above the 3D peek unless that shrinks it too much)
    const hard = this.chromeBoxes();
    let a = this.freeArea(W, H, hard);
    if (this.clear && a) {
      const [cw, ch] = this.clear;
      const b = this.freeArea(W, H, hard.concat([[this.w - cw, this.h - ch, this.w, this.h]]));
      if (b && b.s >= 0.6 * a.s) a = b;
    }
    if (!a) a = { s: Math.min((this.w - 2 * EDGE) / W, (this.h - 2 * EDGE) / H), cx: this.w / 2, cy: this.h / 2 };
    this.scale = Math.max(0.01, a.s);
    this.cx = (x0 + x1) / 2 - (a.cx - this.w / 2) / this.scale;
    this.cz = (z0 + z1) / 2 - (a.cy - this.h / 2) / this.scale;
    this.fittedTo = this.d.ptr;
    this.moved = false;  // (until the maker pans or zooms, a new size fits it again)
    this.redraw();
  }

  // The biggest a room W by H (the game's units) is drawn clear of the boxes ([left, top, right, bottom] in the plan's
  // pixels), and where: of the rectangles between the canvas's edges and the boxes' sides, the one it fits biggest in
  // (EDGE pixels from the canvas's edge, GAP from a box's; of two as good, the bigger), its scale and its middle
  freeArea(W, H, boxes) {
    const bx = boxes.map((b) => [Math.max(0, b[0]), Math.max(0, b[1]), Math.min(this.w, b[2]), Math.min(this.h, b[3])])
      .filter((b) => b[2] > b[0] && b[3] > b[1]);
    const ls = [0, ...bx.map((b) => b[2])], rs = [this.w, ...bx.map((b) => b[0])];
    const ts = [0, ...bx.map((b) => b[3])], bs = [this.h, ...bx.map((b) => b[1])];
    let best = null;
    for (const l of ls) for (const r of rs) for (const t of ts) for (const b of bs) {
      if (r - l < 16 || b - t < 16 || bx.some((o) => o[0] < r && o[2] > l && o[1] < b && o[3] > t)) continue;
      const ml = l > 0 ? GAP : EDGE, mr = r < this.w ? GAP : EDGE, mt = t > 0 ? GAP : EDGE, mb = b < this.h ? GAP : EDGE;
      const s = Math.min((r - l - ml - mr) / W, (b - t - mt - mb) / H);
      const size = (r - l) * (b - t);
      if (s > 0 && (!best || s > best.s * 1.0001 || (s > best.s * 0.9999 && size > best.size))) {
        best = { s, size, cx: (l + ml + r - mr) / 2, cy: (t + mt + b - mb) / 2 };
      }
    }
    return best;
  }

  // Simple mode: the corner the room keeps out of when it's fitted (the 3D peek's, w by h at the bottom right)
  keepClear(w, h) {
    const clear = w > 0 && h > 0 ? [Math.round(w), Math.round(h)] : null;
    if (String(clear) === String(this.clear)) return;
    this.clear = clear;
    if (this.d && !this.moved) this.fitUnlessHeld();
  }

  // Simple mode: the stage's own things the room keeps out of when it's fitted, and a card off them (clearOf): the
  // band of `foot` pixels at its bottom (the zoom, the line of words, the toasts), and boxes such as the Room button
  // ([left, top, right, bottom] in the plan's pixels)
  keepOff({ foot = 0, boxes = [] } = {}) {
    const next = { foot: Math.round(foot), boxes: boxes.map((b) => b.map(Math.round)) };
    if (JSON.stringify(next) === JSON.stringify(this.chrome)) return;
    this.chrome = next;
    if (this.d && !this.moved) this.fitUnlessHeld();
  }

  chromeBoxes() {
    if (!this.chrome) return [];
    const out = this.chrome.boxes.slice();
    if (this.chrome.foot > 0) out.push([0, this.h - this.chrome.foot, this.w, this.h]);
    return out;
  }

  // The plan's height above its foot's band (a card kept above it)
  get footTop() {
    return this.h - (this.chrome ? this.chrome.foot : 0);
  }

  // Simple mode: a card of an overlay (its left and top in the plan's pixels, w by h) moved out of the 3D peek's corner
  // (above the corner where it fits, else to its left), off the stage's boxes (below one) and above its foot
  clearOf(left, top, w, h) {
    return clearOf(this, left, top, w, h);
  }

  zoomBy(f, sx = this.w / 2, sy = this.h / 2) {
    this.moved = true;
    const [x, z] = this.toWorld(sx, sy);
    this.scale = Math.max(0.01, Math.min(20, this.scale * f));
    this.cx = x - (sx - this.w / 2) / this.scale;
    this.cz = z - (sy - this.h / 2) / this.scale;
    this.redraw();
  }

  // Centre on a point of the world (a thing a problem's click goes to)
  centreOn(x, z) {
    this.cx = x;
    this.cz = z;
    this.redraw();
  }

  toScreen(x, z) {
    return [(x - this.cx) * this.scale + this.w / 2, (z - this.cz) * this.scale + this.h / 2];
  }

  toWorld(sx, sy) {
    return [(sx - this.w / 2) / this.scale + this.cx, (sy - this.h / 2) / this.scale + this.cz];
  }

  // A cell's middle on the page (the tests', and a problem's click)
  clientOfCell(c, r) {
    const g = gridOf(this.d.room);
    return this.clientOf(g.at[0] + (c + 0.5) * g.cell, g.at[1] + (r + 0.5) * g.cell);
  }

  clientOf(x, z) {
    const rect = this.canvas.getBoundingClientRect();
    const [sx, sy] = this.toScreen(x, z);
    return [rect.left + sx, rect.top + sy];
  }

  local(e) {
    const rect = this.canvas.getBoundingClientRect();
    return [e.clientX - rect.left, e.clientY - rect.top];
  }

  // The grid's cell at a point of the world (null outside the grid)
  cellAt(x, z) {
    if (!this.d || this.d.kind !== "grid") return null;
    const g = gridOf(this.d.room);
    const c = Math.floor((x - g.at[0]) / g.cell), r = Math.floor((z - g.at[1]) / g.cell);
    return c >= 0 && r >= 0 && c < g.cols && r < g.rows ? [c, r] : null;
  }

  // The cell a point is in, the grid's or past it (null in a box room)
  rawCell(x, z) {
    if (!this.d || this.d.kind !== "grid") return null;
    const g = gridOf(this.d.room);
    return [Math.floor((x - g.at[0]) / g.cell), Math.floor((z - g.at[1]) / g.cell)];
  }

  cells() {
    return this.draft || gridOf(this.d.room).cells;
  }

  // ---------------------------------------------------------------------------------------------------------------
  // The pointer

  down(e) {
    if (!this.d) return;
    const [sx, sy] = this.local(e);
    const [x, z] = this.toWorld(sx, sy);
    this.far = null;
    this.canvas.setPointerCapture(e.pointerId);
    this.canvas.focus({ preventScroll: true });
    const at = { sx, sy, x, z };
    if (e.button === 1 || e.button === 2 || this.space) {
      this.drag = { type: "pan", ...at, cx: this.cx, cz: this.cz };
      return;
    }
    if (e.button !== 0) return;
    const d = this.d;
    if (d.simple) {
      this.downSimple(at);
      this.cursor();
      this.redraw();
      return;
    }
    if (d.placing) {
      this.drag = { type: "place", ...at };
      return;
    }
    if (d.kind === "box") {
      const edge = this.edgeAt(sx, sy);
      if (edge) {
        this.drag = { type: "edge", edge, ...at, box: this.bounds() };
        return;
      }
    }
    const tool = d.kind === "box" ? "select" : d.tool;
    if (tool === "select") {
      const hit = this.hitAt(sx, sy);
      if (hit) {
        this.calls.onSelect(hit.ptr);
        this.drag = hit.movable ? { type: "move", hit, ...at, cell: this.rawCell(hit.x, hit.z), to: null } :
          { type: "none", ...at };
      } else {
        this.calls.onSelect(null);
        this.drag = { type: "pan", ...at, cx: this.cx, cz: this.cz, empty: true };
      }
      return;
    }
    const cell = this.cellAt(x, z);
    if (!cell) {
      this.drag = { type: "pan", ...at, cx: this.cx, cz: this.cz };
      return;
    }
    const cells = gridOf(d.room).cells;
    if (tool === "paint") {
      this.draft = withLetters(cells, [cell], d.brush);
      this.drag = { type: "paint", ...at, last: cell };
    } else if (tool === "rect") {
      this.drag = { type: "rect", ...at, a: cell, b: cell };
    } else if (tool === "fill") {
      this.drag = { type: "none", ...at };
      const next = withLetters(cells, fillCells(cells, cell[0], cell[1]), d.brush);
      if (next !== cells) this.calls.onCells(next, "fill");
    } else if (tool === "pick") {
      this.drag = { type: "none", ...at };
      const ch = letterAt(cells, cell[0], cell[1]);
      if (ch !== undefined) this.calls.onPick(isCell(ch) ? ch : ".");
    }
    this.redraw();
  }

  move(e) {
    if (!this.d) return;
    this.far = null;
    const [sx, sy] = this.local(e);
    const [x, z] = this.toWorld(sx, sy);
    this.moveTo(sx, sy, x, z);
  }

  moveTo(sx, sy, x, z) {
    this.setHover(sx, sy, x, z);
    const g = this.drag;
    if (!g) return;
    if (this.far ? this.far.moved : Math.hypot(sx - g.sx, sy - g.sy) > CLICK) g.moved = true;
    if (g.type === "pan") {
      if (g.moved) this.moved = true;
      this.cx = g.cx - (sx - g.sx) / this.scale;
      this.cz = g.cz - (sy - g.sy) / this.scale;
    } else if (g.type === "paint") {
      const cell = this.cellAt(x, z);
      if (cell && (cell[0] !== g.last[0] || cell[1] !== g.last[1])) {
        this.draft = withLetters(this.draft, lineCells(g.last[0], g.last[1], cell[0], cell[1]), this.d.brush);
        g.last = cell;
      }
    } else if (g.type === "rect") {
      const cell = this.cellAt(x, z);
      if (cell) g.b = cell;
    } else if (g.type === "move" && g.moved) {
      if (this.d.kind === "grid") {
        const gr = gridOf(this.d.room);
        const c = Math.max(0, Math.min(gr.cols - 1, Math.floor((x - gr.at[0]) / gr.cell)));
        const r = Math.max(0, Math.min(gr.rows - 1, Math.floor((z - gr.at[1]) / gr.cell)));
        if (!g.to || g.to[0] !== c || g.to[1] !== r) {  // (simple mode: why it can't go there, shown as it's dragged)
          const from = g.cell || [0, 0];
          g.why = this.d.simple && this.d.moveWhy && (c !== from[0] || r !== from[1]) ? this.d.moveWhy(g.hit, [c, r]) :
            null;
          this.cursor();
        }
        g.to = [c, r];
      } else g.to = [snap(x - g.x), snap(z - g.z)];
    } else if (g.type === "edge") {
      g.to = this.edgeBox(g, x, z);
      g.why = this.d.simple && this.d.sideWhy && g.to ? this.d.sideWhy(g.edge, [
        Math.min(g.to[0], g.to[2]), Math.min(g.to[1], g.to[3]), Math.max(g.to[0], g.to[2]), Math.max(g.to[1], g.to[3])]) : null;
    } else if (g.type === "stroke") {
      this.strokeTo(sx, sy, x, z);
    } else if (g.type === "gridEdge") {
      g.delta = this.gridEdgeDelta(g.edge, x, z);
      g.why = g.delta && this.d.sideWhy ? this.d.sideWhy(g.edge, this.grownBy(g.edge, g.delta)) : null;
    }
    this.redraw();
  }

  up(e) {
    const g = this.drag;
    this.drag = null;
    this.refitLater();
    if (!g || !this.d) return;
    if (this.canvas.hasPointerCapture && this.canvas.hasPointerCapture(e.pointerId)) {
      this.canvas.releasePointerCapture(e.pointerId);
    }
    if (g.type === "stroke") {
      const stroke = this.stroke, erased = this.erased ? [...this.erased] : [];
      this.stroke = null;
      this.erased = null;
      this.draft = null;
      this.calls.onGround(stroke, erased);
    } else if (g.type === "gridEdge") {
      if (g.delta && g.why) this.calls.onRefused(g.why, "side");
      else if (g.delta) this.calls.onGridEdge(g.edge, g.delta);
    } else if (g.type === "place" && this.d.simple) {  // (where it's let go: its picture has followed the pointer there)
      const { x, z } = g.moved && this.hover ? this.hover : g;
      const cell = this.cellAt(x, z);
      const why = this.fits({ cell, x, z });
      if (why) this.calls.onRefused(why);
      else this.calls.onPlace({ cell, x, z, shift: e.shiftKey });
    } else if (g.type === "paint") {
      const draft = this.draft;
      this.draft = null;
      if (draft && draft !== gridOf(this.d.room).cells) this.calls.onCells(draft, "paint");
    } else if (g.type === "rect") {
      const cells = gridOf(this.d.room).cells;
      const next = withLetters(cells, rectCells(g.a[0], g.a[1], g.b[0], g.b[1]), this.d.brush);
      if (next !== cells) this.calls.onCells(next, "paint a rectangle");
    } else if (g.type === "move" && g.moved && g.to) {
      if (this.d.kind === "grid") {
        const from = g.cell || [0, 0];
        if (g.why) this.calls.onRefused(g.why, "move");
        else if (g.to[0] !== from[0] || g.to[1] !== from[1]) {
          const gr = gridOf(this.d.room);
          this.calls.onMove(g.hit, { cell: g.to, from, dx: (g.to[0] - from[0]) * gr.cell, dz: (g.to[1] - from[1]) * gr.cell });
        }
      } else if (g.to[0] || g.to[1]) this.calls.onMove(g.hit, { cell: null, dx: g.to[0], dz: g.to[1] });
    } else if (g.type === "edge" && g.moved && g.to) {
      if (g.why) this.calls.onRefused(g.why, "side");
      else this.calls.onBox(g.to);
    } else if (g.type === "place" && !g.moved) {
      const cell = this.cellAt(g.x, g.z);
      if (this.d.kind === "grid" && !cell) return;
      this.calls.onPlace({ cell, x: g.x, z: g.z, shift: e.shiftKey });
    } else if (g.type === "pan" && g.empty && !g.moved) {
      this.calls.onSelect(null);
    }
    this.redraw();
  }

  // Escape: the gesture going on is dropped
  cancel() {
    const had = !!this.drag;
    this.drag = null;
    this.refitLater();
    this.draft = null;
    this.stroke = null;
    this.erased = null;
    this.redraw();
    return had;
  }

  // The pointer over the big 3D view (rooms/build3d.js) does here what it would on this canvas, simple mode's gestures
  // all of them: where it is on the floor (x, z: the game's units), the part it's on there ({ptr}, or null), and whether
  // its press has moved. up(e) lets go, cancel() drops it, as on the canvas
  farOver(x, z, ptr = null, moved = false) {
    if (!this.d) return;
    const [sx, sy] = this.toScreen(x, z);
    this.far = { sx, sy, ptr, moved };
    this.moveTo(sx, sy, x, z);
  }

  farDown(x, z, ptr = null) {
    if (!this.d) return;
    this.farOver(x, z, ptr);
    const [sx, sy] = this.toScreen(x, z);
    this.downSimple({ sx, sy, x, z });
    this.cursor();
    this.redraw();
  }

  leave() {
    this.far = null;
    if (this.hover) {
      this.hover = null;
      this.calls.onHover(null);
      this.redraw();
    }
  }

  wheel(e) {
    e.preventDefault();
    const [sx, sy] = this.local(e);
    this.zoomBy(Math.exp(-e.deltaY * (e.deltaMode === 1 ? 0.05 : 0.0015)), sx, sy);
  }

  setHover(sx, sy, x, z) {
    const cell = this.d.kind === "grid" ? this.cellAt(x, z) : null;
    const hit = this.hitAt(sx, sy);
    const edge = this.d.kind === "box" ? this.edgeAt(sx, sy) : this.d.edges ? this.gridEdgeAt(sx, sy) : null;
    const before = this.hover;
    this.hover = { sx, sy, x, z, cell, hit, edge };
    const key = (h) => (h ? `${h.cell ? h.cell.join() : ""}|${h.hit ? h.hit.ptr : ""}|${h.edge || ""}` : "");
    if (key(before) !== key(this.hover)) {
      const cells = this.d.kind === "grid" ? this.cells() : null;
      this.calls.onHover({ cell, letter: cell ? letterAt(cells, cell[0], cell[1]) : null, hit, edge,
                           x: Math.round(x), z: Math.round(z) });
      this.cursor();
    }
    if (this.d.simple && this.d.placing) {
      const g = this.d.kind === "grid" ? gridOf(this.d.room) : null;
      const key = g ? (cell ? cell.join() : "out") : `${snap(x)},${snap(z)}`;
      if (!this.fitNow || this.fitNow.key !== key || this.fitNow.placing !== this.d.placing) {
        this.fitNow = { key, placing: this.d.placing, why: this.fits({ cell, x, z }) };
        this.cursor();
      }
    }
    if (this.d.placing || (this.d.tool === "rect" && this.drag) || this.d.kind === "grid" || this.d.simple) this.redraw();
  }

  cursor() {
    const d = this.d;
    if (!d) return;
    const h = this.hover;
    let c = "default";
    if (this.space || (this.drag && this.drag.type === "pan")) c = this.drag ? "grabbing" : "grab";
    else if (d.simple) c = this.simpleCursor();
    else if (d.placing) c = "copy";
    else if (d.kind === "box" && h && h.edge) c = h.edge === "w" || h.edge === "e" ? "ew-resize" : "ns-resize";
    else if (d.kind === "grid" && d.tool !== "select") c = d.tool === "pick" ? "cell" : "crosshair";
    else if (h && h.hit) c = h.hit.movable ? "move" : "pointer";
    this.canvas.style.cursor = c;
  }

  // ---------------------------------------------------------------------------------------------------------------
  // A box room's edges, dragged to size it

  edgeAt(sx, sy) {
    if (this.far) return null;
    const [x0, z0, x1, z1] = this.bounds();
    const [ax, ay] = this.toScreen(x0, z0), [bx, by] = this.toScreen(x1, z1);
    const near = 7;
    if (sy > ay - near && sy < by + near) {
      if (Math.abs(sx - ax) < near) return "w";
      if (Math.abs(sx - bx) < near) return "e";
    }
    if (sx > ax - near && sx < bx + near) {
      if (Math.abs(sy - ay) < near) return "n";
      if (Math.abs(sy - by) < near) return "s";
    }
    return null;
  }

  edgeBox(g, x, z) {
    const b = g.box.slice();
    const lim = (lo, hi) => Math.max(120, Math.min(6000, hi - lo));
    if (g.edge === "w") b[0] = b[2] - lim(snap(x), b[2]);
    if (g.edge === "e") b[2] = b[0] + lim(b[0], snap(x));
    if (g.edge === "n") b[1] = b[3] - lim(snap(z), b[3]);
    if (g.edge === "s") b[3] = b[1] + lim(b[1], snap(z));
    return b;
  }

  // ---------------------------------------------------------------------------------------------------------------
  // What's under the pointer: a spawn, a thing, a piece or a way (the last drawn on top first)

  hitAt(sx, sy) {
    if (this.far && this.far.sx === sx && this.far.sy === sy) return this.hits.find((h) => h.ptr === this.far.ptr) || null;
    for (let i = this.hits.length - 1; i >= 0; i--) {
      const h = this.hits[i];
      if (Math.hypot(sx - h.sx, sy - h.sy) <= h.r) return h;
    }
    return null;
  }

  // ---------------------------------------------------------------------------------------------------------------
  // Drawing

  redraw() {
    if (!this.raf) {
      this.raf = requestAnimationFrame(() => {
        this.raf = 0;
        this.draw();
      });
    }
  }

  // The cells' colours and edges, made again only when the cells or the legend change
  terrainOf(cells) {
    const legend = (this.stroke && this.stroke.legend) || this.d.room.legend || {};
    const t = this.terrain;
    const range = this.d.range || null;
    if (t && t.cells === cells && t.legend === legend && t.range === range) return t;
    const g = gridOf(this.d.room);
    let [lo, hi] = heightRange(legend, { dry: !!this.d.simple });
    if (range) [lo, hi] = [Math.min(lo, range[0]), Math.max(hi, range[1])];
    const rows = cells.length, cols = g.cols;
    const fill = [], slopes = [], cliffs = [], walls = [];
    const parts = {};
    for (const [k, v] of Object.entries(legend)) parts[k] = brushParts(v);
    const h = (c, r, u, v) => heightIn(cells, legend, c, r, u, v);
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        const ch = letterAt(cells, c, r);
        const p = isCell(ch) ? parts[ch] || { kind: "unknown" } : null;
        fill.push(p ? (p.kind === "slope" || p.kind === "stairs" ? null : brushColour(legend[ch], lo, hi)) : null);
        if (p && (p.kind === "slope" || p.kind === "stairs")) {
          const [dc, dr] = DIRS[p.dir] || DIRS.n;
          const a = h(c, r, 0.5 - dc / 2, 0.5 - dr / 2), b = h(c, r, 0.5 + dc / 2, 0.5 + dr / 2);
          const tone = this.d.simple ? toneColour : rampColour;
          slopes.push({ c, r, dc, dr, from: tone(a, lo, hi), to: tone(b, lo, hi), stairs: p.kind === "stairs" });
        }
        // (each edge once: east and south of each cell, and the grid's west and north edges)
        for (const [dc, dr, u0, v0, u1, v1] of [[1, 0, 1, 0.5, 0, 0.5], [0, 1, 0.5, 1, 0.5, 0], [-1, 0, 0, 0.5, 1, 0.5],
                                                [0, -1, 0.5, 0, 0.5, 1]]) {
          const nc = c + dc, nr = r + dr;
          const inside = nc >= 0 && nr >= 0 && nc < cols && nr < rows;
          if ((dc < 0 || dr < 0) && inside) continue;
          const other = inside ? letterAt(cells, nc, nr) : undefined;
          const seg = dc ? [c + (dc > 0 ? 1 : 0), r, c + (dc > 0 ? 1 : 0), r + 1] :
            [c, r + (dr > 0 ? 1 : 0), c + 1, r + (dr > 0 ? 1 : 0)];
          const a = isCell(ch), b = isCell(other);
          if (a !== b) walls.push(seg);
          else if (a && b) {
            const ha = h(c, r, u0, v0), hb = h(nc, nr, u1, v1);
            if (ha !== null && hb !== null && Math.abs(ha - hb) > 0.5) cliffs.push(seg);
          }
        }
      }
    }
    this.terrain = { cells, legend, range, fill, slopes, cliffs, walls, cols, rows, parts, lo, hi };
    return this.terrain;
  }

  draw() {
    const ctx = this.ctx;
    ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    ctx.fillStyle = MAP.ground;
    ctx.fillRect(0, 0, this.w, this.h);
    this.hits = [];
    if (!this.d) return;
    this.draws++;
    if (this.d.kind === "grid") this.drawGrid(ctx);
    else this.drawBox(ctx);
    this.drawExits(ctx);
    this.drawWays(ctx);
    this.drawThings(ctx);
    for (const layer of this.layers) {
      ctx.save();
      try {
        layer.draw(ctx, this);
      } catch (e) {
        console.error(`the plan's layer ${layer.id} failed:`, e);
      }
      ctx.restore();
    }
    for (const fn of [...this.watchers]) fn(this);
  }

  drawGrid(ctx) {
    const d = this.d;
    const g = gridOf(d.room);
    const cells = this.cells();
    const t = this.terrainOf(cells);
    const s = g.cell * this.scale;
    const [ox, oy] = this.toScreen(g.at[0], g.at[1]);
    const X = (c) => ox + c * s, Y = (r) => oy + r * s;
    // the cells' fills (a cell of no floor: solid, hatched). In simple mode the floor's own look, with its height's
    // tone washed over it
    const looks = (d.room.look && typeof d.room.look === "object" && d.room.look) || {};
    const floors = {};
    const legend = t.legend;
    const plain = (look, room) => `rgb(${lookParts(look, lookParts(room, LOOK_DEFAULTS.floor).colour).colour.join(", ")})`;
    const lay = (ch, fill, x, y) => {
      if (d.simple) {
        const b = legend[ch];
        if (!(ch in floors)) {
          floors[ch] = material(ctx, this, b && typeof b === "object" && b.look !== undefined ? b.look : looks.floor,
                                lookParts(looks.floor, LOOK_DEFAULTS.floor).colour);
        }
        ctx.fillStyle = floors[ch];
        ctx.fillRect(x, y, s + 0.5, s + 0.5);
        ctx.globalAlpha = 0.34;  // (calmed a little, for what stands on it to read)
        ctx.fillStyle = plain(b && typeof b === "object" ? b.look : undefined, looks.floor);
        ctx.fillRect(x, y, s + 0.5, s + 0.5);
        ctx.globalAlpha = 1;
      }
      ctx.fillStyle = fill;
      ctx.fillRect(x, y, s + 0.5, s + 0.5);
    };
    for (let r = 0; r < t.rows; r++) {
      for (let c = 0; c < t.cols; c++) {
        const ch = letterAt(cells, c, r);
        const x = X(c), y = Y(r);
        if (x > this.w || y > this.h || x + s < 0 || y + s < 0) continue;
        if (!isCell(ch)) {
          ctx.fillStyle = MAP.solid;
          ctx.fillRect(x, y, s + 0.5, s + 0.5);
          if (s >= 10) {
            ctx.strokeStyle = MAP.solidHatch;
            ctx.lineWidth = 1;
            ctx.beginPath();
            for (let k = 1; k < 4; k++) {
              ctx.moveTo(x + (k * s) / 4, y);
              ctx.lineTo(x, y + (k * s) / 4);
              ctx.moveTo(x + s, y + (k * s) / 4);
              ctx.lineTo(x + (k * s) / 4, y + s);
            }
            ctx.stroke();
          }
          continue;
        }
        const f = t.fill[r * t.cols + c];
        const p = t.parts[ch];
        if (f && p && p.kind === "pit") {
          ctx.fillStyle = f;
          ctx.fillRect(x, y, s + 0.5, s + 0.5);
        } else if (f) lay(ch, d.simple && p ? toneColour(p.floor || 0, t.lo, t.hi) : f, x, y);
      }
    }
    for (const sl of t.slopes) {
      const x = X(sl.c), y = Y(sl.r);
      const gr = ctx.createLinearGradient(x + s / 2 - (sl.dc * s) / 2, y + s / 2 - (sl.dr * s) / 2,
                                          x + s / 2 + (sl.dc * s) / 2, y + s / 2 + (sl.dr * s) / 2);
      gr.addColorStop(0, sl.from);
      gr.addColorStop(1, sl.to);
      lay(letterAt(cells, sl.c, sl.r), gr, x, y);
    }
    // pits, water, exits, unknown letters, slopes' and stairs' marks
    for (let r = 0; r < t.rows; r++) {
      for (let c = 0; c < t.cols; c++) {
        const ch = letterAt(cells, c, r);
        if (!isCell(ch)) continue;
        const p = t.parts[ch];
        const x = X(c), y = Y(r);
        if (x > this.w || y > this.h || x + s < 0 || y + s < 0) continue;
        if (!p) {
          ctx.fillStyle = MAP.unknown;
          ctx.fillRect(x, y, s + 0.5, s + 0.5);
          this.glyph(ctx, "?", x + s / 2, y + s / 2, s);
          continue;
        }
        if (p.kind === "pit") {
          ctx.strokeStyle = MAP.pitHatch;
          ctx.lineWidth = 1;
          ctx.beginPath();
          const k = Math.max(4, s / 5);
          for (let i = k; i < 2 * s; i += k) {
            ctx.moveTo(x + Math.min(i, s), y + Math.max(0, i - s));
            ctx.lineTo(x + Math.max(0, i - s), y + Math.min(i, s));
          }
          ctx.stroke();
        }
        if (p.water !== undefined) {
          ctx.fillStyle = MAP.water;
          ctx.fillRect(x, y, s + 0.5, s + 0.5);
          if (s >= 12) {
            ctx.strokeStyle = MAP.waterLine;
            ctx.lineWidth = 1;
            ctx.beginPath();
            for (const f of [0.35, 0.7]) {
              const yy = y + s * f, w = s * 0.5, x0 = x + s * (f === 0.35 ? 0.15 : 0.35);
              ctx.moveTo(x0, yy);
              ctx.quadraticCurveTo(x0 + w / 4, yy - s * 0.07, x0 + w / 2, yy);
              ctx.quadraticCurveTo(x0 + (3 * w) / 4, yy + s * 0.07, x0 + w, yy);
            }
            ctx.stroke();
          }
        }
        if (p.kind === "exit" || p.exit !== undefined) {
          ctx.strokeStyle = MAP.exit;
          ctx.lineWidth = Math.max(1.5, s / 14);
          ctx.strokeRect(x + s * 0.12, y + s * 0.12, s * 0.76, s * 0.76);
          if (s >= 14) {  // (a door's outline and its way out)
            ctx.fillStyle = MAP.exit;
            ctx.beginPath();
            ctx.moveTo(x + s * 0.5, y + s * 0.28);
            ctx.lineTo(x + s * 0.72, y + s * 0.5);
            ctx.lineTo(x + s * 0.5, y + s * 0.72);
            ctx.lineTo(x + s * 0.5, y + s * 0.6);
            ctx.lineTo(x + s * 0.3, y + s * 0.6);
            ctx.lineTo(x + s * 0.3, y + s * 0.4);
            ctx.lineTo(x + s * 0.5, y + s * 0.4);
            ctx.closePath();
            ctx.fill();
          }
        }
        if ((p.kind === "slope" || p.kind === "stairs") && s >= 9) {
          const [dc, dr] = DIRS[p.dir] || DIRS.n;
          const mx = x + s / 2, my = y + s / 2;
          if (p.kind === "stairs") {
            ctx.strokeStyle = "rgba(0, 0, 0, 0.35)";
            ctx.lineWidth = 1;
            ctx.beginPath();
            for (const f of [0.2, 0.4, 0.6, 0.8]) {
              if (dc) {
                ctx.moveTo(x + s * f, y + 1);
                ctx.lineTo(x + s * f, y + s - 1);
              } else {
                ctx.moveTo(x + 1, y + s * f);
                ctx.lineTo(x + s - 1, y + s * f);
              }
            }
            ctx.stroke();
          }
          const k = s * 0.2;  // (a chevron pointing uphill)
          ctx.strokeStyle = MAP.chevron;
          ctx.lineWidth = Math.max(1.5, s / 16);
          ctx.lineCap = "round";
          ctx.lineJoin = "round";
          ctx.beginPath();
          ctx.moveTo(mx - dc * k + dr * k, my - dr * k + dc * k);
          ctx.lineTo(mx + dc * k, my + dr * k);
          ctx.lineTo(mx - dc * k - dr * k, my - dr * k - dc * k);
          ctx.stroke();
        }
      }
    }
    // the grid's lines, the cliffs where floors meet at two heights, the walls round the outline
    if (s >= 7) {
      ctx.strokeStyle = MAP.grid;
      ctx.lineWidth = 1;
      ctx.beginPath();
      for (let c = 0; c <= t.cols; c++) {
        ctx.moveTo(Math.round(X(c)) + 0.5, Y(0));
        ctx.lineTo(Math.round(X(c)) + 0.5, Y(t.rows));
      }
      for (let r = 0; r <= t.rows; r++) {
        ctx.moveTo(X(0), Math.round(Y(r)) + 0.5);
        ctx.lineTo(X(t.cols), Math.round(Y(r)) + 0.5);
      }
      ctx.stroke();
    }
    ctx.lineCap = "round";
    const segs = (list, colour, width) => {
      ctx.strokeStyle = colour;
      ctx.lineWidth = width;
      ctx.beginPath();
      for (const [c0, r0, c1, r1] of list) {
        ctx.moveTo(X(c0), Y(r0));
        ctx.lineTo(X(c1), Y(r1));
      }
      ctx.stroke();
    };
    segs(t.cliffs, MAP.cliff, Math.max(2, s / 14));
    if (d.simple) {  // (the walls as thick stone round the room, from above)
      const w = Math.max(4, Math.min(16, s / 7));
      segs(t.walls, MAP.ink, w + 3);
      segs(t.walls, material(ctx, this, looks.wall, LOOK_DEFAULTS.wall), w);
      ctx.globalAlpha = 0.5;
      segs(t.walls, MAP.wall, Math.max(1, w / 5));
      ctx.globalAlpha = 1;
    } else segs(t.walls, MAP.wall, Math.max(2, s / 18));
    // the letters, where there's room for them (simple mode keeps them to itself)
    if (s >= 26 && !d.simple) {
      ctx.fillStyle = MAP.letter;
      ctx.font = `${Math.min(13, Math.round(s / 5))}px ui-monospace, Menlo, Consolas, monospace`;
      ctx.textAlign = "left";
      ctx.textBaseline = "top";
      for (let r = 0; r < t.rows; r++) {
        for (let c = 0; c < t.cols; c++) {
          const ch = letterAt(cells, c, r);
          if (isCell(ch)) ctx.fillText(ch, X(c) + 3, Y(r) + 2);
        }
      }
    }
    // problems at cells, the cell marked, the hover and the tools' previews
    const ring = (c, r, colour, w, inset = 2) => {
      ctx.strokeStyle = colour;
      ctx.lineWidth = w;
      ctx.strokeRect(X(c) + inset, Y(r) + inset, s - 2 * inset, s - 2 * inset);
    };
    for (const [key, level] of (d.problems && d.problems.cells) || []) {
      const [c, r] = key.split(",").map(Number);
      ring(c, r, level === "error" ? MAP.error : MAP.warn, 2.5);
    }
    if (d.marked && d.marked.cell) ring(d.marked.cell[0], d.marked.cell[1], MAP.mark, 3, 0);
    const g2 = this.drag;
    if (g2 && g2.type === "rect") {
      const c0 = Math.min(g2.a[0], g2.b[0]), r0 = Math.min(g2.a[1], g2.b[1]);
      const c1 = Math.max(g2.a[0], g2.b[0]), r1 = Math.max(g2.a[1], g2.b[1]);
      const v = (d.room.legend || {})[d.brush];
      ctx.fillStyle = d.brush === "." ? MAP.solid : v === undefined ? MAP.unknown : brushColour(v, t.lo, t.hi);
      ctx.globalAlpha = 0.75;
      ctx.fillRect(X(c0), Y(r0), (c1 - c0 + 1) * s, (r1 - r0 + 1) * s);
      ctx.globalAlpha = 1;
      ctx.strokeStyle = MAP.hover;
      ctx.lineWidth = 1.5;
      ctx.setLineDash([5, 4]);
      ctx.strokeRect(X(c0), Y(r0), (c1 - c0 + 1) * s, (r1 - r0 + 1) * s);
      ctx.setLineDash([]);
    }
    const h = this.hover;
    if (d.simple) this.drawSimpleGrid(ctx, t, X, Y, s, ring);
    else if (h && h.cell && !this.drag && !(d.tool === "select" && !d.placing && h.hit)) {
      ring(h.cell[0], h.cell[1], MAP.hover, 1.5, 1);
    }
  }

  drawBox(ctx) {
    const d = this.d;
    const [x0, z0, x1, z1] = this.drag && this.drag.type === "edge" && this.drag.to ?
      [Math.min(this.drag.to[0], this.drag.to[2]), Math.min(this.drag.to[1], this.drag.to[3]),
       Math.max(this.drag.to[0], this.drag.to[2]), Math.max(this.drag.to[1], this.drag.to[3])] : this.bounds();
    const [ax, ay] = this.toScreen(x0, z0), [bx, by] = this.toScreen(x1, z1);
    const col = (v, dflt) => (Array.isArray(v) && v.length === 3 ? `rgb(${v.join(", ")})` : dflt);
    ctx.fillStyle = col(d.room.floor_color, "rgb(110, 110, 100)");
    ctx.fillRect(ax, ay, bx - ax, by - ay);
    // a faint grid every 100 units, to judge sizes by
    const step = 100 * this.scale;
    if (step >= 12) {
      ctx.strokeStyle = "rgba(0, 0, 0, 0.18)";
      ctx.lineWidth = 1;
      ctx.beginPath();
      for (let x = Math.ceil(x0 / 100) * 100; x < x1; x += 100) {
        const sx = Math.round(this.toScreen(x, 0)[0]) + 0.5;
        ctx.moveTo(sx, ay);
        ctx.lineTo(sx, by);
      }
      for (let z = Math.ceil(z0 / 100) * 100; z < z1; z += 100) {
        const sy = Math.round(this.toScreen(0, z)[1]) + 0.5;
        ctx.moveTo(ax, sy);
        ctx.lineTo(bx, sy);
      }
      ctx.stroke();
    }
    ctx.strokeStyle = col(d.room.wall_color, MAP.wall);
    ctx.lineWidth = 6;
    ctx.strokeRect(ax - 3, ay - 3, bx - ax + 6, by - ay + 6);
    ctx.strokeStyle = MAP.ink;
    ctx.lineWidth = 1;
    ctx.strokeRect(ax - 6, ay - 6, bx - ax + 12, by - ay + 12);
    // the edges' handles (the one under the pointer lit)
    const h = this.hover;
    const lit = (this.drag && this.drag.type === "edge" && this.drag.edge) || (h && h.edge);
    for (const [e, x, y, horiz] of [["w", ax, (ay + by) / 2, false], ["e", bx, (ay + by) / 2, false],
                                    ["n", (ax + bx) / 2, ay, true], ["s", (ax + bx) / 2, by, true]]) {
      ctx.fillStyle = e === lit ? MAP.select : MAP.label;
      ctx.strokeStyle = MAP.ink;
      ctx.lineWidth = 1.5;
      const w = horiz ? 30 : 8, hh = horiz ? 8 : 30;
      ctx.beginPath();
      ctx.roundRect(x - w / 2, y - hh / 2, w, hh, 3);
      ctx.fill();
      ctx.stroke();
    }
    // its size in words while it's dragged
    if (this.drag && this.drag.type === "edge" && this.drag.to && this.drag.why) {
      ctx.strokeStyle = MAP.error;
      ctx.lineWidth = 2;
      ctx.strokeRect(ax - 8, ay - 8, bx - ax + 16, by - ay + 16);
      this.label(ctx, this.drag.why, (ax + bx) / 2, by + 22, MAP.error, by - 22);
    } else if (this.drag && this.drag.type === "edge" && this.drag.to) {
      this.label(ctx, d.simple ? `about ${Math.round((x1 - x0) / 100)} by ${Math.round((z1 - z0) / 100)} squares` :
        `${Math.round(x1 - x0)} wide by ${Math.round(z1 - z0)} deep`, (ax + bx) / 2, by + 22, null, by - 22);
    }
  }

  drawExits(ctx) {
    const exits = Array.isArray(this.d.room.exits) ? this.d.room.exits : [];
    ctx.setLineDash([6, 4]);
    exits.forEach((e) => {
      if (!e || !Array.isArray(e.box) || e.box.length !== 4) return;
      const [ax, ay] = this.toScreen(Math.min(e.box[0], e.box[2]), Math.min(e.box[1], e.box[3]));
      const [bx, by] = this.toScreen(Math.max(e.box[0], e.box[2]), Math.max(e.box[1], e.box[3]));
      ctx.fillStyle = "rgba(242, 193, 78, 0.22)";
      ctx.fillRect(ax, ay, bx - ax, by - ay);
      ctx.strokeStyle = MAP.exit;
      ctx.lineWidth = 2;
      ctx.strokeRect(ax, ay, bx - ax, by - ay);
    });
    ctx.setLineDash([]);
  }

  drawWays(ctx) {
    for (const w of this.d.ways || []) {
      if (!Array.isArray(w.pos)) continue;
      const [sx, sy] = this.toScreen(w.pos[0], w.pos[2]);
      const yaw = ((w.yaw || 0) * Math.PI) / 180;
      const wide = (w.wide || WAY_WIDE[w.kind] || 80) * this.scale;
      const fx = Math.sin(yaw), fy = Math.cos(yaw);  // (the way it faces, on the screen)
      const thick = Math.max(6, 24 * this.scale);
      ctx.save();
      ctx.translate(sx, sy);
      ctx.rotate(Math.atan2(fy, fx));
      ctx.fillStyle = MAP.way[w.kind] || "#ffffff";
      ctx.strokeStyle = MAP.ink;
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.roundRect(-thick / 2, -wide / 2, thick, wide, 2);
      ctx.fill();
      ctx.stroke();
      if (w.lock) {
        ctx.fillStyle = MAP.ink;
        ctx.beginPath();
        ctx.arc(0, 0, Math.max(2.5, thick / 5), 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();
      if (this.d.simple && WAY_ART[w.kind]) {
        this.drawPicture(ctx, WAY_ART[w.kind], sx, sy, Math.max(20, Math.min(44, wide * 0.62)));
      }
      const sel = this.d.selected === w.ptr;
      if (sel) this.selRing(ctx, sx, sy, Math.max(wide / 2, 10) + 4);
      this.hits.push({ ptr: w.ptr, type: "way", sx, sy, r: Math.max(10, wide / 2), x: w.pos[0], z: w.pos[2],
                       movable: false, words: `a way: ${w.kind}${w.lock ? ", locked" : ""}` });
    }
  }

  drawThings(ctx) {
    const d = this.d;
    const g = d.kind === "grid" ? gridOf(d.room) : null;
    const drag = this.drag && this.drag.type === "move" && this.drag.moved && this.drag.to ? this.drag : null;
    const probs = (d.problems && d.problems.ptrs) || new Map();
    const levelOf = (ptr) => {
      let worst = null;
      for (const [p, level] of probs) if (p === ptr || p.startsWith(ptr + "/")) worst = worst === "error" ? worst : level;
      return worst;
    };
    const order = { piece: 0, thing: 1, spawn: 2 };
    const top = (it) => order[it.type] + (drag && drag.hit.ptr === it.ptr ? 10 : 0);  // (the one dragged over the rest)
    const list = (d.things || []).slice().sort((a, b) => top(a) - top(b));
    for (const it of list) {
      let v = it.value || {};
      const held = drag && drag.hit.ptr === it.ptr;
      if (held && g && isHung(v)) v = hungAt(d.room, v, drag.to);  // (on the wall it would have there)
      const at = standsAt(d.room, v);
      if (!at) continue;
      let { x, z } = at;
      if (held && !(g && isHung(v))) {
        if (d.kind === "grid" && g) {
          const from = drag.cell || [0, 0];
          x += (drag.to[0] - from[0]) * g.cell;
          z += (drag.to[1] - from[1]) * g.cell;
        } else {
          x += drag.to[0];
          z += drag.to[1];
        }
      }
      const [sx, sy] = this.toScreen(x, z);
      const yaw = ((at.yaw || 0) * Math.PI) / 180;
      let r = 10;
      const gone = this.erased && this.erased.has(it.ptr);
      const refused = drag && drag.why && drag.hit.ptr === it.ptr ? drag.why : null;
      if (gone) ctx.globalAlpha = 0.3;
      if (refused) ctx.globalAlpha = 0.55;
      const landed = d.simple && this.landing.size ? this.landing.get(partKey(it)) : undefined;
      let landing = false;
      if (landed !== undefined) {  // (just put: from small to a little past its size, then settled)
        const k = Math.min(1, (performance.now() - landed) / LAND_MS);
        if (k >= 1) this.landing.delete(partKey(it));
        else {
          landing = true;
          this.scaled(ctx, sx, sy, 0.55 + 0.45 * springOut(k), Math.min(1, k * 3));
        }
      }
      if (d.simple) r = this.drawPart(ctx, it, v, sx, sy, yaw, at.yaw !== null);
      else if (it.type === "piece") r = this.drawPiece(ctx, v, sx, sy, yaw);
      else if (it.type === "spawn") r = this.drawSpawn(ctx, sx, sy, yaw);
      else r = this.drawToken(ctx, v, sx, sy, yaw, at.yaw !== null);
      if (landing) ctx.restore();
      if (gone || refused) ctx.globalAlpha = 1;
      if (refused) {  // (where it can't go: red, with why, as a part being put is)
        this.selRing(ctx, sx, sy, r + 4, MAP.error);
        this.label(ctx, refused, sx, sy + r + 22, MAP.error, sy - r - 22);
      }
      const level = levelOf(it.ptr);
      if (level) {
        ctx.strokeStyle = level === "error" ? MAP.error : MAP.warn;
        ctx.lineWidth = 2.5;
        ctx.setLineDash([4, 3]);
        ctx.beginPath();
        ctx.arc(sx, sy, r + 5, 0, Math.PI * 2);
        ctx.stroke();
        ctx.setLineDash([]);
      }
      if (!refused && (d.selected === it.ptr || (d.marked && d.marked.ptr === it.ptr))) {
        this.selRing(ctx, sx, sy, r + 4, d.selected === it.ptr ? MAP.select : MAP.mark);
      }
      const words = d.simple && d.wordsOf ? d.wordsOf(v, it.type) : it.type === "piece" ?
        `a ${String(v.piece || "piece").replace(/_/g, " ")}` :
        it.type === "spawn" ? `a spawn${v.name ? " " + v.name : ""} (where Link comes in)` : thingWords(v);
      this.hits.push({ ptr: it.ptr, type: it.type, sx, sy, r: Math.max(9, r), x, z, movable: true, words });
    }
    // the parts just taken away, shrinking and fading where they were
    const t = performance.now();
    this.going = this.going.filter((o) => t - o.t < GO_MS);
    for (const o of this.going) {
      const v = o.it.value || {}, at = standsAt(d.room, v);
      if (!at) continue;
      const [sx, sy] = this.toScreen(at.x, at.z);
      const k = (t - o.t) / GO_MS;
      this.scaled(ctx, sx, sy, 1 - 0.4 * k * k, 0.85 * (1 - k));
      this.drawPart(ctx, o.it, v, sx, sy, ((at.yaw || 0) * Math.PI) / 180, at.yaw !== null);
      ctx.restore();
    }
    for (const [k, at] of this.landing) if (t - at >= LAND_MS) this.landing.delete(k);
    if (this.going.length || this.landing.size) this.redraw();
    // the thing being placed, under the pointer
    const h = this.hover;
    if (d.placing && h && d.simple) this.drawGhost(ctx, g, h);
    else if (d.placing && h) {
      let x = h.x, z = h.z;
      if (g) {
        if (!h.cell) return;
        [x, z] = [g.at[0] + (h.cell[0] + 0.5) * g.cell, g.at[1] + (h.cell[1] + 0.5) * g.cell];
      }
      const [sx, sy] = this.toScreen(x, z);
      ctx.globalAlpha = 0.7;
      if (d.placing.type === "piece") this.drawPiece(ctx, { piece: d.placing.kind }, sx, sy, 0);
      else if (d.placing.type === "spawn") this.drawSpawn(ctx, sx, sy, Math.PI);
      else this.drawToken(ctx, { kind: d.placing.kind }, sx, sy, 0);
      ctx.globalAlpha = 1;
    }
  }

  // What's chosen: a ring, and in simple mode four gold marks closing on it, as on a target
  selRing(ctx, sx, sy, r, colour = MAP.select) {
    if (this.d.simple && colour === MAP.select) {
      const k = Math.max(9, Math.min(15, r * 0.42));
      ctx.fillStyle = colour;
      ctx.strokeStyle = MAP.ink;
      ctx.lineWidth = 2;
      ctx.lineJoin = "round";
      for (let i = 0; i < 4; i++) {
        const a = Math.PI / 4 + (i * Math.PI) / 2, x = Math.cos(a), y = Math.sin(a);
        const px = (d, o) => [sx + x * (r + d) - y * o, sy + y * (r + d) + x * o];
        ctx.beginPath();
        ctx.moveTo(...px(1, 0));
        ctx.lineTo(...px(1 + k, -k * 0.72));
        ctx.lineTo(...px(1 + k * 0.72, 0));
        ctx.lineTo(...px(1 + k, k * 0.72));
        ctx.closePath();
        ctx.stroke();
        ctx.fill();
      }
      return;
    }
    ctx.strokeStyle = MAP.ink;
    ctx.lineWidth = 5;
    ctx.beginPath();
    ctx.arc(sx, sy, r, 0, Math.PI * 2);
    ctx.stroke();
    ctx.strokeStyle = colour;
    ctx.lineWidth = 2.5;
    ctx.stroke();
  }

  // A piece's footprint from above, turned by its yaw; answers its size on the screen
  drawPiece(ctx, v, sx, sy, yaw) {
    const k = this.scale;
    const n = (key) => (typeof v[key] === "number" ? v[key] : PIECE_DEFAULTS[key]);
    ctx.save();
    ctx.translate(sx, sy);
    ctx.rotate(-yaw);
    ctx.fillStyle = MAP.piece;
    ctx.strokeStyle = MAP.pieceEdge;
    ctx.lineWidth = 1.5;
    let r = 10;
    const kind = v.piece;
    const poly = (sides, rad, skip) => {
      ctx.beginPath();
      for (let i = 0; i <= sides; i++) {
        const a = (i / sides) * Math.PI * 2;
        if (skip && i > sides * 0.62) break;
        ctx[i ? "lineTo" : "moveTo"](Math.cos(a) * rad, Math.sin(a) * rad);
      }
      if (!skip) ctx.closePath();
      ctx.fill();
      ctx.stroke();
    };
    if (kind === "column" || kind === "broken_column") {
      const rad = Math.max(5, n("radius") * k);
      poly(Math.max(4, Math.min(12, Math.round(n("sides")))), rad, false);
      if (kind === "broken_column") {
        ctx.strokeStyle = MAP.pieceEdge;
        ctx.beginPath();
        ctx.moveTo(-rad * 0.5, -rad * 0.2);
        ctx.lineTo(0, rad * 0.15);
        ctx.lineTo(rad * 0.45, -rad * 0.25);
        ctx.stroke();
      }
      r = rad;
    } else if (PIECE_ROUND[kind]) {
      const [size, sides] = PIECE_ROUND[kind], own = typeof v.radius === "number" ? v.radius : size;
      if (kind === "tree") {  // (its leaves over its trunk)
        ctx.globalAlpha = 0.45;
        poly(14, (typeof v.leaves === "number" ? v.leaves : 110) * k, false);
        ctx.globalAlpha = 1;
      }
      r = Math.max(5, own * k);
      poly(sides, r, false);
      if (kind === "fountain" || kind === "well" || kind === "mushroom") poly(sides, r * 0.55, false);
    } else if (kind === "spire") {
      const rad = Math.max(6, (typeof v.radius === "number" ? v.radius : 30) * k);
      ctx.beginPath();
      for (let i = 0; i <= 10; i++) {
        const a = (i / 10) * Math.PI * 2, q = i % 2 ? rad * 0.5 : rad;
        ctx[i ? "lineTo" : "moveTo"](Math.cos(a) * q, Math.sin(a) * q);
      }
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      r = rad;
    } else if (kind === "hut") {
      const rad = Math.max(8, (typeof v.radius === "number" ? v.radius : 80) * k);
      poly(16, rad, false);
      ctx.fillStyle = MAP.pieceEdge;
      ctx.fillRect(-rad * 0.18, rad * 0.75, rad * 0.36, rad * 0.25);  // (its door, toward its yaw)
      r = rad;
    } else {
      let w = 80, dpt = 80;
      if (kind === "block") [w, dpt] = [n("wide"), n("deep")];
      else if (kind === "statue") w = 88 * (typeof v.height === "number" ? v.height : 220) / 220, dpt = w * 0.9;
      else if (PIECE_SQUARE[kind]) {
        [w, dpt] = PIECE_SQUARE[kind].map(([key, d]) => (key && typeof v[key] === "number" ? v[key] : d));
      } else if (kind === "wall") [w, dpt] = [n("length"), n("thick")];
      else if (kind === "stairs") [w, dpt] = [typeof v.wide === "number" ? v.wide : 80, n("steps") * n("run")];
      else if (kind === "arch") {
        const span = n("span"), th = n("thick"), dp = typeof v.deep === "number" ? v.deep : 40;
        for (const sgn of [-1, 1]) {
          ctx.beginPath();
          ctx.rect((sgn * (span / 2 + th / 2) - th / 2) * k, (-dp / 2) * k, th * k, dp * k);
          ctx.fill();
          ctx.stroke();
        }
        ctx.setLineDash([3, 3]);
        ctx.beginPath();
        ctx.moveTo((-span / 2) * k, 0);
        ctx.lineTo((span / 2) * k, 0);
        ctx.stroke();
        ctx.setLineDash([]);
        ctx.restore();
        return Math.max(8, ((span / 2 + th) * k));
      }
      const W = Math.max(6, w * k), D = Math.max(5, dpt * k);
      ctx.beginPath();
      ctx.rect(-W / 2, -D / 2, W, D);
      ctx.fill();
      ctx.stroke();
      if (kind === "stairs") {
        const steps = Math.max(1, Math.round(n("steps")));
        ctx.beginPath();
        for (let i = 1; i < steps; i++) {
          const y = -D / 2 + (D * i) / steps;
          ctx.moveTo(-W / 2, y);
          ctx.lineTo(W / 2, y);
        }
        ctx.stroke();
      }
      r = Math.max(W, D) / 2;
    }
    ctx.restore();
    return r;
  }

  drawSpawn(ctx, sx, sy, yaw) {
    const r = 11;
    const fx = Math.sin(yaw), fy = Math.cos(yaw);
    ctx.fillStyle = MAP.spawn;
    ctx.strokeStyle = MAP.ink;
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.moveTo(sx + fx * r, sy + fy * r);
    ctx.lineTo(sx - fx * r * 0.7 + fy * r * 0.75, sy - fy * r * 0.7 - fx * r * 0.75);
    ctx.lineTo(sx - fx * r * 0.25, sy - fy * r * 0.25);
    ctx.lineTo(sx - fx * r * 0.7 - fy * r * 0.75, sy - fy * r * 0.7 + fx * r * 0.75);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
    return r;
  }

  drawToken(ctx, v, sx, sy, yaw, faces = typeof v.yaw === "number") {
    const kind = typeof v.kind === "string" ? v.kind : "thing";
    const r = 9;
    ctx.fillStyle = thingColour(kind);
    ctx.strokeStyle = MAP.ink;
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.arc(sx, sy, r, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    if (faces) {  // (a nub toward the way it faces)
      ctx.fillStyle = MAP.ink;
      ctx.beginPath();
      ctx.arc(sx + Math.sin(yaw) * (r - 2.5), sy + Math.cos(yaw) * (r - 2.5), 2.2, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.fillStyle = MAP.ink;
    ctx.font = "600 9px " + canvasFont();
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(SHORT[kind] || kind.slice(0, 2), sx, sy + 0.5);
    return r;
  }

  // ---------------------------------------------------------------------------------------------------------------
  // Simple mode (EASY.md): a press on a part takes it (the eraser takes it away), a press on the floor does what's
  // chosen (a part put where it fits, a ground tool's stroke), a room's edge from just outside it is dragged to size
  // it, and with nothing chosen the floor's drag pans

  downSimple(at) {
    const d = this.d;
    const { sx, sy, x, z } = at;
    const hit = this.hitAt(sx, sy);
    const tool = d.ground ? d.ground.tool : null;
    const cell = this.cellAt(x, z);
    if (tool === "eraser") {
      this.erased = new Set();
      this.stroke = cell ? d.ground.start(cell) : null;
      this.drag = { type: "stroke", ...at, last: null };
      this.strokeTo(sx, sy, x, z);
      return;
    }
    if (hit && hit.movable) {
      this.calls.onSelect(hit.ptr);
      this.drag = { type: "move", hit, ...at, cell: this.rawCell(hit.x, hit.z), to: null };
      return;
    }
    const edge = !hit && (d.kind === "box" ? this.edgeAt(sx, sy) : d.edges ? this.gridEdgeAt(sx, sy) : null);
    if (edge) {
      this.drag = d.kind === "box" ? { type: "edge", edge, ...at, box: this.bounds() } :
        { type: "gridEdge", edge, ...at, delta: 0 };
      return;
    }
    if (hit) {  // (a way: chosen, never dragged)
      this.calls.onSelect(hit.ptr);
      this.drag = { type: "none", ...at };
      return;
    }
    if (d.placing) {
      this.drag = { type: "place", ...at };
      return;
    }
    if (tool && cell) {
      this.stroke = d.ground.start(cell);
      this.drag = { type: "stroke", ...at, last: null };
      this.strokeTo(sx, sy, x, z);
      return;
    }
    this.calls.onSelect(null);
    this.drag = { type: "pan", ...at, cx: this.cx, cz: this.cz, empty: true };
  }

  // A stroke's cells from where it was to the pointer (the eraser's: the parts it passes over taken instead)
  strokeTo(sx, sy, x, z) {
    const g = this.drag, d = this.d;
    const eraser = d.ground && d.ground.tool === "eraser";
    const take = (hx, hy) => {
      const hit = eraser ? this.hitAt(hx, hy) : null;
      if (hit && hit.movable) this.erased.add(hit.ptr);
      return !!(hit && hit.movable);
    };
    const cell = this.cellAt(x, z);
    if (!cell) {
      take(sx, sy);
      return;
    }
    const gr = gridOf(d.room);
    const from = g.last || cell;
    for (const [c, r] of lineCells(from[0], from[1], cell[0], cell[1])) {
      const last = c === cell[0] && r === cell[1];
      const [hx, hy] = last ? [sx, sy] : this.toScreen(gr.at[0] + (c + 0.5) * gr.cell, gr.at[1] + (r + 0.5) * gr.cell);
      if (take(hx, hy)) continue;
      if (this.stroke) this.stroke.add(c, r);
    }
    g.last = cell;
    if (this.stroke) this.draft = this.stroke.cells;
  }

  // A grid room's edge, from just outside it (or a hair inside)
  gridEdgeAt(sx, sy) {
    if (!this.d || this.d.kind !== "grid" || this.far) return null;
    const [x0, z0, x1, z1] = this.bounds();
    const [ax, ay] = this.toScreen(x0, z0), [bx, by] = this.toScreen(x1, z1);
    const out = 18, inside = 3;
    if (sy > ay && sy < by) {
      if (sx > ax - out && sx < ax + inside) return "w";
      if (sx > bx - inside && sx < bx + out) return "e";
    }
    if (sx > ax && sx < bx) {
      if (sy > ay - out && sy < ay + inside) return "n";
      if (sy > by - inside && sy < by + out) return "s";
    }
    return null;
  }

  // How many rows or columns an edge dragged to a point adds (or, below 0, takes away)
  // The room's bounds with a side moved out (or in) by some cells
  grownBy(edge, delta) {
    const [x0, z0, x1, z1] = this.bounds();
    const n = delta * gridOf(this.d.room).cell;
    return edge === "w" ? [x0 - n, z0, x1, z1] : edge === "e" ? [x0, z0, x1 + n, z1] :
      edge === "n" ? [x0, z0 - n, x1, z1] : [x0, z0, x1, z1 + n];
  }

  gridEdgeDelta(edge, x, z) {
    const [x0, z0, x1, z1] = this.bounds();
    const gr = gridOf(this.d.room);
    const n = edge === "e" ? x - x1 : edge === "w" ? x0 - x : edge === "s" ? z - z1 : z0 - z;
    const size = edge === "e" || edge === "w" ? gr.cols : gr.rows;
    return Math.max(1 - size, Math.min(GRID_MAX - size, Math.round(n / gr.cell)));
  }

  fits(at) {
    const p = this.d && this.d.placing;
    if (!p || !p.fits) return null;
    try {
      return p.fits(at) || null;
    } catch (e) {
      console.error("a part's fits failed:", e);
      return null;
    }
  }

  simpleCursor() {
    const d = this.d, h = this.hover, g = this.drag;
    const tool = d.ground ? d.ground.tool : null;
    if (g && g.type === "move") return g.why ? "not-allowed" : "grabbing";
    if (g && (g.type === "edge" || g.type === "gridEdge")) return g.edge === "w" || g.edge === "e" ? "ew-resize" : "ns-resize";
    if (g && g.type === "stroke") return "crosshair";
    if (tool === "eraser") return h && h.hit && h.hit.movable ? "pointer" : "crosshair";
    if (h && h.hit) return h.hit.movable ? "grab" : "pointer";
    if (h && h.edge) return h.edge === "w" || h.edge === "e" ? "ew-resize" : "ns-resize";
    if (d.placing) return this.fitNow && this.fitNow.why ? "not-allowed" : "copy";
    if (tool) return "crosshair";
    return "default";
  }

  // The grid in simple mode: the hovered cell (the floor to be painted shown on it) and its height in steps, and the
  // edges' handles
  drawSimpleGrid(ctx, t, X, Y, s, ring) {
    const d = this.d, h = this.hover, g = this.drag;
    if (d.edges) this.drawGridEdges(ctx, t, X, Y, s);
    if (!h || !h.cell || (g && g.type !== "stroke") || (h.hit && h.hit.movable)) return;
    const [c, r] = h.cell;
    const tool = d.ground ? d.ground.tool : null;
    if (tool === "floor" && !g && typeof d.ground.height === "number") {
      ctx.globalAlpha = 0.8;
      ctx.fillStyle = rampColour(d.ground.height, t.lo, t.hi);
      ctx.fillRect(X(c) + 2, Y(r) + 2, s - 4, s - 4);
      ctx.globalAlpha = 1;
    }
    if (d.placing) return;
    ring(c, r, tool === "eraser" ? MAP.error : MAP.hover, 2, 1);
    const ht = heightIn(t.cells, t.legend, c, r);
    if (ht === null || s < 16 || g) return;
    const n = Math.round((ht / 40) * 2) / 2;
    const text = (n < 0 ? "−" : "") + (Math.floor(Math.abs(n)) || (Math.abs(n) % 1 ? "" : "0")) + (Math.abs(n) % 1 ? "½" : "");
    ctx.font = `600 ${Math.max(10, Math.min(14, Math.round(s / 5)))}px ${canvasFont()}`;
    const w = Math.max(16, ctx.measureText(text).width + 8), hh = Math.max(14, Math.min(20, s / 4));
    const x = X(c) + 4, y = Y(r) + 4;
    ctx.fillStyle = MAP.labelPlate;
    ctx.beginPath();
    ctx.roundRect(x, y, w, hh, 4);
    ctx.fill();
    ctx.fillStyle = MAP.label;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(text, x + w / 2, y + hh / 2 + 0.5);
  }

  drawGridEdges(ctx, t, X, Y, s) {
    const g = this.drag && this.drag.type === "gridEdge" ? this.drag : null;
    const h = this.hover;
    const lit = (g && g.edge) || (h && !this.drag && h.edge);
    let [ax, ay, bx, by] = [X(0), Y(0), X(t.cols), Y(t.rows)];
    if (g && g.delta) {
      if (g.edge === "w") ax -= g.delta * s;
      if (g.edge === "e") bx += g.delta * s;
      if (g.edge === "n") ay -= g.delta * s;
      if (g.edge === "s") by += g.delta * s;
      ctx.strokeStyle = g.why ? MAP.error : MAP.select;
      ctx.lineWidth = 2;
      ctx.setLineDash([6, 4]);
      ctx.strokeRect(ax, ay, bx - ax, by - ay);
      ctx.setLineDash([]);
      const cols = t.cols + (g.edge === "e" || g.edge === "w" ? g.delta : 0);
      const rows = t.rows + (g.edge === "n" || g.edge === "s" ? g.delta : 0);
      if (g.why) this.label(ctx, g.why, (ax + bx) / 2, by + 30, MAP.error, by - 30);
      else this.label(ctx, `${cols} by ${rows} squares`, (ax + bx) / 2, by + 30, null, by - 30);
    }
    for (const [e, x, y, horiz] of [["w", ax - 10, (ay + by) / 2, false], ["e", bx + 10, (ay + by) / 2, false],
                                    ["n", (ax + bx) / 2, ay - 10, true], ["s", (ax + bx) / 2, by + 10, true]]) {
      ctx.fillStyle = e === lit ? MAP.select : MAP.label;
      ctx.strokeStyle = MAP.ink;
      ctx.lineWidth = 1.5;
      const w = horiz ? 36 : 10, hh = horiz ? 10 : 36;
      ctx.beginPath();
      ctx.roundRect(x - w / 2, y - hh / 2, w, hh, 4);
      ctx.fill();
      ctx.stroke();
      ctx.strokeStyle = MAP.ink;  // (its grip)
      ctx.lineWidth = 1;
      ctx.beginPath();
      for (const k of [-4, 0, 4]) {
        if (horiz) {
          ctx.moveTo(x + k, y - 2.5);
          ctx.lineTo(x + k, y + 2.5);
        } else {
          ctx.moveTo(x - 2.5, y + k);
          ctx.lineTo(x + 2.5, y + k);
        }
      }
      ctx.stroke();
    }
  }

  // The part being put, under the pointer where it would go: red, with why, where it can't
  drawGhost(ctx, g, h) {
    if (h.hit && h.hit.movable) return;  // (a press there takes that part)
    let x = h.x, z = h.z;
    const own = this.d.placing.spot && this.d.placing.spot(h);  // (a part with a spot of its own: on a wall)
    if (own) [x, z] = own;
    else if (g && h.cell) [x, z] = [g.at[0] + (h.cell[0] + 0.5) * g.cell, g.at[1] + (h.cell[1] + 0.5) * g.cell];
    else if (!g) [x, z] = [snap(x), snap(z)];
    const [sx, sy] = this.toScreen(x, z);
    const why = this.fitNow && this.fitNow.why;
    const size = this.pictureSize();
    this.drawPicture(ctx, this.d.placing.art, sx, sy, size, null, why ? 0.55 : 0.8, why ? MAP.error : MAP.select);
    if (why) this.label(ctx, why, sx, sy + size / 2 + 20, MAP.error, sy - size / 2 - 20);
  }

  pictureSize() {
    const d = this.d;
    const unit = d.kind === "grid" ? gridOf(d.room).cell * 0.62 : 62;
    return Math.max(22, Math.min(60, unit * this.scale));
  }

  // What a gate or a platform covers of the floor, about (sx, sy) where its picture is
  drawFoot(ctx, v, sx, sy) {
    const corners = (isGate(v) || isPlatform(v)) && footprint(this.d.room, v);
    if (!corners) return;
    const at = standsAt(this.d.room, v), [bx, by] = this.toScreen(at.x, at.z);
    ctx.beginPath();
    for (const [x, z] of corners) {
      const [px, py] = this.toScreen(x, z);
      ctx.lineTo(px + sx - bx, py + sy - by);
    }
    ctx.closePath();
    ctx.fillStyle = MAP.foot;
    ctx.strokeStyle = MAP.ink;
    ctx.lineWidth = 1.5;
    ctx.fill();
    ctx.stroke();
  }

  // A part as its picture (a piece on its footprint, a gate and a platform on theirs), the way it faces shown where it
  // says one; answers its size on the screen
  drawPart(ctx, it, v, sx, sy, yaw, faces) {
    const name = this.d.artOf ? this.d.artOf(v, it.type) : null;
    if (it.type === "spawn") return this.drawSpawn(ctx, sx, sy, yaw);
    if (it.type === "piece") {
      const r = this.drawPiece(ctx, v, sx, sy, yaw);
      const size = Math.max(18, Math.min(this.pictureSize() * 0.8, r * 1.3));
      return Math.max(r, this.drawPicture(ctx, name, sx, sy, size));
    }
    this.drawFoot(ctx, v, sx, sy);
    return this.drawPicture(ctx, name, sx, sy, this.pictureSize(), faces ? yaw : null);
  }

  // Drawing about (sx, sy) at a scale and an opacity, until ctx.restore()
  scaled(ctx, sx, sy, k, alpha) {
    ctx.save();
    ctx.globalAlpha *= alpha;
    ctx.translate(sx, sy);
    ctx.scale(k, k);
    ctx.translate(-sx, -sy);
  }

  // A picture on a light plate (so it reads on any floor), and the way it faces as a notch on its rim
  drawPicture(ctx, name, sx, sy, size, yaw = null, alpha = 1, rim = null) {
    const r = size / 2 + 3;
    ctx.save();
    ctx.globalAlpha *= alpha;
    ctx.fillStyle = MAP.plate;
    ctx.strokeStyle = rim || MAP.ink;
    ctx.lineWidth = rim ? 2.5 : 1.5;
    ctx.beginPath();
    ctx.arc(sx, sy, r, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    if (yaw !== null) {
      const fx = Math.sin(yaw), fy = Math.cos(yaw);
      ctx.fillStyle = MAP.label;
      ctx.strokeStyle = MAP.ink;
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo(sx + fx * (r + 7), sy + fy * (r + 7));
      ctx.lineTo(sx + fx * (r - 1) - fy * 6, sy + fy * (r - 1) + fx * 6);
      ctx.lineTo(sx + fx * (r - 1) + fy * 6, sy + fy * (r - 1) - fx * 6);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    }
    const img = picture(name, this.onPicture);
    if (img) ctx.drawImage(img, sx - size / 2, sy - size / 2, size, size);
    else {
      ctx.fillStyle = MAP.ink;
      ctx.font = `600 ${Math.round(size * 0.42)}px ${canvasFont()}`;
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(String(name || "?").replace(/^.*:/, "").slice(0, 1).toUpperCase(), sx, sy + 0.5);
    }
    ctx.restore();
    return r;
  }

  glyph(ctx, text, x, y, s) {
    ctx.fillStyle = MAP.label;
    ctx.font = `600 ${Math.max(9, Math.min(16, s / 3))}px ${canvasFont()}`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(text, x, y);
  }

  // Words on a dark plate, kept on the plan above its foot (`above`: where they go instead when there's no room below)
  label(ctx, text, x, y, colour = null, above = null) {
    ctx.font = "12px " + canvasFont();
    const w = ctx.measureText(text).width + 12;
    const foot = this.footTop;
    if (above !== null && y + 14 > foot) y = above;
    x = Math.max(w / 2 + 6, Math.min(this.w - w / 2 - 6, x));
    y = Math.max(14, Math.min(foot - 14, y));
    ctx.fillStyle = MAP.labelPlate;
    ctx.beginPath();
    ctx.roundRect(x - w / 2, y - 10, w, 20, 6);
    ctx.fill();
    if (colour) {
      ctx.strokeStyle = colour;
      ctx.lineWidth = 1.5;
      ctx.stroke();
    }
    ctx.fillStyle = colour || MAP.label;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(text, x, y);
  }
}
