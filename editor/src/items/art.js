// The items' pictures for simple mode (src/ui/art.js): what an item does (use:none, heal, magic, rupees, flag, shot,
// fire, swing, mask), a mask's power, the palette's Items category and its New item, and a small picture for each kind
// of the game's items a person gives or sells (gi:<kind>: a gem, a heart, bombs, a key...; giArt(name) picks one by
// its GI_ name). Our own simple drawings, on a 48 by 48 grid.
import { registerArt } from "../ui/art.js";
import { svg } from "../people/art.js";

const INK = "#1d2330";
const HEART = "M24 41S6 30 6 17a9 9 0 0 1 18-3 9 9 0 0 1 18 3c0 13-18 24-18 24z";
const gem = (c) => svg(`<path d="M24 4l11 9v22l-11 9-11-9V13z" fill="${c}"/><path d="M24 4v40M13 13l11 8 11-8"
  fill="none" stroke-width="2"/><path d="M18 14l6 4" fill="none" stroke="#ffffff" stroke-width="2.5"/>`);
const jar = (c) => svg(`<path d="M18 6h12v6l7 10v16a4 4 0 0 1-4 4H15a4 4 0 0 1-4-4V22l7-10z" fill="${c}"/>
  <path d="M16 6h16" fill="none" stroke-width="3"/><path d="M16 26v8" fill="none" stroke="#ffffff" stroke-width="3"/>`);
const bottle = (c) => svg(`<path d="M19 4h10v9c6 3 9 8 9 14v13a4 4 0 0 1-4 4H14a4 4 0 0 1-4-4V27c0-6 3-11 9-14z"
  fill="#eef6ff"/><path d="M11 27h26v13a4 4 0 0 1-4 4H15a4 4 0 0 1-4-4z" fill="${c}"/><path d="M18 4h12"
  fill="none" stroke-width="3"/>`);
const arrow = (c) => svg(`<path d="M8 40 36 12" fill="none" stroke-width="3.5"/><path d="M30 8h12v12z" fill="${c}"/>
  <path d="M6 32l4 6 6 4M10 28l4 6 6 4" fill="none" stroke="#c98a4b" stroke-width="2.5"/>`);
const mask = (c) => svg(`<path d="M7 12c10-5 24-5 34 0 0 16-8 28-17 28S7 28 7 12z" fill="${c}"/>
  <path d="M14 21l6 1M34 21l-6 1M19 31c3 2 7 2 10 0" fill="none" stroke-width="3"/>`);

const PICTURES = {
  "rupee-green": gem("#4fd36a"), "rupee-blue": gem("#4f8fff"), "rupee-red": gem("#ff5a5a"),
  "rupee-purple": gem("#b065e8"), "rupee-silver": gem("#d6dce6"), "rupee-gold": gem("#ffc93a"),
  heart: svg(`<path d="${HEART}" fill="#ff6b7d"/>`),
  "heart-piece": svg(`<path d="${HEART}" fill="#e3e6eb"/><path d="M24 14a9 9 0 0 1 18 3c0 6-4 12-9 16l-9-7z"
    fill="#ff6b7d"/>`),
  "heart-container": svg(`<path d="M8 8h32v32H8z" fill="#d8f0ff" stroke="#3fa9f5"/><path d="M24 36S12 29 12 20a6 6 0
    0 1 12-2 6 6 0 0 1 12 2c0 9-12 16-12 16z" fill="#ff6b7d"/>`),
  magic: jar("#6fdc7a"),
  bombs: svg(`<circle cx="22" cy="28" r="14" fill="#4a5a78"/><path d="M31 17l5-5" fill="none" stroke-width="4"/>
    <path d="M37 11l3-3M38 4v3M44 10h-3" fill="none" stroke="#ffb02e" stroke-width="2.5"/><path d="M15 24a7 7 0 0 1 5-5"
    fill="none" stroke="#ffffff" stroke-width="2.5"/>`),
  arrows: arrow("#c9d2df"), "arrow-fire": arrow("#ff8a3d"), "arrow-ice": arrow("#8fd3ff"), "arrow-light": arrow("#ffe68a"),
  nuts: svg(`<circle cx="17" cy="26" r="10" fill="#c98a4b"/><circle cx="31" cy="22" r="10" fill="#e0a868"/>`),
  stick: svg(`<path d="M10 40 38 8" fill="none" stroke="#c98a4b" stroke-width="7"/><path d="M10 40 38 8" fill="none"
    stroke-width="1.5"/>`),
  beans: svg(`<path d="M14 30c-4-8 2-18 10-16 6 2 4 10 0 14-3 3-7 6-10 2z" fill="#a46a3c"/><path d="M28 36c-2-6 4-12
    10-10 5 2 3 8-1 11-3 2-7 3-9-1z" fill="#c98a4b"/>`),
  keg: svg(`<path d="M12 10h24l3 14-3 14H12L9 24z" fill="#c98a4b"/><path d="M10 17h28M10 31h28" fill="none"/>
    <path d="M24 10V4" fill="none" stroke-width="3"/>`),
  key: svg(`<circle cx="15" cy="15" r="9" fill="#ffc93a"/><circle cx="15" cy="15" r="3.5" fill="#fff6d6"/>
    <path d="M21 21l19 19M31 31l5-5M36 36l5-5" fill="none" stroke-width="4"/>`),
  "boss-key": svg(`<circle cx="15" cy="15" r="11" fill="#ff8a3d"/><circle cx="15" cy="15" r="4" fill="#ffe0c0"/>
    <path d="M22 22l19 19M30 30l6-6M36 36l6-6" fill="none" stroke-width="5"/>`),
  sword: svg(`<path d="M38 6 16 28l4 4L42 10l-1-3z" fill="#d6dce6"/><path d="M10 26l12 12" fill="none"
    stroke-width="5"/><path d="M14 34 6 42" fill="none" stroke="#c98a4b" stroke-width="5"/>`),
  shield: svg(`<path d="M24 4l17 6c0 16-6 28-17 34C13 38 7 26 7 10z" fill="#4f8fff"/><path d="M24 12v24M15 20h18"
    fill="none" stroke="#ffffff" stroke-width="3"/>`),
  bag: svg(`<path d="M12 18c0-4 5-6 12-6s12 2 12 6l3 18c0 5-7 8-15 8S9 41 9 36z" fill="#c98a4b"/><path d="M16 12l3-6h10
    l3 6" fill="#e0a868"/>`),
  bottle: bottle("#eef6ff"), "potion-red": bottle("#ff5a5a"), "potion-green": bottle("#6fdc7a"),
  "potion-blue": bottle("#4f8fff"), milk: bottle("#ffffff"),
  mask: mask("#ffe68a"),
  ocarina: svg(`<path d="M5 27c0-7 8-11 18-11 6 0 9-6 14-6 5 0 7 4 6 9-1 11-9 19-22 19C11 38 5 34 5 27z" fill="#6fa8ff"/>
    <path d="M35 11l4-6" fill="none" stroke-width="4"/><path d="M14 27h.1M21 25h.1M28 23h.1M18 32h.1M25 31h.1" fill="none"
    stroke-width="4"/>`),
  book: svg(`<path d="M10 6h26v36H10z" fill="#4f8fff"/><path d="M14 6v36M18 14h14" fill="none"/>`),
  hook: svg(`<path d="M8 40l18-18" fill="none" stroke-width="5"/><path d="M26 22 30 8l6 6-6 2 12-2-8 12-2-6z"
    fill="#c9d2df"/>`),
  lens: svg(`<circle cx="20" cy="20" r="13" fill="#b591e8"/><circle cx="20" cy="20" r="7" fill="#e7dbff"/>
    <path d="M30 30l12 12" fill="none" stroke-width="5"/>`),
  box: svg(`<path d="M6 14h36v26H6z" fill="#8a97ab"/><circle cx="24" cy="27" r="8" fill="#d8f0ff"/><path d="M12 14l3-6h8
    l3 6" fill="#c9d2df"/>`),
  tear: svg(`<path d="M24 4c8 12 14 18 14 26a14 14 0 0 1-28 0c0-8 6-14 14-26z" fill="#8fd3ff"/>`),
  thing: svg(`<path d="M24 5l5 12 13 1-10 8 3 13-11-7-11 7 3-13-10-8 13-1z" fill="#ffd84a"/>`),
};
for (const [kind, picture] of Object.entries(PICTURES)) registerArt("gi:" + kind, picture);

// A GI_ name's picture: its art's name (its kind's drawing, then the item itself, for its own from the ROM)
const BY_NAME = [
  [/^GI_RUPEE_GREEN$/, "rupee-green"], [/^GI_RUPEE_BLUE$/, "rupee-blue"], [/^GI_RUPEE_(RED|10)$/, "rupee-red"],
  [/^GI_RUPEE_PURPLE$/, "rupee-purple"], [/^GI_RUPEE_SILVER$/, "rupee-silver"], [/^GI_RUPEE/, "rupee-gold"],
  [/^GI_RECOVERY_HEART$/, "heart"], [/^GI_HEART_PIECE$/, "heart-piece"], [/^GI_HEART_CONTAINER$/, "heart-container"],
  [/^GI_MAGIC/, "magic"], [/^GI_(BOMB|BOMBCHU)/, "bombs"], [/^GI_ARROW_FIRE$/, "arrow-fire"],
  [/^GI_ARROW_ICE$/, "arrow-ice"], [/^GI_ARROW_LIGHT$/, "arrow-light"], [/^GI_(ARROWS|QUIVER)/, "arrows"],
  [/^GI_DEKU_NUT/, "nuts"], [/^GI_DEKU_STICK/, "stick"], [/^GI_MAGIC_BEANS$/, "beans"], [/^GI_POWDER_KEG$/, "keg"],
  [/^GI_KEY_BOSS$/, "boss-key"], [/^GI_KEY/, "key"], [/^GI_SWORD/, "sword"], [/^GI_SHIELD/, "shield"],
  [/^GI_(BOMB_BAG|WALLET)/, "bag"], [/^GI_POTION_RED/, "potion-red"], [/^GI_POTION_GREEN/, "potion-green"],
  [/^GI_POTION_BLUE/, "potion-blue"], [/^GI_(MILK|CHATEAU)/, "milk"], [/^GI_MASK/, "mask"], [/^GI_OCARINA/, "ocarina"],
  [/^GI_(BOTTLE|SPRING_WATER|HOT_SPRING_WATER|FAIRY|FISH|BUG|POE|BIG_POE|MUSHROOM)$/, "bottle"],
  [/^GI_BOMBERS_NOTEBOOK$/, "book"], [/^GI_HOOKSHOT$/, "hook"], [/^GI_LENS/, "lens"], [/^GI_PICTOGRAPH/, "box"],
  [/^GI_MOONS_TEAR$/, "tear"],
];
export function giArt(name) {
  const hit = BY_NAME.find(([re]) => re.test(String(name || "")));
  return `gi:${hit ? hit[1] : "thing"}/${name}`;
}

// ----------------------------------------------------------------------------------------------- what items do
export const USE_ART = {
  none: svg(`<circle cx="24" cy="20" r="12" fill="#ffc93a"/><path d="M17 31l-5 12 6-3 4 5 2-13M31 31l5 12-6-3-4 5-2-13"
    fill="#e05555"/><path d="M24 13l2 4.5 4.8.4-3.6 3.2 1 4.8L24 23.4l-4.2 2.5 1-4.8-3.6-3.2 4.8-.4z" fill="#fff6d6"
    stroke-width="1.6"/>`),
  heal: svg(`<path d="${HEART}" fill="#ff6b7d"/><path d="M24 17v12M18 23h12" fill="none" stroke="#fff"
    stroke-width="3.5"/>`),
  magic: jar("#6fdc7a"),
  rupees: gem("#4fd36a"),
  flag: svg(`<path d="M10 42V6" fill="none" stroke-width="4"/><path d="M12 8h26l-6 8 6 8H12z" fill="#ffd84a"/>
    <path d="M34 34l3 6 3-6 6-3-6-3-3-6-3 6-6 3z" fill="#8fd3ff" stroke-width="1.8"/>`),
  shot: svg(`<path d="M4 30h18M8 22h12" fill="none" stroke="#ffb02e" stroke-width="3"/><path d="M33 13l3 8 9 1-7 5 2 9
    -7-5-8 5 2-9-7-5 9-1z" fill="#ffe68a" stroke-width="2"/>`),
  fire: svg(`<path d="M3 31h14M6 23h9" fill="none" stroke="#ff8a3d" stroke-width="3"/><path d="M31 43c-7 0-11-5-11-11
    0-7 5-10 6-17 3 2 5 6 5 9 1-2 2-4 2-7 5 4 9 9 9 15 0 6-4 11-11 11z" fill="#ff8a3d"/>`),
  swing: svg(`<path d="M24 6a18 18 0 1 1-17 12" fill="none" stroke="#4f8fff" stroke-width="5"/><path d="M2 14l6 6 6-7z"
    fill="#4f8fff"/><circle cx="24" cy="24" r="5" fill="#ffd08a"/>`),
  mask: mask("#ffe68a"),
};
export const USE_WORDS = {
  none: ["Keepsake", "Link keeps it and shows it: a key, a letter, a token"],
  heal: ["Heals", "Gives Link hearts back"],
  magic: ["Magic", "Fills his magic meter"],
  rupees: ["Rupees", "Turns into Rupees for his wallet"],
  flag: ["Makes it happen", "Using it makes something happen: a door opens, a thing appears"],
  shot: ["Shoots", "Fires a shot the way Link faces"],
  fire: ["Fire", "Fires a flame that lights torches and burns"],
  swing: ["Spin", "Strikes all round Link"],
  mask: ["Mask", "Worn on Link's face, with a power"],
  throw: ["Throws", "Flies out, strikes, and comes back to Link's hand with what it touched"],
  smash: ["Smashes", "A heavy blow on the ground: it breaks what a bomb breaks"],
  guard: ["Shields", "For a while nothing hurts Link"],
  return: ["Goes back", "Marks the spot Link stands on; used again, takes him back there"],
};
Object.assign(USE_ART, {
  throw: svg(`<path d="M8 12c14-6 26 2 30 26l-8 2C27 24 20 19 10 20z" fill="#e0a868"/><path d="M12 38c-6-4-7-10-4-16M12 38
    l-7-1M12 38l1-7" fill="none" stroke="#4f8fff" stroke-width="3"/>`),
  smash: svg(`<path d="M22 6h18v14H22z" fill="#8a97ab"/><path d="M26 20 12 36" fill="none" stroke="#c98a4b"
    stroke-width="6"/><path d="M24 42h18M28 36l2-5M38 37l4-4" fill="none" stroke="#ffb02e" stroke-width="3"/>`),
  guard: svg(`<circle cx="24" cy="24" r="19" fill="#cfe6ff" stroke="#4f8fff"/><path d="M24 11l10 4c0 11-4 17-10 21-6-4-10-10
    -10-21z" fill="#4f8fff"/>`),
  return: svg(`<path d="M38 26a14 14 0 1 1-5-12" fill="none" stroke="#4fbf5a" stroke-width="4"/><path d="M34 4v11H23"
    fill="none" stroke="#4fbf5a" stroke-width="4"/><path d="M24 34s-7-7-7-12a7 7 0 0 1 14 0c0 5-7 12-7 12z"
    fill="#ffc93a"/>`),
});
for (const [kind, picture] of Object.entries(USE_ART)) registerArt("use:" + kind, picture);

registerArt("power:run", svg(`<path d="M6 18h12M3 26h12M6 34h12" fill="none" stroke="#4f8fff" stroke-width="3"/>
  <path d="M22 36l6-10 8 3 4-8-7-6-9 2" fill="none" stroke-width="4"/><circle cx="33" cy="9" r="4" fill="#ffd08a"/>`));
registerArt("power:jump", svg(`<path d="M24 42V22M16 30l8-8 8 8" fill="none" stroke="#4fbf5a" stroke-width="4"/>
  <circle cx="24" cy="10" r="5" fill="#ffd08a"/><path d="M10 44h28" fill="none" stroke="#8a97ab" stroke-width="3"/>`));
registerArt("power:hover", svg(`<path d="M12 10h12v14l12 4v8H12z" fill="#ffc93a"/><path d="M10 42h28M16 47h16"
  fill="none" stroke="#4f8fff" stroke-width="3"/>`));
registerArt("power:glide", svg(`<path d="M6 30C10 12 26 6 42 8c0 16-10 28-28 28" fill="#6fdc7a"/><path d="M8 40
  34 14" fill="none" stroke-width="3"/>`));
registerArt("power:safe_fall", svg(`<path d="M8 22a16 16 0 0 1 32 0z" fill="#ff9aa6"/><path d="M8 22l16 14 16-14M24 22v14"
  fill="none" stroke-width="2"/><circle cx="24" cy="40" r="4" fill="#ffd08a"/>`));
registerArt("item:used-up", svg(`<path d="M10 14h28l-3 28H13z" fill="#c9d2df"/><path d="M6 14h36" fill="none"
  stroke-width="3"/><path d="M18 8h12v6H18z" fill="#e3e6eb"/>`));
registerArt("cat:items", svg(`<path d="M8 20h32v22H8z" fill="#4fb4ff"/><path d="M5 14h38v8H5z" fill="#8fd3ff"/>
  <path d="M21 14h6v28h-6z" fill="#ffd84a"/><path d="M24 14c-4-6-10-8-11-4s6 4 11 4c5 0 12 0 11-4s-7-2-11 4z"
  fill="#ffd84a"/>`));
registerArt("item:new", svg(`<path d="M8 12h32v28H8z" fill="#ffffff" stroke-dasharray="5 4"/><path d="M24 18v16M16
  26h16" fill="none" stroke="#1d6b67" stroke-width="4"/>`));
registerArt("item:chest", svg(`<path d="M6 20h36v20H6z" fill="#c98a4b"/><path d="M6 20c0-8 6-12 18-12s18 4 18 12z"
  fill="#e0a868"/><path d="M20 20h8v8h-8z" fill="#ffd84a"/>`));
registerArt("item:lies", svg(`<ellipse cx="24" cy="38" rx="16" ry="5" fill="#c9d2df"/><path d="M24 6l9 8v16l-9 7-9-7V14z"
  fill="#ffd84a"/>`));
registerArt("item:sold", svg(`<path d="M8 20h32v22H8z" fill="#f4e7c8"/><path d="M5 8h38l-2 12H7z" fill="#4fb4ff"/>
  <path d="M15 8l-2 12M24 8v12M33 8l2 12" fill="none" stroke-width="2"/><path d="M24 25l5 4v8l-5 4-5-4v-8z"
  fill="#4fd36a" stroke-width="2"/>`));
registerArt("item:given", svg(`<path d="M7 9h34a4 4 0 0 1 4 4v16a4 4 0 0 1-4 4H22l-9 8v-8H7a4 4 0 0 1-4-4V13a4 4 0 0 1
  4-4z" fill="#ffffff"/><path d="M17 15h14v12H17z" fill="#ff7a8a"/><path d="M24 15v12" fill="none" stroke="#ffd84a"
  stroke-width="3"/>`));
