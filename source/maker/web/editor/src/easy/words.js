// Simple mode's words (EASY.md, "The words"): what the frame calls each thing of the project, never its id. A name the
// maker gave (a room's, a dungeon's title, an item's) is shown as a name: "room2" as "Room 2", "old_hall" as "Old hall".
import { creatureName, gameFight } from "../boss/fighters.js";
import { modelName } from "../models/catalog.js";
import { ENEMIES } from "../people/enemies.js";
import { SWITCH_WORDS } from "../people/words.js";
import { propNoun } from "../props/words.js";
import { isGate, isPlatform } from "../rooms/movers.js";

const obj = (v) => (v && typeof v === "object" && !Array.isArray(v) ? v : {});
const arr = (v) => (Array.isArray(v) ? v : []);

// A name made readable: underscores and dashes as spaces, a number set apart, the first letter capital
export function pretty(s) {
  const t = String(s == null ? "" : s).replace(/[_-]+/g, " ").replace(/([a-zA-Z])(\d)/g, "$1 $2")
    .replace(/\s+/g, " ").trim();
  return t ? t[0].toUpperCase() + t.slice(1) : t;
}

// A message's words, without the game's marks ({color red}, {break}...), on one line
export function messageWords(project, name) {
  const m = obj(project && project.text)[name];
  const t = typeof m === "string" ? m : m && typeof m.text === "string" ? m.text : "";
  return t.replace(/\{[^}]*\}/g, " ").replace(/\s+/g, " ").trim();
}

export function roomName(room, i = 0) {
  return pretty(room && typeof room.name === "string" && room.name ? room.name : `room ${i + 1}`);
}

// A dungeon by its title card's words (its name where it has none)
export function sceneTitle(project, i) {
  const s = arr(project && project.scenes)[i];
  if (!s) return "A dungeon";
  const t = typeof s.title === "string" ? messageWords(project, s.title) : "";
  return t || pretty(s.name || `dungeon ${i + 1}`);
}

// Its kind in the glossary's words: dungeon, house (indoors), town or field (the game's ordinary kind, under the sky
// or not)
export function sceneKind(scene) {
  const k = scene && scene.kind;
  if (k === "indoors") return "house";
  if (k === "normal") return scene.outdoor ? "field" : "town";
  return "dungeon";
}

export const KIND_ART = { dungeon: "ui:kind-dungeon", house: "ui:kind-house", town: "ui:kind-town",
                          field: "ui:kind-field" };

export const an = (w) => (/^[aeiou]/i.test(w) ? "an " : "a ") + w;

const THING = {
  pot: "pot", crate: "crate", chest: "chest", pickup: "pickup", torch: "torch",
  block: "push block", enemy: "enemy", creature: "creature", person: "person", sign: "signpost", thing: "crystal", event: "rule",
  item: "item", boss: "boss", actor: "part",
};
const PIECE = { column: "column", broken_column: "broken column", block: "block of stone", wall: "wall", arch: "arch",
                stairs: "flight of stairs", spire: "spire", hut: "hut", statue: "statue", obelisk: "obelisk",
                pedestal: "pedestal", fountain: "fountain", well: "well", pavilion: "pavilion", tree: "tree",
                boulder: "boulder", crystals: "crystals", mushroom: "giant mushroom", fence: "fence", lamp: "lamp post",
                table: "table", bookcase: "bookcase" };
const WAY = { door: "door", shutter: "bars", boss: "boss door", hall: "passage", opening: "opening" };

// One of the game's own bosses in a sentence: "Odolwa", "the Wizrobe"
const KINDS_OF = new Set(["wizrobe", "pirate"]);
export const bossName = (f) => (KINDS_OF.has(f.fight) ? "the " + f.name : f.name);

// A thing put in a room, as "the chest", "the keese", "Mira"
export function thingWords(t, project) {
  const o = obj(t);
  if (o.kind === "person" && typeof o.name === "string" && o.name) return pretty(o.name);
  if (o.kind === "creature") return "the " + creatureName(o);
  if (o.kind === "boss" && gameFight(o)) return bossName(gameFight(o));
  if (o.kind === "prop") return "the " + propNoun(o);
  if (o.kind === "enemy" && typeof o.enemy === "string")
    return "the " + (ENEMIES[o.enemy] ? ENEMIES[o.enemy].name : pretty(o.enemy));
  if (o.kind === "item") {
    const it = arr(project && project.items).find((x) => x && (x.id === o.item || x.name === o.item));
    if (it && it.name) return "the " + it.name;
  }
  if (o.kind === "chest" && o.size === "big") return "the big chest";
  if (o.kind === "switch") return "the " + (SWITCH_WORDS[o.type] || SWITCH_WORDS.floor);
  if (o.kind === "thing" && o.model) {
    return "the " + (isGate(o) ? "gate" : isPlatform(o) ? "platform" : modelName(o.model).toLowerCase());
  }
  return "the " + (THING[o.kind] || "part");
}

export const pieceWords = (p) => "the " + (PIECE[obj(p).piece] || "scenery");

// A way between two rooms: "the door between Entry and Gallery"
export function wayWords(scene, w) {
  const o = obj(w);
  const names = arr(o.rooms).map((n) => pretty(n));
  const kind = WAY[o.kind] || "door";
  return names.length === 2 ? `the ${kind} between ${names[0]} and ${names[1]}` : `a ${kind}`;
}

// What a talk is, by who says it: "Mira's conversation"
export function talkWords(project, name) {
  for (const s of arr(project && project.scenes)) {
    for (const r of arr(s && s.rooms)) {
      for (const t of arr(r && r.put)) {
        if (t && t.talk === name && t.kind === "person" && t.name) return `${pretty(t.name)}'s conversation`;
        if (t && t.talk === name && t.kind === "sign") return "a signpost's conversation";
      }
    }
  }
  return "a conversation";
}

export const plural = (n, w, ws = w + "s") => `${n} ${n === 1 ? w : ws}`;
