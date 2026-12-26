// The cutscene maker's ready animations (README.md, "Ready animations"): moves anyone can do, from standing about to
// blasts of light, each written as stances over time for the rig (rig.js) and played by the game's pose layer. The
// maker's own work, about no one: names and poses are this file's. A move is {id, words, group, steps, loop, over, fx}:
//   steps  [seconds since the one before, a stance, {e: its ease, up, fwd, left, spin, flip}]: where a step says no
//          `up` its lowest part is on the floor (a crouch comes down, a lying body lies on it: `floorOf`); with one it
//          is that far off it. `fwd`, `left`, `spin` and `flip` stay as they are till another step says otherwise
//   loop   seconds back to its first stance: it goes round as many times as asked
//   over   an arms and head gesture, laid over whatever else they do (they can walk and wave)
//   fx     what an epic one brings with it on the Screen and Sound tracks: [seconds in, what, ...]
// A stance is short: `hi` hips, `ch` chest, `he` head, then shoulders `s`, elbows `e`, wrists `w`, hips' joints `h`,
// knees `k`, ankles `a`, both sides alike, or one side's with `l` or `r` before it; a number is a forward bend alone. A
// planted foot is kept flat when its ankle isn't said.
import { bendOf, flipped } from "./rig.js";
import { places, turnsOf } from "./puppet.js";

export const MOVE_GROUPS = [
  ["idle", "Standing about", "They go round, so someone never just stands there"],
  ["gesture", "Gestures", "Waves, nods and points: most can be done while walking"],
  ["talk", "Talking", "Hands and heads for someone who's saying something"],
  ["feeling", "Feelings", "Joy, sorrow, anger, fright"],
  ["life", "Daily life", "Work, food, music, rest"],
  ["dance", "Dances", "They go round too"],
  ["jump", "Jumps and flips", "Off the ground and back"],
  ["fight", "Fighting", "Blows, blocks and stances"],
  ["fall", "Hits and falls", "For whoever's on the other end"],
  ["epic", "Epic", "Flight, blasts and bursts of power, with flashes, shakes and sounds"],
];

// ------------------------------------------------------------------------------------------------- stances
const PARTS = { hi: ["hips"], ch: ["chest"], he: ["head"] };
for (const [k, name] of [["s", "shoulder"], ["e", "elbow"], ["w", "wrist"], ["h", "hip"], ["k", "knee"], ["a", "ankle"]]) {
  PARTS["l" + k] = [`left_${name}`];
  PARTS["r" + k] = [`right_${name}`];
  PARTS[k] = [`left_${name}`, `right_${name}`];
}
const full = (v) => (Array.isArray(v) ? [v[0] || 0, v[1] || 0, v[2] || 0] : [v, 0, 0]);
// A short stance as bends; `flat` keeps the feet it says nothing of flat on the floor
function bendsFrom(st, flat) {
  const out = {};
  for (const both of [true, false]) {
    for (const [k, v] of Object.entries(st)) if ((PARTS[k].length > 1) === both) for (const j of PARTS[k]) out[j] = full(v);
  }
  const lean = bendOf(out, "hips")[0];
  if (flat && Math.abs(lean) <= 45) {
    for (const s of ["left", "right"]) {
      if (out[`${s}_ankle`]) continue;
      const a = bendOf(out, `${s}_knee`)[0] - bendOf(out, `${s}_hip`)[0] + lean;
      if (a) out[`${s}_ankle`] = [Math.max(-60, Math.min(60, a)), 0, 0];
    }
  }
  return out;
}
// (as a key has them: -180 to 180, and nothing that says nothing)
const asKey = (bends) => {
  const out = {};
  for (const [j, b] of Object.entries(bends)) {
    const v = b.map((n) => (n > 180 || n < -180 ? (((n % 360) + 540) % 360) - 180 : n));
    if (v.some((n) => n)) out[j] = v;
  }
  return out;
};
const mirrored = (st) => {
  const out = {};
  for (const [k, v] of Object.entries(st)) {
    const f = full(v);
    if (k === "hi" || k === "ch" || k === "he") out[k] = [f[0], -f[1], -f[2]];
    else out[k.length === 2 ? (k[0] === "l" ? "r" : "l") + k[1] : k] = v;
  }
  return out;
};

// How thick a body is where it may touch the floor, and so how far it's to be raised or lowered to lie on it
const THICK = [["end:left_ankle", 0.5], ["end:right_ankle", 0.5], ["left_ankle", 3], ["right_ankle", 3], ["left_knee", 2.6],
               ["right_knee", 2.6], ["hips", 4], ["chest", 5], ["end:chest", 5], ["head", 4], ["crown", 1],
               ["end:left_wrist", 0.5], ["end:right_wrist", 0.5], ["left_elbow", 2], ["right_elbow", 2]];
export function floorOf(bends) {
  const at = places(turnsOf(bends));
  return -Math.min(...THICK.map(([p, r]) => at[p].y - r));
}

// The stances many moves share
const FISTS = { s: [40, 12], e: [105, -8] };
const crouch = (n, out = 0) => ({ h: [n, out], k: 2 * n });
const GUARD = { ch: [10, 0, 15], he: [-4, 0, -12], ls: [55, 10], le: [85, 0, -15], rs: [30, 10], re: [110, 0, -20],
                lh: [30, 6], lk: 35, rh: [-14, 10], rk: 22 };
const LUNGE = { lh: [50, 4], lk: 55, rh: [-32, 6], rk: 12 };
const WIDE = { h: [26, 24], k: 52 };
const ON_HIPS = { s: [-12, 42], e: [15, -100] };
const CROSSED = { ls: [32, 4], le: [58, 0, -78], rs: [24, 4], re: [58, 0, -78] };
const CUPPED = { ch: [12, 0, -42], he: [-6, 0, 38], ls: [38, -28, -30], le: [45, 0, -62], rs: [-30, 14], re: [62, 0, 6],
                 rw: [30, 0, 0], lw: [-30, 0, 0] };
const PALMS = { s: [88, -4], e: [4, 0, -4], w: 70 };
const FLY = { hi: 78, he: -55, s: [170, 8], e: 0, h: -4, k: 6, a: -50 };
const SPREAD = { s: [0, 88], e: 0 };
const SIT = { hi: -6, ch: 8, h: 92, k: 88, a: 4 };
const KNEEL = { hi: 0, lh: 85, lk: 88, rh: -8, rk: 88, ra: -20 };
const BACK = { hi: -86, ch: -2, he: -6, s: [6, 34], e: 10, h: 6, k: 8, a: -10 };
const FACE_DOWN = { hi: 84, he: -20, s: [150, 26], e: 20, h: 4, k: 6, a: -50 };
const SCREAM = { ch: -22, he: -34, s: [-18, 34], e: [48, 14], h: [22, 24], k: 44 };

// A stance shaken for a while: [seconds, stance, options] steps a tenth of a second apart
const tremble = (st, secs, big = 3, opt = {}) => Array.from({ length: Math.max(2, Math.round(secs * 10)) }, (_, i) => {
  const d = (i % 2 ? big : -big), c = full(st.ch || 0), s = full(st.he || 0);
  return [0.1, { ...st, ch: [c[0] + d * 0.6, c[1] + d * 0.5, c[2]], he: [s[0] - d * 0.6, s[1], s[2]] }, { e: "linear", ...opt }];
});
// Left, right, left, right: a stance and its mirror, `n` pairs, each `secs` long
const sides = (st, secs, n, opt = {}) => Array.from({ length: n * 2 }, (_, i) => [secs, i % 2 ? mirrored(st) : st, opt]);
const FLASH = [255, 255, 255], SKY = [150, 210, 255], GOLD = [255, 225, 120], EMBER = [255, 140, 70], VIOLET = [200, 150, 255];
const BOOM = "NA_SE_EV_EXPLOSION", RUMBLE = "NA_SE_EV_EARTHQUAKE", SPARK = "NA_SE_EV_FLAME_IGNITION",
      SWISH = "NA_SE_IT_SWORD_SWING", GUST = "NA_SE_EV_WIND_TRAP", THUD = "NA_SE_EV_BLOCK_BOUND",
      CLANG = "NA_SE_IT_SHIELD_BOUND", RISE = "NA_SE_SY_TRE_BOX_APPEAR", GLOW = "NA_SE_SY_HP_RECOVER",
      CUT = "NA_SE_SY_DEMO_CUT";
const boom = (t, colour = FLASH, strength = 16) => [[t, "flash", colour, 0.4], [t, "shake", strength, 0.8], [t, "sound", BOOM]];
const blow = (t, strength = 6) => [[t, "shake", strength, 0.3], [t, "sound", THUD]];

// ------------------------------------------------------------------------------------------------- the moves
const LIST = [];
const group = (id, moves) => moves.forEach(([mid, words, steps, more = {}]) => LIST.push({ id: mid, words, group: id, steps, ...more }));

const REST = { s: [2, 5], e: 12 };
group("idle", [
  ["breathe", "Breathe", [[0.4, REST], [1.4, { ch: -5, he: -3, s: [0, 9], e: 10 }]], { loop: 1.4 }],
  ["breathe_deep", "Catch their breath", [[0.4, { ch: 32, he: -8, s: [36, 8], e: [18, 0, -10], ...crouch(24, 8) }],
    [0.5, { ch: 24, he: -20, s: [30, 10], e: [22, 0, -10], ...crouch(22, 8) }]], { loop: 0.5 }],
  ["sway", "Sway gently", [[0.5, { ch: [0, 5], he: [0, -4], ...REST }], [1.2, { ch: [0, -5], he: [0, 4], ...REST }]], { loop: 1.2 }],
  ["shift_weight", "Shift their weight", [[0.5, { hi: [0, 5], ch: [0, -8], ...REST, lh: [0, 5], rh: [0, -5] }], [1.3, { hi: [0, 5], ch: [-2, -8, 6], he: [0, 0, 14], ...REST, lh: [0, 5], rh: [0, -5] }],
    [0.7, { hi: [0, -5], ch: [0, 8], ...REST, lh: [0, -5], rh: [0, 5] }], [1.3, { hi: [0, -5], ch: [-2, 8, -6], he: [0, 0, -14], ...REST, lh: [0, -5], rh: [0, 5] }]], { loop: 0.7 }],
  ["hands_on_hips", "Hands on hips", [[0.4, { ...ON_HIPS, ch: -4 }], [1.3, { ...ON_HIPS, ch: -9, he: [-4, 0, 12] }]], { loop: 1.3 }],
  ["arms_crossed", "Arms crossed", [[0.45, { ...CROSSED, ch: -2 }], [1.4, { ...CROSSED, ch: -7, he: [2, 5, 0] }]], { loop: 1.4 }],
  ["tap_foot", "Tap a foot, waiting", [[0.4, { ...CROSSED, he: [6, 8, 10], ra: 0 }], [0.15, { ...CROSSED, he: [6, 8, 10], ra: 26 }], [0.15, { ...CROSSED, he: [6, 8, 10], ra: 0 }],
    [0.15, { ...CROSSED, he: [6, 8, 10], ra: 26 }], [0.15, { ...CROSSED, he: [6, 8, 10], ra: 0 }], [0.15, { ...CROSSED, he: [6, 8, 10], ra: 26 }]], { loop: 0.5 }],
  ["look_about", "Look about", [[0.4, { he: [0, 0, 55], ch: [0, 0, 12] }], [0.6, { he: [-4, 0, 58], ch: [0, 0, 12] }], [0.6, { he: [0, 0, -55], ch: [0, 0, -12] }], [0.6, { he: [-4, 0, -58], ch: [0, 0, -12] }]], { loop: 0.6, over: true }],
  ["keep_watch", "Keep watch", [[0.5, { rs: [70, 34], re: [95, 48], ch: [6, 0, 20], he: [0, 0, 20], ls: [2, 5], le: 12 }], [1.2, { rs: [70, 34], re: [95, 48], ch: [6, 0, -18], he: [0, 0, -20], ls: [2, 5], le: 12 }]], { loop: 1.2 }],
  ["stand_guard", "Stand guard", [[0.4, { ch: -6, he: -2, s: [-6, 4], e: 4 }], [1.8, { ch: -9, he: [-2, 0, 18], s: [-6, 4], e: 4 }], [1.8, { ch: -9, he: [-2, 0, -18], s: [-6, 4], e: 4 }]], { loop: 1.0 }],
  ["hands_behind", "Hands behind the back", [[0.5, { s: [-34, 6], e: [18, -46], ch: -5 }], [1.4, { s: [-34, 6], e: [18, -46], ch: -9, he: [-6, 0, 10] }]], { loop: 1.4 }],
  ["bounce_ready", "Bounce, ready to go", [[0.3, { ...GUARD }], [0.18, { ...GUARD, lh: [36, 6], lk: 50, rh: [-6, 10], rk: 40 }], [0.15, { ...GUARD, a: -18 }, { up: 4 }]], { loop: 0.15 }],
  ["yawn", "Yawn and stretch", [[0.5, { he: -18, rs: [70, 22], re: [112, 40] }], [0.7, { ch: -10, he: -30, rs: [80, 26], re: [110, 42] }], [0.5, { ch: -16, he: -30, s: [0, 168], e: [0, 10] }, { e: "out" }],
    [0.7, { ch: [-18, 8], he: -34, s: [0, 172], e: [0, 6] }], [0.5, { ch: 8, he: 14, ...REST }]]],
  ["scratch_head", "Scratch their head", [[0.4, { rs: [60, 60], re: [90, 58], he: [8, 12] }], [0.15, { rs: [60, 66], re: [100, 62], he: [8, 12] }], [0.15, { rs: [60, 60], re: [90, 58], he: [8, 12] }],
    [0.15, { rs: [60, 66], re: [100, 62], he: [10, 12] }], [0.15, { rs: [60, 60], re: [90, 58], he: [8, 12] }]], { over: true }],
  ["check_nails", "Look at their hand", [[0.5, { ls: [38, 6], le: [66, 0, -30], he: [24, 0, 18] }], [0.8, { ls: [40, 6], le: [70, 0, -30], lw: [30, 0, 20], he: [26, 4, 18] }], [0.8, { ls: [38, 6], le: [66, 0, -30], lw: [-20, 0, 0], he: [22, 0, 18] }]], { loop: 0.8 }],
  ["roll_shoulders", "Roll the shoulders", [[0.3, { s: [18, 14], e: 14, ch: 6 }], [0.3, { s: [0, 28], e: 16, ch: -4 }], [0.3, { s: [-18, 14], e: 14, ch: -10 }]], { loop: 0.4 }],
  ["twist_wait", "Twist about, bored", [[0.5, { ch: [0, 0, 28], he: [0, 0, 12], s: [10, 24], e: 20 }], [0.6, { ch: [0, 0, -28], he: [0, 0, -12], s: [10, 24], e: 20 }]], { loop: 0.6 }],
  ["rock_heels", "Rock on their heels", [[0.4, { s: [-30, 6], e: [18, -44], ch: 4, a: -16 }], [0.7, { s: [-30, 6], e: [18, -44], ch: -4, he: -4, a: 12 }]], { loop: 0.7 }],
  ["lean_wall", "Lean back on a wall", [[0.5, { hi: -12, he: 10, ...CROSSED, lh: -4, lk: 0, rh: 44, rk: 84, ra: 6 }], [1.6, { hi: -12, ch: -3, he: [12, 0, 14], ...CROSSED, lh: -4, lk: 0, rh: 44, rk: 84, ra: 6 }]], { loop: 1.6 }],
  ["sit_floor", "Sit on the floor", [[0.6, { ch: 14, h: [84, 0, 35], k: [92, -112], s: [32, 14], e: 30 }], [1.6, { ch: 9, he: [0, 0, 16], h: [84, 0, 35], k: [92, -112], s: [32, 14], e: 30 }]], { loop: 1.6 }],
  ["sit_seat", "Sit on a seat", [[0.6, { ...SIT, s: [32, 6], e: 26 }, { up: -12 }], [1.6, { ...SIT, ch: 4, he: [0, 0, 14], s: [32, 6], e: 26 }, { up: -12 }]], { loop: 1.6 }],
  ["meditate", "Meditate, floating", [[0.9, { he: 6, h: [84, 0, 35], k: [92, -112], s: [26, 26], e: [50, -8] }, { up: 4 }], [1.6, { he: 4, ch: -3, h: [84, 0, 35], k: [92, -112], s: [26, 26], e: [50, -8] }, { up: 16 }]], { loop: 1.6 }],
  ["cold", "Shiver with cold", [[0.3, { ch: 14, he: 12, s: [38, -6], e: [92, 0, -62], ...crouch(12) }], ...tremble({ ch: 14, he: 12, s: [38, -6], e: [92, 0, -62], ...crouch(12) }, 0.9, 3)], { loop: 0.1 }],
  ["hot", "Fan themselves", [[0.4, { ch: -4, he: [-10, 8], rs: [58, 14], re: [80, 0, -24] }], [0.14, { ch: -4, he: [-10, 8], rs: [58, 14], re: [80, 0, -52] }], [0.14, { ch: -4, he: [-10, 8], rs: [58, 14], re: [80, 0, -24] }], [0.14, { ch: -4, he: [-10, 8], rs: [58, 14], re: [80, 0, -52] }]], { loop: 0.14, over: true }],
]);

const WAVE = { rs: [0, 150], re: [0, 20] };
group("gesture", [
  ["wave", "Wave", [[0.4, WAVE], [0.25, { ...WAVE, re: [0, -20] }], [0.25, WAVE], [0.25, { ...WAVE, re: [0, -20] }], [0.25, WAVE]], { over: true }],
  ["wave_small", "A little wave", [[0.35, { rs: [34, 16], re: [112, 0, 10], he: [0, 8] }], [0.18, { rs: [34, 16], re: [112, 18, 10], he: [0, 8] }], [0.18, { rs: [34, 16], re: [112, -10, 10], he: [0, 8] }], [0.18, { rs: [34, 16], re: [112, 18, 10], he: [0, 8] }]], { over: true }],
  ["wave_both", "Wave with both arms", [[0.35, { s: [0, 150], e: [0, 20] }], [0.22, { s: [0, 118], e: [0, 0] }], [0.22, { s: [0, 158], e: [0, 20] }], [0.22, { s: [0, 118] }], [0.22, { s: [0, 158], e: [0, 20] }]], { over: true }],
  ["nod_yes", "Nod yes", [[0.2, { he: 25 }], [0.2, { he: -5 }], [0.2, { he: 25 }], [0.2, { he: 0 }]], { over: true }],
  ["shake_no", "Shake no", [[0.2, { he: [0, 0, 35] }], [0.25, { he: [0, 0, -35] }], [0.25, { he: [0, 0, 35] }], [0.25, { he: 0 }]], { over: true }],
  ["point_ahead", "Point ahead", [[0.3, { rs: 88, re: 2, ch: [0, 0, 8], he: [0, 0, -8] }, { e: "out" }], [0.9, { rs: 90, re: 2, ch: [2, 0, 8], he: [0, 0, -8] }]], { over: true }],
  ["point_and_look", "Point and look", [[0.4, { rs: [85, 5], he: [0, 0, -10] }, { e: "out" }], [0.5, { rs: [85, 5], he: [-5, 0, -25] }], [0.5, { rs: [85, 5], he: [0, 0, 20] }]], { over: true }],
  ["point_up", "Point at the sky", [[0.35, { rs: 160, re: 4, he: -30, ch: -8 }, { e: "out" }], [1.0, { rs: 164, re: 4, he: -34, ch: -10 }]], { over: true }],
  ["point_self", "Me?", [[0.35, { rs: [34, 4], re: [88, 0, -62], he: [6, 0, 10], ch: -5 }], [0.7, { rs: [36, 4], re: [90, 0, -64], he: [-4, 10, 10], ch: -8 }]], { over: true }],
  ["beckon", "Come here", [[0.3, { rs: [60, 10], re: 30 }], [0.25, { rs: [60, 10], re: 105 }], [0.25, { rs: [60, 10], re: 30 }], [0.25, { rs: [60, 10], re: 105 }]], { over: true }],
  ["stop_hand", "Stop!", [[0.2, { rs: [86, 4], re: 4, rw: 82, ch: [-4, 0, 14], he: [0, 0, -14] }, { e: "out" }], [1.0, { rs: [88, 4], re: 2, rw: 84, ch: [-4, 0, 14], he: [0, 0, -14] }]], { over: true }],
  ["shrug_it", "Shrug", [[0.3, { s: [8, 26], e: [70, 34], he: [0, 14], ch: -3 }], [0.7, { s: [8, 32], e: [74, 40], he: [4, 16], ch: -4 }]], { over: true }],
  ["clap", "Clap", [[0.25, { s: [48, 8], e: [40, 0, -10] }], ...[0, 1, 2, 3].flatMap(() => [[0.12, { s: [48, 4], e: [40, 0, -36] }], [0.13, { s: [48, 8], e: [40, 0, -10] }]])], { over: true }],
  ["thumbs_up", "All good!", [[0.25, { rs: [58, 6], re: [58, 0, -8], ch: [2, 0, 8], he: [6, 8, 0] }, { e: "out" }], [0.15, { rs: [54, 6], re: [52, 0, -8], ch: [2, 0, 8], he: [10, 8, 0] }], [0.9, { rs: [58, 6], re: [58, 0, -8], ch: [2, 0, 8], he: [2, 8, 0] }]], { over: true }],
  ["salute", "Salute", [[0.25, { rs: [34, 74], re: [100, 95], ch: -7, he: -3 }, { e: "out" }], [1.1, { rs: [34, 74], re: [100, 95], ch: -8, he: -3 }]], { over: true }],
  ["bow", "Bow", [[0.5, { ch: 52, he: 14, s: [-6, 4] }], [0.8, { ch: 55, he: 16, s: [-6, 4] }]], { out: 0.6 }],
  ["bow_grand", "A grand bow", [[0.35, { ch: -6, rs: [0, 96], ls: [0, 30], he: -8 }], [0.55, { ch: [48, 0, 10], he: 12, rs: [36, -8], re: [62, 0, -72], ls: [-18, 62], lh: 24, lk: 4, rh: -16, rk: 30 }], [0.8, { ch: [50, 0, 10], he: 14, rs: [36, -8], re: [62, 0, -72], ls: [-20, 66], lh: 24, lk: 4, rh: -16, rk: 30 }]], { out: 0.6 }],
  ["curtsy", "Curtsy", [[0.4, { s: [4, 36], e: 14, he: 10, lh: 22, lk: 44, rh: [-22, -14], rk: 44 }], [0.6, { s: [4, 42], e: 14, he: 16, lh: 30, lk: 60, rh: [-26, -16], rk: 62 }]], { out: 0.5 }],
  ["kneel_down", "Kneel before someone", [[0.7, { ...KNEEL, ch: 12, he: 24, rs: [30, 0], re: [62, 0, -60], ls: 40, le: 20 }], [1.5, { ...KNEEL, ch: 15, he: 28, rs: [30, 0], re: [62, 0, -60], ls: 40, le: 20 }]], { out: 0.7 }],
  ["give", "Hold something out", [[0.5, { s: [54, 0], e: [26, 0, -10], w: 20, ch: 8, he: 4 }], [1.2, { s: [60, 0], e: [22, 0, -10], w: 22, ch: 12 }]], { over: true }],
]);

group("talk", [
  ["explain", "Explain", [[0.35, { s: [30, 12], e: [62, 0, 6], he: [0, 0, 6] }], [0.4, { rs: [40, 24], re: [58, 0, 26], ls: [30, 12], le: 62, he: [6, 0, -8] }], [0.4, { ls: [40, 24], le: [58, 0, 26], rs: [30, 12], re: 62, he: [0, 4, 8] }], [0.35, { s: [34, 18], e: [64, 0, 18], he: 8 }]], { loop: 0.4, over: true }],
  ["tell_story", "Tell a tall tale", [[0.4, { s: [44, 36], e: [40, 0, 20], he: -6, ch: -4 }], [0.5, { s: [0, 122], e: [0, 24], he: -16, ch: -10 }], [0.5, { s: [52, 8], e: [70, 0, -20], he: 14, ch: 16 }], [0.5, { rs: [72, 40], re: [10, 0, 0], ls: [20, 20], le: 60, ch: [0, 0, -24], he: [0, 0, -14] }]], { loop: 0.5, over: true }],
  ["whisper", "Whisper", [[0.4, { ch: [22, -8, 14], he: [4, 0, 14], rs: [58, 22], re: [96, 0, -34] }], [0.9, { ch: [26, -8, 14], he: [8, 0, 10], rs: [58, 22], re: [98, 0, -34] }]], { loop: 0.8 }],
  ["argue", "Argue", [[0.25, { ch: 14, he: 6, rs: 72, re: 28, ls: [-14, 16], le: 30 }, { e: "out" }], [0.18, { ch: 8, rs: 52, re: 70, ls: [-14, 16], le: 30 }], [0.18, { ch: 16, he: 8, rs: 74, re: 24, ls: [-14, 16], le: 30 }], [0.3, { ch: 4, he: -4, s: [26, 40], e: [58, 0, 34] }]], { loop: 0.35, over: true }],
  ["scold", "Wag a finger", [[0.3, { ls: [-12, 42], le: [15, -100], rs: [48, 10], re: 92, ch: 10, he: 6 }], [0.16, { ls: [-12, 42], le: [15, -100], rs: [48, 10], re: [92, 22], ch: 10, he: [6, 0, 5] }], [0.16, { ls: [-12, 42], le: [15, -100], rs: [48, 10], re: [92, -18], ch: 10, he: [6, 0, -5] }], [0.16, { ls: [-12, 42], le: [15, -100], rs: [48, 10], re: [92, 22], ch: 10, he: [6, 0, 5] }]], { loop: 0.2, over: true }],
  ["plead", "Plead", [[0.4, { s: [44, -6], e: [72, 0, -28], ch: 16, he: -14, ...crouch(14) }], [0.3, { s: [50, -6], e: [66, 0, -28], ch: 22, he: -18, ...crouch(20) }]], { loop: 0.3 }],
  ["ponder", "Think it over", [[0.45, { rs: [34, -4], re: [108, 0, -34], ls: [28, -4], le: [62, 0, -78], he: [12, 8, 6] }], [1.1, { rs: [34, -4], re: [110, 0, -34], ls: [28, -4], le: [62, 0, -78], he: [-10, -8, -10] }]], { loop: 1.1, over: true }],
  ["announce", "Make an announcement", [[0.4, { ch: -10, he: -8, s: [30, 70], e: [20, 30] }], [0.6, { ch: -12, he: [-10, 0, 20], s: [30, 82], e: [16, 34] }], [0.6, { ch: -12, he: [-10, 0, -20], s: [30, 82], e: [16, 34] }]], { loop: 0.6, over: true }],
  ["agree", "Listen and nod", [[0.4, { ...CROSSED, he: [4, 6] }], [0.5, { ...CROSSED, he: [18, 6] }], [0.25, { ...CROSSED, he: [2, 6] }], [0.25, { ...CROSSED, he: [18, 6] }], [0.3, { ...CROSSED, he: [2, 6] }]], { loop: 0.9 }],
  ["count_off", "Count on their fingers", [[0.35, { ls: [40, 0], le: [62, 0, -20], rs: [40, 0], re: [62, 0, -40], he: 18 }], [0.25, { ls: [40, 0], le: [62, 0, -20], rs: [44, 6], re: [72, 0, -20], he: 12 }], [0.25, { ls: [40, 0], le: [62, 0, -20], rs: [40, 0], re: [62, 0, -40], he: 18 }], [0.25, { ls: [40, 0], le: [62, 0, -20], rs: [44, 6], re: [72, 0, -20], he: 12 }]], { loop: 0.25, over: true }],
]);

const SLUMP = { ch: 22, he: 30, s: [18, 0], e: 8 };
group("feeling", [
  ["cheer", "Cheer", [[0.25, { s: [0, 155], e: [0, 12], he: -14, ch: -8 }, { e: "out" }], [0.2, { s: [0, 128], e: [0, 30], ch: 2, ...crouch(16) }], [0.2, { s: [0, 162], e: [0, 6], he: -16, ch: -10, a: -30 }, { up: 9 }], [0.2, { s: [0, 128], e: [0, 30], ch: 2, ...crouch(16) }], [0.2, { s: [0, 162], e: [0, 6], he: -16, ch: -10, a: -30 }, { up: 9 }], [0.2, { s: [0, 140], ch: 2, ...crouch(16) }]]],
  ["jump_for_joy", "Jump for joy", [[0.25, { ...crouch(42), ch: 16, s: [-30, 10] }], [0.25, { s: [0, 162], he: -14, ch: -10, h: [-12, 14], k: 50, a: -30 }, { up: 34, e: "out" }], [0.25, { s: [0, 150], ...crouch(30) }, { e: "in" }], [0.15, { s: [0, 158], he: -10 }]]],
  ["fist_pump", "Yes!", [[0.25, { rs: [70, 20], re: 100, ch: -4 }], [0.18, { rs: [-22, 14], re: 96, ch: [18, 8, 0], he: 10, lh: 34, lk: 52, rh: 8, rk: 40 }, { e: "in" }], [0.6, { rs: [-24, 14], re: 98, ch: [20, 8, 0], he: 8, lh: 34, lk: 52, rh: 8, rk: 40 }]]],
  ["laugh", "Laugh", [[0.2, { ch: -6, he: -10, s: [22, 6], e: [72, 0, -52] }], ...Array.from({ length: 6 }, (_, i) => [0.13, { ch: i % 2 ? -4 : -13, he: i % 2 ? -8 : -22, s: [22, 6], e: [72, 0, -52] }, { e: "linear" }])], { over: true }],
  ["laugh_hard", "Double over laughing", [[0.3, { ch: 34, he: 6, s: [34, 0], e: [66, 0, -64], ...crouch(16) }], ...Array.from({ length: 8 }, (_, i) => [0.12, { ch: i % 2 ? 30 : 42, he: i % 2 ? 0 : 12, s: [34, 0], e: [66, 0, -64], ...crouch(16) }, { e: "linear" }]), [0.4, { ch: -14, he: -24, s: [22, 6], e: [72, 0, -52] }]]],
  ["cry", "Weep", [[0.5, { ch: 24, he: 26, s: [54, 2], e: [98, 0, -34] }], [0.22, { ch: 28, he: 30, s: [54, 2], e: [98, 0, -34] }], [0.22, { ch: 22, he: 26, s: [54, 2], e: [98, 0, -34] }], [0.22, { ch: 28, he: 30, s: [54, 2], e: [98, 0, -34] }]], { loop: 0.4, over: true }],
  ["sigh", "Sigh", [[0.6, { ch: -10, he: -14, s: [0, 10], e: 8 }], [0.7, SLUMP, { e: "out" }], [0.7, SLUMP]], { over: true, out: 0.6 }],
  ["despair", "Fall to their knees", [[0.3, { ch: 8, he: -12, s: [10, 10], ...crouch(20) }], [0.4, { hi: 0, h: 0, k: 88, a: -20, ch: 6, he: -10, s: [4, 8] }, { e: "in" }], [0.6, { h: 4, k: 90, a: -20, ch: 40, he: 34, s: [26, 0], e: 10 }], [1.2, { h: 4, k: 90, a: -20, ch: 44, he: 36, s: [28, 0], e: 10 }]], { out: 0.8 }],
  ["angry", "Fume", [[0.3, { ch: 10, he: 10, s: [4, 18], e: 50, h: [0, 10] }], ...tremble({ ch: 10, he: 10, s: [4, 18], e: 50, h: [0, 10] }, 1.0, 3)], { loop: 0.1 }],
  ["tantrum", "Stamp in a rage", [[0.2, { rh: 52, rk: 74, s: [20, 24], e: 86, ch: 6, he: -8 }], [0.12, { s: [-6, 20], e: 40, ch: 14, he: 6 }, { e: "in" }], [0.2, { lh: 52, lk: 74, s: [20, 24], e: 86, ch: 6, he: -8 }], [0.12, { s: [-6, 20], e: 40, ch: 14, he: 6 }, { e: "in" }]], { loop: 0.2 }],
  ["stomp", "Stomp", [[0.25, { rh: 52, rk: 70, ch: -6, s: [0, 30] }], [0.15, { ch: 12, h: [8, 8], k: 16 }, { e: "in" }], [0.4, { ch: 10, h: [8, 8], k: 16 }]], { fx: blow(0.4) }],
  ["gasp", "Gasp", [[0.15, { ch: -14, he: -10, s: [56, 6], e: [104, 0, -20], lh: -8, rh: 6 }, { e: "out" }], [0.9, { ch: -10, he: -8, s: [56, 6], e: [104, 0, -20], lh: -8, rh: 6 }]], { fx: [[0.1, "sound", "NA_SE_VO_LI_SURPRISE"]] }],
  ["scared", "Cower", [[0.25, { ch: 26, he: 12, s: [64, 14], e: [98, 0, -30], ...crouch(34) }, { e: "out" }], ...tremble({ ch: 26, he: 12, s: [64, 14], e: [98, 0, -30], ...crouch(34) }, 1.2, 3)], { loop: 0.1 }],
  ["shiver", "Shiver", [[0.2, { s: [15, -6], e: [90, 0, -40], ch: 5, he: 10 }], ...tremble({ s: [15, -6], e: [90, 0, -40], ch: 5, he: 10 }, 0.8, 4)], { over: true }],
  ["shy", "Be shy", [[0.4, { ch: [6, 0, 18], he: [22, 8, -10], s: [-24, 6], e: [18, -44], rh: [6, 0, -30], ra: -20 }], [0.8, { ch: [6, 0, -14], he: [24, -8, 10], s: [-24, 6], e: [18, -44], rh: [6, 0, 10], ra: -20 }]], { loop: 0.8 }],
  ["proud", "Stand proud", [[0.45, { ...ON_HIPS, ch: -14, he: -14, h: [0, 12] }, { e: "out" }], [1.2, { ...ON_HIPS, ch: -17, he: -18, h: [0, 12] }]], { loop: 1.2 }],
  ["facepalm", "Facepalm", [[0.3, { rs: [58, 4], re: [100, 0, -38], he: 22, ch: 8 }, { e: "in" }], [0.4, { rs: [56, 4], re: [100, 0, -38], he: [26, 0, 8], ch: 10 }], [0.4, { rs: [56, 4], re: [100, 0, -38], he: [26, 0, -8], ch: 10 }]], { over: true }],
  ["tired", "Hang their arms, worn out", [[0.5, { ch: 34, he: 26, s: [32, 2], e: 4, ...crouch(14) }], [0.8, { ch: 30, he: 22, s: [28, 2], e: 4, ...crouch(12) }]], { loop: 0.8 }],
  ["hug", "Open arms, then hug", [[0.4, { s: [50, 48], e: 14, ch: -6, he: [0, 8] }], [0.5, { s: [64, 6], e: [24, 0, -66], ch: 10, he: [8, 12] }], [0.9, { s: [64, 6], e: [24, 0, -72], ch: 13, he: [10, 14] }]]],
  ["dizzy", "Stagger, dizzy", [[0.4, { ch: [10, 14], he: [10, 16], s: [10, 30], e: 20, lh: [10, 10], lk: 20 }], [0.4, { ch: [14, 0], he: [18, 0], s: [20, 26], e: 26, h: [8, 6], k: 20 }, { left: 8 }], [0.4, { ch: [10, -14], he: [10, -16], s: [10, 30], e: 20, rh: [10, 10], rk: 20 }, { left: 0 }], [0.4, { ch: [-6, 0], he: [-14, 0], s: [10, 36], e: 20 }]], { loop: 0.4 }],
]);

const HAMMER = { ls: [34, 0], le: [54, 0, -20], lh: 26, lk: 40, rh: -14, rk: 24 };
group("life", [
  ["sleep_floor", "Sleep on the floor", [[1.0, { ...BACK, s: [8, 28], e: [14, 0, -105] }], [1.6, { ...BACK, ch: -6, s: [8, 28], e: [14, 0, -105] }]], { loop: 1.6, out: 1.0 }],
  ["sleep_sitting", "Nod off sitting", [[0.8, { ch: 20, he: 26, h: [84, 0, 35], k: [92, -112], s: [26, 10], e: 30 }], [1.4, { ch: 25, he: 40, h: [84, 0, 35], k: [92, -112], s: [26, 10], e: 30 }], [0.15, { ch: 14, he: 6, h: [84, 0, 35], k: [92, -112], s: [26, 10], e: 30 }, { e: "out" }]], { loop: 1.2 }],
  ["eat", "Eat", [[0.35, { ls: [38, 0], le: [54, 0, -34], rs: [36, 6], re: [70, 0, -30], he: 14 }], [0.3, { ls: [38, 0], le: [54, 0, -34], rs: [52, 8], re: [98, 0, -34], he: 4 }], [0.3, { ls: [38, 0], le: [54, 0, -34], rs: [36, 6], re: [70, 0, -30], he: 10 }], [0.25, { ls: [38, 0], le: [54, 0, -34], rs: [36, 6], re: [70, 0, -30], he: 4 }]], { loop: 0.25, over: true }],
  ["drink", "Drink it down", [[0.4, { rs: [50, 6], re: [90, 0, -30] }], [0.4, { rs: [84, 10], re: [88, 0, -34], he: -28, ch: -8 }], [0.9, { rs: [92, 12], re: [88, 0, -34], he: -36, ch: -12 }], [0.4, { rs: [30, 6], re: [66, 0, -10], he: 2 }]], { over: true }],
  ["read_book", "Read", [[0.4, { s: [38, 2], e: [60, 0, -18], he: [24, 0, 10] }], [1.0, { s: [38, 2], e: [60, 0, -18], he: [28, 0, -10] }], [0.25, { ls: [38, 2], le: [60, 0, -18], rs: [40, 2], re: [66, 0, -50], he: [24, 0, 0] }]], { loop: 0.3, over: true }],
  ["write_note", "Write", [[0.4, { ls: [36, 0], le: [56, 0, -40], rs: [40, 0], re: [56, 0, -34], he: 28 }], [0.12, { ls: [36, 0], le: [56, 0, -40], rs: [40, 0], re: [52, 0, -28], he: 28 }], [0.12, { ls: [36, 0], le: [56, 0, -40], rs: [40, 0], re: [58, 0, -24], he: 28 }], [0.12, { ls: [36, 0], le: [56, 0, -40], rs: [40, 0], re: [52, 0, -18], he: [28, 0, -5] }]], { loop: 0.2, over: true }],
  ["knock", "Knock at a door", [[0.3, { rs: [52, 4], re: 88, ch: 4 }], ...[0, 1, 2].flatMap(() => [[0.1, { rs: [62, 4], re: 62, ch: 6 }, { e: "in" }], [0.12, { rs: [52, 4], re: 88, ch: 4 }]]), [0.5, { he: [0, 10, 14] }]], { over: true, fx: [[0.4, "sound", THUD], [0.62, "sound", THUD], [0.84, "sound", THUD]] }],
  ["hammer", "Hammer", [[0.35, { ...HAMMER, ch: -4, rs: [120, 14], re: 70 }], [0.18, { ...HAMMER, ch: 24, he: 8, rs: [56, 0], re: 22 }, { e: "in" }], [0.12, { ...HAMMER, ch: 20, he: 8, rs: [62, 0], re: 30 }]], { loop: 0.35, fx: [[0.55, "sound", CLANG]] }],
  ["chop", "Chop wood", [[0.4, { ...WIDE, ch: -14, he: -6, s: [160, 0], e: [30, 0, -10] }], [0.22, { ...WIDE, h: [44, 24], k: 88, ch: 48, he: -8, s: [70, 0], e: [6, 0, -14] }, { e: "in" }], [0.3, { ...WIDE, h: [44, 24], k: 88, ch: 48, he: -8, s: [68, 0], e: [6, 0, -14] }]], { loop: 0.5, fx: [[0.6, "sound", THUD]] }],
  ["dig", "Dig", [[0.4, { ch: 34, he: 6, ls: [54, 0], le: [14, 0, -30], rs: [30, 6], re: [50, 0, -20], lh: 46, lk: 58, rh: -16, rk: 26 }], [0.3, { ch: 46, he: 0, ls: [44, 0], le: [10, 0, -30], rs: [22, 6], re: [40, 0, -20], lh: 54, lk: 70, rh: -14, rk: 40 }, { e: "in" }], [0.35, { ch: [6, 0, 46], he: [0, 0, 20], ls: [74, 0], le: [26, 0, -10], rs: [50, 0], re: [60, 0, -40], lh: 24, lk: 34, rh: -14, rk: 22 }, { e: "out" }]], { loop: 0.4 }],
  ["sweep", "Sweep the floor", [[0.4, { ch: [16, 0, 24], he: 18, ls: [58, 0], le: [40, 0, -40], rs: [36, 0], re: [26, 0, -30], ...crouch(8) }], [0.45, { ch: [18, 0, -26], he: 18, ls: [58, 0], le: [40, 0, -40], rs: [36, 0], re: [26, 0, -30], ...crouch(8) }]], { loop: 0.45 }],
  ["stir_pot", "Stir a pot", [[0.4, { ch: 14, he: 20, ...ON_HIPS, rs: [48, 0], re: [26, 0, -20] }], [0.3, { ch: 14, he: 20, ...ON_HIPS, rs: [52, 0], re: [22, 0, 10] }], [0.3, { ch: 18, he: 20, ...ON_HIPS, rs: [62, 0], re: [18, 0, 0] }], [0.3, { ch: 18, he: 20, ...ON_HIPS, rs: [58, 0], re: [20, 0, -34] }]], { loop: 0.3 }],
  ["fish", "Cast a line and wait", [[0.4, { ch: -8, s: [140, 0], e: [50, 0, -14] }], [0.25, { ch: 12, s: [62, 0], e: [20, 0, -20] }, { e: "in" }], [1.0, { ch: 2, s: [44, 0], e: [46, 0, -26] }], [0.8, { ch: 5, s: [42, 0], e: [46, 0, -26], he: 8 }], [0.8, { ch: 2, s: [44, 0], e: [46, 0, -26] }]]],
  ["pick_up", "Pick something up", [[0.5, { ...crouch(58), ch: 34, he: 0, rs: [46, 0], re: 0, ls: 20, le: 30 }], [0.3, { ...crouch(60), ch: 38, he: 2, rs: [48, 0], re: 6, ls: 20, le: 30 }], [0.5, { rs: [40, 4], re: [74, 0, -20], he: 18 }], [0.7, { rs: [40, 4], re: [78, 0, -20], he: 22 }]]],
  ["lift_heavy", "Lift something heavy", [[0.5, { ...crouch(58, 14), ch: 30, s: [40, 6], e: [6, 0, -10] }], ...tremble({ ...crouch(52, 14), ch: 28, he: -16, s: [40, 6], e: [10, 0, -10] }, 0.6, 3), [0.5, { ...crouch(16, 14), ch: -8, he: -14, s: [46, 4], e: [58, 0, -10] }], [0.45, { h: [0, 14], ch: -8, he: -14, s: [170, 10], e: 6 }], ...tremble({ h: [0, 14], ch: -8, he: -14, s: [170, 10], e: 6 }, 0.6, 2)], { out: 0.6 }],
  ["push_hard", "Push something heavy", [[0.4, { ch: 36, he: -16, s: [104, 0], e: 8, w: 60, lh: 54, lk: 56, rh: -30, rk: 14 }], [0.6, { ch: 40, he: 4, s: [98, 0], e: 24, w: 60, lh: 58, lk: 66, rh: -26, rk: 24 }, { fwd: 6 }]], { loop: 0.6 }],
  ["pull_rope", "Haul on a rope", [[0.4, { ch: 10, s: [78, 0], e: [6, 0, -10], lh: 44, lk: 40, rh: -8, rk: 30 }], [0.45, { ch: -24, he: 8, s: [30, 0], e: [66, 0, -14], lh: 54, lk: 40, rh: 24, rk: 56 }]], { loop: 0.4 }],
  ["flute", "Play a flute", [[0.4, { ls: [56, 14], le: [90, 0, -70], rs: [50, 24], re: [90, 0, -58], he: [8, 0, 14] }], [0.7, { ch: [0, 7], ls: [58, 14], le: [90, 0, -70], rs: [52, 24], re: [90, 0, -58], he: [2, 6, 14] }], [0.7, { ch: [0, -7], ls: [58, 14], le: [90, 0, -70], rs: [52, 24], re: [90, 0, -58], he: [10, -6, 14] }]], { loop: 0.5, over: true }],
  ["drum", "Beat a drum", [[0.3, { ls: [36, 8], le: 84, rs: [30, 8], re: 44, he: 10 }], ...[0, 1, 2].map((i) => [0.16, i % 2 ? { ls: [36, 8], le: 84, rs: [30, 8], re: 44, he: 10 } : { rs: [36, 8], re: 84, ls: [30, 8], le: 44, he: 4 }])], { loop: 0.16, over: true }],
  ["pray", "Pray", [[0.7, { h: 4, k: 90, a: -20, s: [46, -6], e: [76, 0, -30], he: 24, ch: 8 }], [1.6, { h: 4, k: 90, a: -20, s: [46, -6], e: [76, 0, -30], he: 28, ch: 11 }]], { loop: 1.6, out: 0.7 }],
  ["sneeze", "Sneeze", [[0.4, { he: -18, ch: -8, rs: [50, 10], re: 90 }], [0.3, { he: -26, ch: -14, rs: [54, 10], re: [96, 0, -20] }], [0.12, { he: 34, ch: 36, rs: [54, 6], re: [100, 0, -40], ...crouch(12) }, { e: "in" }], [0.4, { he: 20, ch: 20, rs: [54, 6], re: [100, 0, -40] }]]],
]);

group("dance", [
  ["dance", "Sway and swing", [[0.3, { ls: [0, 120], rs: [0, 40], ch: [0, 10, 15], lh: [0, 10] }], [0.35, { ls: [0, 40], rs: [0, 120], ch: [0, -10, -15], rh: [0, 10] }]], { loop: 0.35 }],
  ["step_clap", "Step and clap", [[0.3, { hi: [0, 4], ch: [0, 6, 14], s: [44, 24], e: [50, 0, 10], lh: [0, 16], ...{ rk: 14 } }, { left: 8 }], [0.2, { s: [48, 4], e: [44, 0, -42], ...crouch(12) }, { left: 0 }], [0.3, { hi: [0, -4], ch: [0, -6, -14], s: [44, 24], e: [50, 0, 10], rh: [0, 16], lk: 14 }, { left: -8 }], [0.2, { s: [48, 4], e: [44, 0, -42], ...crouch(12) }, { left: 0 }]], { loop: 0.3 }],
  ["twist", "The twist", [[0.25, { hi: [0, 0, 24], ch: [6, 0, -44], ...crouch(24), ls: [40, 6], le: 70, rs: [-20, 10], re: 70 }], [0.25, { hi: [0, 0, -24], ch: [6, 0, 44], ...crouch(32), rs: [40, 6], re: 70, ls: [-20, 10], le: 70 }]], { loop: 0.25 }],
  ["jig", "A jig", sides({ ...ON_HIPS, ch: -4, lh: [58, 8], lk: 66, la: 10, ra: -20 }, 0.2, 2, { up: 5 }), { loop: 0.2 }],
  ["high_kicks", "High kicks", [[0.2, { ...SPREAD, ch: -6, ...crouch(14) }], [0.22, { ...SPREAD, ch: -8, lh: 96, lk: 4, la: 0 }, { e: "out" }], [0.2, { ...SPREAD, ch: -6, ...crouch(14) }], [0.22, { ...SPREAD, ch: -8, rh: 96, rk: 4, ra: 0 }, { e: "out" }]], { loop: 0.2 }],
  ["spin_dance", "Twirl", [[0.3, { s: [20, 60], e: [30, 0, -30], ...crouch(12) }], [0.4, { s: [150, 20], e: [10, 0, -20], he: -10, rh: 30, rk: 70, la: -30 }, { spin: 180, up: 2, e: "linear" }], [0.4, { s: [0, 92], e: 0, rh: 20, rk: 50, la: -30 }, { spin: 360, up: 2, e: "linear" }]], { loop: 0.3 }],
  ["robot", "The robot", [[0.2, { ls: 0, le: 90, rs: [0, 90], re: [0, -90], he: [0, 0, 30] }, { e: "step" }], [0.3, { ls: 0, le: 90, rs: [0, 90], re: [0, 90], he: [0, 0, 0] }, { e: "in" }], [0.3, { ls: [0, 90], le: [0, -90], rs: 0, re: 90, he: [0, 0, -30], ch: [0, 0, -20] }, { e: "in" }], [0.3, { ls: [0, 90], le: [0, 90], rs: 0, re: 90, he: 0, ch: [0, 0, 20] }, { e: "in" }]], { loop: 0.3 }],
  ["victory_dance", "Victory dance", [[0.2, { s: [0, 150], e: [0, 20], hi: [0, 6], lh: [30, 6], lk: 50 }, { up: 4 }], [0.2, { s: [0, 110], e: [0, 50], ...crouch(16) }], [0.2, { s: [0, 150], e: [0, 20], hi: [0, -6], rh: [30, 6], rk: 50 }, { up: 4 }]], { loop: 0.2 }],
  ["wave_arms", "Ripple the arms", [[0.4, { ls: [0, 110], le: [0, -30], rs: [0, 70], re: [0, 30], ch: [0, 6] }], [0.4, { ls: [0, 88], le: [0, 24], rs: [0, 92], re: [0, -10], ch: 0 }], [0.4, { ls: [0, 70], le: [0, 30], rs: [0, 110], re: [0, -30], ch: [0, -6] }]], { loop: 0.4 }],
  ["march", "March on the spot", sides({ lh: 52, lk: 66, rs: 38, re: 20, ls: -28, le: 12, ch: -5 }, 0.3, 1), { loop: 0.3 }],
]);

const TUCK = { h: 100, k: 124, a: 0, s: [70, 0], e: 40, ch: 34, he: 20 };
group("jump", [
  ["hop", "A little hop", [[0.18, { ...crouch(22), s: [-14, 6], ch: 8 }], [0.16, { s: [20, 20], a: -30 }, { up: 14, e: "out" }], [0.16, { ...crouch(18), ch: 6 }, { e: "in" }]]],
  ["leap", "Leap forward", [[0.3, { ...crouch(44), ch: 26, he: -14, s: [-46, 8] }], [0.3, { ch: 14, s: [70, 26], lh: 70, lk: 40, rh: -34, rk: 20, a: -30 }, { up: 46, fwd: 70, e: "out" }], [0.3, { ...crouch(40), ch: 24, s: [30, 24] }, { fwd: 140, e: "in" }], [0.3, { ...crouch(12), ch: 8 }]]],
  ["front_flip", "Front flip", [[0.3, { ...crouch(46), ch: 24, s: [-46, 8] }], [0.2, { s: [160, 10], ch: -4, a: -40 }, { up: 34, fwd: 20, e: "out" }], [0.25, TUCK, { up: 62, fwd: 50, flip: 190, e: "linear" }], [0.2, { h: 30, k: 30, a: 0, s: [40, 30], ch: 10 }, { up: 26, fwd: 80, flip: 345, e: "linear" }], [0.12, { ...crouch(42), ch: 24, s: [30, 30] }, { fwd: 90, flip: 360, e: "in" }], [0.3, { ...crouch(8), s: [0, 14] }]]],
  ["back_flip", "Back flip", [[0.3, { ...crouch(46), ch: 24, s: [-40, 8] }], [0.2, { s: [165, 6], ch: -14, he: -20, a: -40 }, { up: 34, fwd: -12, flip: -40, e: "out" }], [0.25, TUCK, { up: 62, fwd: -36, flip: -210, e: "linear" }], [0.2, { h: 34, k: 30, a: 0, s: [60, 20], ch: 10 }, { up: 22, fwd: -62, flip: -345, e: "linear" }], [0.12, { ...crouch(42), ch: 24, s: [30, 30] }, { fwd: -70, flip: -360, e: "in" }], [0.3, { ...crouch(8), s: [0, 14] }]]],
  ["double_flip", "Double flip, sky high", [[0.35, { ...crouch(52), ch: 28, s: [-50, 8] }], [0.25, { s: [165, 6], a: -40 }, { up: 80, fwd: 30, e: "out" }], [0.3, TUCK, { up: 130, fwd: 60, flip: 270, e: "linear" }], [0.3, TUCK, { up: 96, fwd: 90, flip: 540, e: "linear" }], [0.2, { h: 24, k: 24, a: 0, s: [30, 50] }, { up: 34, fwd: 110, flip: 710, e: "linear" }], [0.12, { ...crouch(52, 10), ch: 28, he: -10, s: [20, 50] }, { fwd: 116, flip: 720, e: "in" }], [0.5, { ...crouch(8), s: [0, 12] }]], { fx: blow(1.5) }],
  ["roll", "Roll forward", [[0.25, { ...crouch(56), ch: 50, he: 30, s: [70, 0], e: 20 }, { fwd: 14 }], [0.18, { h: 110, k: 130, a: 0, s: [70, 0], e: 50, ch: 50, he: 50 }, { flip: 120, fwd: 34, e: "linear" }], [0.2, { h: 110, k: 130, a: 0, s: [60, 0], e: 60, ch: 50, he: 40 }, { flip: 270, fwd: 66, e: "linear" }], [0.18, { ...crouch(56), ch: 40, s: [40, 10], e: 30 }, { flip: 360, fwd: 88, e: "linear" }], [0.3, { ...crouch(8) }, { fwd: 92 }]]],
  ["cartwheel", "Cartwheel", [[0.3, { s: [0, 160], lh: [20, 20], lk: 10 }], [0.25, { hi: [0, -88], s: [0, 165], h: [0, 44], a: -40 }, { left: 34, up: 0, e: "linear" }], [0.2, { hi: [0, -178], s: [0, 172], h: [0, 56], a: -40 }, { left: 60, up: 14, e: "linear" }], [0.2, { hi: [0, -268], s: [0, 165], h: [0, 44], a: -40 }, { left: 88, up: 0, e: "linear" }], [0.22, { hi: [0, -360], s: [0, 150], h: [0, 16] }, { left: 116, up: 0, e: "linear" }], [0.01, { s: [0, 150], h: [0, 16] }, { e: "step" }]]],
  ["spin_jump", "Spinning jump", [[0.3, { ...crouch(44), ch: [16, 0, -30], s: [20, 50], e: 20 }], [0.25, { s: [40, 6], e: [70, 0, -60], a: -40 }, { up: 50, spin: 360, e: "linear" }], [0.25, { s: [40, 6], e: [70, 0, -60], a: -40 }, { up: 30, spin: 720, e: "linear" }], [0.12, { ...crouch(40), ch: 16, s: [10, 60] }, { e: "in" }], [0.3, { ...crouch(6) }]]],
  ["dodge_left", "Dodge to the left", [[0.12, { ch: [8, -14], ...crouch(26), rh: [10, 26], rk: 20 }], [0.16, { ch: [10, 16], s: [20, 40], lh: [40, 20], lk: 60, rh: [10, 30], rk: 20 }, { left: 50, up: 8, e: "out" }], [0.12, { ...GUARD }, { left: 60, e: "in" }], [0.4, GUARD]]],
  ["dodge_right", "Dodge to the right", [[0.12, { ch: [8, 14], ...crouch(26), lh: [10, 26], lk: 20 }], [0.16, { ch: [10, -16], s: [20, 40], rh: [40, 20], rk: 60, lh: [10, 30], lk: 20 }, { left: -50, up: 8, e: "out" }], [0.12, { ...GUARD }, { left: -60, e: "in" }], [0.4, GUARD]]],
  ["back_step", "Leap back", [[0.12, { ...crouch(34), ch: 20 }], [0.2, { ch: 24, s: [40, 40], h: [36, 6], k: 40 }, { up: 22, fwd: -60, e: "out" }], [0.18, { ...GUARD, h: [40, 10], k: 70 }, { fwd: -100, e: "in" }], [0.4, GUARD]]],
  ["wall_kick", "Kick off a wall", [[0.2, { ...crouch(40), ch: 20, s: [-40, 6] }], [0.25, { lh: 86, lk: 70, rh: 20, rk: 60, s: [60, 20], a: 0 }, { up: 46, fwd: 34, e: "out" }], [0.1, { lh: 90, lk: 100, rh: 30, rk: 60, s: [70, 20], ch: 20, a: 0 }, { up: 48, fwd: 38 }], [0.3, { s: [150, 20], h: 40, k: 60, a: 0 }, { up: 76, fwd: -14, flip: -180, e: "linear" }], [0.25, { h: 40, k: 40, a: 0, s: [40, 40] }, { up: 26, fwd: -60, flip: -350, e: "linear" }], [0.12, { ...crouch(44), ch: 24, s: [20, 40] }, { fwd: -70, flip: -360, e: "in" }], [0.3, { ...crouch(8) }]], { fx: blow(0.45, 4) }],
  ["handstand", "Handstand", [[0.4, { hi: 40, s: [120, 0], lh: 40, lk: 50, rh: -20, he: -20 }], [0.35, { hi: 178, s: [176, 2], he: -30, h: 0, a: -40 }], [0.8, { hi: 182, s: [176, 2], he: -30, h: [0, 14], a: -40 }], [0.35, { hi: 60, s: [120, 0], lh: 60, lk: 50, rh: 20, rk: 20, he: -20, a: 0 }], [0.3, { ...crouch(16), ch: 14 }]]],
]);

const SLASH = { lh: [34, 12], lk: 44, rh: [-18, 14], rk: 24 };
group("fight", [
  ["fight_stance", "Fighting stance", [[0.3, GUARD, { e: "out" }], [0.6, { ...GUARD, ch: [14, 0, 15], lh: [34, 6], lk: 45, rh: [-10, 10], rk: 32 }]], { loop: 0.6 }],
  ["jab", "Jab", [[0.2, GUARD], [0.08, { ...GUARD, ch: [14, 0, -14], ls: [90, 0], le: 2, he: 0 }, { e: "out" }], [0.12, { ...GUARD, ch: [14, 0, -14], ls: [90, 0], le: 2, he: 0 }], [0.15, GUARD]], { fx: [[0.25, "sound", SWISH]] }],
  ["one_two", "One, two", [[0.2, GUARD], [0.08, { ...GUARD, ch: [14, 0, -14], ls: [90, 0], le: 2, he: 0 }, { e: "out" }], [0.12, GUARD], [0.1, { ...GUARD, ...LUNGE, ch: [18, 0, 46], rs: [92, -10], re: 2, ls: [40, 10], le: 110, he: [0, 0, -40] }, { e: "out", fwd: 10 }], [0.2, { ...GUARD, ...LUNGE, ch: [18, 0, 46], rs: [92, -10], re: 2, ls: [40, 10], le: 110, he: [0, 0, -40] }], [0.2, GUARD]], { fx: [[0.25, "sound", SWISH], ...blow(0.5, 4)] }],
  ["heavy_punch", "Heavy punch", [[0.3, { ...GUARD, ch: [4, 0, -50], he: [0, 0, 44], rs: [-40, 14], re: 100, ls: [70, 0], le: 20 }], [0.25, { ...GUARD, ch: [2, 0, -56], he: [0, 0, 50], rs: [-46, 14], re: 104, ls: [72, 0], le: 20 }], [0.1, { ...LUNGE, ch: [26, 0, 50], he: [-4, 0, -44], rs: [96, -12], re: 0, ls: [-20, 14], le: 90 }, { e: "in", fwd: 26 }], [0.4, { ...LUNGE, ch: [28, 0, 52], he: [-4, 0, -46], rs: [96, -12], re: 0, ls: [-20, 14], le: 90 }], [0.3, GUARD]], { fx: blow(0.65, 12) }],
  ["uppercut", "Uppercut", [[0.25, { ...crouch(44, 6), ch: [26, 0, -30], rs: [-10, 8], re: 70, ls: [50, 6], le: 100 }], [0.12, { ch: [-16, 0, 40], he: -18, rs: [150, -8], re: 20, ls: [20, 8], le: 100, lh: 10, rh: -14, a: -30 }, { up: 14, e: "out" }], [0.25, { ch: [-18, 0, 40], he: -20, rs: [156, -8], re: 16, ls: [20, 8], le: 100, lh: 10, rh: -14, a: -20 }, { up: 12 }], [0.2, { ...GUARD, ...crouch(24) }, { e: "in" }]], { fx: blow(0.35, 8) }],
  ["hook", "Hook punch", [[0.22, { ...GUARD, ch: [8, 0, 40], ls: [10, 60], le: [70, 0, 0] }], [0.12, { ...GUARD, ch: [12, 0, -46], he: [0, 0, 40], ls: [60, 60, -40], le: [20, 0, -70] }, { e: "in" }], [0.2, { ...GUARD, ch: [12, 0, -54], he: [0, 0, 46], ls: [60, 60, -40], le: [20, 0, -70] }], [0.2, GUARD]], { fx: blow(0.35, 6) }],
  ["front_kick", "Front kick", [[0.2, GUARD], [0.15, { ...GUARD, rh: 80, rk: 100, ch: -6, lh: 4, lk: 12 }], [0.1, { ...GUARD, rh: 98, rk: 4, ra: 30, ch: -22, lh: -4, lk: 8 }, { e: "out" }], [0.15, { ...GUARD, rh: 98, rk: 4, ra: 30, ch: -22, lh: -4, lk: 8 }], [0.15, { ...GUARD, rh: 70, rk: 100, ch: -4, lh: 4, lk: 12 }], [0.15, GUARD]], { fx: blow(0.45, 6) }],
  ["roundhouse", "Roundhouse kick", [[0.2, GUARD], [0.16, { ch: [-4, -30, 20], s: [30, 40], e: 70, rh: [30, 60], rk: 90, ra: -30 }, { spin: 50 }], [0.14, { ch: [-4, -44, 10], s: [20, 50], e: 50, rh: [20, 98], rk: 0, ra: -40 }, { spin: 130, e: "out" }], [0.2, { ch: [-4, -44, 10], s: [20, 50], e: 50, rh: [10, 92], rk: 10, ra: -40 }, { spin: 220 }], [0.2, GUARD, { spin: 360 }]], { fx: blow(0.5, 8) }],
  ["spin_kick", "Flying spin kick", [[0.25, { ...crouch(44), ch: [10, 0, -40], s: [20, 40], e: 40 }], [0.2, { ch: [0, -30], s: [20, 60], e: 30, lh: 60, lk: 90, rh: [10, 60], rk: 60, a: -30 }, { up: 40, fwd: 24, spin: 150, e: "linear" }], [0.18, { ch: [0, -40], s: [10, 70], e: 20, lh: 40, lk: 90, rh: [10, 100], rk: 0, a: -40 }, { up: 46, fwd: 44, spin: 330, e: "linear" }], [0.2, { ch: [0, -20], s: [20, 60], lh: 30, lk: 50, rh: [10, 50], rk: 40, a: -30 }, { up: 20, fwd: 60, spin: 480, e: "linear" }], [0.15, { ...GUARD, ...crouch(34) }, { fwd: 66, spin: 720, e: "out" }], [0.2, GUARD]], { fx: [[0.3, "sound", SWISH], ...blow(0.6, 8)] }],
  ["low_sweep", "Sweep the legs", [[0.2, { ...crouch(60), ch: 24, s: [40, 30] }], [0.3, { lh: 60, lk: 118, rh: [16, 74], rk: 0, ra: 0, ch: [24, 10], s: [60, 40], e: 0 }, { spin: 180, e: "in" }], [0.2, { lh: 60, lk: 118, rh: [16, 74], rk: 0, ra: 0, ch: [24, 10], s: [60, 40], e: 0 }, { spin: 360, e: "out" }], [0.25, GUARD]], { fx: [[0.35, "sound", SWISH]] }],
  ["punch_combo", "Three-hit combo", [[0.2, GUARD], [0.08, { ...GUARD, ch: [14, 0, -14], ls: [90, 0], le: 2 }, { e: "out", fwd: 6 }], [0.14, GUARD], [0.1, { ...LUNGE, ch: [18, 0, 46], he: [0, 0, -40], rs: [92, -10], re: 2, ls: [40, 10], le: 110 }, { e: "out", fwd: 18 }], [0.16, { ...GUARD, rh: 70, rk: 100, ch: -4 }, { fwd: 24 }], [0.1, { ...GUARD, rh: 100, rk: 4, ra: 30, ch: -24, lh: -4, lk: 8 }, { e: "out", fwd: 30 }], [0.2, { ...GUARD, rh: 98, rk: 6, ra: 30, ch: -22, lh: -4, lk: 8 }], [0.25, GUARD, { fwd: 34 }]], { fx: [...blow(0.3, 4), ...blow(0.5, 5), ...blow(0.8, 10)] }],
  ["block", "Block", [[0.1, { ...GUARD, ls: [62, 0], le: [96, 0, -30], rs: [62, 0], re: [90, 0, -36], ch: 14, he: 14, lh: 34, lk: 50 }, { e: "out" }], [0.12, { ...GUARD, ls: [58, 0], le: [100, 0, -30], rs: [58, 0], re: [94, 0, -36], ch: 8, he: 14, lh: 34, lk: 50 }, { fwd: -8, e: "out" }], [0.5, { ...GUARD, ls: [62, 0], le: [96, 0, -30], rs: [62, 0], re: [90, 0, -36], ch: 14, he: 14, lh: 34, lk: 50 }]], { fx: [[0.1, "sound", CLANG], [0.1, "shake", 5, 0.3]] }],
  ["sword_slash", "Sword slash", [[0.25, { ...SLASH, ch: [-4, 0, 40], he: [0, 0, -34], ls: [110, 50, 20], le: 60 }], [0.12, { ...SLASH, ...LUNGE, ch: [20, 0, -46], he: [0, 0, 34], ls: [48, -26], le: 6 }, { e: "in", fwd: 10 }], [0.35, { ...SLASH, ...LUNGE, ch: [22, 0, -50], he: [0, 0, 38], ls: [42, -32], le: 8 }]], { fx: [[0.3, "sound", SWISH]] }],
  ["sword_spin", "Spinning slash", [[0.35, { ...crouch(34, 10), ch: [10, 0, 50], ls: [30, 70], le: 0, rs: [20, 30], re: 60 }], [0.2, { ...crouch(28, 14), ch: [8, 0, -10], ls: [10, 88], le: 0, rs: [10, 40], re: 30 }, { spin: -200, e: "in" }], [0.2, { ...crouch(28, 14), ch: [8, 0, -10], ls: [10, 88], le: 0, rs: [10, 40], re: 30 }, { spin: -400, e: "linear" }], [0.25, { ...SLASH, ch: [14, 0, -40], he: [0, 0, 30], ls: [40, -20], le: 10 }, { spin: -720, e: "out" }], [0.3, { ...SLASH, ch: [14, 0, -40], he: [0, 0, 30], ls: [40, -20], le: 10 }]], { fx: [[0.4, "sound", SWISH], [0.6, "sound", SWISH]] }],
  ["sword_plunge", "Leap and plunge", [[0.3, { ...crouch(46), ch: 20, s: [-30, 8] }], [0.3, { s: [165, 0], e: [30, 0, -10], ch: -14, h: 10, k: 60, a: -30 }, { up: 80, fwd: 30, e: "out" }], [0.15, { s: [160, 0], e: [40, 0, -10], ch: -16, h: 20, k: 70, a: -30 }, { up: 84, fwd: 40 }], [0.15, { ...crouch(56, 10), ch: 40, he: -20, s: [58, 0], e: [6, 0, -14] }, { fwd: 60, e: "in" }], [0.6, { ...crouch(56, 10), ch: 42, he: -18, s: [58, 0], e: [6, 0, -14] }]], { out: 0.5, fx: [[0.7, "sound", SWISH], ...boom(0.9, FLASH, 12)] }],
  ["shield_bash", "Shield bash", [[0.25, { ...GUARD, ch: [8, 0, 30], rs: [24, 0], re: [84, 0, -50] }], [0.12, { ...LUNGE, ch: [22, 0, 30], he: [0, 0, -24], rs: [70, 0], re: [36, 0, -50], ls: [-20, 20], le: 50 }, { e: "in", fwd: 30 }], [0.35, { ...LUNGE, ch: [24, 0, 32], he: [0, 0, -26], rs: [72, 0], re: [36, 0, -50], ls: [-20, 20], le: 50 }], [0.25, GUARD]], { fx: [[0.35, "sound", CLANG], [0.35, "shake", 8, 0.4]] }],
  ["throw_it", "Throw something", [[0.35, { ch: [-10, 0, -44], he: [0, 0, 40], rs: [60, 96, 30], re: [60, 0, 0], ls: 66, lh: 30, lk: 20, rh: -16, rk: 30 }], [0.14, { ...LUNGE, ch: [26, 0, 36], he: [0, 0, -30], rs: [84, 0], re: 6, ls: [-14, 16], le: 40 }, { e: "in" }], [0.4, { ...LUNGE, ch: [32, 0, 42], he: [0, 0, -34], rs: [40, -16], re: 10, ls: [-20, 16], le: 40 }]], { fx: [[0.45, "sound", SWISH]] }],
  ["bow_shot", "Draw a bow and loose", [[0.4, { ch: [0, 0, -60], he: [0, 0, 58], ls: [70, 70], le: 0, rs: [60, 40], re: [60, 0, -70], h: [6, 12], k: 12 }], [0.6, { ch: [-3, 0, -66], he: [0, 0, 64], ls: [70, 70], le: 0, rs: [40, 84], re: [80, 0, -96], h: [6, 12], k: 12 }], [0.5, { ch: [-3, 0, -66], he: [0, 0, 64], ls: [70, 70], le: 0, rs: [40, 84], re: [80, 0, -96], h: [6, 12], k: 12 }], [0.08, { ch: [-3, 0, -66], he: [0, 0, 64], ls: [70, 70], le: 0, rs: [20, 96], re: [20, 0, -20], h: [6, 12], k: 12 }, { e: "step" }], [0.4, { ch: [-3, 0, -66], he: [0, 0, 64], ls: [70, 70], le: 0, rs: [20, 96], re: [20, 0, -20], h: [6, 12], k: 12 }]], { fx: [[1.6, "sound", SWISH]] }],
  ["taunt", "Come and get me", [[0.3, { ...GUARD, ls: [70, 6], le: 20, lw: -10 }], [0.18, { ...GUARD, ls: [70, 6], le: 74, he: [-8, 0, -12] }], [0.18, { ...GUARD, ls: [70, 6], le: 20 }], [0.18, { ...GUARD, ls: [70, 6], le: 74, he: [-8, 0, -12] }], [0.4, { ...GUARD, ls: [70, 6], le: 40 }]]],
  ["win_pose", "Victory!", [[0.25, { ...crouch(26), ch: 16, rs: [-10, 10], re: 90, ls: [10, 10] }], [0.18, { h: [0, 12], ch: -12, he: -20, rs: [172, 8], re: 2, ...{ ls: [-12, 42], le: [15, -100] } }, { e: "out" }], [1.2, { h: [0, 12], ch: -14, he: -22, rs: [174, 8], re: 2, ls: [-12, 42], le: [15, -100] }]], { fx: [[0.4, "sound", "NA_SE_SY_CORRECT_CHIME"]] }],
]);

group("fall", [
  ["flinch", "Flinch", [[0.08, { ch: -20, he: [-16, 0, 20], s: [30, 34], e: 60, lh: 16, lk: 20 }, { fwd: -8, e: "out" }], [0.35, { ch: 12, he: 16, s: [20, 14], e: 50, ...crouch(14) }]]],
  ["hit_gut", "Hit in the stomach", [[0.08, { ch: 48, he: 10, s: [70, 0], e: 10, ...crouch(20) }, { fwd: -16, up: 3, e: "out" }], [0.3, { ch: 54, he: 22, s: [36, -4], e: [70, 0, -76], ...crouch(28) }, { fwd: -20 }], [0.8, { ch: 50, he: 24, s: [36, -4], e: [70, 0, -76], ...crouch(32) }]], { out: 0.6, fx: blow(0.1, 6) }],
  ["spun_round", "Spun by a blow", [[0.1, { ch: [-6, 10, 40], he: [-8, 10, 40], s: [10, 50], e: 20 }, { spin: 60, e: "out" }], [0.35, { ch: [10, 14, 20], he: [14, 10, 10], s: [10, 70], e: 10, ...crouch(20) }, { spin: 360, left: 14, e: "out" }], [0.5, { ch: [24, 0], he: 20, s: [30, 10], e: 30, ...crouch(24) }]], { fx: blow(0.1, 6) }],
  ["fall_back", "Fall on their back", [[0.12, { ch: -20, he: -14, s: [40, 50], e: 20, h: 14, k: 20 }, { fwd: -10, e: "out" }], [0.35, { ...BACK, s: [20, 80], he: 10 }, { fwd: -34, e: "in" }], [0.12, { ...BACK, h: 26, k: 20, s: [20, 86] }, { fwd: -36, up: -22, e: "out" }], [0.14, BACK, { e: "in" }], [1.0, BACK]], { out: 0.9, fx: blow(0.45, 7) }],
  ["faint", "Faint", [[0.4, { ch: [-8, 8], he: [-20, 10], rs: [64, 30], re: [94, 0, -50] }], [0.5, { ch: [10, 14], he: [10, 16], s: [4, 10], ...crouch(40) }, { e: "in" }], [0.4, { ...BACK, hi: [-86, 20], s: [4, 50], he: [0, 20], h: [20, 10], k: 40 }, { left: -12, e: "in" }], [1.2, { ...BACK, hi: [-86, 20], s: [4, 50], he: [0, 24], h: [20, 10], k: 40 }]], { out: 1.0 }],
  ["blown_away", "Blown away", [[0.1, { ch: 40, he: 20, s: [80, 10], e: 0, h: 60, k: 20, a: 0 }, { up: 14, fwd: -40, e: "out" }], [0.4, { hi: -40, ch: 30, he: 24, s: [100, 20], e: 0, h: 70, k: 10, a: 0 }, { up: 34, fwd: -240, e: "linear" }], [0.25, { ...BACK, s: [150, 40], h: 40 }, { up: -10, fwd: -340, e: "linear" }], [0.15, { ...BACK, s: [120, 60], h: 60, k: 40 }, { up: -14, fwd: -390, flip: -20, e: "linear" }], [0.35, BACK, { fwd: -440, flip: 0, e: "out" }], [0.9, BACK]], { out: 1.0, fx: [...boom(0.05), ...blow(0.8, 10)] }],
  ["tumble_away", "Sent tumbling", [[0.1, { ch: -20, s: [20, 80], h: 20, k: 40, a: 0 }, { up: 30, fwd: -40, flip: -60, e: "linear" }], [0.3, { ch: 10, s: [60, 90], h: [40, 20], k: 60, a: 0 }, { up: 50, fwd: -140, flip: -420, e: "linear" }], [0.3, { ch: -10, s: [120, 60], h: [10, 30], k: 30, a: 0 }, { up: 16, fwd: -230, flip: -780, e: "linear" }], [0.15, { ...BACK }, { fwd: -260, flip: -720, e: "out" }], [0.9, BACK, { fwd: -270 }]], { out: 1.0, fx: [...blow(0.05, 10), ...blow(0.85, 12)] }],
  ["slammed_down", "Slammed into the ground", [[0.01, { hi: 60, ch: -20, s: [120, 60], h: -20, k: 30, a: -30 }, { up: 180, e: "step" }], [0.22, { hi: 80, ch: -20, s: [150, 60], h: -30, k: 30, a: -30 }, { e: "in" }], [0.1, { hi: 84, ch: -14, s: [140, 60], h: -10, k: 40, a: -30 }, { up: -16, e: "out" }], [0.12, FACE_DOWN, { e: "in" }], [1.2, FACE_DOWN]], { out: 0.9, fx: [...boom(0.25, FLASH, 24), [0.25, "quake", 8, 1]] }],
  ["get_up", "Get up slowly", [[0.01, FACE_DOWN, { e: "step" }], [0.6, { hi: 66, ch: 10, he: -20, s: [96, 10], e: 0, h: 70, k: 60, a: 0 }], [0.6, { ...KNEEL, ch: 34, he: 20, ls: 36, le: 20, rs: [30, 4], re: 10 }], [0.5, { ...KNEEL, ch: 22, he: -6, ls: 36, le: 20, rs: [20, 10], re: 20 }], [0.6, { ch: 18, he: -4, s: [14, 6], e: 16, ...crouch(16) }]], { out: 0.5 }],
  ["kip_up", "Spring to their feet", [[0.01, BACK, { e: "step" }], [0.3, { hi: -100, ch: 30, he: 20, s: [160, 20], e: 60, h: 120, k: 40, a: 0 }], [0.18, { hi: -40, ch: -30, he: -10, s: [150, 20], h: -10, k: 30, a: 0 }, { up: 14, fwd: 16, e: "out" }], [0.14, { ...crouch(46), ch: 26, s: [40, 30] }, { fwd: 28, e: "in" }], [0.3, GUARD]]],
  ["hang_on", "Dangle by one hand", [[0.4, { rs: 172, re: 4, ls: [20, 14], h: [10, 4], k: 30, a: -30, he: -20 }, { up: 0 }], [0.6, { hi: [0, 8], rs: 172, re: 4, ls: [20, 24], lh: [24, 4], rh: -6, k: 30, a: -30, he: -26 }, { up: 0 }]], { loop: 0.6 }],
  ["last_stand", "Beaten, but rising", [[0.5, { ...KNEEL, ch: 40, he: 34, rs: [40, 0], re: 0, ls: 40, le: 30 }], [0.8, { ...KNEEL, ch: 34, he: 26, rs: [40, 0], re: 0, ls: 40, le: 30 }], ...tremble({ ch: 26, he: 6, s: [10, 10], e: 40, ...crouch(30, 6) }, 0.7, 3), [0.5, { ch: -4, he: -4, s: [0, 14], e: 60, h: [4, 10], k: 8 }, { e: "out" }], [0.6, { ch: -6, he: -6, s: [0, 14], e: 62, h: [4, 10], k: 8 }]]],
]);

const GATHER = { ch: 14, he: 8, s: [-8, 24], e: 78, h: [32, 26], k: 64 };
const HOVER = { ch: -4, s: [-4, 26], e: 20, lh: 6, lk: 14, rh: 16, rk: 44, a: -46 };
const AIM = { ...LUNGE, ch: [6, 0, 28], he: [-4, 0, -26], rs: [90, -8], re: 2, rw: 78, ls: [-18, 20], le: 60 };
const VOLLEY = { ...WIDE, ch: [12, 0, 24], he: [0, 0, -20], rs: [92, -4], re: 2, rw: 74, ls: [20, 14], le: 110 };
const CUP_STANCE = { ...CUPPED, lh: [40, 12], lk: 60, rh: [-10, 24], rk: 44 };
const THRUST = { ...LUNGE, ...PALMS, ch: 16, he: -6 };
const TWO_FINGERS = { rs: [48, 26], re: [104, 0, -44], he: [6, 0, 0], ls: [0, 8], le: 8 };
group("epic", [
  ["power_up", "Power up", [[0.4, GATHER], ...tremble(GATHER, 1.6, 4), [0.25, SCREAM, { e: "out" }], ...tremble(SCREAM, 1.2, 4)], { out: 0.6, fx: [[0.4, "sound", RUMBLE], [0.4, "quake", 5, 1.6], [0.4, "sound", SPARK], ...boom(2.2, GOLD, 18), [2.3, "quake", 7, 1.2]] }],
  ["power_burst", "Burst of power", [[0.35, { ...crouch(46), ch: 44, he: 34, s: [36, -8], e: [96, 0, -80] }], [0.25, { ...crouch(50), ch: 48, he: 38, s: [36, -8], e: [100, 0, -84] }], [0.12, { ch: -26, he: -36, s: [-20, 78], e: [0, 14], h: [16, 28], k: 32 }, { e: "out" }], ...tremble({ ch: -26, he: -36, s: [-20, 78], e: [0, 14], h: [16, 28], k: 32 }, 0.9, 3)], { out: 0.6, fx: [...boom(0.7, FLASH, 26), [0.7, "quake", 8, 1.2]] }],
  ["aura_hold", "Hold the power in", [[0.4, GATHER], ...tremble(GATHER, 1.0, 3)], { loop: 0.1, fx: [[0.2, "sound", SPARK], [0.2, "quake", 4, 1.4]] }],
  ["break_limits", "Break your limits", [[0.5, { ...crouch(40), ch: 40, he: 34, s: [30, 0], e: [80, 0, -60] }], ...tremble({ ...crouch(40), ch: 40, he: 34, s: [30, 0], e: [80, 0, -60] }, 1.2, 5), [0.6, { ch: 20, he: 10, s: [0, 30], e: 60, h: 10, k: 40, a: -30 }, { up: 26 }], ...tremble({ ch: 20, he: 10, s: [0, 30], e: 60, h: 10, k: 40, a: -30 }, 0.8, 5, { up: 30 }), [0.12, { ch: -30, he: -40, s: [-20, 88], e: [0, 10], h: [0, 24], a: -40 }, { up: 44, e: "out" }], ...tremble({ ch: -30, he: -40, s: [-20, 88], e: [0, 10], h: [0, 24], a: -40 }, 1.2, 4, { up: 46 }), [0.8, { ch: -4, s: [-4, 18], e: 14, he: 10 }], [0.8, { ch: -8, he: -4, s: [-4, 20], e: 20, h: [0, 10] }]],
    { fx: [[0.5, "sound", RUMBLE], [0.5, "quake", 6, 2.4], [2.0, "sound", SPARK], [2.4, "flash", GOLD, 0.2], [2.8, "flash", GOLD, 0.2], ...boom(3.2, FLASH, 30), [3.3, "flash", GOLD, 1.0], [3.3, "quake", 10, 1.2], [4.6, "sound", THUD]] }],
  ["wave_cannon", "Two-handed wave", [[0.45, CUP_STANCE], ...tremble(CUP_STANCE, 1.4, 3), [0.12, THRUST, { e: "in" }], ...tremble(THRUST, 1.4, 3), [0.3, { ...THRUST, ch: 22, he: 6 }, { fwd: -14, e: "out" }]], { out: 0.6, fx: [[0.45, "sound", SPARK], [0.45, "quake", 4, 1.4], [1.1, "flash", SKY, 0.2], [1.5, "flash", SKY, 0.2], ...boom(2.0, SKY, 22), [2.1, "quake", 8, 1.4], [2.3, "flash", SKY, 0.8]] }],
  ["wave_cannon_air", "Two-handed wave from the sky", [[0.4, { ...crouch(40), ch: 20, s: [-30, 10] }], [0.5, { ...CUPPED, h: [20, 8], k: 50, a: -30 }, { up: 110, e: "out" }], ...tremble({ ...CUPPED, h: [20, 8], k: 50, a: -30 }, 1.0, 3, { up: 114 }), [0.12, { hi: 30, ch: 14, he: -10, s: [70, -4], e: [4, 0, -4], w: 70, h: [-4, 6], k: 30, a: -40 }, { up: 114, e: "in" }], ...tremble({ hi: 30, ch: 14, he: -10, s: [70, -4], e: [4, 0, -4], w: 70, h: [-4, 6], k: 30, a: -40 }, 1.2, 3, { up: 120, fwd: -10 }), [0.5, { ...crouch(34), ch: 16, s: [10, 30] }, { e: "in" }]], { fx: [[0.45, "sound", GUST], [0.9, "sound", SPARK], [1.4, "flash", SKY, 0.2], ...boom(2.0, SKY, 26), [2.1, "quake", 9, 1.3]] }],
  ["palm_blast", "One-handed blast", [[0.3, { ...LUNGE, ch: [4, 0, -40], he: [0, 0, 36], rs: [-24, 20], re: 96, ls: [60, 10], le: 30 }], ...tremble({ ...LUNGE, ch: [4, 0, -40], he: [0, 0, 36], rs: [-24, 20], re: 96, ls: [60, 10], le: 30 }, 0.5, 2), [0.1, AIM, { e: "in" }], ...tremble(AIM, 0.6, 3)], { fx: [[0.3, "sound", SPARK], ...boom(0.9, GOLD, 14)] }],
  ["rapid_volley", "Volley of blasts", [[0.25, VOLLEY], ...Array.from({ length: 11 }, (_, i) => [0.1, i % 2 ? VOLLEY : mirrored(VOLLEY), { e: "linear" }])], { loop: 0.1, fx: [0.25, 0.45, 0.65, 0.85, 1.05, 1.25].flatMap((t, i) => [[t, "flash", i % 2 ? GOLD : SKY, 0.15], [t, "shake", 7, 0.2], [t, "sound", i % 2 ? SPARK : BOOM]]) }],
  ["finger_beam", "Beam from a fingertip", [[0.5, { rs: [88, 6], re: 2, ch: [0, 0, 26], he: [4, 0, -26], ls: [-6, 6], le: 10 }], [0.8, { rs: [90, 6], re: 2, ch: [0, 0, 28], he: [6, 0, -28], ls: [-6, 6], le: 10 }], [0.06, { rs: [98, 6], re: 8, ch: [-6, 0, 28], he: [0, 0, -28], ls: [-6, 6], le: 10 }, { e: "out" }], [0.5, { rs: [90, 6], re: 2, ch: [0, 0, 28], he: [6, 0, -28], ls: [-6, 6], le: 10 }]], { fx: [[0.6, "sound", RISE], [1.3, "flash", VIOLET, 0.35], [1.3, "shake", 10, 0.5], [1.3, "sound", BOOM]] }],
  ["blinding_flash", "Blinding flash", [[0.3, { s: [58, 26], e: [96, 0, -46], ch: 10, he: 10, ...WIDE }], [0.3, { s: [60, 26], e: [98, 0, -46], ch: 14, he: 12, ...WIDE }], [0.1, { s: [58, 44], e: [98, 0, -24], ch: -10, he: -16, ...WIDE }, { e: "out" }], [0.7, { s: [58, 44], e: [98, 0, -24], ch: -10, he: -16, ...WIDE }]], { fx: [[0.65, "flash", FLASH, 1.6], [0.65, "sound", RISE]] }],
  ["crossed_beam", "Crossed-arms beam", [[0.3, { ...WIDE, s: [0, 100], e: [0, 20], ch: -8 }], [0.25, { ...WIDE, ls: [70, -10], le: [40, 0, -40], rs: [70, -10], re: [44, 0, -40], ch: 10, he: 4 }, { e: "in" }], ...tremble({ ...WIDE, ls: [70, -10], le: [40, 0, -40], rs: [70, -10], re: [44, 0, -40], ch: 10, he: 4 }, 0.8, 3), [0.1, { ...LUNGE, s: [90, -8], e: [4, 0, -8], w: 40, ch: 18, he: -4 }, { e: "in" }], ...tremble({ ...LUNGE, s: [90, -8], e: [4, 0, -8], w: 40, ch: 18, he: -4 }, 0.9, 4)], { fx: [[0.55, "sound", CLANG], [0.6, "quake", 4, 0.8], ...boom(1.45, GOLD, 24)] }],
  ["both_sides", "Blast to both sides", [[0.35, { ...WIDE, s: [20, 0], e: [80, 0, -80], ch: 14, he: 14 }], ...tremble({ ...WIDE, s: [20, 0], e: [80, 0, -80], ch: 14, he: 14 }, 0.5, 3), [0.1, { ...WIDE, s: [0, 90], w: [0, 60], ch: -8, he: -8 }, { e: "in" }], ...tremble({ ...WIDE, s: [0, 90], w: [0, 60], ch: -8, he: -8 }, 0.9, 3)], { fx: [[0.35, "sound", SPARK], ...boom(0.95, EMBER, 22)] }],
  ["cutting_disc", "Cutting disc", [[0.4, { rs: [0, 172], re: 0, rw: [0, 40], ch: -6, he: -26, ls: [10, 20], le: 40 }], ...tremble({ rs: [0, 172], re: 0, rw: [0, 40], ch: -6, he: -26, ls: [10, 20], le: 40 }, 0.8, 2), [0.2, { ch: [-10, 0, -44], he: [0, 0, 40], rs: [120, 60, 20], re: 60, ls: 70, lh: 24, lk: 10, rh: -16, rk: 30 }], [0.12, { ...LUNGE, ch: [28, 0, 44], he: [0, 0, -36], rs: [76, -14], re: 6, ls: [-14, 16], le: 40 }, { e: "in" }], [0.5, { ...LUNGE, ch: [30, 0, 48], he: [0, 0, -38], rs: [60, -24], re: 8, ls: [-20, 16], le: 40 }]], { fx: [[0.4, "sound", RISE], [0.6, "flash", GOLD, 0.2], [1.5, "sound", SWISH], [1.9, "flash", GOLD, 0.3], [1.9, "sound", BOOM], [1.9, "shake", 12, 0.6]] }],
  ["great_orb", "Raise the great orb", [[0.6, { ...crouch(20), ch: 10, s: [20, 20] }], [0.7, { s: [176, 14], e: 0, w: -60, he: -36, ch: -10, h: [2, 4], k: 10, a: -40 }, { up: 90, e: "smooth" }], [1.2, { s: [174, 18], e: 0, w: -60, he: -40, ch: -13, h: [4, 4], k: 16, a: -40 }, { up: 100 }], [1.2, { s: [176, 26], e: 0, w: -60, he: -42, ch: -16, h: [2, 4], k: 10, a: -40 }, { up: 112 }], [0.35, { s: [184, 20], e: 30, w: -60, he: -30, ch: -30, h: [-14, 4], k: 40, a: -40 }, { up: 116 }], [0.18, { hi: 24, ch: 34, he: -20, s: [96, 6], e: 0, w: 60, h: [-10, 4], k: 20, a: -40 }, { up: 108, e: "in" }], ...tremble({ hi: 24, ch: 34, he: -20, s: [96, 6], e: 0, w: 60, h: [-10, 4], k: 20, a: -40 }, 1.0, 3, { up: 108 }), [0.7, { ...crouch(24), ch: 10, s: [10, 20] }, { e: "in" }]],
    { fx: [[0.6, "sound", GUST], [1.3, "sound", GLOW], [1.3, "quake", 3, 2.4], [2.0, "flash", SKY, 0.3], [2.8, "flash", SKY, 0.3], [3.6, "flash", SKY, 0.3], ...boom(4.4, FLASH, 34), [4.5, "flash", SKY, 1.4], [4.5, "quake", 12, 1.6]] }],
  ["ground_burst", "Punch the ground", [[0.3, { ...crouch(30), ch: [-10, 0, -24], rs: [160, 20], re: 70, ls: 30, le: 40 }], [0.14, { lh: 74, lk: 100, rh: [-6, 16], rk: 96, ra: -20, ch: [58, 0, 14], he: -20, rs: [66, -6], re: 0, ls: [-20, 30], le: 30 }, { e: "in" }], [0.9, { lh: 74, lk: 100, rh: [-6, 16], rk: 96, ra: -20, ch: [60, 0, 14], he: -16, rs: [66, -6], re: 0, ls: [-20, 30], le: 30 }]], { out: 0.6, fx: [...boom(0.45, EMBER, 28), [0.45, "quake", 12, 1.4]] }],
  ["shock_clap", "Thunder clap", [[0.35, { ...WIDE, s: [20, 100], e: 0, ch: -16, he: -8 }], [0.1, { ...WIDE, s: [84, -10], e: [2, 0, -14], ch: 22, he: 0 }, { e: "in" }], ...tremble({ ...WIDE, s: [84, -10], e: [2, 0, -14], ch: 22, he: 0 }, 0.7, 3)], { fx: [...boom(0.45, FLASH, 24)] }],
  ["call_storm", "Call down the storm", [[0.5, { ...crouch(16), ch: 14, he: 14, s: [20, 10], e: 40 }], [0.4, { s: [10, 150], e: [0, 10], w: [0, 30], ch: -14, he: -34, h: [0, 12] }, { e: "out" }], ...tremble({ s: [10, 150], e: [0, 10], w: [0, 30], ch: -14, he: -34, h: [0, 12] }, 1.4, 2), [0.16, { ...WIDE, s: [60, 20], e: 4, ch: 28, he: -8 }, { e: "in" }], [0.8, { ...WIDE, s: [56, 20], e: 4, ch: 30, he: -8 }]], { fx: [[0.6, "sound", GUST], [1.0, "flash", FLASH, 0.15], [1.4, "flash", FLASH, 0.15], [1.7, "sound", RUMBLE], ...boom(2.45, VIOLET, 26)] }],
  ["sweep_beam", "Sweep a beam across", [[0.3, { ...WIDE, ch: [6, 0, 60], he: 0, rs: [90, 0], re: 2, rw: 74, ls: [30, 0], le: [90, 0, -50] }], [0.9, { ...WIDE, ch: [6, 0, -60], he: 0, rs: [90, 0], re: 2, rw: 74, ls: [30, 0], le: [90, 0, -50] }, { e: "linear" }], [0.4, { ...WIDE, ch: [6, 0, -64], he: [0, 0, 20], rs: [90, 0], re: 2, rw: 74, ls: [30, 0], le: [90, 0, -50] }]], { fx: [[0.3, "sound", SPARK], [0.3, "flash", EMBER, 0.3], [0.3, "shake", 8, 0.9], [0.7, "sound", BOOM], [1.1, "sound", BOOM], [1.4, "flash", EMBER, 0.5], [1.4, "sound", BOOM], [1.4, "shake", 18, 0.8]] }],
  ["take_off", "Take off", [[0.35, { ...crouch(56), ch: 30, he: -10, s: [30, 20], e: 20 }], [0.25, { ...crouch(60), ch: 34, he: -10, s: [30, 20], e: 20 }], [0.3, { s: [172, 6], e: 0, he: -26, h: [-4, 2], a: -50 }, { up: 260, e: "in" }], [0.4, { s: [172, 6], e: 0, he: -26, h: [-4, 2], a: -50 }, { up: 900, e: "linear" }]], { out: 0, hold: true, fx: [[0.6, "sound", GUST], [0.6, "quake", 7, 0.8], [0.6, "flash", FLASH, 0.3], [0.6, "sound", BOOM]] }],
  ["hover", "Hover", [[0.6, HOVER, { up: 26 }], [1.0, { ...HOVER, ch: -7, s: [-4, 32], rh: 22, rk: 52 }, { up: 36 }]], { loop: 1.0, out: 0.6 }],
  ["hover_crossed", "Hover, arms crossed", [[0.6, { ...CROSSED, ch: -8, he: 10, a: -50 }, { up: 34 }], [1.2, { ...CROSSED, ch: -11, he: 12, a: -50 }, { up: 44 }]], { loop: 1.2, out: 0.6 }],
  ["fly_ahead", "Fly ahead", [[0.3, { ...crouch(44), ch: 30, s: [-30, 14] }], [0.35, FLY, { up: 60, fwd: 60, e: "out" }], [0.8, { ...FLY, hi: [78, 6] }, { up: 72, fwd: 420, e: "linear" }], [0.8, { ...FLY, hi: [78, -6] }, { up: 60, fwd: 780, e: "linear" }], [0.35, { ch: -10, s: [20, 60], h: [40, 6], k: 50, a: -20 }, { up: 34, fwd: 880, e: "out" }], [0.3, { ...crouch(34), ch: 16, s: [10, 30] }, { fwd: 890, e: "in" }]], { fx: [[0.35, "sound", GUST], [0.35, "shake", 6, 0.4]] }],
  ["air_dash", "Dash like lightning", [[0.2, { ...LUNGE, ch: 34, he: -20, s: [-40, 10], e: 60 }], [0.15, { hi: 40, ch: 14, he: -44, s: [-50, 14], e: 10, lh: 50, lk: 40, rh: -30, rk: 20, a: -40 }, { up: 6, fwd: 300, e: "out" }], [0.25, { ...GUARD, ...LUNGE, ch: -8 }, { fwd: 360, e: "out" }], [0.4, GUARD]], { fx: [[0.2, "sound", CUT], [0.2, "flash", FLASH, 0.15], [0.2, "sound", GUST]] }],
  ["blink_away", "Vanish and reappear", [[0.35, TWO_FINGERS], [0.4, { ...TWO_FINGERS, he: 10 }], [0.05, { ...TWO_FINGERS, he: 10 }, { fwd: 300, e: "step" }], [0.6, { ...TWO_FINGERS, he: 4 }]], { fx: [[0.75, "sound", CUT], [0.8, "flash", FLASH, 0.15]] }],
  ["blink_strike", "Vanish, then strike from behind", [[0.25, GUARD], [0.25, { ...GUARD, ...crouch(30) }], [0.05, { ...GUARD, rh: 70, rk: 100, a: -20 }, { up: 40, fwd: 220, spin: 180, e: "step" }], [0.14, { ...GUARD, ch: [0, -40, 20], rh: [30, 96], rk: 0, a: -30 }, { up: 38, spin: 300, e: "out" }], [0.25, { ...GUARD, ch: [0, -40, 20], rh: [30, 96], rk: 0, a: -30 }, { up: 34, spin: 340 }], [0.25, { ...GUARD, ...crouch(30) }, { spin: 540, e: "in" }], [0.35, GUARD]], { fx: [[0.5, "sound", CUT], ...boom(0.7, FLASH, 16)] }],
  ["shadow_dodge", "Dodge faster than sight", [[0.2, { ch: 4, s: [0, 8], he: 0 }], ...[34, -34, 46, -46, 24, 0].map((l) => [0.12, { ch: [6, l > 0 ? 14 : l < 0 ? -14 : 0], s: [4, 14], e: 14, h: [6, 8], k: 12 }, { left: l, e: "step" }]), [0.5, { ...CROSSED, ch: -8, he: [-6, 0, 0] }]], { fx: [0.3, 0.45, 0.55, 0.7, 0.8].map((t) => [t, "sound", CUT]) }],
  ["fist_flurry", "Flurry of fists", [[0.2, GUARD], ...Array.from({ length: 13 }, (_, i) => { const st = { ...LUNGE, ch: [16, 0, 34], he: [0, 0, -30], rs: [92 - (i % 3) * 9, -8 + (i % 4) * 5], re: 2, ls: [10, 16], le: 110 }; return [0.08, i % 2 ? { ...mirrored(st), ...LUNGE } : st, { e: "linear" }]; }), [0.2, { ...LUNGE, ch: [0, 0, -46], he: [0, 0, 40], rs: [-40, 14], re: 104, ls: [60, 0], le: 30 }], [0.1, { ...LUNGE, ch: [28, 0, 52], he: [0, 0, -46], rs: [96, -12], re: 0, ls: [-20, 14], le: 90 }, { fwd: 34, e: "in" }], [0.45, { ...LUNGE, ch: [28, 0, 52], he: [0, 0, -46], rs: [96, -12], re: 0, ls: [-20, 14], le: 90 }]], { fx: [...[0.3, 0.45, 0.6, 0.75, 0.9, 1.05, 1.2].flatMap((t) => [[t, "sound", THUD], [t, "shake", 4, 0.15]]), ...boom(1.55, FLASH, 20)] }],
  ["kick_storm", "Storm of kicks", [[0.25, { ...GUARD, rh: 70, rk: 100, ch: -10 }], ...Array.from({ length: 10 }, (_, i) => [0.09, i % 2 ? { ...GUARD, rh: 70, rk: 96, ch: -14, lh: 0, lk: 10 } : { ...GUARD, rh: [84 + (i % 3) * 14, (i % 4) * 6], rk: 2, ra: 20, ch: -24, lh: -4, lk: 8 }, { e: "linear" }]), [0.3, { ch: [-4, -44], s: [20, 50], e: 50, rh: [10, 100], rk: 0, ra: -40 }, { spin: 360, e: "in" }], [0.3, { ch: [-4, -40], s: [20, 50], e: 50, rh: [10, 90], rk: 6, ra: -40 }, { spin: 380 }], [0.25, GUARD, { spin: 360 }]], { fx: [...[0.35, 0.5, 0.7, 0.9, 1.05].flatMap((t) => [[t, "sound", THUD], [t, "shake", 4, 0.15]]), ...boom(1.45, FLASH, 16)] }],
  ["rising_fist", "Rising fist", [[0.3, { ...crouch(56), ch: [30, 0, -36], rs: [-20, 8], re: 80, ls: [50, 6], le: 100 }], [0.15, { ch: [-14, 0, 30], he: -26, rs: [172, -4], re: 4, ls: [10, 10], le: 100, lh: 60, lk: 90, rh: -10, a: -40 }, { up: 60, e: "out" }], [0.4, { ch: [-14, 0, 30], he: -26, rs: [174, -4], re: 4, ls: [10, 10], le: 100, lh: 60, lk: 90, rh: -10, a: -40 }, { up: 150, spin: 720, e: "out" }], [0.45, { ...crouch(40), ch: 20, s: [20, 40] }, { spin: 720, e: "in" }], [0.3, GUARD]], { fx: [...boom(0.4, EMBER, 16), [0.45, "sound", GUST], [1.3, "sound", THUD]] }],
  ["meteor_drop", "Drop like a meteor", [[0.35, { ...crouch(50), ch: 26, s: [-40, 10] }], [0.4, { s: [150, 30], he: -20, h: [30, 4], k: 70, a: -20 }, { up: 260, fwd: 60, e: "out" }], [0.35, { ch: 20, s: [-20, 60], h: [60, 4], k: 90, a: -20 }, { up: 280, fwd: 90, flip: 360 }], [0.2, { hi: -24, ch: 10, he: 10, s: [30, 70], rh: 24, rk: 0, lh: 60, lk: 110, a: -40 }, { up: 16, fwd: 190, flip: 360, e: "in" }], [0.08, { ...crouch(60, 14), ch: 34, he: -20, s: [10, 70], e: 10 }, { fwd: 200, e: "in" }], [0.9, { ...crouch(58, 14), ch: 32, he: -18, s: [10, 60], e: 10 }]], { out: 0.6, fx: [[0.4, "sound", GUST], [1.1, "sound", SWISH], ...boom(1.35, FLASH, 34), [1.35, "quake", 14, 1.6]] }],
  ["hammer_fists", "Both fists down", [[0.3, { ...crouch(40), ch: 20, s: [-20, 8] }], [0.25, { s: [176, 0], e: [40, 0, -10], ch: -26, he: -10, h: [-10, 8], k: 50, a: -30 }, { up: 70, fwd: 40, e: "out" }], [0.2, { s: [178, 0], e: [50, 0, -10], ch: -30, he: -8, h: [-14, 8], k: 60, a: -30 }, { up: 74, fwd: 46 }], [0.1, { s: [60, 0], e: [6, 0, -12], ch: 46, he: -10, h: [40, 8], k: 50, a: -20 }, { up: 60, fwd: 56, e: "in" }], [0.35, { ...crouch(36), ch: 30, s: [40, 10], e: 10 }, { fwd: 60, e: "in" }], [0.3, GUARD]], { fx: boom(0.85, FLASH, 20) }],
  ["flying_kick", "Flying kick", [[0.25, { ...crouch(48), ch: 26, s: [-40, 10] }], [0.2, { hi: -20, ch: 10, s: [10, 40], e: 50, rh: 60, rk: 80, lh: 60, lk: 110, a: -20 }, { up: 40, fwd: 60, e: "out" }], [0.35, { hi: -46, ch: 26, he: 20, s: [10, 46], e: 40, rh: 50, rk: 0, ra: 40, lh: 60, lk: 116, la: 0 }, { up: 34, fwd: 300, e: "linear" }], [0.15, { ...crouch(40), ch: 20, s: [20, 40] }, { fwd: 330, e: "out" }], [0.3, GUARD, { fwd: 336 }]], { fx: [[0.3, "sound", GUST], ...boom(0.75, FLASH, 18)] }],
  ["swat_blasts", "Swat blasts away", [[0.2, GUARD], [0.12, { ...WIDE, ch: [6, 0, -30], he: [0, 0, 20], rs: [80, 60], re: [20, 0, 20], ls: [20, 10], le: 90 }, { e: "out" }], [0.18, { ...WIDE, ch: [6, 0, 30], he: [0, 0, -20], ls: [80, 60], le: [20, 0, 20], rs: [20, 10], re: 90 }, { e: "out" }], [0.18, { ...WIDE, ch: [6, 0, -30], he: [0, 0, 20], rs: [120, 60], re: [20, 0, 20], ls: [20, 10], le: 90 }, { e: "out" }], [0.35, { ...WIDE, ch: -4, he: -6, s: [0, 12], e: 20 }]], { fx: [0.3, 0.5, 0.65].flatMap((t) => [[t, "sound", CLANG], [t, "flash", GOLD, 0.15], [t, "shake", 6, 0.2]]) }],
  ["take_the_blast", "Hold off a blast", [[0.15, { ...LUNGE, ls: [66, -6], le: [80, 0, -46], rs: [66, -6], re: [86, 0, -46], ch: 20, he: 16 }, { e: "out" }], ...tremble({ ...LUNGE, ls: [66, -6], le: [80, 0, -46], rs: [66, -6], re: [86, 0, -46], ch: 20, he: 16 }, 0.5, 4, { fwd: -30 }), ...tremble({ ...LUNGE, ls: [66, -6], le: [80, 0, -46], rs: [66, -6], re: [86, 0, -46], ch: 24, he: 16 }, 0.6, 5, { fwd: -80 }), [0.14, { ...WIDE, s: [0, 96], e: 10, ch: -14, he: -10 }, { e: "out" }], [0.5, { ...WIDE, s: [-6, 60], e: 20, ch: 4, he: 0 }]], { fx: [[0.15, "flash", SKY, 0.3], [0.15, "shake", 10, 1.1], [0.15, "sound", RUMBLE], ...boom(1.35, FLASH, 20)] }],
  ["beam_struggle", "Struggle against a beam", [[0.3, THRUST], ...tremble(THRUST, 0.6, 5), ...tremble({ ...THRUST, ch: 30, he: 0, lh: [58, 4], lk: 70 }, 0.6, 5, { fwd: -14 })], { loop: 0.4, fx: [[0.3, "quake", 7, 1.6], [0.3, "sound", RUMBLE], [0.5, "flash", SKY, 0.2], [0.9, "flash", EMBER, 0.2], [1.3, "flash", SKY, 0.2]] }],
  ["drain_energy", "Gather light from all around", [[0.6, { s: [20, 100], e: [0, 20], ch: -10, he: -20, h: [0, 10] }], [0.9, { s: [30, 90], e: [10, 30], ch: -14, he: -26, h: [0, 10] }], [0.6, { s: [56, 6], e: [60, 0, -50], ch: 10, he: 18, ...crouch(12, 8) }], ...tremble({ s: [56, 6], e: [60, 0, -50], ch: 10, he: 18, ...crouch(12, 8) }, 0.8, 2)], { fx: [[0.5, "sound", GLOW], [0.6, "flash", SKY, 0.3], [1.1, "flash", SKY, 0.3], [1.6, "flash", SKY, 0.4], [2.1, "sound", SPARK]] }],
  ["heal_others", "Healing hands", [[0.5, { ...KNEEL, ch: 16, he: 14, s: [58, 0], e: [10, 0, -10], w: 50 }], [0.8, { ...KNEEL, ch: 18, he: 16, s: [60, 0], e: [10, 0, -10], w: 50 }]], { loop: 0.8, out: 0.6, fx: [[0.5, "sound", GLOW], [0.6, "flash", [170, 255, 190], 0.8]] }],
  ["hero_landing", "Hero's landing", [[0.01, { hi: 10, s: [10, 60], h: [30, 6], k: 60, a: -30 }, { up: 320, e: "step" }], [0.35, { hi: 6, s: [20, 80], h: [20, 6], k: 40, a: -20 }, { up: 40, e: "in" }], [0.08, { lh: 74, lk: 100, rh: [-6, 16], rk: 96, ra: -20, ch: [50, 0, 10], he: 20, rs: [66, -6], re: 0, ls: [-30, 60], le: 0 }, { e: "in" }], [0.8, { lh: 74, lk: 100, rh: [-6, 16], rk: 96, ra: -20, ch: [52, 0, 10], he: 24, rs: [66, -6], re: 0, ls: [-34, 66], le: 0 }], [0.4, { lh: 74, lk: 100, rh: [-6, 16], rk: 96, ra: -20, ch: [44, 0, 10], he: -34, rs: [60, -6], re: 0, ls: [-34, 60], le: 0 }], [0.6, { ch: -8, s: [-4, 14], e: 24, h: [0, 10] }]], { fx: [...boom(0.45, FLASH, 24), [0.45, "quake", 10, 1]] }],
  ["from_the_crater", "Rise from the crater", [[0.01, BACK, { up: -34, e: "step" }], [0.6, { ...BACK, he: 20 }, { up: -34 }], ...tremble({ ...BACK, he: 20 }, 0.6, 3, { up: -34 }), [0.7, { hi: -10, ch: -10, he: 20, s: [-10, 30], e: 10, a: -40 }, { up: 30 }], [0.9, { ch: -8, he: 10, s: [-6, 24], e: 40, a: -40 }, { up: 40 }], [0.6, { ch: -6, he: -4, s: [-4, 18], e: 60, h: [2, 12] }]], { fx: [[0.5, "sound", RUMBLE], [0.5, "quake", 6, 1.6], [1.3, "flash", GOLD, 0.6], [1.3, "sound", SPARK]] }],
  ["wing_out", "Unfurl, high above", [[0.6, { ch: 30, he: 30, s: [40, -6], e: [90, 0, -80], h: [50, 0], k: 90, a: -30 }, { up: 60 }], [0.5, { ch: 34, he: 34, s: [40, -6], e: [94, 0, -84], h: [56, 0], k: 100, a: -30 }, { up: 70 }], [0.18, { ch: -24, he: -28, s: [-14, 104], e: [0, 10], h: [0, 8], a: -46 }, { up: 84, e: "out" }], [1.2, { ch: -18, he: -14, s: [-14, 92], e: [0, 4], h: [0, 6], a: -46 }, { up: 92 }]], { out: 0.8, fx: [[0.3, "sound", GUST], ...boom(1.1, FLASH, 14), [1.2, "sound", GLOW]] }],
]);

// ------------------------------------------------------------------------------------------------- as the rig's keys
const T = (n) => Math.round(n * 20) / 20;
const madeKeys = new Map();
/** A move's keys (a pose clip's: rig.js, poseAt and travelAt), going round `times` times if it's one that does */
export function keysOf(m, times = 1) {
  times = m.loop === undefined ? 1 : Math.max(1, Math.round(times));
  const id = `${m.id}/${times}`;
  if (madeKeys.has(id)) return madeKeys.get(id);
  let go = { fwd: 0, left: 0, spin: 0, flip: 0 };
  const steps = m.steps.map(([secs, st, o = {}]) => {
    go = { ...go };
    for (const k of Object.keys(go)) if (o[k] !== undefined) go[k] = o[k];
    const bends = bendsFrom(st, o.up === undefined);
    const up = o.up === undefined ? Math.round(floorOf(flipped(bends, go.flip)) * 10) / 10 : o.up;
    return { secs, bends, ease: o.e, ...go, up };
  });
  // An angle goes the shorter way to the next key: one that swings half round or more the other way (arms from behind
  // the back to overhead, by the front) goes by a key of its own, half way
  const HALF = { smooth: ["in", "out"], linear: ["linear", "linear"], in: ["in", "linear"], out: ["linear", "out"] };
  let before = {};
  const ways = [];
  for (const s of steps) {
    const far = s.ease !== "step" && Object.keys({ ...before.bends, ...s.bends }).some((j) => bendOf(s.bends, j)
      .some((n, i) => Math.abs(n - bendOf(before.bends, j)[i]) >= 175));
    if (far) {
      const [first, then] = HALF[s.ease || "smooth"];
      const mid = { secs: s.secs / 2, ease: first, bends: {} };
      for (const j of new Set([...Object.keys(before.bends || {}), ...Object.keys(s.bends)])) {
        mid.bends[j] = bendOf(before.bends, j).map((n, i) => (n + bendOf(s.bends, j)[i]) / 2);
      }
      for (const k of ["fwd", "left", "spin", "flip", "up"]) mid[k] = ((before[k] || 0) + s[k]) / 2;
      ways.push(mid, { ...s, secs: s.secs / 2, ease: then });
    } else ways.push(s);
    before = s;
  }
  const keys = [{ at: 0, bends: {} }];
  let t = 0;
  const put = (s, base = { fwd: 0, left: 0, spin: 0, flip: 0 }) => {
    t += Math.max(0.05, s.secs);
    const key = { at: Math.max(T(t), T(keys[keys.length - 1].at + 0.05)), bends: asKey(s.bends) };
    t = Math.max(t, key.at);
    if (s.ease) key.ease = s.ease;
    const move = [s.left + base.left, s.up, s.fwd + base.fwd];
    if (move.some((n) => Math.abs(n) > 0.05)) key.move = move;
    if (s.spin + base.spin) key.spin = s.spin + base.spin;
    if (s.flip + base.flip) key.flip = s.flip + base.flip;
    keys.push(key);
  };
  put(ways[0]);
  if (m.loop === undefined) ways.slice(1).forEach((s) => put(s));
  else {
    const first = ways[0], last = ways[ways.length - 1];
    const base = { fwd: 0, left: 0, spin: 0, flip: 0 };
    for (let k = 0; k < times; k++) {
      ways.slice(1).forEach((s) => put(s, base));
      // (once round: what it turned stays turned, where it went it's gone; a sway comes back)
      base.spin += last.spin - first.spin;
      base.flip += last.flip - first.flip;
      put({ ...first, secs: m.loop, ease: undefined }, base);
    }
  }
  if (m.out !== 0) {
    const end = keys[keys.length - 1];
    const key = { at: T(end.at + (m.out || 0.4)), bends: {} };
    const move = [(end.move || [0])[0], 0, (end.move || [0, 0, 0])[2]];
    if (move.some((n) => n)) key.move = move;
    if (end.spin) key.spin = end.spin;
    if (end.flip) key.flip = Math.round(end.flip / 360) * 360 || undefined;
    if (!key.flip) delete key.flip;
    keys.push(key);
  }
  madeKeys.set(id, keys);
  return keys;
}

export const MOVES = LIST;
export const moveOf = (id) => LIST.find((m) => m.id === id) || null;

// A move as someone does it over and over where they stand (a person's "act"): once round what goes round, or the whole
// of what doesn't and a rest after it. Where it would take them (forward, to a side) they don't go
const BREATH = 1.2;
// How far a look comes down where the mannequin does: by its legs' length to the mannequin's (sat, its own are as short)
const COMES_DOWN = { man: 0.95, woman: 0.5, child: 0.5, old_woman: 0.2, goron: 0.4, zora: 1, deku: 0.55, scholar: 0.2 };
export function actOf(m, look = "man") {
  let keys = keysOf(m, 3), seconds = keys[keys.length - 1].at + BREATH;
  if (m.loop !== undefined) {
    const round = secondsOf(m, 2) - secondsOf(m, 1), same = (a, b) => Math.abs(a - b) < 0.03;
    // (from the first stance that comes round again)
    const alike = (a, b) => JSON.stringify(a.bends) === JSON.stringify(b.bends);
    const k = keys.findIndex((a) => a.at > 0 && keys.some((b) => same(b.at, a.at + round) && alike(a, b)));
    const first = keys[Math.max(0, k)], turned = (n) => Math.trunc((n || 0) / 360) * 360;
    seconds = round;
    keys = keys.filter((x) => x.at >= first.at && x.at < first.at + round - 0.03 || same(x.at, first.at + round))
      .map((x) => ({ ...x, at: x.at - first.at, spin: (x.spin || 0) - turned(first.spin),
                     flip: (x.flip || 0) - turned(first.flip) }));
  }
  const up = (move) => (move ? Math.round(move[1] * (move[1] < 0 ? COMES_DOWN[look] ?? 1 : 1) * 10) / 10 : 0);
  keys = keys.map(({ at, bends, ease, move, spin, flip }) => ({ at: T(at), bends, ...(ease ? { ease } : {}),
    ...(up(move) ? { move: [0, up(move), 0] } : {}), ...(spin ? { spin } : {}),
    ...(flip ? { flip } : {}) }));
  seconds = Math.max(T(seconds), keys[keys.length - 1].at);
  return { name: m.id, seconds, keys, exact: true };
}
export const secondsOf = (m, times = 1) => keysOf(m, times).at(-1).at;
// How many times round a move goes to last about `secs` (at least once)
export const timesFor = (m, secs) => {
  if (m.loop === undefined) return 1;
  const one = secondsOf(m, 1), round = secondsOf(m, 2) - one;
  return Math.max(1, Math.round((secs - one) / round) + 1);
};

// How many times round a clip's keys go, for a move it's still as it came
export function timesOf(m, keys) {
  for (let n = 1; n <= TIMES_MAX; n++) {
    const len = keysOf(m, n).length;
    if (len === keys.length) return n;
    if (len > keys.length || m.loop === undefined) break;
  }
  return 1;
}
export const TIMES_MAX = 40;

const FX_ROUNDS = 4;  // the times round a move's effects go with it at most
// What a move brings with it on the Screen and Sound tracks, as clips from `at`: [{kind, clip}]
export function effectsOf(m, at, times = 1) {
  const when = (t) => Math.round((at + t) * 20) / 20;
  const round = m.loop === undefined ? 0 : secondsOf(m, 2) - secondsOf(m, 1);
  const all = [];
  for (let n = 0; n < Math.min(m.loop === undefined ? 1 : times, FX_ROUNDS); n++) {
    for (const [t, ...what] of m.fx || []) all.push([t + n * round, ...what]);
  }
  return all.map(([t, what, a, b]) => (what === "sound" ? { kind: "sound", clip: { at: when(t), seconds: 0,
    do: "sound", sound: a } } : { kind: "screen", clip: what === "flash" ? { at: when(t), seconds: b, do: "flash", color: a } :
    { at: when(t), seconds: b, do: what, strength: a } }));
}

// The moves a search finds: by their words, their group's and their name
export function findMoves(text) {
  const wants = String(text).trim().toLowerCase().split(/\s+/).filter(Boolean);
  return LIST.filter((m) => {
    const words = `${m.words} ${m.id.replace(/_/g, " ")} ${MOVE_GROUPS.find((g) => g[0] === m.group)[1]}`.toLowerCase();
    return wants.every((w) => words.includes(w));
  });
}
