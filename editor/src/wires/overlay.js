// The connections on a room's plan, in simple mode (EASY.md, rule 4): each drawn as a line from what makes it happen to
// what it changes, a small picture at each end (wire:cause, wire:effect), an arrow at the effect, and a knob at its
// middle that a click opens (its sentence, and Cut); an end in another room is an arrow to this room's edge with that
// room's name. A room with enemies has its "All beaten" badge, a cause of its own. While a cause's bubble Connects, what
// it can change here is lit (the targets), and a click on one makes the connection, one step of the undo. The chosen
// part's bubble (bubble.js) is drawn over all of it.
import { isFoe } from "../boss/fighters.js";
import { html, useEffect, useMemo, useRef, useState } from "../lib/html.js";
import { get } from "../lib/pointer.js";
import { store, useProject } from "../store.js";
import { sfx } from "../ui/sfx.js";
import { Art } from "../ui/art.js";
import { canvasFont, toast } from "../ui/index.js";
import { artUrl } from "./art.js";
import { arr, endName, linkWords, obj, readScene, roomIndex, targetsFor } from "./model.js";
import { spotOf } from "../map/geometry.js";
import { connect, cut } from "./connect.js";
import { useWires, wires } from "./state.js";
import { pretty } from "../easy/words.js";
import { Bubble } from "./bubble.js";

const COLOURS = { key: "#f2c14e", room: "#ff8a5c", foes: "#ff8a5c", rule: "#c9a7ff", area: "#c9a7ff", flag: "#ffd34d" };
const INK = "#0d1014";

// The plan (once it's made; the big 3D view's stage, rooms/build3d.js, where that's the one built in), and a key that
// changes with its pan and zoom, so what follows it renders again
export function usePlanView(planRef) {
  const [v, setV] = useState({ plan: null, k: "" });
  useEffect(() => {
    let off = null, raf = 0;
    const key = (p) => p.viewKey || `${p.scale.toFixed(5)},${p.cx.toFixed(2)},${p.cz.toFixed(2)},${p.w},${p.h}`;
    const attach = () => {
      const plan = planRef.current;
      if (!plan) {
        raf = requestAnimationFrame(attach);
        return;
      }
      setV({ plan, k: key(plan) });
      off = plan.watch((p) => {
        const k = key(p);
        setV((o) => (o.k === k && o.plan === p ? o : { plan: p, k }));
      });
    };
    attach();
    return () => {
      cancelAnimationFrame(raf);
      if (off) off();
    };
  }, []);
  return v;
}

// Whether an end is in room ri (a door: on its wall)
export const isHere = (end, ri) => !!end && (end.type === "door" ? end.rooms.includes(ri) && !!end.spot :
  end.ri === ri && !!end.spot);

// The "All beaten" badge's spot (its picture's middle: its words run east of it). In a room on a grid, the free floor
// nearest the room's north-west corner, the cells east of it free as far as the badge's words reach on the plan (a
// free cell: a floor's, no way out, nothing put there, no start point), so it covers no part; else that corner, inside
export const BADGE = { w: 112, h: 36, icon: 20 };  // (on the screen: its width, height, its picture's middle from its left)
export function clearSpot(m, ri, plan = null) {
  const p = m.plans[ri];
  if (!p) return null;
  const k = Math.min(70, (p.x1 - p.x0) * 0.14, (p.z1 - p.z0) * 0.14);
  const corner = [p.x0 + k, p.z0 + k];
  if (p.boxed || !p.cells || !p.cell) return corner;
  const used = new Set();
  const mark = (s) => s && used.add(Math.floor((s[0] - p.x0) / p.cell) + "," + Math.floor((s[1] - p.z0) / p.cell));
  const r = obj(arr(m.scene.rooms)[ri]);
  for (const t of [...arr(r.put), ...arr(r.pieces)]) mark(spotOf(p, t));
  for (const s of arr(m.scene.spawns)) {
    if (roomIndex(m.scene, obj(s).room !== undefined ? obj(s).room : 0) === ri) mark(spotOf(p, s));
  }
  const free = (i, j) => {
    const c = p.cells.get(i + "," + j);
    return !!c && c.kind !== "pit" && c.exit === undefined && !used.has(i + "," + j);
  };
  const px = plan ? p.cell * plan.scale : 64;
  const east = Math.max(0, Math.ceil((BADGE.w - BADGE.icon - px / 2) / px));
  let best = null;
  for (let j = 0; j < p.rows; j++) {
    for (let i = 0; i < p.columns; i++) {
      if (!free(i, j)) continue;
      let n = 0;
      while (n < east && free(i + n + 1, j)) n++;
      const score = i + j + (n < east ? 1000 * (east - n) : 0);
      if (!best || score < best.score) best = { score, i, j };
    }
  }
  return best ? [p.x0 + (best.i + 0.5) * p.cell, p.z0 + (best.j + 0.5) * p.cell] : corner;
}
export const endSpot = (m, end, ri, plan = null) => (end.type === "room" ? clearSpot(m, end.ri, plan) : end.spot);

// Each connection with an end here, on the screen: its two points (one at this room's edge where the other end is
// elsewhere), its bend, its middle and the other room's name
export function layout(m, plan, ri, badge = null) {
  const out = [];
  const p = m.plans[ri];
  if (!plan || !p) return out;
  for (const l of m.links) {
    const fromHere = isHere(l.from, ri) || (l.from.type === "room" && l.from.ri === ri);
    const toHere = isHere(l.to, ri);
    if (!fromHere && !toHere) continue;
    const local = fromHere ? l.from : l.to, other = fromHere ? l.to : l.from;
    const a = endSpot(m, local, ri, plan);
    if (!a) continue;
    let b = null, away = null;
    if (fromHere && toHere) b = endSpot(m, other, ri, plan);
    if (!b) {
      // to this room's edge, toward the other end's room
      const oj = other.type === "door" ? other.rooms.find((r) => r !== ri && r >= 0) : other.ri;
      const op = m.plans[oj];
      const target = other.spot || (op ? [(op.x0 + op.x1) / 2, (op.z0 + op.z1) / 2] : null);
      if (!target) continue;
      b = edgeToward(p, a, target);
      away = oj !== undefined && oj !== null ? obj(arr(m.scene.rooms)[oj]).name || `room ${oj + 1}` : null;
    }
    const [sa, sb] = [plan.toScreen(a[0], a[1]), plan.toScreen(b[0], b[1])];
    const [from, to] = fromHere ? [sa, sb] : [sb, sa];
    const dx = to[0] - from[0], dy = to[1] - from[1], len = Math.hypot(dx, dy) || 1;
    const bend = Math.min(40, len * 0.14);
    const c = [(from[0] + to[0]) / 2 - (dy / len) * bend, (from[1] + to[1]) / 2 + (dx / len) * bend];
    const mid = [0.25 * from[0] + 0.5 * c[0] + 0.25 * to[0], 0.25 * from[1] + 0.5 * c[1] + 0.25 * to[1]];
    out.push({ link: l, from, to, c, mid, knobAt: mid, away, fromHere, toHere, len });
  }
  placeChips(out, plan, p, badge);
  return out;
}

// The other rooms' names at this room's edge, as chips that never overlap one another nor leave the plan: one for
// the ends alike (the same words on the same side, near each other: "from Crypt" for its key and its room beaten),
// inside the room by its wall where the line meets it (past a door's marker), moved along the wall off each other, off
// the stage's boxes (the Room button) and above its foot. A line too short to see (a door's, its other room just
// through it) is drawn as its chip alone, its knob in the chip.
const CHIP_H = 24, CHIP_FONT = () => "600 12px " + canvasFont(), KNOB = 22, SHORT = 60;
let measurer = null;
function textWidth(text) {
  if (!measurer) measurer = document.createElement("canvas").getContext("2d");
  measurer.font = CHIP_FONT();
  return measurer.measureText(text).width;
}
const overlaps = (a, b, by = 3) => a.x < b.x + b.w + by && b.x < a.x + a.w + by && a.y < b.y + b.h + by &&
  b.y < a.y + a.h + by;

// A room's box on the stage (on the 3D view, round its four corners): [left, top, right, bottom]
export function roomBox(plan, p) {
  const at = [[p.x0, p.z0], [p.x1, p.z0], [p.x1, p.z1], [p.x0, p.z1]].map(([x, z]) => plan.toScreen(x, z));
  return [Math.min(...at.map((c) => c[0])), Math.min(...at.map((c) => c[1])), Math.max(...at.map((c) => c[0])),
          Math.max(...at.map((c) => c[1]))];
}

function placeChips(lines, plan, p, badge) {
  const [rl, rt, rr, rb] = roomBox(plan, p);
  const chips = [];
  for (const L of lines) {
    if (!L.away) continue;
    L.short = L.len < SHORT;
    const e = L.fromHere ? L.to : L.from;
    const text = (L.fromHere ? "to " : "from ") + pretty(L.away);
    const d = [e[0] - rl, rr - e[0], e[1] - rt, rb - e[1]];
    const side = "wens"[d.indexOf(Math.min(...d))];
    let chip = chips.find((c) => c.text === text && c.side === side && Math.hypot(c.at[0] - e[0], c.at[1] - e[1]) < 48);
    if (!chip) {
      chip = { text, side, at: e.slice(), lines: [], out: L.fromHere };
      chips.push(chip);
    }
    chip.lines.push(L);
    L.chip = chip;
  }
  if (!chips.length) return;
  const inset = Math.max(3, 12 * plan.scale) + 5;  // (past a door's marker on the wall: plan.js's drawWays)
  const foot = plan.footTop || plan.h;
  const boxes = (plan.chrome ? plan.chrome.boxes : []).map((b) => ({ x: b[0], y: b[1], w: b[2] - b[0], h: b[3] - b[1] }));
  if (badge) boxes.push({ x: badge[0] - BADGE.icon, y: badge[1] - BADGE.h / 2, w: BADGE.w, h: BADGE.h });  // (its badge)
  for (const c of chips) {
    const colours = new Set(c.lines.map((L) => COLOURS[kindOf(L.link)]));
    c.knobs = c.lines.filter((L) => L.short);
    c.dots = colours.size > 1 ? c.lines.filter((L) => !L.short).map((L) => COLOURS[kindOf(L.link)]) : [];
    c.colour = colours.size > 1 ? "#eef1f5" : [...colours][0];
    c.w = Math.ceil(textWidth(c.text)) + 18 + c.knobs.length * (KNOB + 2) + c.dots.length * 10 + (c.out ? 10 : 0);
    c.h = CHIP_H;
    const [ex, ey] = c.at;
    if (c.side === "w") [c.x, c.y] = [Math.max(ex - c.w / 2, rl + inset), ey - c.h / 2];
    else if (c.side === "e") [c.x, c.y] = [Math.min(ex + c.w / 2, rr - inset) - c.w, ey - c.h / 2];
    else if (c.side === "n") [c.x, c.y] = [ex - c.w / 2, Math.max(ey - c.h / 2, rt + inset)];
    else [c.x, c.y] = [ex - c.w / 2, Math.min(ey + c.h / 2, rb - inset) - c.h];
  }
  // off each other (along their wall), off the stage's boxes, and on the plan above its foot
  const along = (c) => (c.side === "w" || c.side === "e" ? "y" : "x");
  const clamp = (c) => {
    c.x = Math.max(6, Math.min(plan.w - c.w - 6, c.x));
    c.y = Math.max(6, Math.min(foot - c.h - 6, c.y));
    for (const b of boxes) if (overlaps(c, b, 4)) c.y = b.y + b.h + 4;
  };
  chips.sort((a, b) => a.side.localeCompare(b.side) || a[along(a)] - b[along(b)]);
  for (let pass = 0; pass < 4; pass++) {
    let moved = false;
    for (let i = 0; i < chips.length; i++) {
      clamp(chips[i]);
      for (let j = 0; j < i; j++) {
        const a = chips[j], c = chips[i];
        if (!overlaps(a, c)) continue;
        const k = along(c);
        const room = k === "y" ? foot : plan.w;
        const ahead = a[k] + (k === "y" ? a.h : a.w) + 4;
        c[k] = ahead + (k === "y" ? c.h : c.w) <= room - 6 ? ahead : a[k] - (k === "y" ? c.h : c.w) - 4;
        moved = true;
      }
    }
    if (!moved) break;
  }
  for (const c of chips) {
    c.knobs.forEach((L, i) => {
      L.knobAt = [c.x + 6 + KNOB / 2 + i * (KNOB + 2), c.y + c.h / 2];
    });
  }
}

// The point on room p's edge (inside it a little) along the way from a toward b
function edgeToward(p, a, b) {
  const pad = Math.min(30, (p.x1 - p.x0) * 0.05);
  const dx = b[0] - a[0], dz = b[1] - a[1];
  let t = Infinity;
  if (dx > 0) t = Math.min(t, (p.x1 - pad - a[0]) / dx);
  if (dx < 0) t = Math.min(t, (p.x0 + pad - a[0]) / dx);
  if (dz > 0) t = Math.min(t, (p.z1 - pad - a[1]) / dz);
  if (dz < 0) t = Math.min(t, (p.z0 + pad - a[1]) / dz);
  if (!Number.isFinite(t) || t < 0) t = 0;
  t = Math.min(t, 1);
  return [a[0] + dx * t, a[1] + dz * t];
}

const kindOf = (l) => (l.how === "key" ? "key" : l.from.type === "area" ? l.from.kind : l.rule ? "rule" :
  l.from.type === "room" ? "room" : "flag");

// The pictures drawn on the canvas, made once
const images = new Map();
function image(name, plan) {
  if (!images.has(name)) {
    const img = new Image();
    img.onload = () => plan && plan.redraw();
    img.src = artUrl(name) || "";
    images.set(name, img);
  }
  const img = images.get(name);
  return img.complete && img.naturalWidth ? img : null;
}

// The plan's layer: the lines, their ends and arrows, the rules' areas (where Link stands; whose foes are to be beaten),
// and the lit targets
const AREA_FILL = { area: "rgba(180, 140, 242, 0.22)", foes: "rgba(255, 138, 92, 0.13)" };
function drawWires(ctx, plan, s) {
  const { m, ri, focus, connecting } = s;
  if (!m) return;
  for (const a of m.rules.flatMap((r) => (r.ri === ri ? r.areas : []))) {
    const [x0, z0, x1, z1] = a.box;
    ctx.beginPath();
    for (const [x, z] of [[x0, z0], [x1, z0], [x1, z1], [x0, z1]]) ctx.lineTo(...plan.toScreen(x, z));
    ctx.closePath();
    ctx.fillStyle = AREA_FILL[a.kind];
    ctx.fill();
    ctx.strokeStyle = COLOURS[a.kind];
    ctx.lineWidth = 2;
    ctx.setLineDash([6, 4]);
    ctx.stroke();
    ctx.setLineDash([]);
  }
  const dim = !!connecting;
  const lines = layout(m, plan, ri);
  for (const L of lines) {
    if (L.short) continue;  // (its chip alone: drawChips)
    const { link: l, from, to, c } = L;
    const on = focus && focus.type === "link" && focus.id === l.id;
    const colour = COLOURS[kindOf(l)];
    ctx.globalAlpha = dim ? 0.35 : 1;
    ctx.lineCap = "round";
    const path = () => {
      ctx.beginPath();
      ctx.moveTo(from[0], from[1]);
      ctx.quadraticCurveTo(c[0], c[1], to[0], to[1]);
    };
    ctx.setLineDash(l.rule && l.from.type !== "area" ? [10, 6] : []);
    path();
    ctx.strokeStyle = INK;
    ctx.lineWidth = on ? 10 : 7;
    ctx.stroke();
    path();
    ctx.strokeStyle = colour;
    ctx.lineWidth = on ? 6 : 3.5;
    ctx.stroke();
    ctx.setLineDash([]);
    // the arrow, at the effect's end (at the edge, toward the other room, its chip has it)
    if (L.toHere) {
      const ang = Math.atan2(to[1] - c[1], to[0] - c[0]);
      const tip = [to[0] - Math.cos(ang) * 13, to[1] - Math.sin(ang) * 13];
      arrow(ctx, tip, ang, colour);
    }
    // its ends' pictures
    const end = (name, at) => {
      const img = image(name, plan);
      if (img) ctx.drawImage(img, at[0] - 9, at[1] - 9, 18, 18);
    };
    if (L.fromHere && l.from.type !== "room") end("wire:cause", offset(from, c, 15));
    if (L.toHere) end("wire:effect", offset(to, c, 15));
    ctx.globalAlpha = 1;
  }
  drawChips(ctx, lines, focus, dim);
}

function arrow(ctx, tip, ang, colour) {
  ctx.beginPath();
  ctx.moveTo(tip[0] + Math.cos(ang) * 5, tip[1] + Math.sin(ang) * 5);
  ctx.lineTo(tip[0] - Math.cos(ang - 0.5) * 12, tip[1] - Math.sin(ang - 0.5) * 12);
  ctx.lineTo(tip[0] - Math.cos(ang + 0.5) * 12, tip[1] - Math.sin(ang + 0.5) * 12);
  ctx.closePath();
  ctx.fillStyle = colour;
  ctx.strokeStyle = INK;
  ctx.lineWidth = 2;
  ctx.fill();
  ctx.stroke();
}

// The other rooms' names (placeChips), over the lines: a dot for each line's colour where they differ, the knobs' room
// for a short line's, and an arrow toward the wall where the line goes on to the other room
function drawChips(ctx, lines, focus, dim) {
  const chips = [...new Set(lines.map((L) => L.chip).filter(Boolean))];
  ctx.font = CHIP_FONT();
  ctx.textBaseline = "middle";
  ctx.textAlign = "left";
  for (const c of chips) {
    const on = focus && focus.type === "link" && c.lines.some((L) => L.link.id === focus.id);
    ctx.globalAlpha = dim ? 0.35 : 1;
    ctx.fillStyle = "rgba(13, 16, 20, 0.92)";
    ctx.strokeStyle = on ? "#ffd75e" : c.colour;  // (chosen: the cursor's gold, as the plan's MAP.select)
    ctx.lineWidth = on ? 2 : 1.25;
    ctx.beginPath();
    ctx.roundRect(c.x, c.y, c.w, c.h, c.h / 2);
    ctx.fill();
    ctx.stroke();
    let x = c.x + 9 + c.knobs.length * (KNOB + 2);
    const y = c.y + c.h / 2;
    const out = c.out ? { w: Math.PI, e: 0, n: -Math.PI / 2, s: Math.PI / 2 }[c.side] : null;
    const lead = c.side === "w" || c.side === "n";
    const ax = lead ? x + 2 : c.x + c.w - 10;
    if (out !== null && lead) x += 10;
    for (const dot of c.dots) {
      ctx.fillStyle = dot;
      ctx.beginPath();
      ctx.arc(x + 3, y, 3.5, 0, Math.PI * 2);
      ctx.fill();
      x += 10;
    }
    ctx.fillStyle = c.colour;
    ctx.fillText(c.text, x, y + 0.5);
    if (out !== null) {  // (a small arrow on the chip's wall side: on to the other room)
      ctx.fillStyle = c.colour;
      ctx.beginPath();
      ctx.moveTo(ax + Math.cos(out) * 5, y + Math.sin(out) * 5);
      ctx.lineTo(ax + Math.cos(out + 2.3) * 5, y + Math.sin(out + 2.3) * 5);
      ctx.lineTo(ax + Math.cos(out - 2.3) * 5, y + Math.sin(out - 2.3) * 5);
      ctx.closePath();
      ctx.fill();
    }
    ctx.globalAlpha = 1;
  }
}

// A point `d` px from p toward q
function offset(p, q, d) {
  const dx = q[0] - p[0], dy = q[1] - p[1], len = Math.hypot(dx, dy) || 1;
  return [p[0] + (dx / len) * d, p[1] + (dy / len) * d];
}

export function WiresOverlay(props) {
  if (props.mode !== "simple") return null;
  return html`<${Wires} ...${props} />`;
}

function Wires({ ptr, si, ri, planRef, selected, select, holding }) {
  const sceneV = useProject((p) => get(p, `/scenes/${si}`));
  const m = useMemo(() => readScene(store.project, si), [sceneV, si]);
  const st = useWires();
  const view = usePlanView(planRef);
  const plan = view.plan;
  const box = useRef(null);
  const live = useRef({});
  live.current = { m, ri, focus: st.focus, connecting: st.connecting && st.connecting.ri === ri ? st.connecting : null };

  useEffect(() => {
    if (!plan) return undefined;
    return plan.addLayer({ id: "wires", draw: (ctx, pl) => drawWires(ctx, pl, live.current) });
  }, [plan]);
  useEffect(() => {
    if (plan) plan.redraw();
  }, [plan, m, st.focus, st.connecting]);

  // Another part chosen: the Connect going on, and a chosen knob or badge, put down
  const first = useRef(true);
  useEffect(() => {
    if (first.current) {
      first.current = false;
      return;
    }
    const c = wires.get();
    const keep = c.connecting && c.connecting.cause && c.connecting.cause.ptr === selected;
    if (selected) wires.set({ focus: null, ...(keep ? {} : { connecting: null }) });
  }, [selected]);
  useEffect(() => () => wires.set({ connecting: null, focus: null }), [ptr]);

  // Escape stops a Connect
  useEffect(() => {
    if (!st.connecting) return undefined;
    const esc = (e) => {
      if (e.key === "Escape") {
        e.stopPropagation();
        wires.set({ connecting: null });
      }
    };
    window.addEventListener("keydown", esc, true);
    return () => window.removeEventListener("keydown", esc, true);
  }, [st.connecting]);

  if (!plan) return html`<div class="wr" ref=${box} />`;
  const enemies = arr(obj(arr(m.scene.rooms)[ri]).put).some(isFoe);
  const cleared = m.links.some((l) => l.from.type === "room" && l.from.ri === ri);
  const badgeAt = (enemies || cleared) ? clearSpot(m, ri, plan) : null;
  const lines = layout(m, plan, ri, badgeAt && plan.toScreen(...badgeAt));
  const connecting = st.connecting && st.connecting.ri === ri ? st.connecting : null;
  const targets = connecting ? targetsFor(m, m.ends.get(connecting.cause.id) || connecting.cause, ri) : [];
  const focusLink = st.focus && st.focus.type === "link" ? lines.find((L) => L.link.id === st.focus.id) : null;
  const popAt = focusLink ? [Math.max(8, Math.min(plan.w - 266, focusLink.knobAt[0] - 125)),
    Math.max(8, Math.min(plan.h - 140, focusLink.knobAt[1] + 18))] : null;
  if (popAt && plan.clearOf) [popAt[0], popAt[1]] = plan.clearOf(popAt[0], popAt[1], 266, 132);  // (out of the 3D peek)
  const at = (x, z) => plan.toScreen(x, z);

  const doConnect = (target) => {
    const cause = m.ends.get(connecting.cause.id) || connecting.cause;
    const res = connect(si, cause, target, { appears: false });
    wires.set({ connecting: null });
    if (res.ok) {
      sfx("connect");
      if (!res.already) toast(res.words, { action: { label: "Undo", fn: () => { store.undo(); sfx("undo"); } } });
    } else {
      sfx("hint");
      toast(res.why, { kind: "bad" });
    }
  };
  const doCut = (l) => {
    const res = cut(si, l);
    wires.set({ focus: null });
    if (res.ok) {
      sfx("erase");
      toast("Cut: " + linkWords(m, l, ri).replace(/\.$/, "") + " no more.",
            { action: { label: "Undo", fn: () => { store.undo(); sfx("undo"); } } });
    } else {
      sfx("hint");
      toast(res.why, { kind: "bad" });
    }
  };

  return html`<div class=${"wr" + (connecting ? " connecting" : "")} ref=${box} data-wires=${lines.length}>
    ${lines.map((L) => html`<button type="button" key=${L.link.id} class=${"wr-knob k-" + kindOf(L.link) +
      (focusLink === L ? " on" : "")} style=${`left:${L.knobAt[0]}px;top:${L.knobAt[1]}px`} data-link=${L.link.id}
      title=${linkWords(m, L.link, ri) + " Click to cut it."}
      onClick=${(e) => {
        e.stopPropagation();
        sfx("pick");
        wires.set({ focus: focusLink === L ? null : { type: "link", id: L.link.id }, connecting: null });
      }}><${Art} name="wire:link" size=${22} /></button>`)}
    ${badgeAt ? html`<button type="button" class=${"wr-badge" + (st.focus && st.focus.type === "room" &&
      st.focus.ri === ri ? " on" : "") + (connecting && connecting.cause.type === "room" ? " on" : "")}
      style=${`left:${at(...badgeAt)[0]}px;top:${at(...badgeAt)[1]}px`} data-cleared=${ri}
      title="Every enemy in this room beaten: click it to connect what that opens or makes appear"
      onClick=${(e) => {
        e.stopPropagation();
        sfx("pick");
        select(null);
        wires.set({ focus: { type: "room", ri }, connecting: null });
      }}><${Art} name="lock:cleared" size=${30} /><span>All beaten</span></button>` : null}
    ${targets.map((t) => {
      const [x, y] = at(...t.spot);
      return html`<button type="button" key=${t.id} class="wr-target" style=${`left:${x}px;top:${y}px`}
        data-target=${t.ptr} title=${"Connect to " + endName(m, t, ri)} aria-label=${"connect to " + endName(m, t, ri)}
        onClick=${(e) => {
          e.stopPropagation();
          doConnect(t);
        }}><span class="wr-ring" /></button>`;
    })}
    ${focusLink ? html`<div class="wr-pop" style=${`left:${popAt[0]}px;top:${popAt[1]}px`}
      data-link-pop=${focusLink.link.id} onPointerDown=${(e) => e.stopPropagation()}>
      <p>${linkWords(m, focusLink.link, ri)}</p>
      <div class="wr-pop-row">
        <button type="button" class="wb-btn danger" data-cut onClick=${() => doCut(focusLink.link)}>
          <${Art} name="wire:link" size=${18} />Cut it</button>
        ${focusLink.link.rule ? html`<button type="button" class="wb-btn" onClick=${() => {
          wires.set({ focus: null });
          select(focusLink.link.rule);
        }}><${Art} name="rule" size=${18} />The rule</button>` : null}
        <button type="button" class="wb-btn" onClick=${() => wires.set({ focus: null })}>Close</button>
      </div></div>` : null}
    ${holding ? null : html`<${Bubble} m=${m} si=${si} ri=${ri} roomPtr=${ptr} plan=${plan} view=${view.k}
      selected=${selected} select=${select} st=${st} />`}
  </div>`;
}
