// The names the project's things go by, and where each is named (DESIGN.md, "The contract": refs.js). A message, a
// talk, a boss's card and a flag are named elsewhere by their names, and the project's items by their id or name. The
// uses are found by walking the project with its format (forms/schema.js): a field of one of common.schema.json's
// kinds ("message", "flag", "item"), a person's or a sign's "talk" when it's a name, a boss phase's or a creature's card
// by its name, a creature by its name,
// an item's "about" when it names a message, and the item a pickup or a place names. So a view shows where each thing
// is used, and a rename takes every use along with it, in one step of the undo.
//
//   uses(project): {message, talk, card, flag, item, creature}, each a Map from a name to its uses; a use is {ptr, kind, name,
//     key (its field's key), role ("names"; a flag's "sets", "clears" or "reads"; an item's "lies", "holds" (a
//     chest), "sells", "gives" or "needs"), help (its field's words in the format)}. Made once for each project
//     (compared by identity).
//   usesOf(kind, name, project): the uses of one.
//   renameRef(kind, from, to, label): a message, a talk or a card (its key renamed in place) or a flag (its entry),
//     and every use of it, one step of the undo. False, and nothing done, when `to` is empty, taken or the same.
//   renameKey(ptr, from, to, label): a key of a map renamed in place: renameRef's for "/text", "/talks", "/cards" and "/creatures",
//     store.move's for any other map.
//   freshName(kind, stem, project, also): a name free for a kind's new one (simple mode's names for what it makes).
import { get, join, last, parent } from "./lib/pointer.js";
import { deref, objectShape, ROOT, settle } from "./forms/schema.js";
import { store } from "./store.js";

// Where each kind of named thing lives in the project
export const HOMES = { message: "/text", talk: "/talks", card: "/cards", flag: "/flags", creature: "/creatures" };
const MAPS = { "/text": "message", "/talks": "talk", "/cards": "card", "/creatures": "creature" };
// A flag field's part in the story, by its key (a list's: the list's key): the rest read it
const FLAG_ROLES = { set: "sets", flag: "sets", once: "sets", heart: "sets", clear: "clears" };
const CARD_AT = /.\/cards\/\d+(\/card)?$/;  // (a phase's or a creature's list, never the project's own "/cards")

const cache = new WeakMap();
const empty = () => ({ message: new Map(), talk: new Map(), card: new Map(), flag: new Map(), item: new Map(),
                       creature: new Map() });

export function uses(project = store.project) {
  if (!project || typeof project !== "object") return empty();
  let found = cache.get(project);
  if (!found) {
    found = empty();
    walk({ s: { $ref: ROOT }, file: ROOT }, project, "", found, project, 0);
    cache.set(project, found);
  }
  return found;
}

export const usesOf = (kind, name, project = store.project) => uses(project)[kind].get(name) || [];

function add(found, kind, name, ptr, key, role, help) {
  let list = found[kind].get(name);
  if (!list) found[kind].set(name, (list = []));
  list.push({ ptr, kind, name, key, role, help });
}

// An item's use by where it is: lying in a room, in a chest, sold, given in a talk, or needed by a place
function itemRole(ptr, key, project) {
  if (key === "give") return "gives";
  if (/\/shop\/items\/\d+\/item$/.test(ptr)) return "sells";
  if (key === "not_item" || /\/when\/item$/.test(ptr)) return "needs";
  const thing = get(project, parent(ptr));
  if (key === "item" && thing && thing.kind === "chest") return "holds";
  return "lies";
}

function walk(sref, v, ptr, found, project, depth) {
  if (!sref || depth > 60 || v === undefined || v === null) return;
  let st, help;
  try {
    st = settle(sref, v);
    help = deref(sref.s, sref.file).s.description || st.s.description || "";
  } catch (e) {
    return;
  }
  const key = ptr ? last(ptr) : "";
  if (st.kind === "message" || st.kind === "flag" || st.kind === "item") {
    if (typeof v !== "string") return;  // (a switch flag of the scene's own, by its number)
    if (st.kind === "message") add(found, "message", v, ptr, key, "names", help);
    else if (st.kind === "item") add(found, "item", v, ptr, key, itemRole(ptr, key, project), help);
    else {
      const k = /^\d+$/.test(key) ? last(parent(ptr)) : key;
      add(found, "flag", v, ptr, k, FLAG_ROLES[k] || "reads", help);
    }
    return;
  }
  if (st.kind) return;  // (a place, a colour, an entrance...: no names of these)
  if (typeof v === "string") {
    if (CARD_AT.test(ptr)) add(found, "card", v, ptr, key, "names", help);
    else if (key === "creature") add(found, "creature", v, ptr, key, "names", help);
    else if (key === "talk") add(found, "talk", v, ptr, key, "names", help);
    else if (key === "about" && project.text && Object.hasOwn(project.text, v)) {
      add(found, "message", v, ptr, key, "names", help);
    } else if ((key === "item" || key === "not_item") && !Array.isArray(st.s.enum)) {
      add(found, "item", v, ptr, key, itemRole(ptr, key, project), help);  // (a pickup of the game's own is from a menu)
    }
    return;
  }
  if (Array.isArray(v)) {
    if (st.s.items) v.forEach((x, i) => walk({ s: st.s.items, file: st.file }, x, ptr + "/" + i, found, project,
                                             depth + 1));
    return;
  }
  if (typeof v === "object") {
    const o = objectShape(st.s, st.file, v);
    for (const k of Object.keys(v)) {
      const p = o.props[k] || o.extra(k);
      if (p) walk(p, v[k], join(ptr, k), found, project, depth + 1);
    }
  }
}

const flagName = (f) => (typeof f === "string" ? f : f && typeof f === "object" ? f.name : undefined);

// Whether a name is free for a kind's new name
export function taken(kind, name, project = store.project) {
  if (kind === "flag") return (Array.isArray(project && project.flags) ? project.flags : []).some((f) =>
    flagName(f) === name);
  const home = get(project, HOMES[kind]);
  return !!home && typeof home === "object" && Object.hasOwn(home, name);
}

export function renameRef(kind, from, to, label = `rename ${from}`) {
  if (!HOMES[kind] || typeof to !== "string" || !to || to === from || taken(kind, to)) return false;
  const project = store.project;
  let at = null;
  if (kind === "flag") {
    const i = (Array.isArray(project.flags) ? project.flags : []).findIndex((f) => flagName(f) === from);
    if (i === -1) return false;
    at = join("/flags", i);
  } else if (!taken(kind, from)) return false;
  const list = usesOf(kind, from, project);
  store.batch(label, () => {
    // (the uses first: their pointers are the project's before the rename, and one may be inside the renamed thing)
    for (const u of list) store.set(u.ptr, to);
    if (kind === "flag") {
      const f = store.get(at);
      store.set(at, typeof f === "string" ? to : { ...f, name: to });
    } else store.move(join(HOMES[kind], from), join(HOMES[kind], to));
  });
  return true;
}

export function renameKey(ptr, from, to, label = `rename ${from}`) {
  if (MAPS[ptr]) return renameRef(MAPS[ptr], from, to, label);
  if (!to || to === from || store.get(join(ptr, to)) !== undefined) return false;
  store.move(join(ptr, from), join(ptr, to), label);
  return true;
}

// A name free for a kind's new one (a message, a talk, a card or a flag): `stem` itself while it's free, else stem2,
// stem3... (simple mode names what it makes: "mira_says1", "keep_boss_beaten")
export function freshName(kind, stem, project = store.project, also = []) {
  const busy = (n) => taken(kind, n, project) || also.includes(n);
  if (!busy(stem)) return stem;
  for (let i = 2; ; i++) if (!busy(stem + i)) return stem + i;
}
