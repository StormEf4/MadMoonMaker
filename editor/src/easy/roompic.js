// A room from above, small (the room strip's tiles, the welcome's examples): its floor in its look's own colour, the
// lighter the higher (a pit dark, water blue, a way out amber), its walls, its scenery and what's put in it as dots in
// the 3D view's colours, and where Link comes in as a green dot; on the plan's dark stage, in both themes. A grid room is
// read by its cells and legend, a box room by its box (map/geometry.js's roomPlan, the map's own reading of a room).
//
// And a room's fullness, from the meter (checks.js useMeter): the largest share of its readings (the actors' heap,
// through its worst door; its objects and their slots), green under the meter's warning, amber past it, red past full.
import { html, useEffect, useRef } from "../lib/html.js";
import { contentsOf, roomPlan, spotOf } from "../map/geometry.js";
import { canvasFont } from "../ui/index.js";
import { MAP, thingColour } from "../rooms/plan.js";

const arr = (v) => (Array.isArray(v) ? v : []);

// A floor's colour, the lighter the higher (as the map's rooms are)
function shaded(colour, y, lo, hi) {
  const f = 0.8 + 0.5 * (hi - lo < 1 ? 0.4 : (y - lo) / (hi - lo));
  return `rgb(${colour.map((v) => Math.min(255, Math.round(v * f + 10))).join(", ")})`;
}

function draw(canvas, room, index, spawns, w, h) {
  const dpr = Math.min(2, window.devicePixelRatio || 1);
  canvas.width = Math.round(w * dpr);
  canvas.height = Math.round(h * dpr);
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  ctx.fillStyle = MAP.ground;
  ctx.fillRect(0, 0, w, h);
  const p = room && typeof room === "object" ? roomPlan(room, index) : null;
  if (!p) {
    ctx.fillStyle = MAP.letter;
    ctx.font = `600 ${Math.round(h * 0.4)}px ${canvasFont()}`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText("?", w / 2, h / 2);
    return;
  }
  const pad = Math.max(4, Math.round(Math.min(w, h) * 0.08));
  const sw = Math.max(1, p.x1 - p.x0), sh = Math.max(1, p.z1 - p.z0);
  const s = Math.min((w - 2 * pad) / sw, (h - 2 * pad) / sh);
  const ox = (w - s * sw) / 2 - p.x0 * s, oz = (h - s * sh) / 2 - p.z0 * s;
  const X = (x) => ox + x * s, Z = (z) => oz + z * s;
  // the floors' heights: the room's lowest to its highest
  let lo = Infinity, hi = -Infinity;
  for (const c of p.cells.values()) {
    if (c.kind === "pit") continue;
    for (const y of [c.y, c.y1]) {
      if (typeof y === "number") {
        lo = Math.min(lo, y);
        hi = Math.max(hi, y);
      }
    }
  }
  if (lo === Infinity) lo = hi = 0;
  for (const c of p.cells.values()) {
    const x0 = X(p.xs[c.i]), z0 = Z(p.zs[c.j]);
    const cw = X(p.xs[c.i + 1]) - x0, ch = Z(p.zs[c.j + 1]) - z0;
    ctx.fillStyle = c.kind === "pit" ? MAP.pit : c.exit !== undefined ? MAP.exit :
      shaded(c.colour, typeof c.y1 === "number" ? (c.y + c.y1) / 2 : c.y, lo, hi);
    ctx.fillRect(x0, z0, cw + 0.6, ch + 0.6);  // (+0.6: no seams between cells)
    if (typeof c.water === "number" && c.kind !== "pit") {
      ctx.fillStyle = MAP.water;
      ctx.fillRect(x0, z0, cw + 0.6, ch + 0.6);
    }
  }
  // the walls: the outline of its cells
  ctx.strokeStyle = MAP.wall;
  ctx.lineWidth = Math.max(1, Math.min(2, s * 12));
  ctx.lineCap = "square";
  ctx.beginPath();
  for (const [axis, at, u0, u1] of p.outline) {
    if (axis === 0) {
      ctx.moveTo(X(at), Z(u0));
      ctx.lineTo(X(at), Z(u1));
    } else {
      ctx.moveTo(X(u0), Z(at));
      ctx.lineTo(X(u1), Z(at));
    }
  }
  ctx.stroke();
  // scenery, what's put in it, and where Link comes in
  const r = Math.max(1.6, Math.min(3.4, s * 26));
  for (const t of contentsOf(p, "")) {
    if (t.type === "exit" || !t.pos) continue;
    const [x, z] = [X(t.pos[0]), Z(t.pos[1])];
    if (t.type === "piece") {
      ctx.fillStyle = MAP.piece;
      ctx.fillRect(x - r, z - r, 2 * r, 2 * r);
    } else {
      ctx.beginPath();
      ctx.arc(x, z, r, 0, Math.PI * 2);
      ctx.fillStyle = thingColour(t.kind);
      ctx.fill();
      ctx.lineWidth = 1;
      ctx.strokeStyle = MAP.ink;
      ctx.stroke();
    }
  }
  for (const sp of spawns) {
    const at = spotOf(p, sp);
    if (!at) continue;
    ctx.beginPath();
    ctx.arc(X(at[0]), Z(at[1]), r + 0.8, 0, Math.PI * 2);
    ctx.fillStyle = MAP.spawn;
    ctx.fill();
    ctx.lineWidth = 1.2;
    ctx.strokeStyle = MAP.ink;
    ctx.stroke();
  }
}

// The spawns of a scene in its room `index` (a spawn with no room is the first room's)
export function spawnsIn(scene, room, index) {
  const name = room && room.name;
  return arr(scene && scene.spawns).filter((s) => s && typeof s === "object" &&
    (s.room === undefined ? index === 0 : s.room === name || s.room === index));
}

export function RoomPic({ room, index = 0, scene = null, width = 112, height = 64, class: cls = "" }) {
  const ref = useRef(null);
  const spawns = scene ? spawnsIn(scene, room, index) : [];
  useEffect(() => {
    if (ref.current) draw(ref.current, room, index, spawns, width, height);
  }, [room, index, width, height, scene && scene.spawns]);
  return html`<canvas ref=${ref} class=${"room-pic " + cls} aria-hidden="true"
    style=${{ width: width + "px", height: height + "px" }} />`;
}

// How full one of the meter's readings is, 0 for a room with nothing in it: what the game itself needs (the reading's
// "empty", already half to two thirds of the limit) is left out, the line the check warns past is at three quarters and
// the limit at 1, so the bar's last quarter is where to take care
const WARN_AT = 0.75;
function filled(m, warn) {
  const share = typeof m.share === "number" ? m.share : m.limit ? m.used / m.limit : 0;
  if (share >= 1) return share;
  const from = typeof m.empty === "number" && m.limit ? Math.min(m.empty / m.limit, 1) : 0;
  if (share <= from) return 0;
  if (from >= warn) return WARN_AT + (1 - WARN_AT) * (share - from) / (1 - from);
  return share <= warn ? WARN_AT * (share - from) / (warn - from) : WARN_AT + (1 - WARN_AT) * (share - warn) / (1 - warn);
}

// A room's fullness: {share (0 to 1 and past it), pct, level: "ok" | "warn" | "over", words}, or null before it's
// measured
export function fullness(measures, si, ri) {
  if (!measures) return null;
  const s = arr(measures.scenes).find((x) => x && x.path === `/scenes/${si}`) || arr(measures.scenes)[si];
  const r = s && arr(s.rooms).find((x) => x && x.path === `/scenes/${si}/rooms/${ri}`);
  if (!r) return null;
  const parts = [r.heap_door || r.heap, r.objects, r.object_slots].filter((m) => m && typeof m === "object");
  if (!parts.length) return null;
  const warn = typeof measures.warn_share === "number" ? measures.warn_share : 0.8;
  const share = Math.max(...parts.map((m) => filled(m, warn)));
  const pct = Math.round(share * 100);
  const level = share > 1 ? "over" : share > WARN_AT ? "warn" : "ok";
  const words = level === "over" ? `This room is too full (${pct}%): the game can't hold it all. Take something out.` :
    level === "warn" ? `This room is ${pct}% full: nearly all the game can hold in one room.` :
    pct ? `This room is ${pct}% full.` : "This room has plenty of space left.";
  return { share, pct, level, words };
}
