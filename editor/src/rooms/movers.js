// Gates and moving platforms, ready to put (the palette's Gate and Moving platform, and their bubbles): each a thing
// drawn as one of the game's own gates or lifts, with what makes it one set on it, so nobody has to. A gate shuts the
// way it's put in from wall to wall, and goes once the flag it waits on is set; a platform goes along a path, Link on
// it, over a pit or up to a ledge. Pure functions on the room's JSON.
//
//   GATES, PLATFORMS          [[a model's id, its name], ...], the ones offered
//   isGate(v), isPlatform(v)  whether a thing put in a room is one
//   newGate(room, where, up)  a gate in the way a cell is in: its place, its size and how it goes (not what opens it)
//   widthIn(room, v)          how wide one of either is, in cells
//   wideOf(room, v), wayOf(room, v)  a gate's in whole cells; and the way's it's in (null: open floor)
//   fitted(room, v, wide)     a gate made so many cells wide, or (null) as wide as its way
//   opening(v, how)           a gate that opens another way ("up", "down", "aside" or "away")
//   newPlatform(room, where)  a platform over the pit a cell is in, up to the ledge beside it or along the floor
//   rideOf(room, where)       where one goes from and to, [x, its top's height, z] each: the game's own lifts' too
//   dressedAs(v, id), sized(v, k)  one of either as another model, or a platform k times its size: its top where it was
//   footprint(room, v)        the floor a solid thing covers: its corners, or null
//   carried(room, v, m), turnedTo(room, v, deg)  a part moved or turned by hand: spots.js's, a gate fitted again
//   takenUp(room, v), laidDown(room, v, where, up)  a copy of any part, put somewhere else, another room too
// (`where`: {cell, at: [x, z]}, the cell and the point the maker clicked)
import { modelOf } from "../models/catalog.js";
import { isProp, overPits, topOver } from "../props/table.js";
import { cellMiddle, cellOfPoint, gridOf, heightIn } from "./model.js";
import { baseOf, carriesOver, floorNear, hangsAt, hasPath, heightAt, isGrid, isHung, isPit, laidAt, levelAt, moved,
         nearestWall, pathOf, standsAt, turnedYaw } from "./spots.js";

export const GATES = [["kaizoku_obj/gPirateBarredShutterDL", "Barred gate"],
  ["kaizoku_obj/gPirateGratedShutterDL", "Grating"], ["zg/gTowerCollapseBarsDL", "Iron spikes"],
  ["secom_obj/@1A58", "Stone block"]];
export const PLATFORMS = [["raillift/@71B8", "Grass"], ["raillift/@208", "Mossy stone"],
  ["raillift/@1E40", "Stone and grass"], ["raillift/@4BF0", "Wood"], ["d_lift/@180", "Gold and red"],
  ["kaizoku_obj/gPirateLiftPlatformDL", "Grating"]];

const isNum = (v) => typeof v === "number" && Number.isFinite(v);
const num = (v, d) => (isNum(v) ? v : d);
const round2 = (v) => Math.round(v * 100) / 100;
const FAR = 4;     // the widest way a gate fits, in cells: wider than that is open floor
const TALL = 160;  // a gate's height, in a room no lower
const UNDER = 5;   // how far under its floor the top of one that sinks ends (level with it, it would flicker)
const RISE = 120;  // how far up a platform with nowhere to go goes
const LEDGE = 24;  // a floor this much higher is a ledge to ride up to

export const isPlatform = (v) => carriesOver(v) && !!v.model;
// (one drawn as anything else that goes on a flag, a bridge or a statue, is a thing like any other)
const GATE_IDS = new Set([...GATES.map(([id]) => id), "yukimura_obj/@758"]);
export const isGate = (v) => !!v && v.kind === "thing" && GATE_IDS.has(v.model) && v.solid === "box" &&
  v.moves_on !== undefined && !isPlatform(v);

const boxOf = (v) => (modelOf(v.model) || { box: [-50, 0, -50, 50, 100, 50] }).box;
const sizeOf = (v) => (Array.isArray(v.stretch) ? v.stretch : [1, 1, 1]).map((k) => num(k, 1) * num(v.scale, 1));
const widthOf = (v) => (boxOf(v)[3] - boxOf(v)[0]) * sizeOf(v)[0];
const cellSize = (room) => (isGrid(room) ? gridOf(room).cell : 100);

// How far over its spot its top is: its model stands on its spot (makerkit/parts/models.py's `lift`)
export function topOf(v) {
  if (isProp(v)) return num(v.raise, 0) + topOver(v);
  const [, low, , , high] = boxOf(v), tall = high - low, size = sizeOf(v)[1];
  const lift = -0.2 * tall - 1 <= low && low <= 0.1 * tall + 1 ? 0 : Math.round(-low * size);
  return num(v.raise, 0) + lift + high * size;
}

export function footprint(room, v) {
  if (!v || v.kind !== "thing" || !v.model || v.solid !== "box" || !modelOf(v.model)) return null;
  const at = standsAt(room, v);
  if (!at) return null;
  const [x0, , z0, x1, , z1] = boxOf(v), [wide, , deep] = sizeOf(v), a = ((at.yaw || 0) * Math.PI) / 180;
  return [[x0, z0], [x1, z0], [x1, z1], [x0, z1]].map(([x, z]) => [x * wide, z * deep])
    .map(([x, z]) => [at.x + x * Math.cos(a) + z * Math.sin(a), at.z - x * Math.sin(a) + z * Math.cos(a)]);
}

// ---------------------------------------------------------------------------------------------------------------------
// Gates

const floorAt = (room, c, r) => heightIn(gridOf(room).cells, room.legend || {}, c, r);
const across = (yaw) => Math.round(num(yaw, 0) / 90) % 2 !== 0;  // (it shuts a way that goes east or west)
const EAST = [1, 0], SOUTH = [0, 1];

// The floor level with a cell's along an axis: {before, all}, how many of its cells are before this one, and how many
// there are (past the widest a gate fits, they aren't counted)
function wayAt(room, [c, r], [dc, dr]) {
  const y = floorAt(room, c, r), level = (k) => floorAt(room, c + dc * k, r + dr * k) === y;
  let before = 0, past = 0;
  while (before <= FAR && level(-before - 1)) before++;
  while (past <= FAR && level(past + 1)) past++;
  return { before, all: before + past + 1 };
}
function cellNow(room, v) {
  if (Array.isArray(v.cell)) return v.cell;
  const at = standsAt(room, v);
  return at ? cellOfPoint(gridOf(room), at.x, at.z) : [0, 0];
}
export const widthIn = (room, v) => widthOf(v) / cellSize(room);
export const wideOf = (room, v) => Math.max(1, Math.round(widthIn(room, v)));
const wayFor = (room, v) => wayAt(room, cellNow(room, v), across(v.yaw) ? SOUTH : EAST);
export const wayOf = (room, v) => {
  const n = isGrid(room) ? wayFor(room, v).all : Infinity;
  return n <= FAR ? n : null;
};

export function opening(v, how) {
  const next = { ...v, moves: how };
  delete next.moves_by;
  if (how === "down") next.moves_by = Math.round((boxOf(v)[4] - boxOf(v)[1]) * sizeOf(v)[1]) + UNDER;
  return next;
}

export function fitted(room, v, wide = null) {
  const [x0, y0, , x1, y1] = boxOf(v), tall = Math.min(TALL, num(room.height, 300));
  const cut = (n) => {
    const next = { ...v, stretch: [round2((n * cellSize(room)) / (x1 - x0)), round2(tall / (y1 - y0)), 1] };
    delete next.scale;
    return opening(next, v.moves || "up");
  };
  if (!isGrid(room)) return cut(wide || 1);
  const g = gridOf(room), [c, r] = cellNow(room, v), side = across(v.yaw);
  const way = wayFor(room, v), n = wide || (way.all <= FAR ? way.all : 1);
  // its middle in the middle of the cells it's over: a cell's own, or between two (at a spot)
  const first = (side ? r : c) - (n === way.all ? way.before : Math.floor((n - 1) / 2)), mid = first + (n - 1) / 2;
  const next = cut(n), [x, z] = side ? cellMiddle(g, c, mid) : cellMiddle(g, mid, r);
  delete next.cell;
  delete next.pos;
  if (Number.isInteger(mid)) next.cell = side ? [c, mid] : [mid, r];
  else next.pos = [Math.round(x), Math.round(baseOf(room) + (floorAt(room, c, r) || 0)), Math.round(z)];
  return next;
}

// (it shuts the narrower of the two ways through its cell; on open floor it's a cell wide)
export const wayYaw = (room, cell) => {
  const wide = wayAt(room, cell, EAST).all, deep = wayAt(room, cell, SOUTH).all;
  return deep < wide && deep <= FAR ? 90 : 0;
};
// (up out of sight where there's a roof over it, else down into the floor)
export function newGate(room, { cell, at }, up = true) {
  const v = { kind: "thing", model: GATES[0][0], yaw: 0, solid: "box", shadow: false, moves: up ? "up" : "down" };
  if (!isGrid(room)) return fitted(room, { ...v, pos: [Math.round(at[0]), baseOf(room), Math.round(at[1])] });
  return fitted(room, { ...v, cell, yaw: wayYaw(room, cell) });
}

// ---------------------------------------------------------------------------------------------------------------------
// Platforms

// Where one put on a cell starts and where it goes to: [column, row, its top's height] of each
function rideFrom(room, cell, at) {
  const g = gridOf(room), [c, r] = cell, base = baseOf(room), y = levelAt(room, cell);
  if (isPit(room, cell)) {  // across the pit, the shorter way, from the edge the maker's hand is nearer to
    const ways = [EAST, SOUTH].map(([dc, dr]) => {
      const past = (k) => {
        let n = 0;
        while (isPit(room, [c + dc * k * (n + 1), r + dr * k * (n + 1)])) n++;
        const end = [c + dc * k * n, r + dr * k * n], edge = floorAt(room, end[0] + dc * k, end[1] + dr * k);
        return { n, end, edge, off: Math.hypot(...cellMiddle(g, ...end).map((v, i) => v - at[i])) };
      };
      return [past(-1), past(1)].sort((a, b) => a.off - b.off);
    }).filter(([a, b]) => a.n + b.n > 0 && a.edge !== null && b.edge !== null);
    ways.sort(([a, b], [d, e]) => a.n + b.n - d.n - e.n);
    return ways.length ? ways[0].map((w) => [...w.end, base + w.edge]) : [[c, r, y], [c, r, y + RISE]];
  }
  const own = floorAt(room, c, r) || 0;
  const sides = [EAST, [-1, 0], SOUTH, [0, -1]].map(([dc, dr]) => {
    let n = 0;
    while (n < 3 && floorAt(room, c + dc * (n + 1), r + dr * (n + 1)) === own) n++;
    return { n, to: [c + dc * n, r + dr * n], next: floorAt(room, c + dc, r + dr) };
  });
  const ledges = sides.map((s) => s.next).filter((h) => h !== null && h >= own + LEDGE);
  if (ledges.length) return [[c, r, y], [c, r, base + Math.min(...ledges)]];  // up to the ledge beside it
  const best = sides.reduce((a, b) => (b.n > a.n ? b : a));
  return [[c, r, y], best.n ? [...best.to, y] : [c, r, y + RISE]];  // along the floor, the longest way
}

export function rideOf(room, { cell, at }) {
  const y = levelAt(room, cell);
  return isGrid(room) ? rideFrom(room, cell, at).map(([c, r, h]) => {
    const [x, z] = cellMiddle(gridOf(room), c, r);
    return [x, h, z];
  }) : [[at[0], y, at[1]], [at[0], y + RISE, at[1]]];
}
export function newPlatform(room, where) {
  const v = { kind: "thing", model: PLATFORMS[0][0], solid: "box", shadow: false, motion: "path" };
  const next = sized(v, cellSize(room) / widthOf(v)), top = topOf(next);
  const [from, to] = rideOf(room, where).map(([x, h, z]) => [x, h - top, z].map(Math.round));
  return { ...next, pos: from, path: [to] };
}

// ---------------------------------------------------------------------------------------------------------------------
// Changed

// Its spot and its path so much higher
export function raisedBy(v, dy) {
  const d = Math.round(dy), up = (p) => (Array.isArray(p) && p.length === 3 ? [p[0], p[1] + d, p[2]] : p);
  return { ...v, ...(Array.isArray(v.pos) ? { pos: up(v.pos) } : {}),
           ...(Array.isArray(v.path) ? { path: v.path.map(up) } : {}) };
}

export function sized(v, k) {
  const next = { ...v, scale: round2(num(v.scale, 1) * k) };
  if (next.scale === 1) delete next.scale;
  return raisedBy(next, topOf(v) - topOf(next));
}

export function dressedAs(v, id) {
  const next = { ...v, model: id };
  delete next.model_look;
  if (!isGate(v)) {
    delete next.stretch;
    delete next.scale;
    const same = sized(next, widthOf(v) / widthOf(next));
    return raisedBy(same, topOf(v) - topOf(same));
  }
  const [, y0, , , y1] = boxOf(v), [, n0, , , n1] = boxOf(next), tall = (y1 - y0) * sizeOf(v)[1];
  delete next.scale;
  return { ...next, stretch: [round2(widthOf(v) / (boxOf(next)[3] - boxOf(next)[0])), round2(tall / (n1 - n0)), 1] };
}

export function carried(room, v, m) {
  if (!m.cell || !isGrid(room) || !isGate(v)) return moved(room, v, m);
  // (as wide as its way, it's fitted to the way it's put in; made narrower or wider, it stays so)
  const wide = wideOf(room, v), way = wayFor(room, v).all;
  const next = { ...v, cell: m.cell };
  delete next.pos;
  return way === wide ? fitted(room, { ...next, yaw: wayYaw(room, m.cell) }) : fitted(room, next, wide);
}

export function turnedTo(room, v, deg) {
  if (!isGate(v) || !isGrid(room)) return { ...v, yaw: turnedYaw(room, v, deg) };
  const next = { ...v, cell: cellNow(room, v), yaw: turnedYaw(room, v, deg < 0 ? -90 : 90) };
  delete next.pos;
  return fitted(room, next);
}

// (what goes along a path of spots, not cells: a platform, one of the game's own lifts)
const rides = (v) => carriesOver(v) && hasPath(v);
// What a copy takes from where the part stood: how wide a gate is and whether that's as wide as its way, how high a
// platform is over its floor, each stop of a path as far from it as it is
export function takenUp(room, v) {
  if (isGate(v)) return { wide: wideOf(room, v), fits: wayOf(room, v) === wideOf(room, v) };
  const [own, ...stops] = hasPath(v) ? pathOf(room, v) : [];
  const over = !rides(v) ? 0 : heightAt(room, v) - (isGrid(room) ? levelAt(room, cellNow(room, v)) : baseOf(room));
  return { over, far: own ? stops.filter(Boolean).map((p) => p.map((n, i) => n - own[i])) : null };
}

export function laidDown(room, v, { cell, at, y }, { wide, fits, over = 0, far = null }) {
  const next = { ...v }, grid = isGrid(room);
  for (const k of ["cell", "pos", "at"]) delete next[k];
  const spot = [Math.round(at[0] / 10) * 10, y, Math.round(at[1] / 10) * 10];
  if (isGate(v)) {
    return !grid ? fitted(room, { ...next, pos: spot }, wide) :
      fitted(room, { ...next, cell, yaw: fits ? wayYaw(room, cell) : v.yaw }, fits ? null : wide);
  }
  if (!grid) {
    delete next.on;
    next.pos = rides(v) ? [spot[0], Math.round(baseOf(room) + over), spot[2]] : spot;
  } else if (rides(v)) {
    const [x, z] = cellMiddle(gridOf(room), ...cell);
    next.pos = [x, levelAt(room, cell) + over, z].map(Math.round);
  } else if (overPits(v)) return laidAt(room, v, cell);
  else {
    next.cell = cell;
    const wall = isHung(v) && nearestWall(room, cell, at, hangsAt(v));
    if (wall) next.yaw = wall[2];
  }
  if (far) {
    const own = pathOf(room, next)[0];
    next.path = far.map((d) => own.map((n, i) => Math.round(n + d[i]))).map((p) => (!next.cell ? p :
      (floorNear(room, cellOfPoint(gridOf(room), p[0], p[2])) || { cell }).cell));
  }
  return next;
}
