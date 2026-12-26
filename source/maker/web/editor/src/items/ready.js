// The palette's ready-made items: each an item that already does something, made the project's own and laid down where
// it's clicked, then opened like any other (its picture, what it does and its numbers are all the maker's to change).
// Its picture and what flies are Ocarina of Time's where the maker has that game (`icon`, `model`); without it, one of
// this game's (`plain`) or what the item does. The project gets each once: laid again, it's the same item.
import { store } from "../store.js";
import { oot } from "../app/rom.js";
import { registerPart } from "../rooms/palette.js";
import { fitsThing } from "../rooms/easy-parts.js";
import { spotOf } from "../people/easy.js";
import { layItem } from "./easy.js";
import { itemRef } from "./pics.js";
import { onOotIcons, ootIconUrl } from "./oot.js";
import { registerArt } from "../ui/art.js";

export const READY = [
  { id: "boomerang", name: "Boomerang", tip: "Flies out, strikes, and comes back with what it touches",
    icon: "oot:boomerang", item: { use: "throw", damage: 1, speed: 20, reach: 360 }, model: "oot:gi_boomerang/boomerang" },
  { id: "hammer", name: "Hammer", tip: "A heavy blow: it breaks what a bomb breaks", icon: "oot:megaton_hammer",
    item: { use: "smash", damage: 4, reach: 90, model: "gi_stick/deku_stick" }, model: "oot:gi_hammer/hammer" },
  { id: "slingshot", name: "Slingshot", tip: "Shoots seeds, straight and fast", icon: "oot:slingshot",
    item: { use: "shot", damage: 1, speed: 36, reach: 700, color: [230, 210, 140] } },
  { id: "ring_of_fire", name: "Ring of Fire", tip: "Fire all round Link, for magic", icon: "oot:dins_fire",
    plain: "ITEM_ARROW_FIRE", item: { use: "swing", element: "fire", damage: 4, reach: 200, cost: 12, color: [255, 120, 30] } },
  { id: "wind_home", name: "Wind Home", tip: "Marks a spot, then takes Link back to it, for magic",
    icon: "oot:farores_wind", item: { use: "return", cost: 12 } },
  { id: "light_shield", name: "Shield of Light", tip: "For a while nothing hurts Link, for magic",
    icon: "oot:nayrus_love", item: { use: "guard", seconds: 20, cost: 24 } },
  { id: "ice_shot", name: "Ice Shot", tip: "A shot that freezes, for magic", icon: "oot:ice_arrow",
    plain: "ITEM_ARROW_ICE", item: { use: "shot", element: "ice", damage: 2, speed: 30, reach: 700, cost: 4,
      color: [150, 220, 255] } },
  { id: "light_shot", name: "Light Shot", tip: "A shot of light, strong against the dark, for magic",
    icon: "oot:light_arrow", plain: "ITEM_ARROW_LIGHT", item: { use: "shot", element: "light", damage: 4, speed: 34,
      reach: 900, cost: 8, color: [255, 250, 190] } },
  { id: "great_sword", name: "Great Sword", tip: "A wide, mighty swing all round Link", icon: "oot:biggoron_sword",
    plain: "ITEM_SWORD_GREAT_FAIRY", item: { use: "swing", damage: 4, reach: 130 } },
  { id: "hover_boots", name: "Hover Boots", tip: "Off a ledge, Link stays up a while", icon: "oot:hover_boots",
    item: { use: "mask", power: "hover" } },
  { id: "running_hood", name: "Running Hood", tip: "Link runs faster while he wears it", icon: "oot:bunny_hood",
    plain: "ITEM_MASK_BUNNY", item: { use: "mask", power: "run" } },
  { id: "red_potion", name: "Red Potion", tip: "Gives all of Link's hearts back, once", icon: "oot:red_potion",
    plain: "ITEM_POTION_RED", item: { use: "heal", amount: 320, consumed: true } },
  { id: "green_potion", name: "Green Potion", tip: "Fills Link's magic, once", icon: "oot:green_potion",
    plain: "ITEM_POTION_GREEN", item: { use: "magic", amount: 96, consumed: true } },
];

const arr = (v) => (Array.isArray(v) ? v : []);
const mine = (id) => arr(store.project && store.project.items).find((x) => x && itemRef(x) === id);

// It as the project's own item
export function readyItem(r) {
  const has = oot.state === "ok";
  return { id: r.id, name: r.name, about: `You got the ${r.name}!`, ...r.item,
           ...(has ? { icon: r.icon } : r.plain ? { icon: r.plain } : {}), ...(has && r.model ? { model: r.model } : {}) };
}

let slots = null;
export const readySlots = (n) => { slots = n; };

// Each one's picture in the palette: Ocarina's where it's here, else what it does
function register() {
  READY.forEach((r, i) => {
    const src = ootIconUrl(r.icon);
    let art = "use:" + r.item.use;
    if (r.item.element && r.item.element !== "none") art = { fire: "use:fire", ice: "gi:arrow-ice", light: "gi:arrow-light" }[
      r.item.element] || art;
    if (r.item.power) art = "power:" + r.item.power;
    if (src) {
      art = `itemready:${r.id}`;
      registerArt(art, `<svg viewBox="0 0 48 48" xmlns="http://www.w3.org/2000/svg"><image href="${src}"
        x="4" y="4" width="40" height="40" style="image-rendering:pixelated" /></svg>`);
    }
    registerPart({
      id: `item:ready:${r.id}`, category: "items", label: r.name, art, order: 2000 + i, tip: r.tip,
      shown: () => !mine(r.id),  // (once it's the project's, it's there as one of its own)
      fits: (ctx) => (slots !== null && arr(store.project.items).length >= slots ?
        "The project has all the items it can hold." : fitsThing(ctx)),
      place: (ctx) => store.batch(`put the ${r.name} here`, () => {
        if (!mine(r.id)) store.set("/items", [...arr(store.get("/items")), readyItem(r)]);
        return layItem(ctx.ptr, r.id, spotOf(ctx));
      }),
    });
  });
}
register();
onOotIcons(register);
