// A room of the project's from above, small: its floor (a box, or its grid's cells: floors by height, pits, water,
// slopes and stairs), the things put in it, and one of three things picked on it: a spot (a click, or the spot dragged),
// an area (dragged out, moved and resized by its corners) or a walk of points (a click adds one, a point is dragged).
// +x is east (right), +z south (down), as the yaw dial has it. Everything is in the game's units, snapped to 10; a drag
// is one change, given as the pointer's let go.
//
//   html`<${RoomPlan} room=${room} things=${room.put} current=${k} spot=${[x, z]} onSpot=${(x, z, y) => ...} />`
//   area=${[x0, z0, x1, z1]} onArea=${(box) => ...}      points=${[[x, y, z], ...]} onPoints=${(list) => ...}
import { html, useRef, useState } from "../lib/html.js";

const SNAP = 10;
const snap = (v) => Math.round(v / SNAP) * SNAP;
const NO_CELL = ". ";

// The room's shape: {x0, z0, x1, z1, floor, size, cells: [{i, j, x0, z0, x1, z1, kind, h}] (a grid's), box}
export function roomGeom(room) {
  const r = room && typeof room === "object" ? room : {};
  const floor = typeof r.floor === "number" ? r.floor : 0;
  if (Array.isArray(r.box) && r.box.length === 4 && r.box.every((v) => typeof v === "number")) {
    const [a, b, c, d] = r.box;
    return { box: true, x0: Math.min(a, c), z0: Math.min(b, d), x1: Math.max(a, c), z1: Math.max(b, d), floor,
             size: 100, cells: [] };
  }
  const rows = Array.isArray(r.cells) ? r.cells.map((row) => String(row)) : [];
  const at = Array.isArray(r.at) && r.at.length === 2 ? r.at : [0, 0];
  const size = typeof r.cell === "number" && r.cell > 0 ? r.cell : 100;
  const legend = r.legend && typeof r.legend === "object" ? r.legend : {};
  const cells = [];
  let cols = 0;
  rows.forEach((row, j) => {
    cols = Math.max(cols, row.length);
    [...row].forEach((ch, i) => {
      if (NO_CELL.includes(ch)) return;
      const b = legend[ch];
      let kind = "floor", h = 0, water = null;
      if (typeof b === "number") h = b;
      else if (b === "pit") kind = "pit";
      else if (b && typeof b === "object") {
        if (b.pit) kind = "pit";
        else if (b.slope || b.stairs) {
          kind = b.slope ? "slope" : "stairs";
          h = ((typeof b.from === "number" ? b.from : 0) + (typeof b.to === "number" ? b.to : 0)) / 2;
        } else h = typeof b.floor === "number" ? b.floor : 0;
        if (typeof b.water === "number") water = b.water;
      } else kind = "unknown";
      cells.push({ i, j, x0: at[0] + i * size, z0: at[1] + j * size, x1: at[0] + (i + 1) * size,
                   z1: at[1] + (j + 1) * size, kind, h, water });
    });
  });
  return { box: false, x0: at[0], z0: at[1], x1: at[0] + cols * size, z1: at[1] + rows.length * size, floor, size,
           cells };
}

// The floor's height under (x, z): null where there's none (no cell, or a pit)
export function floorAt(g, x, z) {
  if (g.box) return x >= g.x0 && x <= g.x1 && z >= g.z0 && z <= g.z1 ? g.floor : null;
  const c = g.cells.find((k) => x >= k.x0 && x < k.x1 && z >= k.z0 && z < k.z1);
  return c && c.kind !== "pit" ? g.floor + c.h : null;
}

// Where a thing stands: [x, y, z], from its pos or its cell's middle (on its floor)
export function thingSpot(g, t) {
  if (!t || typeof t !== "object") return null;
  if (Array.isArray(t.pos) && t.pos.length === 3) return t.pos.map((v) => (typeof v === "number" ? v : 0));
  if (Array.isArray(t.cell) && t.cell.length === 2 && !g.box) {
    const x = g.x0 + (t.cell[0] + 0.5) * g.size, z = g.z0 + (t.cell[1] + 0.5) * g.size;
    const y = floorAt(g, x, z);
    return [x, y === null ? g.floor : y, z];
  }
  return null;
}

// The room's middle, on its floor
export function middleOf(g) {
  const x = snap((g.x0 + g.x1) / 2), z = snap((g.z0 + g.z1) / 2);
  const y = floorAt(g, x, z);
  return [x, y === null ? g.floor : y, z];
}

const MARK = { chest: "C", switch: "S", pot: "P", crate: "B", torch: "T", block: "K", enemy: "E", creature: "E", pickup: "$",
               event: "!", thing: "*", person: "@", sign: "i", item: "I", boss: "X", actor: "A" };

export function RoomPlan({ room, things = [], current = -1, spot = null, onSpot = null, area = null, onArea = null,
                           points = null, onPoints = null, maxPoints = 4, height = 220, label = "the room from above" }) {
  const g = roomGeom(room);
  const svg = useRef(null);
  const [drag, setDrag] = useState(null); // {what, start, orig, now}
  const w = Math.max(g.x1 - g.x0, 100), d = Math.max(g.z1 - g.z0, 100);
  const pad = Math.max(w, d) * 0.06;
  const unit = Math.max(w, d) / 100;  // (a mark's size, in the game's units)
  const world = (e) => {
    const el = svg.current;
    const m = el.getScreenCTM();
    if (!m) return [0, 0];
    const pt = el.createSVGPoint();
    pt.x = e.clientX;
    pt.y = e.clientY;
    const p = pt.matrixTransform(m.inverse());
    return [p.x, p.y];
  };
  const clampX = (x) => Math.max(g.x0, Math.min(g.x1, x));
  const clampZ = (z) => Math.max(g.z0, Math.min(g.z1, z));

  // What's shown: the drag's state while one goes on, else the props'
  let shownSpot = spot, shownArea = area, shownPoints = points;
  if (drag && drag.now) {
    if (drag.what === "spot") shownSpot = drag.now;
    else if (drag.what === "area") shownArea = drag.now;
    else if (drag.what === "point") shownPoints = drag.now;
  }

  const begin = (e, what, extra = {}) => {
    if (e.button !== 0) return;
    e.stopPropagation();
    e.preventDefault();
    svg.current.setPointerCapture(e.pointerId);
    setDrag({ what, start: world(e), now: null, moved: false, ...extra });
  };
  const onDown = (e) => {
    if (e.button !== 0) return;
    const [x, z] = world(e);
    if (onArea) {
      // A new area from here (the old one replaced)
      begin(e, "area", { mode: "new", orig: [snap(x), snap(z), snap(x), snap(z)] });
    } else if (onPoints && Array.isArray(points) && points.length < maxPoints) {
      const y = floorAt(g, x, z);
      onPoints([...points, [snap(clampX(x)), y === null ? g.floor : y, snap(clampZ(z))]]);
    } else if (onSpot) {
      begin(e, "spot", { orig: [x, z] });
    }
  };
  const onMove = (e) => {
    if (!drag) return;
    const [x, z] = world(e);
    const dx = x - drag.start[0], dz = z - drag.start[1];
    const moved = drag.moved || Math.abs(dx) + Math.abs(dz) > unit;
    let now = null;
    if (drag.what === "spot") now = [snap(clampX(x)), snap(clampZ(z))];
    else if (drag.what === "area") {
      const [a0, b0, a1, b1] = drag.orig;
      if (drag.mode === "move") now = [a0 + snap(dx), b0 + snap(dz), a1 + snap(dx), b1 + snap(dz)];
      else if (drag.mode === "new") now = [snap(drag.start[0]), snap(drag.start[1]), snap(x), snap(z)];
      else {
        // a corner: 0 the low x and z, 1 high x low z, 2 high both, 3 low x high z
        const c = drag.mode;
        now = [c === 0 || c === 3 ? snap(x) : a0, c === 0 || c === 1 ? snap(z) : b0,
               c === 1 || c === 2 ? snap(x) : a1, c === 2 || c === 3 ? snap(z) : b1];
      }
    } else if (drag.what === "point") {
      const list = drag.orig.map((p) => p.slice());
      const y = floorAt(g, x, z);
      list[drag.index] = [snap(clampX(x)), y === null ? list[drag.index][1] : y, snap(clampZ(z))];
      now = list;
    }
    setDrag({ ...drag, now, moved });
  };
  const onUp = (e) => {
    if (!drag) return;
    const d0 = drag;
    setDrag(null);
    if (svg.current.hasPointerCapture(e.pointerId)) svg.current.releasePointerCapture(e.pointerId);
    if (d0.what === "spot") {
      const [x, z] = d0.now || [snap(clampX(d0.start[0])), snap(clampZ(d0.start[1]))];
      const y = floorAt(g, x, z);
      onSpot(x, z, y === null ? g.floor : y);
    } else if (d0.what === "area" && d0.now) {
      const [a0, b0, a1, b1] = d0.now;
      const box = [Math.min(a0, a1), Math.min(b0, b1), Math.max(a0, a1), Math.max(b0, b1)];
      if (box[2] - box[0] >= SNAP && box[3] - box[1] >= SNAP) onArea(box);
    } else if (d0.what === "point" && d0.now) onPoints(d0.now);
    else if (d0.what === "thing" && onSpot && !d0.moved) onSpot(d0.spot[0], d0.spot[2], d0.spot[1]);
  };

  const cells = g.box ? html`<rect class="pp-floor" x=${g.x0} y=${g.z0} width=${g.x1 - g.x0} height=${g.z1 - g.z0} />` :
    g.cells.map((c) => html`<rect class=${"pp-cell pp-" + c.kind + (c.water !== null ? " pp-water" : "")}
      x=${c.x0} y=${c.z0} width=${c.x1 - c.x0} height=${c.z1 - c.z0}
      style=${c.kind === "floor" && c.h ? `fill-opacity:${Math.max(0.35, 1 - Math.abs(c.h) / 400)}` : ""} />`);
  const marks = (things || []).map((t, k) => {
    const p = thingSpot(g, t);
    if (!p) return null;
    const on = k === current;
    const r = unit * (on ? 2.6 : 1.9);
    return html`<g class=${"pp-thing" + (on ? " on" : "") + (onSpot ? " pickable" : "")} key=${k}
      transform=${`translate(${p[0]} ${p[2]})`}
      onPointerDown=${onSpot && !on ? (e) => begin(e, "thing", { spot: [p[0], p[1], p[2]] }) : null}>
      <title>${(t && t.name) || (t && t.kind) || "a thing"}</title>
      <circle r=${r} /><text y=${r * 0.38} font-size=${r * 1.15}>${MARK[t && t.kind] || "?"}</text></g>`;
  });
  let areaEl = null;
  if (Array.isArray(shownArea) && shownArea.length >= 4) {
    const [a0, b0, a1, b1] = shownArea;
    const x = Math.min(a0, a1), z = Math.min(b0, b1), aw = Math.abs(a1 - a0), ad = Math.abs(b1 - b0);
    const corners = [[x, z], [x + aw, z], [x + aw, z + ad], [x, z + ad]];
    const box = [x, z, x + aw, z + ad];
    areaEl = html`<g class="pp-area">
      <rect x=${x} y=${z} width=${aw} height=${ad} class=${onArea ? "movable" : ""}
        onPointerDown=${onArea ? (e) => begin(e, "area", { mode: "move", orig: box }) : null} />
      ${onArea ? corners.map(([cx, cz], i) => html`<rect class="pp-handle" key=${i} x=${cx - unit * 1.3}
        y=${cz - unit * 1.3} width=${unit * 2.6} height=${unit * 2.6} data-corner=${i}
        onPointerDown=${(e) => begin(e, "area", { mode: i, orig: box })} />`) : null}</g>`;
  }
  let pointsEl = null;
  if (Array.isArray(shownPoints) && shownPoints.length) {
    const pts = shownPoints.filter((p) => Array.isArray(p) && p.length === 3);
    pointsEl = html`<g class="pp-walk">
      ${pts.length > 1 ? html`<polyline points=${pts.map((p) => `${p[0]},${p[2]}`).join(" ")} />` : null}
      ${pts.map((p, i) => html`<g key=${i} class=${onPoints ? "movable" : ""} transform=${`translate(${p[0]} ${p[2]})`}
        data-point=${i} onPointerDown=${onPoints ? (e) => begin(e, "point", { index: i, orig: pts }) : null}>
        <circle r=${unit * 2.2} /><text y=${unit * 0.8} font-size=${unit * 2.4}>${i + 1}</text></g>`)}
    </g>`;
  }
  const spotEl = Array.isArray(shownSpot) ? html`<g class="pp-spot" transform=${`translate(${shownSpot[0]} ${shownSpot[1]})`}>
    <circle r=${unit * 2.4} /><line x1=${-unit * 4} x2=${unit * 4} /><line y1=${-unit * 4} y2=${unit * 4} /></g>` : null;
  return html`<div class="pp-plan" style=${`height:${height}px`}>
    <svg ref=${svg} viewBox=${`${g.x0 - pad} ${g.z0 - pad} ${w + 2 * pad} ${d + 2 * pad}`} role="img"
      aria-label=${label} preserveAspectRatio="xMidYMid meet"
      class=${onArea ? "draws" : onSpot || onPoints ? "picks" : ""}
      onPointerDown=${onDown} onPointerMove=${onMove} onPointerUp=${onUp} onPointerCancel=${() => setDrag(null)}>
      ${cells}${areaEl}${pointsEl}${marks}${spotEl}
    </svg>
  </div>`;
}
