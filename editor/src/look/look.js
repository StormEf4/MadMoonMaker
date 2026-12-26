// The editor dressed as the game it builds: as soon as the maker's own copy is here, every window, button, letter and
// icon is that game's own, drawn from the copy in the page (web/editor/README.md, "The game's look"). Until then, or with
// the look set to the editor's own, ui/theme.css's serves. Nothing drawn here is ever saved outside this browser: only the
// few files of the ROM the menus are in are kept beside the ROM itself, so the next visit starts dressed.
import { html, useLayoutEffect, useReducer } from "../lib/html.js";
import { idbDelete, idbGet, idbSet } from "../lib/idb.js";
import { registerArtSource, SvgArt, artSvg } from "../ui/art.js";
import { setGlyphs } from "../ui/index.js";
import { setGameSounds } from "../ui/sfx.js";
import { GAMES } from "./numbers.js";
import { filesOf } from "./rom.js";
import { soundsOf } from "./sound.js";
import { canvas, each, pictures as picturesOf, tint, trim } from "./pix.js";
import { dress } from "./dress.js";
import { GLYPHS, ICONS } from "./icons.js";
import { ground } from "./ground.js";

const KEY = "maker-look";  // localStorage: "mm", "oot" or "own"; none: Majora's Mask's
const SIDE = { mm: 0, oot: 1 };
// The ones to choose from: [its name here, its label, what it is]
export const LOOKS = [["mm", "Majora", "As Majora's Mask's own menus, from your copy"],
  ["oot", "Ocarina", "As Ocarina of Time's own menus, from your copy"], ["own", "Plain", "MadMoonMaker's own look"]];
const listeners = new Set();
const kept = {};  // {a game: its menus' files}
const heard = {};  // {a game: its menus' sounds}
const dressed = {};  // {a game: dress()'s}
// on: the game worn, or null; `have` the ones there's a copy of
export const look = { on: null, have: [], wanted: read() };

function read() {
  try {
    return localStorage.getItem(KEY) || "mm";
  } catch (e) {
    return "mm";
  }
}

export function onLook(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

export function useLook() {
  const [, again] = useReducer((n) => n + 1, 0);
  useLayoutEffect(() => onLook(again), []);
  return look;
}

// The shade of the theme (light or dark; auto is the system's), for game.css
const dark = matchMedia("(prefers-color-scheme: dark)");
function shade() {
  const t = document.documentElement.dataset.theme;
  document.documentElement.dataset.shade = t === "dark" || (t !== "light" && dark.matches) ? "dark" : "light";
}
new MutationObserver(shade).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
dark.addEventListener("change", shade);
shade();

let turn = 0;
async function wear() {
  const mine = ++turn;
  look.have = Object.keys(kept);
  const game = look.wanted === "own" ? null : kept[look.wanted] ? look.wanted : look.have[0] || null;
  if (game && !dressed[game]) {
    try {
      const got = await dress(kept[game], game);
      for (const { weight, file } of got.faces) {
        const face = new FontFace("Game letters " + game, file, { weight });
        await face.load();
        document.fonts.add(face);
      }
      dressed[game] = got;
    } catch (e) {
      console.warn("the game's look: " + e.message);  // (the editor's own serves)
      delete kept[game];
      if (mine === turn) await wear();
      return;
    }
  }
  if (mine !== turn) return;
  const root = document.documentElement;
  let style = document.getElementById("look-pictures");
  if (!style) {
    style = document.createElement("style");
    style.id = "look-pictures";
    document.head.append(style);
  }
  style.textContent = game ? `:root { ${Object.entries(dressed[game].vars).map(([k, v]) => `${k}: ${v};`).join(" ")} ` +
    `--g-letters: "Game letters ${game}"; }` : "";
  if (game) root.dataset.look = game;
  else delete root.dataset.look;
  look.on = game;
  setGameSounds((game && heard[game]) || null);
  setGlyphs(game ? Object.fromEntries(Object.keys(GLYPHS).map((n) => [n, glyph(n)])) : {}, game && "Game letters " + game);
  for (const fn of [...listeners]) fn();
}

export function setLook(wanted) {
  look.wanted = wanted;
  try {
    localStorage.setItem(KEY, wanted);
  } catch (e) {
    // (for this visit)
  }
  return wear();
}

const rowsOf = (game) => JSON.stringify([1, GAMES[game].table, GAMES[game].sounds, GAMES[game].font.row,
  [...new Set(Object.values(GAMES[game].pictures).map((p) => p[0]))]]);

// A copy just chosen or read again (app/rom.js): `bytes` the ROM as its file has it
export async function wearFrom(game, bytes) {
  if (kept[game]) return;
  try {
    kept[game] = filesOf(bytes, GAMES[game]);
    try {
      heard[game] = soundsOf(bytes, GAMES[game]);
    } catch (e) {
      console.warn("the game's sounds: " + e.message);  // (the editor's own serve)
    }
    await idbSet("look:" + game, { rows: rowsOf(game), files: kept[game], sounds: heard[game] }).catch(() => {});
  } catch (e) {
    console.warn("the game's look: " + e.message);
    delete kept[game];
  }
  if (game === "oot") pictures.clear();  // (some of Majora's Mask's are better with this one's too)
  await wear();
}

// Copies forgotten: their looks go with them ({forget: false}: for this visit, what's kept of them left as it is)
export async function takeOff(games, { forget = true } = {}) {
  for (const game of games) {
    delete kept[game];
    delete heard[game];
    delete others[game];
  }
  pictures.clear();
  await wear();
  for (const game of games) {  // (once they aren't worn: until then the page is still drawn in one)
    if (look.on !== game) delete dressed[game];
    if (forget) await idbDelete("look:" + game).catch(() => {});
  }
}

// Before the first screen: what was kept from the last visit
export async function restoreLook() {
  for (const game of Object.keys(GAMES)) {
    const was = await idbGet("look:" + game).catch(() => null);
    if (was && was.rows === rowsOf(game)) {
      kept[game] = was.files;
      heard[game] = was.sounds;
    }
  }
  await wear();
}

// ------------------------------------------------------------------------------------------------------- its pictures
const pictures = new Map();  // {a game and a name: {canvas, url, ink}}

const inkless = (c) => each(c, ([, , , a]) => [255, 255, 255, a]);

// A picture of a game's by its name, coloured, turned and laid over as its row of icons.js says
function piece(game, spec) {
  const [name, { tint: colour, low, turn: by, over, slab, row, col, oot, mm } = {}] = Array.isArray(spec) ? spec : [spec];
  if (slab) return ground(dressed[game].at, "slab");
  if (row || col) return beside((row || col).map((one) => piece(game, one)).filter(Boolean), !!row);
  const other = oot && (game === "oot" || kept.oot);
  let c = other ? picturesIn("oot")(oot) : mm && game === "oot" ? kept.mm && picturesIn("mm")(name) :
    dressed[game].at(name);
  if (!c) return null;
  if (colour && !other) c = colour === "ink" ? inkless(c) : tint(c, colour, low);
  if (over) {
    const o = dressed[game].at(over[game] || over), out = canvas(c.width, c.height), g = out.getContext("2d");
    g.drawImage(c, 0, 0);
    if (o) g.drawImage(o, (c.width - o.width) / 2, (c.height - o.height) / 2);
    c = out;
  }
  c = trim(c);
  if (!by) return c;
  const n = Math.ceil(Math.hypot(c.width, c.height)), k = 3, out = canvas(n * k, n * k), g = out.getContext("2d");
  g.translate(n * k / 2, n * k / 2);
  g.rotate(by * Math.PI / 180);
  g.drawImage(c, -c.width * k / 2, -c.height * k / 2, c.width * k, c.height * k);
  return trim(out);
}
// The other game's pictures, while it isn't the one worn
const others = {};
const picturesIn = (game) => (dressed[game] ? dressed[game].at : others[game] || (others[game] = picturesOf(kept[game],
  GAMES[game])));

// Several side by side (or one under another), all as high (or as wide)
function beside(all, across) {
  const S = 48, sizes = all.map((c) => (across ? [c.width * S / c.height, S] : [S, c.height * S / c.width]));
  const sum = (k) => sizes.reduce((n, s) => n + s[k], 0);
  const out = across ? canvas(Math.ceil(sum(0)), S) : canvas(S, Math.ceil(sum(1))), g = out.getContext("2d");
  let at = 0;
  all.forEach((c, i) => {
    g.drawImage(c, across ? at : 0, across ? 0 : at, ...sizes[i]);
    at += sizes[i][across ? 0 : 1];
  });
  return out;
}

function make(game, spec) {
  const c = piece(game, spec), { tint: colour, part = 1 } = (Array.isArray(spec) && spec[1]) || {};
  if (!c) return null;
  // In the middle of a square, so every one's the size it's asked for, and big enough to be drawn small smoothly
  const n = Math.max(c.width, c.height), k = Math.max(1, Math.round(96 / n)), S = Math.round(n * k / part);
  const out = canvas(S, S), g = out.getContext("2d");
  g.imageSmoothingQuality = "high";
  g.drawImage(c, (S - c.width * k) / 2, (S - c.height * k) / 2, c.width * k, c.height * k);
  return { canvas: out, ink: colour === "ink" };
}

function pictureOf(name, table = ICONS) {
  const game = look.on;
  const spec = game && table[name] && table[name][SIDE[game]];
  if (!spec) return null;
  const key = `${game} ${table === ICONS ? "" : "-"}${name}`;
  if (!pictures.has(key)) {
    const p = make(game, spec);
    pictures.set(key, p && { ...p, url: p.canvas.toDataURL() });
  }
  return pictures.get(key);
}
const glyph = (name) => pictureOf(name, GLYPHS);

const shown = ({ url, ink }) => (ink ? { background: "currentColor", WebkitMask: `url(${url}) center / contain no-repeat`,
  mask: `url(${url}) center / contain no-repeat` } : { background: `url(${url}) center / contain no-repeat` });

function LookArt(props) {
  useLook();
  const { name, size = 40, title, class: cls = "" } = props;
  const p = pictureOf(name);
  if (p) {
    return html`<span class=${"art art-game " + cls} style=${{ width: `${size}px`, height: `${size}px`, ...shown(p) }}
      data-art=${name} ...${title ? { role: "img", "aria-label": title, title } : { "aria-hidden": "true" }}></span>`;
  }
  const again = look.on && name.startsWith("ground:") && ground(dressed[look.on].at, artSvg(name));
  return again ? html`<${SvgArt} ...${props} svg=${again} />` : html`<${SvgArt} ...${props} />`;
}

registerArtSource("", {
  has: (name) => (Object.hasOwn(ICONS, name) && (look.on || !name.startsWith("stand:"))) || name.startsWith("ground:"),
  View: LookArt,
  image: (name) => (pictureOf(name) || {}).canvas || null,
  fallback: (name) => name,
});
