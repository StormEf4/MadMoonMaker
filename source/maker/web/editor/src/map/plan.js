// MapPlan: a scene's rooms from above, as its map (maker/web/editor/README.md, "The scene's map"). Each room drawn
// where its "at" (or its box) puts it: its cells coloured by their floor's look and shaded by their height, pits and
// exit pads hatched, water over its cells, ramps with chevrons up the way they rise, its walls; its name; what's put
// in it, its pieces and its exits as small marks; the ways between rooms on their shared walls, coloured by kind, each
// lock a badge; the spawns as arrows with their numbers; and the check's problems where they are.
//
// It takes the scene's value and answers through callbacks, so the scene view wires it to the store:
//   onSelect(ptr | null), onOpenRoom(index) (a double click), onMoveRoom(index, dx, dz) (a drag, whole cells),
//   onMoveSpawn(k, plan, x, z), onMoveWay(k, at), onRoomPick(index) (the way tool's click), onAddSpawn(plan, x, z)
//   (the spawn tool's click), onDelete(ptr) (the Delete key), onEscape().
// The wheel zooms (toward the pointer), a drag on the ground pans, F fits, + and - zoom, the arrows nudge the chosen
// room a cell (or pan). Seen as the game's map is: +x to the right, +z (south) down.
import { html, useEffect, useLayoutEffect, useMemo, useRef, useState } from "../lib/html.js";
import * as g from "./geometry.js";

// Room3D's colours (src/rooms/room3d.js), so a thing or a way is the same colour in both views
export const WAY_COLOURS = { door: "#d99a5b", shutter: "#a8b4c4", boss: "#ff5a4f", hall: "#7f8cff", opening: "#7fe3ff" };
const THINGS = ["#f2c14e", "#4ea8f2", "#f25c8a", "#b48cf2", "#5cf2b0", "#f2884e", "#9ef24e", "#4ef2f2"];
export function thingColour(kind) {
  let h = 0;
  for (const ch of String(kind)) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return THINGS[h % THINGS.length];
}
const CLICK_PX = 4;
const FIT_MARGIN = 36;

const rgb = (c) => `rgb(${c.map((v) => Math.max(0, Math.min(255, Math.round(v)))).join(",")})`;
const shade = (c, f) => c.map((v) => v * (0.74 + 0.5 * f) + 10);

// A room's drawing in world units, worked out once a plan: its cell runs, water, ramps' chevrons, inner lines, walls
export function drawingOf(p, lo, hi) {
  const runs = [], water = [], hatch = [];
  let lines = "", walls = "", ramps = "";
  const f = (y) => (hi > lo ? (y - lo) / (hi - lo) : 0.5);
  if (p.boxed) {
    runs.push({ x: p.x0, z: p.z0, w: p.x1 - p.x0, h: p.z1 - p.z0, fill: rgb(shade(p.cells.get("0,0").colour, 0.5)),
                tip: `floor ${Math.round(p.base)}` });
  } else {
    for (let j = 0; j < p.rows; j++) {
      let run = null;
      for (let i = 0; i <= p.columns; i++) {
        const c = i < p.columns ? g.cellAt(p, i, j) : null;
        const key = c ? c.letter : null;
        if (run && run.letter === key) {
          run.i1 = i;
          continue;
        }
        if (run) close(run);
        run = c ? { letter: key, i0: i, i1: i, j, c } : null;
      }
    }
    for (const c of p.cells.values()) {
      const x0 = p.xs[c.i], x1 = p.xs[c.i + 1], z0 = p.zs[c.j], z1 = p.zs[c.j + 1];
      if (g.cellAt(p, c.i + 1, c.j)) lines += `M${x1} ${z0}V${z1}`;
      if (g.cellAt(p, c.i, c.j + 1)) lines += `M${x0} ${z1}H${x1}`;
      if ((c.kind === "slope" || c.kind === "stairs") && "nsew".includes(c.dir)) {
        const cx = (x0 + x1) / 2, cz = (z0 + z1) / 2, s = p.cell * 0.2;
        const [ax, az] = { n: [0, -1], s: [0, 1], e: [1, 0], w: [-1, 0] }[c.dir];
        ramps += `M${cx - az * s - ax * s / 2} ${cz + ax * s - az * s / 2}L${cx + ax * s / 2} ${cz + az * s / 2}` +
          `L${cx + az * s - ax * s / 2} ${cz - ax * s - az * s / 2}`;
      }
    }
  }
  for (const [axis, at, u0, u1] of p.outline) walls += axis === 0 ? `M${at} ${u0}V${u1}` : `M${u0} ${at}H${u1}`;
  return { runs, water, hatch, lines, walls, ramps };

  function close(run) {
    const { c, i0, i1, j } = run;
    const x = p.xs[i0], z = p.zs[j], w = p.xs[i1 + 1] - x, h = p.zs[j + 1] - z;  // (i1: the run's last cell)
    const y = c.kind === "slope" || c.kind === "stairs" ? (c.y + c.y1) / 2 : c.y;
    const what = c.kind === "pit" ? "a pit" : c.kind === "floor" ? `floor ${Math.round(c.y - p.base)}` :
      `${c.kind} ${Math.round(c.y - p.base)} to ${Math.round(c.y1 - p.base)}, up to the ${{ n: "north", s: "south",
        e: "east", w: "west" }[c.dir] || c.dir}`;
    runs.push({ x, z, w, h, fill: rgb(shade(c.colour, f(y))), tip: `${c.known ? `"${c.letter}": ` : `"${c.letter}" ` +
      "(not in the legend) "}${what}${c.water !== null ? ", water" : ""}${c.exit !== undefined ? ", an exit" : ""}` });
    if (c.kind === "pit") hatch.push({ x, z, w, h, kind: "pit" });
    else if (c.exit !== undefined) hatch.push({ x, z, w, h, kind: "exit" });
    if (c.water !== null) water.push({ x, z, w, h });
  }
}

// The scene's floors' lowest and highest, for the shading
export function heightRange(plans) {
  let lo = Infinity, hi = -Infinity;
  for (const p of plans) {
    if (!p) continue;
    for (const c of p.cells.values()) {
      if (c.kind === "pit") continue;
      const y = c.y1 !== undefined ? (c.y + c.y1) / 2 : c.y;
      lo = Math.min(lo, y);
      hi = Math.max(hi, y);
    }
  }
  return lo <= hi ? [lo, hi] : [0, 0];
}

// A lock's badge: what it is in words, and its glyph
export function lockOf(kind, lock) {
  if (kind === "boss") return { what: "boss", words: "Locked by the boss key" };
  if (lock === "clear") return { what: "clear", words: "Shut until the room it faces is cleared of enemies" };
  if (lock && typeof lock === "object" && "switch" in lock) {
    return { what: "switch", words: `Shut until switch flag ${lock.switch} is set` };
  }
  if (lock && typeof lock === "object" && "key" in lock) {
    return { what: "key", words: `Locked by a small key (switch flag ${lock.key} keeps it open)` };
  }
  return null;
}

function LockGlyph({ what, x, y }) {
  const t = `translate(${x} ${y})`;
  return html`<g class=${"map-lock map-lock-" + what} transform=${t}>
    <circle r="7.5" />
    ${what === "key" || what === "boss" ? html`<path d="M-3 -0.5h6v4h-6z M-1.8 -0.5v-1.8a1.8 1.8 0 0 1 3.6 0v1.8" />` :
      what === "switch" ? html`<circle r="3.4" class="map-lock-ring" /><circle r="1.2" class="map-lock-dot" />` :
      html`<path d="M-3.5 -3.5 3.5 3.5M3.5 -3.5 -3.5 3.5" />`}
  </g>`;
}

export function MapPlan({ scene, scenePtr, selected = null, problems = null, tool = "select", wayFrom = null,
                          onSelect, onOpenRoom, onMoveRoom, onMoveSpawn, onMoveWay, onRoomPick, onAddSpawn,
                          onDelete, onEscape, onReady }) {
  const box = useRef(null), svg = useRef(null);
  const [size, setSize] = useState([0, 0]);
  const [view, setView] = useState(null);           // {cx, cz, scale}
  const [drag, setDrag] = useState(null);           // a room, spawn or way being moved: what's drawn meanwhile
  const gesture = useRef(null);
  const fitted = useRef(null);
  const calls = useRef({});
  calls.current = { onSelect, onOpenRoom, onMoveRoom, onMoveSpawn, onMoveWay, onRoomPick, onAddSpawn, onDelete,
                    onEscape };

  // What's drawn: the scene, or the scene with the room being dragged moved (its ways following, as they will)
  const shown = useMemo(() => (drag && drag.type === "room" && (drag.dx || drag.dz) ?
    g.moveRoomInScene(scene, drag.index, drag.dx, drag.dz) : scene), [scene, drag && drag.type === "room" &&
    `${drag.index},${drag.dx},${drag.dz}`]);
  const plans = useMemo(() => g.plansOf(shown), [shown]);
  const ways = useMemo(() => g.placeWays(plans, shown), [plans, shown]);
  const spawns = useMemo(() => g.spawnsOf(plans, shown, scenePtr), [plans, shown, scenePtr]);
  const range = useMemo(() => heightRange(plans), [plans]);
  const drawings = useMemo(() => plans.map((p) => (p ? drawingOf(p, range[0], range[1]) : null)), [plans, range]);
  const contents = useMemo(() => plans.map((p) => g.contentsOf(p, scenePtr)), [plans, scenePtr]);
  const near = useMemo(() => (tool === "way" && wayFrom !== null && plans[wayFrom] ?
    new Set(g.meetings(plans).filter((m) => m.a.index === wayFrom || m.b.index === wayFrom)
      .map((m) => (m.a.index === wayFrom ? m.b.index : m.a.index))) : null), [tool, wayFrom, plans]);

  // The canvas follows its box's size
  useLayoutEffect(() => {
    const el = box.current;
    const ro = new ResizeObserver(() => setSize([Math.max(1, el.clientWidth), Math.max(1, el.clientHeight)]));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  function bounds() {
    let x0 = Infinity, z0 = Infinity, x1 = -Infinity, z1 = -Infinity;
    for (const p of g.plansOf(scene)) {
      if (!p) continue;
      x0 = Math.min(x0, p.x0); z0 = Math.min(z0, p.z0); x1 = Math.max(x1, p.x1); z1 = Math.max(z1, p.z1);
    }
    return x0 <= x1 ? [x0, z0, x1, z1] : [-500, -500, 500, 500];
  }
  function fit() {
    const [w, h] = size;
    if (!w || !h) return;
    const [x0, z0, x1, z1] = bounds();
    const scale = Math.min((w - 2 * FIT_MARGIN) / Math.max(200, x1 - x0), (h - 2 * FIT_MARGIN) / Math.max(200, z1 - z0));
    setView({ cx: (x0 + x1) / 2, cz: (z0 + z1) / 2, scale: Math.max(0.01, Math.min(4, scale)) });
  }
  useEffect(() => {
    if (size[0] && size[1] && fitted.current !== scenePtr) {
      fitted.current = scenePtr;
      fit();
    }
  }, [size, scenePtr]);

  const v = view || { cx: 0, cz: 0, scale: 0.4 };
  const [w, h] = size;
  const sx = (x) => (x - v.cx) * v.scale + w / 2;
  const sy = (z) => (z - v.cz) * v.scale + h / 2;
  const toWorld = (px, py) => [(px - w / 2) / v.scale + v.cx, (py - h / 2) / v.scale + v.cz];

  // For the tests and the scene view: the view's mapping, on the box (set as soon as it's drawn, before the paint)
  useLayoutEffect(() => {
    box.current.mapView = {
      toScreen: (x, z) => {
        const r = svg.current.getBoundingClientRect();
        return [r.left + sx(x), r.top + sy(z)];
      },
      fit, view: () => ({ ...v }), plans: () => plans, ways: () => ways, spawns: () => spawns,
    };
    if (onReady) onReady(box.current.mapView);
  });

  // ------------------------------------------------------------------------------------- pointer

  function at(e) {
    const r = svg.current.getBoundingClientRect();
    return [e.clientX - r.left, e.clientY - r.top];
  }
  function hitOf(e) {
    const el = e.target.closest && e.target.closest("[data-hit]");
    if (!el) return null;
    const [type, id] = el.getAttribute("data-hit").split(":");
    return { type, id: type === "thing" || type === "exit" ? id : +id };
  }
  function roomAt(x, z) {
    for (let i = plans.length - 1; i >= 0; i--) {
      const p = plans[i];
      if (!p || x < p.x0 - g.EPS || x > p.x1 + g.EPS || z < p.z0 - g.EPS || z > p.z1 + g.EPS) continue;
      const ij = g.findCell(p, x, z);
      if (ij && g.cellAt(p, ij[0], ij[1])) return p;
    }
    return null;
  }
  function onPointerDown(e) {
    if (e.button !== 0 && e.button !== 1) return;
    const [px, py] = at(e);
    svg.current.setPointerCapture(e.pointerId);
    gesture.current = { kind: "press", hit: e.button === 0 ? hitOf(e) : null, px, py, view: { ...v } };
    box.current.focus({ preventScroll: true });
    e.preventDefault();
  }
  function onPointerMove(e) {
    const ge = gesture.current;
    const [px, py] = at(e);
    if (!ge) return;
    if (ge.kind === "press" && Math.hypot(px - ge.px, py - ge.py) > CLICK_PX) {
      const t = ge.hit && ge.hit.type;
      ge.kind = tool !== "select" ? "pan" : t === "room" ? "room" : t === "spawn" ? "spawn" : t === "way" ? "way" : "pan";
    }
    const dxw = (px - ge.px) / ge.view.scale, dzw = (py - ge.py) / ge.view.scale;
    if (ge.kind === "pan") {
      setView({ ...ge.view, cx: ge.view.cx - dxw, cz: ge.view.cz - dzw });
    } else if (ge.kind === "room") {
      const p = g.plansOf(scene)[ge.hit.id];
      const [dx, dz] = g.snapDelta(p, dxw, dzw);
      if (!drag || drag.dx !== dx || drag.dz !== dz) setDrag({ type: "room", index: ge.hit.id, dx, dz });
    } else if (ge.kind === "spawn") {
      const [x, z] = toWorld(px, py);
      const p = roomAt(x, z);
      let spot = [x, z];
      if (p && !p.boxed) {
        const ij = g.findCell(p, x, z);
        spot = [p.xs[ij[0]] + p.cell / 2, p.zs[ij[1]] + p.cell / 2];
      }
      setDrag({ type: "spawn", k: ge.hit.id, plan: p, x, z, spot });
    } else if (ge.kind === "way") {
      const wy = ways[ge.hit.id];
      if (!wy || wy.axis === undefined) return;
      const [x, z] = toWorld(px, py);
      const lo = wy.lo + wy.wide / 2 + g.DOOR_MARGIN, hi = wy.hi - wy.wide / 2 - g.DOOR_MARGIN;
      let u = Math.round((wy.axis === 0 ? z : x) / 10) * 10;
      if (lo <= hi) u = Math.max(Math.ceil(lo), Math.min(Math.floor(hi), u));
      setDrag({ type: "way", k: ge.hit.id, u, axis: wy.axis, plane: wy.plane });
    }
  }
  function onPointerUp(e) {
    const ge = gesture.current;
    gesture.current = null;
    if (!ge) return;
    const c = calls.current;
    if (ge.kind === "press") {
      const hit = ge.hit;
      const [x, z] = toWorld(ge.px, ge.py);
      if (tool === "way") {
        const p = hit && hit.type === "room" ? plans[hit.id] : roomAt(x, z);
        if (p && c.onRoomPick) c.onRoomPick(p.index);
      } else if (tool === "spawn") {
        const p = roomAt(x, z);
        if (p && c.onAddSpawn) c.onAddSpawn(p, x, z);
      } else if (!hit) {
        c.onSelect && c.onSelect(null);
      } else if (hit.type === "room") c.onSelect && c.onSelect(`${scenePtr}/rooms/${hit.id}`);
      else if (hit.type === "way") c.onSelect && c.onSelect(`${scenePtr}/doors/${hit.id}`);
      else if (hit.type === "spawn") c.onSelect && c.onSelect(`${scenePtr}/spawns/${hit.id}`);
      else c.onSelect && c.onSelect(hit.id);
    } else if (ge.kind === "room" && drag && drag.type === "room") {
      if ((drag.dx || drag.dz) && c.onMoveRoom) c.onMoveRoom(drag.index, drag.dx, drag.dz);
    } else if (ge.kind === "spawn" && drag && drag.type === "spawn") {
      if (drag.plan && c.onMoveSpawn) c.onMoveSpawn(drag.k, drag.plan, drag.x, drag.z);
    } else if (ge.kind === "way" && drag && drag.type === "way") {
      const atv = drag.axis === 0 ? [Math.round(drag.plane), drag.u] : [drag.u, Math.round(drag.plane)];
      if (c.onMoveWay) c.onMoveWay(drag.k, atv);
    }
    setDrag(null);
  }
  function onDblClick(e) {
    const hit = hitOf(e);
    if (hit && hit.type === "room" && tool === "select" && calls.current.onOpenRoom) calls.current.onOpenRoom(hit.id);
  }
  function zoom(px, py, k) {
    const [x, z] = toWorld(px, py);
    const scale = Math.max(0.01, Math.min(8, v.scale * k));
    setView({ scale, cx: x - (px - w / 2) / scale, cz: z - (py - h / 2) / scale });
  }
  useEffect(() => {  // (a wheel listener that isn't passive, so the page doesn't scroll)
    const el = svg.current;
    const wheel = (e) => {
      e.preventDefault();
      const [px, py] = at(e);
      zoom(px, py, Math.exp(-e.deltaY * (e.deltaMode ? 0.05 : 0.0015)));
    };
    el.addEventListener("wheel", wheel, { passive: false });
    return () => el.removeEventListener("wheel", wheel);
  });
  function onKeyDown(e) {
    const c = calls.current;
    const room = selected && new RegExp(`^${scenePtr}/rooms/(\\d+)$`).exec(selected);
    const arrows = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
    if (arrows && room && tool === "select") {
      const p = plans[+room[1]];
      const step = p && !p.boxed ? p.cell : 20;
      if (c.onMoveRoom) c.onMoveRoom(+room[1], arrows[0] * step, arrows[1] * step);
    } else if (arrows) {
      setView({ ...v, cx: v.cx + arrows[0] * 60 / v.scale, cz: v.cz + arrows[1] * 60 / v.scale });
    } else if (e.key === "+" || e.key === "=" || e.key === "-") {
      zoom(w / 2, h / 2, e.key === "-" ? 1 / 1.25 : 1.25);
    } else if (e.key === "f" || e.key === "F") {
      fit();
    } else if ((e.key === "Delete" || e.key === "Backspace") && selected && c.onDelete) {
      c.onDelete(selected);
    } else if (e.key === "Escape") {
      if (c.onEscape) c.onEscape();
    } else return;
    e.preventDefault();
  }

  // ------------------------------------------------------------------------------------- drawing

  const t = `translate(${w / 2 - v.cx * v.scale} ${h / 2 - v.cz * v.scale}) scale(${v.scale})`;
  const sel = (ptr) => selected !== null && (selected === ptr || selected.startsWith(ptr + "/"));
  const bad = (ptr) => (problems ? problems(ptr) : null);

  // The ground's lines: every 100 units when they're far enough apart, else every 1000
  const step = v.scale * 100 >= 14 ? 100 : 1000;
  const [gx0, gz0] = toWorld(0, 0), [gx1, gz1] = toWorld(w, h);
  let grid = "";
  if (w && h && v.scale * step >= 6) {
    for (let x = Math.ceil(gx0 / step) * step; x <= gx1; x += step) grid += `M${sx(x).toFixed(1)} 0V${h}`;
    for (let z = Math.ceil(gz0 / step) * step; z <= gz1; z += step) grid += `M0 ${sy(z).toFixed(1)}H${w}`;
  }

  const rooms = plans.map((p, i) => {
    if (!p) return null;
    const d = drawings[i];
    const ptr = `${scenePtr}/rooms/${i}`;
    const dim = near && i !== wayFrom && !near.has(i);
    const cls = "map-room" + (sel(ptr) && !selected.includes("/put/") && !selected.includes("/pieces/") ? " on" : "") +
      (dim ? " dim" : "") + (near && near.has(i) ? " near" : "") + (near && i === wayFrom ? " from" : "") +
      (drag && drag.type === "room" && drag.index === i ? " moving" : "");
    return html`<g key=${"r" + i} class=${cls} data-hit=${"room:" + i} data-ptr=${ptr} data-room=${p.name}>
      ${d.runs.map((r, k) => html`<rect key=${k} x=${r.x} y=${r.z} width=${r.w} height=${r.h} fill=${r.fill}><title>
        ${p.name}: ${r.tip}</title></rect>`)}
      ${d.hatch.map((r, k) => html`<rect key=${"h" + k} class=${"map-hatch-" + r.kind} x=${r.x} y=${r.z} width=${r.w}
        height=${r.h} />`)}
      ${d.water.map((r, k) => html`<rect key=${"w" + k} class="map-water" x=${r.x} y=${r.z} width=${r.w}
        height=${r.h} />`)}
      ${d.lines ? html`<path class="map-cells" d=${d.lines} vector-effect="non-scaling-stroke" />` : null}
      ${d.ramps ? html`<path class="map-ramp" d=${d.ramps} vector-effect="non-scaling-stroke" />` : null}
      <path class="map-walls" d=${d.walls} vector-effect="non-scaling-stroke" />
    </g>`;
  });

  // Exit pads by box (a brush's exit is hatched with its cells)
  const pads = [];
  contents.forEach((list) => list.forEach((m) => {
    if (m.type === "exit" && m.kind === "box") {
      const [x0, z0, x1, z1] = m.box;
      pads.push(html`<rect key=${m.ptr} class="map-hatch-exit map-pad" x=${Math.min(x0, x1)} y=${Math.min(z0, z1)}
        width=${Math.abs(x1 - x0)} height=${Math.abs(z1 - z0)} />`);
    }
  }));

  const marks = [];
  contents.forEach((list) => list.forEach((m) => {
    const [x, y] = [sx(m.pos[0]), sy(m.pos[1])];
    const on = sel(m.ptr);
    const tip = m.type === "thing" ? `${m.name ? m.name + ": " : ""}a ${m.kind}` : m.type === "piece" ?
      `a ${m.kind.replace(/_/g, " ")} (a piece)` : `An exit pad: ${g.exitWords(m.to)}`;
    const key = m.type === "thing" && m.value && (m.value.item === "GI_KEY_SMALL" || m.value.item === "small_key" ||
      m.value.item === "GI_KEY_BOSS");
    marks.push(html`<g key=${m.ptr} class=${`map-mark map-${m.type}${on ? " on" : ""}${bad(m.ptr) ? " bad" : ""}`}
      data-hit=${(m.type === "exit" ? "exit:" : "thing:") + m.ptr} data-ptr=${m.ptr} transform=${`translate(${x} ${y})`}>
      <title>${tip}</title>
      ${m.type === "piece" ? html`<path d="M0 -4.5 4.5 0 0 4.5 -4.5 0z" />` :
        m.type === "exit" ? html`<circle r="6.5" class="map-exit-disc" /><path class="map-exit-arrow"
          d="M-3 0H3M0.5 -2.5 3 0 0.5 2.5" />` :
        key ? html`<circle r="6.5" fill=${m.value.item === "GI_KEY_BOSS" ? "#ff5a4f" : "#f2c14e"} /><path
          class="map-key-glyph" d="M-3 0.8a1.6 1.6 0 1 0 0.01 0M-1.4 0.8H3.4M2.2 0.8v1.8M3.4 0.8v1.4" />` :
        html`<circle r="4" fill=${thingColour(m.kind)} />`}
    </g>`);
  }));

  const wayMarks = ways.map((wy, k) => {
    const ptr = `${scenePtr}/doors/${k}`;
    const moving = drag && drag.type === "way" && drag.k === k ? drag : null;
    if (wy.axis === undefined) {
      // (rooms that don't meet: a dashed line between their middles, so it's still there to choose and mend)
      if (!wy.a || !wy.b) return null;
      const a = [sx((wy.a.x0 + wy.a.x1) / 2), sy((wy.a.z0 + wy.a.z1) / 2)];
      const b = [sx((wy.b.x0 + wy.b.x1) / 2), sy((wy.b.z0 + wy.b.z1) / 2)];
      return html`<g key=${ptr} class=${"map-way broken" + (sel(ptr) ? " on" : "")} data-hit=${"way:" + k}
        data-ptr=${ptr}><title>${wy.why}</title><path class="map-way-hit" d=${`M${a[0]} ${a[1]}L${b[0]} ${b[1]}`} />
        <path class="map-way-broken" d=${`M${a[0]} ${a[1]}L${b[0]} ${b[1]}`} /></g>`;
    }
    const u = moving ? moving.u : wy.u;
    const xz = (uu) => (wy.axis === 0 ? [wy.plane, uu] : [uu, wy.plane]);
    const [e0, e1] = [xz(u - wy.wide / 2), xz(u + wy.wide / 2)].map(([x, z]) => [sx(x), sy(z)]);
    const [cx, cy] = [sx(xz(u)[0]), sy(xz(u)[1])];
    const yaw = (wy.yaw * Math.PI) / 180;
    const [fx, fy] = [Math.sin(yaw), Math.cos(yaw)];
    const lock = lockOf(wy.kind, wy.lock);
    const d = `M${e0[0]} ${e0[1]}L${e1[0]} ${e1[1]}`;
    const problem = bad(ptr);
    const tip = `${wayWords(wy.kind)} from ${wy.a.name} to ${wy.b.name}${lock ? ". " + lock.words : ""}` +
      `${!wy.ok ? ". " + wy.why : ""}${problem ? "\n" + problem.map((p) => p.message).join("\n") : ""}`;
    return html`<g key=${ptr} class=${`map-way map-way-${wy.kind}${sel(ptr) ? " on" : ""}${!wy.ok || problem ? " bad" :
      ""}${moving ? " moving" : ""}`} data-hit=${"way:" + k} data-ptr=${ptr} data-way=${k}>
      <title>${tip}</title>
      <path class="map-way-hit" d=${d} />
      <path class="map-way-under" d=${d} />
      <path class="map-way-bar" d=${d} stroke=${WAY_COLOURS[wy.kind] || "#fff"} />
      ${wy.kind === "hall" || wy.kind === "opening" ? null : html`<path class="map-way-face"
        d=${`M${cx} ${cy}l${fx * 9} ${fy * 9}`} />`}
      ${lock ? html`<${LockGlyph} what=${lock.what} x=${cx + fx * 13} y=${cy + fy * 13} />` : null}
      ${problem ? html`<circle class="map-problem-ring" cx=${cx} cy=${cy} r="11" />` : null}
    </g>`;
  });

  const spawnMarks = spawns.map((s) => {
    const moving = drag && drag.type === "spawn" && drag.k === s.k ? drag : null;
    const pos = moving ? moving.spot : s.pos;
    if (!pos) return null;
    const [x, y] = [sx(pos[0]), sy(pos[1])];
    const a = (s.yaw * Math.PI) / 180, fx = Math.sin(a), fy = Math.cos(a), r = 7;
    const problem = bad(s.ptr);
    return html`<g key=${s.ptr} class=${`map-spawn${sel(s.ptr) ? " on" : ""}${problem ? " bad" : ""}${moving ?
      " moving" : ""}${moving && !moving.plan ? " off" : ""}`} data-hit=${"spawn:" + s.k} data-ptr=${s.ptr}
      data-spawn=${s.k} transform=${`translate(${x} ${y})`}>
      <title>${`Spawn ${s.k}${s.name ? " (" + s.name + ")" : ""}: Link comes in here, in ${s.room ? s.room.name :
        "?"}, facing ${s.yaw}°${problem ? "\n" + problem.map((p) => p.message).join("\n") : ""}`}</title>
      <circle class="map-spawn-hit" r="13" />
      <path d=${`M${fx * r * 1.9} ${fy * r * 1.9}L${-fy * r - fx * r * 0.7} ${fx * r - fy * r * 0.7}` +
        `L${fy * r - fx * r * 0.7} ${-fx * r - fy * r * 0.7}Z`} />
      <text class="map-spawn-num" x=${-fx * 12} y=${-fy * 12 + 4}>${s.k}</text>
      ${problem ? html`<circle class="map-problem-ring" r="12" />` : null}
    </g>`;
  });

  const labels = plans.map((p, i) => {
    if (!p) return null;
    const ptr = `${scenePtr}/rooms/${i}`;
    const problem = bad(ptr);
    // Above the room's corner when no room's there, else inside a corner no way or spawn sits at: so the name
    // hides none of the map's marks.
    const lw = p.name.length * 7 + 6;
    const free = (px, py) => !plans.some((o, j) => o && j !== i && [0, 0.5, 1].some((f) => {
      const wx = p.x0 + (px - sx(p.x0) + f * lw) / v.scale, wz = p.z0 + (py - 6 - sy(p.z0)) / v.scale;
      return wx > o.x0 + 1 && wx < o.x1 - 1 && wz > o.z0 + 1 && wz < o.z1 - 1;
    }));
    const clear = (px, py) => ![...ways.map((wy) => wy.pos), ...spawns.map((sp) => sp.pos)].some((q) => q &&
      sx(q[0]) > px - 12 && sx(q[0]) < px + lw + 12 && sy(q[1]) > py - 24 && sy(q[1]) < py + 12);
    const spots = [[sx(p.x0) + 1, sy(p.z0) - 5, sy(p.z0) > 20], [sx(p.x0) + 6, sy(p.z0) + 15, true],
                   [sx(p.x0) + 6, sy(p.z1) - 6, true], [sx(p.x1) - lw, sy(p.z0) + 15, true]];
    const spot = spots.find(([px, py, ok], n) => ok && (n > 0 || free(px, py)) && clear(px, py)) || spots[1];
    const x = Math.max(4, spot[0]), y = spot[1];
    return html`<g key=${"l" + i} class=${"map-label" + (problem ? " bad" : "")} pointer-events="none">
      <text x=${x} y=${y}>${p.name}</text>
      ${problem ? html`<g class="map-badge" transform=${`translate(${Math.min(w - 10, sx(p.x1) - 10)} ${sy(p.z0) + 10})`}>
        <circle r="7.5" /><text y="3.5">!</text></g>` : null}
    </g>`;
  });

  return html`<div class="map-plan" ref=${box} tabindex="0" onKeyDown=${onKeyDown}
      aria-label="the scene's map: drag a room to move it, double-click a room to open it">
    <svg ref=${svg} width=${w} height=${h} class=${"map-svg tool-" + tool + (drag ? " dragging" : "")}
      onPointerDown=${onPointerDown} onPointerMove=${onPointerMove} onPointerUp=${onPointerUp}
      onPointerCancel=${() => { gesture.current = null; setDrag(null); }}
      onDblClick=${onDblClick}>
      <defs>
        <pattern id="map-hatch-pit" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <rect width="8" height="8" class="map-pit-ground" /><path d="M0 0V8" class="map-pit-line" /></pattern>
        <pattern id="map-hatch-exit" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(-45)">
          <rect width="8" height="8" class="map-exit-ground" /><path d="M0 0V8" class="map-exit-line" /></pattern>
      </defs>
      <rect class="map-ground" width=${w} height=${h} />
      ${grid ? html`<path class=${"map-grid" + (step === 1000 ? " coarse" : "")} d=${grid} />` : null}
      <g transform=${t}>${rooms}${pads}</g>
      ${labels}${marks}${wayMarks}${spawnMarks}
    </svg>
  </div>`;
}

export const WAY_WORDS = { door: "A wooden door", shutter: "A sliding shutter", boss: "The boss door",
                           hall: "A dark hall", opening: "An opening" };
const wayWords = (kind) => WAY_WORDS[kind] || `A ${kind}`;
