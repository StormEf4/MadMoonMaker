// The path of the chosen part on its room's plan, or on the big 3D view (rooms/overlays.js): a moving platform's, a
// guard's beat, a thing's that goes along one (rooms/paths.js). A line from the part to each of its stops in turn, with arrows
// the way it goes (and on to the part again where it goes round and round), a platform's outline at each; the stops,
// numbered, that a drag moves (or the arrow keys), and a + on each leg that makes one more there. A click on a stop has
// the rest: taken away, and a platform's put higher or lower. Each is one step of the undo; a stop let go behind a wall
// goes back, with why. The stands a boss of the game's own comes up at (boss/stands.js) are numbered and dragged the same,
// with no way drawn between them. A statue Link pushes has the square it's home on shown instead.
import { html, useEffect, useRef, useState } from "../lib/html.js";
import { get, join } from "../lib/pointer.js";
import { store, useProject } from "../store.js";
import { sfx } from "../ui/sfx.js";
import { toast } from "../ui/index.js";
import { APART, LEAST, standsOf } from "../boss/stands.js";
import { goesAlong } from "../people/enemies.js";
import { cellOfPoint, gridOf } from "../rooms/model.js";
import { homeOf } from "../props/parts.js";
import { footprint, topOf } from "../rooms/movers.js";
import { blocked, stopIn, stopPut, stopRaised, withoutStop } from "../rooms/paths.js";
import { carriesOver, hasPath, isGrid, pathOf } from "../rooms/spots.js";
import { usePlanView } from "./overlay.js";

const COLOUR = "#7fe3ff", BAD = "#ff6b61", INK = "#0d1014";
const CLICK = 4;    // px: a press that moves less is a click
const RAISE = 20;   // how far Higher and Lower put a platform's stop
// What's shown of a part, each a list of places: where it's kept, the fewest there may be, whether they're gone along one
// after another, and its words
const PATH = { field: "path", least: 1, way: true, one: "stop", few: "It needs one stop at least",
               add: "add a stop to its path", move: "move a stop of its path", away: "take a stop away",
               title: "Where it goes: drag it, or click it for more",
               help: "Drag it where it should go. The + on the line adds another." };
const STANDS = { field: "stands", least: LEAST, way: false, one: "stand", few: `It needs ${LEAST} stands at least`,
                 move: "move one of its stands", away: "take a stand away",
                 title: "A place it comes up at: drag it, or click it for more",
                 help: `Drag it where it should come up. It has ${LEAST} at least.` };

const rounds = (v) => !!v.round || goesAlong(v);
// The legs of it, on the screen: [{from, to, back (the way round to the part again)}]
function legsOf(plan, v, stops, what) {
  if (!what.way) return [];
  const at = stops.map((p) => p && plan.toScreen(p[0], p[2], p[1] + (carriesOver(v) ? topOf(v) : 0)));
  const legs = at.slice(1).map((to, k) => ({ from: at[k], to, back: false }));
  if (rounds(v) && at.length > 2) legs.push({ from: at[at.length - 1], to: at[0], back: true });
  return legs.filter((l) => l.from && l.to);
}

function drawPath(ctx, plan, s) {
  if (!s) return;
  const { room, v, why, what } = s, stops = pathOf(room, v), colour = why ? BAD : COLOUR;
  if (carriesOver(v)) {  // (its outline at every stop: what it covers there)
    ctx.lineWidth = 2;
    ctx.strokeStyle = colour;
    for (const p of stops) {
      const corners = p && footprint(room, { ...v, pos: p, cell: undefined });
      if (!corners) continue;
      ctx.beginPath();
      for (const [x, z] of corners) ctx.lineTo(...plan.toScreen(x, z, p[1] + topOf(v)));
      ctx.closePath();
      ctx.globalAlpha = 0.16;
      ctx.fillStyle = colour;
      ctx.fill();
      ctx.globalAlpha = 0.8;
      ctx.stroke();
      ctx.globalAlpha = 1;
    }
  }
  for (const { from, to, back } of legsOf(plan, v, stops, what)) {
    const line = (w, c) => {
      ctx.beginPath();
      ctx.moveTo(...from);
      ctx.lineTo(...to);
      ctx.lineWidth = w;
      ctx.strokeStyle = c;
      ctx.stroke();
    };
    ctx.lineCap = "round";
    ctx.setLineDash([]);
    line(7, INK);
    ctx.setLineDash(back ? [4, 8] : [10, 7]);
    line(3.5, colour);
    ctx.setLineDash([]);
    const far = Math.hypot(to[0] - from[0], to[1] - from[1]);
    if (far > 40) arrow(ctx, from, to, 0.72, colour);
    if (far > 40 && !rounds(v)) arrow(ctx, to, from, 0.72, colour);  // (there and back)
  }
}

function arrow(ctx, from, to, at, colour) {
  const a = Math.atan2(to[1] - from[1], to[0] - from[0]);
  const [x, y] = [from[0] + (to[0] - from[0]) * at, from[1] + (to[1] - from[1]) * at];
  ctx.beginPath();
  ctx.moveTo(x + Math.cos(a) * 7, y + Math.sin(a) * 7);
  ctx.lineTo(x + Math.cos(a + 2.5) * 8, y + Math.sin(a + 2.5) * 8);
  ctx.lineTo(x + Math.cos(a - 2.5) * 8, y + Math.sin(a - 2.5) * 8);
  ctx.closePath();
  ctx.fillStyle = colour;
  ctx.strokeStyle = INK;
  ctx.lineWidth = 2;
  ctx.stroke();
  ctx.fill();
}

// Where a statue Link pushes is home: the way there, and the square it ends on
function drawHome(ctx, plan, s) {
  const home = s && homeOf(s.room, s.v);
  if (!home) return;
  const { from, to, free } = home, colour = free ? COLOUR : BAD, half = 30;
  const [a, b] = [from, to].map((p) => plan.toScreen(p[0], p[2], p[1]));
  ctx.lineCap = "round";
  for (const [w, c, dash] of [[7, INK, []], [3.5, colour, [10, 7]]]) {
    ctx.beginPath();
    ctx.moveTo(...a);
    ctx.lineTo(...b);
    ctx.setLineDash(dash);
    ctx.lineWidth = w;
    ctx.strokeStyle = c;
    ctx.stroke();
  }
  ctx.setLineDash([]);
  ctx.beginPath();
  for (const [i, j] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) ctx.lineTo(...plan.toScreen(to[0] + i * half, to[2] + j * half, to[1]));
  ctx.closePath();
  ctx.save();
  ctx.globalAlpha = 0.25;
  ctx.fillStyle = colour;
  ctx.fill();
  ctx.restore();
  ctx.lineWidth = 2.5;
  ctx.strokeStyle = colour;
  ctx.stroke();
  if (Math.hypot(b[0] - a[0], b[1] - a[1]) > 40) arrow(ctx, a, b, 0.6, colour);
}

// (what's drawn on the plan for the chosen part, as it is now)
function useDrawn(plan, id, draw, now) {
  const live = useRef(null);
  live.current = now;
  useEffect(() => (plan ? plan.addLayer({ id, draw: (ctx, pl) => draw(ctx, pl, live.current) }) : undefined), [plan]);
  useEffect(() => {
    if (plan) plan.redraw();
  }, [plan, now.v, now.why, now.room]);
}

function Home({ planRef, room, v }) {
  useDrawn(usePlanView(planRef).plan, "home", drawHome, { room, v });
  return null;
}

export function PathOverlay(props) {
  const { ptr, selected, holding } = props;
  const mine = selected && selected.startsWith(ptr + "/put/") && /^\d+$/.test(selected.slice(ptr.length + 5));
  const v = useProject((p) => (mine ? get(p, selected) : undefined));
  if (!mine || holding || !v) return null;
  const stands = standsOf(props.room, v);
  if (stands) return html`<${Path} key=${selected} ...${props} v=${{ ...v, path: stands }} what=${STANDS} />`;
  if (!hasPath(v)) return homeOf(props.room, v) ? html`<${Home} key=${selected} ...${props} v=${v} />` : null;
  return Array.isArray(v.path) ? html`<${Path} key=${selected} ...${props} v=${v} what=${PATH} />` : null;
}

// Why a stop can't be where it was put, or null: a path's way to it and on, or another stand there
function wrong(room, v, k, what) {
  if (what.way) return blocked(room, v, k);
  const all = pathOf(room, v), at = all[k];
  return at && all.some((p, i) => i > 0 && i !== k && p && Math.hypot(p[0] - at[0], p[2] - at[2]) < APART) ?
    "There's a stand there already" : null;
}

function Path({ planRef, room, selected, v, what }) {
  const { plan } = usePlanView(planRef);
  const box = useRef(null);
  const [drag, setDrag] = useState(null);  // (a stop dragged: {k, path (as it would be), why, moved})
  const [open, setOpen] = useState(null);  // (the stop whose choices are shown)
  const now = drag ? { ...v, path: drag.path } : v;
  const held = useRef(null);  // (the press: {k, x, y, adds}; its own ref, as the pointer moves faster than it's drawn)
  useDrawn(plan, "path", drawPath, { room, v: now, why: drag && drag.why, what });
  useEffect(() => {
    if (open === null) return undefined;
    const esc = (e) => {
      if (e.key !== "Escape") return;
      e.stopPropagation();
      setOpen(null);
    };
    window.addEventListener("keydown", esc, true);
    return () => window.removeEventListener("keydown", esc, true);
  }, [open]);
  if (!plan) return null;

  const stops = pathOf(room, now), up = carriesOver(v) ? topOf(v) : 0;
  const keep = (path, label) => {
    store.set(join(selected, what.field), path, label);
    sfx("place");
  };
  const refuse = (why) => {
    sfx("hint");
    toast(why, { kind: "bad" });
  };
  // Where the pointer is, as a stop's place: its cell, or its spot in a box room
  const placeAt = (e, k) => {
    const r = box.current.getBoundingClientRect(), y = stops[k] ? stops[k][1] + up : 0;
    const [x, z] = plan.toWorld(e.clientX - r.left, e.clientY - r.top, y);
    if (isGrid(room)) return cellOfPoint(gridOf(room), x, z);
    const b = room.box, clamp = (n, p, q) => Math.max(Math.min(p, q) + 20, Math.min(Math.max(p, q) - 20, n));
    return [clamp(x, b[0], b[2]), clamp(z, b[1], b[3])];
  };
  const press = (e, k, adds) => {
    if (e.button !== 0) return;
    e.preventDefault();
    e.stopPropagation();
    const path = adds ? stopIn(room, v, k) : v.path;
    if (!path) return refuse("There's no room for another stop there");
    e.currentTarget.focus();
    box.current.setPointerCapture(e.pointerId);  // (not the button's: a leg's + goes as its stop comes)
    held.current = { k, x: e.clientX, y: e.clientY, adds, v: { ...v, path } };
    if (adds) setDrag({ k, path, why: null, moved: false });
  };
  const follow = (e) => {
    const h = held.current;
    if (!h || (!h.moved && Math.hypot(e.clientX - h.x, e.clientY - h.y) <= CLICK)) return;
    h.moved = true;
    const path = stopPut(room, h.v, h.k, placeAt(e, h.k));
    const why = path ? wrong(room, { ...v, path }, h.k, what) : carriesOver(v) ? "There's a wall there" :
      "There's no floor there";
    h.path = path && !why ? path : null;
    h.why = why;
    setOpen(null);
    setDrag({ k: h.k, path: path || h.v.path, why });
  };
  const letGo = () => {
    const h = held.current;
    held.current = null;
    if (!h) return;
    setDrag(null);
    if (!h.moved && !h.adds) return setOpen(open === h.k ? null : h.k);
    if (h.why) return refuse(h.why);
    const path = h.moved ? h.path : h.v.path;
    if (path && JSON.stringify(path) !== JSON.stringify(v.path)) keep(path, h.adds ? what.add : what.move);
  };
  const drop = () => {
    held.current = null;
    setDrag(null);
  };
  const nudge = (e, k) => {
    const d = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
    const away = e.key === "Delete" || e.key === "Backspace";
    if (!d && !away) return;
    e.preventDefault();
    e.stopPropagation();
    if (away) return takeAway(k);
    const p = stops[k], g = isGrid(room) ? gridOf(room) : null;
    const to = g ? cellOfPoint(g, p[0], p[2]).map((n, i) => n + d[i]) : [p[0] + d[0] * 20, p[2] + d[1] * 20];
    const path = stopPut(room, v, k, to);
    const why = path ? wrong(room, { ...v, path }, k, what) : "It can't go there";
    if (why) refuse(why);
    else keep(path, what.move);
  };
  const takeAway = (k) => {
    const path = v.path.length > what.least ? withoutStop(v, k) : null;
    if (!path) return refuse(what.few);
    setOpen(null);
    store.set(join(selected, what.field), path, what.away);
    sfx("erase");
  };
  const at = (p) => plan.toScreen(p[0], p[2], p[1] + up);
  const legs = drag ? [] : legsOf(plan, v, stops, what);
  const pop = open !== null && stops[open] && !drag ? at(stops[open]) : null;
  return html`<div class=${"wp" + (pop ? " open" : "")} ref=${box} data-path=${stops.length - 1} onPointerMove=${follow} onPointerUp=${letGo}
    onPointerCancel=${drop}>
    ${legs.map((l, i) => (Math.hypot(l.to[0] - l.from[0], l.to[1] - l.from[1]) < 56 ? null : html`<button type="button"
      key=${"+" + i} class="wp-add" data-stop-add=${i + 1} title="Another stop here (drag it where you want)"
      aria-label="add a stop here" style=${`left:${(l.from[0] + l.to[0]) / 2}px;top:${(l.from[1] + l.to[1]) / 2}px`}
      onPointerDown=${(e) => press(e, i + 1, true)}>+</button>`))}
    ${stops.slice(1).map((p, i) => {
      if (!p) return null;
      const [x, y] = at(p), k = i + 1, on = open === k || (drag && drag.k === k);
      return html`<button type="button" key=${k} class=${"wp-stop" + (on ? " on" : "") + (drag && drag.k === k &&
        drag.why ? " bad" : "")} data-stop=${k} style=${`left:${x}px;top:${y}px`} aria-label=${`${what.one} ${k}`}
        title=${what.title} onKeyDown=${(e) => nudge(e, k)}
        onPointerDown=${(e) => press(e, k, false)}>${k}</button>`;
    })}
    ${drag && drag.why ? html`<div class="wp-why" role="status" style=${`left:${at(stops[drag.k])[0]}px;top:${
      at(stops[drag.k])[1] + 22}px`}>${drag.why}</div>` : null}
    ${pop ? html`<div class="wp-pop" data-stop-pop=${open} style=${`left:${Math.max(8, Math.min(plan.w - 236,
      pop[0] - 114))}px;top:${pop[1] + 80 > plan.footTop ? pop[1] - 74 : pop[1] + 20}px`}
      onPointerDown=${(e) => e.stopPropagation()}>
      ${carriesOver(v) ? html`<button type="button" class="wb-btn" data-stop-up title="This stop a little higher"
          onClick=${() => keep(stopRaised(v, open, RAISE), "raise a stop")}>Higher</button>
        <button type="button" class="wb-btn" data-stop-down title="This stop a little lower"
          onClick=${() => keep(stopRaised(v, open, -RAISE), "lower a stop")}>Lower</button>` : null}
      ${v.path.length > what.least ? html`<button type="button" class="wb-btn danger" data-stop-away onClick=${() =>
        takeAway(open)}>Take it away</button>` : carriesOver(v) ? null : html`<span class="wb-quiet">${what.help}</span>`}
    </div>` : null}
  </div>`;
}
