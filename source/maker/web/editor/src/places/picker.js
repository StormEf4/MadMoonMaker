// GameRoomPicker: a room of the game's from above, for a place's spot (DESIGN.md, Round 1, "places"; maker/README.md,
// "The game's rooms"). Its room is makerkit.gameroom.room's answer, read from the maker's own ROM in the worker:
// floors shaded by height, walls as lines, water, the scene's spawns, the room's actors and doors as small marks
// (their names on hover). The wheel zooms, a drag pans; a click on a floor sets the place's pos on that floor (its y
// the floor's under the pointer: the highest there, and a click again at the same spot the next one down; never a
// loading zone or a floor that voids Link out); a drag from the place's mark sets its yaw (degrees as a place has
// them: 0 faces +z, 90 faces +x; Shift snaps to 45). The keys zoom (+, -), pan (the arrows) and fit (F, or its Fit
// button). The view is fitted to the room when the room is new, and follows its box's size.
//
//   html`<${GameRoomPicker} room=${answer} value=${{pos: [x, y, z], yaw}} onChange=${({pos, yaw}) => ...} />`
//   others: [{pos, yaw, name}] (optional), the project's other places in the room, drawn as rings (named on hover)
//
// It takes plain data and answers through onChange (one call a click or a drag, at its end), so round 2's Places view
// wires it to the store. Seen from above as the game's map is: +x to the right, +z down the screen.

import { html, useEffect, useRef, useState } from "../lib/html.js";

const FLOOR = 0, WALL = 1;
const HIT_PX = 12; // How near (in pixels) the pointer is to a mark to name it, or to the place's mark to turn it
const CLICK_PX = 4; // A press that moves less than this is a click
const FIT_MARGIN = 0.06;
const SHADES = 40; // Floors are drawn in this many heights' shades, lowest first
const COLORS = {
  ground: "#0d1815", wall: "#e6dfc4", exit: "#f2c14e", void: "#b0413e", water: "rgba(64, 140, 230, 0.35)",
  waterEdge: "rgba(120, 180, 255, 0.8)", spawn: "#4fd18b", actor: "#f08dc8", door: "#ffb257", value: "#ff5a36",
  text: "#e6dfc4", other: "#b9a7ff",
};
// Floors from low to high: deep blue-green, through green, to sand
const RAMP = [[38, 70, 96], [60, 120, 104], [128, 160, 96], [222, 205, 150]];

/** The highest floor of a room at (x, z) under `below` (none: any): {y, tri} or null. An edge is on its triangle.
 *  `skip`: triangles that aren't floors to stand a place on (a loading zone's, one that voids Link out) */
export function floorAt(room, x, z, below = Infinity, skip = null) {
  const v = room.vertices, t = room.triangles, kinds = room.kinds;
  let best = null;
  for (let i = 0; i < kinds.length; i++) {
    if (kinds[i] !== FLOOR || (skip && skip.has(i))) continue;
    const a = 3 * t[3 * i], b = 3 * t[3 * i + 1], c = 3 * t[3 * i + 2];
    const ax = v[a], az = v[a + 2], bx = v[b], bz = v[b + 2], cx = v[c], cz = v[c + 2];
    const d = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz);
    if (d === 0) continue;
    const u = ((bz - cz) * (x - cx) + (cx - bx) * (z - cz)) / d;
    const w = ((cz - az) * (x - cx) + (ax - cx) * (z - cz)) / d;
    if (u < -1e-9 || w < -1e-9 || 1 - u - w < -1e-9) continue;
    const y = u * v[a + 1] + w * v[b + 1] + (1 - u - w) * v[c + 1];
    if (y < below - 0.5 && (!best || y > best.y)) best = { y, tri: i };
  }
  return best;
}

/** Every floor of a room at (x, z), the highest first: [{y, tri}] */
export function floorsAt(room, x, z, skip = null) {
  const out = [];
  for (let f = floorAt(room, x, z, Infinity, skip); f; f = floorAt(room, x, z, f.y, skip)) out.push(f);
  return out;
}

/** A yaw in whole degrees (0 to 359) from a direction in x and z: 0 faces +z, 90 faces +x */
export function yawOf(dx, dz, snap = 1) {
  const deg = (Math.atan2(dx, dz) * 180) / Math.PI;
  return ((Math.round(deg / snap) * snap) % 360 + 360) % 360;
}

function shade(f) {
  const s = Math.max(0, Math.min(1, f)) * (RAMP.length - 1);
  const i = Math.min(RAMP.length - 2, Math.floor(s)), k = s - i;
  const c = RAMP[i].map((a, j) => Math.round(a + (RAMP[i + 1][j] - a) * k));
  return `rgb(${c[0]}, ${c[1]}, ${c[2]})`;
}

function label(name) {
  return name.replace(/^ACTOR_/, "");
}

/** What the room's drawing needs, worked out once a room: floors by shade, walls, exits, voids and marks */
function prepare(room) {
  const v = room.vertices, t = room.triangles, kinds = room.kinds;
  const exits = new Set(room.exits || []), voids = new Set(room.voids || []);
  let lo = Infinity, hi = -Infinity;
  const floorTop = [];
  for (let i = 0; i < kinds.length; i++) {
    if (kinds[i] !== FLOOR) continue;
    const y = Math.max(v[3 * t[3 * i] + 1], v[3 * t[3 * i + 1] + 1], v[3 * t[3 * i + 2] + 1]);
    floorTop.push([i, y]);
    lo = Math.min(lo, y);
    hi = Math.max(hi, y);
  }
  const shades = Array.from({ length: SHADES }, () => []);
  for (const [i, y] of floorTop) {
    const f = hi > lo ? (y - lo) / (hi - lo) : 0.5;
    shades[Math.min(SHADES - 1, Math.floor(f * SHADES))].push(i);
  }
  const walls = [], exitTris = [], voidTris = [];
  for (let i = 0; i < kinds.length; i++) {
    if (exits.has(i)) exitTris.push(i);
    else if (kinds[i] === WALL) walls.push(i);
    if (voids.has(i)) voidTris.push(i);
  }
  const marks = [];
  for (const s of room.spawns || []) marks.push({ kind: "spawn", pos: s.pos, yaw: s.yaw, name: `Spawn ${s.spawn}` });
  for (const d of room.doors || []) marks.push({ kind: "door", pos: d.pos, yaw: d.yaw, name: label(d.actor) });
  for (const a of room.actors || []) marks.push({ kind: "actor", pos: a.pos, yaw: a.yaw, name: label(a.actor) });
  return { shades, walls, exitTris, voidTris, marks, lo, hi, floors: floorTop.length,
           skip: new Set([...exitTris, ...voidTris]) };
}

export function GameRoomPicker({ room, value, onChange, others = null }) {
  const box = useRef(null), canvas = useRef(null);
  const st = useRef({ view: null, size: [0, 0], fitted: null, prep: null, gesture: null, preview: null,
                      lastClick: null }).current;
  const props = useRef({});
  props.current = { room, value, onChange, others };
  const [hover, setHover] = useState(null);
  st.hover = hover; // (read by every draw, whichever render's closure asks for it)

  function toScreen(x, z) {
    const { cx, cz, scale } = st.view, [w, h] = st.size;
    return [(x - cx) * scale + w / 2, (z - cz) * scale + h / 2];
  }
  function toWorld(sx, sy) {
    const { cx, cz, scale } = st.view, [w, h] = st.size;
    return [(sx - w / 2) / scale + cx, (sy - h / 2) / scale + cz];
  }
  function fit() {
    const r = props.current.room, [w, h] = st.size;
    if (!r || !w || !h) return;
    const lo = r.bounds.min, hi = r.bounds.max;
    const dx = Math.max(hi[0] - lo[0], 200), dz = Math.max(hi[2] - lo[2], 200);
    st.view = { cx: (lo[0] + hi[0]) / 2, cz: (lo[2] + hi[2]) / 2,
                scale: Math.min(w / dx, h / dz) * (1 - 2 * FIT_MARGIN) };
    st.fitted = r;
  }

  function draw() {
    const c = canvas.current, r = props.current.room;
    if (!c) return;
    const ctx = c.getContext("2d"), dpr = window.devicePixelRatio || 1, [w, h] = st.size;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.fillStyle = COLORS.ground;
    ctx.fillRect(0, 0, w, h);
    if (!r || !st.view) return;
    if (st.prep?.room !== r) st.prep = { room: r, ...prepare(r) };
    const p = st.prep, v = r.vertices, t = r.triangles;
    const { cx, cz, scale } = st.view, ox = w / 2 - cx * scale, oz = h / 2 - cz * scale;
    const path = (tris) => {
      ctx.beginPath();
      for (const i of tris) {
        const a = 3 * t[3 * i], b = 3 * t[3 * i + 1], cc = 3 * t[3 * i + 2];
        ctx.moveTo(v[a] * scale + ox, v[a + 2] * scale + oz);
        ctx.lineTo(v[b] * scale + ox, v[b + 2] * scale + oz);
        ctx.lineTo(v[cc] * scale + ox, v[cc + 2] * scale + oz);
        ctx.closePath();
      }
    };
    ctx.lineJoin = "round";
    ctx.lineWidth = 0.75;
    p.shades.forEach((tris, k) => {
      if (!tris.length) return;
      ctx.fillStyle = ctx.strokeStyle = shade((k + 0.5) / SHADES);
      path(tris);
      ctx.fill();
      ctx.stroke(); // (no hairline seams between a floor's triangles)
    });
    if (p.voidTris.length) {
      ctx.fillStyle = COLORS.void;
      path(p.voidTris);
      ctx.fill();
    }
    for (const wb of r.water || []) {
      const [sx, sy] = [wb.x * scale + ox, wb.z * scale + oz];
      ctx.fillStyle = COLORS.water;
      ctx.fillRect(sx, sy, wb.xlen * scale, wb.zlen * scale);
      ctx.strokeStyle = COLORS.waterEdge;
      ctx.lineWidth = 1;
      ctx.strokeRect(sx, sy, wb.xlen * scale, wb.zlen * scale);
    }
    ctx.lineWidth = 1.25;
    ctx.strokeStyle = COLORS.wall;
    path(p.walls);
    ctx.stroke();
    if (p.exitTris.length) {
      ctx.strokeStyle = COLORS.exit;
      ctx.fillStyle = "rgba(242, 193, 78, 0.35)";
      ctx.lineWidth = 2;
      path(p.exitTris);
      ctx.fill();
      ctx.stroke();
    }
    for (const m of p.marks) drawMark(ctx, m, m.pos[0] * scale + ox, m.pos[2] * scale + oz, m === st.hover?.mark);
    for (const m of otherMarks()) drawMark(ctx, m, m.pos[0] * scale + ox, m.pos[2] * scale + oz, m.name === st.hover?.mark?.name);
    const val = st.preview || props.current.value;
    if (val && val.pos) drawValue(ctx, val.pos[0] * scale + ox, val.pos[2] * scale + oz, val.yaw || 0);
  }

  function drawMark(ctx, m, sx, sy, lit) {
    const r = lit ? 6 : 4;
    ctx.lineWidth = 1.5;
    ctx.strokeStyle = "#0b0d10";
    ctx.fillStyle = COLORS[m.kind];
    ctx.beginPath();
    if (m.kind === "spawn" && m.yaw != null) { // An arrow the way Link faces
      const a = (m.yaw * Math.PI) / 180, fx = Math.sin(a), fz = Math.cos(a);
      ctx.moveTo(sx + fx * r * 1.8, sy + fz * r * 1.8);
      ctx.lineTo(sx - fz * r - fx * r, sy + fx * r - fz * r);
      ctx.lineTo(sx + fz * r - fx * r, sy - fx * r - fz * r);
      ctx.closePath();
    } else if (m.kind === "door") {
      ctx.rect(sx - r, sy - r, 2 * r, 2 * r);
    } else if (m.kind === "other") { // Another place of the project's: a ring, a tick the way it faces
      ctx.strokeStyle = COLORS.other;
      ctx.lineWidth = 2.5;
      ctx.arc(sx, sy, r + 2, 0, 2 * Math.PI);
      if (m.yaw != null) {
        const a = (m.yaw * Math.PI) / 180;
        ctx.moveTo(sx + Math.sin(a) * (r + 2), sy + Math.cos(a) * (r + 2));
        ctx.lineTo(sx + Math.sin(a) * (r + 9), sy + Math.cos(a) * (r + 9));
      }
      ctx.stroke();
      return;
    } else {
      ctx.arc(sx, sy, r * 0.8, 0, 2 * Math.PI);
    }
    ctx.fill();
    ctx.stroke();
  }

  function drawValue(ctx, sx, sy, yaw) {
    const a = (yaw * Math.PI) / 180, fx = Math.sin(a), fz = Math.cos(a);
    ctx.strokeStyle = COLORS.value;
    ctx.fillStyle = COLORS.value;
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(sx, sy);
    ctx.lineTo(sx + fx * 30, sy + fz * 30);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(sx + fx * 38, sy + fz * 38);
    ctx.lineTo(sx + fx * 26 - fz * 7, sy + fz * 26 + fx * 7);
    ctx.lineTo(sx + fx * 26 + fz * 7, sy + fz * 26 - fx * 7);
    ctx.closePath();
    ctx.fill();
    ctx.beginPath();
    ctx.arc(sx, sy, 8, 0, 2 * Math.PI);
    ctx.fill();
    ctx.lineWidth = 2;
    ctx.strokeStyle = "#ffffff";
    ctx.stroke();
  }

  const redraw = useRef(0);
  function schedule() {
    if (!redraw.current) redraw.current = requestAnimationFrame(() => { redraw.current = 0; draw(); });
  }

  // The canvas follows its box's size; the view is fitted to a room the first time it's shown
  useEffect(() => {
    const ro = new ResizeObserver(() => {
      const b = box.current, c = canvas.current;
      if (!b || !c) return;
      const w = Math.max(1, b.clientWidth), h = Math.max(1, b.clientHeight), dpr = window.devicePixelRatio || 1;
      st.size = [w, h];
      c.width = Math.round(w * dpr);
      c.height = Math.round(h * dpr);
      c.style.width = w + "px";
      c.style.height = h + "px";
      if (!st.view || st.fitted !== props.current.room) fit();
      draw();
    });
    ro.observe(box.current);
    return () => { ro.disconnect(); cancelAnimationFrame(redraw.current); };
  }, []);
  useEffect(() => {
    if (st.fitted !== room) {
      st.lastClick = null;
      fit();
    }
    schedule();
  }, [room, value, hover, others]);

  function at(e) {
    const r = canvas.current.getBoundingClientRect();
    return [e.clientX - r.left, e.clientY - r.top];
  }
  function nearValue(sx, sy) {
    const val = props.current.value;
    if (!val || !val.pos || !st.view) return false;
    const [vx, vy] = toScreen(val.pos[0], val.pos[2]);
    return Math.hypot(sx - vx, sy - vy) <= HIT_PX;
  }
  function otherMarks() {
    return (props.current.others || []).filter((o) => o && Array.isArray(o.pos))
      .map((o) => ({ kind: "other", pos: o.pos, yaw: o.yaw, name: o.name || "Another place" }));
  }
  function markAt(sx, sy) {
    if (!st.prep) return null;
    let best = null, bestD = HIT_PX;
    for (const m of [...st.prep.marks, ...otherMarks()]) {
      const [mx, my] = toScreen(m.pos[0], m.pos[2]);
      const d = Math.hypot(sx - mx, sy - my);
      if (d <= bestD) { best = m; bestD = d; }
    }
    return best;
  }

  function onPointerDown(e) {
    if (e.button !== 0 || !st.view) return;
    const [sx, sy] = at(e);
    canvas.current.setPointerCapture(e.pointerId);
    st.gesture = { kind: "press", turn: nearValue(sx, sy), sx, sy, view: { ...st.view } };
    e.preventDefault();
  }
  function cursor(c) {
    if (canvas.current && canvas.current.style.cursor !== c) canvas.current.style.cursor = c;
  }
  function onPointerMove(e) {
    if (!st.view) return;
    const [sx, sy] = at(e), g = st.gesture;
    if (g && g.kind === "press" && Math.hypot(sx - g.sx, sy - g.sy) > CLICK_PX) g.kind = g.turn ? "yaw" : "pan";
    cursor(g && g.kind !== "press" ? "grabbing" : nearValue(sx, sy) ? "grab" : "crosshair");
    if (g && g.kind === "pan") {
      st.view = { ...g.view, cx: g.view.cx - (sx - g.sx) / g.view.scale, cz: g.view.cz - (sy - g.sy) / g.view.scale };
      schedule();
    } else if (g && g.kind === "yaw") {
      const val = props.current.value, [x, z] = toWorld(sx, sy);
      st.preview = { pos: val.pos, yaw: yawOf(x - val.pos[0], z - val.pos[2], e.shiftKey ? 45 : 1) };
      schedule();
    }
    if (!g || g.kind !== "pan") {
      const [x, z] = toWorld(sx, sy), m = markAt(sx, sy), r = props.current.room;
      const f = r ? floorAt(r, x, z) : null, p = st.prep;
      const what = !f || !p ? "" : p.exitTris.includes(f.tri) ? " · a loading zone" : p.voidTris.includes(f.tri)
        ? " · voids Link out" : "";
      setHover({ sx, sy, x, z, y: f ? f.y : null, what, mark: m });
    }
  }
  function onPointerUp(e) {
    const g = st.gesture;
    st.gesture = null;
    cursor("crosshair");
    if (!g || !st.view) return;
    const { room: r, value: val, onChange: change } = props.current;
    if (g.kind === "yaw" && st.preview) {
      const yaw = st.preview.yaw;
      st.preview = null;
      if (change && yaw !== (val.yaw || 0)) change({ pos: val.pos, yaw });
      schedule();
    } else if (g.kind === "press" && r) {
      const [x, z] = toWorld(g.sx, g.sy);
      // The same spot again: the next floor down (a ledge over the ground, the ground under a bridge)
      const again = st.lastClick && Math.hypot(g.sx - st.lastClick.sx, g.sy - st.lastClick.sy) <= CLICK_PX;
      const skip = st.prep && st.prep.skip;
      let f = floorAt(r, x, z, again ? st.lastClick.y : Infinity, skip);
      if (!f && again) f = floorAt(r, x, z, Infinity, skip);
      if (!f) { st.lastClick = null; return; }
      st.lastClick = { sx: g.sx, sy: g.sy, y: f.y };
      if (change) change({ pos: [Math.round(x), Math.round(f.y), Math.round(z)], yaw: val && val.yaw != null ? val.yaw : 0 });
    }
  }
  function zoom(sx, sy, k) {
    const [x, z] = toWorld(sx, sy), scale = Math.max(0.005, Math.min(20, st.view.scale * k)), [w, h] = st.size;
    st.view = { scale, cx: x - (sx - w / 2) / scale, cz: z - (sy - h / 2) / scale };
    schedule();
  }
  function onWheel(e) {
    if (!st.view) return;
    e.preventDefault();
    const [sx, sy] = at(e);
    zoom(sx, sy, Math.exp(-e.deltaY * (e.deltaMode ? 0.05 : 0.0015)));
  }
  function onKeyDown(e) { // +/- zoom, the arrows pan, F fits
    if (!st.view) return;
    const [w, h] = st.size, step = 0.1 / st.view.scale;
    const pan = { ArrowLeft: [-w, 0], ArrowRight: [w, 0], ArrowUp: [0, -h], ArrowDown: [0, h] }[e.key];
    if (pan) {
      st.view = { ...st.view, cx: st.view.cx + pan[0] * step, cz: st.view.cz + pan[1] * step };
      schedule();
    } else if (e.key === "+" || e.key === "=" || e.key === "-") {
      zoom(w / 2, h / 2, e.key === "-" ? 1 / 1.25 : 1.25);
    } else if (e.key === "f" || e.key === "F") {
      fit();
      schedule();
    } else {
      return;
    }
    e.preventDefault();
  }
  useEffect(() => {
    const c = canvas.current; // (a wheel listener that isn't passive, so the page doesn't scroll)
    c.addEventListener("wheel", onWheel, { passive: false });
    return () => c.removeEventListener("wheel", onWheel);
  }, []);

  // For the dev page and the tests: the view's mapping, and the room's floor under a point
  useEffect(() => {
    box.current.picker = { toScreen: (x, z) => (st.view ? toScreen(x, z) : null), toWorld, fit: () => { fit(); draw(); },
                           view: () => ({ ...st.view }),
                           floorAt: (x, z) => (props.current.room ? floorAt(props.current.room, x, z) : null) };
  }, []);

  const noFloor = room && room.kinds && !room.kinds.includes(FLOOR);
  const tip = hover && (hover.mark || hover.y != null) ? hover : null;
  const [bw, bh] = st.size, left = tip && tip.sx > bw - 260, up = tip && tip.sy > bh - 60; // (kept in its box)
  return html`
    <div ref=${box} class="game-room-picker" style="position: relative; width: 100%; height: 100%; min-height: 160px;
         overflow: hidden; background: ${COLORS.ground}; user-select: none; touch-action: none;">
      <canvas ref=${canvas} tabindex="0" aria-label=${room ? `${room.name}, room ${room.room}, from above` : "No room"}
              style="display: block; cursor: crosshair;"
              onPointerDown=${onPointerDown} onPointerMove=${onPointerMove} onPointerUp=${onPointerUp}
              onPointerCancel=${() => { st.gesture = null; st.preview = null; schedule(); }}
              onPointerLeave=${() => setHover(null)} onKeyDown=${onKeyDown} />
      <button type="button" title="Fit the room in the view (F)" onClick=${() => { fit(); schedule(); }}
              style="position: absolute; right: 8px; top: 8px; padding: 2px 10px; font: 12px system-ui, sans-serif;
                     color: ${COLORS.text}; background: rgba(11, 13, 16, 0.75); border: 1px solid #3a434d;
                     border-radius: 4px; cursor: pointer;">Fit</button>
      ${tip && html`<div class="game-room-picker-tip" style="position: absolute;
          ${left ? `right: ${bw - tip.sx + 14}px` : `left: ${tip.sx + 14}px`};
          ${up ? `bottom: ${bh - tip.sy + 10}px` : `top: ${tip.sy + 10}px`}; pointer-events: none; padding: 2px 6px; border-radius: 4px; font: 12px/1.4 system-ui,
          sans-serif; color: ${COLORS.text}; background: rgba(11, 13, 16, 0.85); white-space: nowrap;">
          ${tip.mark ? html`<b>${tip.mark.name}</b>${tip.mark.yaw != null ? ` · faces ${tip.mark.yaw}°` : ""}<br/>` : ""}
          ${tip.y != null ? `floor ${Math.round(tip.y)}${tip.what} · x ${Math.round(tip.x)}, z ${Math.round(tip.z)}`
                          : `x ${Math.round(tip.x)}, z ${Math.round(tip.z)}`}
        </div>`}
      ${room && html`<div style="position: absolute; left: 8px; bottom: 6px; pointer-events: none; font: 12px system-ui,
          sans-serif; color: ${COLORS.text}; opacity: 0.85;">
          ${noFloor ? "This room has no floor of its own to put a place on (what's drawn there stands on an actor)."
                    : "Click a floor to put it there (again: the floor below) · drag from its mark to turn it · " +
                      "wheel or +/− to zoom, drag or arrows to pan"}
        </div>`}
    </div>`;
}
