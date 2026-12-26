// Room3D: a scene's rooms as the game will draw them (maker/README.md, "The 3D view"), on three.js. It takes
// makerkit/preview.py's answer (scene()) as plain data and answers through callbacks:
//   preview   scene()'s answer (its bytes as Uint8Arrays); null draws nothing
//   room      a room's index (that room alone), or null (the whole scene)
//   selected  a pointer: its marker is marked (a pointer inside a marker's, one of its fields, is the marker's; a
//             room's pointer, or another inside the room, marks the room)
//   onPick({ptr, type, room, cell, pos})  a click: the marker under the pointer (its pointer and type, its room, its
//             cell or the one under it, the point), else the cell (its room's pointer, type "cell", the room's index,
//             [column, row] or null in a box room, the point), else nothing (all null)
//   onReady(handle)  after each preview is drawn: handle.render(), stats(), scene (a part's own figures go in it),
//             screenOf([x, y, z]) (where a point is on the page), floorAt(room, [column, row]) (the point on a
//             cell's floor), pickAt(x, y) (what a click there picks), pixels() (how much of the view is drawn),
//             selected() (the marked marker's pointer), fit(), marksShown(fn) (only the markers
//             `fn(marker)` says yes to are drawn and picked, till the next preview), bare(yes) (only what the game
//             draws: no marks of the editor's), daytime(n) (an outdoor scene's light: 0 dawn, 1 day, 2 dusk, 3 night),
//             still(yes) (nothing moving); and for building in it (build3d.js): hand(h) (who takes the presses it says
//             yes to, before the camera), groundAt(x, y, room, base) and planeAt(x, y, height) (the room's ground, or
//             a level, under a point of the page), work({...}) (what the hand is doing, drawn), zoomBy(f), watch(fn)
//             (told of each picture), viewKey (another whenever the camera has moved)
// Drawn as the N64 draws them (n64.js): the vertices' colours (their light baked in, or the day's fallen on them) times
// the texture, nothing converted, faces from the front only (G_CULL_BACK: a room seen from outside shows its inside),
// the scene's fog once the eye's in it. The triangles are merged by texture across the rooms drawn, so a scene is a draw
// call a texture. What stands as one of the game's models (a thing by its marker's "item", a way's door, Link where he
// starts) is drawn as it, lit by the scene's light, moving as it does there, its shadow under it, once a part that can
// read them says how (setBodies: src/models/): a plain shape until then, and where there's no ROM to read them from.
// The view orbits (left drag), pans (right drag) and zooms (the wheel, towards the pointer); a click is a press that
// hardly moves. With a hand in it, the right button orbits too (the left one may be the hand's), and pans with Shift.
import { html, useEffect, useRef } from "../lib/html.js";
import * as THREE from "../lib/three.js";
import { TICK, WRAPS, lightOf, n64Material, n64Texture } from "./n64.js";

// Colours are the game's numbers, converted neither on the way in nor out: the output's colour space linear, every
// colour given as linear (rgb), the textures' as none (three's colour management left as it is for the page's others)
const rgb = (hex) => new THREE.Color().setHex(hex, THREE.LinearSRGBColorSpace);
const BACKGROUND = 0x0d1815;  // (theme.css's --stage)
const SELECTED = 0xffe14d;
const ROOM_MARK = 0x9fb4ff;
const COLOURS = {
  spawn: 0x3ddc84, piece: 0xe0c48f, exit: 0xff9f2e,
  way: { door: 0xd99a5b, shutter: 0xa8b4c4, boss: 0xff5a4f, hall: 0x7f8cff, opening: 0x7fe3ff },
  thing: [0xf2c14e, 0x4ea8f2, 0xf25c8a, 0xb48cf2, 0x5cf2b0, 0xf2884e, 0x9ef24e, 0x4ef2f2],
};
const UV_ONE = 32;  // A Vtx's texture coordinate for one texel (s10.5)
const SKIES = [0x8a7f9c, 0x7fa6d8, 0xb56a4c, 0x0b1026];  // an outdoor scene's sky, dawn to night
const calm = () => window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const CLICK = 5;  // px: a press that moves less is a click
const FILLS = 0.92;  // the share of the clear part of the view that a room's fitted to

function thingColour(kind) {
  let h = 0;
  for (const ch of String(kind)) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return COLOURS.thing[h % COLOURS.thing.length];
}

function markerColour(m) {
  if (m.type === "thing") return thingColour(m.kind);
  if (m.type === "way") return COLOURS.way[m.kind] ?? 0xffffff;
  return COLOURS[m.type] ?? 0xffffff;
}

// A GROUP's little-endian int16s and uint8s (the preview's bytes, from the worker or a fixture), read as they are
function int16s(bytes) {
  const v = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const out = new Float32Array(bytes.byteLength >> 1);
  for (let i = 0; i < out.length; i++) out[i] = v.getInt16(2 * i, true);
  return out;
}

// The game's models for what's marked: {of(marker): what it stands as, or null; make(that, wanted): a promise of its node,
// or null; ready(that): whether it can be read yet; onReady(fn): told of a change (answers how to stop)}. What it stands as
// may say how it moves: spin (degrees a frame), faces (a part of it turned to the eye), shadow (its radius, 0 none)
let bodies = null;
const UP = new THREE.Vector3(0, 1, 0);
export const setBodies = (b) => { bodies = b; };

// What a marker with nothing of the game's to show (a rule, a spot) stands as, turned to the eye: (marker, then) answers
// a canvas, or null (a plain shape), and calls `then` when it has changed
let pictures = null;
export const setPictures = (f) => { pictures = f; };
const PICTURED = 64;  // its height, the game's units

// Where a thing's motion has it, `n` frames in (z_en_maker_thing.c's EnMakerThing_Move): [x, y, z] from its spot, its turn
// and its roll (radians)
const SPEEDS = { spin: 0, bob: 0, circle: 0, float: 0x300, slide: 0x180, lift: 0x180, rock: 0x300 };
const RADII = { float: 8, slide: 100, lift: 100, rock: 8 };
export function moved(item, n) {
  const kind = item.motion, angle = (a) => a * Math.PI / 32768;
  const speed = item.speed ?? SPEEDS[kind] ?? 0, radius = item.radius ?? RADII[kind] ?? 0;
  const t = angle(((item.start || 0) * 65536 + speed * n) % 65536), s = Math.sin(t);
  switch (kind) {
    case "spin": return [[0, 0, 0], angle(speed * n), 0];
    case "float": return [[0, radius * s, 0], angle(0x300 * n), 0];
    case "bob": return [[0, radius * s, 0], 0, 0];
    case "circle": return [[radius * s, 0, radius * Math.cos(t)], item.solid === "box" ? 0 : angle(0x400 * n), 0];
    case "slide": {
      const yaw = yawOf(item.yaw);
      return [[radius * s * Math.sin(yaw), 0, radius * s * Math.cos(yaw)], 0, 0];
    }
    case "lift": return [[0, 0.5 * radius * (1 - Math.cos(t)), 0], 0, 0];
    case "rock": return [[0, 0, 0], 0, radius * Math.PI / 180 * s];
    default: return null;
  }
}

const yawOf = (deg) => (deg || 0) * Math.PI / 180;  // (the game's yaw 0 faces +z, 90 +x: three's rotation.y)

// The same of one that goes along a path (a marker's "path": the points from its own place, itself the first): there and
// back, round and round, or there alone, where it breaks. A guard on its beat turns the way it walks
// (z_en_maker_creature.c), at half its speed; one of the game's own things goes as its actor does (its body's `pace`:
// models/stand.js). A ball rolls: the last of what's answered is {way, by, rolls}, the way it goes, how far round it is
// and its radius
const LOOK = 40;  // (frames it looks about at each point: CREATURE_LOOK_FRAMES)
function paceOf(m) {
  const item = m.item;
  if (m.pace !== undefined) return m.pace;
  if (item.kind === "creature") return { speed: (m.speed || 5) / 2, rest: LOOK, turns: true };
  return item.moves === "starts" && item.moves_on !== undefined ? null : { speed: Math.abs(item.speed ?? 40) / 10, rest: 0 };
}
export function along(m, n) {
  const p = m.path, pace = paceOf(m);
  if (!p || p.length < 2 || !pace || !(pace.speed > 0)) return null;
  const { speed, rest, turns, rolls } = pace;
  const stops = m.item.breaks ? p : m.item.round ? [...p, p[0]] : [...p, ...p.slice(0, -1).reverse()];
  const legs = stops.slice(1).map((b, k) => {
    const a = stops[k], d = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], far = Math.hypot(...d);
    return { a, d, far, frames: Math.max(1, Math.ceil(far / speed)), yaw: Math.atan2(d[0], d[2]) };
  });
  let t = n % legs.reduce((s, l) => s + l.frames + rest, 0);
  for (const { a, d, far, frames, yaw } of legs) {
    if (t < frames + rest) {
      const k = Math.min(1, t / frames);
      return [a.map((v, i) => v + d[i] * k), turns ? { to: yaw } : 0, 0, rolls ? { way: yaw, by: (far * k) / rolls, rolls } : null];
    }
    t -= frames + rest;
  }
  return null;
}

// The view: made once a mount, shown each preview
function createView(box, answer) {
  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
  renderer.setPixelRatio(window.devicePixelRatio || 1);
  renderer.setClearColor(rgb(BACKGROUND), 1);
  const canvas = renderer.domElement;
  canvas.style.cssText = "display:block;width:100%;height:100%;outline:none;touch-action:none";
  box.appendChild(canvas);
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(50, 1, 5, 50000);
  camera.position.set(0, 800, 800);
  const { OrbitControls } = THREE;
  const controls = new OrbitControls(camera, canvas);
  controls.zoomToCursor = true;
  const world = new THREE.Group();  // the rooms' meshes
  const marks = new THREE.Group();  // the markers
  const overlay = new THREE.Group();  // what's selected, drawn over everything
  const works = new THREE.Group();  // what a hand building in the view is doing (work)
  scene.add(world, marks, overlay, works);
  const watchers = new Set();
  const raycaster = new THREE.Raycaster();
  let shown = null, room = null, fitKey = null, selectedPtr = null, selectedMark = null, helper = null;
  let undressed = [];  // What waits for the ROM: dress()'s arguments
  const stopWaiting = bodies ? bodies.onReady(() => {
    for (const it of undressed.splice(0)) dress(...it);
  }) : () => {};
  let meshes = [], pickables = [], pieceBoxes = [], owned = [], scrolls = [], frame = 0, start = performance.now();
  let movers = [], signs = [], bared = false, day = 1, stopped = calm(), last = -1;
  const shifts = new Map();  // (a node a hand is moving: how far)

  const shared = {  // (each marker one draw call: a thing's box and its nose, toward its yaw, one geometry)
    spawn: new THREE.ConeGeometry(16, 48, 12).rotateX(Math.PI / 2).translate(0, 22, 6),
    thing: mergeGeometries([new THREE.BoxGeometry(30, 30, 30).translate(0, 15, 0),
                            new THREE.BoxGeometry(8, 8, 14).translate(0, 15, 20)]),
    lock: new THREE.BoxGeometry(18, 18, 18).translate(0, 9, 0),
    piece: new THREE.OctahedronGeometry(16),
    shadow: new THREE.PlaneGeometry(2, 2).rotateX(-Math.PI / 2).translate(0, 1.5, 0),
  };
  const shadowMap = roundShadow();
  const shade = new THREE.MeshBasicMaterial({ map: shadowMap, transparent: true, depthWrite: false, opacity: 0.55,
                                              polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -2 });

  // The game's round shadow, a soft dark disc
  function roundShadow() {
    const n = 32, texels = new Uint8Array(4 * n * n);
    for (let i = 0; i < n * n; i++) {
      const r = Math.hypot(i % n - 15.5, Math.floor(i / n) - 15.5) / 15.5;
      texels[4 * i + 3] = 255 * Math.max(0, Math.min(1, 2.2 * (1 - r)));
    }
    const tex = new THREE.DataTexture(texels, n, n);
    tex.magFilter = tex.minFilter = THREE.LinearFilter;
    tex.needsUpdate = true;
    return tex;
  }

  const seconds = () => (performance.now() - start) / 1000;
  // Everything that moves, where it is `t` seconds in, a frame of the game's at a time
  function at(t) {
    const frames = Math.floor(t / TICK);
    scene.userData.time = t;
    for (const { texture, scroll, width, height } of scrolls) {
      texture.offset.set(-(frames * scroll[0] / 4) / width % 1, -(frames * scroll[1] / 4) / height % 1);
      texture.updateMatrix();
    }
    for (const m of movers) {
      if (m.spin) m.body.rotation.y = frames * m.spin * Math.PI / 180;
      const to = m.path ? along(m, frames) : m.item && moved(m.item, frames);
      if (!to) continue;
      m.node.position.set(m.pos[0] + to[0][0], m.pos[1] + to[0][1], m.pos[2] + to[0][2]);
      if (shifts.has(m.node)) m.node.position.add(shifts.get(m.node));
      m.node.rotation.y = to[1] && typeof to[1] === "object" ? to[1].to : m.yaw + to[1];
      if (to[3]) rolled(m, to[3]);
      else m.body.rotation.z = m.roll + to[2];
      if (m.shadow) m.shadow.position.y = m.shadow.userData.floor - to[0][1];
    }
  }

  // A ball turned about its own middle, as high as it's round, the way it goes
  const ball = new THREE.Vector3(), axis = new THREE.Vector3();
  function rolled({ node, body }, { way, by, rolls }) {
    const a = way - node.rotation.y;
    body.quaternion.setFromAxisAngle(axis.set(Math.cos(a), 0, -Math.sin(a)), by);
    ball.set(0, rolls, 0).applyQuaternion(body.quaternion);
    body.position.set(-ball.x, rolls - ball.y, -ball.z);
  }

  function draw() {
    frame = 0;
    if (!stopped) at(seconds());
    for (const s of signs) {
      s.parent.getWorldQuaternion(s.quaternion).invert();
      s.quaternion.multiply(s.userData.eye.setFromAxisAngle(UP, Math.atan2(camera.position.x - s.userData.at.x,
                                                                            camera.position.z - s.userData.at.z)));
    }
    light();
    renderer.render(scene, camera);
    for (const fn of [...watchers]) fn();
  }
  // The loop while anything moves: a picture for each of the game's frames
  function tick() {
    const n = Math.floor(seconds() / TICK);
    if (n === last || document.hidden) return;
    last = n;
    draw();
  }
  function loop() {
    renderer.setAnimationLoop(!stopped && (scrolls.length || movers.length || moving()) ? tick : null);
  }
  const moving = () => marks.children.some((n) => n.userData.moves);

  // What the scene's lit by: its own light, or the day's at the time chosen, its fog once the eye's in it
  function light() {
    const list = (shown && shown.lights) || [];
    if (!list.length) {
      scene.userData.light = undefined;
      return;
    }
    const b = shown.bounds, p = camera.position;
    const inside = !!b && p.x > b[0] && p.x < b[3] && p.y > b[1] && p.y < b[4] + 200 && p.z > b[2] && p.z < b[5];
    scene.userData.light = lightOf(list.length > 1 ? list[day] : list[0], inside);
  }
  function render() {
    if (!frame) frame = requestAnimationFrame(draw);
  }
  controls.addEventListener("change", render);

  const resize = new ResizeObserver(() => {
    const w = Math.max(1, box.clientWidth), h = Math.max(1, box.clientHeight);
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    draw();
  });
  resize.observe(box);

  function clear() {
    for (const o of owned) o.dispose();
    owned = [];
    unmark();
    work(null);
    world.clear();
    marks.clear();
    meshes = [];
    undressed = [];
    pickables = [];
    pieceBoxes = [];
    scrolls = [];
    movers = [];
    signs = [];
    renderer.setAnimationLoop(null);
  }

  function textures(preview) {
    const out = {};
    for (const [name, t] of Object.entries(preview.textures || {})) {
      const tex = n64Texture(t, WRAPS);
      owned.push(tex);
      out[name] = { tex, width: t.width, height: t.height };
    }
    return out;
  }

  // The rooms' triangles, merged by texture and tint: a mesh each, its triangles' rooms kept for picks
  function rooms(preview) {
    const tex = textures(preview);
    const merged = new Map();
    for (const r of preview.rooms) {
      if (!r.drawn || (room !== null && r.index !== room)) continue;
      for (const g of r.groups) {
        const key = JSON.stringify([g.texture, g.tint, g.scroll]);
        if (!merged.has(key)) merged.set(key, { g, parts: [] });
        merged.get(key).parts.push({ room: r.index, g });
      }
    }
    for (const { g, parts } of merged.values()) {
      const n = parts.reduce((a, p) => a + p.g.count, 0);
      const pos = new Float32Array(3 * n), col = new Uint8Array(4 * n), uv = new Float32Array(2 * n);
      const facing = parts[0].g.normals ? new Int8Array(4 * n) : null;
      const t = g.texture ? tex[g.texture] : null;
      const ranges = [];
      let at = 0;
      for (const p of parts) {
        pos.set(int16s(p.g.positions), 3 * at);
        col.set(p.g.colors, 4 * at);
        if (facing) facing.set(new Int8Array(p.g.normals.slice().buffer), 4 * at);
        if (t) {
          const st = int16s(p.g.uvs);
          for (let i = 0; i < p.g.count; i++) {
            uv[2 * (at + i)] = st[2 * i] / (UV_ONE * t.width);
            uv[2 * (at + i) + 1] = st[2 * i + 1] / (UV_ONE * t.height);
          }
        }
        ranges.push({ start: at / 3, end: (at + p.g.count) / 3, room: p.room });
        at += p.g.count;
      }
      const geo = new THREE.BufferGeometry();
      geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
      geo.setAttribute("color", new THREE.BufferAttribute(col, 4, true));
      if (t) geo.setAttribute("uv", new THREE.BufferAttribute(uv, 2));
      if (facing) geo.setAttribute("facing", new THREE.BufferAttribute(facing, 4, true));
      const tint = g.tint || [255, 255, 255, 255];
      let map = null;
      if (t) {
        map = g.scroll ? t.tex.clone() : t.tex;  // (a scrolling one moves on its own)
        if (g.scroll) {
          map.needsUpdate = true;
          owned.push(map);
          scrolls.push({ texture: map, scroll: g.scroll, width: t.width, height: t.height });
        }
      }
      const see = tint[3] < 255;
      const mat = n64Material({ map, facing: !!facing, base: tint.map((c) => c / 255), blend: see ? "clear" : "solid" });
      const mesh = new THREE.Mesh(geo, mat);
      mesh.userData.ranges = ranges;
      if (see) mesh.renderOrder = 1;  // (after the solid faces, as the game's see-through list)
      owned.push(geo, mat);
      world.add(mesh);
      meshes.push(mesh);
    }
  }

  function material(colour, extra = {}) {
    const m = new THREE.MeshBasicMaterial({ color: rgb(colour), ...extra });
    owned.push(m);
    return m;
  }

  function markers(preview) {
    const mats = new Map();
    const mat = (colour) => {
      if (!mats.has(colour)) mats.set(colour, material(colour));
      return mats.get(colour);
    };
    for (const m of preview.markers) {
      if (room !== null && m.room !== room && !(m.rooms || []).includes(room)) continue;
      const colour = markerColour(m);
      const node = new THREE.Group();
      node.userData.marker = m;
      const [x, y, z] = m.pos;
      if (m.type === "spawn" || m.type === "thing") {
        node.position.set(x, y, z);
        node.rotation.y = yawOf(m.yaw);
        const box = new THREE.Mesh(shared[m.type], mat(colour));
        node.add(box);
        if (m.type === "spawn" || m.item) dress(node, box, m);
        else pictured(node, box, m);
      } else if (m.type === "piece") {
        const b = m.bounds || [x - 20, y, z - 20, x + 20, y + 40, z + 20];
        node.position.set((b[0] + b[3]) / 2, b[4] + 24, (b[2] + b[5]) / 2);
        node.add(mine(new THREE.Mesh(shared.piece, mat(colour))));
        const box3 = new THREE.Box3(new THREE.Vector3(b[0], b[1], b[2]), new THREE.Vector3(b[3], b[4], b[5]));
        pieceBoxes.push({ box: box3, node });
      } else if (m.type === "way") {
        // (through the wall between its rooms' walls, a little proud of both: seen from either room)
        const geo = new THREE.BoxGeometry(m.wide, m.tall, (m.deep ?? 40) + 8).translate(0, m.tall / 2, 0);
        owned.push(geo);
        node.position.set(x, y, z);
        node.rotation.y = yawOf(m.yaw);
        const box = mine(new THREE.Mesh(geo, material(colour, { transparent: true, opacity: 0.45, depthWrite: false })));
        const door = new THREE.Group();
        door.add(box);
        node.add(door);
        if (m.lock) {
          const lock = new THREE.Mesh(shared.lock, mat(m.kind === "boss" ? 0xff3b30 : 0xffd24d));
          lock.position.y = m.tall + 6;
          door.add(mine(lock));
        }
        dress(node, door, m);
      } else if (m.type === "exit") {
        const quads = [];
        for (const [x0, z0, x1, z1, py] of m.pads) {
          const q = new THREE.PlaneGeometry(x1 - x0, z1 - z0).rotateX(-Math.PI / 2).translate((x0 + x1) / 2, py + 2,
                                                                                               (z0 + z1) / 2);
          quads.push(q);
        }
        const geo = quads.length === 1 ? quads[0] : mergeGeometries(quads);
        owned.push(geo, ...quads.filter((q) => q !== geo));
        node.add(mine(new THREE.Mesh(geo, material(colour, {
          transparent: true, opacity: 0.55, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2,
          polygonOffsetUnits: -2,
        }))));
      }
      marks.add(node);
      node.traverse((o) => { if (o.isMesh) pickables.push(o); });
    }
  }

  // How high the floor under a point is (the point, where there's none)
  function floorUnder([x, y, z]) {
    raycaster.set(new THREE.Vector3(x, y + 10, z), new THREE.Vector3(0, -1, 0));
    const hit = raycaster.intersectObjects(meshes, false).find((h) => h.face && h.face.normal.y > 0.5);
    return hit ? hit.point.y : y;
  }

  // How high the water over a marker is, or null: none there
  function waterOver({ room: r, pos: [x, y, z] }) {
    const water = ((shown.rooms[r] || {}).water || []).find((w) => w.y > y && x >= w.box[0] && x <= w.box[2] &&
                                                                    z >= w.box[1] && z <= w.box[3]);
    return water ? water.y : null;
  }

  // A mark of the editor's own, never drawn by the game: hidden while the view's bare
  function mine(o) {
    o.userData.mark = true;
    if (bared) o.visible = false;
    return o;
  }
  function bare(yes) {
    bared = !!yes;
    marks.traverse((o) => { if (o.userData.mark && !o.userData.gone) o.visible = !bared; });
    overlay.visible = !bared;
    render();
  }

  // A marker's box changed for the model it stands as (the box stays, unseen, for a click to find something small)
  async function dress(node, box, m) {
    const stand = bodies && bodies.of(m);
    if (!stand && m.type === "thing" && m.item.kind === "thing" && !m.item.model) {
      dressed(node, box, crystal(m.item), m, { shadow: 20 * (m.item.scale ?? 1) });
      return;
    }
    if (!stand) {
      if (m.type !== "thing" || !pictured(node, box, m)) box.traverse(mine);
      return;
    }
    if (!bodies.ready(stand)) {
      undressed.push([node, box, m]);
      return;
    }
    const here = shown;
    const body = await bodies.make(stand, () => shown === here);
    if (!body || shown !== here || !node.parent) return;
    dressed(node, box, body, m, stand);
  }

  // A picture for a marker's box (setPictures): whether there's one
  function pictured(node, box, m) {
    let map = null;
    const image = pictures && pictures(m, () => {
      if (!map || !node.parent) return;
      map.image = pictures(m);
      map.needsUpdate = true;
      render();
    });
    if (!image) return false;
    map = new THREE.CanvasTexture(image);
    const mat = new THREE.SpriteMaterial({ map, transparent: true, alphaTest: 0.05 }), face = new THREE.Sprite(mat);
    face.scale.set(PICTURED, PICTURED, 1);
    face.position.y = PICTURED * 0.6;
    owned.push(map, mat);
    box.traverse((o) => {
      o.visible = false;
      o.userData.gone = true;
    });
    node.add(mine(face));
    pickables.push(face);
    return true;
  }

  // A thing with no model: the maker's own crystal, its colour lighter above (z_en_maker_thing.c's sDiamondVtx)
  function crystal(item) {
    const points = [[0, 40, 0, 255], [0, -40, 0, 90], [20, 0, 0, 210], [0, 0, 20, 160], [-20, 0, 0, 210], [0, 0, -20, 160]];
    const faces = [0, 3, 2, 0, 4, 3, 0, 5, 4, 0, 2, 5, 1, 2, 3, 1, 3, 4, 1, 4, 5, 1, 5, 2];
    const colour = item.color || [255, 255, 255], geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.Float32BufferAttribute(faces.flatMap((i) => points[i].slice(0, 3)), 3));
    geo.setAttribute("color", new THREE.BufferAttribute(new Uint8Array(faces.flatMap((i) =>
      [...colour.map((c) => c * points[i][3] / 255), 255])), 4, true));
    const mat = n64Material(), body = new THREE.Group();
    body.add(new THREE.Mesh(geo, mat));
    body.scale.setScalar(item.scale ?? 1);
    owned.push(geo, mat);
    return body;
  }

  // A marker's box gone for its body, with its shadow under it and whatever moves it
  function dressed(node, box, body, m, stand) {
    box.traverse((o) => {
      o.visible = false;
      o.userData.gone = true;
    });
    node.add(body);
    if (stand.floats) {
      const top = waterOver(m);
      if (top !== null) {
        body.position.y += top - m.pos[1];
        stand = { ...stand, shadow: 0 };
      }
    }
    let shadow = null;
    if (stand.shadow) {
      shadow = new THREE.Mesh(shared.shadow, shade);
      shadow.scale.set(stand.shadow, 1, stand.shadow);
      shadow.raycast = () => {};
      shadow.userData.floor = shadow.position.y = floorUnder(m.pos) - m.pos[1];
      node.add(shadow);
    }
    body.traverse((o) => {
      if (o.isMesh) pickables.push(o);
      if (o.userData.faces) {
        o.userData.eye = new THREE.Quaternion();
        o.userData.at = o.getWorldPosition(new THREE.Vector3());
        signs.push(o);
      }
    });
    node.userData.moves = body.userData.moves;
    const goes = m.type === "thing" && m.item && (m.item.kind === "thing" ? m.item.motion === "path" : stand.walks || stand.pace);
    const path = goes && Array.isArray(m.path) ? m.path : null;
    const item = path || (m.type === "thing" && m.item && m.item.kind === "thing" && moved(m.item, 0)) ? m.item : null;
    if (stand.spin || item) {
      movers.push({ node, body, item, path, speed: stand.speed, pace: stand.pace, shadow, spin: stand.spin, pos: m.pos, yaw: yawOf(m.yaw),
                    roll: body.rotation.z });
    }
    loop();
    if (selectedMark === node.userData.marker) mark();
    render();
  }

  // Plain triangles of several geometries in one (non-indexed: an exit's pads, a thing's marker)
  function mergeGeometries(list) {
    const parts = list.map((g) => g.toNonIndexed());
    const n = parts.reduce((a, g) => a + g.attributes.position.count, 0);
    const pos = new Float32Array(3 * n);
    let at = 0;
    for (const g of parts) {
      pos.set(g.attributes.position.array, at);
      at += g.attributes.position.array.length;
      g.dispose();
    }
    const out = new THREE.BufferGeometry();
    out.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    return out;
  }

  function unmark() {
    if (helper) {
      overlay.remove(helper);
      helper.geometry.dispose();
      helper.material.dispose();
      helper = null;
    }
    selectedMark = null;
  }

  // What's selected: a box round its marker (a pointer inside a marker's, one of its fields, is the marker's), or round
  // its room (a room's pointer, or one inside it), over everything
  function mark() {
    unmark();
    if (!shown || !selectedPtr) return;
    let box3 = null, node = null;
    for (const n of marks.children) {
      const ptr = n.userData.marker.ptr;
      if ((selectedPtr === ptr || selectedPtr.startsWith(ptr + "/")) &&
          (!node || ptr.length > node.userData.marker.ptr.length)) node = n;
    }
    if (node) {
      selectedMark = node.userData.marker;
      const piece = pieceBoxes.find((p) => p.node === node);
      box3 = new THREE.Box3().setFromObject(node);
      if (piece) box3.union(piece.box);
      box3.expandByScalar(6);
    } else {
      const r = shown.rooms.find((r) => r.bounds && (selectedPtr === r.ptr || selectedPtr.startsWith(r.ptr + "/")));
      if (r && (room === null || r.index === room)) {
        const b = r.bounds;
        box3 = new THREE.Box3(new THREE.Vector3(b[0], b[1], b[2]), new THREE.Vector3(b[3], b[4], b[5]));
      }
    }
    if (!box3) return;
    helper = new THREE.Box3Helper(box3, rgb(node ? SELECTED : ROOM_MARK));
    helper.material.depthTest = false;
    helper.material.transparent = true;
    helper.renderOrder = 2;
    overlay.add(helper);
  }

  function bounds() {
    if (!shown) return null;
    if (room === null) return shown.bounds;
    const r = shown.rooms[room];
    return r ? r.bounds : null;
  }

  // The camera on what's shown: from the south, above (the plan's north up the screen), as near as the room fits in the
  // part of the view that's clear of what stands over it (`clear4`: its left, top, right and bottom, px), and in its
  // middle
  let clear4 = [0, 0, 0, 0];
  function fit() {
    const b = bounds();
    if (!b) return;
    const [w, h] = [Math.max(1, box.clientWidth), Math.max(1, box.clientHeight)], [cl, ct, cr, cb] = clear4;
    const wide = 2 * Math.max(0.3, 1 - (cl + cr) / w), high = 2 * Math.max(0.3, 1 - (ct + cb) / h);  // (of the view's 2 by 2)
    const c = new THREE.Vector3((b[0] + b[3]) / 2, (b[1] + b[4]) / 2, (b[2] + b[5]) / 2);
    const radius = Math.max(100, 0.5 * Math.hypot(b[3] - b[0], b[4] - b[1], b[5] - b[2]));
    const dir = new THREE.Vector3(0.25, 1.15, 1).normalize(), tan = Math.tan((camera.fov * Math.PI / 180) / 2);
    const corners = [];
    for (const x of [b[0], b[3]]) for (const y of [b[1], b[4]]) for (const z of [b[2], b[5]]) {
      // (the corner nearest the camera: its walls aren't drawn, only its floor)
      if (y === b[4] && x === b[3] && z === b[5] && y > b[1]) continue;
      corners.push(new THREE.Vector3(x, y, z));
    }
    let dist = radius / tan;
    camera.near = Math.max(1, dist / 400);
    camera.far = dist * 20 + radius * 4;
    camera.updateProjectionMatrix();
    for (let i = 0; i < 8; i++) {  // (nearer, or away, and across, until its corners fill the clear part)
      camera.position.copy(c).addScaledVector(dir, dist);
      camera.lookAt(c);
      camera.updateMatrixWorld();
      const at = corners.map((p) => p.clone().project(camera));
      const [x0, x1] = [Math.min(...at.map((p) => p.x)), Math.max(...at.map((p) => p.x))];
      const [y0, y1] = [Math.min(...at.map((p) => p.y)), Math.max(...at.map((p) => p.y))];
      const by = [(x0 + x1) / 2 - (cl - cr) / w, (y0 + y1) / 2 - (cb - ct) / h];
      c.addScaledVector(new THREE.Vector3(1, 0, 0).applyQuaternion(camera.quaternion), by[0] * dist * tan * camera.aspect);
      c.addScaledVector(new THREE.Vector3(0, 1, 0).applyQuaternion(camera.quaternion), by[1] * dist * tan);
      dist *= Math.min(1.5, Math.max(0.5, Math.max((x1 - x0) / wide, (y1 - y0) / high) / FILLS));
    }
    camera.position.copy(c).addScaledVector(dir, dist);
    controls.target.copy(c);
    controls.update();
    render();
  }

  function show(preview, roomIndex) {
    clear();
    shown = preview || null;
    room = roomIndex ?? null;
    if (!shown) {
      render();
      return;
    }
    rooms(shown);
    markers(shown);
    mark();
    renderer.setClearColor(rgb(shown.lit ? SKIES[day] : BACKGROUND), 1);
    loop();
    const key = `${shown.scene}|${shown.name}|${room}`;
    if (key !== fitKey) {
      fitKey = key;
      fit();
    }
    draw();
  }

  function select(ptr) {
    selectedPtr = ptr || null;
    mark();
    render();
  }

  // A grid room's cell [column, row] at a point (its plan's: none outside it, or on "." or " ")
  function cellAt(r, x, z) {
    const g = r && r.grid;
    if (!g) return null;
    const c = Math.floor((x - g.origin[0]) / g.cell), w = Math.floor((z - g.origin[1]) / g.cell);
    if (w < 0 || w >= g.rows || c < 0 || c >= g.columns) return null;
    const ch = g.cells[w][c];
    return ch === "." || ch === " " ? null : [c, w];
  }

  // The cell a hit is on: a floor's under the point; a wall's or a cliff's the one it's the side of (behind it), or
  // else the one it faces (a room's outer wall)
  function cellOfHit(r, p, n) {
    if (!n || Math.abs(n.y) > 0.5) return cellAt(r, p.x, p.z);
    return cellAt(r, p.x - 2 * n.x, p.z - 2 * n.z) ?? cellAt(r, p.x + 2 * n.x, p.z + 2 * n.z);
  }

  function roomOfHit(hit) {
    for (const range of hit.object.userData.ranges) {
      if (hit.faceIndex >= range.start && hit.faceIndex < range.end) return range.room;
    }
    return null;
  }

  function ray(clientX, clientY) {
    const rect = canvas.getBoundingClientRect();
    const ndc = new THREE.Vector2(((clientX - rect.left) / rect.width) * 2 - 1,
                                  -((clientY - rect.top) / rect.height) * 2 + 1);
    raycaster.setFromCamera(ndc, camera);
  }

  const point = (p) => [Math.round(p.x), Math.round(p.y), Math.round(p.z)];
  const NOTHING = { ptr: null, type: null, room: null, cell: null, pos: null };

  function pickAt(clientX, clientY) {
    if (!shown) return NOTHING;
    ray(clientX, clientY);
    const hit = raycaster.intersectObjects(meshes, false)[0] || null;
    let best = null;
    for (const h of raycaster.intersectObjects(pickables, false)) {
      let o = h.object;
      while (o && !o.userData.marker) o = o.parent;
      if (o && o.visible) {
        best = { distance: h.distance, node: o, point: h.point };
        break;
      }
    }
    // (scenery is in the room's own mesh: a face of it, never the empty part of the box round it)
    const over = hit && pieceBoxes.filter((p) => p.box.distanceToPoint(hit.point) < 1 &&
      (hit.point.y > p.box.min.y + 1 || Math.abs(hit.face.normal.y) < 0.5));
    if (over && over.length && (!best || hit.distance < best.distance)) {
      const size = (p) => p.box.getSize(new THREE.Vector3()).length();
      best = { distance: hit.distance, node: over.reduce((a, p) => (size(p) < size(a) ? p : a)).node, point: hit.point };
    }
    // A marker hidden behind a room's faces isn't picked (an exit's pad lies just over its floor)
    if (best && (!hit || best.distance <= hit.distance + 8)) {
      const m = best.node.userData.marker;
      const r = shown.rooms[m.room];
      return { ptr: m.ptr, type: m.type, room: m.room, cell: m.cell ?? cellAt(r, best.point.x, best.point.z),
               pos: point(best.point) };
    }
    if (hit) {
      const index = roomOfHit(hit);
      const r = shown.rooms[index];
      return { ptr: r ? r.ptr : null, type: "cell", room: index,
               cell: cellOfHit(r, hit.point, hit.face && hit.face.normal), pos: point(hit.point) };
    }
    return NOTHING;
  }

  // Clicks (a press that hardly moves: a drag orbits)
  let down = null;
  const onDown = (e) => { down = e.button === 0 ? { x: e.clientX, y: e.clientY } : null; };
  const onUp = (e) => {
    if (!down || e.button !== 0) return;
    const moved = Math.hypot(e.clientX - down.x, e.clientY - down.y);
    down = null;
    if (moved < CLICK) answer(pickAt(e.clientX, e.clientY));
  };
  canvas.addEventListener("pointerdown", onDown);
  canvas.addEventListener("pointerup", onUp);

  // ---------------------------------------------------------------------------------------------------------------
  // A hand building in the view (build3d.js): asked first of every press, on the box round the canvas (the camera's
  // controls listen on the canvas itself, so a press the hand takes never reaches them); a second finger down drops what
  // the first was doing and gives both to the camera

  let hand = null, held = null;
  const handDown = (e) => {
    if (e.target !== canvas || e.again) return;
    if (held && e.pointerId !== held.pointerId) {
      const was = held;
      held = null;
      hand.cancel();
      const again = new PointerEvent("pointerdown", { pointerId: was.pointerId, pointerType: was.pointerType, button: 0,
        buttons: 1, clientX: was.clientX, clientY: was.clientY, bubbles: true });
      again.again = true;
      canvas.dispatchEvent(again);
      return;
    }
    if (!hand || e.button !== 0 || e.isPrimary === false || !hand.down(e)) return;
    held = { pointerId: e.pointerId, pointerType: e.pointerType, clientX: e.clientX, clientY: e.clientY };
    canvas.setPointerCapture(e.pointerId);
    e.stopPropagation();
  };
  const handMove = (e) => {
    if (!hand || e.again) return;
    if (held && e.pointerId === held.pointerId) {
      Object.assign(held, { clientX: e.clientX, clientY: e.clientY });
      hand.move(e);
    } else if (!held && e.pointerType !== "touch") hand.over(e.target === canvas && !e.buttons ? e : null);
  };
  const handUp = (e) => {
    if (!hand || !held || e.pointerId !== held.pointerId) return;
    held = null;
    if (e.type === "pointerup") hand.up(e);
    else hand.cancel();
    e.stopPropagation();
  };
  const handGone = () => hand && !held && hand.over(null);
  box.addEventListener("pointerdown", handDown, true);
  box.addEventListener("pointermove", handMove, true);
  box.addEventListener("pointerup", handUp, true);
  box.addEventListener("pointercancel", handUp, true);
  box.addEventListener("pointerleave", handGone);

  // What a hand is doing, drawn: `cells`, its squares ({corners: [[x, y, z] x 4], colour, fill (its opacity)}); `ghost`, a
  // picture standing on a point ({image, at, size}); `moved` ({ptr: [dx, dy, dz]}), the parts drawn off their places;
  // `gone` (a Set of pointers), the parts not drawn. null: nothing
  let working = [], put = new Map(), boxed = null;
  function work(what) {
    for (const o of working) {
      works.remove(o);
      if (o.geometry && !o.isSprite) o.geometry.dispose();
      if (o.material.map) o.material.map.dispose();
      o.material.dispose();
    }
    working = [];
    for (const [node, at] of put) {
      node.position.copy(at);
      node.visible = true;
    }
    put = new Map();
    shifts.clear();
    if (boxed && boxed.of === helper) helper.box.translate(boxed.by.negate());
    boxed = null;
    if (!what) return;
    const add = (o, order) => {
      o.renderOrder = order;
      o.raycast = () => {};
      works.add(o);
      working.push(o);
    };
    const cells = what.cells || [];
    if (cells.length) {
      const pos = [], col = [], edges = [], tone = [];
      for (const { corners: [a, b, c, d], colour, fill = 0.4 } of cells) {
        const k = rgb(colour);
        for (const p of [a, d, c, a, c, b]) {
          pos.push(p[0], p[1] + 2, p[2]);
          col.push(k.r, k.g, k.b, fill);
        }
        for (const [p, q] of [[a, b], [b, c], [c, d], [d, a]]) {
          edges.push(p[0], p[1] + 2, p[2], q[0], q[1] + 2, q[2]);
          tone.push(k.r, k.g, k.b, k.r, k.g, k.b);
        }
      }
      const faces = new THREE.BufferGeometry(), lines = new THREE.BufferGeometry();
      faces.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
      faces.setAttribute("color", new THREE.Float32BufferAttribute(col, 4));
      lines.setAttribute("position", new THREE.Float32BufferAttribute(edges, 3));
      lines.setAttribute("color", new THREE.Float32BufferAttribute(tone, 3));
      add(new THREE.Mesh(faces, new THREE.MeshBasicMaterial({ vertexColors: true, transparent: true, depthTest: false,
                                                             depthWrite: false, side: THREE.DoubleSide })), 3);
      add(new THREE.LineSegments(lines, new THREE.LineBasicMaterial({ vertexColors: true, transparent: true,
                                                                     depthTest: false })), 4);
    }
    if (what.ghost) {
      const { image, at, size } = what.ghost;
      const map = new THREE.CanvasTexture(image);
      const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map, transparent: true, depthTest: false }));
      sprite.scale.set(size, size, 1);
      sprite.position.set(at[0], at[1] + size * 0.55, at[2]);
      add(sprite, 5);
    }
    const nodeOf = (ptr) => marks.children.find((n) => n.userData.marker.ptr === ptr);
    const keep = (node) => {
      if (!put.has(node)) put.set(node, node.position.clone());
      return node;
    };
    for (const [ptr, by] of Object.entries(what.moved || {})) {
      const node = nodeOf(ptr), shift = new THREE.Vector3(...by);
      if (node) {
        keep(node).position.add(shift);
        shifts.set(node, shift);
        if (helper && selectedMark && selectedMark.ptr === ptr) {  // (the box round it goes with it)
          helper.box.translate(shift);
          boxed = { of: helper, by: shift.clone() };
        }
      }
    }
    for (const ptr of what.gone || []) {
      const node = nodeOf(ptr);
      if (node) keep(node).visible = false;
    }
  }

  // The ground of a grid room under a point of the page: {cell, at: [x, y, z]} (a wall's or a cliff's cell is the one
  // it's the side of, solid ones too; past the room's mesh, where the level `base` is met), or a box room's floor
  // ({cell: null, at}); null off the room
  function groundAt(clientX, clientY, index, base = 0) {
    const r = shown && shown.rooms[index];
    if (!r) return null;
    ray(clientX, clientY);
    const hit = raycaster.intersectObjects(meshes, false).find((h) => h.face && roomOfHit(h) === index);
    const g = r.grid;
    if (!g) return hit && Math.abs(hit.face.normal.y) > 0.5 ? { cell: null, at: point(hit.point) } : null;
    const cellOf = (x, z) => {
      const c = [Math.floor((x - g.origin[0]) / g.cell), Math.floor((z - g.origin[1]) / g.cell)];
      return c[0] >= 0 && c[1] >= 0 && c[0] < g.columns && c[1] < g.rows ? c : null;
    };
    if (hit) {
      const n = hit.face.normal, p = hit.point;
      const cell = Math.abs(n.y) > 0.5 ? cellOf(p.x, p.z) : cellOf(p.x - 2 * n.x, p.z - 2 * n.z) ??
        cellOf(p.x + 2 * n.x, p.z + 2 * n.z);
      if (cell) return { cell, at: point(p) };
    }
    const p = planeAt(clientX, clientY, base), cell = p && cellOf(p[0], p[2]);
    return cell ? { cell, at: p } : null;
  }

  // Where a level is met under a point of the page: [x, y, z], or null (looking up from it)
  function planeAt(clientX, clientY, y) {
    ray(clientX, clientY);
    const p = raycaster.ray.intersectPlane(new THREE.Plane(UP, -y), new THREE.Vector3());
    return p ? point(p) : null;
  }

  const handle = {
    canvas, renderer, camera, controls, fit, scene,
    render: draw,
    stats() {
      draw();
      return { calls: renderer.info.render.calls, triangles: renderer.info.render.triangles, meshes: meshes.length,
               markers: marks.children.length };
    },
    screenOf([x, y, z]) {
      const v = new THREE.Vector3(x, y, z).project(camera);
      if (v.z > 1) return null;
      const rect = canvas.getBoundingClientRect();
      return [rect.left + (v.x + 1) / 2 * rect.width, rect.top + (1 - v.y) / 2 * rect.height];
    },
    floorAt(index, [column, row]) {
      const r = shown && shown.rooms[index];
      if (!r || !r.grid) return null;
      const x = r.grid.origin[0] + (column + 0.5) * r.grid.cell, z = r.grid.origin[1] + (row + 0.5) * r.grid.cell;
      raycaster.set(new THREE.Vector3(x, (r.top ?? 0) + 1000, z), new THREE.Vector3(0, -1, 0));
      for (const h of raycaster.intersectObjects(meshes, false)) {
        if (roomOfHit(h) === index && h.face && h.face.normal.y > 0.5) return point(h.point);
      }
      return null;
    },
    pickAt, groundAt, planeAt,
    hand(h) {
      if (held && hand) hand.cancel();
      held = null;
      hand = h;
      const B = THREE.MOUSE, T = THREE.TOUCH;
      controls.mouseButtons = { LEFT: B.ROTATE, MIDDLE: h ? B.PAN : B.DOLLY, RIGHT: h ? B.ROTATE : B.PAN };
      controls.touches = { ONE: T.ROTATE, TWO: h ? T.DOLLY_ROTATE : T.DOLLY_PAN };
      if (!h) {
        work(null);
        canvas.style.cursor = "";
      }
      render();
    },
    // What stands over the view (its left, top, right and bottom, px): a fit keeps clear of it
    keepClear(four) {
      if (four.join() === clear4.join()) return false;
      clear4 = four;
      return true;
    },
    letGo() {  // (Escape: a press the hand has is dropped)
      held = null;
      if (hand) hand.cancel();
    },
    work(what) {
      work(what);
      render();
    },
    // (the camera nearer to what it looks at, or further)
    zoomBy(f) {
      camera.position.sub(controls.target).divideScalar(f).add(controls.target);
      controls.update();
      render();
    },
    watch(fn) {
      watchers.add(fn);
      return () => watchers.delete(fn);
    },
    get viewKey() {
      const p = camera.position, q = camera.quaternion;
      return [p.x, p.y, p.z, q.x, q.y, q.z, q.w, camera.aspect, box.clientWidth, box.clientHeight]
        .map((v) => v.toFixed(3)).join();
    },
    get room() {
      return room;
    },
    pixels() {
      draw();  // (read before the page shows the frame: the drawing buffer isn't kept after)
      const gl = renderer.getContext();
      const w = gl.drawingBufferWidth, h = gl.drawingBufferHeight;
      const px = new Uint8Array(4 * w * h);
      gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px);
      const bgr = [(BACKGROUND >> 16) & 255, (BACKGROUND >> 8) & 255, BACKGROUND & 255];
      let filled = 0;
      const colours = new Set();
      for (let i = 0; i < px.length; i += 4) {
        if (Math.abs(px[i] - bgr[0]) + Math.abs(px[i + 1] - bgr[1]) + Math.abs(px[i + 2] - bgr[2]) > 6) filled++;
        if (colours.size < 4096) colours.add((px[i] << 16) | (px[i + 1] << 8) | px[i + 2]);
      }
      return { width: w, height: h, filled: filled / (w * h), colours: colours.size };
    },
    selected: () => (selectedMark ? selectedMark.ptr : null),
    bare,
    daytime(n) {
      day = n;
      if (shown && shown.lit) renderer.setClearColor(rgb(SKIES[day]), 1);
      render();
    },
    still(yes) {
      stopped = !!yes;
      if (stopped) at(0);
      loop();
      render();
    },
    marksShown(fn) {
      for (const node of marks.children) node.visible = !!fn(node.userData.marker);
    },
  };

  function dispose() {
    shown = null;
    stopWaiting();
    clear();
    resize.disconnect();
    controls.removeEventListener("change", render);
    controls.dispose();
    canvas.removeEventListener("pointerdown", onDown);
    canvas.removeEventListener("pointerup", onUp);
    box.removeEventListener("pointerdown", handDown, true);
    box.removeEventListener("pointermove", handMove, true);
    box.removeEventListener("pointerup", handUp, true);
    box.removeEventListener("pointercancel", handUp, true);
    box.removeEventListener("pointerleave", handGone);
    watchers.clear();
    if (frame) cancelAnimationFrame(frame);
    for (const g of Object.values(shared)) g.dispose();
    shade.dispose();
    shadowMap.dispose();
    renderer.dispose();
    renderer.forceContextLoss();  // (its WebGL context freed now: a browser keeps only so many)
    canvas.remove();
  }

  return { show, select, dispose, handle };
}

export function Room3D({ preview = null, room = null, selected = null, onPick = null, onReady = null }) {
  const box = useRef(null);
  const view = useRef(null);
  const calls = useRef({});
  calls.current = { onPick, onReady };

  useEffect(() => {
    const v = createView(box.current, (pick) => calls.current.onPick && calls.current.onPick(pick));
    view.current = v;
    return () => {
      v.dispose();
      view.current = null;
    };
  }, []);

  useEffect(() => {
    const v = view.current;
    v.show(preview, room);
    v.select(selected);
    if (calls.current.onReady) calls.current.onReady(v.handle);
  }, [preview, room]);

  useEffect(() => {
    view.current.select(selected);
  }, [selected]);

  const style = "position:relative;width:100%;height:100%;min-height:160px;overflow:hidden";
  return html`<div class="room3d" ref=${box} style=${style}></div>`;
}
