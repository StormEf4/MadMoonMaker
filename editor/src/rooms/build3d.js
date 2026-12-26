// Building in the big 3D view (simple mode, the plan and the 3D view swapped: rooms/easy.js). What the pointer does there
// is the plan's own gesture (plan.js's farOver and farDown): a part put, a tool's stroke, a part dragged or erased, found
// on the room's ground under the pointer, so both views do the same thing by the same rules. The Builder shows it in the
// view as it goes: the squares a tool changes at the heights they'll have, the part in hand standing where it would go,
// the part dragged moved with the pointer, and why, by the pointer, where it can't.
//
// Stage3D is the view as the plan is to the room's overlays (rooms/overlays.js): a part's bubble, the lines between what's
// connected, the hints. A point of the room is on its floor there.
import { store } from "../store.js";
import { clearOf, MAP, rampColour } from "./plan.js";
import { cellMiddle, gridOf, heightIn, letterAt } from "./model.js";
import { picture } from "./pictures.js";

const CLICK = 4;  // px: a press that moves less is a click (plan.js's)
const TONES = { raise: 0xffe6a8, lower: 0x5cd0c8, pit: 0xc44842, water: 0x4ea8f2, stairs: 0xffe6a8, slope: 0xffe6a8,
                wall: 0xe6dfc4, exit: 0xf2c14e, eraser: 0xff6b61, select: 0xffd75e, error: 0xff6b61 };
const GHOST = 128;  // px: a plate

const base = (room) => (room && typeof room.floor === "number" ? room.floor : 0);

// A square's four corners at the height its floor has (a wall's or a pit's: the room's own floor), the game's units
function corners(room, cells, legend, [c, r], flat = null) {
  const g = gridOf(room), y0 = base(room);
  return [[0, 0], [1, 0], [1, 1], [0, 1]].map(([u, v]) => {
    const h = flat !== null ? flat : heightIn(cells, legend, c, r, u, v);
    return [g.at[0] + (c + u) * g.cell, y0 + (h === null ? 0 : h), g.at[1] + (r + v) * g.cell];
  });
}

const number = (css) => {
  const [r, g, b] = css.match(/\d+/g).map(Number);
  return (r << 16) | (g << 8) | b;
};

// A part's picture on its plate, as the plan draws it, for the view: a canvas (`then` called once the picture's in it)
const plates = new Map();
export function plate(name, rim, then, alpha = 1) {
  const img = picture(name, then);
  const key = `${name}|${rim}|${alpha}|${!!img}`;
  if (!plates.has(key)) {
    const c = document.createElement("canvas"), ctx = c.getContext("2d");
    c.width = c.height = GHOST;
    ctx.globalAlpha = alpha;
    ctx.fillStyle = MAP.plate;
    ctx.strokeStyle = rim;
    ctx.lineWidth = 6;
    ctx.beginPath();
    ctx.arc(GHOST / 2, GHOST / 2, GHOST / 2 - 5, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    if (img) ctx.drawImage(img, 20, 20, GHOST - 40, GHOST - 40);
    plates.set(key, c);
  }
  return plates.get(key);
}

export class Builder {
  // view: Room3D's handle; plan: the room's Plan; say(words | null, x, y): why it can't go there, by the pointer
  constructor(view, plan, say) {
    this.view = view;
    this.plan = plan;
    this.say = say;
    this.grab = null;     // (a part dragged: {ptr, at: where it was taken hold of, from: [x, z] its place})
    this.start = null;    // (the press: {x, y, moved})
    this.waiting = null;  // (what was done last, shown till the room's drawn with it: built)
    this.at = null;       // (the pointer: [x, y] on the page)
    this.raf = 0;
    view.hand(this);
  }

  // The view drawn again (a new preview): what was waiting for it is in it now
  built() {
    this.waiting = null;
    if (!this.start) this.show();
  }

  dispose() {
    cancelAnimationFrame(this.raf);
    this.say(null);
    this.plan.leave();
    this.view.hand(null);
  }

  tool() {
    const d = this.plan.d;
    return d && d.ground ? d.ground.tool : null;
  }

  // What's under a point of the page: {ptr (a part's or a way's, unless a tool that paints is held), x, z, pos}, or null
  under(x, y) {
    const { plan, view } = this, d = plan.d, tool = this.tool();
    const pk = tool && tool !== "eraser" ? null : view.pickAt(x, y);
    const hit = pk && pk.ptr ? plan.hits.find((h) => h.ptr === pk.ptr) : null;
    if (hit) return { ptr: hit.ptr, movable: hit.movable, x: hit.x, z: hit.z, pos: pk.pos };
    const g = view.groundAt(x, y, view.room, base(d.room));
    if (!g) return null;
    if (!g.cell) return { ptr: null, x: g.at[0], z: g.at[2] };
    const gr = gridOf(d.room);  // (the point itself, kept off its square's edges: what hangs goes on the wall nearest)
    const [at, to] = [g.at[0], g.at[2]].map((v, k) => {
      const lo = gr.at[k] + g.cell[k] * gr.cell;
      return Math.max(lo + 1, Math.min(lo + gr.cell - 1, v));
    });
    return { ptr: null, x: at, z: to };
  }

  // A press: the hand's when something's held or it's on a part, else the camera's
  down(e) {
    const d = this.plan.d;
    if (!d || this.plan.space) return false;  // (Space held: a drag turns the view, as it moves the plan)
    const u = this.under(e.clientX, e.clientY), tool = this.tool();
    if (!u || (!tool && !d.placing && !u.movable)) return false;
    this.at = [e.clientX, e.clientY];
    this.start = { x: e.clientX, y: e.clientY, moved: false };
    this.waiting = null;
    this.grab = u.movable && tool !== "eraser" ? { ptr: u.ptr, at: u.pos, from: [u.x, u.z] } : null;
    this.plan.canvas.focus({ preventScroll: true });
    this.plan.farDown(u.x, u.z, u.ptr);
    this.show();
    return true;
  }

  move(e) {
    const s = this.start;
    this.at = [e.clientX, e.clientY];
    if (!s.moved && Math.hypot(e.clientX - s.x, e.clientY - s.y) > CLICK) s.moved = true;
    this.soon(() => {
      if (!this.start) return;
      if (this.grab) {  // (a part goes along the level it was taken hold of at, so it stays under the pointer)
        const { ptr, at, from } = this.grab, p = this.view.planeAt(...this.at, at[1]);
        if (p) this.plan.farOver(from[0] + p[0] - at[0], from[1] + p[2] - at[2], ptr, s.moved);
      } else {
        const u = this.under(...this.at);
        if (u) this.plan.farOver(u.x, u.z, u.ptr, s.moved);
      }
      this.show();
    });
  }

  up(e) {
    this.flush();
    const before = store.project, done = this.scene();
    this.start = this.grab = null;
    this.plan.up({ shiftKey: e.shiftKey, pointerId: -1 });
    this.waiting = store.project !== before ? done : null;  // (what it did stays drawn until the view has it)
    this.show();
  }

  cancel() {
    this.start = this.grab = null;
    this.plan.cancel();
    this.show();
  }

  // Escape: what's going on under the pointer dropped (answers whether anything was)
  drop() {
    const going = !!this.start || !!this.plan.drag;
    if (going) this.view.letGo();
    return going;
  }

  // The pointer passing over, nothing pressed (null: gone from the view)
  over(e) {
    if (!this.plan.d) return;
    this.at = e ? [e.clientX, e.clientY] : null;
    this.soon(() => {
      if (this.start) return;
      const u = this.at && this.under(...this.at);
      if (u) this.plan.farOver(u.x, u.z, u.ptr);
      else this.plan.leave();
      this.show();
    });
  }

  // (once a frame at most: a pointer moves more often than the view is drawn)
  soon(fn) {
    this.next = fn;
    if (!this.raf) this.raf = requestAnimationFrame(() => this.flush());
  }

  flush() {
    cancelAnimationFrame(this.raf);
    this.raf = 0;
    const fn = this.next;
    this.next = null;
    if (fn) fn();
  }

  // What the gesture going on shows in the view: {cells, ghost, moved, gone, why}
  scene() {
    const { plan } = this, d = plan.d, g = plan.drag, h = plan.hover, tool = this.tool();
    const out = { cells: [], ghost: null, moved: {}, gone: null, why: null };
    if (!d) return out;
    const grid = d.kind === "grid", room = d.room, legend = room.legend || {}, own = gridOf(room);
    if (g && g.type === "stroke") {
      out.gone = plan.erased && plan.erased.size ? new Set(plan.erased) : null;
      const s = plan.stroke;
      if (!s) return out;
      for (const cell of s.path) {
        const same = letterAt(s.cells, ...cell) === letterAt(s.base, ...cell) && s.legend === s.baseLegend;
        if (tool === "eraser" && same) continue;
        const height = heightIn(s.cells, s.legend, ...cell);
        out.cells.push({ corners: corners(room, s.cells, s.legend, cell), fill: 0.55,
                         colour: TONES[tool] || number(rampColour(height || 0, ...d.range)) });
      }
      out.why = s.problem;
      return out;
    }
    if (g && g.type === "move") {
      if (!g.moved || !g.to) return out;
      const from = g.cell || [0, 0];
      const by = grid ? [(g.to[0] - from[0]) * own.cell, 0, (g.to[1] - from[1]) * own.cell] : [g.to[0], 0, g.to[1]];
      if (grid) {
        const [a, b] = [heightIn(own.cells, legend, ...from), heightIn(own.cells, legend, ...g.to)];
        by[1] = a !== null && b !== null ? b - a : 0;
        out.cells.push({ corners: corners(room, own.cells, legend, g.to), fill: 0.3,
                         colour: g.why ? TONES.error : TONES.select });
      }
      out.moved[g.hit.ptr] = by;
      out.why = g.why || null;
      return out;
    }
    if (!h || (g && g.type !== "place") || (h.hit && h.hit.movable)) return out;
    if (d.placing) {
      const why = (plan.fitNow && plan.fitNow.why) || null, size = grid ? Math.min(90, own.cell * 0.8) : 70;
      const y = grid ? (h.cell && heightIn(own.cells, legend, ...h.cell)) || 0 : 0;
      if (h.cell) {
        out.cells.push({ corners: corners(room, own.cells, legend, h.cell), fill: 0.25,
                         colour: why ? TONES.error : TONES.select });
      }
      const [x, z] = (d.placing.spot && d.placing.spot(h)) || (h.cell ? cellMiddle(own, ...h.cell) : [h.x, h.z]);
      out.ghost = { image: plate(d.placing.art, why ? MAP.error : MAP.select, () => this.show(), why ? 0.6 : 0.92),
                    at: [x, base(room) + y, z], size };
      out.why = why;
      return out;
    }
    if (tool && h.cell) {
      const flat = tool === "floor" && typeof d.ground.height === "number" ? d.ground.height : null;
      out.cells.push({ corners: corners(room, own.cells, legend, h.cell, flat), fill: 0.25,
                       colour: TONES[tool] || number(rampColour(flat || 0, ...d.range)) });
    }
    return out;
  }

  show() {
    const now = this.scene(), was = this.waiting;
    if (was) {
      now.cells = was.cells.concat(now.cells);
      now.moved = { ...was.moved, ...now.moved };
      now.gone = was.gone || now.gone;
      now.ghost = now.ghost || was.ghost;
    }
    this.view.work(now.cells.length || now.ghost || now.gone || Object.keys(now.moved).length ? now : null);
    this.view.canvas.style.cursor = this.plan.canvas.style.cursor;
    this.say(this.at ? now.why : null, ...(this.at || []));
  }
}

// ---------------------------------------------------------------------------------------------------------------------

export class Stage3D {
  // view: Room3D's handle; box: the stage's element; plan: the room's Plan (its room); canvas: the one its layers draw on
  constructor(view, box, plan, canvas) {
    Object.assign(this, { view, box, plan, canvas });
    this.chrome = null;
    this.clear = null;
    this.layers = [];
    this.watchers = new Set();
    this.drawn = "";
    this.off = view.watch(() => this.follow());
  }

  dispose() {
    this.off();
    this.watchers.clear();
    this.layers = [];
  }

  get w() {
    return this.box.clientWidth;
  }
  get h() {
    return this.box.clientHeight;
  }
  get viewKey() {
    return this.view.viewKey;
  }
  get footTop() {
    return this.h - (this.chrome ? this.chrome.foot : 0);
  }

  // Pixels a unit, at the room's middle
  get scale() {
    const [x0, z0, x1, z1] = this.plan.bounds(), [x, z] = [(x0 + x1) / 2, (z0 + z1) / 2];
    const [a, b] = [this.toScreen(x - 50, z), this.toScreen(x + 50, z)];
    return Math.max(0.01, Math.hypot(b[0] - a[0], b[1] - a[1]) / 100);
  }

  // The room's floor at a point (a point past its edge, a door's on its wall: the nearest square's)
  floorAt(x, z) {
    const { room, kind } = this.plan.d, y = base(room);
    if (kind !== "grid") return y;
    const g = gridOf(room), clamp = (v, n) => Math.max(0, Math.min(n - 1, Math.floor(v)));
    return y + (heightIn(g.cells, room.legend || {}, clamp((x - g.at[0]) / g.cell, g.cols),
                         clamp((z - g.at[1]) / g.cell, g.rows)) || 0);
  }

  // (y: how high the point is, where that isn't on the floor: a platform's path; toWorld's the same)
  toScreen(x, z, y = this.floorAt(x, z)) {
    const at = this.view.screenOf([x, y, z]), r = this.box.getBoundingClientRect();
    return at ? [at[0] - r.left, at[1] - r.top] : [-9999, -9999];  // (behind the camera: off the stage)
  }

  toWorld(sx, sy, y = base(this.plan.d.room)) {
    const r = this.box.getBoundingClientRect();
    const p = this.view.planeAt(sx + r.left, sy + r.top, y);
    return p ? [p[0], p[2]] : [0, 0];
  }

  // The stage's own things a card keeps off (plan.js's keepOff and keepClear)
  keepOff({ foot, boxes }, clear) {
    this.chrome = { foot, boxes };
    this.clear = clear[0] > 0 ? clear : null;
  }
  clearOf(left, top, w, h) {
    return clearOf(this, left, top, w, h);
  }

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

  redraw() {
    this.drawn = "";
    this.view.render();
  }

  // A picture of the view: the layers follow it where the camera has moved, or a layer asked
  follow() {
    const key = this.viewKey;
    if (key === this.drawn) return;
    this.drawn = key;
    const dpr = window.devicePixelRatio || 1, c = this.canvas, ctx = c.getContext("2d");
    const [w, h] = [Math.round(this.w * dpr), Math.round(this.h * dpr)];
    if (c.width !== w || c.height !== h) [c.width, c.height] = [w, h];
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, this.w, this.h);
    for (const layer of this.layers) {
      ctx.save();
      try {
        layer.draw(ctx, this);
      } catch (e) {
        console.error(`the 3D view's layer ${layer.id} failed:`, e);
      }
      ctx.restore();
    }
    for (const fn of [...this.watchers]) fn(this);
  }
}
