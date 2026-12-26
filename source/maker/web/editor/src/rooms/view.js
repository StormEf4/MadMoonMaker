// The room view (README.md, "Rooms"): the place a maker draws a room. A room on a grid is painted with its legend's
// letters on the plan (rooms/plan.js) and seen in 3D beside it (Room3D, fed by makerkit's preview after the maker
// pauses); a box room is sized by its edges. Pieces, things and spawns are added from the toolbar, chosen (the
// inspector shows them), dragged to another cell and deleted; the side panel has the brushes, the room's size and
// heights, its looks and what's in it. Every edit is one step of the undo, through the store.
import { html, useEffect, useLayoutEffect, useMemo, useRef, useState } from "../lib/html.js";
import { useOot, useRom } from "../app/rom.js";
import { get, join, under } from "../lib/pointer.js";
import { SchemaForm, schemaAt, Field } from "../forms/index.js";
import { kit } from "../kit.js";
import { problemsUnder, useProblems } from "../checks.js";
import { currentSelection, navigate, select, useRouteState, useSelection } from "../nav.js";
import { store, useProject } from "../store.js";
import { Button, Icon, Menu, toast } from "../ui/index.js";
import { schemaFiles } from "../forms/schema.js";
import { goTo } from "../app/bottom.js";
import { Room3D } from "./room3d.js";
import { Plan } from "./plan.js";
import { roomOverlays } from "./overlays.js";
import { useMode } from "../mode.js";
import { RIcon } from "./icons.js";
import { BoxRoomFields, BrushList, Fold, GridRoomFields, Looks, Spawns } from "./panel.js";
import { PIECE_KINDS, PIECE_NOTES, PIECE_WORDS, SOLID, THING_ORDER, THING_WORDS, brushWords, cellMiddle,
         cellOfMessage, cellSentence, gridOf, heightIn, isCell, newThing, resized, spawnHere, thingWords, words }
  from "./model.js";

// What the maker chose last, kept from room to room
const prefs = { tool: "paint", layout: "both", scope: "room", side: true };
const TOOLS = [
  { id: "select", key: "v", label: "Select", tip: "Select: choose a thing, drag it to another cell (V)" },
  { id: "paint", key: "b", label: "Paint", tip: "Paint cells with the chosen brush (B)" },
  { id: "rect", key: "r", label: "Rectangle", tip: "Paint a rectangle of cells (R)" },
  { id: "fill", key: "g", label: "Fill", tip: "Fill a patch of one letter with the brush (G)" },
  { id: "pick", key: "i", label: "Pick", tip: "Pick a cell's letter to paint with (I)" },
];
const SNAP = 10;
const snap = (v) => Math.round(v / SNAP) * SNAP;
const ROOM = /^\/scenes\/(\d+)\/rooms\/(\d+)$/;

export const isRoom = (ptr) => ROOM.test(ptr);

export function RoomView({ ptr }) {
  const room = useProject((p) => get(p, ptr));
  if (!room || typeof room !== "object" || Array.isArray(room)) return html`<${SchemaForm} ptr=${ptr} />`;
  const [, si, ri] = ROOM.exec(ptr);
  return html`<${Editor} key=${ptr} ptr=${ptr} si=${+si} ri=${+ri} />`;
}

// The kinds a room's put list can have (put.schema.json's), in the order a maker meets them
function thingKinds() {
  let kinds = THING_ORDER;
  try {
    kinds = schemaFiles().get("put.schema.json").properties.kind.enum;
  } catch (e) { /* the order's own list */ }
  return [...THING_ORDER.filter((k) => kinds.includes(k)), ...kinds.filter((k) => !THING_ORDER.includes(k))];
}

// Into a list at its end (made if it isn't there yet): the new item's pointer
function append(listPtr, value, label) {
  const list = store.get(listPtr);
  if (Array.isArray(list)) store.insert(join(listPtr, "-"), value, label);
  else store.set(listPtr, [value], label);
  return join(listPtr, store.get(listPtr).length - 1);
}

// makerkit's preview of the scene (or the room alone), asked for again once the maker pauses; an answer for a scene
// that has changed since it was asked for is dropped
export function usePreview(si, ri, scope, on, wait = 450) {  // (wait: ms after a change, for typing to stop)
  const scene = useProject((p) => get(p, `/scenes/${si}`));
  // (what's of either game's in it is drawn once the maker's ROM of that game is here)
  const roms = [useRom(), useOot()].map((r) => r.state === "ok").join();
  const [state, setState] = useState({ answer: null, count: 0, busy: false, error: null });
  const seq = useRef(0);
  const first = useRef(true);
  useEffect(() => {
    if (!on) return undefined;
    const my = ++seq.current;
    const delay = first.current ? 0 : wait;
    first.current = false;
    const t = setTimeout(async () => {
      try {
        await kit.ready;
        if (my !== seq.current) return;
        const want = get(store.project, `/scenes/${si}`);
        setState((s) => ({ ...s, busy: true }));
        const answer = await kit.call("preview.scene", store.project, si, scope === "room" ? ri : null);
        if (my !== seq.current || get(store.project, `/scenes/${si}`) !== want) return;  // (stale)
        // a scene that can't be made yet: the last one drawn stays, with what's in the way
        if (answer && answer.ok === false) setState((s) => ({ ...s, busy: false, error: answer.error || "a problem" }));
        else setState((s) => ({ answer, count: s.count + 1, busy: false, error: null }));
      } catch (e) {
        if (my === seq.current) setState((s) => ({ ...s, busy: false, error: e.message }));
      }
    }, delay);
    return () => clearTimeout(t);
  }, [scene, si, ri, scope, on, roms]);
  return state;
}

// The hover line: what's under the pointer, in words (its own state, so a hover renders only it)
function Status({ bind, hint }) {
  const [info, setInfo] = useState(null);
  bind.current = setInfo;
  let text = "";
  if (info && info.hit) text = info.hit.words[0].toUpperCase() + info.hit.words.slice(1);
  else if (info && info.edge) text = `The ${{ n: "north", s: "south", e: "east", w: "west" }[info.edge]} wall: drag it to size the room`;
  else if (info && info.cell) {
    const [c, r] = info.cell;
    const legend = (info.legend || {});
    text = `Column ${c}, row ${r}: ` + (isCell(info.letter) ? `${info.letter}, ${cellSentence(info.letter,
      legend[info.letter])}` : cellSentence(info.letter));
  } else if (info) text = `x ${info.x}, z ${info.z}`;
  return html`<div class="rv-status"><span class="rv-where">${text}</span><span class="rv-hint">${hint}</span></div>`;
}

function Editor({ ptr, si, ri }) {
  const editorMode = useMode();  // (simple or advanced: src/mode.js)
  const room = useProject((p) => get(p, ptr));
  const grid = Array.isArray(room.cells) || !Array.isArray(room.box);
  const g = grid ? gridOf(room) : null;
  const legend = (grid && room.legend && typeof room.legend === "object" ? room.legend : {});
  const spawns = useProject((p) => get(p, `/scenes/${si}/spawns`));
  const selected = useSelection();
  const route = useRouteState();
  const [tool, setTool0] = useState(grid ? prefs.tool : "select");
  const [brush, setBrush] = useState(() => Object.keys(legend)[0] || SOLID);
  const [placing, setPlacing] = useState(null);
  const [layout, setLayout0] = useState(prefs.layout);
  const [scope, setScope0] = useState(prefs.scope);
  const [side, setSide0] = useState(prefs.side);
  const [mode, setMode] = useState("panels");
  const [marked, setMarked] = useState(null);
  const setTool = (t) => {
    prefs.tool = t;
    setTool0(t);
    setPlacing(null);
  };
  const setLayout = (l) => setLayout0((prefs.layout = l));
  const setScope = (s) => setScope0((prefs.scope = s));
  const setSide = (s) => setSide0((prefs.side = s));
  const preview = usePreview(si, ri, scope, layout !== "plan");
  const roomProblems = useProblems(ptr);
  const sceneProblems = useProblems(`/scenes/${si}/spawns`).concat(useProblems(`/scenes/${si}/doors`));
  const canvas = useRef(null);
  const planBox = useRef(null);
  const plan = useRef(null);
  const three = useRef(null);
  const status = useRef(() => {});
  const S = useRef({});

  // (a brush renamed or deleted elsewhere, an undo: the first one instead)
  useEffect(() => {
    if (grid && brush !== SOLID && !(brush in legend) && !g.cells.some((row) => row.includes(brush))) {
      setBrush(Object.keys(legend)[0] || SOLID);
    }
  });

  // What's drawn on the plan: the pieces, the things and the spawns here, each with its pointer
  const things = useMemo(() => {
    const out = [];
    (Array.isArray(room.pieces) ? room.pieces : []).forEach((v, i) => out.push({ ptr: join(ptr, "pieces", i), type: "piece", value: v }));
    (Array.isArray(room.put) ? room.put : []).forEach((v, i) => out.push({ ptr: join(ptr, "put", i), type: "thing", value: v }));
    (Array.isArray(spawns) ? spawns : []).forEach((s, i) => spawnHere(s, room, ri) &&
      out.push({ ptr: `/scenes/${si}/spawns/${i}`, type: "spawn", value: s }));
    return out;
  }, [room, spawns]);
  const ways = useMemo(() => ((preview.answer && preview.answer.markers) || []).filter((m) => m.type === "way" &&
    Array.isArray(m.rooms) && m.rooms.includes(ri)), [preview.answer]);
  const problems = useMemo(() => {
    const cells = new Map(), ptrs = new Map();
    const worse = (map, k, level) => map.set(k, map.get(k) === "error" ? "error" : level);
    for (const d of roomProblems.concat(sceneProblems)) {
      if ((d.code || "").startsWith("meter.")) continue;
      const m = /^(\/scenes\/\d+\/(?:rooms\/\d+\/(?:pieces|put)|spawns|doors)\/\d+)/.exec(d.path || "");
      if (m) worse(ptrs, m[1], d.level);
      const cell = grid && under(d.path || "", ptr) && !m ? cellOfMessage(d.message) : null;
      if (cell && cell[0] < g.cols && cell[1] < g.rows) worse(cells, cell.join(), d.level);
    }
    return { cells, ptrs };
  }, [roomProblems, sceneProblems]);
  const roomLevel = roomProblems.filter((d) => !(d.code || "").startsWith("meter.") && (d.path === ptr ||
    (grid && under(d.path, join(ptr, "cells")) && !cellOfMessage(d.message))));

  // The actions, kept in a ref so the plan's calls and the keys always see the latest
  const A = S.current;
  A.room = room;
  A.brush = brush;
  A.tool = tool;
  A.placing = placing;
  A.grid = grid;
  A.select = (p) => {
    select(p);
    setMarked(null);
  };
  A.cells = (cells, label) => store.set(join(ptr, "cells"), cells, label);
  A.floorY = (cell) => (cell ? heightIn(gridOf(A.room).cells, A.room.legend || {}, cell[0], cell[1]) : null);
  A.move = (p, m) => {
    const v = store.get(p);
    if (!v || typeof v !== "object") return;
    let next = null;
    if (m.cell && Array.isArray(v.cell)) next = { ...v, cell: m.cell };
    else if (Array.isArray(v.pos)) {
      const a = A.floorY(m.from), b = A.floorY(m.cell);
      next = { ...v, pos: [v.pos[0] + m.dx, v.pos[1] + (a !== null && b !== null ? b - a : 0), v.pos[2] + m.dz] };
    } else if (Array.isArray(v.at)) next = { ...v, at: [v.at[0] + m.dx, v.at[1] + m.dz] };
    else if (m.cell) next = { ...v, cell: m.cell };
    if (next) store.set(p, next, "move " + (v.piece ? words(v.piece) : v.kind ? words(v.kind) : "a spawn"));
  };
  A.place = ({ cell, x, z, shift }) => {
    const pl = A.placing;
    if (!pl) return;
    const r = A.room;
    const where = A.grid ? { cell } : null;
    const floor = typeof r.floor === "number" ? r.floor : 0;
    let made;
    if (pl.type === "piece") {
      made = append(join(ptr, "pieces"), { piece: pl.kind, ...(where || { at: [snap(x), snap(z)] }) },
                    "add a " + words(pl.kind));
    } else if (pl.type === "spawn") {
      const s = { room: typeof r.name === "string" && r.name ? r.name : ri,
                  ...(where || { pos: [snap(x), floor, snap(z)] }), yaw: 180 };
      made = append(`/scenes/${si}/spawns`, s, "add a spawn");
    } else {
      const gg = A.grid ? gridOf(r) : null;
      const at = A.grid ? { cell, middle: cellMiddle(gg, cell[0], cell[1]) } : { pos: [snap(x), floor, snap(z)] };
      const n = newThing(pl.kind, store.project, si, at, gg ? gg.cell : 100);
      made = store.batch("add a " + words(pl.kind), () => {
        if (n.text) store.set("/text", { ...(store.get("/text") || {}), ...n.text });
        for (const f of n.flags) append("/flags", f);
        if (n.cards) store.set("/cards", { ...(store.get("/cards") || {}), ...n.cards });
        return append(join(ptr, "put"), n.thing);
      });
    }
    if (!shift) setPlacing(null);
    select(made);
  };
  A.deletable = (p) => !!p && (new RegExp(`^${ptr}/(pieces|put)/\\d+$`).test(p) ||
    (new RegExp(`^/scenes/${si}/spawns/\\d+$`).test(p) && spawnHere(store.get(p), A.room, ri)));
  A.del = () => {
    const p = currentSelection();
    if (!A.deletable(p)) return false;
    const v = store.get(p) || {};
    store.remove(p, "delete " + (v.piece ? words(v.piece) : v.kind ? words(v.kind) : "a spawn"));
    select(null);
    return true;
  };
  A.turn = (deg) => {
    const p = currentSelection();
    if (!A.deletable(p)) return false;
    const v = store.get(p);
    store.set(join(p, "yaw"), (((typeof v.yaw === "number" ? v.yaw : 0) + deg) % 360 + 360) % 360, "turn it");
    return true;
  };
  A.nudge = (dc, dr) => {
    const p = currentSelection();
    if (!A.deletable(p)) return false;
    const v = store.get(p);
    if (A.grid) {
      const gg = gridOf(A.room);
      let from = Array.isArray(v.cell) ? v.cell : null;
      if (!from && Array.isArray(v.pos)) from = [Math.floor((v.pos[0] - gg.at[0]) / gg.cell), Math.floor((v.pos[2] - gg.at[1]) / gg.cell)];
      if (!from && Array.isArray(v.at)) from = [Math.floor((v.at[0] - gg.at[0]) / gg.cell), Math.floor((v.at[1] - gg.at[1]) / gg.cell)];
      if (!from) return false;
      const to = [Math.max(0, Math.min(gg.cols - 1, from[0] + dc)), Math.max(0, Math.min(gg.rows - 1, from[1] + dr))];
      A.move(p, { cell: to, from, dx: (to[0] - from[0]) * gg.cell, dz: (to[1] - from[1]) * gg.cell });
    } else A.move(p, { cell: null, dx: dc * SNAP, dz: dr * SNAP });
    return true;
  };
  A.edge = (edge, delta) => {
    const sp = store.get(`/scenes/${si}/spawns`);
    const res = resized(A.room, sp, ri, edge, delta);
    if (res.error) {
      toast(res.error);
      return;
    }
    const what = edge === "e" || edge === "w" ? "column" : "row";
    store.batch(`${delta > 0 ? "add a" : "take away the"} ${what} on the ${{ n: "north", s: "south", e: "east",
      w: "west" }[edge]}`, () => {
      store.set(ptr, res.room);
      if (Array.isArray(sp)) store.set(`/scenes/${si}/spawns`, res.spawns);
    });
  };
  A.pick = (letter) => {
    setBrush(letter);
    setTool("paint");
  };

  // The plan, made once a mount
  useLayoutEffect(() => {
    const calls = {
      onSelect: (p) => S.current.select(p),
      onCells: (cells, label) => S.current.cells(cells, label),
      onMove: (hit, m) => S.current.move(hit.ptr, m),
      onBox: (box) => store.set(join(ptr, "box"), box, "size the room"),
      onPlace: (at) => S.current.place(at),
      onPick: (letter) => S.current.pick(letter),
      onHover: (info) => status.current(info && { ...info, legend: S.current.room.legend }),
    };
    const p = new Plan(canvas.current, calls);
    plan.current = p;
    const box = planBox.current;
    const ro = new ResizeObserver(() => p.resize(box.clientWidth, box.clientHeight, window.devicePixelRatio || 1));
    ro.observe(box);
    window.editor.roomView = {
      ptr, plan: p, get three() {
        return three.current;
      },
      get preview() {
        return S.current.preview;
      },
      clientOfCell: (c, r) => p.clientOfCell(c, r), clientOf: (x, z) => p.clientOf(x, z),
    };
    return () => {
      ro.disconnect();
      p.dispose();
      if (window.editor.roomView && window.editor.roomView.plan === p) window.editor.roomView = null;
    };
  }, []);
  S.current.preview = preview;

  useLayoutEffect(() => {  // (before the next event reaches the plan: an effect would wait for a frame)
    plan.current.setData({ kind: grid ? "grid" : "box", ptr, room, opened: store.opened, tool: grid ? tool : "select",
                           brush, placing, selected, things, ways, problems, marked });
  });

  // A problem's click: the thing it's about chosen and marked, the cell it names marked, the plan on it
  useEffect(() => {
    const f = route.focus;
    if (!f || !route.ptr || route.ptr !== ptr) return;
    const m = /^(\/scenes\/\d+\/(?:rooms\/\d+\/(?:pieces|put)|spawns)\/\d+)/.exec(f);
    const d = problemsUnder(f, true)[0] || null;
    const cell = d ? cellOfMessage(d.message) : null;
    const lm = new RegExp(`^${ptr}/legend/([^/]+)`).exec(f);
    if (lm && lm[1].length === 1) setBrush(lm[1]);
    if (m) {
      select(m[1]);
      setMarked({ ptr: m[1], cell: null });
      const it = things.find((t) => t.ptr === m[1]);
      const v = it && it.value;
      if (v && Array.isArray(v.cell) && g) plan.current.centreOn(...cellMiddle(g, v.cell[0], v.cell[1]));
      else if (v && Array.isArray(v.pos)) plan.current.centreOn(v.pos[0], v.pos[2]);
    } else if (cell && g) {
      setMarked({ ptr: null, cell });
      plan.current.centreOn(...cellMiddle(g, cell[0], cell[1]));
    }
  }, [route.seq]);

  // The keys a maker expects: the tools' letters, Delete, Escape, F to fit, Q and E to turn, the arrows to nudge
  useEffect(() => {
    const keys = (e) => {
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      const t = e.target;
      if (t && (/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName) || t.isContentEditable)) return;
      if (t && t.closest && t.closest(".menu-list")) return;
      const A = S.current;
      const k = e.key.length === 1 ? e.key.toLowerCase() : e.key;
      let done = true;
      if (k === "Escape") {
        if (plan.current.cancel()) { /* a gesture dropped */ } else if (A.placing) setPlacing(null);
        else if (currentSelection()) select(null);
        else done = false;
      } else if (k === "Delete" || k === "Backspace") done = A.del();
      else if (k === "f") plan.current.fit();
      else if (k === "q" || k === "e") done = A.turn(k === "q" ? -45 : 45);
      else if (k.startsWith("Arrow")) {
        done = A.nudge(k === "ArrowLeft" ? -1 : k === "ArrowRight" ? 1 : 0, k === "ArrowUp" ? -1 : k === "ArrowDown" ? 1 : 0);
      } else if (A.grid && TOOLS.some((x) => x.key === k)) setTool(TOOLS.find((x) => x.key === k).id);
      else if (A.grid && /^[1-9]$/.test(k)) {
        const letters = Object.keys(A.room.legend || {});
        if (letters[+k - 1]) {
          setBrush(letters[+k - 1]);
          if (A.tool === "select" || A.tool === "pick") setTool("paint");
        } else done = false;
      } else done = false;
      if (done) e.preventDefault();
    };
    window.addEventListener("keydown", keys);
    return () => window.removeEventListener("keydown", keys);
  }, []);

  const pick3d = (pk) => {
    if (!pk || (!pk.ptr && pk.type !== "cell")) {
      select(null);
      return;
    }
    if (pk.type === "cell") {
      if (pk.room === ri) {
        if (pk.cell) setMarked({ ptr: null, cell: pk.cell });
        select(null);
      } else if (pk.room !== null && pk.room !== undefined) navigate(`/scenes/${si}/rooms/${pk.room}`);
      return;
    }
    const lm = /\/legend\/([^/]+)$/.exec(pk.ptr);
    if (pk.type === "exit" && lm) {
      if (pk.room === ri) {
        setBrush(lm[1]);
        if (pk.cell) setMarked({ ptr: null, cell: pk.cell });
      }
      return;
    }
    select(pk.ptr);
    setMarked(null);
  };

  const deletable = A.deletable(selected);
  const brushSays = brush === SOLID ? "solid wall" : legend[brush] !== undefined ? brushWords(legend[brush]) : "";
  const hint = placing ? `Click ${grid ? "a cell" : "the floor"} to put ${placing.type === "spawn" ? "a spawn" :
    "the " + (placing.type === "piece" ? PIECE_WORDS[placing.kind] : THING_WORDS[placing.kind] || words(placing.kind))
      .toLowerCase().replace(/ \(.*$/, "")} there (Shift: more than one; Esc to stop)` :
    !grid ? "Drag an edge to size the room, a thing to move it" :
    tool === "select" ? "Click a thing to choose it, drag it to another cell; drag the floor to pan" :
    tool === "paint" ? `Drag to paint with ${brush === SOLID ? "solid wall" : brush}; right-drag pans, the wheel zooms` :
    tool === "rect" ? `Drag a rectangle to paint with ${brush === SOLID ? "solid wall" : brush}` :
    tool === "fill" ? `Click a cell: its patch of one letter becomes ${brush === SOLID ? "solid wall" : brush}` :
    "Click a cell to paint with its letter";
  const items = useProject((p) => p && p.items);
  const placeMenu = (type) => (type === "piece" ? PIECE_KINDS.map((k) => ({ id: "piece-" + k, label: PIECE_WORDS[k],
    hint: PIECE_NOTES[k], onClick: () => setPlacing({ type, kind: k }) })) : thingKinds().map((k) => ({
    id: "thing-" + k, label: THING_WORDS[k] || words(k), disabled: k === "item" && !(Array.isArray(items) && items.length),
    hint: k === "item" && !(Array.isArray(items) && items.length) ? "Make an item first" : null,
    onClick: () => setPlacing({ type: "thing", kind: k }) })));
  const letters = Object.keys(legend);
  const shown3d = layout !== "plan";

  return html`<div class=${"rv" + (side ? "" : " no-side")} data-room-view=${grid ? "grid" : "box"}>
    <div class="rv-bar" role="toolbar" aria-label="the room's tools">
      ${grid ? html`<div class="rv-tools" role="radiogroup" aria-label="tools">${TOOLS.map((t) => html`<button
        type="button" key=${t.id} role="radio" class=${"rv-tool" + (tool === t.id && !placing ? " on" : "")}
        aria-checked=${tool === t.id && !placing} data-tool=${t.id} title=${t.tip} onClick=${() => setTool(t.id)}>
        <${RIcon} name=${t.id} /><span class="rv-label">${t.label}</span></button>`)}</div>
      <${Menu} id="rv-brush-menu" label=${html`<kbd class="rv-key">${brush}</kbd> <span class="rv-brush-words">${
        brushSays}</span>`} title=${"The brush the tools paint with (1 to 9): " + brushSays}
        items=${[...letters.map((ch) => ({ id: "brush-" + ch, label: `${ch}: ${brushWords(legend[ch])}`,
                                            onClick: () => setBrush(ch) })),
                 { id: "brush-.", label: ".: solid wall", onClick: () => setBrush(SOLID) }]} />
      <span class="rv-sep" />` : null}
      ${grid ? html`<${Menu} id="rv-add-piece" icon="plus" label="Piece" title="Add a ready piece: then click a cell"
        items=${placeMenu("piece")} />` : null}
      <${Menu} id="rv-add-thing" icon="plus" label="Thing" title="Put a thing in the room: then click where"
        items=${placeMenu("thing")} />
      <${Button} id="rv-add-spawn" class=${placing && placing.type === "spawn" ? "on" : ""}
        title="Add a spawn, where Link comes in: then click where" onClick=${() => setPlacing({ type: "spawn" })}>
        <${RIcon} name="spawn" /><span class="rv-label">Spawn</span><//>
      <${Button} id="rv-delete" icon="trash" disabled=${!deletable} title="Delete what's chosen (Delete)"
        onClick=${() => A.del()} />
      ${placing ? html`<span class="rv-placing">Placing: ${placing.type === "spawn" ? "a spawn" :
        (placing.type === "piece" ? PIECE_WORDS[placing.kind] : (THING_WORDS[placing.kind] || words(placing.kind))
          .replace(/ \(.*$/, "")).toLowerCase()}
        <button type="button" class="linkish" onClick=${() => setPlacing(null)}>stop</button></span>` : null}
      <span class="rv-grow" />
      <div class="rv-seg rv-layout" role="radiogroup" aria-label="what the view shows">
        ${[["plan", "Plan", "The plan alone"], ["both", "Both", "The plan and the 3D view"],
           ["3d", "3D", "The 3D view alone"]].map(([id, label, tip]) => html`<button type="button" key=${id}
          role="radio" aria-checked=${layout === id} class=${layout === id ? "on" : ""} data-layout=${id} title=${tip}
          onClick=${() => setLayout(id)}>${label}</button>`)}</div>
      ${shown3d ? html`<div class="rv-seg" role="radiogroup" aria-label="what the 3D view shows">
        ${[["room", "Room", "This room alone in 3D"], ["scene", "Scene", "The whole scene in 3D"]].map(([id, label, tip]) =>
          html`<button type="button" key=${id} role="radio" aria-checked=${scope === id} class=${scope === id ? "on" : ""}
          data-scope=${id} title=${tip} onClick=${() => setScope(id)}>${label}</button>`)}</div>` : null}
      <${Button} icon="panel" title=${side ? "Hide the side panel" : "Show the side panel"} aria-pressed=${side}
        onClick=${() => setSide(!side)} />
    </div>
    <div class="rv-main">
      <div class="rv-stage" data-layout=${layout}>
        <div class="rv-plan" ref=${planBox} data-ptr=${grid ? join(ptr, "cells") : join(ptr, "box")}>
          <canvas ref=${canvas} class="rv-canvas" tabindex="0" aria-label="the room's plan, from above" />
          ${roomLevel.length ? html`<ul class="rv-problems" data-ptr=${ptr}>${roomLevel.slice(0, 3).map((d, i) => html`
            <li key=${i} class=${d.level}><button type="button" onClick=${() => goTo(d.path)}>${d.message}</button></li>`)}
            </ul>` : null}
          <div class="rv-mapctl" role="group" aria-label="the plan's zoom">
            <button type="button" title="Zoom in (the wheel)" aria-label="zoom in" onClick=${() => plan.current.zoomBy(1.25)}>
              <${Icon} name="plus" size=${14} /></button>
            <button type="button" title="Zoom out (the wheel)" aria-label="zoom out"
              onClick=${() => plan.current.zoomBy(0.8)}><${RIcon} name="minus" size=${14} /></button>
            <button type="button" id="rv-fit" title="Fit the room in the plan (F)" aria-label="fit the room"
              onClick=${() => plan.current.fit()}><${RIcon} name="fit" size=${14} /></button></div>
          <${Status} bind=${status} hint=${hint} />
          ${roomOverlays().map((o) => html`<${o.component} key=${o.id} ptr=${ptr} si=${si} ri=${ri} room=${room}
            planRef=${plan} selected=${selected} select=${select} mode=${editorMode} />`)}
        </div>
        ${shown3d ? html`<div class="rv-3d">
          <${Room3D} preview=${preview.answer} room=${scope === "room" ? ri : null} selected=${selected}
            onPick=${pick3d} onReady=${(h) => (three.current = h)} />
          <div class=${"rv-3d-state" + (preview.error ? " stuck" : !preview.answer || preview.busy ? " busy" : "")}>${
            preview.error ? (preview.answer ?
            "Not up to date: " : "Not drawn: ") + preview.error :
            !preview.answer ? "Making the 3D view..." : preview.busy ? "Updating..." : ""}</div>
        </div>` : null}
      </div>
      ${side ? html`<aside class="rv-side" aria-label="the room's panel">
        <div class="rv-side-head"><span>${mode === "form" ? "All its fields" : grid ? "Room on a grid" : "Box room"}</span>
          <button type="button" class="linkish" data-side-mode=${mode === "form" ? "panels" : "form"}
            onClick=${() => setMode(mode === "form" ? "panels" : "form")}>${mode === "form" ? "Back to the panels" :
            "All its fields"}</button></div>
        ${mode === "form" ? html`<div class="rv-side-form"><${SchemaForm} ptr=${ptr} /></div>` : html`
          ${grid ? html`<${Fold} title="Brushes" id="brushes" ptrs=${[join(ptr, "legend")]}>
            <${BrushList} ptr=${ptr} room=${room} brush=${brush} onBrush=${(b) => {
              setBrush(b);
              if (tool === "select" || tool === "pick") setTool("paint");
            }} /><//>` : null}
          <${Fold} title="The room" id="room" ptrs=${grid ? [join(ptr, "name"), join(ptr, "cell"), join(ptr, "floor"),
            join(ptr, "height"), join(ptr, "kind"), join(ptr, "ceiling")] : [join(ptr, "box")]}>
            ${grid ? html`<${GridRoomFields} ptr=${ptr} room=${room} onEdge=${(e, d) => A.edge(e, d)} />` :
              html`<${BoxRoomFields} ptr=${ptr} room=${room} />`}<//>
          ${grid ? html`<${Fold} title="Its look" id="look" ptrs=${[join(ptr, "look")]}>
            <${Looks} ptr=${ptr} room=${room} /><//>` : null}
          ${grid ? (Array.isArray(room.pieces) && room.pieces.length ? html`<${Field}
            sref=${schemaAt(join(ptr, "pieces"), store.project)} ptr=${join(ptr, "pieces")} label="Pieces" />` :
            html`<p class="rv-help rv-empty">No pieces yet: add one with the toolbar's Piece.</p>`) : null}
          ${Array.isArray(room.put) && room.put.length ? html`<${Field} sref=${schemaAt(join(ptr, "put"), store.project)}
            ptr=${join(ptr, "put")} label="Things in this room" />` :
            html`<p class="rv-help rv-empty">Nothing's in this room yet: add a thing with the toolbar's Thing.</p>`}
          <${Fold} title="Spawns here" id="spawns" ptrs=${[`/scenes/${si}/spawns`]}>
            <${Spawns} si=${si} ri=${ri} room=${room} selected=${selected} onSelect=${(p) => select(p)} /><//>
          ${Array.isArray(room.exits) ? html`<${Field} sref=${schemaAt(join(ptr, "exits"), store.project)}
            ptr=${join(ptr, "exits")} label="Exit pads" />` : null}`}
      </aside>` : null}
    </div>
  </div>`;
}
