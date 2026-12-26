// The maker's ROMs: Majora's Mask, which a dungeon is built into, and Ocarina of Time, whose people and things can be
// put in one too (nothing else needs it). Each is asked for as the editor opens (opening.js), checked in the worker
// (makerkit's check of its SHA-1, as the build page's), and kept in IndexedDB so the next visit has it ready. Any place
// that takes one takes the other: a file goes where its header says it belongs. Nothing of them leaves the browser. And
// Build: the patch and the ROM for an emulator, saved to the maker's machine.
import { idbDelete, idbGet, idbSet } from "../lib/idb.js";
import { useLayoutEffect, useReducer } from "../lib/html.js";
import { kit } from "../kit.js";
import { scheduleCheck } from "../checks.js";
import { store } from "../store.js";
import { toast } from "../ui/index.js";
import { restoreLook, takeOff, wearFrom } from "../look/look.js";
import { baseName, download } from "./files.js";

const listeners = new Set();
// state: none, checking, ok, bad; kept: the name of the one this browser has from before, or null
export const rom = { state: "none", name: "", error: null, sha1: null, kept: null, building: false, builds: [], last: null };
export const oot = { state: "none", name: "", error: null, sha1: null, kept: null };
const GAMES = { mm: { of: rom, key: "rom", set: "setRom", title: "Majora's Mask", was: null },
                oot: { of: oot, key: "oot", set: "setOot", title: "Ocarina of Time", was: null } };
let skipped = false;  // The opening's Skip: this visit goes on without them

function emit() {
  for (const fn of [...listeners]) fn();
}

// Told of each change of them (answers how to stop)
export function onRom(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

function useThem() {
  const [, force] = useReducer((n) => n + 1, 0);
  useLayoutEffect(() => {
    listeners.add(force);
    return () => listeners.delete(force);
  }, []);
}
export function useRom() {
  useThem();
  return rom;
}
export function useOot() {
  useThem();
  return oot;
}

// Which game a file is, by its header (its letters are in one of three orders): "oot", or "mm" for anything else, whose
// check says what's wrong with it
function gameOf(bytes) {
  const order = { 0x80: 0, 0x37: 1, 0x40: 3 }[bytes[0]];
  if (order === undefined || bytes.length < 0x40) return "mm";
  return String.fromCharCode(bytes[0x3C ^ order], bytes[0x3D ^ order]) === "ZL" ? "oot" : "mm";
}

async function take(game, bytes, name, keep) {
  const { of, key, set, title } = GAMES[game];
  of.state = "checking";
  of.error = null;
  emit();
  let res;
  let started = false;
  try {
    await kit.ready;
    started = true;
    res = await kit[set](bytes);
  } catch (e) {
    // (no engine to check it with, as with no internet the first time: that's not the file's fault)
    res = { ok: false, error: started ? e.message : "the maker couldn't start, so your copy couldn't be checked. Check " +
      "your internet and open this page again" + (keep ? ", then choose it once more" : "") };
  }
  if (skipped && !keep) return { ...res, game };  // (one kept from before, still being checked as Skip was pressed)
  of.unchecked = !started;
  if (res.ok) {
    // (kept first: once it says ok, the next visit has it)
    if (keep) await idbSet(key, { name, sha1: res.sha1, bytes }).catch((e) => toast(`Your ${title} couldn't be kept in ` +
      `this browser (${e.message}): choose it again next time.`, { kind: "bad" }));
    Object.assign(of, { state: "ok", name, sha1: res.sha1, kept: name });
    wearFrom(game, bytes);  // (the editor's own look becomes the game's)
  } else {
    Object.assign(of, { state: "bad", name, error: res.error, sha1: null });
  }
  if (game === "oot") scheduleCheck(0);  // (a project with its models is right only while it's here)
  emit();
  return { ...res, game };
}

// A file chosen: {ok, error, game: the game it is ("mm" or "oot")}. It's said in a toast, or with {say: false} only
// when it isn't the game `asked` for (where it was chosen says the rest)
export async function chooseRom(file, { say = true, asked = "mm" } = {}) {
  if (!file) return null;
  const bytes = new Uint8Array(await file.arrayBuffer());
  const game = gameOf(bytes);
  const res = await take(game, bytes, file.name, true);
  if (say || game !== asked) {
    toast(res.ok ? `${file.name}: ${GAMES[game].title} US 1.0. It's kept in this browser for next time.` :
      `${file.name}: ${res.error}`, { kind: res.ok ? "info" : "bad" });
  }
  return res;
}

// The ROMs kept from before, if there are any: found as the editor opens (their names are all the opening needs)...
export async function findKept() {
  await Promise.all(Object.values(GAMES).map(async (g) => {
    const kept = await idbGet(g.key).catch(() => null);
    g.was = kept && kept.bytes ? kept : null;
    g.of.kept = g.was && g.was.name;
  }));
  emit();
}

// ...and checked again once the engine's there
export async function restoreRom() {
  for (const game of Object.keys(GAMES)) {
    const { of, was } = GAMES[game];
    if (was && !skipped && of.state === "none") await take(game, was.bytes, was.name, false);
  }
}

// The opening's Skip: this visit goes on without them, in the editor's own look. What's kept stays kept
export async function skipRoms() {
  skipped = true;
  for (const { of } of Object.values(GAMES)) Object.assign(of, { state: "none", name: "", sha1: null, error: null });
  await takeOff(Object.keys(GAMES), { forget: false });
  kit.ready.then(() => kit.setOot(null)).then(() => scheduleCheck(0), () => {});
  emit();
}

// Whether a copy (`rom` or `oot`) is here to go on with: checked, or kept from before and about to be
export const isHere = (of) => of.state === "ok" || (!!of.kept && of.state !== "bad" && !skipped);

// Majora's Mask, once what's kept or just chosen has been checked: whether it's here (Build and Play, pressed right after
// the opening, wait for it)
export async function romReady() {
  while (rom.state === "checking" || (rom.state === "none" && isHere(rom))) {
    await new Promise((resolve) => {
      const stop = onRom(() => {
        stop();
        resolve();
      });
    });
  }
  return rom.state === "ok";
}

// Whether this visit skipped what this browser has, and taking it after all
export const skippedKept = () => skipped && Object.values(GAMES).some((g) => g.of.kept && g.of.state === "none");
export async function useKept() {
  skipped = false;
  await findKept();
  await restoreLook();
  await restoreRom();
}

export async function forgetRom(game = "mm") {
  const { of, key } = GAMES[game];
  await idbDelete(key).catch(() => {});
  takeOff([game]);
  if (game === "oot") {
    kit.setOot(null);
    scheduleCheck(0);
  }
  Object.assign(of, { state: "none", name: "", sha1: null, error: null, kept: null });
  GAMES[game].was = null;
  emit();
}

// The last build's ROM, saved by its own click (a browser holds back a page's second download from one click)
let lastRom = null;
let lastPatch = null;
export function saveBuiltRom() {
  if (lastRom) download(lastRom.bytes, lastRom.name);
}

// The last build's patch, saved again by its own click (simple mode's Build: its dialog's "Save a file to share")
export function saveBuiltPatch() {
  if (lastPatch) download(lastPatch.bytes, lastPatch.name);
}

// The last build's patch itself, {bytes, name}, or null (simple mode's Build hands it to the player's page to try)
export const builtPatch = () => lastPatch;

// Build: makerkit's build of the project; its patch saved, and its ROM offered for an emulator. {download: false}: the
// patch is kept for saveBuiltPatch() and nothing is said (simple mode's Build says it in its dialog)
export async function build({ download: saveNow = true } = {}) {
  if (rom.building) return null;
  rom.building = true;
  emit();
  const t = performance.now();
  let res;
  try {
    res = await kit.build(store.project);
  } catch (e) {
    res = { ok: false, error: e.message };
  }
  const ms = performance.now() - t;
  const name = baseName();
  rom.building = false;
  // needs: the games a player needs beside Majora's Mask to see all of it ("oot")
  rom.last = { ok: res.ok, error: res.error || null, ms, sizes: res.sizes || null, name, needs: res.needs || [],
               diagnostics: res.diagnostics || [] };
  rom.builds.push(rom.last);
  if (res.ok) {
    lastRom = { bytes: res.rom, name: name + ".z64" };
    lastPatch = { bytes: res.patch, name: name + ".bps" };
    rom.last.rom = lastRom.name;
    rom.last.patch = lastPatch.name;
  }
  if (!saveNow) {
    emit();
    return res;
  }
  if (res.ok) {
    download(res.patch, name + ".bps");
    toast(`Built in ${(ms / 1000).toFixed(1)} s: saved ${name}.bps, the patch (${(res.sizes.patch / 1024).toFixed(1)} ` +
          "KB)." + (rom.last.needs.includes("oot") ? " Players who choose their own Ocarina of Time too see its models; " +
          "the others see crystals." : ""), { ms: 15000, action: { label: "Save the ROM for an emulator", fn: saveBuiltRom } });
  } else {
    toast("It couldn't be built: " + res.error, { kind: "bad", ms: 9000 });
  }
  emit();
  return res;
}
