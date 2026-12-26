// The game's models as the runtime lists them (runtime.json's "models": maker/runtime/parts/models.py), in the words a
// maker reads: each {id, name, group, piece (a loose part of something), object, box (its bounds standing, at the
// world's size), anims, faces, paints...}; and Ocarina of Time's beside them (makerkit's oot_models.json), the same way,
// each id starting "oot:". Only names and numbers are here: what a model looks like is read from the maker's own ROMs
// (shelf.js).
import { manifest, ootModels } from "../manifest.js";
import { oot, rom } from "../app/rom.js";

export const GAMES = [["mm", "Majora's Mask"], ["oot", "Ocarina of Time"]];
export const gameOfModel = (id) => (String(id).startsWith("oot:") ? "oot" : "mm");
// Whether a model can be drawn yet: its game's ROM is here
export const readable = (id) => (gameOfModel(id) === "oot" ? oot : rom).state === "ok";

const all = (game) => (game === "oot" ? ootModels : (manifest && manifest.models) || { groups: [], list: [] });
export const modelList = (game = "mm") => all(game).list;
export const modelGroups = (game = "mm") => all(game).groups;  // [[key, words], ...], in the order they're shown

let byId = null;
export function modelOf(id) {
  if (!byId) byId = new Map([...modelList("mm"), ...modelList("oot")].map((m) => [m.id, m]));
  return byId.get(id) || null;
}
export const modelName = (id) => (modelOf(id) || { name: "A model" }).name;

// Link's animations, for a model of him: [{name, group, addr, frames, loop}]
export const linkMoves = () => (manifest && manifest.animations && manifest.animations.link) || [];
const pretty = (s) => s.charAt(0).toUpperCase() + s.slice(1).replace(/_/g, " ");

// A model's animations: [[its name in the project, its name in words], ...]
export function movesOf(m) {
  if (!m || !m.anims) return [];
  return m.anims === "link" ? linkMoves().map((a) => [a.name, pretty(a.name)]) : m.anims.map((a) => [a[0], a[0]]);
}
export const LINK_IDLE = "stand_empty_handed";
export const firstMove = (m) => (!m || !m.anims ? undefined : m.anims === "link" ? LINK_IDLE : m.anims[0][0]);

export const wideOf = (m) => Math.max(m.box[3] - m.box[0], m.box[5] - m.box[2]);
export const tallOf = (m) => m.box[4] - m.box[1];
export const canMove = (m) => m.kind !== "list";  // (it has a skeleton: a person can be drawn as it)

// What a model is as it's put: a person or a beast keeps Link off, a wall or a crate is stood on, a lamp's glow is
// neither
const SOLID = { people: "round", link: "round", enemies: "round", bosses: "round", animals: "none", items: "none",
                masks: "none", effects: "none", props: "box", plants: "round", doors: "box", machines: "box",
                buildings: "box" };
const FLAT = 12;  // (lower than this it's a mark on the floor: walked over)
export const usualSolid = (m) => (tallOf(m) < FLAT ? "none" : SOLID[m.group] || "none");

// The size a model is put at: its own, or smaller where that would fill the room (a house, a tower)
const ROOMY = 300;
export function fittingSize(m) {
  const most = Math.max(wideOf(m), tallOf(m) * 0.8);
  if (most <= ROOMY) return 1;
  const k = ROOMY / most;
  return k >= 0.1 ? Math.round(k * 20) / 20 || 0.05 : Math.max(0.02, Math.round(k * 100) / 100);
}

// A game's models found by some words, or those of a group: whole ones first, the loose pieces only where they're asked
// for
export function findModels({ game = "mm", words = "", group = null, loose = false, only = null }) {
  const want = words.toLowerCase().split(/\s+/).filter(Boolean);
  const groups = Object.fromEntries(modelGroups(game));
  const fits = (m) => {
    if (only && !only(m)) return false;
    if (!loose && m.piece) return false;
    if (group && m.group !== group) return false;
    if (!want.length) return true;
    const text = `${m.name} ${groups[m.group] || ""}`.toLowerCase();
    return want.every((w) => text.includes(w));
  };
  const starts = (m) => (want.length && m.name.toLowerCase().startsWith(want[0]) ? 0 : 1);
  return modelList(game).filter(fits).sort((a, b) => (a.piece ? 1 : 0) - (b.piece ? 1 : 0) || starts(a) - starts(b) ||
    a.name.localeCompare(b.name));
}

// A model's picture by name, for ui/art.js: "model:ID", or with how it looks "model:ID#{...}"
const SHOWN = ["anim", "frame", "faces", "paints", "tint", "wash"];  // (what of a look a still picture shows)
export function modelArt(id, look) {
  const o = {};
  for (const k of SHOWN) if (look && look[k] !== undefined) o[k] = look[k];
  return `model:${id}${Object.keys(o).length ? "#" + JSON.stringify(o) : ""}`;
}
// A person's picture: the model they're drawn as, or one of the eight looks
export const personArt = (t) => (t.model ? modelArt(t.model, t.model_look) : "look:" + (t.look || "man"));
export function readArt(name) {
  const at = name.indexOf("#");
  let look = null;
  if (at !== -1) {
    try {
      look = JSON.parse(name.slice(at + 1));
    } catch (e) {
      look = null;
    }
  }
  return { id: name.slice(6, at === -1 ? undefined : at), look };
}
