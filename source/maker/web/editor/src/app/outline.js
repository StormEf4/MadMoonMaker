// The project's tree (DESIGN.md, "The screen"): Project, Scenes (each with its rooms), Places, Items, People and
// talks, Boss cards, Text, Flags; what each holds, its pointer and its name; which pointers are things of their own
// (a form shows them as links); and the new entries the add buttons make.
import { addCreature } from "../boss/fighters.js";
import { join } from "../lib/pointer.js";
import { fresh } from "../forms/index.js";
import { store } from "../store.js";
import { FIRST_STYLE, lookLike } from "../rooms/styles.js";

const arr = (v) => (Array.isArray(v) ? v : []);
const obj = (v) => (v && typeof v === "object" && !Array.isArray(v) ? v : {});
const named = (v, fallback) => (v && typeof v === "object" && typeof v.name === "string" && v.name ? v.name : fallback);
const words = (m) => (typeof m === "string" ? m : m && typeof m.text === "string" ? m.text : "");
const cut = (s, n = 40) => (s.length > n ? s.slice(0, n - 1) + "..." : s);
const flagName = (f) => (typeof f === "string" ? f : f && typeof f.name === "string" ? f.name : "(a flag)");

// The tree, read from the project: each node {ptr, label, note, children, add, focus}
export function outline(p) {
  p = obj(p);
  const scenes = arr(p.scenes).map((s, i) => ({
    ptr: join("/scenes", i), label: named(s, `scene ${i + 1}`), kind: "scene",
    note: s && s.kind ? s.kind : "", add: { label: "Add a room to " + named(s, "this scene"), fn: () => addRoom(i) },
    children: arr(s && s.rooms).map((r, j) => ({ ptr: join("/scenes", i, "rooms", j), label: named(r, `room ${j + 1}`),
                                                 kind: "room", note: r && r.cells ? "grid" : r && r.box ? "box" : "" })),
  }));
  const places = arr(p.places).map((pl, i) => ({
    ptr: join("/places", i), kind: "place", label: pl && pl.what ? pl.what : `place ${i + 1}`,
    note: pl && typeof pl.scene === "string" ? pl.scene.replace(/^SCENE_/, "") : "",
  }));
  const items = arr(p.items).map((it, i) => ({ ptr: join("/items", i), kind: "item", label: named(it, `item ${i + 1}`),
                                               note: it && it.use ? it.use : "" }));
  const talks = Object.keys(obj(p.talks)).map((k) => ({ ptr: join("/talks", k), kind: "talk", label: k,
                                                        note: arr(p.talks[k]).length + " lines" }));
  const people = [];
  arr(p.scenes).forEach((s, i) => arr(s && s.rooms).forEach((r, j) => arr(r && r.put).forEach((t, n) => {
    if (t && t.kind === "person") {
      people.push({ ptr: join("/scenes", i, "rooms", j, "put", n), kind: "person", label: named(t, "a person"),
                    note: `${named(s, "scene " + (i + 1))}, ${named(r, "room " + (j + 1))}` });
    }
  })));
  const cards = Object.keys(obj(p.cards)).map((k) => ({ ptr: join("/cards", k), kind: "card", label: k,
                                                        note: p.cards[k] && p.cards[k].kind ? p.cards[k].kind : "" }));
  const creatures = Object.keys(obj(p.creatures)).map((k) => ({ ptr: join("/creatures", k), kind: "creature", label: k,
    note: p.creatures[k] && typeof p.creatures[k].creature === "string" ? p.creatures[k].creature : "" }));
  const text = Object.keys(obj(p.text)).map((k) => ({ ptr: join("/text", k), kind: "message", label: k,
                                                      note: cut(words(p.text[k])) }));
  const cutscenes = arr(p.cutscenes).map((c, i) => ({ ptr: join("/cutscenes", i), kind: "cutscene",
                                                     label: named(c, `cutscene ${i + 1}`),
                                                     note: c && c.room ? String(c.room) : "" }));
  const flags = arr(p.flags).map((f, i) => ({ ptr: "/flags", focus: join("/flags", i), kind: "flag", label: flagName(f),
                                              note: f && typeof f === "object" && f.cycle ? "for the cycle" : "kept" }));
  return [
    { id: "project", ptr: "", label: "Project", note: cut(typeof p.name === "string" ? p.name : "", 28) },
    { id: "scenes", ptr: "/scenes", label: "Scenes", children: scenes, add: { label: "Add a scene", fn: addScene } },
    { id: "places", ptr: "/places", label: "Places", children: places, add: { label: "Add a place", fn: addPlace } },
    { id: "items", ptr: "/items", label: "Items", children: items, add: { label: "Add an item", fn: addItem } },
    { id: "people", ptr: "/talks", label: "People and talks", add: { label: "Add a talk", fn: addTalk },
      count: talks.length + people.length,
      children: [{ ptr: "/talks", label: "Talks", kind: "group", children: talks },
                 { ptr: null, label: "People", kind: "group", children: people,
                   add: { label: "Add a person to the first room", fn: addPerson } }] },
    { id: "cards", ptr: "/cards", label: "Attack cards", children: cards, add: { label: "Add a card", fn: addCard } },
    { id: "creatures", ptr: "/creatures", label: "Creatures", children: creatures,
      add: { label: "Make a creature", fn: () => join("/creatures", addCreature()) } },
    { id: "cutscenes", ptr: "/cutscenes", label: "Cutscenes", children: cutscenes,
      add: { label: "Make a cutscene", fn: addCutscene } },
    { id: "text", ptr: "/text", label: "Text", children: text, add: { label: "Add a message", fn: addText } },
    { id: "flags", ptr: "/flags", label: "Flags", children: flags, add: { label: "Add a flag", fn: addFlag } },
  ];
}

const SECTION = /^\/(scenes|places|items|talks|cards|cutscenes|text|flags)$/;
const THING = /^\/(?:scenes\/\d+(?:\/rooms\/\d+)?|places\/\d+|items\/\d+|talks\/[^/]+|cards\/[^/]+|cutscenes\/\d+|text\/[^/]+)$/;
const SECTION_WORDS = { scenes: "Scenes", places: "Places", items: "Items", talks: "Talks", cards: "Boss cards",
                        cutscenes: "Cutscenes", text: "Text", flags: "Flags" };

// Whether a pointer is a thing with a place of its own in the tree, and its name and note if so
export function nodeAt(ptr, p = store.project) {
  if (SECTION.test(ptr)) {
    const v = p && p[ptr.slice(1)];
    const n = Array.isArray(v) ? v.length : v && typeof v === "object" ? Object.keys(v).length : 0;
    return { label: SECTION_WORDS[ptr.slice(1)], note: n ? String(n) : "none yet", section: true };
  }
  if (!THING.test(ptr)) return null;
  for (const section of outline(p)) {
    for (const n of section.children || []) {
      if (n.ptr === ptr) return n;
      for (const m of n.children || []) if (m.ptr === ptr) return m;
    }
  }
  return null;
}

// The trail to a pointer: the project, its section, the thing and the things it's in
export function trail(ptr, p = store.project) {
  const out = [{ ptr: "", label: "Project" }];
  const keys = ptr.split("/").slice(1);
  let at = "";
  for (const k of keys) {
    at += "/" + k;
    const n = nodeAt(at, p);
    if (n) out.push({ ptr: at, label: n.label });
  }
  return out;
}

// New entries, each one step of the undo, and where it goes: the thing made is shown

const sceneNames = () => arr(store.get("/scenes")).map((s) => s && s.name).filter(Boolean);

// East of every room of the scene, a little apart (rooms that meet need a way between them)
function freeSpot(rooms) {
  let x = 0, any = false;
  for (const r of arr(rooms)) {
    if (!r) continue;
    let east = null;
    if (Array.isArray(r.box)) east = Math.max(r.box[0], r.box[2]);
    else if (Array.isArray(r.cells) && Array.isArray(r.at)) {
      east = r.at[0] + (r.cell || 100) * Math.max(0, ...r.cells.map((row) => String(row).length));
    }
    if (east !== null) {
      x = Math.max(x, east + 300);
      any = true;
    }
  }
  return [any ? Math.ceil(x / 100) * 100 : 0, 0];
}

// A new room, in the first style (rooms/styles.js: the game's own walls and floor) or as another room is
export function newRoom(rooms, name, like = FIRST_STYLE) {
  return { name, at: freeSpot(rooms), cell: 100, height: 240, cells: ["aaaa", "aaaa", "aaaa", "aaaa"], legend: { a: 0 },
           ...lookLike(like) };
}

function ensure(ptr, empty) {
  const v = store.get(ptr);
  if (v === undefined || v === null || typeof v !== "object") store.set(ptr, empty);
}

export function addScene() {
  const name = fresh(sceneNames(), "scene");
  const room = newRoom([], "room1");
  return store.batch("add scene " + name, () => {
    ensure("/scenes", []);
    store.insert("/scenes/-", { name, kind: "dungeon", music: FIRST_STYLE.music, rooms: [room],
                                spawns: [{ room: "room1", cell: [1, 1], yaw: 0 }] });
    return join("/scenes", store.get("/scenes").length - 1);
  });
}

// A new room joined by a door to the scene's room furthest east, along its east wall (or, in a scene with none, at
// the grid's start)
function eastmost(rooms) {
  let best = null;
  for (const r of arr(rooms)) {
    if (!r || typeof r.name !== "string") continue;
    let x, z, rows;
    if (Array.isArray(r.box) && r.box.length === 4) {
      x = Math.max(r.box[0], r.box[2]);
      z = Math.min(r.box[1], r.box[3]);
      rows = Math.floor(Math.abs(r.box[3] - r.box[1]) / 100);
    } else if (Array.isArray(r.cells) && Array.isArray(r.at)) {
      const cell = r.cell || 100;
      x = r.at[0] + cell * Math.max(0, ...r.cells.map((row) => String(row).length));
      z = r.at[1];
      rows = Math.floor((r.cells.length * cell) / 100);
    } else continue;
    if (!best || x > best.x) best = { room: r, x, z, rows: Math.max(1, Math.min(8, rows)) };
  }
  return best;
}

export function addRoom(i) {
  const scene = store.get(join("/scenes", i));
  const rooms = arr(scene && scene.rooms);
  const name = fresh(rooms.map((r) => r && r.name).filter(Boolean), "room");
  const east = eastmost(rooms);
  const room = east ? { name, at: [east.x, east.z], cell: 100, height: 240, cells: Array(east.rows).fill("aaaa"),
                        legend: { a: 0 }, ...lookLike(east.room) } : newRoom(rooms, name, rooms[0]);
  return store.batch("add room " + name, () => {
    ensure(join("/scenes", i, "rooms"), []);
    store.insert(join("/scenes", i, "rooms", "-"), room);
    if (east) {
      ensure(join("/scenes", i, "doors"), []);
      store.insert(join("/scenes", i, "doors", "-"), { kind: "door", rooms: [east.room.name, name] });
    }
    return join("/scenes", i, "rooms", rooms.length);
  });
}

export function addPlace() {
  const scene = sceneNames()[0];
  return store.batch("add a place", () => {
    ensure("/places", []);
    store.insert("/places/-", { what: "door", scene: "SCENE_CLOCKTOWER", room: 0, pos: [0, 0, 0], yaw: 0,
                                to: scene ? { scene, spawn: 0 } : "back", way_back: true });
    return join("/places", store.get("/places").length - 1);
  });
}

export function addItem() {
  const items = arr(store.get("/items"));
  const name = fresh(items.map((it) => it && it.name).filter(Boolean), "Item ");
  return store.batch("add item " + name, () => {
    ensure("/items", []);
    store.insert("/items/-", { id: name.toLowerCase().replace(/\W+/g, "_"), name, use: "none" });
    return join("/items", items.length);
  });
}

// A cutscene in the first room there is, played as Link comes into it (its timeline's to fill)
export function addCutscene() {
  const s = arr(store.get("/scenes")).find((x) => x && x.name && arr(x.rooms).some((r) => r && r.name));
  const room = s ? arr(s.rooms).find((r) => r && r.name) : null;
  const names = arr(store.get("/cutscenes")).map((c) => c && c.name).filter(Boolean);
  const name = fresh(names, "cutscene");
  return store.batch("add cutscene " + name, () => {
    ensure("/cutscenes", []);
    store.insert("/cutscenes/-", { name, scene: s ? s.name : "", room: room ? room.name : "", plays: "enter",
                                   once: true, skip: true,
                                   tracks: [{ kind: "camera", name: "Camera", clips: [] },
                                            { kind: "words", name: "Words", clips: [] },
                                            { kind: "actor", name: "Link", who: "link", clips: [] }] });
    return join("/cutscenes", store.get("/cutscenes").length - 1);
  });
}

export function addText(words = "") {
  const name = fresh(Object.keys(obj(store.get("/text"))), "message");
  return store.batch("add message " + name, () => {
    ensure("/text", {});
    store.insert(join("/text", name), words);
    return join("/text", name);
  });
}

export function addTalk() {
  const name = fresh(Object.keys(obj(store.get("/talks"))), "talk");
  return store.batch("add talk " + name, () => {
    const say = addText("Hello!").split("/").pop();
    ensure("/talks", {});
    store.insert(join("/talks", name), [{ say }]);
    return join("/talks", name);
  });
}

export function addPerson() {
  const scenes = arr(store.get("/scenes"));
  const i = scenes.findIndex((s) => s && arr(s.rooms).length);
  if (i === -1) return null;
  const room = scenes[i].rooms[0];
  const put = arr(room.put);
  const name = fresh(put.map((t) => t && t.name).filter(Boolean), "person");
  return store.batch("add person " + name, () => {
    ensure(join("/scenes", i, "rooms", 0, "put"), []);
    store.insert(join("/scenes", i, "rooms", 0, "put", "-"), Array.isArray(room.cells) ?
      { kind: "person", name, cell: [1, 1], yaw: 0 } : { kind: "person", name, pos: [0, 0, 0], yaw: 0 });
    return join("/scenes", i, "rooms", 0, "put", put.length);
  });
}

export function addCard() {
  const name = fresh(Object.keys(obj(store.get("/cards"))), "card");
  return store.batch("add card " + name, () => {
    ensure("/cards", {});
    store.insert(join("/cards", name), { kind: "charge" });
    return join("/cards", name);
  });
}

export function addFlag() {
  const flags = arr(store.get("/flags"));
  const name = fresh(flags.map(flagName), "flag");
  return store.batch("add flag " + name, () => {
    ensure("/flags", []);
    store.insert("/flags/-", name);
    return "/flags";
  });
}

// The new entry a list of the project's makes (the tree's + and a form's Add alike), or null for the format's own
export function adderFor(ptr) {
  const top = { "/scenes": addScene, "/places": addPlace, "/items": addItem, "/talks": addTalk, "/cards": addCard, "/creatures": () => join("/creatures", addCreature()),
                "/text": () => addText(), "/flags": addFlag }[ptr];
  if (top) return top;
  const m = /^\/scenes\/(\d+)\/rooms$/.exec(ptr);
  return m ? () => addRoom(+m[1]) : null;
}

// A blank project: one scene of one room, its start there, and its own game beginning at it (app/begins.js)
export function blankProject() {
  return { format: "maker-2", name: "A new project", about: "",
           text: { scene1_title: "A New Place" },
           scenes: [{ name: "scene1", title: "scene1_title", kind: "dungeon", music: FIRST_STYLE.music,
                      rooms: [newRoom([], "room1")],
                      spawns: [{ room: "room1", cell: [1, 1], yaw: 0 }] }],
           start: { scene: "scene1", spawn: 0 }, begin: "dungeon" };
}
