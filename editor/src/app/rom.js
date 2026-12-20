// The maker's ROM: chosen once, checked in the worker (makerkit's check of its SHA-1, as the build page's), and kept
// in IndexedDB so the next visit has it. Nothing of it leaves the browser. And Build: the patch and the ROM for an
// emulator, saved to the maker's machine.
import { idbDelete, idbGet, idbSet } from "../lib/idb.js";
import { useLayoutEffect, useReducer } from "../lib/html.js";
import { kit } from "../kit.js";
import { store } from "../store.js";
import { toast } from "../ui/index.js";
import { baseName, download } from "./files.js";

const listeners = new Set();
// state: none, checking, ok, bad
export const rom = { state: "none", name: "", error: null, sha1: null, building: false, builds: [], last: null };

function emit() {
  for (const fn of [...listeners]) fn();
}

export function useRom() {
  const [, force] = useReducer((n) => n + 1, 0);
  useLayoutEffect(() => {
    listeners.add(force);
    return () => listeners.delete(force);
  }, []);
  return rom;
}

async function take(bytes, name, keep) {
  rom.state = "checking";
  rom.error = null;
  emit();
  let res;
  try {
    await kit.ready;
    res = await kit.setRom(bytes);
  } catch (e) {
    res = { ok: false, error: e.message };
  }
  if (res.ok) {
    // (kept first: once it says ok, the next visit has it)
    if (keep) await idbSet("rom", { name, sha1: res.sha1, bytes }).catch((e) => toast("The ROM couldn't be kept in " +
      "this browser (" + e.message + "): choose it again next time.", { kind: "bad" }));
    Object.assign(rom, { state: "ok", name, sha1: res.sha1 });
  } else {
    Object.assign(rom, { state: "bad", name, error: res.error, sha1: null });
  }
  emit();
  return res;
}

export async function chooseRom(file, { say = true } = {}) {
  if (!file) return null;
  const res = await take(new Uint8Array(await file.arrayBuffer()), file.name, true);
  if (say) toast(res.ok ? `${file.name}: Majora's Mask US 1.0. It's kept in this browser for next time.` :
    `${file.name}: ${res.error}`, { kind: res.ok ? "info" : "bad" });
  return res;
}

// The ROM kept from before, if there's one (checked again)
export async function restoreRom() {
  const kept = await idbGet("rom").catch(() => null);
  if (kept && kept.bytes) await take(kept.bytes, kept.name, false);
}

export async function forgetRom() {
  await idbDelete("rom").catch(() => {});
  Object.assign(rom, { state: "none", name: "", sha1: null, error: null });
  emit();
}

// The last build's ROM, saved by its own click (a browser holds back a page's second download from one click)
let lastRom = null;
let lastPatch = null;
export function saveBuiltRom() {
  if (lastRom) download(lastRom.bytes, lastRom.name);
}

// The last build's patch, saved again by its own click (simple mode's Build: its dialog's "Save it")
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
  rom.last = { ok: res.ok, error: res.error || null, ms, sizes: res.sizes || null, name,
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
          "KB).", { ms: 15000, action: { label: "Save the ROM for an emulator", fn: saveBuiltRom } });
  } else {
    toast("It couldn't be built: " + res.error, { kind: "bad", ms: 9000 });
  }
  emit();
  return res;
}
