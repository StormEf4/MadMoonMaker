// Ocarina of Time's item icons (makerkit/oot_icons.py): an item's icon "oot:boomerang". The list of them comes with the
// page (manifest.js, ootLists.icons); a picture is read from the maker's own ROM of it (kit.call("oot_icons.picture")),
// and until that's chosen an item with one shows what it does instead. OotIcons: the chooser under an item's picture.
import { html, useEffect, useState } from "../lib/html.js";
import { kit } from "../kit.js";
import { ootLists } from "../manifest.js";
import { oot, onRom, useOot } from "../app/rom.js";
import { Art } from "../ui/art.js";
import { sfx } from "../ui/sfx.js";

export const isOotIcon = (icon) => typeof icon === "string" && icon.startsWith("oot:");
export const ootIconName = (icon) => ((ootLists.icons || []).find((i) => i.id === icon) || { name: "An item" }).name;
const urls = new Map();  // {its id: its picture's address; null while it's asked for}
const waiting = new Set();

export const onOotIcons = (fn) => {
  waiting.add(fn);
  return () => waiting.delete(fn);
};
const tell = () => { for (const fn of [...waiting]) fn(); };
onRom(() => {
  if (oot.state !== "ok" && urls.size) urls.clear();
  tell();
});

// One's picture, or null: not here yet (onOotIcons says when it is), or no ROM of Ocarina's
export function ootIconUrl(icon) {
  if (oot.state !== "ok" || typeof document === "undefined") return null;
  if (!urls.has(icon)) {
    urls.set(icon, null);
    kit.ready.then(() => kit.call("oot_icons.picture", icon)).then((p) => {
      const c = document.createElement("canvas");
      c.width = p.width;
      c.height = p.height;
      const g = c.getContext("2d");
      const img = g.createImageData(p.width, p.height);
      img.data.set(p.rgba);
      g.putImageData(img, 0, 0);
      urls.set(icon, c.toDataURL());
      tell();
    }, () => urls.delete(icon));
  }
  return urls.get(icon);
}

// Drawn again as pictures come in
export function useOotIcons() {
  const [, draw] = useState(0);
  useEffect(() => onOotIcons(() => draw((n) => n + 1)), []);
}

export function OotIcons({ value, onPick }) {
  useOot();
  useOotIcons();
  const [open, setOpen] = useState(isOotIcon(value));
  return html`<div class="ch-oot">
    <button type="button" class="ch-oot-open" data-oot-icons aria-expanded=${open} onClick=${() => {
      setOpen(!open);
      sfx("open");
    }}>From Ocarina of Time</button>
    ${open ? html`<div class="ch-oot-icons" role="radiogroup" aria-label="Ocarina of Time's">
        ${(ootLists.icons || []).map((i) => {
          const src = ootIconUrl(i.id);
          return html`<button type="button" key=${i.id} role="radio" aria-checked=${i.id === value} title=${i.name}
            aria-label=${i.name} data-icon=${i.id} class=${"ch-oot-icon" + (i.id === value ? " on" : "")}
            onClick=${() => {
              sfx("pick");
              onPick(i.id);
            }}>${src ? html`<img src=${src} alt="" />` : html`<${Art} name="gi:box" size=${28} />`}</button>`;
        })}</div>
      ${oot.state === "ok" ? null : html`<p class="ch-help">Choose your copy of Ocarina of Time to see them.</p>`}` : null}
  </div>`;
}
