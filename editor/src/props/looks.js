// What each of the game's own things (makerkit/parts/props.py's PROPS) looks like where it's put, as its own actor draws
// it: its parts (models/part.js), about its actor's place, or null for what's only in the air (the wind, the weather, a
// sound: art.js draws the maker's mark for each).
//
//   propParts(v)     the parts of a thing put, by its variant, size and colour
//   propSpin(v)      how far it turns a frame, in degrees (0: it doesn't)
//   propShaded(v)    whether it has a round shadow under it
//   propPace(v)      how it goes along its path: {speed (units a frame), rest (frames, at each end), turns (the way it
//                    goes), rolls (its radius)}, or null: it has none, or waits for what sets it off
//   propArt(v)       its picture's name, "prop:NAME" or "prop:NAME:size=large,...": what it looks like, said only where
//                    it isn't its first
//   propPicture(name)  what such a name's a picture of (models/icons.js: its parts, and the side it's seen from), or null
import { modelOf } from "../models/catalog.js";
import { fire, one, rupee } from "../models/part.js";
import { choiceOf, rowOf } from "./table.js";

const KEEP = "gameplay_keep/", DUNGEON = "gameplay_dangeon_keep/", FIELD = "gameplay_field_keep/";
// A model at its actor's own scale (one number, or [x, y, z]), where the actor draws it: `up`, or `at`, and its turn
function by(id, scale, look = null, { up = 0, at = null, turn = null } = {}) {
  const own = (modelOf(id) || {}).scale || 1;
  return one(id, look, at || (up ? [0, up, 0] : null), Array.isArray(scale) ? scale.map((s) => s / own) : scale / own, turn);
}
const flower = (gold, at) => by(KEEP + (gold ? "gGoldDekuFlowerIdleDL" : "gPinkDekuFlowerIdleDL"), 0.01, null, { at });
const env = (r, g, b) => ({ env: [r, g, b, 255] }), prim = (r, g, b) => ({ prim: [r, g, b, 255] });
const times = (n, make) => Array.from({ length: n }, (_, k) => make(k));
const ring = (n, far, make, from = 0) => times(n, (k) => {
  const a = from + (k * 2 * Math.PI) / n;
  return make([Math.sin(a) * far, 0, Math.cos(a) * far], k);
});

// (z_obj_hsblock.c's sEnvColors)
const HOOKED = { blue: env(60, 60, 120), sand: env(120, 100, 70), green: env(100, 150, 120), white: env(255, 255, 255) };
// (z_en_light.c's flames, each in its two colours)
const GLOWS = { orange: [[255, 200, 0], [255, 0, 0]], gold: [[255, 255, 170], [255, 50, 0]],
  yellow: [[255, 255, 170], [255, 255, 0]], lime: [[255, 255, 170], [100, 255, 0]], green: [[170, 255, 0], [0, 150, 0]],
  cyan: [[170, 255, 255], [0, 150, 255]], blue: [[0, 170, 255], [0, 0, 255]], violet: [[255, 170, 255], [100, 0, 255]],
  pink: [[255, 170, 255], [255, 0, 100]] };
const ROLLED = { stone: "goroiwa/@5C20", wood: "goroiwa/@3B40", snow: "goroiwa/@8B90" };
const snow = (scale, up) => [by(ROLLED.snow, scale, null, { up })];
const lift = (id, up = 0) => [by(id, 0.1, null, { up })];
const spikes = (n, make) => times(n, (k) => make((k - (n - 1) / 2) * 120));
const mine = (at) => [by("ny/@2068", 0.01, env(0, 0, 0), { at }), by("ny/@2188", 0.01, env(0, 0, 0), { at })];
const LINK_LONG = 12, END = 10;  // (z_obj_mine.c's: a link of its chain, and from the last to the mine's middle)
const chained = (v, way) => {
  const links = choiceOf(v, "chain");
  return [...times(links + 1, (k) => by("ny/@30", 0.01, null, { at: [0, way * LINK_LONG * k, 0], turn: [0, k * 90, 0] })),
          ...mine([0, way * (links * LINK_LONG + END), 0])];
};
const icicle = (hangs) => [by("icicle/gIcicleDL", 0.1, null, hangs ? { up: 120, turn: [180, 0, 0] } : {})];
const tree = (trunk, leaves, scale, look = null) => [by("wood02/" + trunk, scale), by("wood02/" + leaves, scale, look)];
const shrub = (id, scale) => [by("wood02/" + id, scale)];
const bush = (at) => by(FIELD + "gKusaBushType1DL", 0.4, null, { at });
const sprout = by.bind(null, "kusa/gKusaSproutDL", 0.4);
// (z_obj_mure2.c's sScatteredBushSpawnInfo: how far, and which way in the game's angles)
const PATCH = [[40, 0x0666], [40, 0x2CCC], [40, 0x5999], [40, -0x799A], [20, -0x4000], [80, 0x1333], [80, 0x4000],
  [80, 0x6CCC], [80, -0x6CCD], [80, -0x5334], [80, -0x399A], [60, -0x2000]];
const patch = () => PATCH.map(([far, a]) => bush([far * Math.cos(a * Math.PI / 32768), 0, -far * Math.sin(a * Math.PI / 32768)]));
const stones = (at) => by(FIELD + "gFieldSmallRockOpaDL", 0.1, null, { at: [at[0], 5.8, at[2]] });
const some = (n, make) => times(n, (k) => make([Math.sin(k * 2.4) * (14 + 9 * k), k, Math.cos(k * 2.4) * (14 + 9 * k)], k));
const swims = (n) => some(n, ([x, , z], k) => by(KEEP + "gameplay_keep_Skel_02F028", 0.01, null, { at: [x, 14 + 8 * (k % 3), z],
  turn: [0, k * 70, 0] }));
const flies = (n) => ring(n, 90, ([x, , z], k) => by("tanron4/gSeagullSkel", 0.01, { anim: k % 2 ? "Glide" : "Flap" },
  { at: [x * (1 + 0.3 * (k % 3)), 20 * (k % 4), z], turn: [0, k * 50, 0] }));
const grave = (id, scale) => [by("hakaisi/" + id, scale)];
const face = (what, scale, at) => by("obj_tokeidai/" + what, scale, null, { at });
const clock = (k) => [face("gClockTowerMinuteRingDL", k), face("gClockTowerClockCenterAndHandDL", k),
  face("gWallClockClockFaceDL", k), face("gClockTowerSunAndMoonPanelDL", k, [0, -1112 * k, -19.6 * k])];
const ladder = (rungs) => [by(`ladder/gWoodenLadder${rungs}RungDL`, 0.1)];

const LOOKS = {
  // To stand on and climb
  water_lily: () => lift("lotus/gLilyPadDL"),
  deku_lift: () => lift("obj_danpeilift/@180"),
  wooden_lift: () => lift("raillift/@4BF0"),
  flower_lift: (v) => [...lift(choiceOf(v, "variant") === "painted" ? "raillift/@71B8" : "raillift/@208"), flower(false)],
  bean_lift: () => lift("mamenoki/@2D0"),
  falling_lift: (v) => {
    const wide = choiceOf(v, "size") === "small" ? 0.05 : 0.1;
    return [by("d_lift/gDampeGraveBrownElevatorDL", [wide, 0.0556, wide])];
  },
  pirate_lift: () => lift("kaizoku_obj/gPirateLiftPlatformDL"),
  tower_block: () => lift("f40_obj/gStoneTowerBlockDL"),
  boat: () => lift("kaizoku_obj/@7630"),
  ice_floe: (v) => [by("driftice/@16A0", 0.0353774 * { small: 1, medium: 1.5, large: 2 }[choiceOf(v, "size")])],
  spinning_flowers: (v) => (choiceOf(v, "variant") === "spikes" ? lift("rotlift/gDekuMoonDungeonRotatingSpikesDL") : [
    ...lift("rotlift/gDekuMoonDungeonRotatingPlatformsDL"), flower(choiceOf(v, "variant") === "gold", [0, 38, 300]),
    flower(false, [0, 38, -300])]),
  water_jet: (v, deep = 0.1) => [by("hunsui/@220", [0.1, deep, 0.1], null, { up: 240 }), by("hunsui/@EC0", 0.1, null, { up: 240 })],
  lens_platform: () => lift("visiblock/gLensOfTruthPlatformDL"),
  ladder: (v) => ladder({ short: 12, medium: 16, tall: 20, tallest: 24 }[choiceOf(v, "size")]),
  hookshot_post: (v) => [by("d_hsblock/gHookshotPostDL", 0.1, HOOKED[choiceOf(v, "colour")])],
  hookshot_target: (v) => [by("d_hsblock/gHookshotTargetDL", 0.1, HOOKED[choiceOf(v, "colour")])],
  tree_stump: () => [by("hsstump/@3B8", 0.18)],
  deku_flower: (v) => [flower(choiceOf(v, "variant") === "gold")],
  // Traps
  boulder: (v) => {
    const scale = choiceOf(v, "size") === "small" ? 0.05 : 0.1;
    return [by(ROLLED[choiceOf(v, "variant")], scale, null, { up: 595 * scale })];
  },
  spiked_log: (v) => spikes({ short: 1, long: 2, longest: 4 }[choiceOf(v, "size")], (x) => by("spinyroll/@460", 0.1, null,
    { at: [x, 24, 0] })),
  spiked_post: (v) => times(choiceOf(v, "size") === "tall" ? 2 : 1, (k) => by("spinyroll/@460", 0.1, null,
    { up: 60 + 120 * k, turn: [0, 0, 90] })),
  blade_trap: (v) => [by("trap/@1400", choiceOf(v, "size") === "big" ? 0.2 : 0.1)],
  mine: () => mine([0, 32, 0]),
  hanging_mine: (v) => chained(v, -1),
  sea_mine: (v) => chained(v, 1),
  flame_jet: () => [by("fwall/@40", [0.135, 0.1, 0.135], { cloud: true, wears: { 8: 0x06003CA0 },
    prim: [255, 255, 0, 150], env: [255, 0, 0, 255] }, { at: [-7.4, 0, 0] })],
  fire_ring: (v) => {
    const wide = 0.0348 * { small: 1, medium: 2, large: 3 }[choiceOf(v, "size")];
    return [by(KEEP + "@2E510", [wide, 0.05, wide], { prim: [255, 220, 0, 255], env: [255, 0, 0, 0], flow: [[1, 0], [0, -15]] })];
  },
  flying_pot: () => [by(DUNGEON + "@17EA0", 0.197)],
  fire_eye: () => [by(DUNGEON + "gEyeSwitchSilverDL", 0.1, { faces: ["Eye switch silver open"] })],
  icicle: () => icicle(true),
  ice_spike: () => icicle(false),
  great_icicle: () => [by("bigicicle/@1D10", 0.09, null, { turn: [90, 0, 0] })],
  bumper: () => [by("boyo/@300", 0.1)],
  vortex: (v) => [by("stream/gWaterVortexDL", choiceOf(v, "size") === "small" ? [0.02, 0.01, 0.02] : 0.02,
    { flow: [[30, -20], [20, -20]] })],
  // To break, burn or melt
  barrel: () => [by("taru/gObjTaruBarrelDL", 0.1)],
  wooden_panel: (v) => [by("taru/gObjTaruBreakablePiratePanelDL", choiceOf(v, "size") === "wide" ? [0.2, 0.1, 0.1] : 0.1)],
  beehive: () => [by("comb/gBeehiveDL", 0.1)],
  flowerpot: () => [by("flowerpot/flower_pot", 0.1)],
  snowball: () => snow(0.025, 15),
  great_snowball: () => snow(0.1, 20),
  ice_block: (v) => [by(KEEP + "gEffIceFragment3DL", { small: 0.6, medium: 1, large: 1.8 }[choiceOf(v, "size")], env(0, 50, 100))],
  rock: () => [by("ishi/gSmallRockDL", 0.1, null, { up: 5.8 })],
  silver_boulder: () => [by(FIELD + "gFieldSilverBoulderDL", 0.4, prim(255, 255, 255), { up: 32 })],
  bronze_boulder: () => [by(FIELD + "gFieldSilverBoulderDL", 0.4, prim(255, 170, 130), { up: 32 })],
  brown_boulder: (v) => (choiceOf(v, "variant") === "flat" ? [by("bombiwa/@4560", 0.1), by("bombiwa/@4688", 0.1)] :
    [by("bombiwa/@9E0", 0.1)]),
  great_boulder: (v) => (choiceOf(v, "variant") === "wide" ? [by("bombiwa/@1700", 0.74)] :
    [by("bombiwa/@2F60", 0.067), by("bombiwa/@3110", 0.067)]),
  bomb_flower: () => [by("bombf/bomb_flower", 0.01)],
  sun_block: (v) => [by("lightblock/gSunBlockDL", choiceOf(v, "size") === "large" ? 0.1667 : 0.1)],
  web: (v) => [by(choiceOf(v, "variant") === "floor" ? "spdweb/@12F0" : "spdweb/@60", 0.1)],
  web_tent: (v) => [by(choiceOf(v, "variant") === "narrow" ? "spidertent/@1250" : "spidertent/@70", 1)],
  ivy: () => [by("dkjail_obj/gDkjailIvyDL", 0.1)],
  // To work
  sun_switch: () => [by("lightswitch/sun_switch", 0.1, env(155, 125, 255))],
  goron_switch: () => [by("goronswitch/@268", [0.07, 0.016, 0.07])],
  stone_switch: () => [by("f40_switch/stone_tower_s_floor_switch", 0.123)],
  armos_statue: () => [by("am/object_am_Skel_005948", 0.014, { anim: "Hop", frame: 0, play: "hold", env: [0, 0, 0, 0] })],
  stone_block: (v) => [choiceOf(v, "variant") === "faces" ? by(DUNGEON + "@1C228", 0.1, prim(255, 255, 255)) :
    by("secom_obj/@1A58", 0.1, prim(180, 150, 250))],
  ice_slider: () => [by(DUNGEON + "@182A8", 0.1, prim(255, 255, 255))],
  // What grows
  bush: () => [bush()],
  bushes: (v) => (choiceOf(v, "variant") === "ring" ? [bush(), ...ring(8, 80, bush)] : patch()),
  rock_ring: () => ring(8, 80, stones),
  grass: () => [sprout()],
  tree: (v) => ({ small: tree("@78D0", "@7968", 0.6), medium: tree("@78D0", "@7968", 1), large: tree("@78D0", "@7968", 1.5),
    leafy: tree("@7CA0", "@7D38", 1, { env: [50, 170, 70, 0] }), village: tree("@8160", "@80D0", 1) })[choiceOf(v, "variant")],
  shrub: (v) => ({ small: shrub("@90", 0.6), large: shrub("@90", 1), dark: shrub("@340", 0.6),
    dark_large: shrub("@340", 1) })[choiceOf(v, "variant")],
  great_tree: (v) => [by("tree/leafy_tree", choiceOf(v, "variant") === "small" ? 0.1 : 0.15)],
  palm: () => [by("obj_yasi/gPalmTreeDL", 0.1)],
  snowy_tree: () => [by("snowwd/gSnowTreeDL", 1, { wears: { 8: 0x06001AA0 } })],
  flowers: () => [by("hana/gGraveyardFlowersDL", 0.01)],
  // Animals
  cucco: () => [by("niw/gNiwSkel", 0.01)],
  chicks: () => [by("nwc/gNwcBodyDL", 0.01)],
  dog: () => [by("dog/gDogSkel", 0.0075, { anim: "Walk" })],
  cow: () => [by("cow/gCowSkel", 0.01), by("cow/gCowTailSkel", 0.01, null, { at: [0, 57, -36] })],
  fish: (v) => swims(choiceOf(v, "variant") === "many" ? 7 : 3),
  bugs: () => some(4, (at, k) => by(KEEP + "gameplay_keep_Skel_0527A0", 0.01, null, { at: [at[0], 0, at[2]], turn: [0, k * 80, 0] })),
  butterflies: () => some(3, ([x, , z], k) => by(FIELD + "gameplay_field_keep_Skel_002FA0", 0.01, null,
    { at: [x, 30 + 9 * k, z], turn: [0, k * 80, 0] })),
  gulls: (v) => flies(choiceOf(v, "variant") === "many" ? 9 : 5),
  // Towns, treasure and the air
  rupees: (v) => ({ ring: [...ring(6, 40, (at) => rupee(0, 0.015, at)), rupee(2, 0.015)],
    row: times(5, (k) => rupee(0, 0.015, [0, 0, 20 * k - 40])),
    column: times(5, (k) => rupee(1, 0.015, [0, 20 * k, 0])) })[choiceOf(v, "variant")],
  flag: () => [by("hata/gFlagpoleSkel", 0.013)],
  milk_can: () => [by("obj_milk_bin/gMilkBinMilkJarDL", 0.01, null, { up: 11 })],
  postbox: () => [by("pst/gPostboxSkel", 0.02)],
  wall_clock: (v) => clock(choiceOf(v, "variant") === "large" ? 0.02 : 0.01),
  gravestone: (v) => ({ plain: grave("@2650", 1), carved: grave("@29C0", 0.1), round: grave("@2CC0", 0.1) })[choiceOf(v,
    "variant")],
  gong: () => [by("dora/gDoraGongDL", 0.1), by("dora/gDoraChainDL", 0.1)],
  straw_cow: () => [by("hariko/tiger_toy", 0.1)],
  glow: (v) => [fire(...GLOWS[choiceOf(v, "variant")], null, 0.5)],
  smoke: (v) => [{ ...by("funen/gStoneTowerSmokeDL", choiceOf(v, "size") === "small" ? 0.0244 : 0.1, { flow: [[0, -1], [0, -1]] }),
                   faces: true }],
};

export function propParts(v) {
  const look = v && Object.hasOwn(LOOKS, v.prop) ? LOOKS[v.prop] : null;
  return (look && look(v)) || null;
}

const SPIN = { spinning_flowers: -0xC8 * 180 / 32768 };
export const propSpin = (v) => SPIN[v.prop] || 0;
const SHADED = new Set(["boulder", "bean_lift", "mine", "hanging_mine", "flying_pot", "brown_boulder", "great_boulder",
  "great_snowball", "armos_statue", "cow", "dog", "cucco", "chicks", "postbox", "gulls"]);
export const propShaded = (v) => SHADED.has(v.prop);

// (their actors' speeds: one, or slow, normal and fast)
const PACES = { deku_lift: [2, 4, 7], wooden_lift: [1.5, 3, 6], flower_lift: [1.5, 3, 6], ice_floe: [1.5, 3, 6], boulder: [10, 12, 14],
  spiked_log: [1, 3, 6], spiked_post: [1, 3, 6], blade_trap: [4, 10, 16], mine: [1, 3, 6] };
const BEANS = { normal: 3, fast: 10, fastest: 30 }, SECOND = 20;
const ROUND = { boulder: (v) => (choiceOf(v, "size") === "small" ? 30 : 60), mine: () => 32 };
export function propPace(v) {
  const row = rowOf(v), said = choiceOf(v, "speed"), of = PACES[v.prop];
  if (!row || !row.path || !Array.isArray(v.path) || v.moves_on !== undefined) return null;
  const speed = of ? of[["slow", "normal", "fast"].indexOf(said)] : v.prop === "bean_lift" ? BEANS[said] : v.prop === "boat" ?
    (v.round ? 5 : 3) : v.prop === "dog" ? (v.variant === "walks" ? 1 : 3.5) : 3;
  return { speed, rest: row.wait ? (v.wait ?? 1) * SECOND : 0, turns: ["dog", "boat"].includes(v.prop), rolls: ROUND[v.prop] ?
    ROUND[v.prop](v) : 0 };
}

// The side a thing's picture is seen from: what's on a wall from its front, what's flat on a floor from over it
const FACE = { turn: 0, high: 0 }, FRONT = { turn: 0.25, high: 0.12 }, ABOVE = { high: 0.9 }, OVER = { high: 0.6 };
const VIEWS = { wall_clock: FACE, fire_eye: FACE, sun_switch: FACE, gong: FRONT, sun_block: FRONT, wooden_panel: FRONT, ivy: FRONT,
  ladder: FRONT, hookshot_post: FRONT, water_lily: OVER, spinning_flowers: OVER, bushes: OVER, rock_ring: OVER, vortex: ABOVE,
  deku_flower: OVER, tower_block: FRONT };
const SHOWN = ["variant", "size", "colour"];  // (what shows on it; a mine's chain is pictured short)
export function propArt(v) {
  const said = SHOWN.filter((k) => v[k] !== undefined && choiceOf(v, k) !== choiceOf({ prop: v.prop }, k));
  return `prop:${v.prop}` + (said.length ? ":" + said.map((k) => `${k}=${v[k]}`).join(",") : "");
}
export function propPicture(name) {
  const [, prop, said] = name.split(":");
  const v = { kind: "prop", prop, chain: 2, ...Object.fromEntries((said || "").split(",").filter(Boolean).map((s) => s.split("="))) };
  const parts = prop === "water_jet" ? LOOKS.water_jet(v, 0.02) : propParts(v);  // (its column is as deep as any pit)
  if (!parts) return null;
  const view = prop === "web" ? (v.variant === "floor" ? ABOVE : FRONT) : VIEWS[prop];
  return { parts, ...view };
}
