// What a flag is about, in words, found by where it's set (simple mode shows no flag by its name or number: EASY.md's
// rule 3). A project flag is told by its setter (refs.js's uses): a talk's line ("Mira gave Link 20 Rupees", "Link
// answered "Yes" to Mira", "Link has talked to Pip"), a shop's sale ("Link bought the Piece of Heart from Gor"), an item
// taken ("Link took the Lucky Gem"), a boss beaten, an item used; a scene's own flag by the thing that sets it (a floor
// switch pressed, a torch lit, a chest opened, a room's enemies beaten). conditions() is the menu of "Only if": what the
// project has that a conversation can wait on, each in words.
import { isFoe } from "../boss/fighters.js";
import { get, join } from "../lib/pointer.js";
import { uses } from "../refs.js";
import { giWords, PICKUPS, wordsOf } from "./words.js";
import { arr, capital, obj, roomWords } from "./easy-ui.js";
import { kindOf, resolve, slots, getSlot, choiceLines } from "./talkops.js";
import { pretty } from "../easy/words.js";

const TALK_AT = /^(\/talks\/[^/]+|\/scenes\/\d+\/rooms\/\d+\/put\/\d+\/talk)\/(\d+)(\/do\/\d+)?\/(set|clear)$/;
const THING = /^(\/scenes\/(\d+)\/rooms\/(\d+)\/put\/(\d+))/;

export const flagKey = (f) => (typeof f === "string" ? f : JSON.stringify(f));
const textOf = (m) => (typeof m === "string" ? m : m && typeof m.text === "string" ? m.text : "");

// An item's name in words: one of the game's ("a Piece of Heart") or the project's ("the Lucky Charm")
export function itemWords(project, ref) {
  if (typeof ref !== "string" || !ref) return "an item";
  if (ref.startsWith("GI_")) {
    const w = giWords(ref);
    return /^(\d|A |An )/.test(w) ? w.replace(/^A /, "a ").replace(/^An /, "an ") : /s\b/.test(w.split(" ")[0]) ?
      w : (/^[AEIOU]/.test(w) ? "an " : "a ") + w;
  }
  const it = arr(project && project.items).find((x) => x && (x.id === ref || x.name === ref));
  return "the " + (it ? it.name || it.id : ref);
}
export const rupeeWords = (n) => `${n} Rupee${n === 1 ? "" : "s"}`;

// Who says a talk: its person's or sign's name ("Mira", "the sign"), or each person who says a shared one
export function whoSays(project, talkPtr) {
  const own = /^(\/scenes\/\d+\/rooms\/\d+\/put\/\d+)\/talk$/.exec(talkPtr);
  const nameOf = (t) => (t && typeof t.name === "string" && t.name ? pretty(t.name) : t && t.kind === "sign" ?
    "the sign" : "someone");
  if (own) return { names: [nameOf(get(project, own[1]))], ptrs: [own[1]] };
  const name = talkPtr.slice("/talks/".length);
  const names = [], ptrs = [];
  arr(project && project.scenes).forEach((s, si) => arr(s && s.rooms).forEach((r, ri) => arr(r && r.put)
    .forEach((t, k) => {
      if (t && (t.kind === "person" || t.kind === "sign") && t.talk === name) {
        names.push(nameOf(t));
        ptrs.push(`/scenes/${si}/rooms/${ri}/put/${k}`);
      }
    })));
  return { names: names.length ? names : ["someone"], ptrs };
}
export const andWords = (list) => (list.length < 2 ? list[0] || "" : list.slice(0, -1).join(", ") + " and " +
  list[list.length - 1]);

// What one talk node that sets (or clears) a flag is about: a gift beside it, the answer that leads to it, or the talk
export function talkStory(project, talkPtr, i, doAt = null) {
  const nodes = arr(get(project, talkPtr));
  const who = andWords(whoSays(project, talkPtr).names);
  const gift = (n) => {
    if (!n || typeof n !== "object") return null;
    if (typeof n.give === "string") return { item: n.give, words: itemWords(project, n.give) };
    if (typeof n.rupees === "number") return { rupees: n.rupees, words: rupeeWords(n.rupees) };
    for (const a of arr(n.do)) {
      if (a && typeof a.give === "string") return { item: a.give, words: itemWords(project, a.give) };
      if (a && typeof a.rupees === "number") return { rupees: a.rupees, words: rupeeWords(a.rupees) };
    }
    return null;
  };
  const node = nodes[i];
  // a gift in the same line, the next two, or the one before
  const near = [node];
  let at = i;
  for (let s = 0; s < 2 && at >= 0 && nodes[at]; s++) {
    at = resolve(nodes, nodes[at].next);
    if (at >= 0) near.push(nodes[at]);
  }
  const before = nodes.findIndex((n) => n && slots(n).some((sl) => resolve(nodes, getSlot(n, sl)) === i));
  if (before >= 0 && !["ask", "if", "pay"].includes(kindOf(nodes[before]))) near.push(nodes[before]);
  for (const n of near) {
    const g = gift(n);
    if (g) return { kind: "gift", item: g.item, words: `${who} gave Link ${g.words}`, who };
  }
  // the answer that leads to it
  if (before >= 0) {
    const n = nodes[before];
    if (kindOf(n) === "ask") {
      const slot = slots(n).find((sl) => resolve(nodes, getSlot(n, sl)) === i);
      const c = choiceLines(textOf(obj(project.text)[n.ask]));
      if (slot && c && c.lines[slot[1]] !== undefined) {
        return { kind: "answer", words: `Link answered "${c.lines[slot[1]].trim()}" to ${who}`, who };
      }
    }
    if (kindOf(n) === "pay" && resolve(nodes, n.then) === i) {
      return { kind: "paid", words: `Link paid ${who} ${rupeeWords(n.pay)}`, who };
    }
  }
  void doAt;
  return { kind: "talked", words: `Link has talked to ${who}`, who };
}

// Every project flag's story, by its setters: Map name -> {words, kind, item, ptr}
const cache = new WeakMap();
export function stories(project) {
  if (!project || typeof project !== "object") return new Map();
  let out = cache.get(project);
  if (out) return out;
  out = new Map();
  for (const [name, list] of uses(project).flag) {
    for (const u of list) {
      if (u.role !== "sets") continue;
      const s = storyOfUse(project, u.ptr);
      if (s && !out.has(name)) out.set(name, { ...s, ptr: u.ptr });
    }
  }
  cache.set(project, out);
  return out;
}

function thingIn(project, ptr) {
  const m = THING.exec(ptr);
  if (!m) return null;
  return { t: obj(get(project, m[1])), room: `/scenes/${m[2]}/rooms/${m[3]}`, ptr: m[1] };
}

function storyOfUse(project, ptr) {
  const talk = TALK_AT.exec(ptr);
  if (talk) return talkStory(project, talk[1], +talk[2], talk[3] || null);
  const th = thingIn(project, ptr);
  if (/\/reward\/flag$/.test(ptr) && th) {
    return { kind: "boss", words: `the boss in ${roomWords(project, th.room)} is beaten` };
  }
  if (/\/reward\/heart$/.test(ptr) && th) return { kind: "heart", words: "Link took the boss's heart container" };
  const shop = /\/shop\/items\/(\d+)\/once$/.exec(ptr);
  if (shop && th) {
    const it = obj(arr(obj(th.t.shop).items)[+shop[1]]);
    return { kind: "bought", item: it.item, words: `Link bought ${itemWords(project, it.item)} from ${pretty(th.t.name) ||
      "the shop"}` };
  }
  if (/\/put\/\d+\/once$/.test(ptr) && th && th.t.kind === "item") {
    return { kind: "took", item: th.t.item, words: `Link took ${itemWords(project, th.t.item)}` };
  }
  if (/\/put\/\d+\/once$/.test(ptr) && th && th.t.kind === "pickup") {
    return { kind: "took", words: `Link took ${wordsOf(PICKUPS, th.t.item || "rupee_green").replace(/^A /, "a ")} in ${
      roomWords(project, th.room)}` };
  }
  if (/\/then\/set$/.test(ptr) && th) return { kind: "event", words: `the puzzle in ${roomWords(project, th.room)} is solved` };
  const item = /^\/items\/(\d+)\/flag$/.exec(ptr);
  if (item) {
    const it = obj(arr(project.items)[+item[1]]);
    return { kind: "used", item: it.id || it.name, words: `Link used ${itemWords(project, it.id || it.name)}` };
  }
  if (th) return { kind: "thing", words: `something in ${roomWords(project, th.room)} happened` };
  return null;
}

// A scene's own flags ({switch: n}, {chest: n}, {cleared: n}, {collectible: n}), by the things in it that set them:
// [{flag, words}]
export function sceneStories(project, si) {
  const out = [];
  const scene = obj(arr(project && project.scenes)[si]);
  arr(scene.rooms).forEach((r, ri) => {
    const room = `/scenes/${si}/rooms/${ri}`;
    const where = roomWords(project, room);
    arr(r && r.put).forEach((t) => {
      if (!t || typeof t !== "object") return;
      if (t.kind === "switch" && typeof t.flag === "number") {
        out.push({ flag: { switch: t.flag }, words: `the floor switch in ${where} is pressed` });
      } else if (t.kind === "torch" && t.lit === "sets_switch" && typeof t.flag === "number") {
        out.push({ flag: { switch: t.flag }, words: `the torch in ${where} is lit` });
      } else if (t.kind === "chest" && typeof t.flag === "number") {
        out.push({ flag: { chest: t.flag }, words: `Link opened the chest in ${where}` });
      } else if (t.kind === "event" && t.then && t.then.set && typeof t.then.set === "object") {
        out.push({ flag: t.then.set, words: `the puzzle in ${where} is solved` });
      }
    });
    if (arr(r && r.put).some(isFoe)) {
      out.push({ flag: { cleared: ri }, words: `the enemies in ${where} are beaten` });
    }
  });
  const seen = new Set();
  return out.filter((s) => !seen.has(flagKey(s.flag)) && seen.add(flagKey(s.flag)));
}

// A flag in words, as "Only if" says it: {words, kind, item}
export function flagWords(project, flag, si = -1) {
  if (typeof flag === "string") {
    const s = stories(project).get(flag);
    if (s) return s;
    return { kind: "unknown", words: "something remembered elsewhere happened" };
  }
  const hit = si >= 0 ? sceneStories(project, si).find((s) => flagKey(s.flag) === flagKey(flag)) : null;
  return hit ? { kind: "scene", words: hit.words } : { kind: "unknown", words: "something in this place happened" };
}

// "Only if"'s menu: what a conversation in scene si (or -1: anywhere) can wait on. [{flag, words, has}] ("has": an
// item Link has by then, the flag set where he gets it)
export function conditions(project, si) {
  const out = [];
  for (const [name, s] of stories(project)) {
    const has = (s.kind === "gift" || s.kind === "bought" || s.kind === "took") && s.item ? s.item : null;
    out.push({ flag: name, words: s.words, has: has ? `Link has ${itemWords(project, has)}` : null });
  }
  if (si >= 0) for (const s of sceneStories(project, si)) out.push({ flag: s.flag, words: s.words, has: null });
  return out;
}

export { join };
