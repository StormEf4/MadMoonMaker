// A look chosen from swatches (README.md, "Rooms"): the kit's textures (kit.call("preview.textures"), each tinted as
// the game draws it: its colour brightened by 1 / its mean, times the texel) or a plain colour, and the colour it
// comes out. A look is a colour [r, g, b], a texture's name, or {texture, color, size} (makerkit/rooms.py). The games' own
// floors, walls and ceilings (makerkit/game_textures.py) are chosen by game and place below them, each in its own colours
// (its colour is a tint over them, white for none), its picture read from the maker's own ROM of that game.
import { html, useEffect, useState } from "../lib/html.js";
import { kit } from "../kit.js";
import { ootLists } from "../manifest.js";
import { oot, rom, useOot, useRom } from "../app/rom.js";
import { TEXTURE_WORDS } from "./model.js";

let loading = null;
let loaded = null;

export function loadTextures() {
  if (!loading) {
    loading = kit.ready.then(() => kit.call("preview.textures")).then((r) => {
      loaded = r.textures || [];
      return loaded;
    }, (e) => {
      loading = null;
      throw e;
    });
  }
  return loading;
}

export function useTextures() {
  const [list, setList] = useState(loaded);
  useEffect(() => {
    if (!loaded) loadTextures().then(setList, () => setList([]));
  }, []);
  return list;
}

// The games' own: each one's picture as makerkit has it (its stand-in without the maker's ROM of that game), asked for
// once it's shown, and again once the ROM is here
export const WHITE = [255, 255, 255];
export const isGames = (name) => typeof name === "string" && /^(mm|oot):/.test(name);
const gameOf = (id) => id.slice(0, id.indexOf(":"));
const here = (game) => (game === "mm" ? rom : oot).state === "ok";  // Whether the maker's own ROM of a game is
const pictures = new Map();  // {its id: {tex, asked (with the ROM or without), then: [what waits for it]}}

export const entryOf = (id) => ootLists.textures.list.find((t) => t.id === id) || null;

export function gamesPicture(id, then) {
  let it = pictures.get(id);
  if (!it) pictures.set(id, it = { tex: null, asked: null, then: new Set() });
  const now = here(gameOf(id)) ? "rom" : "none";
  if (it.asked !== now) {
    const asked = it.asked = now;
    kit.ready.then(() => kit.call("preview.games", id)).then((t) => {
      if (it.asked !== asked) return;
      const [across, down] = (t.wrap || []).map((w) => w === "mirror");
      it.tex = { ...t, name: id + "|" + asked, mean: 1, across, down };
      const waiting = [...it.then];
      it.then.clear();
      for (const f of waiting) f();
    }, () => { if (it.asked === asked) it.asked = null; });
  }
  if (then && (!it.tex || !it.tex.name.endsWith("|" + it.asked))) it.then.add(then);
  return it.tex;
}

function GamesSwatch({ entry, colour, on, onPick }) {
  const [, draw] = useState(0);
  useEffect(() => {
    let shown = true;
    gamesPicture(entry.id, () => shown && draw((n) => n + 1));
    return () => { shown = false; };
  }, [entry.id, here(gameOf(entry.id))]);
  const tex = gamesPicture(entry.id);
  return html`<button type="button" class=${"rv-sw" + (on ? " on" : "")} title=${entry.name} aria-label=${entry.name}
    aria-pressed=${on} data-texture=${entry.id} onClick=${onPick} style=${tex ?
      `background-image:url(${swatchUrl(tex, colour)})` : `background:${hex(entry.mean)}`}></button>`;
}

// A game's own, a place at a time: what's for this part of a room first. In Ocarina's frame, its ROM asked for
function Games({ game, texture, colour, part, onPick }) {
  useRom();
  useOot();
  const { id, name, groups } = game;
  const list = ootLists.textures.list.filter((t) => gameOf(t.id) === id);
  const chosen = isGames(texture) && gameOf(texture) === id ? entryOf(texture) : null;
  const [open, setOpen] = useState(!!chosen);
  const [group, setGroup] = useState(chosen ? chosen.group : groups[0][0]);
  const [every, setEvery] = useState(false);
  const mine = list.filter((t) => t.group === group);
  const fit = mine.filter((t) => t.use === part || (chosen && t.id === chosen.id));
  const shown = every || !fit.length ? [...fit, ...mine.filter((t) => !fit.includes(t))] : fit;
  return html`<div class="rv-oot" data-game=${id}>
    <button type="button" class="rv-oot-open" aria-expanded=${open} onClick=${() => setOpen(!open)}>
      From ${name}</button>
    ${open ? html`<select aria-label="which place's" value=${group} onChange=${(e) => setGroup(e.currentTarget.value)}>
        ${groups.map(([k, w]) => html`<option key=${k} value=${k} selected=${k === group}>${w}</option>`)}</select>
      <div class="rv-swatches" role="group" aria-label=${name + "'s"}>
        ${shown.map((t) => html`<${GamesSwatch}
          key=${t.id} entry=${t} colour=${texture === t.id ? colour : WHITE} on=${texture === t.id}
          onPick=${() => onPick(t.id)} />`)}</div>
      ${fit.length && fit.length < mine.length ? html`<label class="rv-quiet rv-every"><input type="checkbox"
        checked=${every} onChange=${(e) => setEvery(e.currentTarget.checked)} /> its other surfaces too</label>` : null}
      ${here(id) ? null : html`<p class="rv-quiet">Choose your copy of ${name} to see them: until then these are their
        colours.</p>`}` : null}
  </div>`;
}

const swatches = new Map();  // {a texture and a colour: {canvas, url}}

// A swatch: the texture tinted by a colour, as a face of that look comes out
export function swatchCanvas(tex, colour) {
  return swatchOf(tex, colour).canvas;
}

export function swatchUrl(tex, colour) {
  const it = swatchOf(tex, colour);
  if (!it.url) it.url = it.canvas.toDataURL();
  return it.url;
}

function swatchOf(tex, colour) {
  const key = tex.name + "|" + colour.join(",");
  if (swatches.has(key)) return swatches.get(key);
  const c = document.createElement("canvas");
  c.width = tex.width;
  c.height = tex.height;
  const ctx = c.getContext("2d");
  const img = ctx.createImageData(tex.width, tex.height);
  const src = tex.rgba, lift = 1 / (tex.mean || 1);
  for (let i = 0; i < tex.width * tex.height; i++) {
    for (let k = 0; k < 3; k++) img.data[4 * i + k] = Math.min(255, (src[4 * i + k] / 255) * colour[k] * lift);
    img.data[4 * i + 3] = 255;
  }
  ctx.putImageData(img, 0, 0);
  if (swatches.size > 900) swatches.clear();
  const it = { canvas: c, url: null };
  swatches.set(key, it);
  return it;
}

export const isColour = (v) => Array.isArray(v) && v.length === 3 && v.every((n) => typeof n === "number");
export const hex = (c) => "#" + c.map((n) => Math.max(0, Math.min(255, n | 0)).toString(16).padStart(2, "0")).join("");
export const fromHex = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));

// A look's texture (or null) and colour, a default's where it says nothing
export function lookParts(v, fallback) {
  if (isColour(v)) return { texture: null, colour: v, set: true };
  if (typeof v === "string") return { texture: v, colour: isGames(v) ? WHITE : fallback, set: true };
  if (v && typeof v === "object" && !Array.isArray(v)) {
    return { texture: typeof v.texture === "string" ? v.texture : null,
             colour: isColour(v.color) ? v.color : isGames(v.texture) ? WHITE : fallback, size: v.size, set: true };
  }
  return { texture: null, colour: fallback, set: false };
}

const textureWords = (t) => (isGames(t) ? (entryOf(t) || { name: t }).name : TEXTURE_WORDS[t] || t);

export function lookWords(v, fallback) {
  const p = lookParts(v, fallback);
  if (!p.set) return "the room's";
  return p.texture ? textureWords(p.texture) : "plain colour";
}

// The picker: a row of swatches (the default, plain, each texture) and its colour. onChange(look) (undefined: the
// default's, the key taken away)
export function LookPicker({ value, onChange, fallback, ptr, label, inherit = null, colourOnly = false, part = "wall" }) {
  const textures = useTextures();
  const p = lookParts(value, fallback);
  const write = (texture, colour, size = p.size) => {
    if (!texture) onChange(colour.slice());
    else if (isGames(texture) && String(colour) === String(WHITE) && typeof size !== "number") onChange(texture);
    else {
      const o = { texture, color: colour.slice() };
      if (typeof size === "number") o.size = size;
      onChange(o);
    }
  };
  // (one of the games' comes in its own colours and size; from one of theirs to the maker's own, the room's colour again)
  const pick = (name) => (name === "inherit" ? onChange(undefined) : isGames(name) ? onChange(name) :
    write(name === "plain" ? null : name, isGames(p.texture) ? fallback : p.colour, isGames(p.texture) ? null : p.size));
  const on = (name) => (name === "inherit" ? !p.set : p.set && (name === "plain" ? !p.texture : p.texture === name));
  const swatch = (name, title, style, body = null) => html`<button type="button" key=${name}
    class=${"rv-sw" + (on(name) ? " on" : "")} title=${title} aria-label=${title} aria-pressed=${on(name)}
    data-texture=${name} onClick=${() => pick(name)} style=${style}>${body}</button>`;
  return html`<div class="rv-look" data-ptr=${ptr}>
    <div class="rv-look-head"><span class="rv-look-label">${label}</span>
      <span class="rv-look-what">${p.set ? (p.texture ? textureWords(p.texture) : "plain colour") :
        inherit || "the default"}</span>
      <label class="rv-colour" title="Its colour: what it comes out on average">
        <input type="color" value=${hex(p.colour)} aria-label=${label + " colour"}
          onInput=${(e) => write(p.texture, fromHex(e.currentTarget.value))} /></label></div>
    <div class="rv-swatches" role="group" aria-label=${label}>
      ${inherit !== null ? swatch("inherit", "Like " + inherit, "", html`<span>=</span>`) : null}
      ${swatch("plain", "A plain colour", `background:${hex(isGames(p.texture) ? fallback : p.colour)}`)}
      ${colourOnly ? null : (textures || []).map((t) => swatch(t.name, TEXTURE_WORDS[t.name] || t.name,
        `background-image:url(${swatchUrl(t, isGames(p.texture) ? fallback : p.colour)})`))}
      ${!colourOnly && !textures ? html`<span class="rv-quiet">loading the textures...</span>` : null}
    </div>
    ${colourOnly ? null : (ootLists.textures.games || []).map((game) => html`<${Games} key=${game.id} game=${game}
      texture=${p.texture} colour=${p.colour} part=${part} onPick=${pick} />`)}
  </div>`;
}
