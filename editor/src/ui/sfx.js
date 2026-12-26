// Little sounds (EASY.md, "Shared pieces"): a part put down, rubbed out, picked up, two things joined, an undo, a
// hint, a build done, a picture taken. Made by the browser as it plays them (WebAudio oscillators: no sound files, nothing of any
// game's), short and quiet, and off with the top bar's speaker (kept in this browser, localStorage "maker.sound"). Where
// the editor wears a game's look, they're that game's own menu sounds instead, out of the maker's ROM (look/sound.js).
//
//   sfx("place");          // after the change it sounds for, never instead of showing it
const KEY = "maker.sound";

// Each sound: its notes, one after another: [hertz, seconds, wave]
const SOUNDS = {
  place: [[660, 0.05, "triangle"], [990, 0.08, "triangle"]],
  erase: [[392, 0.05, "square"], [262, 0.08, "square"]],
  pick: [[880, 0.04, "sine"]],
  connect: [[523, 0.05, "sine"], [659, 0.05, "sine"], [784, 0.09, "sine"]],
  snap: [[1568, 0.025, "square"], [196, 0.04, "square"], [1175, 0.03, "square"]],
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

// A game's own, or null for the editor's: look/sound.js's {sounds, samples}
let game = null;
export function setGameSounds(them) {
  game = them;
  buffers.clear();
}
export const gameSounds = () => game;
const buffers = new Map();  // {a sample's key: its AudioBuffer}
const HUSH = 0.16;

function bufferOf(key) {
  if (!buffers.has(key)) {
    const { pcm } = game.samples[key];
    const b = ac.createBuffer(1, pcm.length, 32000), to = b.getChannelData(0);
    for (let i = 0; i < pcm.length; i++) to[i] = pcm[i] / 32768;
    buffers.set(key, b);
  }
  return buffers.get(key);
}

// One note of a game's: its wave or sample, at its pitch (slid to), as loud as its envelope has it, let go at its end
function note(n, t0) {
  const t = t0 + n.at, src = n.wave ? ac.createOscillator() : ac.createBufferSource();
  const g = ac.createGain(), pan = ac.createStereoPanner ? ac.createStereoPanner() : null;
  let pitch, to;
  if (n.wave) {
    src.type = n.wave;
    [pitch, to] = [src.frequency, n.hz];
  } else {
    const { loop } = game.samples[n.sample];
    src.buffer = bufferOf(n.sample);
    if (loop) {
      src.loop = true;
      [src.loopStart, src.loopEnd] = [loop[0] / 32000, loop[1] / 32000];
    }
    [pitch, to] = [src.playbackRate, n.rate];
  }
  pitch.setValueAtTime(n.from ? to * n.from : to, t);
  if (n.from) pitch.exponentialRampToValueAtTime(to, t + Math.max(0.005, n.slide));
  const loud = n.vol * HUSH;
  g.gain.setValueAtTime(0, t);
  let level = 0, was = 0;
  for (const [at, l] of n.env) {
    if (at >= n.len) {
      level += (l - level) * (n.len - was) / (at - was);
      was = n.len;
      break;
    }
    g.gain.linearRampToValueAtTime(l * loud, t + at);
    [level, was] = [l, at];
  }
  const end = t + n.len, gone = end + (n.fade ? Math.min(2, Math.max(0.005, level / n.fade)) : 0.05);
  g.gain.linearRampToValueAtTime(level * loud, end);
  g.gain.linearRampToValueAtTime(0, gone);
  if (pan) {
    pan.pan.value = n.pan * 0.7;
    src.connect(g).connect(pan).connect(ac.destination);
  } else src.connect(g).connect(ac.destination);
  src.start(t);
  src.stop(gone + 0.02);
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
    if (game && game.sounds[name]) {
      for (const n of game.sounds[name]) note(n, t);
      return;
    }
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
