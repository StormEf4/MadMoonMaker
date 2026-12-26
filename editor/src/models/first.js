// The pictures the first screen shows (the opening's moon and its ocarina, the top bar's moon), kept in this browser
// beside the copies of the games they're drawn from: drawing one waits for makerkit to have read its ROM, so the next
// visit shows these from its first moment, until they're drawn again (pictures.js). They're forgotten with their game's
// copy, and never shown after the opening's Skip.
import { idbDelete, idbGet, idbSet } from "../lib/idb.js";
import { isHere, onRom, oot, rom } from "../app/rom.js";

const GAMES = { mm: rom, oot };
const FIRST = { moon: "mm", "moon:night": "mm", "group:items/oot": "oot" };
const key = (game) => "first:" + game;
const pictures = {};  // {a game: {a name: its canvas}}
const again = new Set();  // The ones drawn again this visit: kept once each

// A picture of one's from the last visit, or null
export const firstPicture = (name) => (Object.hasOwn(FIRST, name) && isHere(GAMES[FIRST[name]]) &&
  (pictures[FIRST[name]] || {})[name]) || null;

// Before the first screen: what was kept from the last visit
export async function restoreFirst() {
  await Promise.all(Object.keys(GAMES).map(async (game) => {
    const kept = await idbGet(key(game)).catch(() => null);
    if (!kept) return;
    pictures[game] = {};
    await Promise.all(Object.entries(kept).map(async ([name, blob]) => {
      const image = await createImageBitmap(blob).catch(() => null);
      if (!image) return;
      const canvas = document.createElement("canvas");
      canvas.width = image.width;
      canvas.height = image.height;
      canvas.getContext("2d").drawImage(image, 0, 0);
      pictures[game][name] = canvas;
    }));
  }));
}

// One just drawn from its ROM
let saving = Promise.resolve();
export function keepFirst(name, canvas) {
  if (!Object.hasOwn(FIRST, name) || again.has(name)) return;
  again.add(name);
  const game = FIRST[name];
  canvas.toBlob((blob) => {
    if (!blob) return;
    saving = saving.then(async () => {
      if (GAMES[game].kept) await idbSet(key(game), { ...await idbGet(key(game)), [name]: blob });
    }).catch(() => {});
  });
}

onRom(() => {
  for (const [game, of] of Object.entries(GAMES)) {
    if (of.kept || of.state !== "none" || !(pictures[game] || [...again].some((n) => FIRST[n] === game))) continue;
    delete pictures[game];
    for (const n of [...again]) if (FIRST[n] === game) again.delete(n);
    saving = saving.then(() => idbDelete(key(game))).catch(() => {});
  }
});
