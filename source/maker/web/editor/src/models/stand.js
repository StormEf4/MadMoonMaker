// What a thing put in a room looks like in the game: which of the game's models it is, for the 3D view and its pictures.
// {parts: [{id, look}], scale: [wide, tall, deep], lean: [forward, sideways]} or null (nothing of the game's: a rule, a
// crystal, an item of the maker's own).
import { manifest } from "../manifest.js";
import { modelList, modelOf } from "./catalog.js";
import { arr, bodyOf, creatureOf, obj } from "../boss/fighters.js";

const at = (id, look) => ({ id, look });
// A part of something made of several: where it stands in it (the world's units), how it's turned there (degrees, the
// game's order: about z, x, then y) and how big, times its own size (one number, or [wide, tall, deep]). A look here may
// say what only the game's actor gives a model: "wears" {a segment: a texture's address}, "prim" and "env" (its two
// colours), "flat" (a picture, unlit), "flow" (how far each of its textures moves a frame)
export const one = (id, look = null, where = null, size = 1, turn = null) => ({ id, look, at: where, size, turn });
// How a part's node stands among its fellows
export function placed(node, p, scale) {
  if (Array.isArray(p.size)) node.scale.set(...p.size).multiplyScalar(scale);
  else node.scale.setScalar(scale * (p.size || 1));
  if (p.at) node.position.set(...p.at);
  if (p.turn) node.rotation.set(...p.turn.map((a) => a * Math.PI / 180), "YXZ");
  return node;
}
// The enemies' (makerkit/parts/puzzles.py's ENEMIES) as their actors draw them, awake: each kind that has its own look,
// or "" for all of them. `big` is its actor's scale over its model's own
const still = (anim, frame = 0) => ({ anim, frame, play: "hold" });
const foe = (id, big = 1, look = null, up = 0) => [one(id, look, up ? [0, up, 0] : null, big)];
const FIRE = "gameplay_keep/gEffFire1DL";
const fire = (prim, env, where, size) => ({ ...one(FIRE, { prim: [...prim, 255], env: [...env, 255], flow: [[0, 0], [0, 20]] },
  where, size), faces: true });
// (a keese's eyes are lit but for the fiery one's; the fiery and the icy trail a flame of theirs)
const keese = (look, ...more) => [one("firefly/gFireKeeseSkel", look, null, 0.5), ...more];
const RED_EYES = { env: [0, 0, 0, 255], limbs: { 27: { after: [["firefly/gKeeseRedEyesDL"]] } } };
const chuchu = (prim, env) => [one("slime/gChuchuBodyDL", { prim: [...prim, 255], env: [...env, 255], flow: [[0, 0], [0, 1]] }),
                               one("slime/gChuchuEyesDL", { env: [0, 30, 70, 255], wears: { 9: 0x06000F70 } })];
// A deku baba as it waits, its head up on its stem over its leaves
const baba = (big) => [
  one("dekubaba/gDekuBabaSkel", { anim: "Pause chomp" }, [0, 14 * big, 0], 0.5 * big, [-90, 0, 0]),
  one("dekubaba/gDekuBabaStemTopDL", null, [0, -6 * big, 0], big, [-90, 0, 0]), one("dekubaba/gDekuBabaBaseLeavesDL", null, null, big)];
// (the bomb on a real bombchu's tail)
const BOMB = [one("gameplay_keep/gBombCapDL", null, [0, 52, -42], 0.15),
  { ...one("gameplay_keep/gBombBodyDL", { prim: [0, 0, 40, 255], env: [0, 0, 40, 255] }, [0, 52, -42], 0.15, [90, 0, 0]), faces: true }];
const knuckle = (...armour) => foe("ik/gIronKnuckleSkel", 1.2, { ...still("End horizontal attack", 21),
  wears: Object.fromEntries(armour.map((a, i) => [8 + i, [a]])),
  limbs: { 12: { after: [["ik/gIronKnuckleHelmetMarkingDL"]] }, 26: { after: [["ik/gIronKnuckleFrontTorsoArmorMarkingDL"]] },
           27: { after: [["ik/gIronKnuckleRearTorsoArmorMarkingDL"]] }, 22: { after: [["ik/gIronKnuckleRivetsMarking2DL"]] },
           24: { after: [["ik/gIronKnuckleRivetsMarking1DL"]] } } });
const sister = (name, skirt, prim, env) => [one("po_sisters/gPoeSistersSkel", { anim: "Float", env: [255, 255, 210, 255],
  limbs: { ...(name ? { 9: { draw: `po_sisters/gPoeSisters${name}BodyDL` } } : {}),
           10: { ...(name ? { draw: `po_sisters/gPoeSisters${name}FaceDL` } : {}), env: [255, 255, 210, 255] },
           11: { env: [...skirt, 255] } } }), fire(prim, env, [-19, 46, 17], 0.23)];
const FINGER = { limbs: { 2: { after: [["wallmaster/gWallmasterLittleFingerDL", [1600, -700, -1700, 0, 0x2AAA, 0xAAA], 2]] } } };
const ICE = { prim: [155, 255, 255, 255], env: [200, 200, 200, 255], lod: 0.5, combine: [0xFC272660, 0x3514937F], flow: [[0, 1], [0, 2]] };
const tektite = (...skin) => foe("tite/object_tite_Skel_003A20", 1, { wears: { 8: skin[0], 9: skin[1], 10: skin[2] } });
export const ENEMY_MODELS = {
  keese: { "": keese(RED_EYES), fire: keese({ env: [0, 0, 0, 0] }, fire([255, 255, 100], [255, 50, 0], [0, 0, -4], 0.12)),
           ice: keese(RED_EYES, fire([170, 255, 255], [0, 0, 255], [0, 0, -4], 0.12)) },
  chuchu: { "": chuchu([255, 255, 255], [140, 255, 195]), green: chuchu([255, 255, 0], [50, 255, 0]),
            yellow: chuchu([255, 255, 200], [255, 180, 0]), red: chuchu([225, 200, 255], [255, 50, 155]) },
  deku_baba: { "": baba(1), big: baba(2.5) },
  mini_baba: { "": baba(1) },
  skulltula: { "": foe("st/object_st_Skel_005298", 1, { env: [0, 0, 0, 0] }) },
  guay: { "": foe("crow/gGuaySkel", 1, null, 20) },
  wolfos: { "": foe("wf/gWolfosNormalSkel", 0.75, { anim: "Wait" }), white: foe("wf/gWolfosWhiteSkel", 0.75, { anim: "Wait" }) },
  stalchild: { "": foe("skb/gStalchildSkel") },
  tektite: { "": tektite(0x06001B00, 0x06001F00, 0x06002100), blue: tektite(0x06001300, 0x06001700, 0x06001900) },
  leever: { "": foe("rb/gLeeverSkel"), big: foe("rb/gLeeverSkel", 1.25) },
  boe: { "": foe("mkk/black_boe", 2, null, 10), white: foe("mkk/white_boe", 2, null, 10) },
  bubble: { "": [one("bb/gBubbleSkel", null, [0, 37, 0]), fire([255, 255, 255], [0, 0, 255], [0, 0, 0], [0.67, 0.53, 0.67])] },
  bad_bat: { "": foe("bat/bad_bat", 1, null, 20) },
  real_bombchu: { "": [one("rat/gRealBombchuSkel", { limbs: { 5: { draw: 0 } } }, null, 1.5), ...BOMB] },
  snapper: { "": foe("tl/gSnapperSkel") },
  hiploop: { "": foe("pp/gHiploopSkel", 3), bare: foe("pp/gHiploopSkel", 3, { limbs: { 8: { draw: 0 } } }) },
  dragonfly: { "": foe("grasshopper/gDragonflySkel") },
  giant_bee: { "": foe("bee/gBeeSkel", 1, null, 10) },
  mad_scrub: { "": [one("dekunuts/gDekuScrubSkel"), one("dekunuts/gDekuScrubFlowerDL")] },
  nejiron: { "": foe("gmo/gNejironSkel", 1, null, 27) },
  eeno: { "": foe("snowman/gEenoSkel"), big: foe("snowman/gEenoSkel", 2) },
  freezard: { "": foe("fz/gFreezardBodyIntactDL", 1, ICE) },
  like_like: { "": [one("rr/gLikeLikeDL", { flow: [[0, 0], [0, -6]] }, null, [19 / 13, 15 / 13, 19 / 13])] },
  armos: { "": foe("am/object_am_Skel_005948", 1.4, { ...still("Hop"), env: [0, 0, 0, 0] }) },
  beamos: { "": foe("vm/gBeamosSkel", 1.4) },
  death_armos: { "": foe("famos/gFamosSkel") },
  poe: { "": foe("po/gPoeSkel", 1, { anim: "Float" }) },
  redead: { "": foe("rd/gRedeadSkel", 1, { env: [0, 0, 0, 255] }) },
  gibdo: { "": foe("rd/gGibdoSkel", 1, { env: [0, 0, 0, 255] }) },
  wallmaster: { "": foe("wallmaster/gWallmasterSkel", 1 / 3, FINGER) },
  floormaster: { "": foe("wallmaster/gWallmasterSkel", 1 / 3, FINGER) },
  dodongo: { "": foe("dodongo/object_dodongo_Skel_008318"), big: foe("dodongo/object_dodongo_Skel_008318", 2) },
  peahat: { "": foe("ph/object_ph_Skel_001C80", 1, null, -28) },
  dinolfos: { "": foe("dinofos/gDinolfosSkel", 1.5, { anim: "Idle", env: [20, 40, 40, 255] }) },
  iron_knuckle: { "": knuckle(0x0600D038, 0x0600D050, 0x0600D068), black: knuckle(0x0600D080, 0x0600D098, 0x0600D098),
                  white: knuckle(0x0600D0B0, 0x0600D0C8, 0x0600D0C8) },
  poe_sister: { "": sister("", [80, 0, 100], [255, 170, 255], [100, 0, 255]),
                red: sister("Joelle", [80, 15, 0], [255, 200, 0], [255, 0, 0]),
                blue: sister("Beth", [0, 70, 50], [0, 170, 255], [0, 0, 255]),
                green: sister("Amy", [70, 70, 0], [170, 255, 0], [0, 150, 0]) },
  big_poe: { "": foe("bigpo/gBigPoeSkel", 1, { env: [255, 255, 210, 255] }) },
  garo_master: { "": foe("jso/gGaroMasterSkel", 1.2, { limbs: { 12: { after: [["jso/gGaroMasterEyesDL"]] } } }, 40) },
  takkuri: { "": foe("thiefbird/gTakkuriSkel", 1, null, 15) },
  octorok: { "": foe("okuta/gOctorokSkel", 1, { anim: "Float" }) },
  shellblade: { "": foe("sb/object_sb_Skel_002BF0") },
  skullfish: { "": foe("pr/gSkullFishSkel", 1, null, 5) },
  desbreko: { "": foe("pr/object_pr_Skel_0038B8", 1, null, 5) },
  // (its arm, three lengths up from its foot; the game waves them)
  dexihand: { "": [one("wdhand/gDexihandBaseDL"), ...[0, 1, 2].map((i) => one("wdhand/gDexihandArmSegmentDL", null,
    [0, 3 + 23 * i, 0])), one("wdhand/gDexihandSkel", null, [0, 72, 0])] },
  lily_pad: { "": foe("raf/gCarnivorousLilyPadSkel", 1, still("Close")) },
};
// A person's looks (the runtime's En_Maker_Person's)
export const PEOPLE = {
  man: at("daiku/object_daiku_Skel_00A850", { env: [170, 10, 70, 255] }),
  woman: at("ah/object_ah_Skel_009E70", { anim: "Move 3", wears: { 8: 0x06006D70, 9: 0x06008D70 } }), child: at("ma1/gRomaniSkel"),
  old_woman: at("bba/gBombShopLadySkel", { anim: "Idle" }), goron: at("oF1d_map/gGoronSkel"), zora: at("zo/gZoraSkel", { env: [0, 0, 0, 255] }),
  deku: at("dnt/gBusinessScrubSkel"), scholar: at("mk/gMarineResearcherSkel"),
};
// A boss's or a creature's body: its model as it stands, and the models beside it where they stand by it (makerkit's
// fighters: a part's place is in the world's units, its model at its body's size); null for the flame, whose drawing's
// its own
export function fighterParts(look, pose = "stand") {
  const body = bodyOf(look);
  if (!body || !modelOf(body.model)) return null;
  const stand = obj(body.poses)[pose] || obj(body.poses).stand;
  // (as high as it floats, its feet on the floor where its model's middle is its root: parts/fight.py's `base`)
  const [, low, , , high] = modelOf(body.model).box, tall = high - low;
  const float = typeof body.lift === "number" ? body.lift : 0;
  const base = float + (low < -0.2 * tall - 1 || low > 0.1 * tall + 1 ? -low : 0);
  const main = one(body.model, { ...obj(body.model_look), ...(stand ? { anim: stand } : {}) }, [0, base, 0]);
  const beside = arr(body.parts).filter((p) => Array.isArray(p) && Array.isArray(p[1]) && modelOf(p[0]))
    .map(([id, [side, up, ahead]]) => one(id, null, [side, up + float, ahead]));
  const [link, count, gap] = arr(body.tail);
  const tail = modelOf(link) ? Array.from({ length: Math.min(24, count) }, (_, i) =>
    one(link, null, [0, base, -gap * (i + 1)], 1 - 0.04 * i)) : [];
  return [main, ...beside, ...tail];
}
function fighterStand(v) {
  const c = v.kind === "creature" ? creatureOf(v) : v, walks = c.idle === "patrol";
  const parts = fighterParts(c.look, walks ? "walk" : "stand");
  if (!parts || parts.some((p) => !modelOf(p.id))) return null;
  const size = (typeof c.scale === "number" ? c.scale : 1) * (bodyOf(c.look).size || 1);
  // (walks: a guard on its beat, at its speed: the 3D view has it walk along)
  return { parts, scale: [size, size, size], lean: [0, 0], ...(walks ? { walks, speed: c.speed } : {}) };
}
// The rest at the sizes their actors give them (the lists' own are a thing's)
// A chest: its lid shut on its hinge, where its skeleton has it (En_Box: a big one is the gilded one, a third bigger), all
// of it turned round, its clasp to the front
const chest = (kind, size = 1) => [one(`box/gBoxChestBase${kind}DL`, null, null, size, [0, 180, 0]),
  one(`box/gBoxChestLid${kind}DL`, null, [0, 20.5 * size, -14.9 * size], size, [0, 90, 180])];
export const CHESTS = { small: chest(""), key: chest("Gilded"), big: chest("Gilded", 4 / 3), ornate: chest("Ornate", 4 / 3) };
// A floor switch by what it does (Obj_Switch's sFloorSwitchDL), a big one twice as wide
const DK = "gameplay_dangeon_keep/", KEEP = "gameplay_keep/";
const SWITCH = { once: ["gFloorSwitch1DL", { prim: [255, 255, 255, 255] }], toggle: ["gFloorSwitch3DL"], hold: ["gFloorSwitch2DL"] };
const switched = (mode, wide, tall) => one(DK + SWITCH[mode][0], SWITCH[mode][1], null, [wide * 10, tall * 10, wide * 10]);
export const SWITCHES = Object.fromEntries(Object.keys(SWITCH).map((k) => [k, switched(k, 0.123, 0.165)]));
export const BIG_SWITCHES = Object.fromEntries(Object.keys(SWITCH).map((k) => [k, switched(k, 0.248, 0.2475)]));
// Its others: a crystal on its stand, and an eye open on the wall, gold for good and silver on and off
const WHITE = { prim: [255, 255, 255, 255] };
export const CRYSTAL = ["Base", "Core", "Diamond"].map((n) => one(DK + `gCrystalSwitch${n}DL`, WHITE, null, 1.18));
const eye = (metal) => [one(DK + `gEyeSwitch${metal}DL`, { faces: [`Eye switch ${metal.toLowerCase()} open`] })];
export const EYES = { once: eye("Gold"), toggle: eye("Silver") };
// A push block of each size, with its own picture (Obj_Oshihiki's)
const block = (texture, size) => [one(DK + "@182A8", { wears: { 8: texture }, prim: [255, 255, 255, 255] }, null, size)];
export const BLOCKS = { small: block(0x05018350, 1), medium: block(0x05019350, 2), large: block(0x0501A350, 4) };
export const BLOCK = BLOCKS.small;
export const POT = [one("tsubo/gPotDL", null, null, 1.97)];
export const TORCH = one("syokudai/gObjectSyokudaiTypeNoSwitchDL");
// A flame as a torch's (Obj_Syokudai): turned to the eye, its second texture flowing up it
export const flame = (up, size = 0.0027) => ({ ...one(KEEP + "gEffFire1DL", { prim: [255, 255, 0, 255], env: [255, 0, 0, 0],
  flow: [[0, 0], [0, 20]] }, [0, up, 0], size / 0.015), faces: true });
// What lies for Link (En_Item00): a rupee or a piece of heart turning, the rest pictures turned to the eye, each at its
// size and height
const rupee = (texture, size) => ({ parts: [one(KEEP + "gRupeeDL", { wears: { 8: 0x04061FC0 + texture * 32 } },
  [0, 750 * size, 0], size / 0.1)], spin: 5.27 });
const picture = (texture, size, up) => ({ parts: [{ ...one(KEEP + "gItemDropDL", { wears: { 8: 0x04000000 + texture }, flat: true },
  [0, up * size, 0], size / 0.1), faces: true }] });
export const PICKUPS = {
  rupee_green: rupee(0, 0.015), rupee_blue: rupee(1, 0.015), rupee_red: rupee(2, 0.015), rupee_purple: rupee(3, 0.03),
  rupee_huge: rupee(4, 0.045), heart: { parts: [one("gi_heart/recovery_heart", null, [0, 8.6, 0], 1.6)], spin: 5.27 },
  heart_piece: { parts: [one(KEEP + "gHeartPieceInteriorDL", null, [0, 13, 0], 0.2)], spin: 5.27 },
  magic_small: picture(0x5FFC0, 0.03, 320), magic_big: picture(0x617C0, 0.045, 320),
  deku_nut: picture(0x607C0, 0.03, 320), deku_nuts: picture(0x607C0, 0.03, 320), deku_stick: picture(0x60FC0, 0.03, 320),
  bombs: picture(0x5CEF0, 0.03, 320), arrows_10: picture(0x5BEF0, 0.035, 250), arrows_30: picture(0x5B6F0, 0.035, 250),
  small_key: picture(0x5F7C0, 0.03, 350),
};

// The enemies that float where the water's top is, over wherever they're put in it (its z_en_*.c)
const FLOATS = new Set(["lily_pad", "octorok"]);
function partsOf(v) {
  if (v.model && (v.kind === "thing" || v.kind === "person")) return [at(v.model, v.model_look)];
  switch (v.kind) {
    case "enemy": {
      const kinds = ENEMY_MODELS[v.enemy];
      return kinds ? kinds[v.variant] || kinds[""] : null;
    }
    case "person": {
      const look = v.look || "man", stands = PEOPLE[look];
      if (!stands || !v.act || !Array.isArray(v.act.keys)) return [stands];
      const { seconds, keys, exact } = v.act;  // (what they do, over it: makerkit/acts.py)
      return [at(stands.id, { ...stands.look, act: { look, seconds, keys, exact, size: v.scale || 1 } })];
    }
    case "pot": return POT;
    case "crate": return [at(v.big ? "kibako2/gLargeCrateDL" : "kibako/gSmallCrateDL")];
    case "sign": return [at("kanban/wooden_sign")];
    case "torch": return (v.lit || "lit") === "lit" ? [TORCH, flame(52)] : [TORCH];
    case "chest": return CHESTS[(v.size || "small") === "small" && v.item === "GI_KEY_SMALL" ? "key" : v.size] || CHESTS.small;
    case "switch": return v.type === "crystal" ? CRYSTAL : v.type === "eye" ? EYES[v.mode] || EYES.once :
      [(v.big ? BIG_SWITCHES : SWITCHES)[v.mode || "once"]];
    case "block": return BLOCKS[v.size || "medium"];
    case "pickup": return (PICKUPS[v.item || "rupee_green"] || {}).parts || null;
    case "actor": {  // (an actor of the game's by name: the first whole model of its object)
      const object = v.object || ((manifest && manifest.actor_objects) || {})[v.actor];
      const m = object && modelList().find((x) => x.object === object && !x.piece);
      return m ? [at(m.id)] : null;
    }
    default: return null;
  }
}

// The doors, as their actors draw them (En_Door's wooden one, Door_Shutter's slab, its bars while it's shut for the
// room's clear or a switch, the boss's), and what locks one: four chains and the lock (Actor_DrawDoorLock), on each side
const chained = (chain, lock, up, out, angle, size = 1) => [0, 180].flatMap((side) => {
  const z = side ? -out : out, spread = angle * 180 / Math.PI;
  const turns = [0, 180 - 2 * spread, 180, 360 - 2 * spread];
  return [...turns.map((roll) => one(chain, null, [0, up, z], 1, [0, side, roll])), one(lock, null, [0, up, z], size, [0, side, 0])];
});
const BARS = [one(KEEP + "@77990", null, null, 1 / 0.6), one(KEEP + "@78A80", null, [0, 0, 12], 10),
              one(KEEP + "@78A80", null, [0, 0, -12], 10, [0, 180, 0])];
const byFlag = (lock) => typeof lock === "number" || (!!lock && lock.switch !== undefined);
// (a wooden door's two faces, its game's one at a time; the boss's look out of the games' own dungeons)
const DOORS = { door: [one(KEEP + "gDoorSkel", { play: "hold", limbs: { 4: { draw: 0x04020BB8, after: [[0x04020D00]] } } }, null,
                           0.01 / 0.015)],
                boss: [one("bdoor/gBossDoorDL", { faces: ["Boss door default"] })] };
export function doorParts(kind, lock) {
  const parts = kind === "shutter" ? (lock === "clear" || byFlag(lock) ? BARS : BARS.slice(0, 1)) :
    DOORS[kind];
  if (!parts || !lock || (kind === "shutter" && lock.key === undefined)) return parts || null;
  return [...parts, ...(kind === "boss" ? chained("bdoor/gBossDoorChainDL", "bdoor/gBossDoorLockDL", 80, 12.5, 0.644) :
    chained(DK + "gDoorChainDL", DK + "gDoorLockDL", 50, kind === "shutter" ? 12.5 : 5, 0.54, 0.1))];
}

const whole = (parts) => !!parts && parts.length > 0 && parts.every((p) => p && modelOf(p.id));
// How wide its round shadow is: what stands or flies, by its model's box
function shadowOf(v, stand) {
  if (v.shadow === false || !["enemy", "person", "thing", "boss", "creature", "pot", "crate", "item"].includes(v.kind)) return 0;
  const m = modelOf(stand.parts[0].id), box = m.box, k = stand.scale[0] * (stand.parts[0].size || 1);
  return Math.min(120, 0.25 * k * (box[3] - box[0] + box[5] - box[2]));
}
// What a marker of the 3D view's stands as (room3d.js's setBodies): Link where he starts, a way's door, a thing put
export function standOfMark(m) {
  const flat = { scale: [1, 1, 1], lean: [0, 0] };
  if (m.type === "spawn") return whole([LINK]) ? { ...flat, parts: [LINK], shadow: 14 } : null;
  if (m.type === "way") {
    const parts = doorParts(m.kind, m.lock);
    return whole(parts) ? { ...flat, parts } : null;
  }
  const stand = m.type === "thing" ? standOf(m.item) : null;
  return stand && { ...stand, floats: m.item.kind === "enemy" && FLOATS.has(m.item.enemy), shadow: shadowOf(m.item, stand),
                    spin: m.item.kind === "pickup" ? PICKUPS[m.item.item || "rupee_green"].spin : 0 };
}
export const LINK = at("link_child/gLinkHumanSkel");

export function standOf(v) {
  if (v && (v.kind === "boss" || v.kind === "creature")) return fighterStand(v);
  const parts = v && typeof v === "object" ? partsOf(v) : null;
  if (!parts || !parts.length || parts.some((p) => !p || !modelOf(p.id))) return null;
  const size = typeof v.scale === "number" ? v.scale : 1;
  const st = Array.isArray(v.stretch) && v.stretch.length === 3 && v.kind === "thing" ? v.stretch : [1, 1, 1];
  const lean = Array.isArray(v.lean) && v.lean.length === 2 && v.kind === "thing" ? v.lean : [0, 0];
  return { parts, scale: st.map((s) => (typeof s === "number" ? s : 1) * size), lean };
}
