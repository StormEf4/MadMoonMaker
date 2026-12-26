// The connect lane's parts in the palette (EASY.md, "Shared pieces": src/rooms/palette.js): the doors (Door, Bars, Boss
// door, Opening, Passage), put on a room's wall where another room touches it; the start point, where Link comes in;
// and a Rule ("When... then...") for what can't be drawn, Link standing on a spot.
import { join } from "../lib/pointer.js";
import { store } from "../store.js";
import { sfx } from "../ui/sfx.js";
import { toast } from "../ui/index.js";
import { paletteCategories, registerCategory, registerPart } from "../rooms/palette.js";
import { fitsStart, onFloor } from "../rooms/easy-parts.js";
import * as g from "../map/geometry.js";
import { arr, obj, roomIndex } from "./model.js";
import { freeSwitch } from "./connect.js";

const NO_WALL = "A door goes on a wall where another room touches this one.";
for (const [id, label, order] of [["puzzles", "Puzzles", 45], ["doors", "Doors", 55]]) {
  if (!paletteCategories().some((c) => c.id === id)) registerCategory({ id, label, art: "cat:" + id, order });
}

// The spot on this room's wall nearest the click where a door of `kind` fits, beside another room: {other, run, u}
export function wallSpot(ctx, kind) {
  const scene = obj(arr(obj(ctx.project).scenes)[ctx.si]);
  const plans = g.plansOf(scene);
  const me = plans[ctx.ri];
  if (!me || !Array.isArray(ctx.at)) return null;
  const [x, z] = ctx.at;
  const [wide] = g.gapOf(kind);
  const reach = ctx.reach || (me.boxed ? 120 : me.cell * 1.2);
  const ways = g.placeWays(plans, scene);
  let best = null;
  for (const o of plans) {
    if (!o || o.index === me.index || (Number.isInteger(ctx.to) && o.index !== ctx.to)) continue;
    for (const run of g.meeting(me, o).runs) {
      const [axis, plane, lo, hi] = run;
      const u = axis === 0 ? z : x;
      const d = Math.abs((axis === 0 ? x : z) - plane) + Math.max(0, lo - u, u - hi);
      if (d > reach) continue;
      const a = lo + wide / 2 + g.DOOR_MARGIN, b = hi - wide / 2 - g.DOOR_MARGIN;
      if (a > b + g.EPS) continue;
      const uu = Math.round(Math.max(a, Math.min(b, u)) / 10) * 10;
      const taken = ways.some((w) => w.ok && w.axis === axis && Math.abs(w.plane - plane) < 1 &&
        Math.abs(w.u - uu) < (w.wide + wide) / 2 + 2 * g.DOOR_MARGIN);
      if (taken) continue;
      if (!best || d < best.d) best = { d, other: o, me, run, u: uu };
    }
  }
  return best;
}

const DOORS = [
  ["door", "door", "Door", "door:door", "A wooden door. Put it on a wall where the next room touches this one.", 10],
  ["bars", "shutter", "Bars", "door:bars", "Bars that slide open: Connect a switch or the room beaten to them.", 20],
  ["boss-door", "boss", "Boss door", "door:boss", "The way to the boss: only the boss key opens it.", 30],
  ["opening", "opening", "Opening", "door:opening", "An open doorway, with no door.", 40],
  ["passage", "hall", "Passage", "door:passage", "A dark passage: the next room comes in as Link walks through.", 50],
];
const WORDS = { door: "a door", shutter: "bars", boss: "the boss door", opening: "an opening", hall: "a passage" };

export function putDoor(ctx, kind) {
  const spot = wallSpot(ctx, kind);
  if (!spot) {
    sfx("hint");
    toast(NO_WALL, { kind: "bad" });
    return null;
  }
  const scene = obj(arr(store.project.scenes)[ctx.si]);
  const [axis, plane] = spot.run;
  const at = axis === 0 ? [Math.round(plane), spot.u] : [spot.u, Math.round(plane)];
  const value = { kind, rooms: [spot.other.name, spot.me.name], at };
  if (kind === "boss") value.lock = { key: freeSwitch(ctx.si) };
  const list = `/scenes/${ctx.si}/doors`;
  const ptr = join(list, arr(scene.doors).length);
  store.batch("add " + WORDS[kind], () => {
    if (!Array.isArray(store.get(list))) store.set(list, []);
    store.insert(join(list, "-"), value);
  });
  sfx("place");
  return ptr;
}

DOORS.forEach(([id, kind, label, art, tip, order]) => registerPart({
  id, category: "doors", label, art, tip, order,
  place: (ctx) => putDoor(ctx, kind),
  fits: (ctx) => (wallSpot(ctx, kind) ? null : NO_WALL),
}));

// The start point: the spawn the project's start names (in this dungeon), else its first
export function startIndex(project, si) {
  const scene = obj(arr(obj(project).scenes)[si]);
  const s = obj(obj(project).start);
  return s.scene === scene.name && Number.isInteger(s.spawn) && s.spawn < arr(scene.spawns).length ? s.spawn : 0;
}

registerPart({
  id: "start", category: "doors", label: "Start point", art: "start", order: 60,
  tip: "Where Link comes in. There's one: putting it moves it here.",
  fits: (ctx) => (!Array.isArray(obj(ctx.room).cells) ? null : !ctx.cell ? "Put it on the room's floor." :
    fitsStart({ ...ctx, self: arr(obj(arr(ctx.project.scenes)[ctx.si]).spawns)[startIndex(ctx.project, ctx.si)] })),
  place(ctx) {
    const scene = obj(arr(store.project.scenes)[ctx.si]);
    const spawns = arr(scene.spawns);
    const k = startIndex(store.project, ctx.si);
    const before = obj(spawns[k]);
    const name = typeof obj(ctx.room).name === "string" && ctx.room.name ? ctx.room.name : ctx.ri;
    const v = { ...before, room: name };
    delete v.cell;
    delete v.pos;
    if (ctx.cell) v.cell = ctx.cell;
    else v.pos = [Math.round(ctx.at[0] / 10) * 10, typeof ctx.y === "number" ? ctx.y : 0, Math.round(ctx.at[1] / 10) * 10];
    if (v.yaw === undefined) v.yaw = 180;
    const order = ["room", "cell", "pos", "yaw", "mode", "name"];
    const out = Object.fromEntries([...order.filter((key) => key in v).map((key) => [key, v[key]]),
                                     ...Object.entries(v).filter(([key]) => !order.includes(key))]);
    const ptr = `/scenes/${ctx.si}/spawns/${spawns.length ? k : 0}`;
    if (spawns.length) store.set(ptr, out, "move the start point");
    else store.set(`/scenes/${ctx.si}/spawns`, [out], "put the start point");
    sfx("place");
    return ptr;
  },
});

registerPart({
  id: "rule", category: "puzzles", label: "Rule", art: "rule", order: 90,
  tip: "When... then...: when Link stands on its spot, what it's connected to happens.",
  fits: onFloor,
  place(ctx) {
    const p = g.roomPlan(ctx.room, ctx.ri);
    const half = p && !p.boxed ? p.cell / 2 : 50;
    const [x, z] = ctx.at;
    const where = ctx.cell ? { cell: ctx.cell } : { pos: [Math.round(x / 10) * 10, typeof ctx.y === "number" ? ctx.y : 0,
                                                          Math.round(z / 10) * 10] };
    const mid = ctx.cell && p ? [p.xs[0] + (ctx.cell[0] + 0.5) * p.cell, p.zs[0] + (ctx.cell[1] + 0.5) * p.cell] : [x, z];
    const value = { kind: "event", ...where, when: { inside: [mid[0] - half, mid[1] - half, mid[0] + half,
      mid[1] + half].map(Math.round) }, then: { set: { switch: freeSwitch(ctx.si) } } };
    const list = join(ctx.ptr, "put");
    const n = arr(store.get(list)).length;
    store.batch("add a rule", () => {
      if (!Array.isArray(store.get(list))) store.set(list, []);
      store.insert(join(list, "-"), value);
    });
    sfx("place");
    return join(list, n);
  },
});

export { roomIndex };
