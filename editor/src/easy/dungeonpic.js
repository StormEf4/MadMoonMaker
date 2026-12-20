// A dungeon from above, small (the welcome's examples): every room of a scene where its place on the map puts it, its
// floors in the map's own colours (map/plan.js drawingOf: each cell's look, shaded by its height across the dungeon),
// water over them, its walls, the doors between rooms as dots in their kind's colour, what's put in it as small dots,
// and where Link comes in as a green one. Drawn as an SVG in the game's units, so it's sharp at any size; the stage
// behind it (the plan's dark ground) is the card's.
import { html, useMemo } from "../lib/html.js";
import * as g from "../map/geometry.js";
import { WAY_COLOURS, drawingOf, heightRange, thingColour } from "../map/plan.js";

const arr = (v) => (Array.isArray(v) ? v : []);
const obj = (v) => (v && typeof v === "object" && !Array.isArray(v) ? v : {});

// The drawing of a scene, worked out once: {view: [x, z, w, h], rooms, doors, things, start}, or null
export function dungeonDrawing(scene) {
  const plans = g.plansOf(scene);
  if (!plans.some(Boolean)) return null;
  const [lo, hi] = heightRange(plans);
  const b = [Infinity, Infinity, -Infinity, -Infinity];
  for (const p of plans) {
    if (!p) continue;
    b[0] = Math.min(b[0], p.x0);
    b[1] = Math.min(b[1], p.z0);
    b[2] = Math.max(b[2], p.x1);
    b[3] = Math.max(b[3], p.z1);
  }
  const rooms = plans.map((p) => (p ? drawingOf(p, lo, hi) : null)).filter(Boolean);
  const ways = g.placeWays(plans, scene);
  const doors = ways.map((w, n) => (w && w.pos ? { x: w.pos[0], z: w.pos[1],
    kind: obj(arr(obj(scene).doors)[n]).kind || "door" } : null)).filter(Boolean);
  const things = [];
  for (const p of plans) {
    for (const t of g.contentsOf(p, "")) {
      if (t.type !== "exit" && t.pos) things.push({ x: t.pos[0], z: t.pos[1], piece: t.type === "piece", kind: t.kind });
    }
  }
  let start = null;
  const sp = arr(obj(scene).spawns)[0];
  if (sp) {
    const name = obj(sp).room;
    const p = plans.find((q) => q && (name === undefined ? q.index === 0 : q.name === name || q.index === name));
    const at = p ? g.spotOf(p, sp) : null;
    if (at) start = { x: at[0], z: at[1] };
  }
  return { bounds: b, rooms, doors, things, start, count: plans.filter(Boolean).length };
}

export function DungeonPic({ scene, width = 200, height = 112, class: cls = "" }) {
  const d = useMemo(() => dungeonDrawing(scene), [scene]);
  if (!d) return html`<svg class=${"dungeon-pic " + cls} width=${width} height=${height} aria-hidden="true" />`;
  const [x0, z0, x1, z1] = d.bounds;
  const bw = Math.max(1, x1 - x0), bh = Math.max(1, z1 - z0);
  const pad = 0.09 * Math.max(bw, bh * width / height);
  const vw = bw + 2 * pad, vh = bh + 2 * pad;
  // (the view's units a pixel: what the marks' sizes are given in)
  const px = Math.max(vw / width, vh / height);
  return html`<svg class=${"dungeon-pic " + cls} width=${width} height=${height} aria-hidden="true"
    viewBox=${`${x0 - pad} ${z0 - pad} ${vw} ${vh}`} preserveAspectRatio="xMidYMid meet">
    ${d.rooms.map((r, i) => html`<g key=${i}>
      ${r.runs.map((u, n) => html`<rect key=${n} x=${u.x} y=${u.z} width=${u.w + px * 0.5} height=${u.h + px * 0.5}
        fill=${u.fill} />`)}
      ${r.water.map((u, n) => html`<rect key=${"w" + n} x=${u.x} y=${u.z} width=${u.w} height=${u.h}
        fill="rgba(60, 130, 220, .5)" />`)}
      <path d=${r.walls} fill="none" stroke="#e8edf4" stroke-width=${1.6 * px} stroke-linecap="square" />
    </g>`)}
    ${d.things.map((t, n) => (t.piece ? html`<rect key=${"t" + n} x=${t.x - 1.6 * px} y=${t.z - 1.6 * px}
      width=${3.2 * px} height=${3.2 * px} fill="#c9c1b0" />` : html`<circle key=${"t" + n} cx=${t.x} cy=${t.z}
      r=${2 * px} fill=${thingColour(t.kind)} stroke="#0d1014" stroke-width=${0.7 * px} />`))}
    ${d.doors.map((o, n) => html`<circle key=${"d" + n} cx=${o.x} cy=${o.z} r=${3.4 * px}
      fill=${WAY_COLOURS[o.kind] || WAY_COLOURS.door} stroke="#0d1014" stroke-width=${1.2 * px} />`)}
    ${d.start ? html`<circle cx=${d.start.x} cy=${d.start.z} r=${4.2 * px} fill="#3ddc84" stroke="#0d1014"
      stroke-width=${1.3 * px} />` : null}
  </svg>`;
}
