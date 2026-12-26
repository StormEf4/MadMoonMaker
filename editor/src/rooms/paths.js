// The stops of a path a maker draws (a moving platform's, a guard's beat, a thing's that goes along one, a boat's, a
// boulder's): added, moved and taken away, and whether it can be gone along. A stop is a cell of its room ([column, row]:
// on the floor there) for what's put by its cell, else a spot of the world ([x, y, z]: a platform's, its height its own).
// Pure functions on the room's JSON; the lines and the stops drawn over the room are wires/path.js's.
//
//   pathFor(room, v)           a first path for one that has none: along the floor (or its water), the longest level way,
//                              or up; null: it has nowhere to go
//   longer(room, v)            it with one more stop, on from its last
//   stopPut(room, v, k, at)    it with its stop k (1: its first) put at a cell, or at [x, z] in a box room
//   stopIn(room, v, k)         it with a stop made between its stops k - 1 and k (0: its own place)
//   stopRaised(v, k, dy), withoutStop(v, k)
//   blocked(room, v, k)        why it can't go to its stop k and on from it (null: it can)
//   goesStraight(v)            it has one stop, along the room or across it (a trap that slides to and fro)
// (each answers the thing's new "path", or null where there's no room for it)
import { isProp, rowOf } from "../props/table.js";
import { cellMiddle, cellOfPoint, gridOf, isCell, letterAt } from "./model.js";
import { baseOf, carriesOver, floorUnder, heightAt, isGrid, isPit, levelAt, pathOf, standsAt, waterAt } from "./spots.js";

const WAYS = [[1, 0], [-1, 0], [0, 1], [0, -1]];
const FAR = 3;     // how many cells its first stop is off, at most
const UP = 120;    // how far up one with nowhere to go along the floor goes
const SNAP = 10;   // a box room's spots are whole tens
const STEP = 30;   // the highest ledge a guard walks up
const round = (v) => Math.round(v);
const snap = (v) => Math.round(v / SNAP) * SNAP;
const same = (a, b) => a[0] === b[0] && a[1] === b[1];

const pathNow = (v) => (Array.isArray(v.path) ? v.path : []);
const ofRow = (v) => (isProp(v) && rowOf(v)) || {};
const ROLLS = new Set(["boulder", "mine", "dog"]);
const walks = (v) => v.kind === "creature" || (isProp(v) && ROLLS.has(v.prop));  // (along a floor, up a low step)
const floats = (v) => ofRow(v).water === "top";  // (on its water, whatever the bed under it)
export const goesStraight = (v) => !!ofRow(v).straight;
const cellAt = (room, x, z) => cellOfPoint(gridOf(room), x, z);
const inRoom = (room, [c, r]) => isCell(letterAt(gridOf(room).cells, c, r));
// Whether a stop of it may be over a cell: on a floor, on the water for what floats, or a platform's over a pit
const holds = (room, v, cell) => inRoom(room, cell) && (floats(v) ? waterAt(room, cell) !== null : carriesOver(v) ||
  !isPit(room, cell));
// How high it is at a cell's middle, to tell a level way by: its floor there, or its water's surface
const levelOf = (room, v, cell) => (floats(v) ? waterAt(room, cell) :
  floorUnder(room, ...cellMiddle(gridOf(room), cell[0], cell[1])));

// A stop at a cell, as `v` has them: `from`, the height and the cell it's measured from (a platform keeps how far over
// the floor there it is)
function stopAt(room, v, cell, from) {
  if (!carriesOver(v) && Array.isArray(v.cell)) return cell;
  const [x, z] = cellMiddle(gridOf(room), cell[0], cell[1]);
  const y = carriesOver(v) ? from.y + levelAt(room, cell) - levelAt(room, from.cell) : floorUnder(room, x, z);
  return [round(x), round(y === null ? baseOf(room) : y), round(z)];
}

// The cells ahead of one that it can go over, up to `far`: how many (its floor as high as `y`, or any with y null)
function ahead(room, v, [c, r], [dc, dr], far, y = null) {
  let n = 0;
  for (; n < far; n++) {
    const cell = [c + dc * (n + 1), r + dr * (n + 1)];
    if (!holds(room, v, cell)) break;
    const h = levelOf(room, v, cell);
    if (y !== null && h !== null && Math.abs(h - y) > (walks(v) ? STEP : 0.5)) break;
  }
  return n;
}

export function pathFor(room, v) {
  const at = standsAt(room, v);
  if (!at) return null;
  const y = heightAt(room, v);
  if (!isGrid(room)) {  // (the longer way across the room from it)
    const b = room.box, far = [[Math.max(b[0], b[2]) - at.x, 1, 0], [at.x - Math.min(b[0], b[2]), -1, 0],
      [Math.max(b[1], b[3]) - at.z, 0, 1], [at.z - Math.min(b[1], b[3]), 0, -1]].sort((p, q) => q[0] - p[0])[0];
    const by = Math.min(300, far[0] - 40);
    if (by <= 20) return null;
    return [toward(room, v, [at.x + far[1] * by, at.z + far[2] * by]) || [snap(at.x + far[1] * by), round(y),
      snap(at.z + far[2] * by)]];
  }
  const cell = cellAt(room, at.x, at.z), floor = levelOf(room, v, cell);
  const best = WAYS.map((w) => ({ w, n: ahead(room, v, cell, w, FAR, floor) })).reduce((a, b) => (b.n > a.n ? b : a));
  if (best.n) {
    const to = [cell[0] + best.w[0] * best.n, cell[1] + best.w[1] * best.n];
    return [toward(room, v, to) || stopAt(room, v, to, { y, cell })];
  }
  return walks(v) || floats(v) || goesStraight(v) ? null : [[round(at.x), round(y + UP), round(at.z)]];
}

// The one stop of what goes straight, toward a cell (or toward [x, z] in a box room): along the room or across it, the
// way it's further off. (Null: it goes any way it likes)
function toward(room, v, to) {
  if (!goesStraight(v)) return null;
  const at = standsAt(room, v), grid = isGrid(room), own = grid && Array.isArray(v.cell) ? v.cell : null;
  const [x, z] = grid && !own ? cellMiddle(gridOf(room), to[0], to[1]) : to;
  const from = own || [at.x, at.z], along = Math.abs(x - from[0]) >= Math.abs(z - from[1]);
  if (own) return along ? [x, own[1]] : [own[0], z];
  const y = round(heightAt(room, v));  // (its own row or column to the unit: the kit wants it straight)
  return along ? [grid ? round(x) : snap(x), y, at.z] : [at.x, y, grid ? round(z) : snap(z)];
}

export function longer(room, v) {
  const stops = pathOf(room, v), last = stops[stops.length - 1], before = stops[stops.length - 2];
  if (!last || !before || goesStraight(v)) return null;
  if (!isGrid(room)) {
    const b = room.box, to = [last[0] + 200, last[1], last[2]];
    if (to[0] > Math.max(b[0], b[2]) - 30) to[0] = last[0] - 200;
    return [...pathNow(v), [snap(to[0]), round(to[1]), snap(to[2])]];
  }
  const cell = cellAt(room, last[0], last[2]), was = cellAt(room, before[0], before[2]);
  const on = [Math.sign(cell[0] - was[0]), Math.sign(cell[1] - was[1])];
  const y = carriesOver(v) ? null : levelOf(room, v, cell);
  const ways = WAYS.map((w) => ({ w, n: ahead(room, v, cell, w, 2, y), back: same(w, [-on[0], -on[1]]) }))
    .filter((o) => o.n && !o.back);
  // (straight on where it can, else the side with more room)
  const best = ways.find((o) => same(o.w, on)) || ways.sort((a, b) => b.n - a.n)[0];
  if (!best) return null;
  return [...pathNow(v), stopAt(room, v, [cell[0] + best.w[0] * best.n, cell[1] + best.w[1] * best.n],
                                { y: last[1], cell })];
}

export function stopPut(room, v, k, at) {
  const path = pathNow(v).slice(), was = pathOf(room, v)[k];
  if (!was) return null;
  const straight = toward(room, v, at);
  if (straight) {
    const own = isGrid(room) && Array.isArray(v.cell) ? straight : null;
    return !own || holds(room, v, own) ? [straight] : null;
  }
  if (!isGrid(room)) path[k - 1] = [snap(at[0]), round(was[1]), snap(at[1])];
  else {
    if (!holds(room, v, at)) return null;
    path[k - 1] = stopAt(room, v, at, { y: was[1], cell: cellAt(room, was[0], was[2]) });
  }
  return path;
}

export function stopIn(room, v, k) {
  const stops = pathOf(room, v), a = stops[k - 1], b = stops[k] || stops[0];  // (past its last: the way round)
  if (!a || !b || goesStraight(v)) return null;
  const mid = a.map((n, i) => (n + b[i]) / 2);
  const put = (stop) => [...pathNow(v).slice(0, k - 1), stop, ...pathNow(v).slice(k - 1)];
  if (!isGrid(room)) return put([snap(mid[0]), round(mid[1]), snap(mid[2])]);
  const cell = cellAt(room, mid[0], mid[2]), ends = [a, b].map((p) => cellAt(room, p[0], p[2]));
  const spots = [cell, ...WAYS.map(([dc, dr]) => [cell[0] + dc, cell[1] + dr])];
  const free = spots.find((c) => holds(room, v, c) && !ends.some((e) => same(e, c)));
  return free ? put(stopAt(room, v, free, { y: a[1], cell: ends[0] })) : null;
}

export const stopRaised = (v, k, dy) => pathNow(v).map((p, i) => (i === k - 1 && p.length === 3 ?
  [p[0], p[1] + dy, p[2]] : p));
export const withoutStop = (v, k) => (pathNow(v).length > 1 ? pathNow(v).filter((p, i) => i !== k - 1) : null);

// (looked at every quarter of a cell along the leg)
export function blocked(room, v, k) {
  const stops = pathOf(room, v);
  if (!stops[k]) return null;
  if (stops[k].every((n, i) => n === (stops[k - 1] || [])[i])) return "It has to go somewhere else than where it was";
  if (!isGrid(room)) return null;
  const legs = [[stops[k - 1], stops[k]]];
  if (stops[k + 1]) legs.push([stops[k], stops[k + 1]]);
  else if (v.round && stops.length > 2) legs.push([stops[k], stops[0]]);
  for (const [a, b] of legs) {
    if (!a || !b) continue;
    const n = Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[2] - a[2]) / (gridOf(room).cell / 4)));
    let y = null;
    for (let i = 0; i <= n; i++) {
      const x = a[0] + ((b[0] - a[0]) * i) / n, z = a[2] + ((b[2] - a[2]) * i) / n, cell = cellAt(room, x, z);
      if (!inRoom(room, cell)) return "There's a wall in its way";
      if (floats(v)) {
        if (waterAt(room, cell) === null) return "There's no water in its way: it floats";
        continue;
      }
      const h = floorUnder(room, x, z), onFloor = walks(v) || goesStraight(v);
      if (onFloor && h === null) return `There's a pit in its way: it ${isProp(v) ? "goes along" : "walks on"} floors`;
      if (onFloor && y !== null && Math.abs(h - y) > (walks(v) ? STEP : 0.5)) {
        return "There's a ledge in its way: it can't climb";
      }
      y = h;
    }
  }
  return null;
}
