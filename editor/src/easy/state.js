// Simple mode's own state, shared by the frame's pieces (src/easy/): the dialog that's open (one at a time: the
// welcome, the project's settings, Build, the game file), Help's panel, the rooms visited (where "back to the room"
// goes, and where a room taken away by an undo leaves the maker), and whether this visit is the maker's first.
import { useLayoutEffect, useReducer } from "../lib/html.js";
import { onRoute } from "../nav.js";

const subs = new Set();
export const easy = {
  dialog: null,       // "welcome", "settings", "build", "rom", or null
  opts: {},           // the dialog's own: {step} for the welcome
  help: false,        // Help's panel open
  firstVisit: false,  // no autosave when the editor started (main.js): the welcome shows once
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

onRoute((route) => {
  const m = ROOM_RE.exec(route.ptr || "");
  if (m) {
    easy.lastRoom = `/scenes/${m[1]}/rooms/${m[2]}`;
    easy.lastScene = +m[1];
  } else {
    const s = SCENE_RE.exec(route.ptr || "");
    if (s) easy.lastScene = +s[1];
  }
});
