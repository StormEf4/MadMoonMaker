// What plays the game (README.md, "Test-play", "The controls"): the N64 pad's buttons, the keys and the game pad's
// inputs bound to each, and the N64 pad's state they make. The host page (../../../emulator/host.js) reads it every
// frame, and the panel that shows and changes them (pad.js) is the editor's and the player's page's. It's plain logic, no
// page of its own: kept in this browser (localStorage, KEPT), so every window of the maker's has the same.
//
// A button's list of inputs is any of them: a key by its place on the keyboard (KeyboardEvent.code: "KeyW" is the W of a
// US keyboard, whatever letter is on it), a game pad's button "b3", its axis pushed one way "a1-" or "a1+", or a hat
// "h9:1" (on axis 9, as a browser gives one of a pad it doesn't know: 1 up, 2 right, 4 down, 8 left). Buttons and axes are
// the browser's "standard gamepad" numbers where it knows the pad, else the pad's own.

// The N64's buttons, and what else can have a key: [our name, EmulatorJS's number, what the panel calls it]
export const BUTTONS = [
  ["up", 19, "Stick up"], ["down", 18, "Stick down"], ["left", 17, "Stick left"], ["right", 16, "Stick right"],
  ["a", 0, "A"], ["b", 1, "B"], ["z", 12, "Z"], ["r", 11, "R"], ["l", 10, "L"], ["start", 3, "Start"],
  ["cup", 23, "C up"], ["cdown", 22, "C down"], ["cleft", 21, "C left"], ["cright", 20, "C right"],
  ["dup", 4, "Pad up"], ["ddown", 5, "Pad down"], ["dleft", 6, "Pad left"], ["dright", 7, "Pad right"],
  ["soft", null, "Walk softly"], ["fast", 27, "Faster"], ["keep", 24, "Keep this moment"], ["again", 25, "Back to it"],
];
export const NUMBER = Object.fromEntries(BUTTONS.map(([id, n]) => [id, n]));
export const TITLE = Object.fromEntries(BUTTONS.map(([id, , title]) => [id, title]));
const IDS = BUTTONS.map(([id]) => id);

// The keyboards to choose from. "n64" is the maker's own, the one it starts with: the left hand walks and acts, the right
// fights, and the arrows are the C buttons, as the game's screen draws them. "mupen" is Mupen64Plus's own (its input
// plugin's README), the emulator Rosalie's Mupen GUI is made on, which itself starts with no keys at all
const EXTRA = { fast: ["KeyF"], keep: ["Digit1"], again: ["Digit2"] };
export const KEY_LAYOUTS = {
  n64: { title: "The maker's", about: "WASD walks, the arrows are the C buttons", map: {
    up: ["KeyW"], down: ["KeyS"], left: ["KeyA"], right: ["KeyD"], a: ["Space"], b: ["KeyJ"], z: ["KeyL"], r: ["KeyK"],
    l: ["KeyM"], start: ["Enter"], cup: ["ArrowUp"], cdown: ["ArrowDown"], cleft: ["ArrowLeft"], cright: ["ArrowRight"],
    dup: ["Numpad8"], ddown: ["Numpad2"], dleft: ["Numpad4"], dright: ["Numpad6"], soft: ["ShiftLeft"], ...EXTRA } },
  mupen: { title: "Mupen64Plus's", about: "The arrows walk, Shift is A, I J K L the C buttons", map: {
    up: ["ArrowUp"], down: ["ArrowDown"], left: ["ArrowLeft"], right: ["ArrowRight"], a: ["ShiftLeft"], b: ["ControlLeft"],
    z: ["KeyZ"], r: ["KeyC"], l: ["KeyX"], start: ["Enter"], cup: ["KeyI"], cdown: ["KeyK"], cleft: ["KeyJ"],
    cright: ["KeyL"], dup: ["KeyW"], ddown: ["KeyS"], dleft: ["KeyA"], dright: ["KeyD"], soft: ["ControlRight"],
    ...EXTRA } },
};

// The game pads', on the browser's standard numbers. "place": as the N64's own buttons lie (A below, B left of it, the C
// buttons right and above), for a pad with A below. "letters": by the letters on a Nintendo pad, as Nintendo's own N64
// games have it on the Switch (A is A, B is B, X is C down and Y C left). The right stick is the C buttons in both
const STICKS = { up: ["a1-"], down: ["a1+"], left: ["a0-"], right: ["a0+"], start: ["b9"], z: ["b6"], r: ["b5", "b7"], l: ["b4"],
                 cup: ["a3-"], cright: ["a2+"], dup: ["b12"], ddown: ["b13"], dleft: ["b14"], dright: ["b15"] };
export const PAD_LAYOUTS = {
  place: { title: "As on the N64's pad", about: "A below, B left of it", map: { ...STICKS, a: ["b0"], b: ["b2"],
    cdown: ["a3+", "b1"], cleft: ["a2-", "b3"] } },
  letters: { title: "By its letters", about: "A is A and B is B, as on a Switch", map: { ...STICKS, a: ["b1"], b: ["b0"],
    cdown: ["a3+", "b3"], cleft: ["a2-", "b2"] } },
};

// ------------------------------------------------------------------------------------------------------- what's kept
const KEPT = "maker-controls";
const DEAD = 9, REACH = 100;  // % of the stick's way that's nothing, and how much of it is the whole
const listeners = new Set();
let now = null;

const isMap = (m) => m && typeof m === "object" && Object.entries(m).every(([id, list]) => IDS.includes(id) &&
  Array.isArray(list) && list.every((x) => typeof x === "string"));
const percent = (v, or, low, high) => (typeof v === "number" && v >= low && v <= high ? v : or);

function read() {
  let k = null;
  try {
    k = JSON.parse(localStorage.getItem(KEPT));
  } catch (e) {
    // (none, or a browser that keeps nothing)
  }
  k = k && typeof k === "object" ? k : {};
  const keys = k.keys && isMap(k.keys.map) ? k.keys : { layout: "n64", map: KEY_LAYOUTS.n64.map };
  const pads = Object.fromEntries(Object.entries(k.pads || {}).filter(([, p]) => p && isMap(p.map)));
  return { keys, pads, dead: percent(k.dead, DEAD, 0, 50), reach: percent(k.reach, REACH, 50, 150),
           emulator: k.emulator && typeof k.emulator === "object" ? k.emulator : null };
}

// The controls as they are: {keys: {layout, map}, pads: {a pad's id: {layout, map}}, dead, reach, emulator: what was
// taken from an emulator's file (fromMupen), or null}
export const controls = () => (now = now || read());

export function onControls(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

export function keepControls(change) {
  now = { ...controls(), ...change };
  try {
    localStorage.setItem(KEPT, JSON.stringify(now));
  } catch (e) {
    // (for this visit)
  }
  for (const fn of [...listeners]) fn(now);
}
if (typeof window !== "undefined") {
  window.addEventListener("storage", (e) => {  // (another window of the maker's, the game's host page among them)
    if (e.key !== KEPT) return;
    now = null;
    for (const fn of [...listeners]) fn(controls());
  });
}

// An input given to a button: in place of `index` of its list, or added after them. It's taken from the button that had
// it, which gets the one it replaced where it has no other. Answers {map, from: that button, or null, swapped: what it
// got, or null}
export function bound(map, id, input, index = null) {
  const out = {};
  let from = null;
  const mine = (map[id] || []).slice();
  if (mine.includes(input)) return { map, from: null, swapped: null };
  for (const [k, list] of Object.entries(map)) {
    out[k] = list.filter((x) => x !== input);
    if (out[k].length < list.length) from = k;
  }
  const was = index === null ? [] : mine.splice(index, 1, input);
  if (index === null) mine.push(input);
  out[id] = mine;
  const swapped = from && !out[from].length && was.length ? was[0] : null;
  if (swapped) out[from] = [swapped];
  return { map: out, from, swapped };
}
export const unbound = (map, id, index) => ({ ...map, [id]: (map[id] || []).filter((_, k) => k !== index) });

// ------------------------------------------------------------------------------------------------------ the game pads
// What its letters are: "xbox", "ps" or "nintendo" (the browser's name of it has its maker's number or its name)
export const makeOf = (id) => (/057e|nintendo|pro controller|joy-?con|switch/i.test(id || "") ? "nintendo" :
  /054c|playstation|dualshock|dualsense|^wireless controller/i.test(id || "") ? "ps" : "xbox");

// A pad's name in as few words as the browser's has: what's after or before it is its numbers
export const nameOf = (pad) => (/^xinput$/i.test(pad.id) ? "" : pad.id.replace(/\s*\((?:XInput |STANDARD GAMEPAD|Vendor).*$/i, "")
  .replace(/^[0-9a-f]{1,4}-[0-9a-f]{1,4}-/i, "").replace(/ Extended Gamepad$/i, "").trim()) || "Your game pad";

// A pad's own binding, or what one like it starts with. One the browser doesn't know (no standard numbers) starts with
// none but what an emulator's file says: its buttons are pressed one by one (pad.js)
export function padMap(pad, k = controls()) {
  const own = k.pads[pad.id];
  if (own) return own;
  const theirs = k.emulator && (pad.mapping === "standard" ? k.emulator.pad : k.emulator.raw);
  if (theirs) return { layout: "emulator", map: theirs };
  if (pad.mapping !== "standard") return { layout: null, map: {} };
  const layout = makeOf(pad.id) === "nintendo" ? "letters" : "place";
  return { layout, map: PAD_LAYOUTS[layout].map };
}

export const gamePads = () => {
  try {
    return [...(navigator.getGamepads ? navigator.getGamepads() : [])].filter((p) => p && p.connected);
  } catch (e) {
    return [];  // (a frame that may not ask)
  }
};

// How far an input of a pad's is pushed, 0 to 1
export function pushed(pad, input) {
  const m = /^(?:b(\d+)|a(\d+)([+-])|h(\d+):(\d+))$/.exec(input);
  if (!m) return 0;
  if (m[1]) {
    const b = pad.buttons[+m[1]];
    return b ? (typeof b === "number" ? b : b.pressed ? Math.max(b.value, 0.5) : b.value) : 0;
  }
  if (m[2]) return Math.max(0, (pad.axes[+m[2]] || 0) * (m[3] === "+" ? 1 : -1));
  // (a hat's eight ways, up and then clockwise, on one axis from -1 to 1; past 1 where it's let go)
  const v = pad.axes[+m[4]];
  if (typeof v !== "number" || v > 1.05 || v < -1.05) return 0;
  const way = Math.round((v + 1) * 3.5);
  return [1, 3, 2, 6, 4, 12, 8, 9][way] & +m[5] ? 1 : 0;
}

// What's pushed on a pad now and wasn't in `rest` (how it lies: restOf), or null: the input a button is given
export const restOf = (pad) => ({ buttons: pad.buttons.map((b) => b.pressed || b.value > 0.4), axes: [...pad.axes] });
export function pressedOn(pad, rest) {
  for (let i = 0; i < pad.buttons.length; i++) {
    if ((pad.buttons[i].pressed || pad.buttons[i].value > 0.6) && !rest.buttons[i]) return "b" + i;
  }
  for (let i = 0; i < pad.axes.length; i++) {
    const v = pad.axes[i], at = rest.axes[i] || 0;
    if (Math.abs(at) > 1.05 && Math.abs(v) <= 1.05) {  // (a hat, let go past the end of its axis)
      const bit = [1, 1, 2, 2, 4, 4, 8, 8][Math.round((v + 1) * 3.5)];
      return `h${i}:${bit}`;
    }
    if (Math.abs(v - at) > 0.6 && Math.abs(v) > 0.6) return `a${i}${v > 0 ? "+" : "-"}`;
  }
  return null;
}

// ------------------------------------------------------------------------------------------------------ the N64's stick
// Its gate is an eight-sided hole: 85 straight, 69 and 69 into a corner (as Rosalie's Mupen GUI has it). From how far each
// way is pushed (-1 to 1): none of it within `dead`, the rest over the whole way, times `reach`; a round stick's edge
// comes to the hole's edge all round. {x, y}, x to the right and y up
const STRAIGHT = 85, CORNER = 69, SLOPE = (STRAIGHT - CORNER) / CORNER;
export function stick(x, y, { dead = DEAD, reach = REACH } = {}) {
  const live = (v) => {
    const a = Math.abs(v), d = dead / 100;
    return a <= d ? 0 : Math.sign(v) * Math.min(1, (a - d) / (1 - d)) * (reach / 100);
  };
  const vx = live(x), vy = live(y), far = Math.hypot(vx, vy);
  if (!far) return { x: 0, y: 0 };
  const cx = Math.abs(vx) / far, cy = Math.abs(vy) / far;
  const edge = STRAIGHT / (Math.max(cx, cy) + SLOPE * Math.min(cx, cy));
  const r = Math.min(far * Math.SQRT2 * CORNER, edge);
  return { x: Math.round(Math.sign(vx) * cx * r) || 0, y: Math.round(Math.sign(vy) * cy * r) || 0 };
}

// The N64's pad as it's held: {x, y, on: {a button: true}}, from the keys down (a Set of codes) and the pads
export function padState(down, pads = gamePads(), k = controls()) {
  const on = {}, way = { up: 0, down: 0, left: 0, right: 0 };
  let key = false;
  for (const [id, list] of Object.entries(k.keys.map)) {
    if (!list.some((c) => down.has(c))) continue;
    if (id in way) {
      way[id] = 1;
      key = true;
    } else on[id] = true;
  }
  const lean = { up: 0, down: 0, left: 0, right: 0 };
  for (const pad of pads) {
    for (const [id, list] of Object.entries(padMap(pad, k).map)) {
      const v = Math.max(0, ...list.map((x) => pushed(pad, x)));
      if (id in lean) lean[id] = Math.max(lean[id], v);
      else if (v >= 0.5) on[id] = true;
    }
  }
  const at = key ? stick(way.right - way.left, way.up - way.down, { dead: 0, reach: 100 }) :
    stick(lean.right - lean.left, lean.up - lean.down, k);
  const soft = on.soft ? 0.5 : 1;
  delete on.soft;
  return { x: Math.round(at.x * soft), y: Math.round(at.y * soft), on };
}

// --------------------------------------------------------------------------------------------- an emulator's own controls
// SDL's numbers of the keys (they're USB's), as the browser names their places
const SCANCODES = (() => {
  const t = { 40: "Enter", 41: "Escape", 42: "Backspace", 43: "Tab", 44: "Space", 45: "Minus", 46: "Equal", 47: "BracketLeft",
              48: "BracketRight", 49: "Backslash", 50: "Backslash", 51: "Semicolon", 52: "Quote", 53: "Backquote",
              54: "Comma", 55: "Period", 56: "Slash", 57: "CapsLock", 70: "PrintScreen", 71: "ScrollLock", 72: "Pause",
              73: "Insert", 74: "Home", 75: "PageUp", 76: "Delete", 77: "End", 78: "PageDown", 79: "ArrowRight",
              80: "ArrowLeft", 81: "ArrowDown", 82: "ArrowUp", 83: "NumLock", 84: "NumpadDivide", 85: "NumpadMultiply",
              86: "NumpadSubtract", 87: "NumpadAdd", 88: "NumpadEnter", 98: "Numpad0", 99: "NumpadDecimal",
              100: "IntlBackslash", 101: "ContextMenu", 103: "NumpadEqual", 133: "NumpadComma", 135: "IntlRo",
              137: "IntlYen", 224: "ControlLeft", 225: "ShiftLeft", 226: "AltLeft", 227: "MetaLeft", 228: "ControlRight",
              229: "ShiftRight", 230: "AltRight", 231: "MetaRight" };
  for (let i = 0; i < 26; i++) t[4 + i] = "Key" + String.fromCharCode(65 + i);
  for (let i = 0; i < 10; i++) t[30 + i] = "Digit" + ((i + 1) % 10);
  for (let i = 1; i <= 9; i++) t[88 + i] = "Numpad" + i;
  for (let i = 1; i <= 12; i++) t[57 + i] = "F" + i;
  for (let i = 13; i <= 24; i++) t[91 + i] = "F" + i;
  return t;
})();
export const codeOfScancode = (n) => SCANCODES[n] || null;

// SDL's numbers of a pad's buttons and axes, as the browser's standard gamepad has them
const SDL_BUTTONS = [0, 1, 2, 3, 8, 16, 9, 10, 11, 4, 5, 12, 13, 14, 15];
const SDL_AXES = [0, 1, 2, 3];  // (4 and 5 are the triggers: the browser's buttons 6 and 7)

// Rosalie's Mupen GUI's names of the N64's buttons, in its settings' file
const RMG = { up: "AnalogStickUp", down: "AnalogStickDown", left: "AnalogStickLeft", right: "AnalogStickRight", a: "A", b: "B",
              z: "ZTrigger", r: "RightTrigger", l: "LeftTrigger", start: "Start", cup: "CButtonUp", cdown: "CButtonDown",
              cleft: "CButtonLeft", cright: "CButtonRight", dup: "DpadUp", ddown: "DpadDown", dleft: "DpadLeft",
              dright: "DpadRight" };
const RMG_INPUT = "Rosalie's Mupen GUI - Input Plugin";
const MAJORA = "2A0A8ACB61538235BC1094D297FB6556";  // (the plain game's MD5: a profile of its own for it goes first)

function ini(text) {
  const out = {};
  let at = null;
  for (const line of String(text).split(/\r?\n/)) {
    const s = /^\s*\[(.+)\]\s*$/.exec(line), v = /^\s*([^#=\s][^=]*?)\s*=\s*(.*?)\s*$/.exec(line);
    if (s) at = out[s[1]] = out[s[1]] || {};
    else if (v && at) at[v[1]] = v[2].replace(/^"(.*)"$/, "$1");
  }
  return out;
}

// The controls of player 1 in an emulator's settings: Rosalie's Mupen GUI's mupen64plus.cfg (its sections of the input
// plugin; the player's own profile, or the one made for Majora's Mask, where there is one). Answers {name, device, keys,
// pad (on the standard numbers), raw (on the pad's own), dead, reach}, or {error}
export function fromMupen(text) {
  const file = ini(text);
  const first = `${RMG_INPUT} Profile 0`;
  const yes = (v) => /^(true|1)$/i.test(v || "");
  let at = file[first] ? first : null;
  if (!at) return { error: Object.keys(file).length ? "It has no controls of Rosalie's Mupen GUI's in it: set them up there " +
    "first (Settings, then Input), then choose the file again" : "That isn't Rosalie's Mupen GUI's settings file" };
  const own = file[first].UseProfile;
  if (own && file[`${RMG_INPUT} User Profile "${own}"`]) at = `${RMG_INPUT} User Profile "${own}"`;
  const game = `${first} Game ${MAJORA}`;
  if (file[game] && (!("UseGameProfile" in file[game]) || yes(file[game].UseGameProfile))) at = game;
  const s = file[at], numbers = (v) => String(v ?? "").split(";").filter((x) => /^-?\d+$/.test(x.trim())).map(Number);
  const keys = {}, pad = {}, raw = {};
  for (const [id, name] of Object.entries(RMG)) {
    const type = numbers(s[name + "_InputType"]), data = numbers(s[name + "_Data"]), more = numbers(s[name + "_ExtraData"]);
    const named = String(s[name + "_Name"] ?? "").split(";");
    type.forEach((t, k) => {
      if (k >= data.length || !(named[k] ?? named[0] ?? "").trim()) return;  // (a button with none has no name)
      const n = data[k], x = more[k] || 0, add = (to, input) => input && (to[id] = to[id] || []).push(input);
      if (t === -1) add(keys, codeOfScancode(n));
      else if (t === 0) add(pad, n < SDL_BUTTONS.length ? "b" + SDL_BUTTONS[n] : null);
      else if (t === 1) add(pad, n in SDL_AXES ? `a${n}${x ? "+" : "-"}` : n === 4 ? "b6" : n === 5 ? "b7" : null);
      else if (t === 2) add(raw, "b" + n);
      else if (t === 3) add(raw, `a${n}${x ? "+" : "-"}`);
      else if (t === 4) add(raw, `h9:${x}`);
    });
  }
  const some = (m) => (Object.keys(m).length ? m : null);
  if (!some(keys) && !some(pad) && !some(raw)) return { error: "No button has a key or a pad's button there yet: set them up " +
    "in Rosalie's Mupen GUI first (Settings, then Input), then choose the file again" };
  return { name: "Rosalie's Mupen GUI", device: s.DeviceName || "", keys: some(keys), pad: some(pad), raw: some(raw),
           dead: percent(+s.Deadzone, DEAD, 0, 50), reach: percent(+s.Sensitivity, REACH, 50, 150) };
}

// ------------------------------------------------------------------------------------------------------- their names
const KEY_NAMES = { Space: "Space", Enter: "Enter", Escape: "Esc", Backspace: "Backspace", Tab: "Tab", ArrowUp: "↑",
                    ArrowDown: "↓", ArrowLeft: "←", ArrowRight: "→", ShiftLeft: "Left Shift", ShiftRight: "Right Shift",
                    ControlLeft: "Left Ctrl", ControlRight: "Right Ctrl", AltLeft: "Left Alt", AltRight: "Right Alt",
                    MetaLeft: "Left Win", MetaRight: "Right Win", CapsLock: "Caps Lock", PageUp: "Page Up",
                    PageDown: "Page Down", Minus: "-", Equal: "=", BracketLeft: "[", BracketRight: "]", Backslash: "\\",
                    Semicolon: ";", Quote: "'", Backquote: "`", Comma: ",", Period: ".", Slash: "/", IntlBackslash: "\\",
                    NumpadDivide: "Num /", NumpadMultiply: "Num *", NumpadSubtract: "Num -", NumpadAdd: "Num +",
                    NumpadDecimal: "Num .", NumpadEnter: "Num Enter", NumpadEqual: "Num =", ContextMenu: "Menu" };
let letters = null;  // The letters on this keyboard, where the browser says them ({get(code)})
if (typeof navigator !== "undefined" && navigator.keyboard && navigator.keyboard.getLayoutMap) {
  navigator.keyboard.getLayoutMap().then((m) => {
    letters = m;
    for (const fn of [...listeners]) fn(controls());
  }, () => {});
}
export function keyName(code) {
  if (KEY_NAMES[code] && !(code.length > 4 && letters && letters.get(code) && /^[^A-Z\s↑↓←→]$/.test(KEY_NAMES[code]))) {
    return KEY_NAMES[code];
  }
  const m = /^(?:Key([A-Z])|Digit(\d)|Numpad(\d))$/.exec(code);
  if (m && m[3]) return "Num " + m[3];
  const here = letters && letters.get(code);
  return here ? here.toUpperCase() : m ? m[1] || m[2] : code;
}

const PAD_NAMES = {
  xbox: ["A", "B", "X", "Y", "LB", "RB", "LT", "RT", "View", "Menu", "Left stick in", "Right stick in"],
  ps: ["✕", "○", "□", "△", "L1", "R1", "L2", "R2", "Share", "Options", "L3", "R3"],
  nintendo: ["B", "A", "Y", "X", "L", "R", "ZL", "ZR", "−", "+", "Left stick in", "Right stick in"],
};
const WAYS = ["↑", "↓", "←", "→"];
export function padName(input, pad = null) {
  const m = /^(?:b(\d+)|a(\d+)([+-])|h(\d+):(\d+))$/.exec(input);
  if (!m) return input;
  const known = !pad || pad.mapping === "standard";
  if (m[1]) {
    const n = +m[1];
    if (known && n >= 12 && n < 16) return "D-pad " + WAYS[n - 12];
    return (known && PAD_NAMES[pad ? makeOf(pad.id) : "xbox"][n]) || "Button " + (n + 1);
  }
  if (m[2]) {
    const n = +m[2], plus = m[3] === "+";
    if (known && n < 4) return (n < 2 ? "Left stick " : "Right stick ") + (n % 2 ? (plus ? "↓" : "↑") : plus ? "→" : "←");
    return `Stick ${Math.floor(n / 2) + 1} ${n % 2 ? (plus ? "↓" : "↑") : plus ? "→" : "←"}`;
  }
  return "D-pad " + ({ 1: "↑", 2: "→", 4: "↓", 8: "←" }[m[5]] || "");
}
