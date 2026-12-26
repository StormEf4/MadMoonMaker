// An item's picture in simple mode: one of the project's by its own icon (painted, drawn from its pixels), else by
// what it does (use:<kind>); one of the game's by our own picture of its kind (gi:<kind>, art.js). ItemChooser: a
// pop-up of every item a person can give or sell, each by its picture: the project's own first, then the game's by
// group (and Rupees, where a gift of Rupees is offered).
import { html, useEffect, useRef } from "../lib/html.js";
import { useProject } from "../store.js";
import { Art, hasArt, registerArt } from "../ui/art.js";
import { sfx } from "../ui/sfx.js";
import { decodeIcon } from "./icon.js";
import { giArt } from "./art.js";
import { isOotIcon, ootIconUrl, useOotIcons } from "./oot.js";
import { gameItems, giWords } from "../people/words.js";

const arr = (v) => (Array.isArray(v) ? v : []);
const urls = new WeakMap();

// A painted icon as a picture's address (null for none, or one of the game's icons by name)
export function iconUrl(icon) {
  if (!icon || typeof icon !== "object" || typeof document === "undefined") return null;
  if (urls.has(icon)) return urls.get(icon);
  let url = null;
  const pic = decodeIcon(icon);
  if (!pic.problem && pic.form !== "none") {
    const c = document.createElement("canvas");
    c.width = c.height = 32;
    const g = c.getContext("2d");
    const img = g.createImageData(32, 32);
    img.data.set(pic.pixels);
    g.putImageData(img, 0, 0);
    url = c.toDataURL();
  }
  urls.set(icon, url);
  return url;
}

export const projectItem = (project, ref) => arr(project && project.items).find((x) => x && typeof ref === "string" &&
  (x.id === ref || x.name === ref)) || null;
export const itemRef = (it) => (it ? it.id || it.name : undefined);

// An item's name for a tile: the project's own by its name, the game's by its words
export function itemLabel(project, ref) {
  const it = projectItem(project, ref);
  if (it) return it.name || it.id;
  return typeof ref === "string" ? giWords(ref) : "An item";
}

// Its picture: {src} (a painted icon, or Ocarina's once it's read) or {art}
export function itemPicture(project, ref) {
  const it = projectItem(project, ref);
  if (it) {
    const src = isOotIcon(it.icon) ? ootIconUrl(it.icon) : iconUrl(it.icon);
    return src ? { src } : { art: "use:" + (it.use || "none") };
  }
  return { art: giArt(ref) };
}

// The same as a name of ui/art.js's, for the palette's tile, the plan and the 3D view (an icon's by what's painted, so
// one painted again is a new picture)
export function itemArt(project, ref) {
  const pic = itemPicture(project, ref);
  if (!pic.src) return pic.art;
  let h = 5381;
  for (let i = 0; i < pic.src.length; i++) h = (h * 33 + pic.src.charCodeAt(i)) >>> 0;
  const name = "itempic:" + h.toString(36);
  if (!hasArt(name)) {
    registerArt(name, `<svg viewBox="0 0 48 48" xmlns="http://www.w3.org/2000/svg"><image href="${pic.src}"
      x="4" y="4" width="40" height="40" style="image-rendering:pixelated" /></svg>`);
  }
  return name;
}

export function ItemPic({ project, item, size = 40, title }) {
  useOotIcons();
  const p = itemPicture(project, item);
  const t = title || itemLabel(project, item);
  if (p.src) {
    return html`<span class="ch-itempic" style=${{ width: size + "px", height: size + "px" }} title=${t}>
      <img src=${p.src} alt=${t} /></span>`;
  }
  return html`<span class="ch-itempic" title=${t}><${Art} name=${p.art} size=${size} title=${t} /></span>`;
}

// The pop-up: onPick(ref) for an item, onRupees() for Rupees (when given), onClose() when it's let go
export function ItemChooser({ onPick, onRupees, onClose, title = "Choose an item", left = false }) {
  const project = useProject();
  const box = useRef(null);
  useEffect(() => {
    const away = (e) => box.current && !box.current.contains(e.target) && !e.target.closest("[data-opens-pop]") &&
      onClose();
    const esc = (e) => e.key === "Escape" && onClose();
    document.addEventListener("pointerdown", away);
    document.addEventListener("keydown", esc);
    return () => {
      document.removeEventListener("pointerdown", away);
      document.removeEventListener("keydown", esc);
    };
  }, []);
  const own = arr(project && project.items).filter((it) => it && itemRef(it));
  const groups = gameItems({ give: true });
  const tile = (ref, label, pic) => html`<button type="button" key=${ref} class="ch-tile" data-item=${ref}
    title=${label} onClick=${() => {
      sfx("pick");
      onPick(ref);
    }}>${pic}<span>${label}</span></button>`;
  return html`<div class=${"ch-pop" + (left ? " left" : "")} ref=${box} role="dialog" aria-label=${title}>
    <h4>${title}</h4>
    <div class="ch-pop-list" style=${{ maxHeight: "380px" }}>
      ${onRupees || own.length ? html`<div class="ch-tiles small">
        ${onRupees ? html`<button type="button" class="ch-tile" data-item="rupees" onClick=${() => {
          sfx("pick");
          onRupees();
        }}><${Art} name="gi:rupee-green" size=${36} /><span>Rupees</span></button>` : null}
        ${own.map((it) => tile(itemRef(it), it.name || it.id, html`<${ItemPic} project=${project} item=${itemRef(it)}
          size=${36} />`))}</div>` : null}
      ${groups.map((g) => html`<h4 key=${g.group}>${g.group}</h4><div class="ch-tiles small">${g.items.map((i) =>
        tile(i.id, i.label, html`<${Art} name=${giArt(i.id)} size=${36} />`))}</div>`)}
    </div>
  </div>`;
}
