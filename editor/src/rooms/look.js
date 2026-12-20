// A look chosen from swatches (README.md, "Rooms"): the kit's textures (kit.call("preview.textures"), each tinted as
// the game draws it: its colour brightened by 1 / its mean, times the texel) or a plain colour, and the colour it
// comes out. A look is a colour [r, g, b], a texture's name, or {texture, color, size} (makerkit/rooms.py).
import { html, useEffect, useState } from "../lib/html.js";
import { kit } from "../kit.js";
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

const urls = new Map();

// A swatch as an image: the texture tinted by a colour, as a face of that look comes out
export function swatchUrl(tex, colour) {
  const key = tex.name + "|" + colour.join(",");
  if (urls.has(key)) return urls.get(key);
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
  const url = c.toDataURL();
  if (urls.size > 400) urls.clear();
  urls.set(key, url);
  return url;
}

export const isColour = (v) => Array.isArray(v) && v.length === 3 && v.every((n) => typeof n === "number");
export const hex = (c) => "#" + c.map((n) => Math.max(0, Math.min(255, n | 0)).toString(16).padStart(2, "0")).join("");
export const fromHex = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));

// A look's texture (or null) and colour, a default's where it says nothing
export function lookParts(v, fallback) {
  if (isColour(v)) return { texture: null, colour: v, set: true };
  if (typeof v === "string") return { texture: v, colour: fallback, set: true };
  if (v && typeof v === "object" && !Array.isArray(v)) {
    return { texture: typeof v.texture === "string" ? v.texture : null,
             colour: isColour(v.color) ? v.color : fallback, size: v.size, set: true };
  }
  return { texture: null, colour: fallback, set: false };
}

export function lookWords(v, fallback) {
  const p = lookParts(v, fallback);
  if (!p.set) return "the room's";
  return (p.texture ? TEXTURE_WORDS[p.texture] || p.texture : "plain colour");
}

// The picker: a row of swatches (the default, plain, each texture) and its colour. onChange(look) (undefined: the
// default's, the key taken away)
export function LookPicker({ value, onChange, fallback, ptr, label, inherit = null, colourOnly = false }) {
  const textures = useTextures();
  const p = lookParts(value, fallback);
  const write = (texture, colour, size = p.size) => {
    if (!texture) onChange(colour.slice());
    else {
      const o = { texture, color: colour.slice() };
      if (typeof size === "number") o.size = size;
      onChange(o);
    }
  };
  const pick = (name) => (name === "inherit" ? onChange(undefined) : write(name === "plain" ? null : name, p.colour));
  const on = (name) => (name === "inherit" ? !p.set : p.set && (name === "plain" ? !p.texture : p.texture === name));
  const swatch = (name, title, style, body = null) => html`<button type="button" key=${name}
    class=${"rv-sw" + (on(name) ? " on" : "")} title=${title} aria-label=${title} aria-pressed=${on(name)}
    data-texture=${name} onClick=${() => pick(name)} style=${style}>${body}</button>`;
  return html`<div class="rv-look" data-ptr=${ptr}>
    <div class="rv-look-head"><span class="rv-look-label">${label}</span>
      <span class="rv-look-what">${p.set ? (p.texture ? TEXTURE_WORDS[p.texture] || p.texture : "plain colour") :
        inherit || "the default"}</span>
      <label class="rv-colour" title="Its colour: what it comes out on average">
        <input type="color" value=${hex(p.colour)} aria-label=${label + " colour"}
          onInput=${(e) => write(p.texture, fromHex(e.currentTarget.value))} /></label></div>
    <div class="rv-swatches" role="group" aria-label=${label}>
      ${inherit !== null ? swatch("inherit", "Like " + inherit, "", html`<span>=</span>`) : null}
      ${swatch("plain", "A plain colour", `background:${hex(p.colour)}`)}
      ${colourOnly ? null : (textures || []).map((t) => swatch(t.name, TEXTURE_WORDS[t.name] || t.name,
        `background-image:url(${swatchUrl(t, p.colour)})`))}
      ${!colourOnly && !textures ? html`<span class="rv-quiet">loading the textures...</span>` : null}
    </div>
  </div>`;
}
