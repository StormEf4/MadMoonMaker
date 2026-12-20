// Simple and advanced (EASY.md, "Shared pieces"): the editor's two faces over the same project. Simple is the
// maker's: one room as big as the window, a palette of pictures, plain words, connections drawn. Advanced is the
// editor as phase 4 built it: the tree, every field, names and numbers. Both write the very same project.
//
// Kept in this browser (localStorage "maker.mode"); ?mode=simple or ?mode=advanced in the address wins for that visit
// (the tests use it). A simple view registers at priority 20 with a match that answers only while isSimple().
//
//   const mode = useMode();          // "simple" or "advanced", and renders again when it changes
//   setMode("advanced");             // the top bar's switch
import { useEffect, useState } from "./lib/html.js";

const KEY = "maker.mode";
export const MODES = ["simple", "advanced"];

function stored() {
  try {
    return localStorage.getItem(KEY);
  } catch (e) {
    return null;
  }
}

const asked = new URLSearchParams(location.search).get("mode");
const fixed = MODES.includes(asked);
let current = fixed ? asked : MODES.includes(stored()) ? stored() : "simple";
const subs = new Set();

export const getMode = () => current;
export const isSimple = () => current === "simple";

export function setMode(mode) {
  if (!MODES.includes(mode) || mode === current) return;
  current = mode;
  if (!fixed) {
    try {
      localStorage.setItem(KEY, mode);
    } catch (e) {
      // (a browser that keeps nothing: the mode lasts for this visit)
    }
  }
  for (const f of [...subs]) f(mode);
}

export function onMode(f) {
  subs.add(f);
  return () => subs.delete(f);
}

export function useMode() {
  const [mode, set] = useState(current);
  useEffect(() => {
    set(current);
    return onMode(set);
  }, []);
  return mode;
}
