// The guided tour (EASY.md, "The rules": a guided start; README.md, "Simple mode: the frame"): "Make your first
// dungeon", seven short steps from a blank dungeon to a built game file. Each step is a card with a picture and one
// short sentence, beside a spotlight on what to use: the rest of the page dimmed, and still working. A step waits for
// the maker to do it, seen in the project (Build's, in the build made), never by counting clicks; then it says what
// happened, with sfx("done"), and goes on. Within a step the spotlight follows the maker (Ground, then Raise, then the
// floor), and a step on another screen (the map) takes the maker there or says how. Back and Skip move between steps;
// Escape or × stops the tour, and Help or the menu goes on with it where it stopped (kept in this browser). Help's Show
// me puts the same spotlight on the one thing a how-to names.
//
//   startTour()       a new blank dungeon ("My first dungeon") and the tour's first step (the project put away comes
//                     back from its toast's Undo, as New's)
//   resumeTour()      the tour again where it stopped (a fresh start if it was never stopped part way)
//   tourKept()        {step, status: "new" | "stopped" | "finished"}: what Help and the menu offer
//   showMe(id)        Help's spotlight on what a how-to names (SHOW below)
//   TourLayer         the spotlight and the card, drawn by the frame (app.js) over everything
//
// It points at the other parts' elements by the selectors they have: the palette's categories ([data-category], the
// open one .rc-cat.on) and tiles ([data-part], the held one aria-pressed), the room view's palette, plan and 3D peek
// (.rc-palette, .rc-plan, .rc-peek) and its window.editor.roomView (where the room and a part are on the screen), a
// part's bubble ([data-bubble], its [data-item] and [data-act]), the simple map's doors ([data-door]) and the chosen
// door's lock ([data-chosen="door"] [data-pick]); and the frame's own (#es-add-room, #ez-map, #ez-build-btn, the
// strip's .es-tile[data-room]).
import { isFoe } from "../boss/fighters.js";
import { html, useEffect, useLayoutEffect, useReducer, useRef, useState } from "../lib/html.js";
import { currentRoute, navigate, useRouteState } from "../nav.js";
import { store, useProject } from "../store.js";
import { files, markClean, newProject, snapshot } from "../app/files.js";
import { blankProject } from "../app/outline.js";
import { rom, useRom } from "../app/rom.js";
import { gridOf, heightIn } from "../rooms/model.js";
import { Art } from "../ui/art.js";
import { sfx } from "../ui/sfx.js";
import { dismissToast, toast } from "../ui/index.js";
import { easy, roomOf, sceneOf, useEasy } from "./state.js";
import { roomName } from "./words.js";
import { replacedToast } from "./welcome.js";

const obj = (v) => (v && typeof v === "object" && !Array.isArray(v) ? v : {});
const arr = (v) => (Array.isArray(v) ? v : []);
const q = (sel) => document.querySelector(sel);

// ------------------------------------------------------------------------------------------------- the tour's state

const KEY = "maker.tour";
const subs = new Set();
export const tour = {
  on: false,      // the tour showing
  step: 0,        // its step (STEPS)
  phase: "do",    // "do" (waiting on the maker), "did" (done: said, going on), "already" (done before it showed),
                  // "end" (the last card)
  base: { builds: 0 },  // what the step began with (Build's: the builds made before)
  showMe: null,   // Help's Show me: a SHOW id while its spotlight shows
};
let advance = 0;
let stoppedToast = 0;  // the "tour stopped" toast, taken down when the tour goes on

function emit() {
  for (const f of [...subs]) f(tour);
}

export function useTour() {
  const [, force] = useReducer((n) => n + 1, 0);
  useLayoutEffect(() => {
    subs.add(force);
    return () => subs.delete(force);
  }, []);
  return tour;
}

// What's kept between visits: the step it stopped at, and whether it was finished
export function tourKept() {
  try {
    const v = JSON.parse(localStorage.getItem(KEY) || "null");
    if (v && typeof v.step === "number" && v.step >= 0 && v.step < STEPS.length &&
        (v.status === "stopped" || v.status === "finished")) return v;
  } catch (e) {
    // (nothing kept)
  }
  return { step: 0, status: "new" };
}

function keep(status) {
  try {
    localStorage.setItem(KEY, JSON.stringify({ step: tour.step, status }));
  } catch (e) {
    // (kept for this visit only)
  }
}

// ------------------------------------------------------------------------------------------------- what's on screen

// The dungeon the maker is looking at, the room shown (where the room view is up), and the map
function context() {
  const p = store.project;
  const ptr = currentRoute().ptr;
  const si = sceneOf(ptr);
  const scene = obj(arr(p && p.scenes)[si]);
  const rooms = arr(scene.rooms);
  const r = roomOf(ptr);
  const here = r && r.si === si && rooms[r.ri] && q(".rc-plan") ? r : null;
  return { p, ptr, si, scene, rooms, here, onMap: ptr === `/scenes/${si}`, base: tour.base };
}

const openCategory = () => {
  const b = q(".rc-cat.on");
  return b ? b.dataset.category : null;
};
const held = () => {
  const b = q('.rc-tile[aria-pressed="true"]');
  return b ? b.dataset.part : null;
};

// Where the room is drawn on the plan, and where a part of it is: client rects ({x, y, w, h}). (The room view's
// clientOfCell and clientOf answer [x, y] on the page.)
const pt = (v) => (Array.isArray(v) ? { x: v[0], y: v[1] } : v || { x: 0, y: 0 });
function roomRect(c) {
  const rv0 = window.editor && window.editor.roomView;
  const rv = rv0 && { clientOfCell: (a, b) => pt(rv0.clientOfCell(a, b)), clientOf: (a, b) => pt(rv0.clientOf(a, b)) };
  const room = c.here && c.rooms[c.here.ri];
  const box = q(".rc-plan");
  if (!rv || !room || !box) return null;
  const b = box.getBoundingClientRect();
  let x0, y0, x1, y1;
  if (Array.isArray(room.cells)) {
    const g = gridOf(room);
    if (!g.cols || !g.rows) return null;
    const a = rv.clientOfCell(0, 0), z = rv.clientOfCell(g.cols - 1, g.rows - 1);
    const next = g.cols > 1 ? rv.clientOfCell(1, 0) : g.rows > 1 ? rv.clientOfCell(0, 1) : null;
    const half = next ? Math.abs((next.x - a.x) + (next.y - a.y)) / 2 : 20;
    [x0, y0, x1, y1] = [a.x - half, a.y - half, z.x + half, z.y + half];
  } else if (Array.isArray(room.box)) {
    const [bx0, bz0, bx1, bz1] = room.box;
    const a = rv.clientOf(Math.min(bx0, bx1), Math.min(bz0, bz1)), z = rv.clientOf(Math.max(bx0, bx1), Math.max(bz0, bz1));
    [x0, y0, x1, y1] = [a.x, a.y, z.x, z.y];
  } else return null;
  x0 = Math.max(x0, b.left);
  y0 = Math.max(y0, b.top);
  x1 = Math.min(x1, b.right);
  y1 = Math.min(y1, b.bottom);
  return x1 > x0 && y1 > y0 ? { x: x0, y: y0, w: x1 - x0, h: y1 - y0 } : null;
}

function partRect(c, ptr) {
  const rv = window.editor && window.editor.roomView;
  const t = store.get(ptr);
  if (!rv || !t || typeof t !== "object") return null;
  let at = null;
  if (Array.isArray(t.cell)) at = pt(rv.clientOfCell(t.cell[0], t.cell[1]));
  else if (Array.isArray(t.pos)) at = pt(rv.clientOf(t.pos[0], t.pos[2]));
  else if (Array.isArray(t.at)) at = pt(rv.clientOf(t.at[0], t.at[1]));
  return at ? { x: at.x - 30, y: at.y - 30, w: 60, h: 60 } : null;
}

// A spot: {sel (its first element, or every one with all), room (the room on the plan), part (a part's pointer)},
// with a label shown on its ring and last (Show me: a click there ends it)
function rectsOf(spots, c) {
  const out = [];
  const W = window.innerWidth, H = window.innerHeight;
  for (const s of spots) {
    let rs = [];
    if (s.room) rs = [roomRect(c)];
    else if (s.part) rs = [partRect(c, s.part)];
    else if (s.sel) {
      const els = s.all ? [...document.querySelectorAll(s.sel)] : [q(s.sel)];
      rs = els.filter(Boolean).map((el) => {
        const r = el.getBoundingClientRect();
        // (of tiles longer than the palette, the part of them that shows)
        const box = el.closest(".rc-parts"), b = box && box.getBoundingClientRect();
        const y0 = b ? Math.max(r.top, b.top) : r.top, y1 = b ? Math.min(r.bottom, b.bottom) : r.bottom;
        if (y1 > y0) return { x: r.left, y: y0, w: r.width, h: y1 - y0 };
        return r.width || r.height ? { x: r.left, y: r.top, w: r.width, h: r.height } : null;
      });
    }
    for (const r of rs) {
      if (!r) continue;
      const pad = s.pad !== undefined ? s.pad : 6;
      const x = Math.max(2, Math.round(r.x - pad)), y = Math.max(2, Math.round(r.y - pad));
      const x1 = Math.min(W - 2, Math.round(r.x + r.w + pad)), y1 = Math.min(H - 2, Math.round(r.y + r.h + pad));
      if (x1 > x && y1 > y) out.push({ x, y, w: x1 - x, h: y1 - y, label: s.label || null, last: !!s.last });
    }
  }
  return out;
}

// ------------------------------------------------------------------------------------------------- the steps

// The rooms of the dungeon with floors at two heights or more
function hasSteps(room) {
  if (!room || !Array.isArray(room.cells)) return false;
  const g = gridOf(room);
  const seen = new Set();
  for (let r = 0; r < g.rows; r++) {
    for (let col = 0; col < g.cols; col++) {
      const h = heightIn(g.cells, room.legend || {}, col, r);
      if (typeof h === "number") seen.add(Math.round(h));
      if (seen.size > 1) return true;
    }
  }
  return false;
}
const keyChests = (c) => c.rooms.flatMap((r, ri) => arr(r && r.put).map((t, k) => ({ t, ri, k })))
  .filter(({ t }) => t && t.kind === "chest" && t.item === "GI_KEY_SMALL");
const keyDoors = (c) => arr(c.scene.doors).filter((d) => d && d.kind !== "boss" && d.lock &&
  typeof d.lock === "object" && "key" in d.lock);

// Not in a room of the dungeon: the way back to one
function needRoom(c) {
  if (c.here) return null;
  if (!c.rooms.length) return { words: "Your dungeon needs a room first: press + Room", spots: [{ sel: "#es-add-room" }] };
  const last = easy.lastRoom && roomOf(easy.lastRoom);
  const ri = last && last.si === c.si && c.rooms[last.ri] ? last.ri : 0;
  const ptr = `/scenes/${c.si}/rooms/${ri}`;
  return { words: `Go to ${roomName(c.rooms[ri], ri)}: click it in the strip`,
           spots: [{ sel: `.es-tile[data-room="${ptr}"]` }], go: { label: "Take me there", fn: () => {
             sfx("open");
             navigate(ptr);
           } } };
}

const needTwoRooms = (c) => (c.rooms.length < 2 ? { words: "First, a second room: press + Room",
                                                    spots: [{ sel: "#es-add-room" }] } : null);

export const STEPS = [
  {
    id: "look", title: "Your room", art: "tour:room",
    say: "This is your first room, from above. You build it with the parts on the left; the 3D view shows it as " +
      "the game will.",
    now: (c) => needRoom(c) || { spots: [{ sel: ".rc-palette", label: "Parts" }, { room: true, label: "Your room" },
                                         { sel: ".rc-peek", label: "In 3D" }] },
  },
  {
    id: "raise", title: "Raise the floor", art: "help:raise",
    say: "Choose Ground, then Raise, and drag across the floor: it goes up a step.",
    now: (c) => {
      const away = needRoom(c);
      if (away) return away;
      if (openCategory() !== "ground") return { words: "Choose Ground", spots: [{ sel: '[data-category="ground"]' }] };
      if (held() !== "raise") return { words: "Choose Raise", spots: [{ sel: '[data-part="raise"]' }] };
      return { words: "Now drag across the floor", spots: [{ room: true }] };
    },
    done: (c) => c.rooms.some(hasSteps),
    did: () => "Up it goes: that floor is a step higher. Lower takes it back down.",
  },
  {
    id: "chest", title: "A chest with a key", art: "tour:chest",
    say: "Choose Things, then Chest, and click the floor. Then choose the small key in its bubble.",
    now: (c) => {
      const away = needRoom(c);
      if (away) return away;
      const ptr = `/scenes/${c.si}/rooms/${c.here.ri}`;
      const k = arr(c.rooms[c.here.ri].put).findIndex((t) => t && t.kind === "chest");
      if (k < 0) {
        if (openCategory() !== "things") return { words: "Choose Things", spots: [{ sel: '[data-category="things"]' }] };
        if (held() !== "chest") return { words: "Choose Chest", spots: [{ sel: '[data-part="chest"]' }] };
        return { words: "Click the floor where it goes", spots: [{ room: true }] };
      }
      const key = '[data-bubble="chest"] [data-item="GI_KEY_SMALL"]';
      if (q(key)) return { words: "In its bubble, choose the small key", spots: [{ sel: key }] };
      if (q('[data-bubble="chest"]')) {
        return { words: "In its bubble, choose the small key", spots: [{ sel: '[data-bubble="chest"]' }] };
      }
      return { words: "Click your chest: its bubble opens", spots: [{ part: `${ptr}/put/${k}` }] };
    },
    done: (c) => keyChests(c).length > 0,
    did: () => "Your chest holds a small key. Next, a door for it to open.",
  },
  {
    id: "room", title: "A second room", art: "help:room",
    say: "Press + Room: a new room appears beside this one, with a door between them.",
    now: () => ({ words: "Press + Room, at the bottom right", spots: [{ sel: "#es-add-room" }] }),
    done: (c) => c.rooms.length >= 2,
    did: () => "Two rooms now, and a door joins them.",
  },
  {
    id: "lock", title: "Lock the door", art: "tour:lock",
    say: "On the map, click the door between your rooms and choose Small key.",
    now: (c) => {
      const first = needTwoRooms(c);
      if (first) return first;
      if (!c.onMap) {
        return { words: "Press Map, at the top", spots: [{ sel: "#ez-map" }], go: { label: "Take me there", fn: () => {
          sfx("open");
          navigate(`/scenes/${c.si}`);
        } } };
      }
      const pick = '[data-chosen="door"] [data-pick="key"]';
      if (q(pick)) return { words: "Choose Small key: it opens the door", spots: [{ sel: pick }] };
      return { words: "Click the door between your rooms", spots: [{ sel: "[data-door]", all: true }] };
    },
    done: (c) => keyDoors(c).length > 0,
    did: (c) => (keyChests(c).length ? "Locked! The small key in your chest opens it." :
      "Locked! A small key opens it: put one in a chest."),
  },
  {
    id: "enemy", title: "An enemy", art: "tour:enemy",
    say: "In your new room, choose Enemies, pick one and click the floor.",
    now: (c) => {
      const first = needTwoRooms(c);
      if (first) return first;
      if (!c.here || c.here.ri === 0) {
        const ri = c.rooms.length - 1;
        const ptr = `/scenes/${c.si}/rooms/${ri}`;
        return { words: `Go to ${roomName(c.rooms[ri], ri)}: click it in the strip`,
                 spots: [{ sel: `.es-tile[data-room="${ptr}"]` }], go: { label: "Take me there", fn: () => {
                   sfx("open");
                   navigate(ptr);
                 } } };
      }
      if (openCategory() !== "enemies") return { words: "Choose Enemies", spots: [{ sel: '[data-category="enemies"]' }] };
      if (!String(held() || "").startsWith("enemy:")) return { words: "Choose an enemy", spots: [{ sel: ".rc-tiles" }] };
      return { words: "Click the floor where it waits", spots: [{ room: true }] };
    },
    done: (c) => c.rooms.some((r, i) => i > 0 && arr(r && r.put).some(isFoe)),
    did: () => "An enemy guards your new room.",
  },
  {
    id: "build", title: "Build your game", art: "help:build",
    say: "Press Build: MadMoonMaker puts your dungeon into the game, to play and to share.",
    now: () => {
      if (easy.dialog === "build" || easy.dialog === "rom") {
        return { words: rom.state === "ok" ? "Making your game..." :
          "Build needs your copy of the game once: choose it here", spots: [], docked: true };
      }
      return { words: "Press Build, at the top right", spots: [{ sel: "#ez-build-btn" }] };
    },
    done: (c) => rom.builds.length > (c.base.builds || 0) && !!rom.last && !!rom.last.ok,
    did: () => "Your game is ready.",
  },
];

// Help's Show me: the one thing a how-to names (its id, help.js's)
export const SHOW = {
  put: (c) => needRoom(c) || { words: "Choose a kind of part, then a part, then click the room",
                               spots: [{ sel: ".rc-palette", last: true }] },
  raise: (c) => needRoom(c) || (openCategory() !== "ground" ? { words: "Choose Ground first",
    spots: [{ sel: '[data-category="ground"]' }] } : { words: "Then Raise, and click or drag on the floor",
    spots: [{ sel: '[data-part="raise"]', last: true }] }),
  connect: (c) => {
    const btn = '[data-bubble] [data-act="connect"]';
    if (q(btn)) return { words: "Press Connect, then click what it opens", spots: [{ sel: btn, last: true }] };
    const away = needRoom(c);
    if (away) return away;
    if (openCategory() !== "puzzles") return { words: "The switch is in Puzzles", spots: [{ sel: '[data-category="puzzles"]' }] };
    return { words: "Put a Switch, click it, and press Connect in its bubble",
             spots: [{ sel: '[data-part="switch"]', last: true }] };
  },
  room: () => ({ words: "Press + Room: a new room beside this one, with a door", spots: [{ sel: "#es-add-room", last: true }] }),
  lock: (c) => (!q("[data-door]") && (c.onMap || c.rooms.length < 2) ?
    { words: "Each new room comes with a door: press + Room", spots: [{ sel: "#es-add-room", last: true }] } :
    c.onMap ? { words: "Click a door, then choose Small key", spots: [{ sel: "[data-door]", all: true, last: true }] } :
    { words: "Press Map: the doors are there", spots: [{ sel: "#ez-map", last: true }] }),
  build: () => ({ words: "Press Build to make your game", spots: [{ sel: "#ez-build-btn", last: true }] }),
};

// ------------------------------------------------------------------------------------------------- moving through it

function goStep(n) {
  clearTimeout(advance);
  tour.step = Math.max(0, Math.min(STEPS.length - 1, n));
  tour.base = { builds: rom.builds.length };
  const st = STEPS[tour.step];
  let did = false;
  try {
    did = !!st.done && st.done(context());
  } catch (e) {
    did = false;
  }
  tour.phase = did ? "already" : "do";
  keep("stopped");
  emit();
}

function next() {
  clearTimeout(advance);
  if (tour.step >= STEPS.length - 1) {
    tour.phase = "end";
    keep("finished");
    emit();
    return;
  }
  goStep(tour.step + 1);
}

// A blank dungeon for the tour, put in as New puts one (the project before it offered back by Undo)
export function tourProject() {
  const p = blankProject();
  p.name = "My first dungeon";
  p.text = { ...obj(p.text), [p.scenes[0].title]: "My First Dungeon" };
  return p;
}

export async function startTour() {
  tour.showMe = null;
  const snap = snapshot();
  const worth = files.dirty || !!snap.name;
  await newProject(null, { ask: false });
  store.load(tourProject(), { name: "" });
  markClean();
  navigate("", { replace: true });
  sfx("open");
  tour.on = true;
  dismissToast(stoppedToast);
  goStep(0);
  // (as New's: the toast's button brings back the project put away, and the tour, made for a blank dungeon, stops)
  if (worth) {
    replacedToast(snap, "Started the tour with a blank dungeon", () => {
      stopTour({ say: false });
      try {
        localStorage.removeItem(KEY);  // (not taken after all: offered afresh)
      } catch (e) {
        // (nothing kept)
      }
    });
  }
}

export function resumeTour() {
  const k = tourKept();
  if (k.status !== "stopped") return startTour();
  tour.showMe = null;
  tour.on = true;
  dismissToast(stoppedToast);
  sfx("open");
  goStep(k.step);
  return null;
}

export function stopTour({ say = true } = {}) {
  clearTimeout(advance);
  if (!tour.on) return;
  tour.on = false;
  if (tour.phase === "end") {
    keep("finished");
    emit();
    return;
  }
  keep("stopped");
  emit();
  if (say) {
    stoppedToast = toast(`The tour stopped at step ${tour.step + 1} of ${STEPS.length}. Help picks it up again.`,
                         { ms: 7000, action: { label: "Go on", fn: () => resumeTour() } });
  }
}

export function showMe(id) {
  if (!SHOW[id]) return;
  tour.showMe = id;
  sfx("open");
  emit();
}

function endShowMe() {
  if (!tour.showMe) return;
  tour.showMe = null;
  emit();
}

// ------------------------------------------------------------------------------------------------- the layer

// What the card keeps clear of besides the spots: an open bubble, the map's chosen door or room, Help, the bar of what's
// held (or an empty room's invitation in its place), a menu
const AVOID = ["[data-bubble]", "[data-chosen]", ".ez-help", ".rc-hand", ".rc-invite", ".ez-pop"];
function avoided() {
  const out = [];
  for (const sel of AVOID) {
    for (const el of document.querySelectorAll(sel)) {
      const r = el.getBoundingClientRect();
      if (r.width && r.height) out.push({ x: r.left, y: r.top, w: r.width, h: r.height });
    }
  }
  return out;
}

// Where the card goes: beside the first spot (right, left, below, above, or along a side of it), else beside what it
// keeps clear of, level with the spot, else a corner of the window; the first place clear of every spot and of what it
// avoids, or the one that covers least. With no spot, where it was (or low on the left); docked (a dialog is up), at
// the bottom left
function placeCard(el, rects, avoid, docked, was) {
  const W = window.innerWidth, H = window.innerHeight, cw = el.offsetWidth, ch = el.offsetHeight, m = 12, gap = 18;
  const clamp = (p) => ({ x: Math.max(m, Math.min(W - cw - m, p.x)), y: Math.max(m, Math.min(H - ch - m, p.y)) });
  const meets = (p, r) => p.x < r.x + r.w && p.x + cw > r.x && p.y < r.y + r.h && p.y + ch > r.y;
  if (docked) return clamp({ x: m + 4, y: H - ch - m - 4 });
  if (!rects.length) return was ? clamp(was) : clamp({ x: 300, y: H - ch - 150 });
  const T = rects[0];
  const ty = T.y + T.h / 2 - ch / 2, tx = T.x + T.w / 2 - cw / 2;
  const top = (q(".easy-top") || { getBoundingClientRect: () => ({ bottom: 60 }) }).getBoundingClientRect().bottom;
  const strip = (q(".easy-strip") || { getBoundingClientRect: () => ({ top: H }) }).getBoundingClientRect().top;
  const tries = [
    { x: T.x + T.w + gap, y: ty }, { x: T.x - gap - cw, y: ty }, { x: tx, y: T.y + T.h + gap }, { x: tx, y: T.y - gap - ch },
    { x: T.x + T.w + gap, y: T.y }, { x: T.x - gap - cw, y: T.y }, { x: T.x + T.w + gap, y: T.y + T.h - ch },
    { x: T.x - gap - cw, y: T.y + T.h - ch }, { x: T.x, y: T.y + T.h + gap }, { x: T.x + T.w - cw, y: T.y + T.h + gap },
    { x: T.x, y: T.y - gap - ch }, { x: T.x + T.w - cw, y: T.y - gap - ch },
    ...avoid.flatMap((A) => [{ x: A.x - gap - cw, y: ty }, { x: A.x + A.w + gap, y: ty }, { x: tx, y: A.y + A.h + gap },
                             { x: tx, y: A.y - gap - ch }]),
    { x: W - cw - m, y: top + m }, { x: W - cw - m, y: strip - ch - m }, { x: m, y: strip - ch - m }, { x: m, y: top + m },
  ].map(clamp);
  const blocks = [...rects, ...avoid];
  let best = null, bestHit = Infinity;
  for (const p of tries) {
    const hit = blocks.reduce((n, r) => n + (meets(p, r) ? Math.min(r.w * r.h, cw * ch) : 0), 0);
    if (!hit) return p;
    if (hit < bestHit) {
      best = p;
      bestHit = hit;
    }
  }
  return best;
}

function Dots({ at }) {
  return html`<span class="et-dots" aria-label=${`step ${at + 1} of ${STEPS.length}`}>${STEPS.map((s, i) => html`<span
    key=${s.id} class=${i < at ? "done" : i === at ? "on" : ""} />`)}</span>`;
}

export function TourLayer() {
  const t = useTour();
  const e = useEasy();
  useProject();
  useRouteState();
  useRom();
  const [view, setView] = useState({ now: null, rects: [] });
  const card = useRef(null);
  const pos = useRef(null);
  const step = t.on ? STEPS[t.step] : null;
  const active = t.showMe ? "show:" + t.showMe : t.on ? `step:${t.step}:${t.phase}` : null;

  // The spotlight follows what's on screen: every frame, the step's (or Show me's) spots read again
  useEffect(() => {
    if (!active) return undefined;
    let raf = 0;
    let last = "";
    const tick = () => {
      raf = requestAnimationFrame(tick);
      const c = context();
      let now = { spots: [] };
      try {
        if (tour.showMe) now = SHOW[tour.showMe](c) || now;
        else if (tour.on && tour.phase === "do") now = STEPS[tour.step].now(c) || now;
      } catch (err) {
        now = { spots: [] };
      }
      const rects = easy.dialog ? [] : rectsOf(now.spots || [], c);
      const sig = JSON.stringify([now.words || "", now.go ? now.go.label : "", now.docked || !!easy.dialog, rects,
                                  window.innerWidth, window.innerHeight]);
      if (sig !== last) {
        last = sig;
        setView({ now, rects });
      }
    };
    tick();
    return () => cancelAnimationFrame(raf);
  }, [active]);

  // A step done: said, with its sound, and on to the next a moment later
  useEffect(() => {
    if (!tour.on || tour.showMe || tour.phase !== "do") return;
    const st = STEPS[tour.step];
    let did = false;
    try {
      did = !!st.done && st.done(context());
    } catch (err) {
      did = false;
    }
    if (!did) return;
    tour.phase = "did";
    sfx("done");
    emit();
    clearTimeout(advance);
    advance = setTimeout(next, tour.step === STEPS.length - 1 ? 900 : 1800);
  });

  // Escape stops the tour (or Show me), unless something else took it: a dialog, a menu, a held part, a field, Help's
  // drawer (put away first)
  useEffect(() => {
    if (!active) return undefined;
    const keys = (ev) => {
      if (ev.key !== "Escape") return;
      const tg = ev.target;
      if (easy.dialog || q(".ez-pop") || (tg && (/^(INPUT|TEXTAREA|SELECT)$/.test(tg.tagName) || tg.isContentEditable))) {
        return;
      }
      const help = easy.help;  // (Help's drawer open: this Escape puts it away, and the tour goes on)
      setTimeout(() => {
        if (ev.defaultPrevented) return;
        if (tour.showMe) endShowMe();
        else if (!help) stopTour();
      }, 0);
    };
    // Show me ends once the thing it shows is used
    const down = (ev) => {
      if (!tour.showMe) return;
      const x = ev.clientX, y = ev.clientY;
      if (view.rects.some((r) => r.last && x >= r.x && x <= r.x + r.w && y >= r.y && y <= r.y + r.h)) {
        setTimeout(endShowMe, 0);
      }
    };
    window.addEventListener("keydown", keys);
    window.addEventListener("pointerdown", down, true);
    return () => {
      window.removeEventListener("keydown", keys);
      window.removeEventListener("pointerdown", down, true);
    };
  }, [active, view]);

  const docked = !!e.dialog || !!(view.now && view.now.docked);
  useLayoutEffect(() => {
    if (!card.current) return;
    const p = placeCard(card.current, view.rects, docked ? [] : avoided(), docked, pos.current);
    pos.current = p;
    card.current.style.left = Math.round(p.x) + "px";
    card.current.style.top = Math.round(p.y) + "px";
    card.current.style.visibility = "visible";
  });

  if (!active) return null;
  // (another dialog up, the welcome or the project's: the maker is doing something else, and the tour waits)
  if (e.dialog && e.dialog !== "build" && e.dialog !== "rom") return null;
  const W = window.innerWidth, H = window.innerHeight;
  const rects = docked ? [] : view.rects;
  const spot = rects.length ? html`<svg class="et-dim" width=${W} height=${H} viewBox=${`0 0 ${W} ${H}`}
      aria-hidden="true"><defs><mask id="et-holes"><rect width=${W} height=${H} fill="#fff" />
      ${rects.map((r, i) => html`<rect key=${i} x=${r.x} y=${r.y} width=${r.w} height=${r.h} rx="13" fill="#000" />`)}
      </mask></defs><rect class="et-shade" width=${W} height=${H} mask="url(#et-holes)" /></svg>
    ${rects.map((r, i) => html`<div key=${i} class="et-ring" style=${{ left: r.x + "px", top: r.y + "px", width: r.w + "px",
      height: r.h + "px" }}>${r.label ? html`<span class="et-tag">${r.label}</span>` : null}</div>`)}` : null;
  const now = view.now || {};
  const go = now.go ? html`<button type="button" class="ez-btn et-go" data-tour-go onClick=${now.go.fn}>
    ${now.go.label}</button>` : null;

  // Help's Show me: the how-to's line, and Got it
  if (t.showMe) {
    return html`${spot}<section class="et-card show" ref=${card} role="dialog" aria-label="Show me" data-tour-card="show"
      data-show=${t.showMe} style="visibility:hidden">
      <header class="et-head"><span class="et-pic small"><${Art} name="ui:show-me" size=${30} /></span>
        <h2>${now.words || "Here it is"}</h2>
        <button type="button" class="et-x" aria-label="Close" onClick=${endShowMe}><${Art} name="ui:close" size=${18} />
        </button></header>
      <div class="et-foot">${go}<span class="et-fill" /><button type="button" class="ez-btn ez-primary et-next"
        onClick=${endShowMe}>Got it</button></div>
    </section>`;
  }

  // The last card: what was made, in words
  if (t.phase === "end") {
    const c = context();
    const built = !!rom.last && rom.last.ok && rom.builds.length > 0;
    const enemies = c.rooms.some((r) => arr(r && r.put).some(isFoe));
    const made = [c.rooms.length === 1 ? "a room" : c.rooms.length === 2 ? "two rooms" : `${c.rooms.length} rooms`,
                  keyDoors(c).length ? "a door locked by a key" : null, keyChests(c).length ? "the key in a chest" : null,
                  enemies ? "an enemy" : null, built ? "your own game" : null].filter(Boolean);
    const list = made.length > 1 ? made.slice(0, -1).join(", ") + " and " + made[made.length - 1] : made[0];
    return html`<section class="et-card end" ref=${card} role="dialog" aria-label="The tour is done" data-tour-card="end"
      style="visibility:hidden">
      <header class="et-head"><span class="et-pic"><${Art} name="tour:done" size=${56} /></span>
        <div class="et-titles"><${Dots} at=${STEPS.length} /><h2>You made your first dungeon!</h2></div>
        <button type="button" class="et-x" aria-label="Close the tour" onClick=${() => stopTour()}><${Art}
          name="ui:close" size=${18} /></button></header>
      <p class="et-say">${list[0].toUpperCase() + list.slice(1)}. ${built ? "Save it from Build's window: as a ROM " +
        "to play in an emulator, or as a file to share with anyone who has the game." : "Press Build when you're " +
        "ready: it makes your game, to play and to share."}</p>
      <p class="et-say quiet">Make it your own now: Help has every how-to.</p>
      <div class="et-foot"><span class="et-fill" /><button type="button" class="ez-btn ez-primary et-next"
        data-tour="done" onClick=${() => stopTour()}>Done</button></div>
    </section>`;
  }

  const did = t.phase === "did" || t.phase === "already";
  const waits = !!step.done && !did;
  const c = context();
  return html`${spot}<section class=${"et-card" + (did ? " did" : "")} ref=${card} role="dialog"
    aria-label=${`The tour: ${step.title}`} data-tour-card=${step.id} data-phase=${t.phase} style="visibility:hidden">
    <header class="et-head">
      <span class="et-pic"><${Art} name=${did ? "ui:hint-ok" : step.art} size=${did ? 44 : 56} /></span>
      <div class="et-titles"><${Dots} at=${t.step} /><h2>${step.title}</h2></div>
      <button type="button" class="et-x" aria-label="Stop the tour" data-tour="close" onClick=${() => stopTour()}><${Art}
        name="ui:close" size=${18} /></button>
    </header>
    ${did ? html`<p class="et-say et-did" aria-live="polite">${t.phase === "already" ? "Done already. " : ""}${
      step.did ? step.did(c) : ""}</p>` : html`<p class="et-say">${step.say}</p>
      ${now.words ? html`<p class="et-now" aria-live="polite"><${Art} name="ui:point" size=${18} />${now.words}</p>` :
        null}`}
    <div class="et-foot">
      <button type="button" class="ez-link et-back" data-tour="back" disabled=${t.step === 0}
        onClick=${() => goStep(t.step - 1)}>Back</button>
      <span class="et-fill" />
      ${did ? null : go}
      ${waits ? html`<button type="button" class="ez-link et-skip" data-tour="skip" onClick=${() => {
        sfx("pick");
        next();
      }}>Skip</button>` : html`<button type="button" class="ez-btn ez-primary et-next" data-tour="next"
        onClick=${() => {
          sfx("pick");
          next();
        }}>${t.step === STEPS.length - 1 ? "Finish" : "Next"}</button>`}
    </div>
  </section>`;
}
