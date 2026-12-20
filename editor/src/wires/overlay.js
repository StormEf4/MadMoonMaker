// The connections on a room's plan, in simple mode (EASY.md, rule 4): each drawn as a line from what makes it happen to
// what it changes, a small picture at each end (wire:cause, wire:effect), an arrow at the effect, and a knob at its
// middle that a click opens (its sentence, and Cut); an end in another room is an arrow to this room's edge with that
// room's name. A room with enemies has its "All beaten" badge, a cause of its own. While a cause's bubble Connects, what
// it can change here is lit (the targets), and a click on one makes the connection, one step of the undo. The chosen
// part's bubble (bubble.js) is drawn over all of it.
import { html, useEffect, useMemo, useRef, useState } from "../lib/html.js";
import { get } from "../lib/pointer.js";
import { store, useProject } from "../store.js";
import { sfx } from "../ui/sfx.js";
import { Art } from "../ui/art.js";
import { toast } from "../ui/index.js";
import { artUrl } from "./art.js";
import { arr, endName, linkWords, obj, readScene, targetsFor } from "./model.js";
import { connect, cut } from "./connect.js";
import { useWires, wires } from "./state.js";
import { pretty } from "../easy/words.js";
import { Bubble } from "./bubble.js";

const COLOURS = { key: "#f2c14e", room: "#ff8a5c", rule: "#c9a7ff", area: "#c9a7ff", flag: "#ffd34d" };
const INK = "#0d1014";

// The plan (once it's made), and a key that changes with its pan and zoom, so what follows it renders again
export function usePlanView(planRef) {
  const [v, setV] = useState({ plan: null, k: "" });
  useEffect(() => {
    let off = null, raf = 0;
    const key = (p) => `${p.scale.toFixed(5)},${p.cx.toFixed(2)},${p.cz.toFixed(2)},${p.w},${p.h}`;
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

// The "All beaten" badge's spot: the room's north-west corner, inside
export function clearSpot(m, ri) {
  const p = m.plans[ri];
  if (!p) return null;
  const k = Math.min(70, (p.x1 - p.x0) * 0.14, (p.z1 - p.z0) * 0.14);
  return [p.x0 + k, p.z0 + k];
}
export const endSpot = (m, end, ri) => (end.type === "room" ? clearSpot(m, end.ri) : end.spot);

// Each connection with an end here, on the screen: its two points (one at this room's edge where the other end is
// elsewhere), its bend, its middle and the other room's name
export function layout(m, plan, ri) {
  const out = [];
  const p = m.plans[ri];
  if (!plan || !p) return out;
  for (const l of m.links) {
    const fromHere = isHere(l.from, ri) || (l.from.type === "room" && l.from.ri === ri);
    const toHere = isHere(l.to, ri);
    if (!fromHere && !toHere) continue;
    const local = fromHere ? l.from : l.to, other = fromHere ? l.to : l.from;
    const a = endSpot(m, local, ri);
    if (!a) continue;
    let b = null, away = null;
    if (fromHere && toHere) b = endSpot(m, other, ri);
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
    out.push({ link: l, from, to, c, mid, away, fromHere, toHere, len });
  }
  return out;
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

const kindOf = (l) => (l.how === "key" ? "key" : l.from.type === "area" ? "area" : l.rule ? "rule" :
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

// The plan's layer: the lines, their ends and arrows, the areas Link stands in, and the lit targets
function drawWires(ctx, plan, s) {
  const { m, ri, focus, connecting } = s;
  if (!m) return;
  // areas (a rule's "Link stands here")
  for (const r of m.rules) {
    if (!r.area || r.ri !== ri) continue;
    const [x0, z0, x1, z1] = r.area.box;
    const [ax, ay] = plan.toScreen(Math.min(x0, x1), Math.min(z0, z1));
    const [bx, by] = plan.toScreen(Math.max(x0, x1), Math.max(z0, z1));
    ctx.fillStyle = "rgba(180, 140, 242, 0.22)";
    ctx.fillRect(ax, ay, bx - ax, by - ay);
    ctx.strokeStyle = COLOURS.area;
    ctx.lineWidth = 2;
    ctx.setLineDash([6, 4]);
    ctx.strokeRect(ax, ay, bx - ax, by - ay);
    ctx.setLineDash([]);
  }
  const dim = !!connecting;
  for (const L of layout(m, plan, ri)) {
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
    // the arrow, at the effect's end (or at the edge, toward the other room)
    const ang = Math.atan2(to[1] - c[1], to[0] - c[0]);
    const tip = L.toHere ? [to[0] - Math.cos(ang) * 13, to[1] - Math.sin(ang) * 13] : to;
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
    // its ends' pictures
    const end = (name, at) => {
      const img = image(name, plan);
      if (img) ctx.drawImage(img, at[0] - 9, at[1] - 9, 18, 18);
    };
    if (L.fromHere && l.from.type !== "room") end("wire:cause", offset(from, c, 15));
    if (L.toHere) end("wire:effect", offset(to, c, 15));
    // the other room's name at the edge
    if (L.away) {
      const edge = L.fromHere ? to : from;
      const text = (L.fromHere ? "to " : "from ") + pretty(L.away);
      ctx.font = "600 12px system-ui, sans-serif";
      const w = ctx.measureText(text).width + 14;
      // (kept on the plan where the room's edge is at the plan's)
      const at = [Math.max(w / 2 + 4, Math.min(plan.w - w / 2 - 4, edge[0])), Math.max(4, Math.min(plan.h - 34, edge[1]))];
      ctx.fillStyle = "rgba(13, 16, 20, 0.88)";
      ctx.beginPath();
      ctx.roundRect(at[0] - w / 2, at[1] + 10, w, 20, 10);
      ctx.fill();
      ctx.fillStyle = colour;
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(text, at[0], at[1] + 20);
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
  const lines = layout(m, plan, ri);
  const connecting = st.connecting && st.connecting.ri === ri ? st.connecting : null;
  const targets = connecting ? targetsFor(m, m.ends.get(connecting.cause.id) || connecting.cause, ri) : [];
  const enemies = arr(obj(arr(m.scene.rooms)[ri]).put).some((t) => t && t.kind === "enemy");
  const cleared = m.links.some((l) => l.from.type === "room" && l.from.ri === ri);
  const badgeAt = (enemies || cleared) ? clearSpot(m, ri) : null;
  const focusLink = st.focus && st.focus.type === "link" ? lines.find((L) => L.link.id === st.focus.id) : null;
  const popAt = focusLink ? [Math.max(8, Math.min(plan.w - 266, focusLink.mid[0] - 125)),
    Math.max(8, Math.min(plan.h - 140, focusLink.mid[1] + 18))] : null;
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
      (focusLink === L ? " on" : "")} style=${`left:${L.mid[0]}px;top:${L.mid[1]}px`} data-link=${L.link.id}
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
