// The game's own things in the palette (rooms/palette.js): a part for each of them ("prop:NAME"), under the kind and the
// heading words.js keeps it in, put with all it needs to work and to check clean: against a wall, or across the way it
// shuts; level with a pit's edge; on the water; with a first path to go along and a switch flag of its own.
//
//   newProp(name, ctx)   the thing as it would be put where the maker clicked (ctx: a part's place, rooms/palette.js), or
//                        null where it has nowhere to go
//   freshFlags(project, si, v, keys)  those of its flags it can't do without, each a number nobody in the scene uses
//   pushesFree(room, v)  how many times a statue can be pushed the way it's turned before the floor ends
//   homeOf(room, v)      where a statue Link pushes ends: {from, to, free}, null for any other thing
//   hungAgain(room, v, variant)   a web made to hang another way, where it is: across its way or on its wall, or flat
import { join } from "../lib/pointer.js";
import { store } from "../store.js";
import { freeNumber, sceneUses } from "../people/flags.js";
import { append, fitsRide, fitsThing, fitsWall, fitsWater, snap } from "../rooms/easy-parts.js";
import { cellMiddle, cellOfPoint, gridOf } from "../rooms/model.js";
import { rideOf, wayOf, wayYaw } from "../rooms/movers.js";
import { registerCategory, registerPart } from "../rooms/palette.js";
import { goesStraight, pathFor } from "../rooms/paths.js";
import { floorNear, floorUnder, hangsAt, isGrid, isPit, laidAt, nearestWall, standsAt, waterAt } from "../rooms/spots.js";
import { choiceOf, fitsHere, needOf, overPits, propRows, rowOf, topOver } from "./table.js";
import { propA, propAbout, propLabel, propNames, propPlace } from "./words.js";

const sceneOf = (project, room) => ((project && project.scenes) || []).find((s) => s && (s.rooms || []).includes(room)) || null;
registerCategory({ id: "nature", label: "Nature", note: (project, room) => (fitsHere("bush", sceneOf(project, room)) ? null :
  "Bushes and butterflies live outdoors: they're here in a town or a field under the sky.") });

// Those that hang on a wall and nowhere else (the format's own, and the ones that look out of a wall in the game), and
// the flat ones, put across the way they shut or against the wall they're beside
const ON_WALL = new Set(["hookshot_target", "sun_switch"]);
const FLAT = new Set(["web", "ivy", "wooden_panel"]);
export const standsFlat = (v) => FLAT.has(v.prop);  // (hung, its foot is on the floor)
const wallOnly = (name) => !!(propRows()[name] || {}).wall || ON_WALL.has(name);
const NARROW = 2;    // the widest way, in squares, one of those is put across
const PUSH = 60;     // how far a statue goes at a push (makerkit/parts/props.py's CELL)
const FAR = 3;       // how many pushes home it is at first, where there's room

const FLAGS = ["sets", "appears_on", "gone_on", "moves_on", "stops_on"];
export function freshFlags(project, si, v, keys = FLAGS) {
  const uses = sceneUses(project, si), out = {}, taken = [];
  for (const key of keys) {
    if (!needOf(v, key)) continue;
    const n = freeNumber(uses, "s", 1, 126, taken) || 126;
    taken.push(n);
    out[key] = { switch: n };
  }
  return out;
}

// How many pushes of level, dry floor there are from a cell, the way a yaw points
const MOST = 15;
const POINTS = { 0: [0, 1], 90: [1, 0], 180: [0, -1], 270: [-1, 0] };
function pushes(room, [c, r], yaw) {
  const g = gridOf(room), dry = (cell) => (waterAt(room, cell) === null ? floorUnder(room, ...cellMiddle(g, ...cell)) : null);
  const [dc, dr] = POINTS[yaw], own = dry([c, r]);
  let n = 0;
  while (n * g.cell < MOST * PUSH && own !== null && dry([c + dc * (n + 1), r + dr * (n + 1)]) === own) n++;
  return Math.min(MOST, Math.floor((n * g.cell) / PUSH));
}
const quarter = (v) => ((Math.round((v.yaw || 0) / 90) * 90) % 360 + 360) % 360;
export function pushesFree(room, v) {
  if (!isGrid(room) || !Array.isArray(v.cell)) return MOST;
  return pushes(room, v.cell, quarter(v));
}
// Where it's home: {from, to: [x, y, z], free (whether there's floor all the way)}, null for a thing that isn't pushed
export function homeOf(room, v) {
  const n = v && v.kind === "prop" && (rowOf(v) || {}).cells ? v.cells ?? 1 : 0, at = n > 0 && standsAt(room, v);
  if (!at) return null;
  const [dx, dz] = POINTS[quarter(v)], y = floorUnder(room, at.x, at.z) || 0;
  return { from: [at.x, y, at.z], to: [at.x + dx * PUSH * n, y, at.z + dz * PUSH * n], free: n <= pushesFree(room, v) };
}
// The way to push it that has the most floor before it, and how many pushes: {yaw, cells}
const pushFrom = (room, cell) => [0, 90, 180, 270].map((yaw) => ({ yaw, cells: Math.max(1, Math.min(FAR, pushes(room, cell,
  yaw))) })).reduce((a, b) => (b.cells > a.cells ? b : a));

// A lift over the pit it's put in, from edge to edge; up to the ledge beside it; or along the floor, sunk in it so Link
// walks onto it (a block of the Stone Tower's stands on it)
function lift(v, room, { cell, at }) {
  const ride = rideOf(room, { cell, at }), over = topOver(v), stands = over > 0 && !(isGrid(room) && isPit(room, cell));
  const [pos, to] = ride.map(([x, top, z]) => [x, top - over + (stands ? 2 * over : 0), z].map(Math.round));
  return { ...v, pos, path: [to], raise: 0 };
}

function laid(name, { room, cell, at, y }, as = {}) {
  const v = { kind: "prop", prop: name, ...as }, row = rowOf(v) || {}, grid = isGrid(room);
  if (overPits(v) && row.path) return lift(v, room, { cell, at });
  if (overPits(v) && grid) return laidAt(room, v, cell);
  if (!grid) Object.assign(v, { pos: [snap(at[0]), y, snap(at[1])] });
  else {
    v.cell = cell;
    const flat = FLAT.has(name), wall = (flat || wallOnly(name)) && nearestWall(room, cell, at, hangsAt(v));
    const yaw = wayYaw(room, cell), across = flat && (wayOf(room, { cell, yaw }) || NARROW + 1) <= NARROW;
    if (wall && !across) Object.assign(v, { on: "wall", yaw: wall[2], ...(flat ? { raise: 0 } : {}) });
    else if (flat && yaw) v.yaw = yaw;
    if (row.cells) Object.assign(v, pushFrom(room, cell));
  }
  if (row.path !== "needed") return v;
  const path = pathFor(room, v);
  return path && { ...v, path };
}
export function hungAgain(room, v, variant) {
  const at = standsAt(room, v), { on, yaw, raise, pos, cell: was, variant: old, ...rest } = v, as = variant ? { variant } : {};
  if (!isGrid(room) || !at) return { ...v, ...as };
  const cell = cellOfPoint(gridOf(room), at.x, at.z), put = overPits({ ...rest, ...as }) ? cell : floorNear(room, cell).cell;
  return { ...rest, ...laid(v.prop, { room, cell: put, at: [at.x, at.z] }, as) };
}
export function newProp(name, ctx) {
  const v = laid(name, ctx);
  return v && { ...v, ...freshFlags(ctx.project, ctx.si, v) };
}

const noWay = (v) => (rowOf(v).water ? "It needs water to sail along: put it where there's more" : goesStraight(v) ?
  "It slides along the floor: put it where there's more room" : "It has nowhere to go from there: put it where there's more room");
const fits = (name) => (ctx) => {
  const v = { kind: "prop", prop: name };
  return (wallOnly(name) ? fitsWall(ctx, hangsAt(v)) : rowOf(v).water ? fitsWater(ctx) : overPits(v) ? fitsRide(ctx) :
    fitsThing(ctx)) || (laid(name, ctx) ? null : noWay(v));
};

propNames().forEach((name, i) => {
  const { category, group } = propPlace(name);
  registerPart({
    id: "prop:" + name, category, group, label: propLabel(name), art: "prop:" + name, tip: propAbout(name), order: 200 + i,
    fits: fits(name),
    // (the format has it; its scene has what it's made of; a wall or water, in a room of squares)
    shown: (project, room) => !!propRows()[name] && fitsHere(name, sceneOf(project, room), choiceOf({ prop: name }, "variant")) &&
      (isGrid(room) || !(propRows()[name].water || wallOnly(name))),
    spot(ctx) {  // (none with the pointer off the squares)
      const v = (ctx.cell || !isGrid(ctx.room)) && laid(name, ctx), at = v && standsAt(ctx.room, v);
      return at ? [at.x, at.z] : null;
    },
    place(ctx) {
      const v = newProp(name, { ...ctx, project: store.project });
      return v && store.batch("put " + propA(name), () => append(join(ctx.ptr, "put"), v));
    },
  });
});
