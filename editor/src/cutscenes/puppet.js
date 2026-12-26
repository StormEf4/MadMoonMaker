// The puppet studio's model (README.md, "Puppets"): a stop motion clip's pictures as makerkit reads them
// (makerkit/parts/cutscenes.py's PICTURE), with no DOM: which picture is on when, every doll in it (its place, its way,
// its lift, its bends), a doll taken hold of by a hand, a foot, its head or its body and moved like a real one (the
// rest of it following: the arms and legs worked out from where their ends are pulled), one doll's stance part way to
// another's, and the pictures its helpers make (a ready move acted out, steps to a spot, the ones between two).
// A doll: {pos: [x, y, z], yaw: degrees, lift, bends: {joint: [a, b, c]}}, a picture {hold, dolls: {who: doll}}.
import * as THREE from "../lib/three.js";
import { BODY, HEIGHTS, JOINT_IDS, ORDER, bendFromTurn, bendOf, flipped, poseAt, travelAt, turnFromBend } from "./rig.js";

const FPS = 20;
const arr = (v) => (Array.isArray(v) ? v : []);
const obj = (v) => (v && typeof v === "object" && !Array.isArray(v) ? v : {});
const num = (v, d) => (typeof v === "number" && isFinite(v) ? v : d);
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
const RAD = Math.PI / 180;
const V = (a) => new THREE.Vector3(a[0], a[1], a[2]);
export const BODY_HEIGHT = 66;  // the mannequin's own height at rest (rig.js's BODY)

// How long each picture is held, in the game's frames, from the choppiest: [frames, words, tip]
export const PACES = [
  [5, "Very jumpy", "4 pictures a second"], [4, "Jumpy", "5 pictures a second"],
  [3, "Classic", "About 7 pictures a second: the usual stop motion look"],
  [2, "Smooth", "10 pictures a second"], [1, "Silky", "20 pictures a second: as smooth as the game"],
];
export const EACH = 3, EACH_MAX = 20, HOLD_MAX = 40;  // (makerkit's)
export const DOLLS_MAX = 4;     // people besides Link (the runtime's MOD_MAKER_CAST)

// ------------------------------------------------------------------------------------------------- the film

export const eachOf = (c) => clamp(Math.round(num(obj(c).each, EACH)), 1, EACH_MAX);
export const holdOf = (pic) => clamp(Math.round(num(obj(pic).hold, 1)), 1, HOLD_MAX);
export const dollOf = (d) => {
  const o = obj(d);
  return { pos: arr(o.pos).length === 3 ? o.pos : [0, 0, 0], yaw: num(o.yaw, 0), lift: num(o.lift, 0),
           bends: obj(o.bends) };
};

// Its pictures with every doll in each (one a picture leaves out stays as it was) and when each begins, in seconds
const read = new WeakMap();
export function filmOf(clip) {
  const c = obj(clip);
  if (read.has(c)) return read.get(c);
  const each = eachOf(c) / FPS;
  const pictures = [], starts = [];
  let dolls = {}, t = 0;
  for (const pic of arr(c.pictures)) {
    dolls = { ...dolls };
    for (const [who, d] of Object.entries(obj(obj(pic).dolls))) dolls[who] = dollOf(d);
    pictures.push(dolls);
    starts.push(t);
    t += holdOf(pic) * each;
  }
  const film = { pictures, starts, seconds: Math.round(t * 1000) / 1000 };
  read.set(c, film);
  return film;
}
export const puppetSeconds = (clip) => filmOf(clip).seconds;

// The picture on `t` seconds into it (its first before, its last after)
export function pictureAt(clip, t) {
  const { starts } = filmOf(clip);
  let n = 0;
  while (n < starts.length - 1 && starts[n + 1] <= t + 1e-6) n++;
  return n;
}

// A doll as it's written: whole places, bends to a tenth of a degree, nothing that says nothing
export function writeDoll(d) {
  const out = { pos: d.pos.map((n) => Math.round(n)), yaw: Math.round((((d.yaw % 360) + 540) % 360) - 180) };
  const lift = Math.round(num(d.lift, 0));
  if (lift) out.lift = lift;
  out.bends = {};
  for (const j of JOINT_IDS) {
    const b = bendOf(d.bends, j).map((n) => Math.round(n * 10) / 10 || 0);
    if (b.some((n) => n)) out.bends[j] = b;
  }
  return out;
}
export const sameDoll = (a, b) => !!a && !!b && JSON.stringify(writeDoll(a)) === JSON.stringify(writeDoll(b));

// ------------------------------------------------------------------------------------------------- a doll's body

// Each joint's turn from standing straight, in the doll's own axes (its parents' in it), from its bends, and back
export function turnsOf(bends) {
  const out = {};
  for (const j of ORDER) {
    const own = turnFromBend(j, bendOf(bends, j));
    out[j] = BODY[j].parent ? own.multiply(out[BODY[j].parent]) : own;
  }
  return out;
}
export function bendsOf(turns) {
  const out = {};
  for (const j of ORDER) {
    const own = turns[j].clone();
    if (BODY[j].parent) own.multiply(turns[BODY[j].parent].clone().invert());
    const b = bendFromTurn(j, own);
    if (b.some((n) => Math.abs(n) >= 0.05)) out[j] = b;
  }
  return out;
}

// Where each joint is, and where its part ends (`end:` before its name), in the body's own units
export function places(turns) {
  const at = {};
  for (const j of ORDER) {
    const b = BODY[j], p = b.parent;
    at[j] = p ? V(b.at).sub(V(BODY[p].at)).applyQuaternion(turns[p]).add(at[p]) : V(b.at);
    at["end:" + j] = V(b.end).sub(V(b.at)).applyQuaternion(turns[j]).add(at[j]);
  }
  at.nose = new THREE.Vector3(0, 8, 9).applyQuaternion(turns.head).add(at.head);
  at.crown = new THREE.Vector3(0, 15, 0).applyQuaternion(turns.head).add(at.head);
  return at;
}

export const scaleOf = (look) => (HEIGHTS[look] || BODY_HEIGHT) / BODY_HEIGHT;
// From the body's own units to the world, and back
export function toWorld(doll, scale, v) {
  return v.clone().multiplyScalar(scale).add(new THREE.Vector3(0, doll.lift, 0))
    .applyAxisAngle(new THREE.Vector3(0, 1, 0), doll.yaw * RAD).add(V(doll.pos));
}
export function toBody(doll, scale, v) {
  return v.clone().sub(V(doll.pos)).applyAxisAngle(new THREE.Vector3(0, 1, 0), -doll.yaw * RAD)
    .sub(new THREE.Vector3(0, doll.lift, 0)).divideScalar(scale);
}

// ------------------------------------------------------------------------------------------------- taking hold of it

// What it's held by: [id, words, where it is (a joint, an `end:` of one, or a place of its own), the joint it shows]
export const HANDLES = [
  ["left_hand", "Left hand", "left_wrist", "left_wrist"], ["right_hand", "Right hand", "right_wrist", "right_wrist"],
  ["left_elbow", "Left elbow", "left_elbow", "left_shoulder"],
  ["right_elbow", "Right elbow", "right_elbow", "right_shoulder"],
  ["left_foot", "Left foot", "left_ankle", "left_ankle"], ["right_foot", "Right foot", "right_ankle", "right_ankle"],
  ["left_knee", "Left knee", "left_knee", "left_hip"], ["right_knee", "Right knee", "right_knee", "right_hip"],
  ["head", "Tilt the head", "crown", "head"], ["look", "Turn the head", "nose", "head"],
  ["chest", "Lean the body", "end:chest", "chest"], ["hips", "Raise, lower or shift the body (the feet stay)", "hips", "hips"],
];
export const FLOOR_HANDLES = [["move", "Slide it over the floor"], ["turn", "Turn it round"]];

const LIMBS = {
  left_hand: ["left_shoulder", "left_elbow", "left_wrist"], right_hand: ["right_shoulder", "right_elbow", "right_wrist"],
  left_foot: ["left_hip", "left_knee", "left_ankle"], right_foot: ["right_hip", "right_knee", "right_ankle"],
};
const AIMS = { left_elbow: "left_shoulder", right_elbow: "right_shoulder", left_knee: "left_hip", right_knee: "right_hip",
               chest: "chest" };
const DOWN_LINE = { left_elbow: "left_elbow", right_elbow: "right_elbow", left_knee: "left_knee",
                    right_knee: "right_knee", chest: "end:chest" };

// `turns` with joint `j` (and all it carries) turned by `q`
function carry(turns, j, q) {
  const below = (k) => (k === j ? true : BODY[k].parent ? below(BODY[k].parent) : false);
  for (const k of ORDER) if (below(k)) turns[k] = q.clone().multiply(turns[k]);
}

// An arm or a leg brought to `target` (the body's units): its upper part and its lower turned the least they can, its
// knee or elbow kept on the side it's bent to (or the way they bend). A hand follows its arm; a foot stays level
function reach(turns, handle, target) {
  const [upper, lower, end] = LIMBS[handle];
  const at = places(turns);
  const leg = handle.endsWith("foot");
  const a = at[upper], b = at[lower], c = at[end];
  const one = a.distanceTo(b), two = b.distanceTo(c);
  const way = target.clone().sub(a);
  const far = clamp(way.length(), Math.abs(one - two) + 0.5, one + two - 0.02);
  if (way.lengthSq() < 1e-6) way.set(0, -1, 0);
  way.normalize();
  const foot = turns[end].clone();
  // The side it's bent to now, or its own way: an elbow back and a little out, a knee forward
  const side = handle.startsWith("left") ? 1 : -1;
  const own = (leg ? new THREE.Vector3(side * 0.08, 0, 1) : new THREE.Vector3(side * 0.5, -0.35, -1))
    .applyQuaternion(turns[leg ? "hips" : "chest"]);
  const pole = b.clone().sub(a);
  const line = c.clone().sub(a).normalize();
  pole.addScaledVector(line, -pole.dot(line));
  if (pole.length() < one * 0.06) pole.copy(own);
  pole.addScaledVector(way, -pole.dot(way));
  if (pole.length() < 1e-3) pole.copy(own).addScaledVector(way, -own.dot(way));
  if (pole.length() < 1e-3) pole.set(0, 0, 1).addScaledVector(way, -way.z);
  pole.normalize();
  const cos = clamp((one * one + far * far - two * two) / (2 * one * far), -1, 1);
  const mid = a.clone().addScaledVector(way, one * cos).addScaledVector(pole, one * Math.sqrt(1 - cos * cos));
  const tip = a.clone().addScaledVector(way, far);
  carry(turns, upper, new THREE.Quaternion().setFromUnitVectors(b.clone().sub(a).normalize(),
                                                                mid.clone().sub(a).normalize()));
  const now = places(turns);
  carry(turns, lower, new THREE.Quaternion().setFromUnitVectors(now[end].clone().sub(now[lower]).normalize(),
                                                                tip.clone().sub(now[lower]).normalize()));
  if (leg) turns[end] = foot;
}

// How far (up, in the body's units) a leg's hip is past where its foot can still be at `target`
const STICK = 12;
function pastReach(turns, handle, target) {
  const [upper, lower, end] = LIMBS[handle];
  const at = places(turns);
  const long = at[upper].distanceTo(at[lower]) + at[lower].distanceTo(at[end]) - 0.02;
  const aside = Math.hypot(at[upper].x - target.x, at[upper].z - target.z);
  return at[upper].y - target.y - Math.sqrt(Math.max(0, long * long - aside * aside));
}

/**
 * A doll with `handle` pulled to `target` (a world place): a new doll. `start` is the doll as it was taken hold of
 * (every pull is worked out from it, so a drag there and back changes nothing), `plant` the feet left where they are
 * as the body moves
 */
export function pull(start, look, handle, target, { plant = true } = {}) {
  const scale = scaleOf(look);
  const doll = { ...start, pos: start.pos.slice(), bends: start.bends };
  if (handle === "move") {
    doll.pos = [target.x, start.pos[1], target.z];
    return doll;
  }
  if (handle === "turn") {
    const dx = target.x - start.pos[0], dz = target.z - start.pos[2];
    if (Math.hypot(dx, dz) > 1) doll.yaw = Math.atan2(dx, dz) / RAD;
    return doll;
  }
  const turns = turnsOf(start.bends);
  if (handle === "hips") {
    const feet = ["left_foot", "right_foot"].map((f) => [f, toWorld(start, scale, places(turns)[LIMBS[f][2]])]);
    const was = toWorld(start, scale, places(turns).hips);
    const floor = (BODY.hips.at[1] - 6) * scale;  // (as low as sitting on the floor)
    doll.lift = Math.max(-floor, start.lift + target.y - was.y);
    doll.pos = [start.pos[0] + target.x - was.x, start.pos[1], start.pos[2] + target.z - was.z];
    // (its feet hold it down till it's pulled well past them: then it's off the ground)
    const over = plant ? Math.max(...feet.map(([f, spot]) => pastReach(turns, f, toBody(doll, scale, spot)))) * scale : 0;
    if (over > 0 && over < STICK) doll.lift -= over;
    if (plant) for (const [f, spot] of feet) reach(turns, f, toBody(doll, scale, spot));
  } else if (LIMBS[handle]) {
    reach(turns, handle, toBody(start, scale, target));
  } else {
    const at = places(turns);
    const to = toBody(start, scale, target);
    const joint = AIMS[handle] || "head";
    const centre = handle === "look" ? at.head.clone().lerp(at.crown, 8 / 15) : at[joint];
    const tip = handle === "look" ? at.nose : handle === "head" ? at.crown : at[DOWN_LINE[handle]];
    const from = tip.clone().sub(centre).normalize(), want = to.sub(centre);
    if (want.lengthSq() < 1e-4) return doll;
    carry(turns, joint, new THREE.Quaternion().setFromUnitVectors(from, want.normalize()));
  }
  doll.bends = bendsOf(turns);
  return doll;
}

// ------------------------------------------------------------------------------------------------- one to another

const nearest = (a, b) => a + ((((b - a) % 360) + 540) % 360) - 180;

// A doll part way (`p`, 0 to 1) from one stance to another: each joint turned the short way on the one it hangs from
export function between(a, b, p) {
  const ta = turnsOf(a.bends), tb = turnsOf(b.bends);
  const out = {};
  for (const j of ORDER) {
    const up = BODY[j].parent;
    const rel = (t) => (up ? t[up].clone().invert().multiply(t[j]) : t[j].clone());
    const q = rel(ta).slerp(rel(tb), p);
    out[j] = up ? out[up].clone().multiply(q) : q;
  }
  const lerp = (x, y) => x + (y - x) * p;
  return { pos: a.pos.map((n, i) => lerp(n, b.pos[i])), yaw: lerp(a.yaw, nearest(a.yaw, b.yaw)),
           lift: lerp(a.lift, b.lift), bends: bendsOf(out) };
}

// The pictures between two (`n` of them), every doll part way
export function inBetweens(from, to, n) {
  const out = [];
  for (let k = 1; k <= n; k++) {
    const dolls = {};
    for (const [who, d] of Object.entries(from)) dolls[who] = to[who] ? between(d, to[who], k / (n + 1)) : d;
    out.push(dolls);
  }
  return out;
}

// Left and right swapped: it leans, turns and looks the other way
export function mirrorBends(bends) {
  const out = {};
  for (const j of JOINT_IDS) {
    const b = bendOf(bends, j);
    if (!b.some((n) => n)) continue;
    if (j.startsWith("left_")) out["right_" + j.slice(5)] = b;
    else if (j.startsWith("right_")) out["left_" + j.slice(6)] = b;
    else out[j] = [b[0], -b[1], -b[2]];
  }
  return out;
}

// ------------------------------------------------------------------------------------------------- acted out

// A ready move (moves.js: keys over seconds) as a doll's stances, one a picture held `each` frames: from how it stands,
// into the move and out of it, moved, spun and flipped from where it is as the move does
export function actedOut(doll, keys, each) {
  const length = keys[keys.length - 1].at;
  const n = Math.max(2, Math.ceil((length * FPS) / each));
  const moved = new Set(keys.flatMap((k) => Object.keys(obj(k.bends))));
  const ease = Math.min(0.3, length / 3);
  const s = Math.sin(doll.yaw * RAD), c = Math.cos(doll.yaw * RAD);
  const out = [];
  for (let k = 1; k <= n; k++) {
    const t = (k / n) * length;
    const pose = poseAt(keys, t), { move, spin, flip } = travelAt(keys, t);
    const w = Math.min(1, t / ease, (length - t) / ease);
    const bends = { ...doll.bends };
    for (const j of moved) bends[j] = bendOf(doll.bends, j).map((v, i) => v * (1 - w) + bendOf(pose, j)[i]);
    out.push({ pos: [doll.pos[0] + c * move[0] + s * move[2], doll.pos[1], doll.pos[2] - s * move[0] + c * move[2]],
               yaw: doll.yaw + spin, lift: doll.lift + move[1], bends: flipped(bends, flip) });
  }
  return out;
}

const STRIDE = 26, WALK = 3.2, RUN = 6;  // a step's length (a body 66 high) and a walk's and a run's units a frame
// Steps to a spot: a doll's stances, one a picture, its arms and legs swinging, standing at the end
export function stepsTo(doll, look, to, each, run = false) {
  const dx = to[0] - doll.pos[0], dz = to[2] - doll.pos[2];
  const far = Math.hypot(dx, dz);
  if (far < 2) return [];
  const yaw = Math.atan2(dx, dz) / RAD;
  const n = clamp(Math.round(far / ((run ? RUN : WALK) * each)), 3, 120);
  const steps = Math.max(1, Math.round(far / (STRIDE * scaleOf(look) * (run ? 1.6 : 1))));
  const big = run ? 1.5 : 1;
  const out = [];
  for (let k = 1; k <= n; k++) {
    const p = k / n;
    const swing = Math.sin(p * steps * Math.PI), rise = Math.cos(p * steps * Math.PI);
    const left = swing * 28 * big, right = -left;
    const knee = (forward, going) => Math.max(4, going * 45 * big + (forward > 0 ? 8 : 0));
    const bends = k === n ? {} : {
      left_hip: [left, 0, 0], right_hip: [right, 0, 0],
      left_knee: [knee(left, rise), 0, 0], right_knee: [knee(right, -rise), 0, 0],
      left_shoulder: [right * 0.9, 4, 0], right_shoulder: [left * 0.9, 4, 0],
      left_elbow: [run ? 70 : 15, 0, 0], right_elbow: [run ? 70 : 15, 0, 0],
      chest: [run ? 14 : 4, 0, swing * 5],
    };
    out.push({ pos: [doll.pos[0] + dx * p, doll.pos[1] + (to[1] - doll.pos[1]) * p, doll.pos[2] + dz * p], yaw,
               lift: k === n ? 0 : -Math.abs(swing) * 3 * big, bends });
  }
  return out;
}

// ------------------------------------------------------------------------------------------------- a picture's thumbnail

// The box round a film's dolls (`only` one of them: the one being moved) as a thumbnail's camera sees it (`way`: the
// degrees it looks from): shared by its pictures, so a doll that walks is seen to
export function frameOf(film, way, looks, only) {
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
  for (const dolls of film.pictures) {
    for (const [who, d] of Object.entries(dolls)) {
      if (only && who !== only && film.pictures.some((p) => p[only])) continue;
      const [x, y] = flat(V(d.pos), way);
      const h = HEIGHTS[looks[who]] || BODY_HEIGHT;
      x0 = Math.min(x0, x - 34);
      x1 = Math.max(x1, x + 34);
      y0 = Math.min(y0, y + Math.min(0, d.lift) - 8);
      y1 = Math.max(y1, y + h + Math.max(0, d.lift) + 14);
    }
  }
  return x0 < x1 ? [x0, y0, x1, y1] : [-50, -10, 50, 90];
}

// A world place on a thumbnail's plane, looked at from `way` and a little above: [across, up, near]
function flat(v, way) {
  const s = Math.sin(way * RAD), c = Math.cos(way * RAD);
  const near = v.x * s + v.z * c;
  return [v.x * c - v.z * s, v.y * 0.96 - near * 0.26, near];
}

const WIDE = { chest: 13, hips: 11, left_hip: 5.5, right_hip: 5.5, left_knee: 5, right_knee: 5, left_shoulder: 4.6,
               right_shoulder: 4.6, left_elbow: 4.2, right_elbow: 4.2, left_wrist: 4, right_wrist: 4, left_ankle: 4,
               right_ankle: 4 };
/**
 * A picture drawn small: its dolls as rounded figures, the farther first. `colours` {link, other, line, floor}
 */
export function drawPicture(canvas, dolls, frame, way, looks, colours) {
  const g = canvas.getContext("2d");
  const w = canvas.width, h = canvas.height;
  g.clearRect(0, 0, w, h);
  const [x0, y0, x1, y1] = frame;
  const zoom = Math.min(w / (x1 - x0), h / (y1 - y0));
  const px = (v) => {
    const [x, y, near] = flat(v, way);
    return [w / 2 + (x - (x0 + x1) / 2) * zoom, h / 2 - (y - (y0 + y1) / 2) * zoom, near];
  };
  g.lineCap = g.lineJoin = "round";
  const list = Object.entries(dolls).sort((a, b) => flat(V(a[1].pos), way)[2] - flat(V(b[1].pos), way)[2]);
  for (const [who, d] of list) {
    const scale = scaleOf(looks[who]);
    const at = places(turnsOf(d.bends));
    const spot = (v) => px(toWorld(d, scale, v));
    const [fx, fy] = px(V(d.pos));
    g.fillStyle = colours.floor;
    g.beginPath();
    g.ellipse(fx, fy, 15 * scale * zoom, 4.5 * scale * zoom, 0, 0, Math.PI * 2);
    g.fill();
    const parts = ORDER.filter((j) => j !== "head").map((j) => [spot(at[j]), spot(at["end:" + j]), WIDE[j]]);
    const head = spot(at.head.clone().lerp(at.crown, 8 / 15)), nose = spot(at.nose);
    parts.sort((a, b) => a[0][2] + a[1][2] - b[0][2] - b[1][2]);
    for (const [colour, extra] of [[colours.line, 2.4], [who === "link" ? colours.link : colours.other, 0]]) {
      g.strokeStyle = g.fillStyle = colour;
      for (const [a, b, wide] of parts) {
        g.lineWidth = Math.max(1.5, wide * scale * zoom) + extra;
        g.beginPath();
        g.moveTo(a[0], a[1]);
        g.lineTo(b[0], b[1] + 0.01);
        g.stroke();
      }
      g.beginPath();
      g.arc(head[0], head[1], 7.4 * scale * zoom + extra / 2, 0, Math.PI * 2);
      g.fill();
    }
    if (nose[2] > head[2]) {  // (it looks our way)
      g.fillStyle = colours.line;
      g.beginPath();
      g.arc(nose[0], nose[1], Math.max(1.2, 1.7 * scale * zoom), 0, Math.PI * 2);
      g.fill();
    }
  }
}
