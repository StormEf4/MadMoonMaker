// Ocarina of Time's creatures (people/enemies.js's "oot_..." ones) as their actors draw them, awake: {id: {"": its parts,
// a kind of it that looks another way: its parts}}, each at the size its actor gives it, `up` for one whose model's
// middle is its root. (How high one begins is makerkit's to say: parts/puzzles.py's begins)
import { fire, one } from "./part.js";

const O = "oot:";
const foe = (id, anim = null, big = 1, up = 0, look = null) => [one(O + id, anim || look ? { ...(anim ? { anim } : {}),
  ...look } : null, up ? [0, up, 0] : null, big)];
// (a flame of Ocarina's own: the same as Majora's Mask's, out of its own ROM)
const flame = (prim, env, at, size) => ({ ...fire(prim, env, at, size), id: O + "gameplay_keep/gEffFire1DL" });
const BLUE = [[255, 255, 255], [0, 0, 255]], RED = [[255, 255, 100], [255, 50, 0]], ICE = [[100, 200, 255], [0, 0, 255]],
  GREEN = [[255, 255, 170], [0, 200, 0]];
const keese = (colours) => [...foe("firefly/gKeeseSkel", "Fly", 1, 10), ...(colours ? [flame(...colours, [0, 8, -4], 0.12)] :
  [])];
const bubble = (colours, size = 1) => [...foe("Bb/object_Bb_Skel_001A30", "Move 1", size, 20 * size), ...(colours ?
  [flame(...colours, [0, -8 * size, 0], 0.5 * size)] : [])];
const baba = (big) => [one(O + "dekubaba/gDekubabaHeadSkel", { anim: "Dekubaba idle" }, [0, 62 * big, 0], big / 3),
  ...[0, 1, 2].map((k) => one(`${O}dekubaba/gDekubabaStem${k}DL`, null, [0, (56 - 20 * k) * big, 0], big / 3, [-90, 0, 0])),
  one(O + "dekubaba/gDekubabaBaseLeavesDL", null, null, big / 3)];
// (its armour's three colours)
const knuckle = (...armour) => foe("ik/gIronKnuckleSkel", "Block", 1, 0, { paints: armour });
const sister = (body, face, prim, env) => [one(O + "po_sisters/gPoeSistersSkel", { anim: "Sway", ...(body ? { limbs: {
  9: { draw: O + body }, 10: { draw: O + face } } } : {}) }), flame(prim, env, [-19, 46, 17], 0.23)];
const tektite = (...skin) => foe("tite/object_tite_Skel_003A20", "Move 1", 1, 0, { wears: { 8: skin[0], 9: skin[1],
  10: skin[2] } });
const tail = Array.from({ length: 7 }, (_, k) => one(O + "tp/gTailpasaranBodyElemDL", null, [0, 0, -9 * (k + 1)]));

export const OCARINA = {
  oot_anubis: { "": foe("anubice/gAnubiceSkel", "Idle") },
  oot_armos: { "": foe("am/gArmosSkel", null, 1, 0, { anim: "Hop", frame: 0, play: "hold" }) },
  oot_baby_dodongo: { "": foe("dodojr/object_dodojr_Skel_0020E0", "Move 5") },
  oot_bari: { "": foe("vali/gBariSkel", "Idle") },
  oot_beamos: { "": foe("vm/gBeamosSkel", null, 5 / 7), large: foe("vm/gBeamosSkel") },
  oot_biri: { "": foe("bl/gBiriSkel", "Main") },
  oot_bubble: { "": bubble(BLUE), red: bubble(RED), white: bubble(null), green: bubble(GREEN),
                big_green: bubble(GREEN, 3) },
  oot_dead_hand: { "": foe("dh/object_dh_Skel_007E88", "Move 6") },
  oot_dead_hands_hand: { "": foe("dh/object_dh_Skel_000BD8") },
  oot_deku_baba: { "": baba(1), big: baba(2.5) },
  oot_dinolfos: { "": foe("zf/gDinolfosSkel", "Idle") },
  oot_dodongo: { "": foe("dodongo/gDodongoSkel", "Wait") },
  oot_electric_tentacle: { "": foe("bxa/@22F0", null, 1, -100) },
  oot_flare_dancer: { "": foe("fw/gFlareDancerSkel", "Casting fire") },
  oot_flobbery: { "": foe("brob/gBrobSkel", "Wobble") },
  oot_floormaster: { "": foe("wallmaster/gWallmasterSkel", "Wait") },
  oot_freezard: { "": foe("fz/gFreezardIntactDL") },
  oot_gerudo_thief: { "": foe("geldb/gGerudoRedSkel", "Stand") },
  oot_gibdo: { "": foe("rd/gGibdoSkel", "Idle") },
  oot_gohma_larva: { "": foe("gol/gObjectGolEggDL"), ceiling: foe("gol/gObjectGolEggDL") },
  oot_guay: { "": foe("crow/gGuaySkel", "Fly", 1, 10) },
  oot_iron_knuckle: { "": knuckle([245, 255, 205], [185, 135, 25], [255, 255, 255]),
                      black: knuckle([55, 65, 55], [205, 165, 75], [205, 165, 75]),
                      white: knuckle([255, 255, 255], [225, 205, 115], [225, 205, 115]) },
  oot_keese: { "": keese(null), fire: keese(RED), ice: keese(ICE) },
  oot_leever: { "": foe("reeba/object_reeba_Skel_001EE8", "Move 1"),
                big: foe("reeba/object_reeba_Skel_001EE8", "Move 1", 1.5) },
  oot_like_like: { "": foe("rr/gLikeLikeDL") },
  oot_lizalfos: { "": foe("zf/gLizalfosSkel", "Idle") },
  oot_mad_scrub: { "": [...foe("dekunuts/gDekuNutsSkel", "Stand"), ...foe("dekunuts/gDekuNutsFlowerDL")] },
  oot_moblin: { "": foe("mb/gEnMbClubSkel", "Stand still club up"),
                spear: foe("mb/gEnMbSpearSkel", "Stand still", 0.7) },
  oot_octorok: { "": foe("okuta/gOctorokSkel", "Float") },
  oot_peahat: { "": foe("peehat/gPeehatSkel", "Landing", 3.6), flying: foe("peehat/gPeehatSkel", "Flying", 3.6, 50) },
  oot_poe: { "": foe("poh/gPoeSkel", "Float") },
  oot_poe_sister: {
    "": sister(null, null, [255, 170, 255], [100, 0, 255]),
    red: sister("po_sisters/gPoeSistersJoelleBodyDL", "po_sisters/gPoeSistersJoelleFaceDL", [255, 200, 0], [255, 0, 0]),
    blue: sister("po_sisters/gPoeSistersBethBodyDL", "po_sisters/gPoeSistersBethFaceDL", [0, 170, 255], [0, 0, 255]),
    green: sister("po_sisters/gPoeSistersAmyBodyDL", "po_sisters/gPoSistersAmyFaceDL", [170, 255, 0], [0, 150, 0]) },
  oot_redead: { "": foe("rd/gRedeadSkel", "Idle"), crying: foe("rd/gRedeadSkel", "Sobbing") },
  oot_shell_blade: { "": foe("sb/object_sb_Skel_002BF0", "Move 2") },
  oot_skull_kid: { "": foe("skj/gSkullKidSkel", "Wait") },
  oot_skulltula: { "": foe("st/object_st_Skel_005298", "Move 1", 2, 46),
                   big: foe("st/object_st_Skel_005298", "Move 1", 2.8, 64) },
  oot_skullwalltula: { "": foe("st/object_st_Skel_005298", "Move 1", 1) },
  oot_spike: { "": [...foe("ny/gEnNyRockBodyDL", null, 1, 14), ...foe("ny/gEnNySpikeDL", null, 1, 14)] },
  oot_stalchild: { "": foe("skb/gStalchildSkel", "Walk"), big: foe("skb/gStalchildSkel", "Walk", 1.5) },
  oot_stalfos: { "": foe("sk2/gStalfosSkel", "Middle guard") },
  oot_stinger: { "": foe("ei/gStingerSkel", "Idle", 1, 20) },
  oot_tailpasaran: { "": [one(O + "tp/gTailpasaranHeadDL"), ...tail] },
  oot_tektite: { "": tektite(0x06001B00, 0x06001F00, 0x06002100), blue: tektite(0x06001300, 0x06001700, 0x06001900) },
  oot_tentacle: { "": foe("bxa/@890"), green: foe("bxa/@890", null, 1, 0, { faces: ["Look 2"] }),
                  blue: foe("bxa/@890", null, 1, 0, { faces: ["Look 3"] }) },
  oot_torch_slug: { "": foe("bw/gTorchSlugSkel", "Wave") },
  oot_wallmaster: { "": foe("wallmaster/gWallmasterSkel", "Hover", 2.5) },
  oot_water_stinger: { "": foe("ei/gStingerSkel", "Idle", 0.6, 20) },
  oot_withered_deku_baba: { "": baba(0.8) },
  oot_wolfos: { "": foe("wf/gWolfosGraySkel", "Idle", 1), white: foe("wf/gWolfosWhiteSkel", "Idle", 4 / 3) },
};
