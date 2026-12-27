// What the puzzles and people parts put in a room, in words: the game's items by their get-item names, the drops of
// a pot or a crate, a pickup's items, the enemies and what they're like, a person's looks, the half-days. The names
// are the game's own (its items, its people); the kinds and their keys are makerkit's (makerkit/parts/puzzles.py,
// people.py), each list here in the order the maker reads it.
import { creatureName } from "../boss/fighters.js";
import { manifest } from "../manifest.js";
import { modelName } from "../models/catalog.js";
import { enemyWords } from "./enemies.js";
import { propNoun } from "../props/words.js";
import { isGate, isPlatform } from "../rooms/movers.js";

// The game's items by their GI_ names: [name, its group]
const GI = {
  GI_RUPEE_GREEN: ["Green Rupee (1)", "Rupees"], GI_RUPEE_BLUE: ["Blue Rupee (5)", "Rupees"],
  GI_RUPEE_10: ["10 Rupees", "Rupees"], GI_RUPEE_RED: ["Red Rupee (20)", "Rupees"],
  GI_RUPEE_PURPLE: ["Purple Rupee (50)", "Rupees"], GI_RUPEE_SILVER: ["Silver Rupee (100)", "Rupees"],
  GI_RUPEE_HUGE: ["Huge Rupee (200)", "Rupees"],
  GI_RECOVERY_HEART: ["Recovery Heart", "Hearts and magic"], GI_HEART_PIECE: ["Piece of Heart", "Hearts and magic"],
  GI_HEART_CONTAINER: ["Heart Container", "Hearts and magic"],
  GI_MAGIC_JAR_SMALL: ["Small Magic Jar", "Hearts and magic"], GI_MAGIC_JAR_BIG: ["Large Magic Jar", "Hearts and magic"],
  GI_BOMBS_1: ["A Bomb", "Ammunition"], GI_BOMBS_5: ["5 Bombs", "Ammunition"], GI_BOMBS_10: ["10 Bombs", "Ammunition"], GI_BOMBS_20: ["20 Bombs", "Ammunition"],
  GI_BOMBS_30: ["30 Bombs", "Ammunition"], GI_BOMBCHUS_1: ["A Bombchu", "Ammunition"],
  GI_BOMBCHUS_5: ["5 Bombchus", "Ammunition"],
  GI_BOMBCHUS_10: ["10 Bombchus", "Ammunition"], GI_BOMBCHUS_20: ["20 Bombchus", "Ammunition"],
  GI_ARROWS_10: ["10 Arrows", "Ammunition"], GI_ARROWS_30: ["30 Arrows", "Ammunition"],
  GI_ARROWS_40: ["40 Arrows", "Ammunition"], GI_ARROWS_50: ["50 Arrows", "Ammunition"],
  GI_DEKU_STICKS_1: ["A Deku Stick", "Ammunition"], GI_DEKU_NUTS_1: ["A Deku Nut", "Ammunition"],
  GI_DEKU_NUTS_5: ["5 Deku Nuts", "Ammunition"],
  GI_DEKU_NUTS_10: ["10 Deku Nuts", "Ammunition"], GI_MAGIC_BEANS: ["Magic Beans", "Ammunition"],
  GI_POWDER_KEG: ["Powder Keg", "Ammunition"],
  GI_KEY_SMALL: ["Small Key", "Keys"], GI_KEY_BOSS: ["Boss Key", "Keys"],
  GI_SWORD_KOKIRI: ["Kokiri Sword", "Gear"], GI_SWORD_RAZOR: ["Razor Sword", "Gear"],
  GI_SWORD_GILDED: ["Gilded Sword", "Gear"], GI_SWORD_GREAT_FAIRY: ["Great Fairy's Sword", "Gear"],
  GI_SHIELD_HERO: ["Hero's Shield", "Gear"],
  GI_SHIELD_MIRROR: ["Mirror Shield", "Gear"], GI_BOMB_BAG_20: ["Bomb Bag (20)", "Gear"],
  GI_BOMB_BAG_30: ["Big Bomb Bag (30)", "Gear"], GI_BOMB_BAG_40: ["Biggest Bomb Bag (40)", "Gear"],
  GI_QUIVER_30: ["Bow and Quiver (30)", "Gear"], GI_QUIVER_40: ["Big Quiver (40)", "Gear"],
  GI_QUIVER_50: ["Biggest Quiver (50)", "Gear"], GI_WALLET_ADULT: ["Adult's Wallet", "Gear"],
  GI_WALLET_GIANT: ["Giant's Wallet", "Gear"],
  GI_HOOKSHOT: ["Hookshot", "Items"], GI_LENS_OF_TRUTH: ["Lens of Truth", "Items"],
  GI_PICTOGRAPH_BOX: ["Pictograph Box", "Items"], GI_ARROW_FIRE: ["Fire Arrow", "Items"],
  GI_ARROW_ICE: ["Ice Arrow", "Items"], GI_ARROW_LIGHT: ["Light Arrow", "Items"],
  GI_OCARINA_OF_TIME: ["Ocarina of Time", "Items"], GI_BOMBERS_NOTEBOOK: ["Bombers' Notebook", "Items"],
  GI_BOTTLE: ["Empty Bottle", "Bottles"], GI_POTION_RED_BOTTLE: ["Bottle of Red Potion", "Bottles"],
  GI_POTION_RED: ["Red Potion", "Bottles"], GI_POTION_GREEN: ["Green Potion", "Bottles"],
  GI_POTION_BLUE: ["Blue Potion", "Bottles"], GI_MILK_BOTTLE: ["Bottle of Milk", "Bottles"],
  GI_MILK: ["Milk", "Bottles"], GI_CHATEAU_BOTTLE: ["Bottle of Chateau Romani", "Bottles"],
  GI_CHATEAU: ["Chateau Romani", "Bottles"], GI_FAIRY: ["Fairy", "Bottles"], GI_FISH: ["Fish", "Bottles"],
  GI_BUG: ["Bugs", "Bottles"], GI_POE: ["Poe", "Bottles"], GI_BIG_POE: ["Big Poe", "Bottles"],
  GI_SPRING_WATER: ["Spring Water", "Bottles"], GI_HOT_SPRING_WATER: ["Hot Spring Water", "Bottles"],
  GI_ZORA_EGG: ["Zora Egg", "Bottles"], GI_GOLD_DUST: ["Gold Dust", "Bottles"],
  GI_MUSHROOM: ["Magical Mushroom", "Bottles"], GI_SEAHORSE: ["Seahorse", "Bottles"],
  GI_HYLIAN_LOACH: ["Hylian Loach", "Bottles"],
  GI_MASK_DEKU: ["Deku Mask", "Masks"], GI_MASK_GORON: ["Goron Mask", "Masks"], GI_MASK_ZORA: ["Zora Mask", "Masks"],
  GI_MASK_CAPTAIN: ["Captain's Hat", "Masks"], GI_MASK_GIANT: ["Giant's Mask", "Masks"],
  GI_MASK_ALL_NIGHT: ["All-Night Mask", "Masks"], GI_MASK_BUNNY: ["Bunny Hood", "Masks"],
  GI_MASK_KEATON: ["Keaton Mask", "Masks"], GI_MASK_GARO: ["Garo's Mask", "Masks"],
  GI_MASK_ROMANI: ["Romani's Mask", "Masks"], GI_MASK_CIRCUS_LEADER: ["Circus Leader's Mask", "Masks"],
  GI_MASK_POSTMAN: ["Postman's Hat", "Masks"], GI_MASK_COUPLE: ["Couple's Mask", "Masks"],
  GI_MASK_GREAT_FAIRY: ["Great Fairy's Mask", "Masks"], GI_MASK_GIBDO: ["Gibdo Mask", "Masks"],
  GI_MASK_DON_GERO: ["Don Gero's Mask", "Masks"], GI_MASK_KAMARO: ["Kamaro's Mask", "Masks"],
  GI_MASK_TRUTH: ["Mask of Truth", "Masks"], GI_MASK_STONE: ["Stone Mask", "Masks"],
  GI_MASK_BREMEN: ["Bremen Mask", "Masks"], GI_MASK_BLAST: ["Blast Mask", "Masks"],
  GI_MASK_SCENTS: ["Mask of Scents", "Masks"], GI_MASK_KAFEIS_MASK: ["Kafei's Mask", "Masks"],
  GI_MASK_FIERCE_DEITY: ["Fierce Deity's Mask", "Masks"],
  GI_REMAINS_ODOLWA: ["Odolwa's Remains", "Remains"], GI_REMAINS_GOHT: ["Goht's Remains", "Remains"],
  GI_REMAINS_GYORG: ["Gyorg's Remains", "Remains"], GI_REMAINS_TWINMOLD: ["Twinmold's Remains", "Remains"],
  GI_MOONS_TEAR: ["Moon's Tear", "Trading"], GI_DEED_LAND: ["Land Title Deed", "Trading"],
  GI_DEED_SWAMP: ["Swamp Title Deed", "Trading"], GI_DEED_MOUNTAIN: ["Mountain Title Deed", "Trading"],
  GI_DEED_OCEAN: ["Ocean Title Deed", "Trading"], GI_ROOM_KEY: ["Room Key", "Trading"],
  GI_LETTER_TO_MAMA: ["Special Delivery to Mama", "Trading"], GI_LETTER_TO_KAFEI: ["Letter to Kafei", "Trading"],
  GI_PENDANT_OF_MEMORIES: ["Pendant of Memories", "Trading"],
  GI_TINGLE_MAP_CLOCK_TOWN: ["Map of Clock Town", "Maps"], GI_TINGLE_MAP_WOODFALL: ["Map of Woodfall", "Maps"],
  GI_TINGLE_MAP_SNOWHEAD: ["Map of Snowhead", "Maps"], GI_TINGLE_MAP_ROMANI_RANCH: ["Map of Romani Ranch", "Maps"],
  GI_TINGLE_MAP_GREAT_BAY: ["Map of Great Bay", "Maps"], GI_TINGLE_MAP_STONE_TOWER: ["Map of Stone Tower", "Maps"],
  GI_ICE_TRAP: ["An ice trap (it freezes Link)", "Others"],
};
const GROUPS = ["Rupees", "Hearts and magic", "Ammunition", "Keys", "Gear", "Items", "Bottles", "Masks", "Remains",
                "Trading", "Maps", "Others"];

// A GI_ name in words (one the list hasn't: its name, made readable)
export function giWords(name) {
  if (typeof name !== "string") return "";
  if (GI[name]) return GI[name][0];
  const w = name.replace(/^GI_/, "").toLowerCase().replace(/_/g, " ");
  return w.charAt(0).toUpperCase() + w.slice(1);
}

// The game's items the runtime has (its manifest's GI_ values), grouped: [{group, items: [{id, label, value}]}].
// `give`: only those a person gives or sells (the runtime's GIVES: those it names a get-item model for, and the swords,
// whose models are the blade registry's); `chest`: those a chest holds, the same with the keys and the ice trap
// (never the game's GI_POE: what it gives is an empty bottle)
const CHEST_ONLY = ["GI_KEY_SMALL", "GI_KEY_BOSS", "GI_MAP", "GI_COMPASS", "GI_ICE_TRAP"];
export function gameItems({ chest = false, give = false } = {}) {
  const values = (manifest && manifest.values) || {};
  const given = (name) => `EN_MAKER_PERSON_GIVE_OBJECT_${name}` in values || name.startsWith("GI_SWORD_");
  const out = new Map(GROUPS.map((g) => [g, []]));
  for (const [name, value] of Object.entries(values)) {
    if (!name.startsWith("GI_") || name === "GI_MAX" || name === "GI_NONE" || name === "GI_POE") continue;
    if (give && !given(name)) continue;
    if (chest && !given(name) && !CHEST_ONLY.includes(name)) continue;
    const group = GI[name] ? GI[name][1] : "Others";
    out.get(group).push({ id: name, label: giWords(name), value });
  }
  return [...out].filter(([, items]) => items.length).map(([group, items]) => ({
    group, items: items.sort((a, b) => a.value - b.value) }));
}

// A pot's or a crate's drop (makerkit's DROPS), in words
export const DROPS = [
  ["nothing", "Nothing"], ["rupee_green", "A green Rupee"], ["rupee_blue", "A blue Rupee"], ["rupee_red", "A red Rupee"],
  ["rupee_purple", "A purple Rupee"], ["rupee_huge", "A huge Rupee"], ["heart", "A recovery heart"],
  ["hearts_3", "Three recovery hearts"], ["heart_piece", "A Piece of Heart"], ["magic_small", "A little magic"],
  ["magic_big", "A lot of magic"], ["fairy", "A fairy"], ["deku_nuts", "Deku Nuts"], ["bombs", "Bombs"],
  ["deku_stick", "A Deku Stick"], ["arrows_10", "10 arrows"], ["arrows_30", "30 arrows"],
];

// A pickup on the floor (makerkit's PICKUPS), in words
export const PICKUPS = [
  ["rupee_green", "A green Rupee"], ["rupee_blue", "A blue Rupee"], ["rupee_red", "A red Rupee"],
  ["rupee_purple", "A purple Rupee"], ["rupee_huge", "A huge Rupee"], ["heart", "A recovery heart"],
  ["heart_piece", "A Piece of Heart"], ["magic_small", "A little magic"], ["magic_big", "A lot of magic"],
  ["deku_nut", "A Deku Nut"], ["deku_nuts", "Ten Deku Nuts"], ["deku_stick", "A Deku Stick"], ["bombs", "Bombs"],
  ["arrows_10", "10 arrows"], ["arrows_30", "30 arrows"], ["small_key", "A small key"],
];

export const wordsOf = (list, key, fallback = "") => {
  const it = list.find(([k]) => k === key);
  return it ? it[1] : fallback || String(key || "");
};

// A person's looks (makerkit's LOOKS): the game's own people
export const LOOKS = [
  ["man", "A carpenter", "a man in a carpenter's clothes, as Mutoh's men are"],
  ["woman", "A woman", "Anju's mother's look"],
  ["child", "A child", "Romani's look"],
  ["old_woman", "An old woman", "the Bomb Shop lady's look"],
  ["goron", "A Goron", "a Goron of the mountain"],
  ["zora", "A Zora", "a Zora of the bay"],
  ["deku", "A business scrub", "a Deku who trades from his flower"],
  ["scholar", "A scholar", "the marine researcher's look"],
];

// The half-days a thing is there (put.schema.json's "half_days", the game's HALFDAYBIT_ bits): 0 is always
export const HALF_DAYS = [
  ["First day", 1 << 7], ["First night", 1 << 6], ["Second day", 1 << 5], ["Second night", 1 << 4],
  ["Third day", 1 << 3], ["Third night", 1 << 2],
];
export const HALF_DAYS_ALL = 0x3ff;  // (and the days before and after the three, which the game counts too)

// A message's words without its marks, its boxes apart, and its choices (the last two or three lines of the box with
// the choices' mark, as the game reads them): {boxes: [words], choices: [line], count}
export function messageWords(text) {
  const t = typeof text === "string" ? text : text && typeof text.text === "string" ? text.text : "";
  const plain = (s) => s.replace(/\{name\}/g, "Link").replace(/\{[^{}]*\}/g, "");
  const boxes = t.split(/\{break(?:-delayed:\d*)?\}/);
  const at = boxes.findIndex((b) => /\{(two|three)-choice\}/.test(b));
  if (at === -1) return { boxes: boxes.map((b) => plain(b).trim()).filter((b, i) => b || i === 0), choices: [], count: 0 };
  const n = /\{two-choice\}/.test(boxes[at]) ? 2 : 3;
  const lines = plain(boxes[at]).split("\n");
  while (lines.length && !lines[lines.length - 1].trim()) lines.pop();
  const choices = lines.slice(Math.max(0, lines.length - n)).map((s) => s.trim());
  const rest = lines.slice(0, Math.max(0, lines.length - n)).join("\n").trim();
  return { boxes: [...boxes.slice(0, at).map((b) => plain(b).trim()), rest].filter((b) => b), choices, count: n };
}

// The three kinds of switch, by what they are
export const SWITCH_WORDS = { floor: "floor switch", crystal: "crystal switch", eye: "eye switch" };

// A thing put in a room, as a few words naming it ("the chest (Purple Rupee)", "mira", "a pot")
export function thingNoun(t) {
  if (!t || typeof t !== "object") return "a thing";
  if (typeof t.name === "string" && t.name) return t.name;
  switch (t.kind) {
    case "chest": return `the chest (${giWords(t.item) || "empty"})`;
    case "switch": return t.big ? "the big floor switch" : `the ${SWITCH_WORDS[t.type] || SWITCH_WORDS.floor}`;
    case "pot": return "a pot";
    case "crate": return t.big ? "a big crate" : "a crate";
    case "torch": return "a torch";
    case "block": return "the push block";
    case "enemy": return enemyWords(t);
    case "pickup": return wordsOf(PICKUPS, t.item || "rupee_green").replace(/^A /, "a ");
    case "event": return "an event";
    case "thing": return isGate(t) ? "the gate" : isPlatform(t) ? "the platform" : t.model ? modelName(t.model) : "a thing";
    case "person": return "a person";
    case "sign": return "a sign";
    case "prop": return "the " + propNoun(t);
    case "item": return `the item ${t.item || ""}`.trim();
    case "boss": return "the boss";
    case "creature": return creatureName(t);
    case "actor": return typeof t.actor === "string" ? t.actor : "an actor";
    default: return "a thing";
  }
}

// A message's text as the project keeps it (its words, or {"text": ..., "box": ...})
export const textOf = (m) => (typeof m === "string" ? m : m && typeof m.text === "string" ? m.text : "");
