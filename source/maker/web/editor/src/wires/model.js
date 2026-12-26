// What causes what in a dungeon (a scene), read from the project as it is (EASY.md: "Connect, don't configure"). Plain
// functions of the project's values: no store, no DOM. A cause sets a flag (a switch pressed, a torch lit, a chest
// opened, a room's enemies all beaten); an effect waits on one (bars or a door's lock, a chest appearing, a torch lit
// by it, a block gone or appearing, a thing shown); an event (in simple mode, a rule: "When... then...") waits on its
// causes and sets a flag of its own, so its causes are drawn straight to what waits on it. Small keys and the boss key
// open the doors their locks say, paired by the nearest room.
//
//   readScene(project, si)  {scene, plans, ways, ends (id -> end), links, rules, waiting, keys, emit, listen}
//   an end: {id, type: "thing" | "door" | "room" | "area", ptr, ri (its room: a thing's, a room's, an area's), spot
//     [x, z], kind, value}; a door's ri is null and its rooms [i, j] (the room behind it, the room it faces)
//   an area (a rule's): where Link stands (kind "area"), or whose foes are to be beaten (kind "foes")
//   a link: {id, from (cause end), to (effect end), how ("lock" | "appear" | "lit" | "gone" | "appears" | "shown" |
//     "moves" | "stops" | "key"), key (the flag's key: "s:N", "r:J" a room's clear, "c:N", "p:NAME"), rule (the event's pointer)
//     or null, all (the rule needs every one of its causes), clears}
import { creatureName, gameFight, isFoe } from "../boss/fighters.js";
import * as g from "../map/geometry.js";
import { modelName } from "../models/catalog.js";
import { flagKey } from "../people/flags.js";
import { setsFlag, waitsKey } from "../props/table.js";
import { doneWords, happensWords, propNoun } from "../props/words.js";
import { bossName, pretty } from "../easy/words.js";
import { isGate, isPlatform } from "../rooms/movers.js";

export const arr = (v) => (Array.isArray(v) ? v : []);
export const obj = (v) => (v && typeof v === "object" && !Array.isArray(v) ? v : {});
const isInt = Number.isInteger;

// A switch flag's number (4 or {switch: 4}), or null
export const switchNum = (v) => (isInt(v) ? v : v && typeof v === "object" && isInt(v.switch) ? v.switch : null);

// A room of the scene by a way's, a spawn's or an event's name for it (its name, or its index): its index or -1
export function roomIndex(scene, ref) {
  const rooms = arr(obj(scene).rooms);
  if (isInt(ref)) return ref >= 0 && ref < rooms.length ? ref : -1;
  if (typeof ref === "string") return rooms.findIndex((r) => r && r.name === ref);
  return -1;
}
export const roomName = (scene, j) => {
  const r = arr(obj(scene).rooms)[j];
  return r && typeof r.name === "string" && r.name ? r.name : `room ${j + 1}`;
};
// A room's name as the maker reads it in a sentence ("Keyhall", "Room 2"), never its raw name
export const roomWords = (scene, j) => pretty(roomName(scene, j));

const middle = (p) => (p ? [(p.x0 + p.x1) / 2, (p.z0 + p.z1) / 2] : [0, 0]);

// The kinds of things put in a room that can cause something (a Connect in their bubble), and what each says
export const CAUSES = { switch: true, torch: true, enemy: true, creature: true, chest: true, pickup: true, event: true,
                        prop: true };
// What one of the game's own things does as the flag it waits on is set
const PROP_HOW = { appears_on: "appears", gone_on: "gone", moves_on: "moves", stops_on: "stops" };

// Whether a thing is a key: "small", "boss" or null
export function keyOf(t) {
  const o = obj(t);
  if (o.kind === "chest" && o.item === "GI_KEY_SMALL") return "small";
  if (o.kind === "pickup" && o.item === "small_key") return "small";
  if (o.kind === "chest" && o.item === "GI_KEY_BOSS") return "boss";
  return null;
}

export function readScene(project, si) {
  const scene = obj(arr(obj(project).scenes)[si]);
  const sp = `/scenes/${si}`;
  const plans = g.plansOf(scene);
  const ways = g.placeWays(plans, scene);
  const ends = new Map();
  const emit = new Map();   // key -> [{end, rule, clears}]
  const listen = [];        // [{end, key, how}]
  const rules = [];
  const keys = { small: [], boss: [], keyDoors: [], bossDoors: [] };
  const addEmit = (key, end, extra = {}) => {
    if (!key) return;
    if (!emit.has(key)) emit.set(key, []);
    emit.get(key).push({ end, ...extra });
  };
  const addListen = (end, key, how) => key && listen.push({ end, key, how });
  const rooms = arr(scene.rooms);
  const roomEnd = (j) => {
    const id = "room:" + j;
    if (!ends.has(id)) ends.set(id, { id, type: "room", ri: j, spot: middle(plans[j]), kind: "room" });
    return ends.get(id);
  };

  rooms.forEach((r, j) => arr(obj(r).put).forEach((t, k) => {
    if (!t || typeof t !== "object") return;
    const ptr = `${sp}/rooms/${j}/put/${k}`;
    const end = { id: ptr, type: "thing", ptr, ri: j, k, kind: t.kind, value: t, spot: g.spotOf(plans[j], t) };
    ends.set(ptr, end);
    switch (t.kind) {
      case "switch":
        addEmit(flagKey(t.flag, "s"), end);
        break;
      case "torch":
        if (t.lit === "sets_switch") addEmit(flagKey(t.flag, "s"), end);
        if (t.lit === "by_switch") addListen(end, flagKey(t.flag, "s"), "lit");
        break;
      case "chest":
        addEmit(flagKey(t.flag, "c"), end, { opened: true });
        if (t.appear === "cleared") addListen(end, "r:" + j, "appear");
        else if (t.appear !== undefined) addListen(end, flagKey(t.appear, "s"), "appear");
        break;
      case "block":
        if (t.gone_on !== undefined) addListen(end, flagKey(t.gone_on, "s"), "gone");
        if (t.appears_on !== undefined) addListen(end, flagKey(t.appears_on, "s"), "appears");
        break;
      case "thing":
        if (t.need !== undefined) addListen(end, flagKey(t.need, "s"), "shown");
        if (t.moves_on !== undefined) addListen(end, flagKey(t.moves_on, "s"), "moves");
        if ((t.touch === "flag" || t.hit === "flag") && t.flag !== undefined) addEmit(flagKey(t.flag, "s"), end);
        break;
      case "prop": {
        if (t.sets !== undefined) addEmit(flagKey(t.sets, "s"), end);
        const key = waitsKey(t);
        if (key && t[key] !== undefined) addListen(end, flagKey(t[key], "s"), PROP_HOW[key]);
        break;
      }
      case "creature":
      case "boss": {
        const beaten = t.kind === "boss" ? obj(t.reward).flag : t.flag;
        if (beaten !== undefined) addEmit(flagKey(beaten, "s"), end);
        break;
      }
      case "event": {
        const w = obj(t.when), th = obj(t.then);
        const sources = [];
        arr(w.flags).forEach((f) => {
          const key = flagKey(f, "s");
          if (key) sources.push({ key, value: f });
        });
        if (w.cleared === true) sources.push({ key: "r:" + j, cleared: true });
        else if (w.cleared !== undefined && w.cleared !== false) {
          const ci = roomIndex(scene, w.cleared);
          if (ci >= 0) sources.push({ key: "r:" + ci, cleared: true });
        }
        const areaOf = (b, kind) => {
          if (!Array.isArray(b) || b.length < 4 || !b.every((n) => typeof n === "number")) return null;
          const box = b.length === 6 ? [b[0], b[2], b[3], b[5]] : b.slice(0, 4);
          const a = { id: `${kind}:${ptr}`, type: "area", ptr, ri: j, kind, box,
                      spot: [(box[0] + box[2]) / 2, (box[1] + box[3]) / 2] };
          ends.set(a.id, a);
          return a;
        };
        const areas = [areaOf(w.inside, "area"), areaOf(w.beaten, "foes")].filter(Boolean);
        const clears = th.set === undefined && th.clear !== undefined;
        const out = th.set !== undefined ? flagKey(th.set, "s") : th.clear !== undefined ? flagKey(th.clear, "s") : null;
        const rule = { end, ptr, ri: j, value: t, sources, any: !!w.any, areas, out, clears,
                       after: typeof w.after === "number" ? w.after : 0 };
        rules.push(rule);
        if (out) addEmit(out, end, { rule, clears });
        break;
      }
      default:
    }
    const kk = keyOf(t);
    if (kk) keys[kk].push(end);
  }));

  arr(scene.doors).forEach((d, k) => {
    const o = obj(d);
    const ptr = `${sp}/doors/${k}`;
    const w = ways[k];
    const rs = arr(o.rooms).map((n) => roomIndex(scene, n));
    const kind = o.kind || "door";
    const end = { id: ptr, type: "door", ptr, k, kind, value: o, rooms: rs, ri: null,
                  spot: w && w.pos ? w.pos : null, way: w };
    ends.set(ptr, end);
    const lock = o.lock;
    if (lock === "clear" && rs[1] >= 0) addListen(end, "r:" + rs[1], "lock");
    else if (lock && typeof lock === "object" && "switch" in lock) addListen(end, flagKey({ switch: lock.switch }), "lock");
    else if (lock && typeof lock === "object" && "key" in lock) keys[kind === "boss" ? "bossDoors" : "keyDoors"].push(end);
  });

  // A rule's causes: the ends whose flags it waits on (a rule's own causes, through a rule it waits on), its rooms
  // cleared, its area
  const causesOf = (rule, depth = 0) => {
    const out = [];
    for (const s of rule.sources) {
      if (s.key.startsWith("r:")) {
        out.push(roomEnd(+s.key.slice(2)));
        continue;
      }
      for (const e of emit.get(s.key) || []) {
        if (e.rule) {
          if (depth < 3 && e.rule !== rule) out.push(...causesOf(e.rule, depth + 1));
        } else out.push(e.end);
      }
    }
    return out.concat(rule.areas);
  };

  const links = [];
  const seen = new Set();
  const link = (from, to, extra) => {
    const id = `${from.id}>${to.id}`;
    if (seen.has(id) || from === to) return;
    seen.add(id);
    links.push({ id, from, to, rule: null, all: false, clears: false, ...extra });
  };
  const waiting = [];
  for (const L of listen) {
    let found = false;
    if (L.key.startsWith("r:")) {
      const j = +L.key.slice(2);
      if (j >= 0 && j < rooms.length) {
        link(roomEnd(j), L.end, { how: L.how, key: L.key });
        found = true;
      }
    }
    for (const e of emit.get(L.key) || []) {
      found = true;
      if (e.rule) {
        const causes = causesOf(e.rule);
        const all = !e.rule.any && causes.length > 1;
        for (const c of causes) link(c, L.end, { how: L.how, key: L.key, rule: e.rule.ptr, all, clears: !!e.clears });
      } else link(e.end, L.end, { how: L.how, key: L.key });
    }
    if (!found) waiting.push(L);
  }

  // Keys and the doors they open: each locked door the nearest unpaired key (by rooms walked through), the boss key
  // every boss door
  const hops = roomHops(scene, ways, rooms.length);
  const near = (end, door) => Math.min(...door.rooms.filter((r) => r >= 0).map((r) => (hops[end.ri] || [])[r] ?? 99), 99);
  const free = keys.small.slice();
  keys.short = [];
  for (const door of keys.keyDoors) {
    free.sort((a, b) => near(a, door) - near(b, door));
    const k = free.shift();
    if (k) link(k, door, { how: "key", key: "key" });
    else keys.short.push(door);
  }
  keys.spare = free;
  for (const door of keys.bossDoors) {
    if (keys.boss.length) link(keys.boss[0], door, { how: "key", key: "boss" });
    else keys.short.push(door);
  }
  if (!keys.bossDoors.length) keys.spare.push(...keys.boss);

  return { scene, plans, ways, ends, links, rules, waiting, keys, emit, listen, causesOf, roomEnd };
}

// How many doors apart each two rooms are: hops[i][j]
function roomHops(scene, ways, n) {
  const next = Array.from({ length: n }, () => []);
  for (const w of ways) {
    if (!w.a || !w.b) continue;
    next[w.a.index].push(w.b.index);
    next[w.b.index].push(w.a.index);
  }
  return Array.from({ length: n }, (_, s) => {
    const d = Array(n).fill(99);
    d[s] = 0;
    const q = [s];
    while (q.length) {
      const i = q.shift();
      for (const j of next[i]) if (d[j] > d[i] + 1) { d[j] = d[i] + 1; q.push(j); }
    }
    return d;
  });
}

// ------------------------------------------------------------------------------------------------- in words

const DOOR_NAMES = { door: "door", shutter: "bars", boss: "boss door", hall: "passage", opening: "opening" };
export const doorName = (kind) => DOOR_NAMES[kind] || "door";

// An end's name, from the room `here` ("the floor switch", "the bars to Vault", "the chest in Hall")
export function endName(m, end, here = null) {
  if (!end) return "something";
  const where = (j) => (here !== null && j !== here && j !== null && j !== undefined ? ` in ${roomWords(m.scene, j)}`
    : "");
  if (end.type === "room") return here === end.ri ? "this room" : roomWords(m.scene, end.ri);
  if (end.type === "area") return (end.kind === "foes" ? "the foes on the spot" : "the spot") + where(end.ri);
  if (end.type === "door") {
    const other = end.rooms.find((r) => r !== here && r >= 0);
    const name = doorName(end.kind);
    return here !== null && end.rooms.includes(here) && other !== undefined ? `the ${name} to ` +
      `${roomWords(m.scene, other)}` : `the ${name} between ${roomWords(m.scene, end.rooms[0])} and ` +
      `${roomWords(m.scene, end.rooms[1])}`;
  }
  return partName(end.value) + where(end.ri);
}

// Where a thing stands in its room ("at the top left", "in the middle"): two of a kind told apart without a number
export function whereWords(m, end) {
  const p = end && m.plans[end.ri];
  if (!p || !end.spot) return "";
  const fx = (end.spot[0] - p.x0) / ((p.x1 - p.x0) || 1), fz = (end.spot[1] - p.z0) / ((p.z1 - p.z0) || 1);
  const col = fx < 1 / 3 ? "left" : fx > 2 / 3 ? "right" : "";
  const row = fz < 1 / 3 ? "top" : fz > 2 / 3 ? "bottom" : "";
  return row || col ? `at the ${[row, col].filter(Boolean).join(" ")}` : "in the middle";
}

// A thing put in a room, named as a maker would
export function partName(t) {
  const o = obj(t);
  const k = keyOf(o);
  if (k === "small") return o.kind === "pickup" ? "the small key" : "the chest with the small key";
  if (k === "boss") return "the chest with the boss key";
  switch (o.kind) {
    case "switch": return o.type === "crystal" || o.type === "eye" ? `the ${o.type} switch` :
      o.big ? "the big switch" : "the floor switch";
    case "torch": return "the torch";
    case "chest": return o.size === "big" ? "the big chest" : o.size === "ornate" ? "the ornate chest" : "the chest";
    case "block": return "the block";
    case "thing": return isGate(o) ? "the gate" : isPlatform(o) ? "the platform" :
      o.model ? "the " + modelName(o.model) : "the crystal";
    case "event": return "the rule";
    case "enemy": return "the enemy";
    case "pickup": return "the pickup";
    case "pot": return "the pot";
    case "crate": return "the crate";
    case "sign": return "the sign";
    case "person": return typeof o.name === "string" && o.name ? o.name : "the person";
    case "boss": return gameFight(o) ? bossName(gameFight(o)) : "the boss";
    case "creature": return "the " + creatureName(o);
    case "prop": return "the " + propNoun(o);
    default: return "the " + (o.kind || "thing");
  }
}

// What a cause does, as the start of a sentence ("the floor switch is pressed")
export function causeWords(m, end, here) {
  if (end.type === "room") return end.ri === here ? "every enemy here is beaten" :
    `every enemy in ${roomWords(m.scene, end.ri)} is beaten`;
  if (end.type === "area") return end.kind === "foes" ? "the foes near the spot are beaten" : "Link stands on the spot";
  const name = endName(m, end, here);
  const t = obj(end.value);
  switch (t.kind) {
    case "switch": return `${name} is ${{ crystal: "struck", eye: "shot" }[t.type] || "pressed"}`;
    case "torch": return `${name} is lit`;
    case "chest": return `${name} is opened`;
    case "thing": return `${name} is ${t.hit === "flag" ? "struck" : "touched"}`;
    case "prop": return `${name} ${doneWords(t)}`;
    case "creature":
    case "boss": return `${name} is beaten`;
    default: return `${name} does its part`;
  }
}

// What a thing does as the flag it moves on is set
const MOVED = { up: "rises", down: "sinks", aside: "slides aside", ahead: "slides ahead", away: "goes away",
                starts: "starts moving" };
const movedWords = (t) => (isGate(t) ? "opens" : MOVED[t.moves || "up"]);

// What an effect does ("the bars open")
export function effectWords(m, end, how, here, clears = false) {
  const name = endName(m, end, here);
  if (how === "key") return `opens ${name}`;
  if (clears) return `${name} goes ${how === "moves" ? "back" : "away"}`;
  if (obj(end.value).kind === "prop") return `${name} ${happensWords(end.value, waitsKey(end.value))}`;
  switch (how) {
    case "lock": return end.kind === "shutter" ? `${name} open` : `${name} opens`;
    case "appear": return `${name} appears`;
    case "lit": return `${name} lights up`;
    case "gone": return `${name} disappears`;
    case "appears": return `${name} appears`;
    case "shown": return `${name} shows up`;
    case "moves": return `${name} ${movedWords(obj(end.value))}`;
    default: return `${name} changes`;
  }
}

const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);
export const joinWords = (list, and = "and") => (list.length <= 1 ? list.join("") : list.length === 2 ?
  `${list[0]} ${and} ${list[1]}` : `${list.slice(0, -1).join(", ")} ${and} ${list[list.length - 1]}`);

// A link in a sentence: "When the floor switch is pressed, the bars open." (an effect named as its cause is: "another
// crystal shows up")
export function linkWords(m, l, here) {
  if (l.how === "key") return `${cap(endName(m, l.from, here))} ${effectWords(m, l.to, "key", here)}.`;
  if (l.rule) return ruleWords(m, m.rules.find((r) => r.ptr === l.rule), here, l.to);
  let effect = effectWords(m, l.to, l.how, here, l.clears);
  if (endName(m, l.from, here) === endName(m, l.to, here)) effect = effect.replace(/^the /, "another ");
  return `When ${causeWords(m, l.from, here)}, ${effect}.`;
}

// The same cause said once for all of them: "the floor switch is pressed" twice is "both floor switches are pressed"
// ("either floor switch is pressed" for a rule that any one of them sets off)
function sameCauses(causes, any) {
  const counts = new Map();
  for (const c of causes) counts.set(c, (counts.get(c) || 0) + 1);
  return [...counts].map(([c, n]) => {
    const w = /^the (.+?)( in .+)? (is|does) (.+)$/.exec(c);
    if (n === 1 || !w) return c;
    const words = w[1].split(" ");
    const last = words.pop();
    const many = [...words, /(s|sh|ch|x)$/.test(last) ? last + "es" : last + "s"].join(" ") + (w[2] || "");
    const are = w[3] === "is" ? "are" : "do";
    if (any) return `${n === 2 ? "either" : "any"} ${w[1]}${w[2] || ""} ${w[3]} ${w[4]}`;
    return `${n === 2 ? "both" : `all ${n}`} ${many} ${are} ${w[4]}`;
  });
}

// A rule in a sentence: "When every enemy here is beaten, the bars open and a chime plays."
export function ruleWords(m, rule, here, only = null) {
  if (!rule) return "";
  const causes = sameCauses(m.causesOf(rule).map((c) => causeWords(m, c, here)), rule.any);
  const when = !causes.length ? "When Link comes in" : causes.length === 1 ? `When ${causes[0]}` :
    rule.any ? `When ${joinWords(causes, "or")}` : `When ${joinWords(causes)}`;
  const effects = m.links.filter((l) => l.rule === rule.ptr && (!only || l.to === only))
    .filter((l, i, all) => all.findIndex((x) => x.to === l.to) === i)
    .map((l) => effectWords(m, l.to, l.how, here, l.clears));
  const t = obj(rule.value);
  if (t.chime !== false) effects.push("a chime plays");
  if (t.look !== undefined) effects.push("the camera shows it");
  const after = rule.after > 0 ? ` for ${rule.after === 1 ? "a second" : rule.after + " seconds"}` : "";
  return `${when}${after}, ${effects.length ? joinWords(effects) : "nothing happens yet"}${t.every ? ", every time" : ""}.`;
}

// ------------------------------------------------------------------------------------------------- what it can change

// The effects a cause can be connected to from the room ri: this room's chests, torches, blocks and lights, and the
// doors on its walls (a key: doors only)
export function targetsFor(m, cause, ri) {
  const out = [];
  const isKey = cause.type === "thing" && keyOf(cause.value);
  for (const end of m.ends.values()) {
    if (end === cause) continue;
    if (end.type === "door") {
      if (!end.rooms.includes(ri)) continue;
      if (isKey === "small" && end.kind === "boss") continue;
      if (!isKey && end.kind === "boss") continue;
      out.push(end);
      continue;
    }
    if (isKey || end.type !== "thing" || end.ri !== ri || !end.spot) continue;
    const t = obj(end.value);
    if (t.kind === "chest" && t.size !== "ornate") out.push(end);
    else if (t.kind === "torch" && !(cause.type === "thing" && cause.value === t)) out.push(end);
    else if (t.kind === "block" || t.kind === "thing" || waitsKey(t)) out.push(end);
  }
  return out;
}

// The causes an effect can be connected from, in its room: the room's switches and torches, what of the game's own is
// broken or worked there, and its enemies all beaten
export function causesFor(m, effect, ri) {
  const out = [];
  for (const end of m.ends.values()) {
    if (end.type !== "thing" || end.ri !== ri || end === effect) continue;
    const t = obj(end.value);
    if (t.kind === "switch" || (t.kind === "torch" && t.lit !== "by_switch") || setsFlag(t)) out.push(end);
  }
  const room = arr(obj(arr(m.scene.rooms)[ri]).put);
  if (room.some(isFoe)) out.push(m.roomEnd(ri));
  return out;
}
