// What fights, for the boss's and the creature's views: the ready-made bodies (manifest.js's book: makerkit's
// fighters.json) and the game's own fights, a body and a creature read as makerkit reads them (parts/fight.py's body_of
// and creature_of), and the attacks taken over into the project's cards so that they can be changed.
import { book } from "../manifest.js";
import { join } from "../lib/pointer.js";
import { store } from "../store.js";
import { freshName } from "../refs.js";

export const arr = (v) => (Array.isArray(v) ? v : []);
export const obj = (v) => (v && typeof v === "object" && !Array.isArray(v) ? v : {});
export const FLAME = "flame";
export const fighter = (key) => (typeof key === "string" && Object.hasOwn(book.fighters, key) ? book.fighters[key] : null);
export const isOot = (f) => !!f && String(f.model).startsWith("oot:");
// The ready-made ones offered as a boss, or as a creature, in the book's order: [[key, fighter], ...]
export const bosses = () => Object.entries(book.fighters).filter(([, f]) => f.boss || f.group === "both");
export const creatures = () => Object.entries(book.fighters).filter(([, f]) => f.group !== "boss");

// The game's own boss fights (makerkit's fights.py, "The game's own fights"), in its order; the one a boss has or a
// key names, or null; those fought by a body; and the body a boss is seen as: a fight's own, else his own look
export const gameFights = () => arr(book.fights);
export const gameFight = (v) => gameFights().find((f) => f.fight === (typeof v === "string" ? v : obj(v).fight)) || null;
export const fightsOf = (key) => gameFights().filter((f) => f.look === key);
export const bossLook = (v) => (gameFight(v) || obj(v)).look;

// The ready-made body a look starts from, or null
export const likeOf = (look) => (typeof look === "string" ? look : obj(look).like) || null;
export const lookName = (look) => {
  const f = fighter(likeOf(look));
  if (typeof look === "string" || (f && !obj(look).model)) return f ? f.name : "Flame";
  return null;  // (a model of its own: named by the model)
};

// A body with its ready-made one's things filled in: {model, model_look, poses, size, ...}, or null (the flame)
export function bodyOf(look) {
  if (!look || look === FLAME) return null;
  const said = typeof look === "string" ? { like: look } : obj(look);
  const f = fighter(said.like);
  let out = {};
  if (f) {
    for (const k of ["model", "lift", "parts", "tail", "voice", "size"]) if (f[k] !== undefined) out[k] = f[k];
    out.poses = f.poses;
    if (f.look) out.model_look = f.look;
  }
  if (said.model && said.model !== out.model) {
    out = { lift: out.lift, voice: out.voice, poses: {} };
  }
  const { like, poses, ...own } = said;
  return { ...out, ...own, poses: { ...obj(out.poses), ...obj(poses) } };
}

// A creature with what it starts from filled in (a name of the project's own creatures, else a ready-made one)
export function creatureOf(value, project = store.project, deep = 0) {
  const own = obj(obj(project).creatures);
  const said = typeof value === "string" ? { creature: value } : obj(value);
  const name = said.creature;
  let out = {};
  if (typeof name === "string" && own[name] && deep < 8) out = creatureOf(own[name], project, deep + 1);
  else if (fighter(name)) {
    const f = fighter(name);
    out = { ...obj(f.creature), look: name };
    if (f.cards) out.cards = f.cards;
    else if (f.boss) out.cards = f.boss.phases[0].cards.slice(0, book.creature.cards_max || 4);
    if (f.tough) out.tough = f.tough;
  }
  const { creature, kind, pos, yaw, cell, ...rest } = said;
  return { ...out, ...rest };
}

// Whether a thing in a room is one of the enemies its clear waits for (a boss too: makerkit counts it)
export const isFoe = (t) => !!t && (t.kind === "enemy" || t.kind === "creature" || t.kind === "boss");

// What it's called: its own name, the project's, its ready-made one's
export function creatureName(value) {
  const said = typeof value === "string" ? { creature: value } : obj(value);
  if (typeof said.name === "string" && said.name) return said.name;
  if (typeof said.creature === "string" && !fighter(said.creature)) return said.creature.replace(/_/g, " ");
  const f = fighter(said.creature);
  return f ? f.name : "A creature";
}

const cardOf = (c, cards) => (typeof c === "string" ? cards[c] : c && c.card ? cards[c.card] : c);
export const cardsSaid = (list, project = store.project) => arr(list).map((c) => cardOf(c, obj(obj(project).cards)))
  .filter((c) => c && typeof c === "object");

// Attacks written in place made cards of the project's, so that each can be opened and changed (within a batch): the
// list with their names. `stem` names them ("stalfos_swipe")
export function nameCards(list, stem) {
  return arr(list).map((c) => {
    if (typeof c === "string" || !c || typeof c !== "object" || c.card) return c;
    const cards = obj(store.get("/cards"));
    const text = JSON.stringify(c);
    const same = Object.keys(cards).find((n) => n.startsWith(stem) && JSON.stringify(cards[n]) === text);
    if (same) return same;
    const name = freshName("card", `${stem}_${c.kind || "attack"}`);
    store.set("/cards", { ...cards, [name]: c });
    return name;
  });
}

// A ready-made boss's own fight, as the project's: its health and its phases, their attacks cards of the project's
// (within a batch)
export function fightOf(key) {
  const f = fighter(key);
  if (!f || !(f.boss || f.cards)) return null;
  // (a creature made a boss: its own attacks, one phase of them)
  const fight = f.boss || { health: 10, phases: [{ cards: f.cards, order: "random", pause: 45 }] };
  return { health: fight.health, phases: fight.phases.map((ph) => ({ ...ph, cards: nameCards(ph.cards, key) })) };
}

// A ready-made boss whole, as the project's own: its name, its body, its fight and its name on its title card (within a
// batch)
export function ownBoss(key) {
  const f = fighter(key), title = freshName("message", key + "_title");
  store.set("/text", { ...obj(store.get("/text")), [title]: { text: f.name, box: "title" } });
  return { name: f.name, look: key, ...(f.boss_size ? { scale: f.boss_size } : {}), ...fightOf(key), title };
}

// The things in a project that deal a card by its name: [pointer], bosses, creatures put and the project's creatures
export function dealers(project, name) {
  const out = [];
  const has = (list) => arr(list).some((c) => c === name || (c && c.card === name));
  const walk = (v, p) => {
    if (!v || typeof v !== "object") return;
    if (Array.isArray(v)) return v.forEach((x, i) => walk(x, `${p}/${i}`));
    if (v.kind === "boss" && arr(v.phases).some((ph) => has(obj(ph).cards))) out.push(p);
    if (v.kind === "creature" && has(v.cards)) out.push(p);
    for (const k of ["scenes", "rooms", "put", "places", "add"]) if (v[k] !== undefined) walk(v[k], `${p}/${k}`);
  };
  walk(project, "");
  for (const [k, c] of Object.entries(obj(obj(project).creatures))) if (has(obj(c).cards)) out.push(join("/creatures", k));
  return out;
}

// The body of whoever deals a card first (its animations are what the card can pick from), or null
export function dealersBody(project, name) {
  for (const ptr of dealers(project, name)) {
    const v = store.get(ptr);
    const body = bodyOf(v && v.kind === "boss" ? v.look : creatureOf(v, project).look);
    if (body) return body;
  }
  return null;
}

// A creature of the project's own, to be changed: its name
export function addCreature(value = { creature: "stalfos" }, stem = "creature") {
  const name = freshName("creature", stem);
  store.batch("make a creature", () => store.set("/creatures", { ...obj(store.get("/creatures")), [name]: value }));
  return name;
}
