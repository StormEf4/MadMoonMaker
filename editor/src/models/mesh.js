// One of the game's models as three.js draws it, from makerkit/models.py's answer: its triangles by texture, each way
// the game blends them, lit, sampled and moved as the N64 does it (rooms/n64.js). The colours are the game's numbers,
// converted neither way (room3d.js, "Colours"). A model stands in its own units, turned to stand as the game stands it
// (its catalog's tilt): scale the node by the answer's scale (times the thing's own). It moves in a scene with a time
// (scene.userData.time), as its meshes' userData.play says.
import * as THREE from "../lib/three.js";
import { WRAPS, limbs, n64Material, n64Texture } from "../rooms/n64.js";

const floats = (bytes) => new Float32Array(bytes.slice().buffer);

// `tint` and `wash`: a colour the whole of it is washed with, as the game's actor does it (its fog's colour, by `wash`)
// `flow`: how far its textures move a frame (n64Material's)
export function modelNode(answer, { tint = null, wash = 0, tilt = null, flow = null } = {}) {
  const node = new THREE.Group();
  const stood = new THREE.Group();
  const turn = (tilt || [0, 0, 0]).map((a) => a * Math.PI / 180);
  stood.rotation.set(turn[0], turn[1], turn[2], "YXZ");
  node.add(stood);
  const textures = answer.textures.map((t) => n64Texture(t, WRAPS));
  const moves = answer.moves ? limbs(answer.moves) : null;
  const owned = moves ? [...textures, moves.texture] : [...textures];
  for (const g of answer.groups) {
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(floats(g.positions), 3));
    geo.setAttribute("color", new THREE.BufferAttribute(g.colors, 4, true));
    if (g.normals) geo.setAttribute("facing", new THREE.BufferAttribute(new Int8Array(g.normals.slice().buffer), 4, true));
    if (moves) geo.setAttribute("bone", new THREE.BufferAttribute(g.bones, 1));
    const map = g.texture === null || g.texture === undefined ? null : textures[g.texture];
    const how = g.material ? { material: g.material, textures, flow } : { map };
    if (map) geo.setAttribute("uv", new THREE.BufferAttribute(floats(g.uvs), 2));
    const mat = n64Material({ ...how, facing: !!g.normals, shine: g.shine, moves, sides: g.sides, blend: g.blend,
                              decal: !!g.decal, tint: tint && wash ? [...tint.map((c) => c / 255), wash] : undefined });
    const mesh = new THREE.Mesh(geo, mat);
    mesh.frustumCulled = !moves;  // (its limbs may reach past where they were read)
    if (g.blend === "clear") mesh.renderOrder = 1;
    owned.push(geo, mat);
    stood.add(mesh);
  }
  node.userData.moves = !!moves;
  node.userData.dispose = () => owned.forEach((o) => o.dispose());
  return node;
}

// How much of a model is drawn from a way of looking at it (toward `dir`, from it to the eye): its triangles' area that
// faces there, its two-sided ones' always
function faced(node, dir) {
  let sum = 0;
  const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
  node.traverse((o) => {
    if (!o.isMesh) return;
    const p = o.geometry.attributes.position;
    const local = dir.clone().transformDirection(o.matrixWorld.clone().invert());
    for (let i = 0; i + 2 < p.count; i += 3) {
      a.fromBufferAttribute(p, i);
      b.fromBufferAttribute(p, i + 1).sub(a);
      c.fromBufferAttribute(p, i + 2).sub(a);
      const n = b.cross(c).dot(local);
      sum += o.material.side === THREE.DoubleSide ? Math.abs(n) : Math.max(0, n);
    }
  });
  return sum;
}

// The camera on a model for its picture: from the front, a little above and to the side (from behind where it's only
// drawn from there: a wall's far face), or `turn` round (radians) and `up` above it
export function aim(camera, node, turn = 0.5, up = null) {
  node.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(node, true);
  const size = box.getSize(new THREE.Vector3()), middle = box.getCenter(new THREE.Vector3());
  const flat = size.y < 0.12 * Math.max(size.x, size.z);  // (a floor's piece: seen from higher up)
  const from = (t, high) => new THREE.Vector3(Math.sin(t), high, Math.cos(t)).normalize();
  const high = up !== null ? up : flat ? 1.3 : 0.35;
  const ways = [from(turn, high), from(turn + Math.PI, high), from(turn, -high)];
  const seen = ways.map((w) => faced(node, w));
  const dir = ways[seen[0] >= 0.35 * Math.max(...seen) ? 0 : seen.indexOf(Math.max(...seen))];
  const radius = Math.max(1e-3, 0.5 * size.length());
  camera.position.copy(middle).addScaledVector(dir, 4 * radius);
  camera.up.set(0, 1, 0);
  camera.lookAt(middle);
  camera.updateMatrixWorld();
  let most = 1e-3;
  for (const x of [box.min.x, box.max.x]) for (const y of [box.min.y, box.max.y]) for (const z of [box.min.z, box.max.z]) {
    const v = new THREE.Vector3(x, y, z).applyMatrix4(camera.matrixWorldInverse);
    most = Math.max(most, Math.abs(v.x), Math.abs(v.y));
  }
  most *= 1.04;
  Object.assign(camera, { left: -most, right: most, top: most, bottom: -most, near: 0.01 * radius, far: 8 * radius });
  camera.updateProjectionMatrix();
}
