// The parts' pictures (EASY.md, "Shared pieces"). Every part, tool and look a maker picks in simple mode has a
// picture drawn for it: the editor's own, made here as SVG (nothing of the game's, and nothing of any other game's or
// maker's). Each lane registers its own art from its own folder:
//
//   registerArt("chest", `<svg viewBox="0 0 48 48">...</svg>`);   // a whole SVG on a 48 by 48 grid
//   html`<${Art} name="chest" size=${40} title="A chest" />`       // a name with no art yet: a lettered tile
//
// Art is drawn in fixed colours that read on both themes' panels (light and dark), or in currentColor where it should
// follow the text's colour. Keep each picture simple: a few bold shapes and an outline, legible at 24 px.
import { html, useState } from "../lib/html.js";

// Pictures made some other way than an SVG (a model's, drawn from the maker's own ROM: src/models/pictures.js) come from
// a source, asked by the start of their names: registerArtSource("model:", {View, image(name, onLoad), fallback(name)}):
// the component that draws it, its picture for the plan's canvas once it's there (null, and onLoad called when it is),
// and the name of the SVG shown meanwhile. A source with has(name) answers only for the names it says it has. A name
// after a slash is the very thing the drawing stands for ("gi:mask/GI_MASK_KEATON"): the drawing's is the part before.
const art = new Map();
const sources = [];

export function registerArt(name, svg) {
  if (typeof name !== "string" || !name) throw new Error("registerArt: a name");
  if (typeof svg !== "string" || !/^\s*<svg[\s>]/.test(svg)) throw new Error(`registerArt(${name}): an <svg> string`);
  art.set(name, svg.trim());
}

export function registerArtSource(prefix, source) {
  sources.push({ prefix, ...source });
}

export const artSource = (name) => (typeof name === "string" && sources.find((s) => name.startsWith(s.prefix) &&
  (!s.has || s.has(name)))) || null;
const svgOf = (name) => art.get(name) || (typeof name === "string" && art.get(name.split("/")[0])) || null;
export const hasArt = (name) => !!svgOf(name) || !!artSource(name);
export const artSvg = svgOf;  // (the SVG itself: the room plan draws it on its canvas)
export const artNames = () => [...art.keys()].sort();

export function Art(props) {
  const source = artSource(props.name);
  return source ? html`<${source.View} ...${props} />` : html`<${SvgArt} ...${props} />`;
}

// A picture inside an SVG drawing (the map's): an <image> of the drawing, then of the picture itself once it's there
export function ArtImage({ name, ...props }) {
  const [, again] = useState(0);
  const source = artSource(name);
  const canvas = source && source.image(name, () => again((n) => n + 1));
  if (canvas && !urls.has(canvas)) urls.set(canvas, canvas.toDataURL());
  const svg = svgOf(source && !canvas ? source.fallback(name) : name) || "";
  return html`<image href=${canvas ? urls.get(canvas) : "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg)}
    data-art=${name} ...${props} />`;
}
const urls = new WeakMap();  // {a picture's canvas: its address}

// A registered SVG alone, whatever source its name has
export function SvgArt({ name, size = 40, title, class: cls = "", svg: own = null }) {
  const svg = own || svgOf(name);
  const style = { width: `${size}px`, height: `${size}px` };
  const label = title ? { role: "img", "aria-label": title, title } : { "aria-hidden": "true" };
  if (!svg) {
    return html`<span class=${"art art-missing " + cls} style=${{ ...style, fontSize: `${Math.round(size * 0.45)}px` }}
      data-art=${name} ...${label}>${String(name || "?").slice(0, 1).toUpperCase()}</span>`;
  }
  return html`<span class=${"art " + cls} style=${style} data-art=${name} ...${label}
    dangerouslySetInnerHTML=${{ __html: svg }}></span>`;
}
