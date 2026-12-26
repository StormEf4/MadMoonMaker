// Hints on the plan (EASY.md, rule 6): each of the check's problems in this room marked on the part it's about (a
// problem's path names the part), in one plain sentence, with a Fix it button where the fix is plain: a part outside
// the room is moved in, two rooms that touch with no door get one, a locked door with no key gets a key in a chest
// here. The editor's own count of keys (makerkit doesn't count them) and an effect nothing causes are hints too. The
// frame lane's list in the top bar has every problem; this is the plan's.
import { html, useMemo, useState } from "../lib/html.js";
import { get, join } from "../lib/pointer.js";
import { useProblems } from "../checks.js";
import { store, useProject } from "../store.js";
import { select } from "../nav.js";
import { sfx } from "../ui/sfx.js";
import { Art } from "../ui/art.js";
import { toast } from "../ui/index.js";
import * as g from "../map/geometry.js";
import * as act from "../map/actions.js";
import { freeNumber, sceneUses } from "../people/flags.js";
import { isGate } from "../rooms/movers.js";
import { arr, obj, readScene, roomIndex, roomName } from "./model.js";
import { pretty } from "../easy/words.js";
import { spotIn } from "./connect.js";
import { usePlanView } from "./overlay.js";
import { wires } from "./state.js";

const cap = (s) => (s ? s.charAt(0).toUpperCase() + s.slice(1) : s);

// A problem's words, plain: by its code where it has one we know, else makerkit's own sentence without its "where"
export function plainWords(d, scene, here = null) {
  const msg = String(d.message || "");
  const names = /rooms '([^']+)' and '([^']+)'/.exec(msg);
  const raw = names ? (names[1] === roomName(scene, here) ? names[2] : names[1]) : null;
  const other = raw ? pretty(raw) : "the next room";
  switch (d.code) {
    case "pos-outside": return "It's outside the room's floor.";
    case "piece-outside": return "It reaches past the room's floor.";
    case "room-touch": return `This room touches ${other} with no door between them.`;
    case "room-overlap": return `This room overlaps ${other}: move one of them on the map.`;
    case "room-gap": return `This room stands too close to ${other}: move it, or add a door.`;
    case "door-floor": return "The floor beside this door isn't flat and dry on both sides.";
    case "door-floors": return "The floors on either side of this door aren't one height.";
    case "door-tall": return "The walls are too low for this door.";
    case "spawn-on-exit": return "Link would come in on a way out.";
    case "cell-no-floor": return "There's no floor under it: move it onto one.";
    case "wall-none": return "It hangs on a wall, and there's none behind it: turn it, or move it beside one.";
    case "wall-cell": return "It hangs on a wall: put it on a square beside one.";
    case "path-form": return "Its path goes nowhere: give it a stop to go to.";
    case "moves-flag":
    case "moves-still":
    case "moves-path": return "What it does as it's set off isn't something it can do: choose that again.";
    case "switch-hold":
    case "switch-big": return "Only a floor switch can be big, or pop back up.";
    default: {
      const s = msg.replace(/^(scene|room|place|item|talk|card|text|the project)[^:]*:\s*/i, "");
      return cap(s.replace(/\s*\([^)]*\)\s*$/, "")) || "Something here isn't right.";
    }
  }
}

// A thing's (or a spawn's) value moved inside its room's floor
function movedIn(v, p) {
  if (!p) return v;
  if (Array.isArray(v.cell) && !p.boxed) {
    let best = null, bd = Infinity;
    for (const c of p.cells.values()) {
      if (c.kind === "pit") continue;
      const d = Math.hypot(c.i - v.cell[0], c.j - v.cell[1]);
      if (d < bd) { bd = d; best = c; }
    }
    return best ? { ...v, cell: [best.i, best.j] } : v;
  }
  if (Array.isArray(v.pos)) {
    const k = 30;
    if (p.boxed) {
      return { ...v, pos: [Math.max(p.x0 + k, Math.min(p.x1 - k, v.pos[0])), v.pos[1],
                           Math.max(p.z0 + k, Math.min(p.z1 - k, v.pos[2]))] };
    }
    let best = null, bd = Infinity;
    for (const c of p.cells.values()) {
      if (c.kind === "pit") continue;
      const x = p.xs[c.i] + p.cell / 2, z = p.zs[c.j] + p.cell / 2;
      const d = Math.hypot(x - v.pos[0], z - v.pos[2]);
      if (d < bd) { bd = d; best = [x, c.y, z]; }
    }
    return best ? { ...v, pos: best.map(Math.round) } : v;
  }
  return v;
}

// A chest holding a key put in room ri (the boss key's in the ornate chest), one step: its pointer
export function putKeyChest(si, ri, boss = false) {
  const uses = sceneUses(store.project, si);
  const flag = freeNumber(uses, "c", 0, 31);
  const ptr = `/scenes/${si}/rooms/${ri}/put`;
  const at = spotIn(si, ri);
  const p = g.roomPlan(store.get(`/scenes/${si}/rooms/${ri}`), ri);
  if (at.pos && p) at.pos = [at.pos[0] + 60, at.pos[1], at.pos[2] + 60];
  const v = { kind: "chest", ...at, item: boss ? "GI_KEY_BOSS" : "GI_KEY_SMALL", flag: flag === null ? 0 : flag,
              ...(boss ? { size: "ornate" } : {}) };
  const list = store.get(ptr);
  store.batch(boss ? "put the boss key in a chest" : "put a small key in a chest", () => {
    if (Array.isArray(list)) store.insert(join(ptr, "-"), v);
    else store.set(ptr, [v]);
  });
  return join(ptr, arr(store.get(ptr)).length - 1);
}

// The hints in room ri: [{id, at: [x, z], level, text, fix: {label, run} | null, ptr}]
export function hintsIn(m, problems, si, ri) {
  const out = [];
  const sp = `/scenes/${si}`;
  const rp = `${sp}/rooms/${ri}`;
  const p = m.plans[ri];
  if (!p) return out;
  const top = [(p.x0 + p.x1) / 2, p.z0 + Math.min(60, (p.z1 - p.z0) * 0.1)];
  const seen = new Set();
  const add = (h) => {
    const key = h.at.join() + "|" + h.text;
    if (seen.has(key)) return;
    seen.add(key);
    out.push({ id: out.length, ...h });
  };
  for (const d of problems) {
    if ((d.code || "").startsWith("meter.")) continue;
    const path = d.path || "";
    let mt;
    if ((mt = new RegExp(`^${rp}/(put|pieces)/(\\d+)`).exec(path))) {
      const ptr = `${rp}/${mt[1]}/${mt[2]}`;
      const v = obj(get(store.project, ptr));
      const at = g.spotOf(p, v);
      if (!at) continue;
      const fix = d.code === "pos-outside" || d.code === "piece-outside" ? { label: "Move it in", run: () =>
        store.set(ptr, movedIn(v, p), "move it into the room") } : null;
      add({ at, level: d.level, text: plainWords(d, m.scene, ri), fix, ptr });
    } else if ((mt = new RegExp(`^${sp}/doors/(\\d+)`).exec(path))) {
      const end = m.ends.get(`${sp}/doors/${mt[1]}`);
      if (!end || !end.rooms.includes(ri)) continue;
      add({ at: end.spot || top, level: d.level, text: plainWords(d, m.scene, ri), fix: null, ptr: end.ptr });
    } else if ((mt = new RegExp(`^${sp}/spawns/(\\d+)`).exec(path))) {
      const ptr = `${sp}/spawns/${mt[1]}`;
      const v = obj(get(store.project, ptr));
      if (roomIndex(m.scene, v.room === undefined ? 0 : v.room) !== ri) continue;
      const at = g.spotOf(p, v);
      if (!at) continue;
      const fix = d.code === "pos-outside" ? { label: "Move it in", run: () => store.set(ptr, movedIn(v, p),
        "move the start point into the room") } : null;
      add({ at, level: d.level, text: plainWords(d, m.scene, ri), fix, ptr });
    } else if (d.code === "room-touch" || d.code === "room-overlap" || d.code === "room-gap") {
      const names = /rooms '([^']+)' and '([^']+)'/.exec(d.message || "");
      if (!names) continue;
      const a = roomIndex(m.scene, names[1]), b = roomIndex(m.scene, names[2]);
      if (a !== ri && b !== ri) continue;
      const other = a === ri ? b : a;
      const fix = d.code === "room-touch" ? { label: "Add a door", run: () => act.addWay(si, ri, other) } : null;
      add({ at: towards(p, m.plans[other]) || top, level: d.level, text: plainWords(d, m.scene, ri), fix });
    } else if (path === rp || path.startsWith(rp + "/")) {
      add({ at: top, level: d.level, text: plainWords(d, m.scene, ri), fix: null });
    }
  }
  // the editor's own: keys counted, and what waits on a cause there isn't
  for (const door of m.keys.short) {
    if (!door.rooms.includes(ri) || !door.spot) continue;
    const boss = door.kind === "boss";
    add({ at: door.spot, level: "warning", ptr: door.ptr,
          text: boss ? "The boss door has no boss key in this dungeon." : "It's locked, and no key opens it.",
          fix: { label: boss ? "Put the boss key in a chest here" : "Put a key in a chest here", run: () => {
            const made = putKeyChest(si, ri, boss);
            select(made);
          } } });
  }
  for (const k of m.keys.spare) {
    if (k.ri !== ri || !k.spot) continue;
    add({ at: k.spot, level: "warning", ptr: k.ptr, text: "This key opens nothing: connect it to a locked door.",
          fix: { label: "Connect it", run: () => {
            select(k.ptr);
            wires.set({ connecting: { si, ri, cause: k } });
          } } });
  }
  for (const w of m.waiting) {
    const end = w.end;
    const here = end.type === "door" ? end.rooms.includes(ri) : end.ri === ri;
    if (!here || !end.spot) continue;
    const how = w.how === "moves" && isGate(end.value) ? "opens" : w.how;
    add({ at: end.spot, level: "warning", ptr: end.ptr, text: `${WAITS[how] || "Nothing sets it off"} yet: connect ` +
      "a switch to it.", fix: null });
  }
  return out;
}

// What an effect that waits on nothing is missing, by how it waits
const WAITS = { lock: "Nothing opens it", appear: "Nothing makes it appear", appears: "Nothing makes it appear",
                lit: "Nothing lights it", gone: "Nothing makes it go away", shown: "Nothing makes it show up",
                moves: "Nothing sets it off", stops: "Nothing stops it", opens: "Nothing opens it" };

// A spot inside room p, on its side toward room q
function towards(p, q) {
  if (!q) return null;
  const cx = (p.x0 + p.x1) / 2, cz = (p.z0 + p.z1) / 2;
  const qx = Math.max(p.x0 + 40, Math.min(p.x1 - 40, (q.x0 + q.x1) / 2));
  const qz = Math.max(p.z0 + 40, Math.min(p.z1 - 40, (q.z0 + q.z1) / 2));
  return [cx + (qx - cx) * 0.85, cz + (qz - cz) * 0.85];
}

export function HintsOverlay(props) {
  if (props.mode !== "simple") return null;
  return html`<${Hints} ...${props} />`;
}

function Hints({ si, ri, planRef }) {
  const problems = useProblems(`/scenes/${si}`);
  const sceneV = useProject((p) => get(p, `/scenes/${si}`));
  const m = useMemo(() => readScene(store.project, si), [sceneV, si]);
  const view = usePlanView(planRef);
  const [open, setOpen] = useState(null);
  const hints = useMemo(() => hintsIn(m, problems, si, ri), [m, problems, si, ri]);
  const plan = view.plan;
  if (!plan || !hints.length) return null;
  return html`<div class="wh" data-hints=${hints.length}>${hints.map((h) => {
    const [x, y] = plan.toScreen(h.at[0], h.at[1]);
    const on = open === h.text;
    // (its card opens toward the plan's middle, so it stays on the plan and off the 3D peek in its corner)
    const peek = plan.clear && x + 12 + 270 > plan.w - plan.clear[0] && y - 16 + 110 > plan.h - plan.clear[1];
    const flip = (x + 12 + 270 > plan.w || peek ? " flip" : "") + (y - 16 + 150 > (plan.footTop || plan.h) ? " up" : "");
    return html`<div key=${h.id} class=${"wh-mark " + (h.level === "error" ? "bad" : "warn") + (on ? " open" : "") + flip}
      style=${`left:${x + 12}px;top:${y - 16}px`} data-hint=${h.ptr || "room"}>
      <button type="button" class="wh-dot" aria-label=${h.text} title=${h.text} onClick=${(e) => {
        e.stopPropagation();
        if (!on) sfx("hint");
        setOpen(on ? null : h.text);
      }}>!</button>
      <div class="wh-card" onPointerDown=${(e) => e.stopPropagation()}><p>${h.text}</p>
        ${h.fix ? html`<button type="button" class="wb-btn primary" data-fix onClick=${(e) => {
          e.stopPropagation();
          h.fix.run();
          setOpen(null);
          sfx("done");
          toast("Fixed: " + h.fix.label.toLowerCase() + ".", { action: { label: "Undo", fn: () => {
            store.undo();
            sfx("undo");
          } } });
        }}><${Art} name="wire:cause" size=${16} />${h.fix.label}</button>` : null}</div>
    </div>`;
  })}</div>`;
}
