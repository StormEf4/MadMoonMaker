// The parts', the tools' and the items' pictures as the game itself draws them: which of its models each picture of the
// editor's is ({parts: [{id, look, at, size}], zoom, over}), drawn from the maker's own ROM by pictures.js. A name with
// none here keeps its drawing, as every one does until there's a ROM.
//   at      where a part of it stands, in the world's units; size  how big, times its own
//   zoom    how much of the picture it fills (1): the small one of two sizes is drawn smaller
//   turn, high  the side it's seen from (radians round from its front) and how high from (1: halfway up to overhead)
//   px      its picture's size, for one shown larger than a tile's
//   light   how much brighter than the game draws it (1): one small on the dark frame
//   over    a drawing laid over it (an arrow: what a switch does, a flame)
// or {piece}: a piece of scenery of the kit's
import { modelOf } from "./catalog.js";
import { BIG_SWITCHES, BLOCK, CHESTS, CRYSTAL, EYES, PEOPLE, SWITCHES, one } from "./stand.js";

const OF = (id, more) => ({ parts: [one(id)], ...more });
const ORNATE = CHESTS.ornate, WOOD = CHESTS.small;
const line = (d) => `<path d="${d}" fill="none" stroke="#14102e" stroke-width="6.5"/><path d="${d}" fill="none" ` +
  `stroke="#ffd96a" stroke-width="3"/>`;
const over = (body) => `<svg viewBox="0 0 48 48" stroke-linecap="round" stroke-linejoin="round">${body}</svg>`;
const ON_OFF = line("M8 19V7M3 12l5-5 5 5M40 7v12M35 14l5 5 5-5");
const BARRED = [one("gameplay_keep/@77990"), one("gameplay_keep/@78A80", null, [0, 0, 6])];
const ABOVE = { high: 0.9 }, FRONT = { turn: 0.25, high: 0.12 }, FACE = { turn: 0, high: 0 };
const FLAME = over(`<path d="M24 1c5 5 8 8 8 13a8 8 0 0 1-16 0c0-4 2-5 4-7 0 2 1 3 2 3 0-3 0-6 2-9z" fill="#ff8a2e" ` +
  `stroke="#7a2508" stroke-width="1.6"/><path d="M24 9c2 2 3 3 3 5a3 3 0 0 1-6 0c0-2 2-3 3-5z" fill="#ffe89a"/>`);
const LINK = [one("link_child/gLinkHumanSkel")];
const HEART = "gi_heart/recovery_heart";

const ICONS = {
  // Things and puzzles
  chest: { parts: WOOD }, "chest:small": { parts: WOOD, zoom: 0.68 }, "chest:big": { parts: CHESTS.big },
  "chest:ornate": { parts: ORNATE }, "item:chest": { parts: WOOD },
  pot: OF("tsubo/gPotDL"), crate: OF("kibako/gSmallCrateDL"), sign: OF("kanban/wooden_sign"),
  pickup: OF("gi_rupy/rupee_green"), "item:lies": OF("gi_rupy/rupee_huge"),
  torch: { parts: [one("syokudai/gObjectSyokudaiTypeNoSwitchDL")] },
  "torch:lit": { parts: [one("syokudai/gObjectSyokudaiTypeNoSwitchDL")], zoom: 0.86, over: FLAME },
  "torch:unlit": { parts: [one("syokudai/gObjectSyokudaiTypeNoSwitchDL")] },
  block: { parts: BLOCK }, "block:small": { parts: BLOCK, zoom: 0.5 },
  "block:medium": { parts: BLOCK, zoom: 0.74 }, "block:large": { parts: BLOCK },
  switch: { parts: [SWITCHES.once], ...ABOVE }, "lock:switch": { parts: [SWITCHES.once], ...ABOVE },
  "switch:once": { parts: [SWITCHES.once], ...ABOVE, over: over(line("M24 3v13M18 11l6 6 6-6")) },
  "switch:hold": { parts: [SWITCHES.hold], ...ABOVE, over: over(line("M24 17V4M18 9l6-6 6 6")) },
  "switch:toggle": { parts: [SWITCHES.toggle], ...ABOVE, over: over(line("M15 17V4M10 9l5-5 5 5M33 3v13M28 11l5 5 5-5")) },
  "switch:big": { parts: [BIG_SWITCHES.once], ...ABOVE },
  "switch:crystal": { parts: CRYSTAL }, "switch:crystal:toggle": { parts: CRYSTAL, over: over(ON_OFF) },
  "switch:eye": { parts: EYES.once, ...FACE }, "switch:eye:toggle": { parts: EYES.toggle, ...FACE, over: over(ON_OFF) },
  gate: OF("kaizoku_obj/gPirateBarredShutterDL", FRONT), platform: OF("raillift/@71B8"),
  // Doors, and what locks them
  "door:door": OF("gameplay_keep/gDoorSkel", FRONT), "door:bars": { parts: BARRED, ...FRONT },
  "door:shutter": { parts: BARRED, ...FRONT },
  "door:boss": OF("bdoor/gBossDoorDL", FRONT),
  "lock:key": OF("gi_key/key_small"), "lock:boss-key": OF("gi_bosskey/key_boss"),
  start: { parts: LINK },
  // The editor's mark, and the welcome's moon
  moon: OF("lodmoon/gLodmoonMoonDL", { ...FACE, light: 1.9 }),
  "moon:night": OF("lodmoon/gLodmoonMoonDL", { ...FACE, px: 320, light: 1.5 }),
  // The palette's kinds
  "cat:scenery": { piece: "arch" },
  "cat:nature": OF("tree/leafy_tree"), "cat:traps": OF("trap/@1400"), "cat:platforms": OF("obj_danpeilift/@180"),
  "cat:things": OF("tsubo/gPotDL"), "cat:enemies": OF("okuta/gOctorokSkel"), "cat:models": OF("cow/gCowSkel"),
  "cat:puzzles": { parts: EYES.once }, "cat:doors": OF("gameplay_keep/gDoorSkel", FRONT), "cat:people": { parts: [PEOPLE.child] },
  "cat:boss": OF("bsmask/gRemainsOdolwaDL"), "cat:items": OF("gi_bomb_1/bomb"),
  // The models' kinds
  "group:people": { parts: [PEOPLE.old_woman] }, "group:link": { parts: LINK }, "group:enemies": OF("okuta/gOctorokSkel"),
  "group:bosses": OF("boss01/gOdolwaSkel"), "group:animals": OF("cow/gCowSkel"), "group:items": OF("gi_bomb_1/bomb"),
  "group:masks": OF("gi_ki_tan_mask/mask_keaton"), "group:props": OF("tsubo/gPotDL"),
  "group:plants": OF("bombf/bomb_flower"), "group:doors": OF("gameplay_keep/gDoorSkel", FRONT),
  "group:machines": { parts: EYES.once }, "group:buildings": OF("gs/gossip_stone"),
  "group:effects": OF("gameplay_keep/gStrayFairySkel"),
  // and Ocarina of Time's
  "group:people/oot": OF("oot:sa/gSariaSkel"), "group:link/oot": OF("oot:link_child/gLinkChildSkel"),
  "group:enemies/oot": OF("oot:sk2/gStalfosSkel"), "group:bosses/oot": OF("oot:ganon/gGanondorfSkel"),
  "group:animals/oot": OF("oot:niw/gCuccoSkel"), "group:items/oot": OF("oot:gi_ocarina/ocarina_of_time"),
  "group:masks/oot": OF("oot:gi_skj_mask/mask_skull"), "group:props/oot": OF("oot:tsubo/@17C0"),
  "group:plants/oot": OF("oot:dekujr/@30D0"), "group:doors/oot": OF("oot:toki_objects/@7440", FRONT),
  "group:machines/oot": OF("oot:lightswitch/sun_switch", FACE),
  "group:buildings/oot": OF("oot:spot01_matoya/gKakarikoShootingGalleryDL"),
  "group:effects/oot": OF("oot:triforce_spot/gTriforceDL", FACE),
  // What touching a thing does, an item's use, a boss's reward and what his fight refuses
  "item:hearts_3": { parts: [one(HEART), one(HEART, null, [-13, -8, -6]), one(HEART, null, [13, -8, -6])] },
  "item:fairy": OF("gi_bottle_04/fairy"), "item:mask": OF("gi_ki_tan_mask/mask_keaton"),
  "use:heal": OF(HEART), "use:magic": OF("gi_magicpot/magic_jar_big"), "use:rupees": OF("gi_rupy/rupee_green"),
  "use:mask": OF("gi_ki_tan_mask/mask_keaton"), "reward:heart": OF("gi_hearts/heart_container"),
  "reward:warp": OF("warp1/gWarpCrystalSkel"),
};

// The game's items by their GI_ names, each the model Link holds up as he gets it (the decomp's get-item table)
const GI = {
  "gi_rupy/rupee_green": "RUPEE_GREEN", "gi_rupy/rupee_blue": "RUPEE_BLUE", "gi_rupy/rupee_red": "RUPEE_RED RUPEE_10",
  "gi_rupy/rupee_purple": "RUPEE_PURPLE", "gi_rupy/rupee_silver": "RUPEE_SILVER", "gi_rupy/rupee_huge": "RUPEE_HUGE",
  "gi_purse/wallet_adult": "WALLET_ADULT", "gi_purse/wallet_giant": "WALLET_GIANT", [HEART]: "RECOVERY_HEART",
  "gi_hearts/heart_piece": "HEART_PIECE", "gi_hearts/heart_container": "HEART_CONTAINER",
  "gi_magicpot/magic_jar_small": "MAGIC_JAR_SMALL", "gi_magicpot/magic_jar_big": "MAGIC_JAR_BIG",
  "gi_bomb_1/bomb": "BOMBS_1 BOMBS_5 BOMBS_10 BOMBS_20 BOMBS_30", "gi_stick/deku_stick": "DEKU_STICKS_1",
  "gi_bomb_2/bombchu": "BOMBCHUS_1 BOMBCHUS_5 BOMBCHUS_10 BOMBCHUS_20", "gi_bombpouch/bomb_bag_20": "BOMB_BAG_20",
  "gi_bombpouch/bomb_bag_30": "BOMB_BAG_30", "gi_bombpouch/bomb_bag_40": "BOMB_BAG_40",
  "gi_arrow/arrows_small": "ARROWS_10", "gi_arrow/arrows_medium": "ARROWS_30", "gi_arrow/arrows_large": "ARROWS_40 ARROWS_50",
  "gi_bow/bow": "QUIVER_30", "gi_arrowcase/quiver_40": "QUIVER_40", "gi_arrowcase/quiver_50": "QUIVER_50",
  "gi_m_arrow/arrow_fire": "ARROW_FIRE", "gi_m_arrow/arrow_ice": "ARROW_ICE", "gi_m_arrow/arrow_light": "ARROW_LIGHT",
  "gi_nuts/deku_nuts": "DEKU_NUTS_1 DEKU_NUTS_5 DEKU_NUTS_10", "gi_shield_2/shield_hero": "SHIELD_HERO",
  "gi_shield_3/shield_mirror": "SHIELD_MIRROR", "gi_bigbomb/powder_keg": "POWDER_KEG", "gi_bean/magic_beans": "MAGIC_BEANS",
  "gi_sword_1/sword_kokiri": "SWORD_KOKIRI", "gi_sword_2/sword_razor": "SWORD_RAZOR",
  "gi_sword_3/sword_gilded": "SWORD_GILDED", "gi_sword_4/sword_great_fairy": "SWORD_GREAT_FAIRY",
  "gi_key/key_small": "KEY_SMALL", "gi_bosskey/key_boss": "KEY_BOSS", "gi_map/dungeon_map": "MAP",
  "gi_compass/compass": "COMPASS", "gi_hookshot/hookshot": "HOOKSHOT", "gi_glasses/lens": "LENS_OF_TRUTH",
  "gi_camera/pictograph_box": "PICTOGRAPH_BOX", "gi_schedule/bombers_notebook": "BOMBERS_NOTEBOOK",
  "gi_bottle_red/57": "POTION_RED_BOTTLE", "gi_bottle/bottle": "BOTTLE SPRING_WATER HOT_SPRING_WATER", "gi_liquid/potion_red": "POTION_RED",
  "gi_liquid/potion_green": "POTION_GREEN", "gi_liquid/potion_blue": "POTION_BLUE", "gi_milk/milk": "MILK MILK_BOTTLE",
  "gi_bottle_21/chateau": "CHATEAU CHATEAU_BOTTLE", "gi_bottle_04/fairy": "FAIRY", "gi_reserve00/moons_tear": "MOONS_TEAR",
  "gi_ocarina/ocarina": "OCARINA OCARINA_OF_TIME", "gi_nutsmask/mask_deku": "MASK_DEKU",
  "gi_golonmask/mask_goron": "MASK_GORON", "gi_zoramask/mask_zora": "MASK_ZORA",
  "gi_mask03/mask_fierce_deity": "MASK_FIERCE_DEITY", "gi_mask18/mask_captain": "MASK_CAPTAIN",
  "gi_mask23/mask_giant": "MASK_GIANT", "gi_mask06/mask_all_night": "MASK_ALL_NIGHT", "gi_rabit_mask/mask_bunny": "MASK_BUNNY",
  "gi_ki_tan_mask/mask_keaton": "MASK_KEATON", "gi_mask09/mask_garo": "MASK_GARO", "gi_mask10/mask_romani": "MASK_ROMANI",
  "gi_mask11/mask_circus_leader": "MASK_CIRCUS_LEADER", "gi_mask12/mask_postman": "MASK_POSTMAN",
  "gi_mask13/mask_couple": "MASK_COUPLE", "gi_mask14/mask_great_fairy": "MASK_GREAT_FAIRY",
  "gi_mask15/mask_gibdo": "MASK_GIBDO", "gi_mask16/mask_don_gero": "MASK_DON_GERO", "gi_mask17/mask_kamaro": "MASK_KAMARO",
  "gi_truth_mask/mask_truth": "MASK_TRUTH", "gi_stonemask/mask_stone": "MASK_STONE", "gi_mask20/mask_bremen": "MASK_BREMEN",
  "gi_mask21/mask_blast": "MASK_BLAST", "gi_mask22/mask_scents": "MASK_SCENTS", "gi_mask05/mask_kafeis_mask": "MASK_KAFEIS_MASK",
  "gi_mssa/mask_sun": "MASK_SUN", "bsmask/gRemainsOdolwaDL": "REMAINS_ODOLWA", "bsmask/gRemainsGohtDL": "REMAINS_GOHT",
  "bsmask/gRemainsGyorgDL": "REMAINS_GYORG", "bsmask/gRemainsTwinmoldDL": "REMAINS_TWINMOLD",
  "gi_fish/fish": "FISH", "gi_insect/bug": "BUG", "gi_ghost/big_poe": "BIG_POE", "gi_ghost/poe": "POE", "gi_bottle_15/zora_egg": "ZORA_EGG",
  "gi_gold_dust/gold_dust": "GOLD_DUST", "gi_magicmushroom/mushroom": "MUSHROOM", "gi_bottle_16/seahorse": "SEAHORSE",
  "gi_loach/hylian_loach": "HYLIAN_LOACH", "gi_reserve01/deed_land": "DEED_LAND", "gi_reserve01/deed_swamp": "DEED_SWAMP",
  "gi_reserve01/deed_mountain": "DEED_MOUNTAIN", "gi_reserve01/deed_ocean": "DEED_OCEAN",
  "gi_reserve_b_00/room_key": "ROOM_KEY", "gi_reserve_b_01/letter_mama": "LETTER_TO_MAMA",
  "gi_reserve_c_00/letter_to_kafei": "LETTER_TO_KAFEI", "gi_reserve_c_01/pendant_of_memories": "PENDANT_OF_MEMORIES",
  "gi_fieldmap/tingle_map": "TINGLE_MAP_CLOCK_TOWN TINGLE_MAP_WOODFALL TINGLE_MAP_SNOWHEAD TINGLE_MAP_ROMANI_RANCH " +
    "TINGLE_MAP_GREAT_BAY TINGLE_MAP_STONE_TOWER",
  "ice_block/gIceBlockIceBergDL": "ICE_TRAP",
};
const GOT = {};
for (const [id, names] of Object.entries(GI)) for (const n of names.split(" ")) GOT["GI_" + n] = OF(id);
// The same items by the drawings' own names (a pot's drops, a pickup, the pictures the pages name)
const SAME = {
  "item:": { rupee_green: "RUPEE_GREEN", rupee_blue: "RUPEE_BLUE", rupee_red: "RUPEE_RED", rupee_purple: "RUPEE_PURPLE",
             rupee_silver: "RUPEE_SILVER", rupee_huge: "RUPEE_HUGE", heart: "RECOVERY_HEART", heart_piece: "HEART_PIECE",
             heart_container: "HEART_CONTAINER", magic_small: "MAGIC_JAR_SMALL", magic_big: "MAGIC_JAR_BIG",
             deku_nuts: "DEKU_NUTS_5", bombs: "BOMBS_5", bombchus: "BOMBCHUS_10", deku_stick: "DEKU_STICKS_1",
             arrows: "ARROWS_30", small_key: "KEY_SMALL", boss_key: "KEY_BOSS", map: "MAP", compass: "COMPASS" },
  "gi:": { "rupee-green": "RUPEE_GREEN", heart: "RECOVERY_HEART", key: "KEY_SMALL", mask: "MASK_KEATON",
           book: "BOMBERS_NOTEBOOK", bombs: "BOMBS_5", sword: "SWORD_KOKIRI", shield: "SHIELD_HERO" },
};
for (const [pre, names] of Object.entries(SAME)) for (const [n, gi] of Object.entries(names)) ICONS[pre + n] = GOT["GI_" + gi];

// A picture's models, or null: none is the game's (or this runtime's list has it not)
export function iconOf(name) {
  if (typeof name !== "string") return null;
  const slash = name.indexOf("/GI_");
  const it = slash !== -1 ? GOT[name.slice(slash + 1)] : Object.hasOwn(ICONS, name) ? ICONS[name] : null;
  return it && (it.piece || it.parts.every((p) => modelOf(p.id))) ? it : null;
}
export const iconNames = () => [...Object.keys(ICONS), ...Object.keys(GOT).map((n) => "gi:thing/" + n)];
