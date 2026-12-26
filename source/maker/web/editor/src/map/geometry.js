// The scene's map worked out from the project, as makerkit/rooms.py reads it (maker/README.md, "Rooms on a grid"):
// each room's plan (its cells, their looks and heights, its walls), where two rooms meet (rooms.py's outline and
// shared, ported line for line), where a way stands on their shared wall (rooms.py's Translation.way, without its
// floor checks: the check says those), spawns, things, pieces and exits, the scene's keys and what they open, and the
// edits the map makes (a room moved with its ways following, a way placed between two rooms, a room put beside
// another, a spawn's references kept when one is deleted). Plain functions of the project's values: no store, no DOM.
//
// Units are the game's: x grows east, z south (north is -z, up the map); a yaw is degrees, 0 facing +z, 90 +x.

import { ootLists } from "../manifest.js";
import { shifted, standsAt } from "../rooms/spots.js";

export const EPS = 1e-6;
export const WAY_WALL = 40;          // Two box rooms joined by a door stand this far apart (scenekit.WAY_WALL)
export const DOOR_MARGIN = 10;       // Wall either side of a doorway (rooms.py)
export const DOOR_FLOOR = 70;        // Flat floor this far out from a way's wall, both sides (rooms.py)
export const LINK_PUSH = 37;         // scenekit.LINK_PUSH: walls back to back closer than this push Link through
export const DOORWAYS = { door: [60, 100], shutter: [80, 110], boss: [120, 160] };  // scenekit.DOORWAYS
export const WAYS = { hall: [100, 140], opening: [120, 160] };                     // rooms.py's defaults
export const WAY_WIDE_MAX = { hall: 280, opening: 360 };
export const WAY_KINDS = ["door", "shutter", "boss", "hall", "opening"];
export const KEY_LOCKS = ["door", "shutter", "boss"];                              // scenekit.KEY_LOCKS
export const LOOKS = { floor: [110, 110, 100], wall: [120, 110, 100] };
export const PIT = [10, 8, 8];
export const EXIT = [8, 8, 10];
export const WATER = [60, 110, 170];
const NO_CELL = ". ";

const isNum = (v) => typeof v === "number" && Number.isFinite(v);
const obj = (v) => (v && typeof v === "object" && !Array.isArray(v) ? v : {});
export const arr = (v) => (Array.isArray(v) ? v : []);

// A look's colour, as rooms.py's look_of gives it (a texture alone keeps the default's colour), one of the games' own
// surfaces its mean one: what it's like from afar
const means = new Map();
function meanOf(id) {
  if (!means.size) for (const t of ootLists.textures.list) means.set(t.id, t.mean);
  return means.get(id);
}
export function lookColour(look, fallback) {
  if (Array.isArray(look) && look.length === 3 && look.every(isNum)) return look;
  const o = typeof look === "string" ? { texture: look } : obj(look);
  const mean = typeof o.texture === "string" ? meanOf(o.texture) : undefined;
  const colour = Array.isArray(o.color) && o.color.length === 3 ? o.color : null;
  if (mean) return colour ? mean.map((v, i) => Math.min(255, Math.round((v * colour[i]) / 255))) : mean;
  return colour || fallback;
}
export const lookTexture = (look) => (typeof look === "string" ? look : look && typeof look === "object" &&
  typeof look.texture === "string" ? look.texture : null);

// A legend's brush, read as rooms.py reads it: {kind, y (over the room's floor), y1, dir, water, exit, look, letter}
export function brushOf(b) {
  if (isNum(b)) return { kind: "floor", y: b };
  if (b === "pit") return { kind: "pit", y: 0 };
  const o = obj(b);
  if (o.pit) return { kind: "pit", y: 0 };
  const ramp = "slope" in o ? "slope" : "stairs" in o ? "stairs" : null;
  if (ramp) {
    return { kind: ramp, y: isNum(o.from) ? o.from : 0, y1: isNum(o.to) ? o.to : 0, dir: o[ramp], water: o.water,
             exit: o.exit, look: o.look };
  }
  return { kind: "floor", y: isNum(o.floor) ? o.floor : 0, water: o.water, exit: o.exit, look: o.look };
}

const name = (r, i) => (r && typeof r.name === "string" && r.name ? r.name : `room${i}`);

// A room's plan: {index, name, boxed, base, top, xs, zs (its grid's lines), cells: Map "i,j" -> cell, x0, z0, x1, z1,
// cell (a grid room's side), origin, outline}; null for a room that can't be read
export function roomPlan(room, index) {
  const r = obj(room);
  const base = isNum(r.floor) ? r.floor : 0;
  const top = base + (isNum(r.height) ? r.height : 240);
  const out = { index, name: name(r, index), base, top, desc: r };
  if ("box" in r) {
    const b = r.box;
    if (!Array.isArray(b) || b.length !== 4 || !b.every(isNum)) return null;
    const [x0, x1] = [Math.min(b[0], b[2]), Math.max(b[0], b[2])], [z0, z1] = [Math.min(b[1], b[3]), Math.max(b[1], b[3])];
    if (x1 - x0 < 1 || z1 - z0 < 1) return null;
    const floor = lookColour(r.floor_color, LOOKS.floor);
    Object.assign(out, { boxed: true, xs: [x0, x1], zs: [z0, z1], x0, z0, x1, z1, cell: null, origin: [x0, z0],
                         columns: 1, rows: 1, wall: lookColour(r.wall_color, LOOKS.wall) });
    out.cells = new Map([["0,0", { i: 0, j: 0, kind: "floor", y: base, colour: floor, letter: null }]]);
  } else {
    const rows = r.cells;
    if (!Array.isArray(rows) || !rows.length || !rows.every((s) => typeof s === "string")) return null;
    const at = Array.isArray(r.at) && r.at.length === 2 && r.at.every(isNum) ? r.at : [0, 0];
    const size = Number.isInteger(r.cell) && r.cell >= 1 ? r.cell : 100;
    const width = Math.max(...rows.map((s) => s.length));
    if (!width) return null;
    const legend = obj(r.legend), looks = obj(r.look);
    const floorLook = lookColour(looks.floor, LOOKS.floor);
    const cells = new Map();
    rows.forEach((row, j) => [...row].forEach((ch, i) => {
      if (NO_CELL.includes(ch)) return;
      const b = brushOf(legend[ch]);
      const colour = b.kind === "pit" ? PIT : b.exit !== undefined && b.look === undefined ? EXIT :
        lookColour(b.look, floorLook);
      cells.set(i + "," + j, { i, j, letter: ch, known: ch in legend, kind: b.kind, y: base + (b.y || 0),
                               y1: b.y1 !== undefined ? base + b.y1 : undefined, dir: b.dir,
                               water: isNum(b.water) ? base + b.water : null, exit: b.exit, colour });
    }));
    if (!cells.size) return null;
    Object.assign(out, { boxed: false, cell: size, origin: at, columns: width, rows: rows.length,
                         xs: Array.from({ length: width + 1 }, (_, i) => at[0] + i * size),
                         zs: Array.from({ length: rows.length + 1 }, (_, j) => at[1] + j * size),
                         x0: at[0], z0: at[1], x1: at[0] + width * size, z1: at[1] + rows.length * size,
                         wall: lookColour(looks.wall, LOOKS.wall), cells });
  }
  out.outline = outline(out);
  return out;
}

export const cellAt = (p, i, j) => (i >= 0 && j >= 0 && i < p.xs.length - 1 && j < p.zs.length - 1 ?
  p.cells.get(i + "," + j) || null : null);

// The cell (i, j) of a plan at a point, or null (an edge is on both: rooms.py's Grid.find takes the first)
export function findCell(p, x, z) {
  let i = -1, j = -1;
  for (let k = 0; k < p.xs.length - 1; k++) if (p.xs[k] - EPS <= x && x <= p.xs[k + 1] + EPS) { i = k; break; }
  for (let k = 0; k < p.zs.length - 1; k++) if (p.zs[k] - EPS <= z && z <= p.zs[k + 1] + EPS) { j = k; break; }
  return i < 0 || j < 0 ? null : [i, j];
}

// rooms.py's Translation.outline: [(axis, at, u0, u1, facing into the room, [i, j])] of each cell edge with no cell
// of the room beyond it
export function outline(p) {
  const out = [];
  for (const c of p.cells.values()) {
    const x0 = p.xs[c.i], x1 = p.xs[c.i + 1], z0 = p.zs[c.j], z1 = p.zs[c.j + 1];
    if (!cellAt(p, c.i - 1, c.j)) out.push([0, x0, z0, z1, 1, [c.i, c.j]]);
    if (!cellAt(p, c.i + 1, c.j)) out.push([0, x1, z0, z1, -1, [c.i, c.j]]);
    if (!cellAt(p, c.i, c.j - 1)) out.push([2, z0, x0, x1, 1, [c.i, c.j]]);
    if (!cellAt(p, c.i, c.j + 1)) out.push([2, z1, x0, x1, -1, [c.i, c.j]]);
  }
  return out;
}

const cmp = (a, b) => {
  for (let k = 0; k < a.length; k++) if (a[k] !== b[k]) return a[k] < b[k] ? -1 : 1;
  return 0;
};

// rooms.py's Translation.shared: where rooms a and b meet, their outlines' edges on one plane `gap` apart, facing away
// from each other, joined into runs along each plane: [[axis, plane, u0, u1, a's side's facing]]
export function shared(a, b, gap = 0) {
  const out = [];
  for (const [ax, at, u0, u1, fa] of a.outline) {
    for (const [bx, bt, v0, v1, fb] of b.outline) {
      if (ax !== bx || fa !== -fb || Math.abs((at - fa * gap) - bt) > EPS) continue;
      const lo = Math.max(u0, v0), hi = Math.min(u1, v1);
      if (hi - lo > EPS) out.push([ax, at - fa * gap / 2, lo, hi, fa]);
    }
  }
  out.sort(cmp);
  const runs = [];
  for (const s of out) {
    const r = runs[runs.length - 1];
    if (r && r[0] === s[0] && Math.abs(r[1] - s[1]) < EPS && Math.abs(r[3] - s[2]) < EPS && r[4] === s[4]) {
      runs[runs.length - 1] = [s[0], s[1], r[2], s[3], s[4]];
    } else runs.push(s);
  }
  return runs;
}

// Where two rooms meet, as a way between them would: touching, or two box rooms WAY_WALL apart. {runs, gap}
export function meeting(a, b) {
  let runs = shared(a, b, 0), gap = 0;
  if (!runs.length && a.boxed && b.boxed) {
    runs = shared(a, b, WAY_WALL);
    gap = WAY_WALL;
  }
  return { runs, gap };
}

// A room of the scene by a way's or a spawn's name for it (its name, or its index)
export function planNamed(plans, ref) {
  if (typeof ref === "string") return plans.find((p) => p && p.name === ref) || null;
  if (Number.isInteger(ref)) return plans.find((p) => p && p.index === ref) || null;
  return null;
}

export const gapOf = (kind, way = {}) => (DOORWAYS[kind] ? DOORWAYS[kind] :
  [isNum(way.wide) ? way.wide : (WAYS[kind] || WAYS.opening)[0], isNum(way.tall) ? way.tall : (WAYS[kind] || WAYS.opening)[1]]);

// The run nearest a spot [x, z] (rooms.py's measure: off the plane, plus past the run's ends)
function nearestRun(runs, x, z) {
  let best = null, bestD = Infinity;
  for (const s of runs) {
    const off = Math.abs((s[0] === 0 ? x : z) - s[1]);
    const u = s[0] === 0 ? z : x;
    const d = off + Math.max(0, s[2] - u, u - s[3]);
    if (d < bestD) { best = s; bestD = d; }
  }
  return best;
}

// Where a way stands (rooms.py's Translation.way, without its floor checks): {k, kind, a, b (plans), axis, plane, u,
// lo, hi, fa, wide, tall, yaw, pos [x, z], ends [[x, z], [x, z]] (its gap's ends on the wall), ok, why}; or
// {k, kind, a, b, why} when it can't be placed (its rooms unknown, or not meeting)
export function placeWay(plans, way, k = 0) {
  const d = obj(way);
  const kind = WAY_KINDS.includes(d.kind) ? d.kind : d.kind === undefined ? "door" : d.kind;
  const names = Array.isArray(d.rooms) ? d.rooms : [];
  const a = planNamed(plans, names[0]), b = planNamed(plans, names[1]);
  const base = { k, kind, a, b, lock: d.lock, ok: false, way: d };
  if (!a || !b) return { ...base, why: "its rooms aren't both rooms of this scene" };
  if (a === b) return { ...base, why: "it joins a room to itself" };
  const { runs, gap } = meeting(a, b);
  if (!runs.length) return { ...base, why: `${a.name} and ${b.name} don't meet: a way stands where they touch` };
  const [wide, tall] = gapOf(kind, d);
  let run, u;
  const at = d.at;
  if (at === undefined || at === null) {
    run = runs.reduce((m, s) => (s[3] - s[2] > m[3] - m[2] ? s : m), runs[0]);
    u = (run[2] + run[3]) / 2;
  } else if (Array.isArray(at) && at.length === 2 && at.every(isNum)) {
    run = nearestRun(runs, at[0], at[1]);
    u = run[0] === 0 ? at[1] : at[0];
  } else if (isNum(at)) {
    run = runs.find((s) => s[2] <= at && at <= s[3]) || null;
    u = at;
    if (!run) {
      run = runs.reduce((m, s) => (Math.abs((s[2] + s[3]) / 2 - at) < Math.abs((m[2] + m[3]) / 2 - at) ? s : m));
      return { ...placed(base, run, u, wide, tall, gap), ok: false, why: `${at} isn't on the rooms' shared wall` };
    }
  } else {
    run = runs[0];
    u = (run[2] + run[3]) / 2;
  }
  const out = placed(base, run, u, wide, tall, gap);
  const fits = run[2] + wide / 2 + DOOR_MARGIN <= u + EPS && u <= run[3] - wide / 2 - DOOR_MARGIN + EPS;
  return fits ? { ...out, ok: true } : { ...out, why: "it's too near the end of the rooms' shared wall" };
}

function placed(base, run, u, wide, tall, gap) {
  const [axis, plane, lo, hi, fa] = run;
  const yaw = axis === 0 ? (fa < 0 ? 90 : 270) : (fa < 0 ? 0 : 180);
  const xz = (uu) => (axis === 0 ? [plane, uu] : [uu, plane]);
  return { ...base, axis, plane, u, lo, hi, fa, wide, tall, gap, yaw, pos: xz(u),
           ends: [xz(u - wide / 2), xz(u + wide / 2)], wall: [xz(lo), xz(hi)] };
}

// A cell's floor where a way's floor would be: {kind, y, water, exit} or null
function floorAt(p, x, z) {
  const ij = findCell(p, x, z);
  const c = ij && cellAt(p, ij[0], ij[1]);
  return c ? c : null;
}

// Whether a way at u on a run has flat, dry, even floor DOOR_FLOOR out on both sides (rooms.py's check, sampled)
export function floorOk(a, b, run, u, wide) {
  const [axis, plane, , , fa] = run;
  const heights = new Set();
  for (const [p, side] of [[a, fa], [b, -fa]]) {
    if (p.boxed) {
      heights.add(Math.round(p.base));
      continue;
    }
    for (const t of [1, DOOR_FLOOR / 2, DOOR_FLOOR]) {
      for (const s of [-wide / 2, 0, wide / 2]) {
        const [x, z] = axis === 0 ? [plane + side * t, u + s] : [u + s, plane + side * t];
        const c = floorAt(p, x, z);
        if (!c || c.kind !== "floor" || c.water !== null || c.exit !== undefined) return false;
        heights.add(Math.round(c.y));
      }
    }
  }
  return heights.size === 1;
}

// The scene's ways placed: [placeWay(...)] in the scene's order
export function placeWays(plans, scene) {
  return arr(obj(scene).doors).map((d, k) => placeWay(plans, d, k));
}

// Every room of the scene: its plan (null where it can't be read)
export const plansOf = (scene) => arr(obj(scene).rooms).map((r, i) => roomPlan(r, i));

// The pairs of rooms that meet (touching, or two box rooms WAY_WALL apart): [{a, b, runs}]
export function meetings(plans) {
  const out = [];
  const ok = plans.filter(Boolean);
  for (let i = 0; i < ok.length; i++) {
    for (let j = i + 1; j < ok.length; j++) {
      if (ok[i].x1 < ok[j].x0 - WAY_WALL || ok[j].x1 < ok[i].x0 - WAY_WALL || ok[i].z1 < ok[j].z0 - WAY_WALL ||
          ok[j].z1 < ok[i].z0 - WAY_WALL) continue;
      const m = meeting(ok[i], ok[j]);
      if (m.runs.length) out.push({ a: ok[i], b: ok[j], runs: m.runs, gap: m.gap });
    }
  }
  return out;
}

// A cell's spot: its middle (y its floor)
export function cellSpot(p, cell) {
  if (!p || !Array.isArray(cell) || p.boxed) return null;
  const [i, j] = cell;
  const c = cellAt(p, i, j);
  return [p.xs[0] + (i + 0.5) * p.cell, c ? c.y : p.base, p.zs[0] + (j + 0.5) * p.cell];
}

// Where a thing, piece or spawn stands: [x, z] from its cell (by the wall it's hung on), its pos or its at
export function spotOf(p, item) {
  const o = obj(item);
  if (Array.isArray(o.cell) && p && !p.boxed) {
    const s = o.on === "wall" ? standsAt(p.desc, o) : cellSpot(p, o.cell);
    return !s ? null : Array.isArray(s) ? [s[0], s[2]] : [s.x, s.z];
  }
  if (Array.isArray(o.pos) && o.pos.length === 3 && isNum(o.pos[0]) && isNum(o.pos[2])) return [o.pos[0], o.pos[2]];
  if (Array.isArray(o.at) && o.at.length === 2 && o.at.every(isNum)) return [o.at[0], o.at[1]];
  return null;
}

// ------------------------------------------------------------------------------------- the edits

const snapTo = (v, step) => Math.round(v / step) * step;

// How far a room moves for a drag of (dx, dz): whole cells of its own (a box room: steps of 20)
export function snapDelta(p, dx, dz) {
  const step = p && !p.boxed ? p.cell : 20;
  return [snapTo(dx, step), snapTo(dz, step)];
}

// A room's value moved by (dx, dz): its "at" (a grid room's) or its "box", and everything in it that stands at a spot of
// the world (a thing's pos, a platform's path, a rule's areas, a piece's, a way out's)
export function movedRoom(room, dx, dz) {
  const r = { ...obj(room) };
  for (const key of ["put", "pieces", "exits"]) if (Array.isArray(r[key])) r[key] = r[key].map((v) => shifted(v, dx, dz));
  if (Array.isArray(r.box) && r.box.length === 4) return { ...r, box: [r.box[0] + dx, r.box[1] + dz, r.box[2] + dx, r.box[3] + dz] };
  const at = Array.isArray(r.at) && r.at.length === 2 ? r.at : [0, 0];
  return { ...r, at: [at[0] + dx, at[1] + dz] };
}

// A way's "at" once one of its rooms has moved by (dx, dz): it moves with that room, kept on the rooms' shared wall
// (clamped inside it) where they still meet. undefined: none (the shared wall's middle, which follows by itself)
export function followAt(way, before, plansAfter, dx, dz) {
  const at = obj(way).at;
  if (at === undefined || at === null || !before || !before.pos) return at;
  const target = [before.pos[0] + dx, before.pos[1] + dz];
  const moved = placeWay(plansAfter, { ...way, at: undefined });
  if (!moved.a || !moved.b || moved.axis === undefined) {
    return Array.isArray(at) ? target.map(Math.round) : Math.round(before.u + (before.axis === 0 ? dz : dx));
  }
  const { runs } = meeting(moved.a, moved.b);
  const run = nearestRun(runs, target[0], target[1]);
  const [wide] = gapOf(moved.kind, way);
  const lo = run[2] + wide / 2 + DOOR_MARGIN, hi = run[3] - wide / 2 - DOOR_MARGIN;
  let u = run[0] === 0 ? target[1] : target[0];
  u = lo <= hi ? Math.max(lo, Math.min(hi, u)) : (run[2] + run[3]) / 2;
  u = Math.round(u);
  if (!Array.isArray(at)) return u;
  return run[0] === 0 ? [Math.round(run[1]), u] : [u, Math.round(run[1])];
}

// The scene with room `index` moved by (dx, dz), each of its ways and its start points following it: the new scene value
export function moveRoomInScene(scene, index, dx, dz) {
  const s = obj(scene);
  const rooms = arr(s.rooms);
  const before = plansOf(s);
  const placedBefore = placeWays(before, s);
  const roomsAfter = rooms.map((r, i) => (i === index ? movedRoom(r, dx, dz) : r));
  const after = roomsAfter.map((r, i) => roomPlan(r, i));
  const me = before[index];
  const doors = arr(s.doors).map((d, k) => {
    const w = placedBefore[k];
    if (!me || !w || (w.a !== me && w.b !== me)) return d;
    const at = followAt(d, w.ok || w.pos ? w : null, after, dx, dz);
    if (at === obj(d).at) return d;
    const out = { ...d };
    if (at === undefined) delete out.at;
    else out.at = at;
    return out;
  });
  const out = { ...s, rooms: roomsAfter };
  if (Array.isArray(s.doors)) out.doors = doors;
  if (Array.isArray(s.spawns)) {
    out.spawns = s.spawns.map((sp) => (planNamed(before, obj(sp).room === undefined ? 0 : obj(sp).room) === me &&
      Array.isArray(obj(sp).pos) ? shifted(sp, dx, dz) : sp));
  }
  return out;
}

// A spot for a new way between two rooms: on their longest shared wall, at the cell nearest its middle whose floor
// is flat and even both sides and clear of the scene's other ways; null where they don't meet
export function newWaySpot(plans, a, b, kind = "door", ways = []) {
  const { runs } = meeting(a, b);
  if (!runs.length) return null;
  const [wide] = gapOf(kind);
  const ordered = runs.slice().sort((r, s) => (s[3] - s[2]) - (r[3] - r[2]));
  for (const run of ordered) {
    const lo = run[2] + wide / 2 + DOOR_MARGIN, hi = run[3] - wide / 2 - DOOR_MARGIN;
    if (lo > hi + EPS) continue;
    const mid = (run[2] + run[3]) / 2;
    const step = Math.min(a.boxed ? 20 : a.cell, b.boxed ? 20 : b.cell) / 2;
    const tries = [mid];
    for (let t = step; mid - t >= lo - EPS || mid + t <= hi + EPS; t += step) tries.push(mid - t, mid + t);
    for (const u of tries) {
      if (u < lo - EPS || u > hi + EPS) continue;
      const clear = ways.every((w) => !w.ok || w.axis !== run[0] || Math.abs(w.plane - run[1]) > EPS ||
        Math.abs(w.u - u) >= (w.wide + wide) / 2 + 2 * DOOR_MARGIN);
      if (clear && floorOk(a, b, run, u, wide)) return { run, u, middle: Math.abs(u - mid) < EPS && run === ordered[0] };
    }
  }
  const run = ordered[0];
  return { run, u: (run[2] + run[3]) / 2, middle: true, unsure: true };
}

// A way between rooms a and b at a spot (newWaySpot's): its value
export function wayValue(kind, a, b, spot) {
  const out = { kind, rooms: [a.name, b.name] };
  if (spot && !spot.middle) {
    const [axis, plane] = spot.run;
    out.at = axis === 0 ? [Math.round(plane), Math.round(spot.u)] : [Math.round(spot.u), Math.round(plane)];
  }
  return out;
}

// A small grid room beside room `p`: on its first free side (east, south, west, north) clear of every other room by a
// cell, its grid lined up with p's, its floor and walls p's; and the spot for a door between them. {room, side, spot}
export function roomBeside(plans, p, roomName, size = 4) {
  const cell = p.boxed ? 100 : p.cell;
  const w = size * cell, h = size * cell;
  const midX = snapTo((p.x0 + p.x1) / 2 - w / 2 - (p.boxed ? 0 : p.x0), cell) + (p.boxed ? 0 : p.x0);
  const midZ = snapTo((p.z0 + p.z1) / 2 - h / 2 - (p.boxed ? 0 : p.z0), cell) + (p.boxed ? 0 : p.z0);
  const sides = [["east", p.x1, midZ], ["south", midX, p.z1], ["west", p.x0 - w, midZ], ["north", midX, p.z0 - h]];
  const others = plans.filter((o) => o && o.index !== p.index);
  let first = null;
  for (const [side, x, z] of sides) {
    const room = { name: roomName, at: [Math.round(x), Math.round(z)], cell, floor: p.base, height: p.top - p.base,
                   cells: Array(size).fill("a".repeat(size)), legend: { a: 0 } };
    const plan = roomPlan(room, plans.length);
    const m = cell;  // (clear of every other room by a cell: never touching one without a way, nor too near)
    const clear = others.every((o) => o.x1 + m <= plan.x0 || plan.x1 + m <= o.x0 || o.z1 + m <= plan.z0 ||
      plan.z1 + m <= o.z0);
    if (!clear || !shared(p, plan, 0).length) continue;
    const spot = newWaySpot([...plans, plan], p, plan, "door", []);
    if (!spot.unsure) return { room, side, spot, plan };
    if (!first) first = { room, side, spot, plan };  // (a side whose floor isn't flat there: only if none is)
  }
  return first;
}

// ------------------------------------------------------------------------------------- what's in the scene

// Spawns: [{k, ptr, room (plan), pos [x, z], yaw, mode, name, cell}]
export function spawnsOf(plans, scene, scenePtr) {
  return arr(obj(scene).spawns).map((s, k) => {
    const o = obj(s);
    const p = planNamed(plans, o.room === undefined ? 0 : o.room);
    return { k, ptr: `${scenePtr}/spawns/${k}`, room: p, pos: spotOf(p, o), yaw: isNum(o.yaw) ? o.yaw : 0,
             mode: o.mode || "walk", name: o.name || null, cell: Array.isArray(o.cell) ? o.cell : null, value: o };
  });
}

// What a room has: things put in it, pieces, exit pads: [{type, kind, ptr, pos [x, z], name, ...}]
export function contentsOf(p, scenePtr) {
  const out = [];
  if (!p) return out;
  const r = p.desc, ptr = `${scenePtr}/rooms/${p.index}`;
  arr(r.put).forEach((t, n) => {
    const pos = spotOf(p, t);
    if (pos) out.push({ type: "thing", kind: obj(t).kind || "thing", ptr: `${ptr}/put/${n}`, pos, name: obj(t).name,
                        value: t });
  });
  arr(r.pieces).forEach((t, n) => {
    const pos = spotOf(p, t);
    if (pos) out.push({ type: "piece", kind: obj(t).piece || "piece", ptr: `${ptr}/pieces/${n}`, pos });
  });
  arr(r.exits).forEach((e, n) => {
    const b = obj(e).box;
    if (Array.isArray(b) && b.length === 4 && b.every(isNum)) {
      out.push({ type: "exit", kind: "box", ptr: `${ptr}/exits/${n}`, box: b, to: obj(e).to,
                 pos: [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2] });
    }
  });
  if (!p.boxed) {
    const byLetter = new Map();
    for (const c of p.cells.values()) {
      if (c.exit === undefined) continue;
      if (!byLetter.has(c.letter)) byLetter.set(c.letter, []);
      byLetter.get(c.letter).push(c);
    }
    for (const [letter, cs] of byLetter) {
      const c = cs[0];
      out.push({ type: "exit", kind: "brush", ptr: `${ptr}/legend/${letter.replace(/~/g, "~0").replace(/\//g, "~1")}`,
                 to: c.exit, cells: cs.map((x) => [x.i, x.j]),
                 pos: [p.xs[c.i] + p.cell / 2, p.zs[c.j] + p.cell / 2] });
    }
  }
  return out;
}

// Where an exit leads, in words
export function exitWords(to) {
  if (to === undefined || to === "back") return "back out the way Link came in";
  if (typeof to === "string") return `to the game's ${to.toLowerCase().replace(/_/g, " ")}`;
  const o = obj(to);
  if (typeof o.scene === "string") return `to ${o.scene}, spawn ${isNum(o.spawn) ? o.spawn : 0}`;
  if (typeof o.game === "string") return `to the game's ${o.game.toLowerCase().replace(/_/g, " ")}`;
  return "somewhere";
}

// The scene's keys and what they open (maker/README.md, Puzzles and dungeons: "Small keys and locked doors"): each
// small key (a chest's GI_KEY_SMALL, a pickup's small_key), each boss key (a chest's GI_KEY_BOSS), each way locked by a
// small key and each boss door, and what's wrong in words
export function keysOf(plans, scene, scenePtr) {
  const small = [], boss = [], locked = [], bossDoors = [];
  arr(obj(scene).rooms).forEach((r, i) => arr(obj(r).put).forEach((t, n) => {
    const o = obj(t), ptr = `${scenePtr}/rooms/${i}/put/${n}`, room = name(r, i);
    if (o.kind === "chest" && o.item === "GI_KEY_SMALL") small.push({ ptr, room, what: "chest", value: o });
    else if (o.kind === "pickup" && o.item === "small_key") small.push({ ptr, room, what: "pickup", value: o });
    else if (o.kind === "chest" && o.item === "GI_KEY_BOSS") boss.push({ ptr, room, what: "chest", value: o });
  }));
  arr(obj(scene).doors).forEach((d, k) => {
    const o = obj(d), ptr = `${scenePtr}/doors/${k}`;
    const lock = obj(o.lock);
    const rooms = arr(o.rooms).map((n) => { const p = planNamed(plans, n); return p ? p.name : String(n); });
    if ((o.kind || "door") === "boss") bossDoors.push({ ptr, k, rooms, flag: lock.key, kind: "boss" });
    else if ("key" in lock) locked.push({ ptr, k, rooms, flag: lock.key, kind: o.kind || "door" });
  });
  const notes = [];
  const plural = (n, one, many = one + "s") => `${n} ${n === 1 ? one : many}`;
  if (locked.length > small.length) {
    const short = locked.length - small.length;
    notes.push({ level: "warn", text: `${plural(locked.length, "door")} locked by a small key, but ${small.length ?
      "only " + plural(small.length, "key") : "no key"}: ${short === 1 ? "one of them" : short + " of them"} can't be ` +
      "opened. Put a small key in a chest or on the floor." });
  } else if (small.length > locked.length) {
    const extra = small.length - locked.length;
    notes.push({ level: "warn", text: `${plural(small.length, "small key")} but ${locked.length ? "only " +
      plural(locked.length, "door") : "no door"} locked by one: ${extra === 1 ? "a key opens" : extra + " keys open"} ` +
      "nothing here. Lock a door with a key, or take the key away." });
  } else if (locked.length) {
    notes.push({ level: "ok", text: `Every door locked by a small key has its key (${plural(locked.length, "key")}).` });
  }
  if (bossDoors.length && !boss.length) {
    notes.push({ level: "warn", text: "The boss door has no boss key in this scene: put GI_KEY_BOSS in a chest (an " +
      "ornate one is the game's boss key chest)." });
  } else if (boss.length && !bossDoors.length) {
    notes.push({ level: "warn", text: "The boss key opens nothing here: this scene has no boss door." });
  } else if (boss.length > 1) {
    notes.push({ level: "warn", text: `${boss.length} boss keys: one opens every boss door, and keeps it.` });
  } else if (boss.length) {
    notes.push({ level: "ok", text: "The boss door has its boss key." });
  }
  const flags = new Map();
  for (const d of [...locked, ...bossDoors]) {
    if (!isNum(d.flag)) continue;
    if (!flags.has(d.flag)) flags.set(d.flag, []);
    flags.get(d.flag).push(d);
  }
  for (const [flag, ds] of flags) {
    if (ds.length > 1) {
      notes.push({ level: "warn", text: `${ds.length} locked doors keep switch flag ${flag} to stay open: opening ` +
        "one opens them all. Give each its own number." });
    }
  }
  return { small, boss, locked, bossDoors, notes };
}

// The switch flags the scene's ways already use (their locks'), for a new lock's number
export function usedSwitchFlags(scene) {
  const used = new Set();
  for (const d of arr(obj(scene).doors)) {
    const l = obj(obj(d).lock);
    if (isNum(l.key)) used.add(l.key);
    if (isNum(l.switch)) used.add(l.switch);
  }
  return used;
}

export function freeFlag(used, from = 1) {
  for (let n = from; n < 128; n++) if (!used.has(n)) return n;
  return 0;
}

// ------------------------------------------------------------------------------------- entrances into a scene

// Every entrance of the project that names a scene's spawn: [{ptr (of the entrance value), spawn, what}], the start's,
// the places', the exits' and the exit brushes'
export function entrancesTo(project, sceneName) {
  const out = [];
  const look = (ptr, to, what) => {
    const o = obj(to);
    if (o.scene === sceneName) out.push({ ptr, spawn: isNum(o.spawn) ? o.spawn : 0, what, value: to });
  };
  const p = obj(project);
  look("/start", p.start, "the project's start");
  arr(p.places).forEach((pl, i) => look(`/places/${i}/to`, obj(pl).to, `place ${i + 1}`));
  arr(p.scenes).forEach((s, i) => arr(obj(s).rooms).forEach((r, j) => {
    const sn = obj(s).name || `scene ${i + 1}`, rn = name(r, j);
    arr(obj(r).exits).forEach((e, n) => look(`/scenes/${i}/rooms/${j}/exits/${n}/to`, obj(e).to,
                                             `an exit of ${sn}'s ${rn}`));
    for (const [letter, b] of Object.entries(obj(obj(r).legend))) {
      look(`/scenes/${i}/rooms/${j}/legend/${letter.replace(/~/g, "~0").replace(/\//g, "~1")}/exit`, obj(b).exit,
           `an exit of ${sn}'s ${rn}`);
    }
  }));
  return out;
}
