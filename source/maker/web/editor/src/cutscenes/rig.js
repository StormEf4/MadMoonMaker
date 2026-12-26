// The cutscene maker's rig (README.md, "Cutscenes"): a pose clip's bends of fifteen joints, each three angles about
// the character's own axes (the runtime's pose layer, the kit's mod_pose.h, and makerkit/parts/cutscenes.py's JOINTS
// say what each means), on a mannequin of the maker's own drawn with three.js: the same bends the game lays over Link
// and every look, worked out the same way, so what's posed here is what the game shows. No likeness of anyone: a
// mannequin of plain shapes. And ready poses (one key) a beginner starts from.
import * as THREE from "../lib/three.js";

// The joints (mod_pose.h's MODPOSE_* order), each one's words for its three numbers, a slider's ends
export const JOINTS = [
  ["hips", "Hips (whole body)", ["Lean forward", "Lean to its right", "Turn to its left"]],
  ["chest", "Chest", ["Lean forward", "Lean to its right", "Turn to its left"]],
  ["head", "Head", ["Nod down", "Tilt to its right", "Turn to its left"]],
  ["left_shoulder", "Left shoulder", ["Raise forward", "Raise outward", "Twist outward"]],
  ["left_elbow", "Left elbow", ["Bend", "Swing outward", "Twist outward"]],
  ["left_wrist", "Left wrist", ["Bend up", "Swing outward", "Twist outward"]],
  ["right_shoulder", "Right shoulder", ["Raise forward", "Raise outward", "Twist outward"]],
  ["right_elbow", "Right elbow", ["Bend", "Swing outward", "Twist outward"]],
  ["right_wrist", "Right wrist", ["Bend up", "Swing outward", "Twist outward"]],
  ["left_hip", "Left hip", ["Raise forward", "Raise outward", "Twist outward"]],
  ["left_knee", "Left knee", ["Bend", "Swing outward", "Twist outward"]],
  ["left_ankle", "Left ankle", ["Toes up", "Swing outward", "Twist outward"]],
  ["right_hip", "Right hip", ["Raise forward", "Raise outward", "Twist outward"]],
  ["right_knee", "Right knee", ["Bend", "Swing outward", "Twist outward"]],
  ["right_ankle", "Right ankle", ["Toes up", "Swing outward", "Twist outward"]],
];
export const JOINT_IDS = JOINTS.map((j) => j[0]);
// Those whose first number turns the other way about the character's right-hand axis (makerkit's JOINTS_BACKWARD)
const BACKWARD = new Set(["hips", "chest", "head", "left_knee", "right_knee"]);
const RIGHT_SIDE = new Set(["right_shoulder", "right_elbow", "right_wrist", "right_hip", "right_knee", "right_ankle"]);
// Joints a look hasn't (the runtime's own table: z_en_maker_person.c's rig), so the panel can say so
export const MISSING = {
  woman: ["left_wrist", "right_wrist"],
  old_woman: ["left_hip", "left_knee", "left_ankle", "right_hip", "right_knee", "right_ankle"],
  scholar: ["left_hip", "left_knee", "left_ankle", "right_hip", "right_knee", "right_ankle"],
  deku: ["chest"],
};
// (A person who is one of the game's models: moved, turned and lifted, never bent)
MISSING.model = JOINTS.map((j) => j[0]).filter((j) => j !== "hips");
export const KEY_EASES = [["smooth", "Smooth"], ["linear", "Steady"], ["out", "Slow down"], ["in", "Speed up"],
                          ["step", "Snap"]];

const arr = (v) => (Array.isArray(v) ? v : []);
const obj = (v) => (v && typeof v === "object" && !Array.isArray(v) ? v : {});
const RAD = Math.PI / 180;

// ------------------------------------------------------------------------------------------------- keys and time

export const bendOf = (bends, j) => {
  const b = obj(bends)[j];
  return Array.isArray(b) && b.length === 3 ? b.map((n) => (typeof n === "number" && isFinite(n) ? n : 0)) : [0, 0, 0];
};

function eased(ease, p) {
  if (ease === "linear") return p;
  if (ease === "out") return 1 - (1 - p) * (1 - p);
  if (ease === "in") return p * p;
  return p * p * (3 - 2 * p);
}

// (an angle goes the shorter way round to the next)
const shorter = (d) => ((((d % 360) + 540) % 360) - 180);
// A pose clip's bends `t` seconds into it, its keys eased one into the next (the runtime's EnMakerCutscene_KeyAt)
export function poseAt(keys, t) {
  const ks = arr(keys).filter((k) => k && typeof k === "object");
  if (!ks.length) return {};
  let i = 0;
  while (i < ks.length - 1 && (ks[i + 1].at ?? 0) <= t) i++;
  const from = ks[i], to = ks[i + 1];
  if (!to || t <= (from.at ?? 0) || to.ease === "step") return { ...obj(from.bends) };
  const span = (to.at ?? 0) - (from.at ?? 0);
  const p = span > 0 ? eased(to.ease || "smooth", Math.min(1, (t - (from.at ?? 0)) / span)) : 1;
  const out = {};
  for (const j of JOINT_IDS) {
    const a = bendOf(from.bends, j), b = bendOf(to.bends, j);
    if (a.some((n) => n) || b.some((n) => n)) out[j] = a.map((n, k) => n + shorter(b[k] - n) * p);
  }
  return out;
}

// How far a clip's keys have moved, spun and flipped them `t` seconds into it: {move: [left, up, forward], spin, flip}
// (the same keys, eased the same way)
const three = (v) => (Array.isArray(v) && v.length === 3 ? v.map((n) => (typeof n === "number" && isFinite(n) ? n : 0)) :
  [0, 0, 0]);
const travel = (k) => [...three(obj(k).move), obj(k).spin || 0, obj(k).flip || 0];
export const travels = (keys) => arr(keys).some((k) => travel(k).some((n) => n));
export function travelAt(keys, t) {
  const ks = arr(keys).filter((k) => k && typeof k === "object");
  let i = 0;
  while (i < ks.length - 1 && (ks[i + 1].at ?? 0) <= t) i++;
  let now = travel(ks[i]);
  const from = ks[i], to = ks[i + 1];
  if (to && t > (from.at ?? 0) && to.ease !== "step") {
    const span = (to.at ?? 0) - (from.at ?? 0);
    const p = span > 0 ? eased(to.ease || "smooth", Math.min(1, (t - (from.at ?? 0)) / span)) : 1;
    now = travel(to).map((n, k) => now[k] + (n - now[k]) * p);
  }
  return { move: now.slice(0, 3), spin: now[3], flip: now[4] };
}
// A pose with a flip in it: the hips turned that much further forward, all the rest with them
export function flipped(bends, flip) {
  if (!flip) return bends;
  const b = bendOf(bends, "hips");
  return { ...bends, hips: [((((b[0] + flip) % 360) + 540) % 360) - 180, b[1], b[2]] };
}

// ------------------------------------------------------------------------------------------------- the mannequin

// Its joints' places at rest (game units, facing +z, its left +x), each one's parent and where its part ends. Its arms
// and legs hang straight down, as a doll's do in the game (the runtime's MODPOSE_STRAIGHT)
export const BODY = {
  hips: { parent: null, at: [0, 31, 0], end: [0, 35, 0] },
  chest: { parent: "hips", at: [0, 35, 0], end: [0, 51, 0] },
  head: { parent: "chest", at: [0, 52, 0], end: [0, 66, 0] },
  left_shoulder: { parent: "chest", at: [9.5, 49, 0], end: [9.5, 39, 0] },
  left_elbow: { parent: "left_shoulder", at: [9.5, 39, 0], end: [9.5, 30, 0] },
  left_wrist: { parent: "left_elbow", at: [9.5, 30, 0], end: [9.5, 25, 0] },
  left_hip: { parent: "hips", at: [4.5, 30, 0], end: [4.5, 16, 0] },
  left_knee: { parent: "left_hip", at: [4.5, 16, 0], end: [4.5, 3, 0] },
  left_ankle: { parent: "left_knee", at: [4.5, 3, 0], end: [4.5, 0.5, 7] },
};
for (const [k, v] of Object.entries({ ...BODY })) {
  if (k.startsWith("left_")) {
    const m = (p) => [-p[0], p[1], p[2]];
    BODY["right_" + k.slice(5)] = { parent: v.parent && v.parent.startsWith("left_") ? "right_" + v.parent.slice(5) :
                                    v.parent, at: m(v.at), end: m(v.end) };
  }
}
// (parents first)
export const ORDER = JOINT_IDS.slice().sort((a, b) => depth(a) - depth(b));
function depth(j) {
  let n = 0;
  for (let p = BODY[j].parent; p; p = BODY[p].parent) n++;
  return n;
}

const AX = new THREE.Vector3(1, 0, 0), AY = new THREE.Vector3(0, 1, 0), AZ = new THREE.Vector3(0, 0, 1);
/**
 * A joint's bend (the project's three numbers) as a turn about the character's own axes: up (z), then forward (y), then
 * its right-hand axis (x: a hanging part forward), as the runtime's ModPose_Limb builds it
 */
export function turnFromBend(id, [a, b, c]) {
  const side = RIGHT_SIDE.has(id) ? -1 : 1;
  return new THREE.Quaternion().setFromAxisAngle(AY, side * c * RAD)
    .multiply(new THREE.Quaternion().setFromAxisAngle(AZ, side * b * RAD))
    .multiply(new THREE.Quaternion().setFromAxisAngle(AX, (BACKWARD.has(id) ? a : -a) * RAD));
}
/** ... and the bend a turn is */
export function bendFromTurn(id, q) {
  const side = RIGHT_SIDE.has(id) ? -1 : 1;
  const e = new THREE.Euler().setFromQuaternion(q, "YZX");
  return [(BACKWARD.has(id) ? e.x : -e.x) / RAD, (side * e.z) / RAD, (side * e.y) / RAD];
}

const MAT = {};
function material(colour, ghost = 0) {
  const key = `${colour}/${ghost}`;
  if (!MAT[key]) {
    MAT[key] = new THREE.MeshLambertMaterial(ghost ? { color: colour, transparent: true, opacity: ghost,
                                                       depthWrite: false } : { color: colour });
  }
  return MAT[key];
}

/**
 * A mannequin: { root (a Group to put in a scene, at its feet, turned by its yaw), joints {id: Group}, balls {id:
 * Mesh}, pose(bends, lift), setHeight(h), dispose() }. `colours` its body's and its joints' (theme colours from the
 * page), `ghost` how solid it is, for one seen through (0: solid)
 */
export function mannequin({ body = 0xd9c9a3, joint = 0x6b5fa8, picked = 0xf2c14e, ghost = 0 } = {}) {
  const root = new THREE.Group();
  const scaler = new THREE.Group();
  root.add(scaler);
  const joints = {}, balls = {};
  const owned = [];
  const geo = (g) => (owned.push(g), g);
  const ball = geo(new THREE.SphereGeometry(1.8, 12, 8));
  for (const id of ORDER) {
    const b = BODY[id];
    const g = new THREE.Group();
    const pa = b.parent ? BODY[b.parent].at : [0, 0, 0];
    g.position.set(b.at[0] - pa[0], b.at[1] - pa[1], b.at[2] - pa[2]);
    g.userData.joint = id;
    (b.parent ? joints[b.parent] : scaler).add(g);
    joints[id] = g;
    // Its part: a rounded bar from the joint to where it ends (the head a ball, the hips a block)
    const d = new THREE.Vector3(b.end[0] - b.at[0], b.end[1] - b.at[1], b.end[2] - b.at[2]);
    const len = d.length();
    let mesh;
    if (id === "head") {
      mesh = new THREE.Mesh(geo(new THREE.SphereGeometry(7, 18, 12)), material(body, ghost));
      mesh.position.set(0, 8, 0.5);
      const nose = new THREE.Mesh(geo(new THREE.ConeGeometry(1.6, 4, 8).rotateX(Math.PI / 2)), material(joint, ghost));
      nose.position.set(0, 8, 7.5);
      g.add(nose);
    } else if (id === "hips") {
      mesh = new THREE.Mesh(geo(new THREE.BoxGeometry(13, 6, 7)), material(body, ghost));
      mesh.position.set(0, 0, 0);
    } else if (id === "chest") {
      mesh = new THREE.Mesh(geo(new THREE.CylinderGeometry(7.5, 6, len, 14)), material(body, ghost));
      mesh.position.set(0, len / 2, 0);
    } else {
      const thick = id.includes("ankle") ? 1.6 : id.includes("wrist") ? 1.4 : id.includes("hip") || id.includes("knee") ?
        2.6 : 2.0;
      mesh = new THREE.Mesh(geo(new THREE.CylinderGeometry(thick, thick * 0.85, len, 10)), material(body, ghost));
      mesh.position.copy(d.clone().multiplyScalar(0.5));
      mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.clone().normalize());
    }
    mesh.userData.joint = id;
    g.add(mesh);
    const knob = new THREE.Mesh(ball, material(joint, ghost));
    knob.userData.joint = id;
    knob.userData.knob = true;
    g.add(knob);
    balls[id] = knob;
  }
  const rest = {};
  for (const id of JOINT_IDS) rest[id] = joints[id].quaternion.clone();

  const w = new THREE.Quaternion(), pw = new THREE.Quaternion();
  return {
    root, joints, balls,
    /** Its bends (the project's numbers, by joint), laid as the game lays them: about its own axes, parents first */
    pose(bends, lift = 0) {
      scaler.position.y = lift;
      for (const id of JOINT_IDS) joints[id].quaternion.copy(rest[id]);
      root.updateMatrixWorld(true);
      for (const id of ORDER) {
        const bend = bendOf(bends, id);
        if (bend.every((n) => !n)) continue;
        // The bend in the character's axes, in the world: turned by the mannequin's own yaw
        w.copy(turnFromBend(id, bend));
        const yaw = new THREE.Quaternion();
        root.getWorldQuaternion(yaw);
        w.premultiply(yaw).multiply(yaw.clone().invert());
        // ... carried into the parent's frame: local = parent^-1 * world bend * parent * local
        joints[id].parent.getWorldQuaternion(pw);
        joints[id].quaternion.premultiply(pw.clone().invert().multiply(w).multiply(pw));
        joints[id].updateMatrixWorld(true);
      }
    },
    /** Its height in game units (66 at rest: a person's look is taller than Link) */
    setHeight(h) {
      scaler.scale.setScalar(h / 66);
    },
    pick(id) {
      for (const [k, m] of Object.entries(balls)) m.material = material(k === id ? picked : joint, ghost);
    },
    dispose() {
      for (const g of owned) g.dispose();
    },
  };
}

// How tall each one's mannequin stands (game units): Link's, and each look's roughly (its eyes over its feet)
export const HEIGHTS = { link: 58, man: 74, woman: 70, child: 50, old_woman: 64, goron: 88, zora: 76, deku: 44,
                         scholar: 66 };

// ------------------------------------------------------------------------------------------------- the library

// Poses: one key's bends (moves.js has the moves: keys over time)
const P = (o) => o;
export const POSES = [
  ["arms_up", "Arms up", P({ left_shoulder: [0, 165, 0], right_shoulder: [0, 165, 0] })],
  ["point", "Point", P({ right_shoulder: [85, 5, 0], right_elbow: [5, 0, 0], head: [0, 0, -5] })],
  ["reach_out", "Reach out", P({ right_shoulder: [70, 0, 0], left_shoulder: [70, 0, 0], chest: [10, 0, 0] })],
  ["hand_up", "Hand up", P({ right_shoulder: [0, 150, 0], right_elbow: [30, 0, 0] })],
  ["think", "Think", P({ right_shoulder: [35, -10, 0], right_elbow: [125, 0, 0], head: [10, 12, 0],
                         left_shoulder: [25, -15, 0], left_elbow: [80, 0, 0] })],
  ["shrug", "Shrug", P({ left_shoulder: [10, 25, 0], right_shoulder: [10, 25, 0], left_elbow: [75, 30, 0],
                         right_elbow: [75, 30, 0], head: [0, 12, 0] })],
  ["bow_down", "Bow", P({ chest: [50, 0, 0], head: [15, 0, 0], left_shoulder: [25, 0, 0], right_shoulder: [25, 0, 0] })],
  ["fists_up", "Fists up", P({ left_shoulder: [45, 20, 0], right_shoulder: [45, 20, 0], left_elbow: [115, 0, 0],
                               right_elbow: [115, 0, 0], chest: [8, 0, 0] })],
  ["scared", "Scared", P({ left_shoulder: [70, 25, 0], right_shoulder: [70, 25, 0], left_elbow: [110, 0, 0],
                           right_elbow: [110, 0, 0], chest: [-10, 0, 0], head: [-10, 0, 0] })],
  ["sad", "Sad", P({ head: [35, 0, 0], chest: [15, 0, 0], left_shoulder: [5, -5, 0], right_shoulder: [5, -5, 0] })],
  ["proud", "Proud", P({ chest: [-10, 0, 0], head: [-15, 0, 0], left_shoulder: [-10, 40, 0],
                         right_shoulder: [-10, 40, 0], left_elbow: [90, -40, 0], right_elbow: [90, -40, 0] })],
  ["look_up", "Look up", P({ head: [-35, 0, 0], chest: [-8, 0, 0] })],
  ["look_down", "Look down", P({ head: [35, 0, 0] })],
  ["look_left", "Look left", P({ head: [0, 0, 55] })],
  ["look_right", "Look right", P({ head: [0, 0, -55] })],
  ["lean_in", "Lean in", P({ chest: [25, 0, 0], head: [-10, 0, 0] })],
  ["stretch", "Stretch", P({ left_shoulder: [0, 170, 0], right_shoulder: [0, 170, 0], chest: [-15, 0, 0],
                             head: [-15, 0, 0] })],
  ["facepalm", "Facepalm", P({ right_shoulder: [55, -15, 0], right_elbow: [140, 0, 0], head: [25, 0, 0],
                               chest: [10, 0, 0] })],
  ["step_forward", "Step forward", P({ right_hip: [30, 0, 0], right_knee: [20, 0, 0], left_hip: [-10, 0, 0] })],
  ["salute", "Salute", P({ right_shoulder: [20, 80, 0], right_elbow: [130, 0, 0], chest: [-5, 0, 0] })],
];
