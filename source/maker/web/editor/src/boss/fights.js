// The game's own boss fights (maker/README.md, "The game's own fights"; makerkit's fights.py): a boss with a "fight" is
// the game's own, by its own actor, so there's nothing of it to choose but where it is, what its room and its Link
// have, what its fight refuses and what it leaves. Here are its parts of the palette and what's done with one, each one
// step of the undo; its page is fight-page.js's, and what its bubble has wires/fight-body.js's.
//
//   makeGame(ptr, key)   a boss fights as in the game from now on; makeOwn(ptr), and back: one of the maker's own, with
//                        the same body and the attacks the maker has for it
//   inItsRoom(ptr)       whether it's in the room of its own that was brought in for it
//   bringRoom(ptr)       that room: the game's, read from the maker's ROM, as a scene of its own with the boss in it, a
//                        way out to it where the boss stood
//   thingsFor(v)         what Link needs to beat it and what helps: [{name, label, art, need, how ("begins", "found",
//                        "item": one of the project's own does it; undefined: nothing here gives him that)}]
import { get, join } from "../lib/pointer.js";
import { kit } from "../kit.js";
import { book, manifest, onManifest } from "../manifest.js";
import { isSimple } from "../mode.js";
import { navigate, select } from "../nav.js";
import { store } from "../store.js";
import { freshName, usesOf } from "../refs.js";
import { gives, linkOf, thingOf } from "../app/link.js";
import { rom, romReady } from "../app/rom.js";
import { openDialog } from "../easy/state.js";
import { placeWays, plansOf } from "../map/geometry.js";
import { putInRoom, spotOf } from "../people/easy.js";
import { fitsThing } from "../rooms/easy-parts.js";
import { Stroke, exitAvoid } from "../rooms/ground.js";
import { cellOfPoint, gridOf, spawnHere } from "../rooms/model.js";
import { registerPart } from "../rooms/palette.js";
import { isGrid, standsAt } from "../rooms/spots.js";
import { cut, deletePart } from "../wires/connect.js";
import { readScene } from "../wires/model.js";
import { sfx } from "../ui/sfx.js";
import { toast } from "../ui/index.js";
import { arr, dealers, fighter, gameFight, gameFights, isFoe, isOot, obj, ownBoss } from "./fighters.js";
import { LEAST, spread, standsOf } from "./stands.js";

const PLACE = /^\/scenes\/(\d+)\/rooms\/(\d+)\/put\/(\d+)$/;
const isBoss = (t) => obj(t).kind === "boss";
// What a fight's flags and its room are named after, without which game it's from
const called = (fight) => fight.replace(/^oot_/, "");

// ------------------------------------------------------------------------------------------------- the palette's
// Whether another room of a dungeon has one that needs a place of the dungeon's to itself (makerkit's "fixed")
const hasFixed = (scene) => arr(obj(scene).rooms).some((r) => arr(obj(r).put).some((t) => isBoss(t) &&
  obj(gameFight(t)).fixed));

function fits(f, ctx) {
  if (arr(obj(ctx.room).put).some(isBoss)) return "This room has its boss already.";
  if (f.fixed && hasFixed(get(ctx.project, `/scenes/${ctx.si}`))) {
    return "This dungeon has a big fight of the game's already, and there's room for one. Put this in another dungeon.";
  }
  return fitsThing(ctx);
}

onManifest(() => gameFights().forEach((f, i) => registerPart({
  id: "fight:" + f.fight, category: "boss", group: isOot(fighter(f.look)) ? "oot" : f.group, label: f.name, order: i,
  art: "fighter:" + f.look, tip: f.about, fits: (ctx) => fits(f, ctx),
  place: (ctx) => store.batch("put " + f.name, () => {
    const flag = freshName("flag", called(f.fight) + "_beaten"), big = f.group === "boss";
    const heart = big ? freshName("flag", called(f.fight) + "_heart") : null;
    store.set("/flags", [...arr(store.get("/flags")), flag, ...(big ? [heart] : [])]);
    const reward = big ? { flag, heart, warp: "back" } : { flag };
    const boss = { kind: "boss", fight: f.fight, ...spotOf(ctx), reward };
    // (one that needs stands and hasn't the floor for them round it: spread over the room)
    const stands = arr(standsOf(ctx.room, boss)).length || !f.stands ? null : spread(ctx.room, LEAST);
    return putInRoom(ctx.ptr, stands ? { ...boss, stands } : boss);
  }),
})));

// ------------------------------------------------------------------------------------------------- whose fight it is
export function makeOwn(ptr) {
  const boss = obj(store.get(ptr)), f = gameFight(boss);
  if (!f) return;
  const { fight, variant, stands, lost, ...rest } = boss;
  store.batch("make a fight of your own with " + f.name, () => store.set(ptr, { ...rest, ...ownBoss(f.look) }));
}

// (what only the maker's own has)
const OWN = ["name", "look", "scale", "health", "title", "music", "phases", "tough"];
export function makeGame(ptr, key) {
  const boss = obj(store.get(ptr)), f = gameFight(key);
  if (!f) return;
  const cards = arr(boss.phases).flatMap((ph) => arr(obj(ph).cards).map((c) => (typeof c === "string" ? c :
    obj(c).card)));
  store.batch(`${f.name} as in the game`, () => {
    const { fight, variant, stands, lost, ...rest } = boss;
    for (const k of OWN) delete rest[k];
    store.set(ptr, { ...rest, fight: key });
    // (its attacks and its title go with it, where nothing else has them)
    for (const name of new Set(cards)) {
      if (name && obj(store.get("/cards"))[name] && !dealers(store.project, name).length) {
        store.remove(join("/cards", name));
      }
    }
    const { title } = boss;
    if (typeof title === "string" && obj(store.get("/text"))[title] !== undefined &&
        !usesOf("message", title).length) store.remove(join("/text", title));
  });
}

// ------------------------------------------------------------------------------------------------- its own room
export function inItsRoom(ptr, project = store.project) {
  const m = PLACE.exec(ptr), scene = m ? obj(get(project, `/scenes/${m[1]}`)) : {};
  return arr(scene.rooms).length === 1 && /(^|_)lair(_\d+)?$/.test(scene.name || "");
}

// A way out to a scene, where a boss stood (his spot, [x, z]): on that square, or the nearest that can have one, clear
// of the doors, the start points and what stands there; in a room with no squares, a pad on the spot. Whether there was
// one
function wayFrom(roomPtr, si, ri, spot, to) {
  const scene = obj(store.get(`/scenes/${si}`)), room = arr(scene.rooms)[ri];
  if (!isGrid(room)) {
    const b = room.box, half = 60;
    const inside = (v, p, q) => Math.round(Math.max(Math.min(p, q) + half, Math.min(Math.max(p, q) - half, v)));
    const x = inside(spot[0], b[0], b[2]), z = inside(spot[1], b[1], b[3]);
    store.set(join(roomPtr, "exits"), [...arr(room.exits), { box: [x - half, z - half, x + half, z + half], to }]);
    return true;
  }
  const g = gridOf(room), plans = plansOf(scene), [c0, r0] = cellOfPoint(g, ...spot);
  const ways = placeWays(plans, scene).filter((w) => w.pos && (w.a === plans[ri] || w.b === plans[ri]))
    .map((w) => ({ at: w.pos, wide: w.wide }));
  const avoid = exitAvoid(room, ways, [...arr(room.pieces).map((value) => ({ type: "piece", value })),
    ...arr(scene.spawns).filter((s) => spawnHere(s, room, ri)).map((value) => ({ type: "spawn", value }))]);
  for (const t of arr(room.put)) {
    const at = standsAt(room, t);
    if (at) avoid.set(cellOfPoint(g, at.x, at.z).join(), "Something stands there");
  }
  const cells = [];
  for (let r = 0; r < g.rows; r++) for (let c = 0; c < g.cols; c++) cells.push([c, r, Math.hypot(c - c0, r - r0)]);
  for (const [c, r] of cells.sort((a, b) => a[2] - b[2])) {
    const stroke = new Stroke("exit", { to, avoid }, room, [c, r]);
    const out = stroke.add(c, r) && !stroke.problem ? stroke.result() : null;
    if (!out) continue;
    for (const key of ["legend", "cells", "height"]) if (out[key] !== undefined) store.set(join(roomPtr, key), out[key]);
    return true;
  }
  return false;
}

export async function bringRoom(ptr) {
  const f = gameFight(store.get(ptr)), bad = (text) => toast(text, { kind: "bad" });
  if (!f || f.group !== "boss") return null;
  if (!(await romReady())) {
    if (isSimple()) openDialog("rom");
    else bad(`${f.name}'s own room is read from your copy of the game: choose your ROM first.`);
    return null;
  }
  const most = manifest.values.MOD_MAKER_SCENES;
  const full = () => arr(store.get("/scenes")).length >= most;
  if (full()) {
    bad(`Your project has ${most} dungeons, as many as the game can hold, and ${f.name}'s own room would be one more.`);
    return null;
  }
  let got;
  try {
    got = await kit.call("temple.own_room", f.fight);
  } catch (e) {
    bad(`${f.name}'s own room couldn't be made (${e.message}).`);
    return null;
  }
  const boss = obj(store.get(ptr)), m = PLACE.exec(ptr);
  if (boss.fight !== f.fight || full()) return null;  // (gone, or changed, while it was being made)
  const [si, ri] = [+m[1], +m[2]], roomPtr = `/scenes/${si}/rooms/${ri}`;
  const names = arr(store.get("/scenes")).map((s) => obj(s).name);
  let name = called(f.fight) + "_lair";
  for (let n = 2; names.includes(name); n++) name = `${called(f.fight)}_lair_${n}`;
  const lair = got.scene.rooms[0], k = lair.put.findIndex(isBoss);
  // (its fight, its refusals and its reward are the maker's; without a warp nobody would come out again)
  const its = { ...lair.put[k], ...(boss.refuse ? { refuse: boss.refuse } : {}), reward: { warp: "back",
    ...boss.reward } };
  const at = standsAt(store.get(roomPtr), boss);
  let way = false;
  store.batch(`bring in ${f.name}'s own room`, () => {
    deletePart(si, ptr);
    // (nobody's left there to beat: what waited for that waits no more)
    if (!arr(store.get(join(roomPtr, "put"))).some(isFoe)) {
      for (let n = 0; n < 64; n++) {
        const link = readScene(store.project, si).links.find((l) => l.from.type === "room" && l.from.ri === ri);
        if (!link || !cut(si, link).ok) break;
      }
    }
    way = !!at && wayFrom(roomPtr, si, ri, [at.x, at.z], { scene: name, spawn: 0 });
    const put = lair.put.map((t, i) => (i === k ? its : t));
    store.insert("/scenes/-", { ...got.scene, name, rooms: [{ ...lair, put }] });
  });
  const there = `/scenes/${arr(store.get("/scenes")).length - 1}/rooms/0`;
  navigate(there);
  select(`${there}/put/${k}`);
  sfx("place");
  toast(`${f.name} is in its own room now. ` + (way ? "Link goes in where it stood." : "Put a way out somewhere that " +
    "leads there: there was no floor for one where it stood."), { ms: 9000, action: { label: "Undo", fn: () => {
    store.undo();
    sfx("undo");
    navigate(roomPtr);
    select(ptr);
  } } });
  return there;
}

// ------------------------------------------------------------------------------------------------- its Link
export function thingsFor(v, project = store.project) {
  const f = gameFight(v), has = gives(project), list = [];
  if (!f) return list;
  for (const names of f.needs) {
    const by = names.find((n) => has[n]);
    list.push({ ...thingOf(names[0]), need: true, how: by && has[by] });
  }
  for (const n of f.helps) list.push({ ...thingOf(n), need: false, how: has[n] });
  // (and magic, for what does nothing without it)
  const using = list.filter((t) => book.link.magic.includes(t.name));
  if (using.length) {
    list.splice(list.indexOf(using[0]) + 1, 0, { name: "magic", label: "Magic", art: "item:magic_big",
      need: using.some((t) => t.need), how: linkOf(project).magic ? "begins" : undefined });
  }
  return list;
}
