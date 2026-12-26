// Test-play's state (README.md, "Test-play"): one play at a time, from Play's choice to Back to editing. openPlay
// checks the project first (its errors: no play, the hints say why), needs the maker's copy of the game, builds a
// test build in the worker (kit.build(project, {test}): Link at the room, or at the project's start), and hands its ROM
// to the play view, which gives it to the host page. Nothing of it is kept: the ROM goes to the host page and is let
// go of here, and Back to editing ends it all.
import { useLayoutEffect, useReducer } from "../lib/html.js";
import { checks } from "../checks.js";
import { kit, status } from "../kit.js";
import { manifest } from "../manifest.js";
import { currentRoute } from "../nav.js";
import { store } from "../store.js";
import { romReady } from "../app/rom.js";
import { sfx } from "../ui/sfx.js";

const subs = new Set();
// step: idle, no-copy, checking, fix, building, loading (the host page starting the game), running, stopped
export const play = { open: false, seq: 0, step: "idle", from: null, target: null, problems: [], error: null,
                      rom: null, test: null, live: null, controls: false, stopped: null, started: 0, times: {} };

function emit() {
  for (const f of [...subs]) f(play);
}

export function setPlay(changes) {
  Object.assign(play, changes);
  emit();
}

export function usePlay() {
  const [, force] = useReducer((n) => n + 1, 0);
  useLayoutEffect(() => {
    subs.add(force);
    return () => subs.delete(force);
  }, []);
  return play;
}

// The room a pointer is in ({si, ri}), or null
export function roomAt(ptr) {
  const m = /^\/scenes\/(\d+)\/rooms\/(\d+)(?:\/|$)/.exec(ptr || "");
  return m ? { si: +m[1], ri: +m[2] } : null;
}

// The live block's place, from the runtime's manifest (FINISH.md, part 1), or null where the runtime has none
export function liveSpec() {
  const v = (manifest && manifest.values) || {};
  const address = v["&gModMaker.live"];
  if (typeof address !== "number" || typeof v.MOD_MAKER_LIVE_MAGIC !== "number") return null;
  return { address, magic: v.MOD_MAKER_LIVE_MAGIC, size: v["sizeof(ModMakerLive)"] || 0x18 };
}

// The check of the project as it is now, done
function checkedNow() {
  return new Promise((resolve) => {
    const t = setInterval(() => {
      if (status.state === "failed") {
        clearInterval(t);
        resolve({ ok: false, error: "the maker's kit didn't load: " + status.error, diagnostics: [] });
      } else if (checks.result && checks.project === store.project && !checks.running && !checks.waiting) {
        clearInterval(t);
        resolve(checks.result);
      }
    }, 60);
  });
}

const errorsOf = (r) => ((r && r.diagnostics) || []).filter((d) => d.level === "error");

async function run(seq) {
  const still = () => play.open && play.seq === seq;
  setPlay({ step: "checking" });
  const have = await romReady();
  if (!still()) return;
  if (!have) {
    setPlay({ step: "no-copy" });
    return;
  }
  const t0 = performance.now();
  const r = await checkedNow();
  if (!still()) return;
  const errors = errorsOf(r);
  if (!r.ok || errors.length) {
    setPlay({ step: "fix", problems: errors.length ? errors : r.diagnostics || [], error: r.error || null });
    sfx("hint");
    return;
  }
  setPlay({ step: "building" });
  const t1 = performance.now();
  const test = play.target ? { scene: play.target.si, room: play.target.ri } : { start: true };
  let res;
  try {
    res = await kit.build(store.project, { test });
  } catch (e) {
    res = { ok: false, error: e.message, diagnostics: [] };
  }
  if (!still()) return;
  if (!res.ok) {
    setPlay({ step: "fix", problems: errorsOf(res), error: res.error || null });
    sfx("hint");
    return;
  }
  setPlay({ step: "loading", rom: res.rom, test: res.test || null, times: { check: t1 - t0,
            build: performance.now() - t1 }, started: performance.now() });
}

// Play: from "room" (the room shown: ptr's) or "start" (the project's own start)
export function openPlay(from, ptr = currentRoute().ptr) {
  const target = from === "room" ? roomAt(ptr) : null;
  if (from === "room" && !target) return;
  sfx("open");
  play.seq++;
  setPlay({ open: true, step: "idle", from, target, problems: [], error: null, rom: null, test: null, live: null,
            stopped: null, started: 0, times: {} });
  run(play.seq);
}

// After the copy of the game is chosen (the play view's no-copy step): on from there
export function playAgain() {
  if (!play.open) return;
  play.seq++;
  setPlay({ step: "idle", problems: [], error: null, stopped: null });
  run(play.seq);
}

// Back to editing: the game stops (the view takes its frame away) and nothing of it is kept
export function closePlay() {
  play.seq++;
  setPlay({ open: false, step: "idle", rom: null, test: null, live: null, controls: false, stopped: null });
}
