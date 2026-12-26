// A Wizrobe's stands (maker/README.md, "The game's own fights"): the places of his room he comes up at, four to seven
// of them, each a cell of a room on a grid or a [x, y, z]. His own ("stands"), or with none said the four makerkit puts
// round him (parts/boss.py's STANDS). Pure functions on the room's JSON; they're drawn and dragged by wires/path.js.
//
//   standsOf(room, v)     a boss's, as they are ([]: his room hasn't the floor for four round him); null: he has none
//   spread(room, n, has)  `n` spots of a room for them, as far from each other (and from those it `has`) as can be, or
//                         null where the room hasn't so many
//   standsTo(room, v, n)  his with `n` of them: more put where there's most room, or the last taken away; or null
//   withStand(room, v)    his with one more, or null
//   withoutStand(room, v, k)  his without the k-th (1: the first), or null
import { brushParts, cellMiddle, gridOf, isCell, letterAt } from "../rooms/model.js";
import { baseOf, floorUnder, isGrid, pointAt, standsAt } from "../rooms/spots.js";
import { gameFight } from "./fighters.js";

export const LEAST = 4, MOST = 7;
const ROUND_HIM = [[-240, -240], [240, -240], [-240, 240], [240, 240]];
const MARGIN = 40;  // (how far from a wall a stand is)
export const APART = 60;  // (and from another)

const floorAt = (room, x, z) => {
  if (isGrid(room)) return floorUnder(room, x, z);
  const b = room.box, within = (v, p, q) => v >= Math.min(p, q) && v <= Math.max(p, q);
  return within(x, b[0], b[2]) && within(z, b[1], b[3]) ? baseOf(room) : null;
};
const fits = (room, x, z) => [[0, 0], [MARGIN, 0], [-MARGIN, 0], [0, MARGIN], [0, -MARGIN]]
  .every(([dx, dz]) => floorAt(room, x + dx, z + dz) !== null);

function roundHim(room, v) {
  const at = standsAt(room, v);
  for (const near of at ? [1, 0.75, 0.5] : []) {
    const spots = ROUND_HIM.map(([dx, dz]) => [at.x + dx * near, at.z + dz * near]);
    if (spots.every(([x, z]) => fits(room, x, z))) {
      return spots.map(([x, z]) => [x, floorAt(room, x, z), z].map(Math.round));
    }
  }
  return [];
}

export function standsOf(room, v) {
  const fight = v && v.kind === "boss" ? gameFight(v) : null;
  if (!room || !fight || !fight.stands) return null;
  return Array.isArray(v.stands) ? v.stands : roundHim(room, v);
}

// The spots of a room a stand can be: [{spot (as the project has it), x, z}], those with floor all round first choice
function free(room) {
  if (!isGrid(room)) {
    const b = room.box, out = [];
    for (let x = Math.min(b[0], b[2]) + 80; x <= Math.max(b[0], b[2]) - 80; x += 80) {
      for (let z = Math.min(b[1], b[3]) + 80; z <= Math.max(b[1], b[3]) - 80; z += 80) {
        out.push({ spot: [Math.round(x), Math.round(baseOf(room)), Math.round(z)], x, z });
      }
    }
    return out;
  }
  const g = gridOf(room), legend = room.legend || {}, flat = [];
  const open = (c, r) => {
    const ch = letterAt(g.cells, c, r), p = isCell(ch) && legend[ch] !== undefined ? brushParts(legend[ch]) : null;
    return !!p && p.kind === "floor" && p.water === undefined;
  };
  for (let r = 0; r < g.rows; r++) {
    for (let c = 0; c < g.cols; c++) {
      if (!open(c, r)) continue;
      const [x, z] = cellMiddle(g, c, r);
      const inside = [-1, 0, 1].every((i) => [-1, 0, 1].every((j) => open(c + i, r + j)));
      flat.push({ spot: [c, r], x, z, inside });
    }
  }
  return flat;
}

export function spread(room, n, has = []) {
  const all = free(room), inner = all.filter((o) => o.inside !== false);
  const list = inner.length >= n + has.length ? inner : all;
  const taken = has.map((p) => pointAt(room, p)).filter(Boolean).map(([x, , z]) => ({ x, z }));
  const mid = list.reduce((a, o) => [a[0] + o.x / list.length, a[1] + o.z / list.length], [0, 0]);
  const out = [];
  while (out.length < n) {
    const near = (o) => (taken.length ? Math.min(...taken.map((t) => Math.hypot(t.x - o.x, t.z - o.z))) :
      Math.hypot(mid[0] - o.x, mid[1] - o.z));
    const best = list.reduce((a, o) => (!a || near(o) > near(a) + 1e-6 ? o : a), null);
    if (!best || (taken.length && near(best) < APART)) return null;
    taken.push(best);
    out.push(best.spot);
  }
  return out;
}

export function standsTo(room, v, n) {
  const now = standsOf(room, v) || [], to = Math.max(LEAST, Math.min(MOST, n));
  if (to <= now.length) return now.slice(0, to);
  const more = spread(room, to - now.length, now);
  return more && [...now, ...more];
}
export function withStand(room, v) {
  const n = (standsOf(room, v) || []).length;
  return n < MOST ? standsTo(room, v, n + 1) : null;
}
export function withoutStand(room, v, k) {
  const now = standsOf(room, v) || [];
  return now.length > LEAST ? now.filter((p, i) => i !== k - 1) : null;
}
