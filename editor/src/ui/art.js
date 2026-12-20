// The parts' pictures (EASY.md, "Shared pieces"). Every part, tool and look a maker picks in simple mode has a
// picture drawn for it: the editor's own, made here as SVG (nothing of the game's, and nothing of any other game's or
// maker's). Each lane registers its own art from its own folder:
//
//   registerArt("chest", `<svg viewBox="0 0 48 48">...</svg>`);   // a whole SVG on a 48 by 48 grid
//   html`<${Art} name="chest" size=${40} title="A chest" />`       // a name with no art yet: a lettered tile
//
// Art is drawn in fixed colours that read on both themes' panels (light and dark), or in currentColor where it should
// follow the text's colour. Keep each picture simple: a few bold shapes and an outline, legible at 24 px.
import { html } from "../lib/html.js";

const art = new Map();

export function registerArt(name, svg) {
  if (typeof name !== "string" || !name) throw new Error("registerArt: a name");
  if (typeof svg !== "string" || !/^\s*<svg[\s>]/.test(svg)) throw new Error(`registerArt(${name}): an <svg> string`);
  art.set(name, svg.trim());
}

export const hasArt = (name) => art.has(name);
export const artSvg = (name) => art.get(name) || null;  // (the SVG itself: the room plan draws it on its canvas)
export const artNames = () => [...art.keys()].sort();

export function Art({ name, size = 40, title, class: cls = "" }) {
  const svg = art.get(name);
  const style = { width: `${size}px`, height: `${size}px` };
  const label = title ? { role: "img", "aria-label": title, title } : { "aria-hidden": "true" };
  if (!svg) {
    return html`<span class=${"art art-missing " + cls} style=${{ ...style, fontSize: `${Math.round(size * 0.45)}px` }}
      data-art=${name} ...${label}>${String(name || "?").slice(0, 1).toUpperCase()}</span>`;
  }
  return html`<span class=${"art " + cls} style=${style} data-art=${name} ...${label}
    dangerouslySetInnerHTML=${{ __html: svg }}></span>`;
}
