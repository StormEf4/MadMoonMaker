// Copies of parts already set up (simple mode): Copy in a part's bubble or Ctrl+D picks one up, and Ctrl+C and Ctrl+V
// carry it, to another room too. What's copied is a palette part like any other ("copy"), in hand until it's put down. A
// copy keeps every setting, what makes it appear among them; what it sets off or remembers is its own, as if it had been
// put new: a free flag (one chest opened leaves the other shut, a copied switch opens nothing until it's connected) and
// messages of its own, so a copied sign's words change apart. The boss and the rules aren't copied, nor where Link starts
// and the doors: each is about its own place.
import { join } from "../lib/pointer.js";
import { store } from "../store.js";
import { freeNumber, sceneUses } from "../people/flags.js";
import { artOf, fitsPiece, fitsThing, wordsOf } from "./easy-parts.js";
import { gridOf } from "./model.js";
import { registerParts } from "./palette.js";

const clone = (v) => JSON.parse(JSON.stringify(v));
const obj = (v) => (v && typeof v === "object" && !Array.isArray(v) ? v : {});
// Where a kind of part keeps the flag it sets, and that flag's kind (people/flags.js): a number is made new, a name of
// the project's story kept
const OWN_FLAGS = { chest: ["flag", "c", 0, 31], switch: ["flag", "s", 1, 126], pot: ["flag", "o", 1, 127],
                    crate: ["flag", "o", 1, 127], pickup: ["flag", "o", 1, 127], torch: ["flag", "s", 1, 126],
                    thing: ["flag", "s", 1, 126], creature: ["flag", "s", 1, 126], item: ["once", "s", 1, 126] };
// (the keys whose value is one of the project's messages, by its name: people.schema.json's)
const MESSAGES = new Set(["say", "ask", "text", "welcome", "thanks", "no_money", "no_room", "sold_out"]);

let held = null;  // {type, value, text: {a message's name: it}, words, art}

const typeOf = (ptr) => (/\/pieces\/\d+$/.test(ptr) ? "piece" : /\/put\/\d+$/.test(ptr) ? "thing" : null);

export function copyable(ptr) {
  const type = ptr && typeOf(ptr), v = type && store.get(ptr);
  return !!v && typeof v === "object" && !["boss", "event"].includes(v.kind);
}

function eachMessage(v, fn) {
  if (Array.isArray(v)) return v.forEach((x) => eachMessage(x, fn));
  if (!v || typeof v !== "object") return;
  for (const [k, x] of Object.entries(v)) {
    if (MESSAGES.has(k) && typeof x === "string") fn(v, k, x);
    else eachMessage(x, fn);
  }
}

// A part picked up as it is now (its messages with it, so it can go to another project): whether it could be
export function takeCopy(ptr) {
  if (!copyable(ptr)) return false;
  const value = clone(store.get(ptr)), type = typeOf(ptr), text = {};
  eachMessage(value, (o, k, name) => {
    const m = obj(store.project.text)[name];
    if (m !== undefined) text[name] = clone(m);
  });
  delete value.name;  // (a cutscene's name for the first one)
  held = { type, value, text, words: wordsOf(value, type), art: artOf(value, type) };
  return true;
}
export const heldCopy = () => held;

const isGrid = (room) => Array.isArray(room.cells) || !Array.isArray(room.box);

// The copy put where the maker clicked, one step of the undo
function put(ctx) {
  const { ptr, si, room, cell, at, y } = ctx;
  const value = clone(held.value), text = {};
  for (const k of ["cell", "pos", "at"]) delete value[k];
  if (isGrid(room)) value.cell = cell;
  else value.pos = [Math.round(at[0] / 10) * 10, y, Math.round(at[1] / 10) * 10];
  const names = new Set(Object.keys(obj(store.project.text))), made = new Map();
  eachMessage(value, (o, k, name) => {
    if (!(name in held.text)) return;
    if (!made.has(name)) {
      const stem = name.replace(/\d+$/, "");
      let n = 2;
      while (names.has(stem + n)) n++;
      names.add(stem + n);
      made.set(name, stem + n);
      text[stem + n] = clone(held.text[name]);
    }
    o[k] = made.get(name);
  });
  const own = OWN_FLAGS[value.kind];
  if (own && !(value.kind === "torch" && value.lit === "by_switch")) {
    const [key, kind, lo, hi] = own, was = value[key], uses = sceneUses(store.project, si);
    if (typeof was === "number") value[key] = freeNumber(uses, kind, lo, hi) ?? was;
    else if (was && typeof was.switch === "number") value[key] = { switch: freeNumber(uses, "s", lo, hi) ?? was.switch };
  }
  const list = join(ptr, held.type === "piece" ? "pieces" : "put");
  return store.batch("put a copy of " + held.words.toLowerCase(), () => {
    if (Object.keys(text).length) store.set("/text", { ...obj(store.project.text), ...text });
    if (Array.isArray(store.get(list))) store.insert(join(list, "-"), value);
    else store.set(list, [value]);
    return join(list, store.get(list).length - 1);
  });
}

registerParts("copy", (id) => (id !== "copy" || !held ? null : {
  id, category: "", label: held.words.replace(/^(An?|The) /, "") + ", a copy", art: held.art, keeps: true,
  says: "Click the room for each copy", place: put,
  fits: (ctx) => (held.type !== "piece" ? fitsThing(ctx) : gridOf(ctx.room).cells.length ? fitsPiece(ctx) :
    "Scenery goes in rooms made of squares"),
}));
