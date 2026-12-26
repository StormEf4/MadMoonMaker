// The palette's parts (EASY.md, "Shared pieces"): what a maker puts in a room in simple mode, by category. The make
// lane's room view shows the palette; every lane registers the parts it owns, from its own index.js:
//
//   registerCategory({ id: "things", label: "Things", art: "cat:things", order: 20 });
//   registerPart({ id: "chest", category: "things", label: "Chest", art: "chest", order: 10,
//                  tip: "Holds an item. Small, big or ornate.", place(ctx) { ...; return ptr; } });
//
// place(ctx) puts the part where the maker clicked, through the store, as one step of the undo, and answers the
// pointer of what it made (the room view chooses it and opens its bubble) or null. ctx: {ptr (the room's), si, ri,
// room, project, at: [x, z] (the game's spot clicked), cell: [column, row] or null (a box room), y (the floor's height
// there)}. fits(ctx), if given, answers null where it can go or one plain sentence why not ("A door goes on a wall
// another room touches."). spot(ctx), if given, answers [x, z] where it would stand there, where that isn't the cell's
// middle (one on a wall). shown(project, room), if given, answers whether the palette offers it at all (an item of
// the project's only once there is one). A tool rather than a part (Floor, Pit, Eraser...) is the make lane's own.
// A category registered again by another lane keeps what the first gave that the second doesn't (its tip; its empty:
// {when(project), line, part, button}, the line and button an empty category shows, the button arming the part).
// Where a category holds more than tiles can show (every model of the game's), it gives panel, the component drawn in
// the tiles' place ({project, room, armed, onArm}), and registerParts(prefix, make) answers the part of any id that
// starts so (make(id): a part, or null); found(words) says how many of its own the palette's search finds there, and
// find(words) has its panel search for them. groups, if given, are its headings ([[id, heading], ...]: a part's "group"
// is the one it's under, the first where it says none), and note(project, room) a line under its tiles, or null.
// more(project), if given, answers tiles past the parts registered ({id, label,
// art, tip}), one for each thing of the project's own: registerParts makes each its part. A part that says keeps: true
// stays in the maker's hand once it's put (a copy), and says is its line there.
const categories = [];
const makers = [];
const parts = [];
const subs = new Set();

function changed() {
  for (const f of [...subs]) f();
}

export function registerCategory(entry) {
  if (!entry || !entry.id || !entry.label) throw new Error("registerCategory: an id and a label");
  const i = categories.findIndex((c) => c.id === entry.id);
  const before = i !== -1 ? categories.splice(i, 1)[0] : {};
  categories.push({ order: 50, art: `cat:${entry.id}`, ...before, ...entry });
  categories.sort((a, b) => a.order - b.order);
  changed();
}

export function registerPart(entry) {
  if (!entry || !entry.id || !entry.category || !entry.label || typeof entry.place !== "function") {
    throw new Error("registerPart: an id, a category, a label and place(ctx)");
  }
  const i = parts.findIndex((p) => p.id === entry.id);
  if (i !== -1) parts.splice(i, 1);
  parts.push({ order: 50, art: entry.id, ...entry });
  parts.sort((a, b) => a.order - b.order);
  changed();
}

export function registerParts(prefix, make) {
  makers.push({ prefix, make });
}

export const paletteCategories = () => categories.slice();
export const paletteParts = (category) => parts.filter((p) => !category || p.category === category);
export function palettePart(id) {
  const maker = makers.find((m) => String(id).startsWith(m.prefix));
  return parts.find((p) => p.id === id) || (maker && maker.make(id)) || null;
}

// Something put in the maker's hand from outside the room view (a bubble's Copy): {type, id}, as a tile chosen gives it
const hands = new Set();
export const hold = (armed) => { for (const f of [...hands]) f(armed); };
export function onHold(f) {
  hands.add(f);
  return () => hands.delete(f);
}

export function onPalette(f) {
  subs.add(f);
  return () => subs.delete(f);
}
