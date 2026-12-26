// The make lane's palette (EASY.md, "Shared pieces": src/rooms/palette.js): every category of simple mode's palette, in
// its order (the other lanes put their parts in theirs: the game's own things, props/parts.js's, in most of them), and
// the parts this lane owns: the things (chest, pot, crate, sign, pickup, crystal), one enemy for each enemy the format
// offers, the scenery (the kit's pieces), the puzzles (switch, torch, push block, gate: each in one place, the puzzles,
// as the parts a maker connects) and the moving platform. Each is put through the store as one step of the undo, with
// defaults that check clean (model.js's newThing), and answers the pointer of what it made.
import { lookArt } from "../boss/body.js";
import { bossLook, creatureName, creatureOf, gameFight } from "../boss/fighters.js";
import { join } from "../lib/pointer.js";
import { hasArt } from "../ui/art.js";
import { schemaFiles } from "../forms/schema.js";
import { store } from "../store.js";
import { itemArt } from "../items/pics.js";
import { modelArt, modelName } from "../models/catalog.js";
import { freeNumber, sceneUses } from "../people/flags.js";
import { ENEMIES, ON_WALL, ofOcarina } from "../people/enemies.js";
import { propArt } from "../props/looks.js";
import { GROUPS, propTitle } from "../props/words.js";
import { registerCategory, registerPart } from "./palette.js";
import { PIECE_KINDS, brushParts, cellMiddle, gridOf, isCell, letterAt, newThing, spawnHere } from "./model.js";
import { isGate, isPlatform, newGate, newPlatform } from "./movers.js";
import { rowOf } from "../props/table.js";
import { carriesOver, hangsAt, isGrid, isHung, nearestWall, standsAt, wallsBy, waterAt } from "./spots.js";

export const CATEGORIES = [
  { id: "ground", label: "Ground", order: 10, tip: "Floors at a height, pits, water, stairs, slopes and walls" },
  { id: "scenery", label: "Scenery", order: 20, tip: "Ruins, statues, fountains, furniture, light and weather" },
  { id: "nature", label: "Nature", order: 22, tip: "Trees, grass, flowers and animals" },
  { id: "things", label: "Things", order: 30, tip: "Chests, pots, crates, signs, pickups: what Link opens, breaks and " +
    "picks up" },
  { id: "enemies", label: "Enemies", order: 40, tip: "Creatures that fight Link" },
  { id: "traps", label: "Traps", order: 44, tip: "Boulders, blades, fire, ice and wind, all by themselves" },
  { id: "platforms", label: "Platforms", order: 46, tip: "What Link stands on, rides and climbs" },
  { id: "puzzles", label: "Puzzles", order: 50, tip: "Switches, torches, push blocks, gates and rules, and what's in " +
    "Link's way: the parts you connect to what they open" },
  { id: "doors", label: "Doors", order: 60, tip: "Doors, bars and where Link starts" },
  { id: "people", label: "People", order: 70, tip: "People to talk to" },
  { id: "boss", label: "Boss", order: 80, tip: "The game's own bosses, fought as in the game, and bosses of your own" },
  { id: "items", label: "Items", order: 90, tip: "Your own items",
    // (a project with none yet: what an item of its own is, and the button that makes one)
    empty: { when: (p) => !(p && Array.isArray(p.items) && p.items.length), part: "item:new", button: "Make an item",
             line: "No items of your own yet: make one, put it where Link finds it, then paint it and say what it does." } },
];
for (const c of CATEGORIES) registerCategory({ ...c, art: `cat:${c.id}`, groups: GROUPS[c.id] });

// The things and the puzzles, each in the palette's order: [kind, name, tip]. A part is in one category only: the
// switches, the torch, the push block and the gate are puzzles, the parts a maker connects
export const THING_PARTS = [
  ["chest", "Chest", "Holds a treasure: Link opens it"],
  ["pot", "Pot", "Link lifts it and throws it; it breaks"],
  ["crate", "Crate", "A wooden crate Link lifts, throws and breaks"],
  ["sign", "Sign", "A signpost with words to read"],
  ["pickup", "Pickup", "A Rupee, a heart or a key lying on the floor"],
  ["thing", "Crystal", "A glowing crystal that spins or bobs: touching it can heal Link, hurt him or give him Rupees"],
];
export const PUZZLE_PARTS = [
  ["switch", "Switch", "A floor switch Link steps on. It's a puzzle: connect it to the door, bars or chest it opens"],
  ["torch", "Torch", "A torch on a stand, lit or waiting for Link to light it. It's a puzzle: connect it to what " +
    "lighting it opens"],
  ["block", "Push block", "A heavy block Link pushes along the floor. It's a puzzle: a switch can make it appear or " +
    "go away"],
];
// The switches that aren't a floor's: struck, or shot
const STRUCK = [
  ["crystal", "Crystal switch", "A crystal Link strikes with anything he has: his sword, an arrow, a bomb. Connect it " +
    "to what it opens"],
  ["eye", "Eye switch", "An eye on the wall that shuts when an arrow hits it. Connect it to what it opens"],
];

// The enemies the format offers (puzzles.schema.json's), each its name and what it does
export const ENEMY_PARTS = Object.fromEntries(Object.entries(ENEMIES).map(([k, e]) => [k, [e.name, e.about]]));

export const SCENERY_PARTS = {
  column: ["Column", "A stone column"],
  broken_column: ["Broken column", "A column snapped off"],
  block: ["Stone block", "A rough block of stone to climb on or hide behind"],
  wall: ["Ruined wall", "A crumbling stretch of wall"],
  arch: ["Arch", "A stone arch Link walks under"],
  stairs: ["Steps", "A short flight of stone steps"],
  spire: ["Spire", "A tall twisting spire"],
  hut: ["Hut", "A small round hut with a doorway"],
  statue: ["Statue", "A hooded watcher of stone, leaning on a sword"],
  obelisk: ["Obelisk", "A tall stone needle, carved all over"],
  pedestal: ["Pedestal", "A carved stand of stone"],
  fountain: ["Fountain", "A fountain with water in its bowl and its basin"],
  well: ["Well", "A round well under a small roof"],
  pavilion: ["Pavilion", "A ring of columns under a roof, open to walk through"],
  tree: ["Tree", "A tree, every one with boughs of its own; without its leaves, a dead one"],
  boulder: ["Boulder", "A big rough rock"],
  crystals: ["Crystals", "Crystals growing out of the floor"],
  mushroom: ["Mushroom", "A mushroom taller than Link"],
  fence: ["Fence", "A stretch of wooden fence"],
  lamp: ["Lamp post", "A lamp on an iron post"],
  table: ["Table", "A wooden table"],
  bookcase: ["Bookcase", "A bookcase full of books"],
};

// (read when the palette is shown: the format's files are loaded after the parts register)
function enemyKinds() {
  try {
    return schemaFiles().get("puzzles.schema.json").$defs.enemy.properties.enemy.enum;
  } catch (e) {
    return null;
  }
}

// ---------------------------------------------------------------------------------------------------------------------
// Where a part can go

const sameCell = (a, b) => Array.isArray(a) && Array.isArray(b) && a[0] === b[0] && a[1] === b[1];
const SNAP = 10;
export const snap = (v) => Math.round(v / SNAP) * SNAP;

// Whether something already stands on a cell (a thing, a piece, a start point), besides ctx.self (the part moved there,
// the start point put again); what hangs on a wall is in nobody's way
function taken(ctx) {
  const { room, cell, project, si, ri, self } = ctx;
  const g = gridOf(room);
  const on = (v) => {
    if (!v || typeof v !== "object" || v === self || isHung(v)) return false;
    if (Array.isArray(v.cell)) return sameCell(v.cell, cell);
    const p = Array.isArray(v.pos) ? [v.pos[0], v.pos[2]] : Array.isArray(v.at) ? v.at : null;
    return !!p && Math.floor((p[0] - g.at[0]) / g.cell) === cell[0] && Math.floor((p[1] - g.at[1]) / g.cell) === cell[1];
  };
  const spawns = (((project.scenes || [])[si] || {}).spawns) || [];
  return (room.put || []).some(on) || (room.pieces || []).some(on) ||
    spawns.some((s) => spawnHere(s, room, ri) && on(s));
}

// A spot on a floor, inside the room (null: it is; else why not); over a pit too for what goes over one (`pits`)
export function onFloor(ctx, pits = false) {
  const { room, cell, at } = ctx;
  if (!isGrid(room)) {
    const b = room.box;
    const [x0, z0, x1, z1] = [Math.min(b[0], b[2]), Math.min(b[1], b[3]), Math.max(b[0], b[2]), Math.max(b[1], b[3])];
    return at[0] < x0 + 20 || at[0] > x1 - 20 || at[1] < z0 + 20 || at[1] > z1 - 20 ? "Put it inside the room" : null;
  }
  if (!cell) return "Put it inside the room";
  const ch = letterAt(gridOf(room).cells, cell[0], cell[1]);
  if (!isCell(ch)) return "That's solid wall: put it on a floor";
  const v = (room.legend || {})[ch];
  if (!pits && v !== undefined && brushParts(v).kind === "pit") return "That's a pit: put it on a floor";
  return null;
}

// A thing's spot: on a floor, inside the room, with nothing else there (null: it fits; else why not)
export function fitsThing(ctx) {
  return onFloor(ctx) || (isGrid(ctx.room) && taken(ctx) ? "Something's already there" : null);
}

// A moving platform's: over a floor or a pit
export const fitsRide = (ctx) => onFloor(ctx, true) || (isGrid(ctx.room) && taken(ctx) ? "Something's already there" : null);

// A hung thing's: over a floor, beside a wall, nothing else hung on it there (`up`, how high it hangs)
export function fitsWall(ctx, up = 60) {
  const why = onFloor(ctx);
  if (why) return why;
  const wall = isGrid(ctx.room) && nearestWall(ctx.room, ctx.cell, ctx.at, up);
  if (!wall) return "It hangs on a wall: put it beside one";
  const there = (v) => isHung(v) && sameCell(v.cell, ctx.cell) && standsAt(ctx.room, v).yaw === wall[2];
  return (ctx.room.put || []).some(there) ? "Something already hangs there" : null;
}

// Scenery stands on flat, dry floor
export function fitsPiece(ctx) {
  const why = fitsThing(ctx);
  if (why) return why;
  const ch = letterAt(gridOf(ctx.room).cells, ctx.cell[0], ctx.cell[1]);
  const v = (ctx.room.legend || {})[ch];
  const p = v === undefined ? null : brushParts(v);
  if (p && (p.kind !== "floor" || p.water !== undefined || p.exit !== undefined)) {
    return "Scenery stands on flat, dry floor";
  }
  return null;
}

// Where Link starts: on a floor with nothing else there, and off a way out (rooms.py's spawn-on-exit)
export function fitsStart(ctx) {
  const why = fitsThing(ctx);
  if (why || !isGrid(ctx.room)) return why;
  const v = (ctx.room.legend || {})[letterAt(gridOf(ctx.room).cells, ctx.cell[0], ctx.cell[1])];
  return v !== undefined && brushParts(v).exit !== undefined ? "Link can't start on a way out: put it on a floor" :
    null;
}

// What's for water: over a pool, nothing else there
export const fitsWater = (ctx) => onFloor(ctx) || (waterAt(ctx.room, ctx.cell) === null ? "It goes in water: put it on a " +
  "pool" : taken(ctx) ? "Something's already there" : null);

// Where a part already put can be moved: the same as putting it there ("piece", "spawn" or "thing"; ctx.self, the part)
export function fitsMove(ctx, type) {
  if (type === "thing" && isHung(ctx.self)) {
    return onFloor(ctx) || (wallsBy(ctx.room, ctx.cell, hangsAt(ctx.self)).length ? null :
      "It hangs on a wall: put it beside one");
  }
  const its = type === "thing" && isGrid(ctx.room) && ctx.self ? rowOf(ctx.self) || ENEMIES[ctx.self.enemy] : null;
  const wet = !!(its && its.water);
  return (type === "piece" ? fitsPiece : type === "spawn" ? fitsStart : carriesOver(ctx.self) ? fitsRide : wet ? fitsWater :
    fitsThing)(ctx);
}

// ---------------------------------------------------------------------------------------------------------------------
// Putting a part

export function append(listPtr, value, label) {
  const list = store.get(listPtr);
  if (Array.isArray(list)) store.insert(join(listPtr, "-"), value, label);
  else store.set(listPtr, [value], label);
  return join(listPtr, store.get(listPtr).length - 1);
}

// A thing of a kind put where the maker clicked: by its cell in a room on a grid, by its spot in a box room (`extra`,
// what else is set on it: an object, or a function of ctx that answers one)
export function putThing(kind, name, extra = null) {
  return (ctx) => {
    const { ptr, si, room, cell, at } = ctx;
    const g = isGrid(room) ? gridOf(room) : null;
    const where = g ? { cell, middle: cellMiddle(g, cell[0], cell[1]) } : { pos: [snap(at[0]), ctx.y, snap(at[1])] };
    const n = newThing(kind, store.project, si, where, g ? g.cell : 100);
    if (extra) Object.assign(n.thing, typeof extra === "function" ? extra(ctx) : extra);
    return store.batch("put a " + name.toLowerCase(), () => {
      if (n.text) store.set("/text", { ...(store.get("/text") || {}), ...n.text });
      for (const f of n.flags) append("/flags", f);
      if (n.cards) store.set("/cards", { ...(store.get("/cards") || {}), ...n.cards });
      return append(join(ptr, "put"), n.thing);
    });
  };
}

export function putPiece(kind, name) {
  return (ctx) => store.batch("put a " + name.toLowerCase(), () => append(join(ctx.ptr, "pieces"),
    { piece: kind, cell: ctx.cell }));
}

// ---------------------------------------------------------------------------------------------------------------------
// The parts

THING_PARTS.forEach(([kind, label, tip], i) => registerPart({
  id: kind, category: "things", label, art: kind, tip, order: 10 + 10 * i,
  place: putThing(kind, label), fits: fitsThing,
}));

PUZZLE_PARTS.forEach(([kind, label, tip], i) => registerPart({
  id: kind, category: "puzzles", label, art: kind, tip, order: 10 + 10 * i,
  place: putThing(kind, label), fits: fitsThing,
}));

export const inSquares = (project, room) => !!room && isGrid(room);  // (a wall to hang on, a way to shut: a room of squares')
const wallAt = (ctx) => (ctx.cell && isGrid(ctx.room) ? nearestWall(ctx.room, ctx.cell, ctx.at) : null);
// (what hangs on a wall: on the one the pointer's nearest)
const onWall = { fits: fitsWall, spot(ctx) {
  const wall = wallAt(ctx), at = wall && standsAt(ctx.room, { on: "wall", cell: ctx.cell, yaw: wall[2] });
  return at && [at.x, at.z];
} };
const hung = (ctx) => ({ on: "wall", yaw: (wallAt(ctx) || [0, 0, 0])[2] });
STRUCK.forEach(([type, label, tip], i) => registerPart({
  id: "switch:" + type, category: "puzzles", label, art: "switch:" + type, tip, order: 12 + 2 * i,
  ...(type === "crystal" ? { place: putThing("switch", label, { type }), fits: fitsThing } : {
    ...onWall, place: putThing("switch", label, (ctx) => ({ type, ...hung(ctx) })), shown: inSquares }),
}));

// A gate waits on a flag of its own that nothing sets until it's connected: shut till then
registerPart({
  id: "gate", category: "puzzles", label: "Gate", art: "gate", order: 40, fits: fitsThing, shown: inSquares,
  tip: "Shuts the way it's put in, wall to wall. Connect a switch, a torch or a beaten room to open it",
  place: (ctx) => store.batch("put a gate", () => {
    const roofed = ctx.room.ceiling === undefined ? !store.project.scenes[ctx.si].outdoor : !!ctx.room.ceiling;
    const flag = freeNumber(sceneUses(store.project, ctx.si), "s", 1, 126) || 126;
    return append(join(ctx.ptr, "put"), { ...newGate(ctx.room, ctx, roofed), moves_on: { switch: flag } });
  }),
});
registerPart({
  id: "platform", category: "platforms", group: "ride", label: "Moving platform", art: "platform", order: 5, fits: fitsRide,
  tip: "Carries Link along its path: over a pit, or up to a ledge. Drag the path's points where it should go",
  place: (ctx) => store.batch("put a moving platform", () => append(join(ctx.ptr, "put"), newPlatform(ctx.room, ctx))),
});

// An enemy by where it lives: on a floor, in water (in a room with no squares, anywhere), or on a wall
const foe = (kind, { name, water, wall }) => (wall ? { ...onWall, place: putThing("enemy", name, (ctx) => ({ enemy: kind,
  ...hung(ctx), raise: ON_WALL })) } : { place: putThing("enemy", name, { enemy: kind }),
  fits: (ctx) => (water && isGrid(ctx.room) ? fitsWater : fitsThing)(ctx) });
Object.entries(ENEMY_PARTS).forEach(([kind, [label, tip]], i) => registerPart({
  id: "enemy:" + kind, category: "enemies", group: ofOcarina(kind) ? "oot" : "mm", label, art: "enemy:" + kind, tip,
  order: 10 + 10 * i, ...foe(kind, ENEMIES[kind]),
  shown: (project, room) => (enemyKinds() || [kind]).includes(kind) && (!ENEMIES[kind].wall || inSquares(project, room)),
}));

PIECE_KINDS.forEach((kind, i) => {
  const [label, tip] = SCENERY_PARTS[kind] || [kind, "A piece of scenery"];
  registerPart({ id: "piece:" + kind, category: "scenery", label, art: "piece:" + kind, tip, order: 10 + 10 * i,
                 place: putPiece(kind, label), fits: fitsPiece, shown: (project, room) => !!room && isGrid(room) });
});

// ---------------------------------------------------------------------------------------------------------------------
// A part on the plan: its picture, and its name in words

const OTHER_ART = { event: "cat:puzzles", actor: "cat:things", person: "cat:people", boss: "cat:boss",
                    item: "cat:items" };

export function artOf(v, type) {
  if (!v || typeof v !== "object") return "cat:things";
  if (type === "piece") return `piece:${v.piece}`;
  if (type === "spawn") return hasArt("start") ? "start" : "cat:doors";
  const kind = typeof v.kind === "string" ? v.kind : "thing";
  if (v.model && (kind === "thing" || kind === "person")) return modelArt(v.model, v.model_look);
  if (kind === "boss") return lookArt(bossLook(v));
  if (kind === "creature") return lookArt(creatureOf(v).look);
  if (kind === "prop") return propArt(v);
  const tries = kind === "enemy" ? [`enemy:${v.enemy}${v.variant ? ":" + v.variant : ""}`] :
    kind === "person" ? [`look:${v.look || "man"}`, "person"] :
      kind === "item" ? [itemArt(store.project, v.item), "item"] :
        kind === "chest" && v.size === "ornate" ? ["chest:ornate", kind] :
          kind === "switch" && (v.big || v.type) ? [`switch:${v.type || "big"}`, kind] : [kind];
  return tries.find((n) => hasArt(n)) || OTHER_ART[kind] || "cat:things";
}

const NAMES = { person: "A person", boss: "The boss", item: "An item", event: "A rule (when... then...)",
                actor: "A thing from the game" };

export function wordsOf(v, type) {
  if (!v || typeof v !== "object") return "A part";
  if (type === "spawn") return "Where Link comes in";
  if (type === "piece") return (SCENERY_PARTS[v.piece] || ["Scenery"])[0];
  if (type === "way") return "A door";
  const kind = v.kind;
  if (isGate(v)) return "Gate";
  if (isPlatform(v)) return "Moving platform";
  if (kind === "thing" && v.model) return modelName(v.model);
  const struck = kind === "switch" && STRUCK.find(([type]) => type === v.type);
  if (struck) return struck[1];
  if (kind === "enemy") return (ENEMY_PARTS[v.enemy] || ["An enemy"])[0];
  if (kind === "creature") return creatureName(v);
  if (kind === "boss" && gameFight(v)) return gameFight(v).name;
  if (kind === "prop") return propTitle(v);
  const t = [...THING_PARTS, ...PUZZLE_PARTS].find(([k]) => k === kind);
  const name = typeof v.name === "string" && v.name ? ` (${v.name})` : "";
  return (t ? t[1] : NAMES[kind] || "A part") + name;
}
