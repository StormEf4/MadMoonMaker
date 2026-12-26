// Simple mode's own state, shared by the frame's pieces (src/easy/): the dialog that's open (one at a time: the
// welcome, the project's settings, what Link begins with, Build, the game file), Help's drawer, the rooms visited (where
// "back to the room" goes, and where a room taken away by an undo leaves the maker), whether this visit is the maker's
// first, and whether it came back to the autosave (then it opens on the room the maker was last in, kept in this
// browser: keptRoom).
import { useLayoutEffect, useReducer } from "../lib/html.js";
import { onRoute } from "../nav.js";

const subs = new Set();
export const easy = {
  dialog: null,       // "welcome", "settings", "link" (app/link.js's), "build", "rom", "controls" (Play's), or null
  opts: {},           // the dialog's own: {title, lead, temple} for the welcome, {then} for the copies of the games
  help: false,        // Help's panel open
  firstVisit: false,  // no autosave when the editor started (main.js): the welcome shows once
  cameBack: false,    // the autosave found as the editor started in simple mode (main.js): back in the room left
  lastRoom: null,     // the room last shown ("/scenes/0/rooms/2")
  lastScene: 0,       // the dungeon last shown (its index)
};

function emit() {
  for (const f of [...subs]) f(easy);
}

export function openDialog(name, opts = {}) {
  easy.dialog = name;
  easy.opts = opts;
  emit();
}

export function closeDialog() {
  easy.dialog = null;
  easy.opts = {};
  emit();
}

export function setHelp(on) {
  easy.help = !!on;
  emit();
}

export function useEasy() {
  const [, force] = useReducer((n) => n + 1, 0);
  useLayoutEffect(() => {
    subs.add(force);
    return () => subs.delete(force);
  }, []);
  return easy;
}

export const ROOM_RE = /^\/scenes\/(\d+)\/rooms\/(\d+)(?:\/|$)/;
export const SCENE_RE = /^\/scenes\/(\d+)(?:\/|$)/;

// The dungeon a pointer is in (its index), or the one last shown
export function sceneOf(ptr) {
  const m = SCENE_RE.exec(ptr || "");
  return m ? +m[1] : easy.lastScene;
}

// The room a pointer is (exactly a room's), or null
export function roomOf(ptr) {
  const m = /^\/scenes\/(\d+)\/rooms\/(\d+)$/.exec(ptr || "");
  return m ? { si: +m[1], ri: +m[2] } : null;
}

// The room the maker was last in, kept in this browser beside the autosave (a visit that comes back opens on it)
const KEPT_ROOM = "maker.room";
export function keptRoom() {
  try {
    return localStorage.getItem(KEPT_ROOM);
  } catch (e) {
    return null;
  }
}

onRoute((route) => {
  const m = ROOM_RE.exec(route.ptr || "");
  if (m) {
    easy.lastRoom = `/scenes/${m[1]}/rooms/${m[2]}`;
    easy.lastScene = +m[1];
    try {
      localStorage.setItem(KEPT_ROOM, easy.lastRoom);
    } catch (e) {
      // (kept for this visit only)
    }
  } else {
    const s = SCENE_RE.exec(route.ptr || "");
    if (s) easy.lastScene = +s[1];
  }
});
