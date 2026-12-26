// Simple mode's people (EASY.md; README.md, "Simple mode: characters"): a person put in a room opens as its simple
// view (easy-person.js), a conversation (one of the project's, or a person's or a sign's own) as speech bubbles read
// from the top (easy-talk.js), and the palette's People: one part per look, a person of that look with a first line
// of words. Advanced mode's views (index.js, priority 10) stay as they are: these answer only while isSimple().
import { html } from "../lib/html.js";
import { join } from "../lib/pointer.js";
import { isSimple } from "../mode.js";
import { store } from "../store.js";
import { freshName } from "../refs.js";
import { registerView } from "../views.js";
import { registerCategory, registerPart } from "../rooms/palette.js";
import { fitsThing } from "../rooms/easy-parts.js";
import { LOOK_WORDS } from "./art.js";
import { PersonSimple } from "./easy-person.js";
import { TalkSimple } from "./easy-talk.js";
import { arr, obj, slug } from "./easy-ui.js";
import { OWN_TALK, TALK_VIEW } from "./talk.js";

const PUT = /^\/scenes\/\d+\/rooms\/\d+\/put\/\d+$/;

registerView({
  id: "easy.person",
  priority: 20,
  match: (ptr) => {
    if (!isSimple() || !PUT.test(ptr)) return null;
    const v = store.get(ptr);
    return v && typeof v === "object" && v.kind === "person" ? {} : null;
  },
  component: ({ ptr }) => html`<${PersonSimple} ptr=${ptr} />`,
});

registerView({
  id: "easy.talk",
  priority: 20,
  match: (ptr) => (isSimple() && (TALK_VIEW.test(ptr) || OWN_TALK.test(ptr)) && Array.isArray(store.get(ptr)) ? {} :
    null),
  component: ({ ptr }) => html`<${TalkSimple} ptr=${ptr} />`,
});

// ------------------------------------------------------------------------------------------------ the palette
registerCategory({ id: "people", label: "People", art: "cat:people", order: 40 });
registerCategory({ id: "boss", label: "Boss", art: "cat:boss", order: 50 });
registerCategory({ id: "items", label: "Items", art: "cat:items", order: 60 });

// Each look's first words: short enough for any box
const HELLO = {
  man: "Hello! I mend the roofs\naround here.",
  woman: "Hello! Lovely day,\nisn't it?",
  child: "Hi! Want to play?",
  old_woman: "Oh, a visitor! Come in,\ncome in.",
  goron: "Hey there, little friend!",
  zora: "The water is fine today.",
  deku: "Hello, traveller!",
  scholar: "Ah, a curious mind!",
};

// A name of the maker's for a new person: the look's word, then "Carpenter 2", "Carpenter 3"...
export function freshPersonName(project, word) {
  const names = new Set();
  for (const s of arr(project && project.scenes)) {
    for (const r of arr(s && s.rooms)) for (const t of arr(r && r.put)) if (t && typeof t.name === "string") names.add(t.name);
  }
  if (!names.has(word)) return word;
  let n = 2;
  while (names.has(`${word} ${n}`)) n += 1;
  return `${word} ${n}`;
}

// Where a part is put: on the clicked cell of a grid room, at the clicked spot of a box room
export function spotOf(ctx) {
  if (Array.isArray(ctx.cell)) return { cell: [ctx.cell[0], ctx.cell[1]] };
  const room = obj(ctx.room);
  const y = typeof ctx.y === "number" ? ctx.y : typeof room.floor === "number" ? room.floor : 0;
  const at = Array.isArray(ctx.at) ? ctx.at : [0, 0];
  return { pos: [Math.round(at[0]), y, Math.round(at[1])] };
}

// Puts a thing at the end of the room's things: its pointer
export function putInRoom(roomPtr, thing) {
  const list = arr(store.get(join(roomPtr, "put")));
  store.set(join(roomPtr, "put"), [...list, thing]);
  return join(roomPtr, "put", String(list.length));
}

export function placePerson(ctx, look, word) {
  const name = freshPersonName(store.project, word);
  const msg = freshName("message", `${slug(name, "person")}_says`);
  return store.batch(`put a ${word.toLowerCase()}`, () => {
    store.set("/text", { ...obj(store.get("/text")), [msg]: { text: HELLO[look] || "Hello!" } });
    return putInRoom(ctx.ptr, { kind: "person", look, name, ...spotOf(ctx), talk: [{ say: msg }] });
  });
}

LOOK_WORDS.forEach(([look, word, tip], i) => {
  registerPart({
    id: `person:${look}`,
    category: "people",
    label: word,
    art: `look:${look}`,
    tip: `${tip}. Says hello when Link talks to them.`,
    order: i,
    fits: fitsThing,  // (on a floor, with nothing else there)
    place: (ctx) => placePerson(ctx, look, word),
  });
});
