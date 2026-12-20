// The dungeon's map in simple mode (EASY.md; README.md, "Simple mode: connections, bubbles and the map"): the rooms
// from above as big tiles, dragged into place (snapping, their doors following); a door drawn by dragging from one
// room's wall to the room it touches; the green start flag dragged to a room; a double click opens a room. Beside
// it: the dungeon's name, kind and music, the chosen room or door, the keys adding up in words, what's wrong on the
// map with a Fix it, and the doors in Termina (where Link comes in from the game's own world, and the way back).
// Today's map (scene.js) stays advanced mode's; this one answers only while isSimple().
import { html, useEffect, useLayoutEffect, useMemo, useRef, useState } from "../lib/html.js";
import { join } from "../lib/pointer.js";
import { useRom } from "../app/rom.js";
import { useProblems } from "../checks.js";
import { lists } from "../manifest.js";
import { isSimple } from "../mode.js";
import { GameRoomPicker } from "../places/picker.js";
import { textOf } from "../people/words.js";
import { store, useProject } from "../store.js";
import { Art } from "../ui/art.js";
import { Icon, toast } from "../ui/index.js";
import { RIcon } from "../rooms/icons.js";
import { sfx } from "../ui/sfx.js";
import { registerView } from "../views.js";
import { artUrl as artHref } from "../wires/art.js";
import { DoorBody } from "../wires/bubble.js";
import { deletePart } from "../wires/connect.js";
import { plainWords, putKeyChest } from "../wires/hints.js";
import { doorName, readScene } from "../wires/model.js";
import { putDoor, startIndex } from "../wires/parts.js";
import * as act from "./actions.js";
import * as g from "./geometry.js";
import { RomNeeded, ScenePicker, sceneWords, useGameRoom, useGameScenes } from "./places.js";
import { drawingOf, heightRange } from "./plan.js";
import { songWords } from "./scene.js";
import { pretty, roomName } from "../easy/words.js";

const obj = (v) => (v && typeof v === "object" && !Array.isArray(v) ? v : {});
const arr = g.arr;

// The toolbar's look, the room view's zoom's (rooms.css .rc-zoom): its own file, on ui/theme.css's variables
if (typeof document !== "undefined" && !document.querySelector("link[data-map-easy]")) {
  const link = document.createElement("link");
  link.rel = "stylesheet";
  link.href = new URL("./easy.css", import.meta.url).href;
  link.dataset.mapEasy = "";
  document.head.appendChild(link);
}
// The room kept clear around the dungeon as it's fitted: the tools at the stage's top, the tip at its foot
const PAD = { top: 58, bottom: 44, side: 28 };
const KINDS = [["dungeon", "kind:dungeon", "Dungeon", "Floor switches, push blocks and a dungeon's camera"],
               ["normal", "kind:normal", "Outdoors", "A field's or a town's camera and sound"],
               ["indoors", "kind:indoors", "Indoors", "A house's camera and sound"]];
const DOOR_ART = { door: "door:door", shutter: "door:bars", boss: "door:boss", opening: "door:opening",
                   hall: "door:passage" };
const ORDINAL = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth"];
const count = (n, one, many = one + "s") => `${n} ${n === 1 ? one : many}`;
const fresh = (names, base) => {
  let n = base;
  for (let k = 2; names.includes(n); k++) n = base + "_" + k;
  return n;
};

// The room whose floor is at (x, z), or null
function roomAt(plans, x, z) {
  for (const p of plans) {
    if (!p) continue;
    const c = g.findCell(p, x, z);
    if (c && (p.boxed || g.cellAt(p, c[0], c[1]))) return p.index;
  }
  return null;
}

// A room's name on the map: as big as fits (15 px down to 10, then shortened), where it meets neither a door mark nor
// the start flag: the middle where it can, else a little above or below it, or toward a side
let measurer = null;
function textWidth(text, size) {
  if (!measurer) measurer = document.createElement("canvas").getContext("2d");
  measurer.font = `700 ${size}px ${getComputedStyle(document.body).fontFamily}`;
  return measurer.measureText(text).width;
}
function roomLabel(name, [x0, y0, x1, y1], marks, R, flag) {
  const wide = x1 - x0, tall = y1 - y0;
  const hits = (cx, y, half, size) => marks.some((m) => Math.abs(m.x - cx) < half + R && Math.abs(m.y - y) <
    size / 2 + R + 1) || (flag && flag[0] + 34 > cx - half && flag[0] - 12 < cx + half && flag[1] + 8 > y - size / 2 &&
    flag[1] - 40 < y + size / 2);
  let best = null;
  for (let size = 15; size >= 10; size--) {
    const half = textWidth(name, size) / 2 + 3;
    if (2 * half > wide - 6) continue;
    for (const [fy, py] of [[0.5, 0], [0.32, 1], [0.68, 1], [0.2, 2], [0.8, 2]]) {
      for (const [cx, px] of [[(x0 + x1) / 2, 0], [x0 + 4 + half, 2], [x1 - 4 - half, 2]]) {
        const y = y0 + tall * fy;
        const score = size - py - px;
        if ((!best || score > best.score) && !hits(cx, y, half, size)) best = { x: cx, y, size, text: name, score };
      }
    }
  }
  if (best) return best;
  // (no room for it whole: shortened in the middle)
  let text = name;
  while (text.length > 3 && textWidth(text, 10) > wide - 12) text = text.slice(0, -2).trimEnd() + "…";
  return { x: (x0 + x1) / 2, y: (y0 + y1) / 2, size: 10, text };
}

// Rooms by how many doors from the start's room
function hopsFrom(ways, start) {
  const dist = new Map([[start, 0]]);
  const queue = [start];
  while (queue.length) {
    const r = queue.shift();
    for (const w of ways) {
      if (!w || !w.a || !w.b) continue;
      const o = w.a.index === r ? w.b.index : w.b.index === r ? w.a.index : null;
      if (o === null || dist.has(o)) continue;
      dist.set(o, dist.get(r) + 1);
      queue.push(o);
    }
  }
  return dist;
}

// The keys adding up, in words: [sentence, ok]
export function keysWords(m) {
  const locked = m.keys.keyDoors.length + m.keys.bossDoors.length;
  const keys = m.keys.small.length + m.keys.boss.length;
  if (!locked && !keys) return ["No locked doors and no keys.", true];
  const head = `${count(locked, "locked door")}, ${count(keys, "key")}`;
  if (m.keys.short.length) {
    return [`${head}: ${m.keys.short.length === 1 ? "one door has" : m.keys.short.length + " doors have"} no key yet.`,
            false];
  }
  if (m.keys.spare.length) {
    return [`${head}: ${m.keys.spare.length === 1 ? "one key opens" : m.keys.spare.length + " keys open"} nothing.`,
            false];
  }
  return [`${head}: all good.`, true];
}

function EasyMap({ ptr }) {
  const si = +ptr.split("/")[2];
  const project = useProject();
  const scene = obj(arr(obj(project).scenes)[si]);
  const plans = useMemo(() => g.plansOf(scene), [scene]);
  const ways = useMemo(() => g.placeWays(plans, scene), [plans, scene]);
  const m = useMemo(() => readScene(project, si), [project, si]);
  const drawings = useMemo(() => {
    const [lo, hi] = heightRange(plans);
    return plans.map((p) => (p ? drawingOf(p, lo, hi) : null));
  }, [plans]);
  const stage = useRef(null);
  const st = useRef({}).current;
  const [size, setSize] = useState(null);
  const [view, setView] = useState(null);
  const [live, setLive] = useState(null);
  const [chosen, setChosen] = useState(null);

  useLayoutEffect(() => {
    const el = stage.current;
    const measure = () => setSize([el.clientWidth, el.clientHeight]);
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    measure();
    return () => ro.disconnect();
  }, []);
  useEffect(() => {
    setView(null);
    setChosen(null);
  }, [si]);
  const bounds = useMemo(() => {
    const b = [Infinity, Infinity, -Infinity, -Infinity];
    for (const p of plans) {
      if (!p) continue;
      b[0] = Math.min(b[0], p.x0); b[1] = Math.min(b[1], p.z0); b[2] = Math.max(b[2], p.x1); b[3] = Math.max(b[3], p.z1);
    }
    return b[0] < b[2] ? b : [-500, -500, 500, 500];
  }, [plans]);
  const fit = () => {
    if (!size) return;
    const s = Math.min((size[0] - 2 * PAD.side) / (bounds[2] - bounds[0]),
                       (size[1] - PAD.top - PAD.bottom) / (bounds[3] - bounds[1]));
    const k = Math.max(0.03, Math.min(1.5, s));
    // (the middle of the space between the tools and the tip)
    setView({ cx: (bounds[0] + bounds[2]) / 2, cz: (bounds[1] + bounds[3]) / 2 - (PAD.top - PAD.bottom) / 2 / k, scale: k });
  };
  useEffect(() => {
    if (size && !view) fit();
  }, [size, view]);
  // (a chosen room or door that's gone is forgotten)
  if (chosen && ((chosen.room !== undefined && !plans[chosen.room]) || (chosen.door !== undefined &&
      !arr(scene.doors)[chosen.door]))) setChosen(null);

  const v = view || { cx: 0, cz: 0, scale: 0.3 };
  const [w, h] = size || [800, 600];
  const toScreen = (x, z) => [(x - v.cx) * v.scale + w / 2, (z - v.cz) * v.scale + h / 2];
  const toWorld = (sx, sy) => [(sx - w / 2) / v.scale + v.cx, (sy - h / 2) / v.scale + v.cz];
  const local = (e) => {
    const r = stage.current.getBoundingClientRect();
    return [e.clientX - r.left, e.clientY - r.top];
  };
  const choose = (c) => {
    setChosen(c);
    sfx("pick");
  };
  const begin = (e, d) => {
    if (e.button !== 0) return;
    e.preventDefault();
    e.stopPropagation();
    stage.current.setPointerCapture(e.pointerId);
    st.drag = { ...d, start: local(e), moved: false, v0: v };
  };
  const dragged = (d, e) => {
    const [sx, sy] = local(e);
    const ddx = sx - d.start[0], ddy = sy - d.start[1];
    if (!d.moved && Math.hypot(ddx, ddy) < 5) return null;
    d.moved = true;
    const [x, z] = toWorld(sx, sy);
    if (d.kind === "room") {
      const [dx, dz] = g.snapDelta(plans[d.i], ddx / v.scale, ddy / v.scale);
      return { kind: "room", i: d.i, dx, dz };
    }
    return { kind: d.kind, a: d.a, from: d.from, to: [x, z], over: roomAt(plans, x, z) };
  };
  const onMove = (e) => {
    const d = st.drag;
    if (!d) return;
    if (d.kind === "pan") {
      const [sx, sy] = local(e);
      const ddx = sx - d.start[0], ddy = sy - d.start[1];
      if (d.moved || Math.hypot(ddx, ddy) >= 5) {
        d.moved = true;
        setView({ ...d.v0, cx: d.v0.cx - ddx / d.v0.scale, cz: d.v0.cz - ddy / d.v0.scale });
      }
      return;
    }
    const l = dragged(d, e);
    if (l) setLive(l);
  };
  const onUp = (e) => {
    const d = st.drag;
    st.drag = null;
    setLive(null);
    if (!d) return;
    const l = d.kind === "pan" ? null : dragged(d, e);
    if (!d.moved) {
      if (d.kind === "room") choose({ room: d.i });
      else if (d.kind === "flag") choose({ start: true });
      else if (d.kind === "pan") setChosen(null);
      return;
    }
    if (d.kind === "room" && l && (l.dx || l.dz)) {
      if (act.moveRoom(si, d.i, l.dx, l.dz)) sfx("place");
    } else if (d.kind === "door" && l) {
      if (l.over === null || l.over === d.a) {
        sfx("hint");
        toast("Let go over the room next door to put a door between them.", { kind: "bad" });
        return;
      }
      const made = putDoor({ si, ri: d.a, project: store.project, at: d.from, to: l.over, reach: Infinity }, "door");
      if (made) {
        setChosen({ door: +made.split("/").pop() });
        toast(`A door between ${pretty(plans[d.a].name)} and ${pretty(plans[l.over].name)}.`, { action: { label: "Undo",
          fn: () => store.undo() } });
      }
    } else if (d.kind === "flag" && l) {
      if (l.over === null) {
        sfx("hint");
        toast("Put the start point on a room's floor.", { kind: "bad" });
        return;
      }
      const k = startIndex(store.project, si);
      const done = arr(scene.spawns).length ? act.moveSpawn(si, k, plans[l.over], l.to[0], l.to[1]) :
        act.addSpawn(si, plans[l.over], l.to[0], l.to[1]);
      if (done) {
        sfx("place");
        setChosen({ start: true });
      }
    }
  };
  const onWheel = (e) => {
    e.preventDefault();
    const [sx, sy] = local(e);
    const [x, z] = toWorld(sx, sy);
    const s = Math.max(0.03, Math.min(3, v.scale * Math.exp(-e.deltaY * 0.0015)));
    setView({ scale: s, cx: x - (sx - w / 2) / s, cz: z - (sy - h / 2) / s });
  };
  const zoom = (f) => setView({ ...v, scale: Math.max(0.03, Math.min(3, v.scale * f)) });
  const addRoom = () => {
    const by = chosen && chosen.room !== undefined && plans[chosen.room] ? chosen.room :
      plans.map((p, i) => (p ? i : -1)).filter((i) => i >= 0).pop();
    const at = act.addRoomBeside(si, by === undefined ? null : by);
    if (at) {
      sfx("place");
      const i = +at.split("/").pop();
      setChosen({ room: i });
      // (the strip's + Room's words: the same action says the same thing wherever it's done)
      toast(`Added a room beside ${roomName(arr(scene.rooms)[by], by)}, joined to it by a door.`,
            { action: { label: "Undo", fn: () => store.undo() } });
    }
  };

  // The start point
  const k = startIndex(project, si);
  const spawn = obj(arr(scene.spawns)[k]);
  const startRoom = typeof spawn.room === "string" ? plans.findIndex((p) => p && p.name === spawn.room) :
    Number.isInteger(spawn.room) ? spawn.room : -1;
  const startSpot = startRoom >= 0 && plans[startRoom] ? g.spotOf(plans[startRoom], spawn) : null;
  const isStart = obj(project.start).scene === scene.name;

  const offset = (i) => (live && live.kind === "room" && live.i === i ? [live.dx, live.dz] : [0, 0]);
  const t = `translate(${w / 2} ${h / 2}) scale(${v.scale}) translate(${-v.cx} ${-v.cz})`;
  const flagAt = live && live.kind === "flag" ? toScreen(...live.to) : startSpot ?
    toScreen(startSpot[0] + offset(startRoom)[0], startSpot[1] + offset(startRoom)[1]) : null;
  const over = live && (live.kind === "door" || live.kind === "flag") ? live.over : null;
  // The doors' marks, kept apart where two walls' doors come close
  const R = Math.max(11, Math.min(19, v.scale * 70));
  const marks = [];
  ways.forEach((wy, n) => {
    if (!wy || !wy.pos) return;
    const d = obj(arr(scene.doors)[n]);
    const moving = live && live.kind === "room" && ((wy.a && wy.a.index === live.i) || (wy.b && wy.b.index === live.i));
    let [x, y] = toScreen(wy.pos[0] + (moving ? live.dx : 0), wy.pos[1] + (moving ? live.dz : 0));
    for (const o of marks) {
      const dx = x - o.x, dy = y - o.y, dist = Math.hypot(dx, dy);
      if (dist >= 2 * R + 2) continue;
      const [ux, uy] = dist > 0.01 ? [dx / dist, dy / dist] : [1, 0];
      x = o.x + ux * (2 * R + 2);
      y = o.y + uy * (2 * R + 2);
    }
    marks.push({ n, x, y, kind: d.kind || "door", lock: d.lock, wy });
  });

  return html`<div class="em" data-map=${si}>
    <${Head} ptr=${ptr} scene=${scene} />
    <div class="em-main">
      <div class="em-stage" ref=${stage} onPointerDown=${(e) => begin(e, { kind: "pan" })} onPointerMove=${onMove}
          onPointerUp=${onUp} onPointerCancel=${onUp} onWheel=${onWheel}>
        <svg class="em-svg" width=${w} height=${h}>
          <defs><pattern id="em-dots" width="24" height="24" patternUnits="userSpaceOnUse">
            <circle cx="12" cy="12" r="1.2" fill="#2d2850" /></pattern></defs>
          <rect width=${w} height=${h} fill="url(#em-dots)" />
          <g transform=${t}>
            ${plans.map((p, i) => p && drawings[i] && html`<g key=${i} data-room=${i}
                class=${"em-room" + (chosen && chosen.room === i ? " on" : "") + (over === i ? " near" : "") +
                  (live && live.kind === "room" && live.i === i ? " moving" : "")}
                transform=${`translate(${offset(i)[0]} ${offset(i)[1]})`}
                onPointerDown=${(e) => begin(e, { kind: "room", i })}
                onDblClick=${() => { sfx("open"); act.openRoom(si, i); }}>
              <title>${pretty(p.name)}: drag it to move it, double-click it to open it</title>
              ${drawings[i].runs.map((r, n) => html`<rect key=${n} x=${r.x} y=${r.z} width=${r.w} height=${r.h}
                fill=${r.fill} />`)}
              ${drawings[i].water.map((r, n) => html`<rect key=${"w" + n} x=${r.x} y=${r.z} width=${r.w} height=${r.h}
                fill="rgba(60, 130, 220, .45)" />`)}
              <path class="em-lines" d=${drawings[i].lines} vector-effect="non-scaling-stroke" />
              <path class="em-walls" d=${drawings[i].walls} vector-effect="non-scaling-stroke" />
              <path class="em-edge" d=${drawings[i].walls} vector-effect="non-scaling-stroke" data-edge=${i}
                onPointerDown=${(e) => begin(e, { kind: "door", a: i, from: toWorld(...local(e)) })}>
                <title>Drag from this wall to the room next door to make a door</title></path>
            </g>`)}
          </g>
          ${plans.map((p, i) => {
            if (!p) return null;
            const [ax, ay] = toScreen(p.x0 + offset(i)[0], p.z0 + offset(i)[1]);
            const [bx, by] = toScreen(p.x1 + offset(i)[0], p.z1 + offset(i)[1]);
            const l = roomLabel(pretty(p.name), [ax, ay, bx, by], marks, R, flagAt);
            return html`<text key=${"n" + i} class="em-label" x=${l.x} y=${l.y} style=${`font-size:${l.size}px`}>${l.text}
              </text>`;
          })}
          ${marks.map(({ n, x, y, kind, lock, wy }) => {
            const lockArt = kind === "boss" ? "lock:boss-key" : lock === "clear" ? "lock:cleared" :
              lock && typeof lock === "object" ? ("switch" in lock ? "lock:switch" : "lock:key") : null;
            return html`<g key=${"d" + n} class=${"em-door" + (chosen && chosen.door === n ? " on" : "")}
                data-door=${n} transform=${`translate(${x} ${y})`} onPointerDown=${(e) => e.stopPropagation()}
                onClick=${() => choose({ door: n })}>
              <title>${doorTip(kind, lock, wy)}</title>
              <circle class="em-door-ring" r=${R} />
              <image href=${artHref(DOOR_ART[kind] || "door:door")} x=${-0.75 * R} y=${-0.75 * R} width=${1.5 * R}
                height=${1.5 * R} />
              ${lockArt ? html`<image href=${artHref(lockArt)} x=${0.35 * R} y=${-1.3 * R} width=${R} height=${R} />` :
                null}
              <circle class="em-door-hit" r=${R + 3} />
            </g>`;
          })}
          ${live && live.kind === "door" ? html`<line class="em-drawn" x1=${toScreen(...live.from)[0]}
            y1=${toScreen(...live.from)[1]} x2=${toScreen(...live.to)[0]} y2=${toScreen(...live.to)[1]} />` : null}
          ${flagAt ? html`<g class="em-flag" data-start=${k} transform=${`translate(${flagAt[0]} ${flagAt[1]})`}
              onPointerDown=${(e) => begin(e, { kind: "flag" })}>
            <title>${isStart ? "Where Link starts" : "Where Link comes in"}: drag the flag to another room</title>
            <ellipse cx="0" cy="2" rx="13" ry="5" fill="rgba(0, 0, 0, .45)" />
            <image href=${artHref("start")} x="-8" y="-38" width="40" height="40" />
            <circle r="24" cy="-16" fill="transparent" />
          </g>` : null}
        </svg>
        <div class="em-tools" onPointerDown=${(e) => e.stopPropagation()}>
          <button type="button" class="em-add" data-add-room title="A new room beside the chosen room (or the last one), with a door"
            onClick=${addRoom}><${Art} name="ui:room-add" size=${20} /><span>Room</span></button>
          <div class="em-zoom" role="group" aria-label="the map's zoom">
            <button type="button" title="Closer (the wheel)" aria-label="zoom in" onClick=${() => zoom(1.25)}>
              <${Icon} name="plus" size=${16} /></button>
            <button type="button" title="Farther (the wheel)" aria-label="zoom out" onClick=${() => zoom(0.8)}>
              <${RIcon} name="minus" size=${16} /></button>
            <button type="button" title="See every room" aria-label="see every room" data-fit onClick=${fit}>
              <${RIcon} name="fit" size=${16} /></button>
          </div>
        </div>
        <p class="em-tip">Drag a room to move it. Drag from a wall to the room next door for a door. Double-click a room
          to open it.</p>
      </div>
      <aside class="em-side">
        <${Chosen} si=${si} ptr=${ptr} m=${m} scene=${scene} plans=${plans} chosen=${chosen} setChosen=${setChosen}
          isStart=${isStart} startRoom=${startRoom} onAddRoom=${addRoom} />
        <${Keys} si=${si} m=${m} ways=${ways} startRoom=${startRoom} />
        <${MapHints} si=${si} ptr=${ptr} scene=${scene} plans=${plans} />
        <${TerminaDoors} si=${si} scene=${scene} k=${k} />
      </aside>
    </div>
  </div>`;
}

function doorTip(kind, lock, wy) {
  const between = wy.a && wy.b ? ` between ${pretty(wy.a.name)} and ${pretty(wy.b.name)}` : "";
  const opens = kind === "boss" ? ": the boss key opens it" : lock === "clear" ? ": it opens when the room is beaten" :
    lock && typeof lock === "object" ? ("switch" in lock ? ": a switch opens it" : ": a small key opens it") : "";
  return `${doorName(kind).replace(/^./, (c) => c.toUpperCase())}${between}${opens}`;
}

// The dungeon's name (its title card's words), kind and music
function Head({ ptr, scene }) {
  const text = useProject((p) => p && p.text);
  const names = Object.keys(obj(text));
  const title = scene.title;
  const has = typeof title === "string" && names.includes(title);
  const words = has ? textOf(text[title]) : "";
  const [draft, setDraft] = useState(null);
  const kind = scene.kind === undefined ? "dungeon" : scene.kind;
  const save = (typed) => {  // (the input's own words: a blur can come before the render that saw the last key)
    if (draft === null && typed === undefined) return;
    const t = String(typed !== undefined ? typed : draft).trim();
    setDraft(null);
    if (t === words || !t) return;
    if (has) {
      const msg = text[title];
      store.set(msg && typeof msg === "object" ? join("/text", title, "text") : join("/text", title), t, "rename the dungeon");
    } else {
      const name = fresh(names, (typeof scene.name === "string" ? scene.name : "scene") + "_title");
      store.batch("name the dungeon", () => {
        if (!text || typeof text !== "object") store.set("/text", {});
        store.insert(join("/text", name), t);
        store.set(join(ptr, "title"), name);
      });
    }
    sfx("done");
  };
  return html`<div class="em-head">
    <label class="em-name" title="The dungeon's name: its title card as Link comes in">
      <${Art} name="kind:dungeon" size=${28} />
      <input value=${draft !== null ? draft : words} placeholder="Name your dungeon" aria-label="the dungeon's name"
        data-name onInput=${(e) => setDraft(e.currentTarget.value)} onBlur=${(e) => save(e.currentTarget.value)}
        onKeyDown=${(e) => e.key === "Enter" && e.currentTarget.blur()} />
    </label>
    <div class="em-field em-kinds" role="radiogroup" aria-label="what kind of place">
      ${KINDS.map(([id, art, label, tip]) => html`<button type="button" key=${id} role="radio" aria-checked=${kind === id}
        class=${"em-kind" + (kind === id ? " on" : "")} data-kind=${id} title=${tip}
        onClick=${() => { if (kind !== id) { store.set(join(ptr, "kind"), id, "make it " + label.toLowerCase()); sfx("pick"); } }}>
        <${Art} name=${art} size=${24} /><span>${label}</span></button>`)}
    </div>
    <label class="em-field" title="The song that plays in it">
      <${Art} name="music" size=${24} />
      <select aria-label="music" data-music value=${scene.music || ""} onChange=${(e) => {
        store.set(join(ptr, "music"), e.currentTarget.value || null, "change the music");
        sfx("pick");
      }}>${[null, ...arr(lists.songs)].map((s) => html`<option key=${s || "none"} value=${s || ""}
        selected=${(scene.music || null) === s}>${songWords(s)}</option>`)}</select>
    </label>
  </div>`;
}

// The chosen room, door or start point; a word on what to do while nothing is
function Chosen({ si, ptr, m, scene, plans, chosen, setChosen, isStart, startRoom, onAddRoom }) {
  if (chosen && chosen.door !== undefined) {
    const dptr = join(ptr, "doors", chosen.door);
    const d = obj(arr(scene.doors)[chosen.door]);
    const rooms = arr(d.rooms);
    return html`<section class="em-card" data-chosen="door">
      <h3><${Art} name=${DOOR_ART[d.kind || "door"] || "door:door"} size=${28} title=${doorName(d.kind || "door")
        .replace(/^./, (c) => c.toUpperCase())} />
        ${doorName(d.kind || "door").replace(/^./, (c) => c.toUpperCase())}</h3>
      <p class="wb-quiet">Between ${rooms.map((r) => pretty(typeof r === "string" ? r : plans[r] ? plans[r].name :
        "a room")).join(" and ")}.</p>
      <${DoorBody} m=${m} si=${si} ri=${null} ptr=${dptr} d=${d} end=${m.ends.get(dptr)} />
      <div class="wb-foot"><button type="button" class="wb-btn danger" data-act="delete" onClick=${() => {
        deletePart(si, dptr, "delete the door");
        setChosen(null);
        sfx("erase");
        toast("Deleted the door.", { action: { label: "Undo", fn: () => store.undo() } });
      }}>Delete</button></div>
    </section>`;
  }
  if (chosen && chosen.room !== undefined && plans[chosen.room]) {
    const p = plans[chosen.room];
    return html`<section class="em-card" data-chosen="room">
      <h3><${Art} name="room" size=${28} title="A room" /> ${pretty(p.name)}</h3>
      <p class="wb-quiet">${startRoom === chosen.room ? (isStart ? "Link starts the game here. " : "Link comes in here. ") :
        ""}Drag it on the map to move it; its doors follow.</p>
      <div class="wb-foot">
        <button type="button" class="wb-btn primary" data-act="open" onClick=${() => { sfx("open"); act.openRoom(si, chosen.room); }}>
          Open the room</button>
        <button type="button" class="wb-btn" data-act="beside" onClick=${() => {
          const at = act.addRoomBeside(si, chosen.room);
          if (at) {
            sfx("place");
            setChosen({ room: +at.split("/").pop() });
          }
        }}>Add a room beside it</button>
      </div>
    </section>`;
  }
  if (chosen && chosen.start) {
    return html`<section class="em-card" data-chosen="start">
      <h3><${Art} name="start" size=${28} title="The start point" /> ${isStart ? "Where Link starts" : "Where Link comes in"}</h3>
      <p class="wb-quiet">Drag the green flag to another room's floor to move it.</p>
    </section>`;
  }
  // (a dungeon of one room: the next one is the thing to do here)
  if (plans.filter(Boolean).length === 1) {
    return html`<section class="em-card em-howto" data-map-empty="one-room">
      <h3>The dungeon's map</h3>
      <p class="wb-quiet">One room so far. Add the next one beside it, joined to it by a door.</p>
      <div class="wb-foot"><button type="button" class="wb-btn primary" data-act="add-room" onClick=${onAddRoom}>
        Add a room beside it</button></div>
    </section>`;
  }
  return html`<section class="em-card em-howto">
    <h3>The dungeon's map</h3>
    <p class="wb-quiet">Click a room or a door to change it. Drag the green flag to choose where Link starts.</p>
  </section>`;
}

// The keys adding up, with a Fix it where a door has none
function Keys({ si, m, ways, startRoom }) {
  const [words, ok] = keysWords(m);
  const short = m.keys.short[0];
  const fix = () => {
    const boss = obj(short.value).kind === "boss";
    const dist = hopsFrom(ways, startRoom >= 0 ? startRoom : 0);
    const [a, b] = short.rooms;
    const near = (dist.has(b) ? dist.get(b) : 99) < (dist.has(a) ? dist.get(a) : 99) ? b : a;
    const made = putKeyChest(si, near, boss);
    if (made) {
      sfx("done");
      toast(`Put a chest with ${boss ? "the boss key" : "a small key"} in ${pretty(m.scene.rooms[near].name)}.`,
            { action: { label: "Undo", fn: () => store.undo() } });
    }
  };
  return html`<section class=${"em-card em-keys " + (ok ? "ok" : "warn")} data-keys>
    <h3><${Art} name="lock:key" size=${24} title="Keys and locks" /> Keys and locks</h3>
    <p data-keys-words>${words}</p>
    ${short ? html`<div class="wb-foot"><button type="button" class="wb-btn primary" data-fix="key" onClick=${fix}>
      ${obj(short.value).kind === "boss" ? "Put the boss key in a chest" : "Put a key in a chest"}</button></div>` : null}
  </section>`;
}

// What the check finds wrong on the map: rooms touching with no door, rooms on top of each other
function MapHints({ si, ptr, scene, plans }) {
  const problems = useProblems(ptr);
  const list = problems.filter((d) => /^room-(touch|overlap|gap)$/.test(d.code));
  if (!list.length) return null;
  return html`<section class="em-card em-hint" data-map-hints>
    <h3><${Art} name="wire:effect" size=${24} title="To fix" /> To fix on the map</h3>
    ${list.slice(0, 6).map((d, n) => {
      const names = /'([^']+)' and '([^']+)'/.exec(d.message || "");
      const a = names ? plans.findIndex((p) => p && p.name === names[1]) : -1;
      const b = names ? plans.findIndex((p) => p && p.name === names[2]) : -1;
      return html`<div class="em-hint-row" key=${n} data-hint=${d.code}>
        <span>${plainWords(d, scene)}</span>
        ${d.code === "room-touch" && a >= 0 && b >= 0 ? html`<button type="button" class="wb-btn primary" data-fix="door"
          onClick=${() => {
            const made = act.addWay(si, a, b, "door");
            if (made) {
              sfx("done");
              toast("Fixed: a door between them.", { action: { label: "Undo", fn: () => store.undo() } });
            }
          }}>Add a door</button>` : null}
      </div>`;
    })}
  </section>`;
}

// Doors in Termina: where Link comes in from the game's own world, and whether he comes back out there
function TerminaDoors({ si, scene, k }) {
  const places = useProject((p) => p && p.places);
  const scenes = useGameScenes();
  const [open, setOpen] = useState(null);
  const list = arr(places).map((pl, n) => ({ pl: obj(pl), n }))
    .filter(({ pl }) => (pl.what || "door") === "door" && obj(pl.to).scene === scene.name);
  const add = () => {
    const n = act.addTerminaDoor(si, k);
    sfx("place");
    setOpen(n);
  };
  return html`<section class="em-card em-place" data-termina>
    <h3><${Art} name="door:door" size=${24} title="A door in Termina" /> Doors in Termina</h3>
    <p class="wb-quiet">${list.length ? "Where Link comes in from the game's own world." :
      "No way in from the game's own world yet."}</p>
    ${list.map(({ pl, n }) => html`<div class="em-place-row" key=${n} data-place=${n}>
      <div class="em-place-line">
        <span><b>${sceneWords(scenes, pl.scene) || "A room of the game's"}</b></span>
        <button type="button" class=${"wb-btn" + (open === n ? " on" : "")} data-move-place=${n}
          onClick=${() => setOpen(open === n ? null : n)}>${open === n ? "Done" : "Move"}</button>
        <button type="button" class="wb-x" title="Delete this door in Termina" onClick=${() => {
          store.remove("/places/" + n, "delete the door in Termina");
          sfx("erase");
          toast("Deleted the door in Termina.", { action: { label: "Undo", fn: () => store.undo() } });
        }}>Delete</button>
      </div>
      <label class="wb-check"><input type="checkbox" checked=${pl.way_back !== false} data-way-back=${n}
        onChange=${(e) => { store.set(`/places/${n}/way_back`, e.currentTarget.checked, "change the way back"); sfx("pick"); }} />
        <span>Leaving the dungeon brings Link back out here</span></label>
      ${open === n ? html`<${PlacePicker} n=${n} pl=${pl} scenes=${scenes} />` : null}
    </div>`)}
    <div class="wb-foot"><button type="button" class="wb-btn" data-add-place onClick=${add}>Add a door in Termina</button></div>
  </section>`;
}

function PlacePicker({ n, pl, scenes }) {
  const rom = useRom();
  const room = Number.isInteger(pl.room) ? pl.room : 0;
  const game = useGameRoom(pl.scene, room, rom.state, rom.sha1);
  const ptr = "/places/" + n;
  return html`<div class="em-picker">
    <${ScenePicker} value=${pl.scene} scenes=${scenes}
      onChange=${(s) => { store.set(ptr, { ...pl, scene: s, room: 0 }, "choose the game's place"); sfx("pick"); }} />
    ${rom.state !== "ok" ? html`<${RomNeeded} state=${rom.state} />` :
      game.error ? html`<p class="wb-quiet">That room couldn't be read from your ROM.</p>` :
      !game.room ? html`<p class="wb-quiet">Reading the room from your ROM...</p>` :
      html`<p class="wb-quiet">Click where the door goes; drag from it to turn it.</p>
        <${GameRoomPicker} room=${game.room} value=${{ pos: pl.pos, yaw: pl.yaw }} others=${[]}
          onChange=${({ pos, yaw }) => { store.set(ptr, { ...pl, pos, yaw }, "put the door there"); sfx("place"); }} />`}
  </div>`;
}

registerView({ id: "map-easy", priority: 20, match: (ptr) => (isSimple() && /^\/scenes\/\d+$/.test(ptr) ? {} : null),
               component: EasyMap });
