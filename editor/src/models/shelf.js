// The models themselves, read from the maker's own ROMs in the worker (makerkit/models.py: kit.call("models.model")), and
// drawn by three.js: one asked for at a time, the newest wanted first, the last few kept. Nothing of them leaves the
// browser, nor is it written anywhere.
import * as THREE from "../lib/three.js";
import { kit } from "../kit.js";
import { firstMove, modelOf, readable } from "./catalog.js";
import { modelNode } from "./mesh.js";
import { placed } from "./stand.js";

const KEPT = 90;
const kept = new Map();  // {a model and its look: its node}, the last used last
const asked = new Map();  // {the same: {id, ask, tint, wash, flow, waiting: [{wanted, done}]}}, in the order asked
let busy = false;

// How the project says a look (names), as makerkit's reader takes it (numbers)
function asking(m, look) {
  const l = look || {};
  const out = {};
  const move = l.anim || firstMove(m);
  if (m.anims === "link") out.anim = move;
  else if (m.anims) out.anim = Math.max(0, m.anims.findIndex((a) => a[0] === move));
  if (l.frame) out.frame = l.frame;
  if (m.faces && Array.isArray(l.faces)) {
    out.faces = m.faces.map(([, faces], k) => Math.max(0, faces.findIndex((f) => f[0] === l.faces[k])));
  }
  if (m.paints && Array.isArray(l.paints)) out.paints = l.paints;
  for (const k of ["wears", "prim", "env", "flat", "cloud", "combine", "lod", "act"]) if (l[k]) out[k] = l[k];  // (stand.js's own: no project's)
  if (l.limbs) {  // (its lists by the models' names)
    const list = (a) => (typeof a === "string" ? modelOf(a).at[0] : a);
    out.limbs = Object.fromEntries(Object.entries(l.limbs).map(([n, how]) => [n, { ...how,
      ...(how.draw !== undefined ? { draw: list(how.draw) } : {}),
      ...(how.after ? { after: how.after.map(([a, where, size]) => [list(a), where || null, size || 1]) } : {}) }]));
  }
  return out;
}

async function work() {
  if (busy) return;
  busy = true;
  while (asked.size) {
    const key = [...asked.keys()].pop();
    const it = asked.get(key);
    asked.delete(key);
    const waiting = it.waiting.filter((w) => {
      if (w.wanted()) return true;
      w.done(null);
      return false;
    });
    if (!waiting.length) continue;
    let node = kept.get(key) || null;
    if (!node && readable(it.id)) {
      try {
        const answer = await kit.call("models.model", it.id, it.ask);
        node = modelNode(answer, { tint: it.tint, wash: it.wash, flow: it.flow, tilt: modelOf(it.id).tilt });
        kept.set(key, node);
        while (kept.size > KEPT) {
          const [old, n] = kept.entries().next().value;
          kept.delete(old);
          n.userData.dispose();  // (one still in a view is only sent to its card again)
        }
      } catch (e) {
        console.warn(`the model ${it.id} couldn't be read: ${e.message}`);
      }
    }
    for (const w of waiting) w.done(node);
  }
  busy = false;
}

// A model's node (shared: clone it to put it in a scene), or null: no ROM yet, no such model, or nobody waits for it any
// more (`wanted`, asked as its turn comes)
export function load(id, look = null, wanted = () => true) {
  const m = modelOf(id);
  if (!m || !readable(id)) return Promise.resolve(null);
  const ask = asking(m, look);
  const tint = (look && look.tint) || null, wash = tint ? look.wash ?? 0.5 : 0;
  const flow = (look && look.flow) || null;
  const key = JSON.stringify([id, ask, tint, wash, flow]);
  if (kept.has(key)) {
    const node = kept.get(key);
    kept.delete(key);
    kept.set(key, node);
    return Promise.resolve(node);
  }
  return new Promise((done) => {
    const it = asked.get(key) || { id, ask, tint, wash, flow, waiting: [] };
    it.waiting.push({ wanted, done });
    asked.delete(key);
    asked.set(key, it);
    work();
  });
}

// A piece of scenery (the kit's own, drawn as the rooms' preview draws it: makerkit/preview.py's piece), or null
const pieces = new Map();
export function loadPiece(kind) {
  if (!pieces.has(kind)) {
    pieces.set(kind, kit.call("preview.piece", kind).then((answer) => modelNode(answer), (e) => {
      pieces.delete(kind);
      console.warn(`the piece ${kind} couldn't be drawn: ${e.message}`);
      return null;
    }));
  }
  return pieces.get(kind);
}

// How a look says its animation plays, as the material takes it (rooms/n64.js)
const playOf = (look) => {
  const l = look || {};
  return { speed: l.speed ?? 1, once: l.play === "once", hold: l.play === "hold" };
};

// What a thing stands as (stand.js), for the 3D view: a node of its own at the world's size, or null
export async function bodyOf(stand, wanted) {
  const nodes = await Promise.all(stand.parts.map((p) => load(p.id, p.look, wanted)));
  if (nodes.some((n) => !n)) return null;
  const body = new THREE.Group();
  stand.parts.forEach((p, k) => {
    let node = placed(nodes[k].clone(), p.faces ? { ...p, turn: null } : p, modelOf(p.id).scale);
    if (p.faces && p.turn) {  // (turned to the eye from where its own turn leaves it)
      const eye = new THREE.Group(), turned = placed(nodes[k].clone(), { ...p, at: null }, modelOf(p.id).scale);
      eye.position.copy(node.position);
      node = eye.add(turned);
    }
    const play = playOf(p.look);
    node.traverse((o) => { if (o.isMesh) o.userData.play = play; });
    if (p.faces) node.userData.faces = true;
    if (nodes[k].userData.moves && !play.hold || (p.look && p.look.flow)) body.userData.moves = true;
    body.add(node);
  });
  body.scale.set(...stand.scale);
  body.rotation.set(stand.lean[0] * Math.PI / 180, 0, stand.lean[1] * Math.PI / 180, "YXZ");
  return body;
}
