// Little sounds (EASY.md, "Shared pieces"): a part put down, rubbed out, picked up, two things joined, an undo, a
// hint, a build done. Made by the browser as it plays them (WebAudio oscillators: no sound files, nothing of any
// game's), short and quiet, and off with the top bar's speaker (kept in this browser, localStorage "maker.sound").
//
//   sfx("place");          // after the change it sounds for, never instead of showing it
const KEY = "maker.sound";

// Each sound: its notes, one after another: [hertz, seconds, wave]
const SOUNDS = {
  place: [[660, 0.05, "triangle"], [990, 0.08, "triangle"]],
  erase: [[392, 0.05, "square"], [262, 0.08, "square"]],
  pick: [[880, 0.04, "sine"]],
  connect: [[523, 0.05, "sine"], [659, 0.05, "sine"], [784, 0.09, "sine"]],
  undo: [[587, 0.04, "sine"], [440, 0.06, "sine"]],
  hint: [[311, 0.1, "triangle"], [262, 0.12, "triangle"]],
  open: [[440, 0.04, "sine"], [660, 0.06, "sine"]],
  done: [[523, 0.07, "triangle"], [659, 0.07, "triangle"], [784, 0.07, "triangle"], [1047, 0.16, "triangle"]],
};
export const SOUND_NAMES = Object.keys(SOUNDS);

function stored() {
  try {
    return localStorage.getItem(KEY) !== "off";
  } catch (e) {
    return true;
  }
}

let on = stored();
let ac = null;
const subs = new Set();
const LOUD = 0.05;

export const soundOn = () => on;

export function setSound(v) {
  on = !!v;
  try {
    localStorage.setItem(KEY, on ? "on" : "off");
  } catch (e) {
    // (kept for this visit)
  }
  for (const f of [...subs]) f(on);
}

export function onSound(f) {
  subs.add(f);
  return () => subs.delete(f);
}

export function sfx(name) {
  const notes = SOUNDS[name];
  if (!on || !notes || typeof window === "undefined") return;
  try {
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    ac = ac || new AC();
    if (ac.state === "suspended") ac.resume();
    let t = ac.currentTime + 0.01;
    for (const [hz, len, wave] of notes) {
      const o = ac.createOscillator();
      const g = ac.createGain();
      o.type = wave;
      o.frequency.setValueAtTime(hz, t);
      g.gain.setValueAtTime(0.0001, t);
      g.gain.exponentialRampToValueAtTime(LOUD, t + 0.008);
      g.gain.exponentialRampToValueAtTime(0.0001, t + len);
      o.connect(g).connect(ac.destination);
      o.start(t);
      o.stop(t + len + 0.02);
      t += len * 0.85;
    }
  } catch (e) {
    // (a browser with no sound: nothing)
  }
}
