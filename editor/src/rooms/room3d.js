// Room3D: a scene's rooms as the game will draw them (maker/README.md, "The 3D view"), on three.js. It takes
// makerkit/preview.py's answer (scene()) as plain data and answers through callbacks:
//   preview   scene()'s answer (its bytes as Uint8Arrays); null draws nothing
//   room      a room's index (that room alone), or null (the whole scene)
//   selected  a pointer: its marker is marked (a pointer inside a marker's, one of its fields, is the marker's; a
//             room's pointer, or another inside the room, marks the room)
//   onPick({ptr, type, room, cell, pos})  a click: the marker under the pointer (its pointer and type, its room, its
//             cell or the one under it, the point), else the cell (its room's pointer, type "cell", the room's index,
//             [column, row] or null in a box room, the point), else nothing (all null)
//   onReady(handle)  after each preview is drawn: handle.render(), stats(), screenOf([x, y, z]) (where a point is on
//             the page), floorAt(room, [column, row]) (the point on a cell's floor), pickAt(x, y) (what a click there
//             picks), pixels() (how much of the view is drawn), selected() (the marked marker's pointer), fit()
// Drawn as the N64 draws them: the vertices' colours (their light baked in) times the texture, sampled as each says,
// nothing converted, no light or fog of its own, faces from the front only (G_CULL_BACK: a room seen from outside
// shows its inside). The triangles are merged by texture across the rooms drawn, so a scene is a draw call a texture.
// The view orbits (left drag), pans (right drag) and zooms (the wheel, towards the pointer); a click is a press that
// hardly moves.
import { html, useEffect, useRef } from "../lib/html.js";
import * as THREE from "../lib/three.js";

// Colours are the game's numbers, converted neither on the way in nor out: the output's colour space linear, every
// colour given as linear (rgb), the textures' as none (three's colour management left as it is for the page's others)
const rgb = (hex) => new THREE.Color().setHex(hex, THREE.LinearSRGBColorSpace);
const BACKGROUND = 0x15122b;  // (theme.css's --stage)
const SELECTED = 0xffe14d;
const ROOM_MARK = 0x9fb4ff;
const COLOURS = {
  spawn: 0x3ddc84, piece: 0xe0c48f, exit: 0xff9f2e,
  way: { door: 0xd99a5b, shutter: 0xa8b4c4, boss: 0xff5a4f, hall: 0x7f8cff, opening: 0x7fe3ff },
  thing: [0xf2c14e, 0x4ea8f2, 0xf25c8a, 0xb48cf2, 0x5cf2b0, 0xf2884e, 0x9ef24e, 0x4ef2f2],
};
const WRAPS = { wrap: THREE.RepeatWrapping, mirror: THREE.MirroredRepeatWrapping, clamp: THREE.ClampToEdgeWrapping };
const FILTERS = { bilinear: THREE.LinearFilter, point: THREE.NearestFilter };
const UV_ONE = 32;  // A Vtx's texture coordinate for one texel (s10.5)
const FRAME = 50;  // ms: the game's frame (20 a second), a scrolling texture's step
const CLICK = 5;  // px: a press that moves less is a click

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

const yawOf = (deg) => (deg || 0) * Math.PI / 180;  // (the game's yaw 0 faces +z, 90 +x: three's rotation.y)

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
  scene.add(world, marks, overlay);
  const raycaster = new THREE.Raycaster();
  let shown = null, room = null, fitKey = null, selectedPtr = null, selectedMark = null, helper = null;
  let meshes = [], pickables = [], pieceBoxes = [], owned = [], scrolls = [], frame = 0, start = performance.now();

  const shared = {  // (each marker one draw call: a thing's box and its nose, toward its yaw, one geometry)
    spawn: new THREE.ConeGeometry(16, 48, 12).rotateX(Math.PI / 2).translate(0, 22, 6),
    thing: mergeGeometries([new THREE.BoxGeometry(30, 30, 30).translate(0, 15, 0),
                            new THREE.BoxGeometry(8, 8, 14).translate(0, 15, 20)]),
    lock: new THREE.BoxGeometry(18, 18, 18).translate(0, 9, 0),
    piece: new THREE.OctahedronGeometry(16),
  };

  function draw() {
    frame = 0;
    if (scrolls.length) {
      const frames = (performance.now() - start) / FRAME;
      for (const { texture, scroll, width, height } of scrolls) {
        texture.offset.set(-(frames * scroll[0] / 4) / width % 1, -(frames * scroll[1] / 4) / height % 1);
      }
    }
    renderer.render(scene, camera);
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
    world.clear();
    marks.clear();
    meshes = [];
    pickables = [];
    pieceBoxes = [];
    scrolls = [];
    renderer.setAnimationLoop(null);
  }

  function textures(preview) {
    const out = {};
    for (const [name, t] of Object.entries(preview.textures || {})) {
      const tex = new THREE.DataTexture(t.rgba, t.width, t.height, THREE.RGBAFormat, THREE.UnsignedByteType);
      tex.wrapS = WRAPS[t.wrap[0]] ?? THREE.RepeatWrapping;
      tex.wrapT = WRAPS[t.wrap[1]] ?? THREE.RepeatWrapping;
      tex.magFilter = tex.minFilter = FILTERS[t.filter] ?? THREE.LinearFilter;
      tex.generateMipmaps = false;  // (the rooms' textures have no levels: G_TX_NOLOD)
      tex.needsUpdate = true;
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
      const t = g.texture ? tex[g.texture] : null;
      const ranges = [];
      let at = 0;
      for (const p of parts) {
        pos.set(int16s(p.g.positions), 3 * at);
        col.set(p.g.colors, 4 * at);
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
      const mat = new THREE.MeshBasicMaterial({
        vertexColors: true, map, side: THREE.FrontSide,
        color: new THREE.Color().setRGB(tint[0] / 255, tint[1] / 255, tint[2] / 255, THREE.LinearSRGBColorSpace),
        transparent: see, opacity: tint[3] / 255, depthWrite: !see,
      });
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
        node.add(new THREE.Mesh(shared[m.type], mat(colour)));
      } else if (m.type === "piece") {
        const b = m.bounds || [x - 20, y, z - 20, x + 20, y + 40, z + 20];
        node.position.set((b[0] + b[3]) / 2, b[4] + 24, (b[2] + b[5]) / 2);
        node.add(new THREE.Mesh(shared.piece, mat(colour)));
        const box3 = new THREE.Box3(new THREE.Vector3(b[0], b[1], b[2]), new THREE.Vector3(b[3], b[4], b[5]));
        pieceBoxes.push({ box: box3, node });
      } else if (m.type === "way") {
        // (through the wall between its rooms' walls, a little proud of both: seen from either room)
        const geo = new THREE.BoxGeometry(m.wide, m.tall, (m.deep ?? 40) + 8).translate(0, m.tall / 2, 0);
        owned.push(geo);
        node.position.set(x, y, z);
        node.rotation.y = yawOf(m.yaw);
        node.add(new THREE.Mesh(geo, material(colour, { transparent: true, opacity: 0.45, depthWrite: false })));
        if (m.lock) {
          const lock = new THREE.Mesh(shared.lock, mat(m.kind === "boss" ? 0xff3b30 : 0xffd24d));
          lock.position.y = m.tall + 6;
          node.add(lock);
        }
      } else if (m.type === "exit") {
        const quads = [];
        for (const [x0, z0, x1, z1, py] of m.pads) {
          const q = new THREE.PlaneGeometry(x1 - x0, z1 - z0).rotateX(-Math.PI / 2).translate((x0 + x1) / 2, py + 2,
                                                                                               (z0 + z1) / 2);
          quads.push(q);
        }
        const geo = quads.length === 1 ? quads[0] : mergeGeometries(quads);
        owned.push(geo, ...quads.filter((q) => q !== geo));
        node.add(new THREE.Mesh(geo, material(colour, {
          transparent: true, opacity: 0.55, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2,
          polygonOffsetUnits: -2,
        })));
      }
      marks.add(node);
      node.traverse((o) => { if (o.isMesh) pickables.push(o); });
    }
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

  // The camera on what's shown: from the south, above (the plan's north up the screen)
  function fit() {
    const b = bounds();
    if (!b) return;
    const c = new THREE.Vector3((b[0] + b[3]) / 2, (b[1] + b[4]) / 2, (b[2] + b[5]) / 2);
    const radius = Math.max(100, 0.5 * Math.hypot(b[3] - b[0], b[4] - b[1], b[5] - b[2]));
    const dir = new THREE.Vector3(0.25, 1.15, 1).normalize();
    const corners = [];
    for (const x of [b[0], b[3]]) for (const y of [b[1], b[4]]) for (const z of [b[2], b[5]]) corners.push([x, y, z]);
    let dist = radius / Math.sin((camera.fov * Math.PI / 180) / 2);
    camera.near = Math.max(1, dist / 400);
    camera.far = dist * 20 + radius * 4;
    camera.updateProjectionMatrix();
    for (let i = 0; i < 4; i++) {  // (closer until its corners fill most of the view)
      camera.position.copy(c).addScaledVector(dir, dist);
      camera.lookAt(c);
      camera.updateMatrixWorld();
      const most = Math.max(...corners.map((p) => {
        const v = new THREE.Vector3(...p).project(camera);
        return Math.max(Math.abs(v.x), Math.abs(v.y));
      }));
      dist *= Math.min(1.5, Math.max(0.5, most / 0.92));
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
    if (scrolls.length) renderer.setAnimationLoop(draw);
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
      if (o) {
        best = { distance: h.distance, node: o, point: h.point };
        break;
      }
    }
    for (const p of pieceBoxes) {
      const at = raycaster.ray.intersectBox(p.box, new THREE.Vector3());
      const d = at ? at.distanceTo(raycaster.ray.origin) : Infinity;
      if (at && (!best || d < best.distance)) best = { distance: d, node: p.node, point: at };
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

  const handle = {
    canvas, renderer, camera, controls, fit,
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
    pickAt,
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
  };

  function dispose() {
    clear();
    resize.disconnect();
    controls.removeEventListener("change", render);
    controls.dispose();
    canvas.removeEventListener("pointerdown", onDown);
    canvas.removeEventListener("pointerup", onUp);
    if (frame) cancelAnimationFrame(frame);
    for (const g of Object.values(shared)) g.dispose();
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
