// Where a thing put in a room stands, and what goes with it, as makerkit/rooms.py reads it: on its cell's floor or hung
// on the wall beside it ("on": "wall"), at a spot of its own ("pos"), the path a platform or a guard goes along
// ("path"), the parts of the room a rule waits on (its "when"'s "inside" and "beaten"). Pure functions on the room's JSON.
//
//   standsAt(room, v)      {x, z, yaw} on the plan (yaw null: it says none), or null
//   heightAt(room, v)      the height of the floor it stands on, or of its own spot
//   wallsBy(room, cell, up)  the sides of a cell that have a wall `up` high: BACKS' entries
//   turnedYaw(room, v, deg)  its yaw once it's turned: a hung one's next side that has a wall
//   moved(room, v, m)      it once a hand has moved it ({cell, from, dx, dz}: the plan's onMove), its path along with it
//   shifted(v, dx, dz)     it with everything of it at a spot of the world moved (its room moved, a rule dragged)
//   laidAt(room, v, cell)  one that may be over a pit put at a cell: on its floor, or level with the pit's edge
//   waterAt(room, cell)    a cell's water: its surface's height, or null
//   usualRaise(room, v, outdoor)  how high over its spot one of the game's own things is unless its "raise" says
//   hasPath, pathOf, ...   a path (below)
import { goesAlong } from "../people/enemies.js";
import { isProp, overPits, rowOf, topOver } from "../props/table.js";
import { brushParts, cellMiddle, cellOfPoint, gridOf, heightIn, isCell, letterAt } from "./model.js";

const isNum = (v) => typeof v === "number" && Number.isFinite(v);
const num = (v, d) => (isNum(v) ? v : d);
const isPoint = (v, n) => Array.isArray(v) && v.length === n && v.every(isNum);
export const isGrid = (room) => !!room && (Array.isArray(room.cells) || !Array.isArray(room.box));
export const baseOf = (room) => (room && isNum(room.floor) ? room.floor : 0);

// ---------------------------------------------------------------------------------------------------------------------
// On the wall

// The side of its cell a hung thing's back is to, [column, row] toward it, and the yaw it has there (rooms.py's BACKS)
export const BACKS = [[0, -1, 0], [-1, 0, 90], [0, 1, 180], [1, 0, 270]];
export const SIDE_WORDS = { 0: "north", 90: "west", 180: "south", 270: "east" };
// How high over its floor it hangs unless its "raise" says
export const hangsAt = (v) => (isNum(v.raise) ? v.raise : v.kind === "creature" || v.kind === "enemy" ? 20 :
  isProp(v) && v.prop === "gong" ? 100 : 60);
export const isHung = (v) => !!v && v.on === "wall";
const apart = (a, b) => Math.abs(((a - b + 540) % 360 + 360) % 360 - 180);
const sideOf = (yaw) => BACKS.slice().sort((a, b) => apart(yaw, a[2]) - apart(yaw, b[2]))[0];

export function wallsBy(room, cell, up = 60) {
  if (!isGrid(room) || !Array.isArray(cell)) return [];
  const { cells } = gridOf(room), legend = room.legend || {}, [c, r] = cell;
  const own = heightIn(cells, legend, c, r);
  if (own === null) return [];
  return BACKS.filter(([dc, dr]) => {
    const ch = letterAt(cells, c + dc, r + dr);
    if (!isCell(ch)) return true;
    const past = heightIn(cells, legend, c + dc, r + dr, 0.5 - dc * 0.48, 0.5 - dr * 0.48);
    return past !== null && past >= own + up;  // (a pit's no wall)
  });
}

// The side it hangs on: the one its yaw says (whether there's a wall or not), else the first that has one
const sideHung = (room, v) => (isNum(v.yaw) ? sideOf(v.yaw) : wallsBy(room, v.cell, hangsAt(v))[0]) || null;

// The wall of a cell nearest a point of it (where the maker points), or null
export function nearestWall(room, cell, at, up = 60) {
  const g = gridOf(room), [mx, mz] = cellMiddle(g, cell[0], cell[1]);
  const near = (b) => (Array.isArray(at) ? (at[0] - mx) * b[0] + (at[1] - mz) * b[1] : 0);
  return wallsBy(room, cell, up).sort((a, b) => near(b) - near(a))[0] || null;
}

// A hung thing put at another cell: on the same side where it has a wall there, else on one that has
export function hungAt(room, v, cell) {
  const walls = wallsBy(room, cell, hangsAt(v)), was = sideHung(room, v);
  const side = (was && walls.find((b) => b[2] === was[2])) || walls[0];
  return side ? { ...v, cell, yaw: side[2] } : { ...v, cell };
}

// ---------------------------------------------------------------------------------------------------------------------
// Where it is

export function standsAt(room, v) {
  if (!v || typeof v !== "object") return null;
  const yaw = isNum(v.yaw) ? v.yaw : null;
  if (Array.isArray(v.cell) && isGrid(room)) {
    const g = gridOf(room), [x, z] = cellMiddle(g, v.cell[0], v.cell[1]);
    if (!isNum(x) || !isNum(z)) return null;
    const side = isHung(v) ? sideHung(room, v) : null;
    // (hung: its back to the wall, drawn a little out of it, whatever its depth)
    return side ? { x: x + side[0] * g.cell * 0.36, z: z + side[1] * g.cell * 0.36, yaw: side[2] } : { x, z, yaw };
  }
  if (Array.isArray(v.pos)) return isNum(v.pos[0]) && isNum(v.pos[2]) ? { x: v.pos[0], z: v.pos[2], yaw } : null;
  if (Array.isArray(v.at)) return isNum(v.at[0]) && isNum(v.at[1]) ? { x: v.at[0], z: v.at[1], yaw } : null;
  return null;
}

// The floor's height at a point of a room (null: none there, a pit or outside it)
export function floorUnder(room, x, z) {
  if (!isGrid(room)) return baseOf(room);
  const g = gridOf(room), u = (x - g.at[0]) / g.cell, w = (z - g.at[1]) / g.cell, c = Math.floor(u), r = Math.floor(w);
  const y = heightIn(g.cells, room.legend || {}, c, r, u - c, w - r);
  return y === null ? null : baseOf(room) + y;
}
export const isPit = (room, [c, r]) => {
  const ch = letterAt(gridOf(room).cells, c, r), v = (room.legend || {})[ch];
  return isCell(ch) && v !== undefined && brushParts(v).kind === "pit";
};
// The floor nearest a cell (its own, or a pit's edge): {cell, y (its height)}, or null in a room with none
export function floorNear(room, [c, r]) {
  const g = gridOf(room);
  let best = null;
  for (let j = 0; j < g.rows; j++) {
    for (let i = 0; i < g.cols; i++) {
      const y = heightIn(g.cells, room.legend || {}, i, j), d = Math.abs(i - c) + Math.abs(j - r);
      if (y !== null && (!best || d < best.d)) best = { d, cell: [i, j], y: baseOf(room) + y };
    }
  }
  return best;
}

const floorOf = (room, [c, r]) => {
  const [x, z] = cellMiddle(gridOf(room), c, r);
  return floorUnder(room, x, z);
};
// How high a platform's top is at a cell: level with the edge of a pit, a low step over a floor (its own floor's and
// the platform's would flicker one through the other)
const STEP = 8;
export function levelAt(room, cell) {
  if (!isGrid(room)) return baseOf(room) + STEP;
  const y = floorOf(room, cell);
  return y === null ? (floorNear(room, cell) || { y: baseOf(room) }).y : y + STEP;
}
// (a thing Link stands on that goes along a path, or one of the game's own things made to be stood on: it may be over
// a pit)
export const carriesOver = (v) => (!!v && v.kind === "thing" && v.motion === "path" && v.solid === "box") || overPits(v);

// One of the game's own things that may be over a pit and goes along no path: on a floor it's put by its cell, over a
// pit at a spot, its top level with the pit's edge. (One that goes along a path is always at a spot, as a platform is)
export function laidAt(room, v, cell) {
  const { cell: was, pos, raise, ...rest } = v;
  if (!isPit(room, cell)) return { ...rest, cell };
  const [x, z] = cellMiddle(gridOf(room), cell[0], cell[1]);
  return { ...rest, pos: [x, levelAt(room, cell) - topOver(v), z].map(Math.round), raise: 0 };
}

export function waterAt(room, [c, r]) {
  const v = (room.legend || {})[letterAt(gridOf(room).cells, c, r)], p = v === undefined ? null : brushParts(v);
  return p && isNum(p.water) && !(p.floor >= p.water) ? baseOf(room) + p.water : null;
}

// (makerkit/parts/props.py's height_of: from the ceiling, at the water's surface, or as high as its model is deep)
const TOP = 240, OPEN_SKY = 260;  // (a room's walls unless it says; where what hangs is with no ceiling over it)
export function usualRaise(room, v, outdoor = false) {
  const row = rowOf(v) || {}, own = heightAt(room, v), at = standsAt(room, v);
  if (isHung(v)) return hangsAt({ ...v, raise: undefined });
  if (row.water === "top" && at && isGrid(room)) {
    const level = waterAt(room, cellOfPoint(gridOf(room), at.x, at.z));
    if (level !== null) return level - own;
  }
  if (row.hangs === undefined) return row.up || 0;
  const open = room.ceiling === false || (room.ceiling === undefined && outdoor);
  return Math.max(0, (open ? OPEN_SKY : baseOf(room) + num(room.height, TOP) - own) - row.hangs);
}

export function heightAt(room, v) {
  if (v && Array.isArray(v.pos) && isNum(v.pos[1])) return v.pos[1];
  const at = standsAt(room, v), y = at && floorUnder(room, at.x, at.z);
  return y === null || y === undefined ? baseOf(room) : y;
}

export function turnedYaw(room, v, deg) {
  const now = isNum(v.yaw) ? v.yaw : 0, round = (a) => ((a % 360) + 360) % 360;
  if (!isHung(v)) return round(now + deg);
  const walls = wallsBy(room, v.cell, hangsAt(v)).map((b) => b[2]), side = sideHung(room, v);
  const from = side ? side[2] : 0, step = deg < 0 ? -90 : 90;
  for (let k = 1; k < 4; k++) if (walls.includes(round(from + step * k))) return round(from + step * k);
  return from;
}

// ---------------------------------------------------------------------------------------------------------------------
// Its path: from its own place to each point of "path" ([column, row] or [x, y, z]), and back or round

export const hasPath = (v) => !!v && ((v.kind === "thing" && v.motion === "path") ||
  (v.kind === "creature" && v.idle === "patrol") ||
  (Array.isArray(v.path) && (goesAlong(v) || (isProp(v) && !!(rowOf(v) || {}).path))));
export const PATH_MAX = 31;

// A path's point in the world: [x, y, z] (a cell's on its floor), or null
export function pointAt(room, p) {
  if (isPoint(p, 3)) return p.slice();
  if (!isPoint(p, 2) || !isGrid(room)) return null;
  const [x, z] = cellMiddle(gridOf(room), p[0], p[1]), y = floorUnder(room, x, z);
  return [x, y === null ? baseOf(room) : y, z];
}
// Where it goes, its own place the first: [[x, y, z], ...] (a point that can't be read left out as null)
export function pathOf(room, v) {
  const at = standsAt(room, v);
  if (!at) return [];
  return [[at.x, heightAt(room, v), at.z], ...(Array.isArray(v.path) ? v.path : []).map((p) => pointAt(room, p))];
}

// ---------------------------------------------------------------------------------------------------------------------
// Moved with its room, or with the maker's hand

const moved3 = (p, dx, dz) => (isPoint(p, 3) ? [p[0] + dx, p[1], p[2] + dz] : p);
// (an area's [x0, z0, x1, z1] or [x0, y0, z0, x1, y1, z1])
const movedArea = (b, dx, dz) => (isPoint(b, 4) ? [b[0] + dx, b[1] + dz, b[2] + dx, b[3] + dz] :
  isPoint(b, 6) ? [b[0] + dx, b[1], b[2] + dz, b[3] + dx, b[4], b[5] + dz] : b);

// Its path taken as far as it is: the cells of it by as many ({cells}), each on the floor nearest there; its spots as far
export function pathTaken(room, path, { cells: [dc, dr], dx, dy, dz }) {
  return path.map((p) => (isPoint(p, 3) ? [p[0] + dx, p[1] + dy, p[2] + dz] : isPoint(p, 2) ?
    (floorNear(room, [p[0] + dc, p[1] + dr]) || { cell: p }).cell : p));
}

// (a rule takes its areas along, a platform or a guard its path)
export function moved(room, v, { cell, from, dx, dz }) {
  let next = null, dy = 0;
  if (cell && overPits(v) && !hasPath(v)) return laidAt(room, v, cell);
  if (cell && Array.isArray(v.cell)) next = isHung(v) ? hungAt(room, v, cell) : { ...v, cell };
  else if (Array.isArray(v.pos)) {
    if (cell && from) {
      const [now, was] = carriesOver(v) ? [levelAt(room, cell), levelAt(room, from)] : [floorOf(room, cell),
        floorOf(room, from)];
      if (now !== null && was !== null) dy = now - was;
    }
    next = { ...v, pos: [v.pos[0] + dx, v.pos[1] + dy, v.pos[2] + dz] };
  } else if (Array.isArray(v.at)) return { ...v, at: [v.at[0] + dx, v.at[1] + dz] };
  else return cell ? { ...v, cell } : null;
  if (v.when) next.when = shifted({ when: v.when }, dx, dz).when;
  if (Array.isArray(v.path)) {
    const cells = cell && from ? [cell[0] - from[0], cell[1] - from[1]] : [0, 0];
    next.path = pathTaken(room, v.path, { cells, dx, dy, dz });
  }
  return next;
}

export function shifted(v, dx, dz) {
  if (!v || typeof v !== "object" || Array.isArray(v) || (!dx && !dz)) return v;
  const out = { ...v };
  if (Array.isArray(v.pos)) out.pos = moved3(v.pos, dx, dz);
  if (isPoint(v.at, 2)) out.at = [v.at[0] + dx, v.at[1] + dz];
  if (Array.isArray(v.box)) out.box = movedArea(v.box, dx, dz);
  const all = (list) => list.map((p) => moved3(p, dx, dz));
  for (const key of ["path", "stands"]) if (Array.isArray(v[key])) out[key] = all(v[key]);
  if (Array.isArray(v.hours)) {  // (where a person is by day: a spot, or a walk's)
    out.hours = v.hours.map((h) => ({ ...h, ...(isPoint(h.at, 3) ? { at: moved3(h.at, dx, dz) } : {}),
                                     ...(Array.isArray(h.walk) ? { walk: all(h.walk) } : {}) }));
  }
  const look = v.kind === "event" ? v.look : null;  // (what a rule shows as it happens)
  if (look) out.look = Array.isArray(look) ? moved3(look, dx, dz) : { ...look, at: moved3(look.at, dx, dz) };
  const w = v.when;
  if (w && typeof w === "object" && (Array.isArray(w.inside) || Array.isArray(w.beaten))) {
    out.when = { ...w };
    for (const k of ["inside", "beaten"]) if (Array.isArray(w[k])) out.when[k] = movedArea(w[k], dx, dz);
  }
  return out;
}
