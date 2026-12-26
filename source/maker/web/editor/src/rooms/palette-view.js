// Simple mode's palette (EASY.md, "The palette"): the categories as pictures down a rail, the chosen one's parts as
// tiles (a picture, a name, a tip on hover), the ones used lately first under each of its headings; and over them a
// search through every category's. The ground tools are the make lane's own and head the Ground category; every other
// tile is a part some lane registered (src/rooms/palette.js). A tile chosen is what the maker holds: a click on the same
// tile again puts it down. A category with a panel of its own shows that.
import { html, useEffect, useMemo, useReducer, useRef, useState } from "../lib/html.js";
import { Art, artSource } from "../ui/art.js";
import { onPalette, paletteCategories, paletteParts } from "./palette.js";
import { GROUND_TOOLS } from "./ground.js";

const RECENT = "maker.recent";
const prefs = { category: null, words: "" };
const shows = new Set();  // (each palette shown: showCategory opens a category in it)

// A category opened from outside the palette (the empty room's "Start with a chest" opens Things)
export function showCategory(id) {
  prefs.category = id;
  shows.forEach((f) => f(id));
}

function loadRecent() {
  try {
    const v = JSON.parse(localStorage.getItem(RECENT) || "[]");
    return Array.isArray(v) ? v.filter((x) => typeof x === "string").slice(0, 16) : [];
  } catch (e) {
    return [];
  }
}
let recent = loadRecent();

// A part or a tool used: it comes first in its category the next time it's opened
export function remember(id) {
  recent = [id, ...recent.filter((x) => x !== id)].slice(0, 16);
  try {
    localStorage.setItem(RECENT, JSON.stringify(recent));
  } catch (e) {
    // (kept for this visit)
  }
}

const shown = (part, project, room) => {
  try {
    return !part.shown || !!part.shown(project, room);
  } catch (e) {
    return false;
  }
};

// The tiles of a category: {id, type: "tool" | "part", label, art, tip, group (its heading's id)}
export function tilesOf(category, project, room, grid) {
  const out = [];
  if (category === "ground") {
    for (const t of GROUND_TOOLS) if (grid || t.id === "eraser") out.push({ ...t, type: "tool" });
  }
  for (const p of paletteParts(category)) {
    if (shown(p, project, room)) {
      out.push({ id: p.id, type: "part", label: p.label, art: p.art, tip: p.tip || "", group: p.group || "" });
    }
  }
  const own = paletteCategories().find((c) => c.id === category);
  if (own && own.more) for (const p of own.more(project)) out.push({ type: "part", tip: "", ...p });
  return out;
}

// A category's tiles under its headings (its "groups": [[id, heading], ...], the ones with nothing under them left out)
function headed(tiles, groups) {
  const all = [...(groups || [["", ""]])], ids = new Set(all.map(([id]) => id));
  const under = (t) => (ids.has(t.group || "") ? t.group || "" : all[0][0]);
  return all.map(([id, head]) => ({ id, head, tiles: tiles.filter((t) => under(t) === id) })).filter((g) => g.tiles.length);
}

// What the words typed find: under each category the parts whose name has them all (each word the start of one of its
// name's), and then the parts whose line has
const plain = (s) => " " + String(s).toLowerCase().replace(/['’]/g, "").replace(/[^a-z0-9]+/g, " ");
export function findTiles(words, cats, tiles) {
  const wanted = plain(words).trim().split(" ").filter(Boolean), has = (text) => wanted.every((w) => plain(text).includes(" " + w));
  const names = [], lines = [];
  for (const c of wanted.length ? cats : []) {
    const all = tiles(c.id), named = all.filter((t) => has(t.label));
    if (named.length) names.push({ id: c.id, head: c.label, tiles: named });
    lines.push(...all.filter((t) => !named.includes(t) && has([t.label, t.tip, c.label].join(" "))));
  }
  return [...names, ...(lines.length ? [{ id: "more", head: names.length ? "More like it" : "Something like it", tiles: lines }] : [])];
}

export function Palette({ project, room, grid, armed, onArm }) {
  const [, force] = useReducer((n) => n + 1, 0);
  useEffect(() => onPalette(force), []);
  const cats = paletteCategories().filter((c) => c.id === "ground" || c.panel || tilesOf(c.id, project, room, grid).length);
  const first = grid ? "ground" : (cats.find((c) => c.id !== "ground") || cats[0] || {}).id;
  const [cat, setCat0] = useState(() => (prefs.category && cats.some((c) => c.id === prefs.category) ?
    prefs.category : first));
  const [words, setWords0] = useState(prefs.words);
  const setWords = (w) => setWords0((prefs.words = w));
  const here = cats.some((c) => c.id === cat) ? cat : first;
  const setCat = (id) => {
    setWords("");
    setCat0((prefs.category = id));
  };
  useEffect(() => {
    const show = (id) => {
      setWords("");
      setCat0(id);
    };
    shows.add(show);
    return () => shows.delete(show);
  }, []);
  const [opened, reopen] = useReducer((n) => n + 1, 0);
  // (the order is made as a category opens, so a tile doesn't move under the pointer while it's used)
  const tiles = tilesOf(here, project, room, grid);
  const order = useMemo(() => {
    const rank = (t) => {
      const i = recent.indexOf(t.id);
      return i === -1 ? 1000 : i;
    };
    const tools = tiles.filter((t) => t.type === "tool"), parts = tiles.filter((t) => t.type === "part");
    const sorted = (list) => list.map((t, i) => [t, i]).sort((a, b) => rank(a[0]) - rank(b[0]) || a[1] - b[1])
      .map(([t]) => t.id);
    return [...tools.map((t) => t.id), ...sorted(parts)];
  }, [here, opened, tiles.length]);
  const ordered = order.map((id) => tiles.find((t) => t.id === id)).filter(Boolean)
    .concat(tiles.filter((t) => !order.includes(t.id)));
  const [tip, setTip0] = useState(null);
  const later = useRef(0);
  const setTip = (t, wait = 0) => {
    clearTimeout(later.current);
    if (t && wait) later.current = setTimeout(() => setTip0(t), wait);
    else setTip0(t);
  };
  useEffect(() => () => clearTimeout(later.current), []);
  const typed = !!words.trim();
  const info = cats.find((c) => c.id === here);
  const found = useMemo(() => (typed ? findTiles(words, cats, (id) => tilesOf(id, project, room, grid)) : []),
                        [words, project, room]);
  const count = found.reduce((n, g) => n + g.tiles.length, 0);
  // (a category that's a shelf of its own is searched there)
  const shelves = typed ? cats.map((c) => ({ c, n: c.found ? c.found(words) : 0 })).filter(({ n }) => n) : [];
  const isOn = (t) => !!armed && armed.id === t.id && armed.type === t.type;
  const arm = (t) => onArm(isOn(t) ? null : { type: t.type, id: t.id });
  const showTip = (t, el, wait) => setTip(t && el ? { t, rect: el.getBoundingClientRect() } : null, wait);
  const shelf = ({ id, head, tiles: list }) => html`${head ? html`<h3 class="rc-parts-sub" data-group=${id} key=${"h" + id}>
      ${head}</h3>` : null}
    <div class="rc-tiles" key=${id}>${list.map((t) => html`<button type="button" key=${t.id}
      class=${"rc-tile" + (isOn(t) ? " on" : "") + (t.type === "tool" ? " tool" : "")} data-part=${t.id}
      data-kind=${t.type} aria-pressed=${isOn(t)} aria-label=${t.label + (t.tip ? ": " + t.tip : "")}
      onClick=${() => arm(t)}
      onMouseEnter=${(e) => showTip(t, e.currentTarget)} onMouseLeave=${() => showTip(null)}
      onFocus=${(e) => showTip(t, e.currentTarget)} onBlur=${() => showTip(null)}>
      <${Art} name=${t.art} size=${artSource(t.art) ? 52 : 34} /><span class=${"rc-tile-name" + (
        /\S{9}/.test(t.label) ? " long" : "")}>${t.label}</span></button>`)}</div>`;
  const note = info && info.note && info.note(project, room);
  return html`<nav class="rc-palette" aria-label="the palette">
    <div class="rc-rail" role="tablist" aria-label="kinds of parts">${cats.map((c) => html`<button type="button"
      key=${c.id} role="tab" aria-selected=${!typed && c.id === here} class=${"rc-cat" + (!typed && c.id === here ? " on" : "")}
      data-category=${c.id} onClick=${() => {
        setCat(c.id);
        reopen();
        showTip(null);
      }} onMouseEnter=${(e) => c.id !== here && showTip({ label: c.label, tip: c.tip || "" }, e.currentTarget, 600)}
      onMouseLeave=${() => showTip(null)}><${Art} name=${c.art} size=${26} /><span>${c.label}</span></button>`)}
    </div>
    <div class="rc-side"><input type="search" class="in rc-find" placeholder="Find a part" aria-label="find a part" title="Find a part by its name (/)"
        value=${words} onInput=${(e) => setWords(e.currentTarget.value)} onKeyDown=${(e) => {
          if (e.key === "Escape") {
            e.stopPropagation();
            setWords("");
            e.currentTarget.blur();
          } else if (e.key === "Enter" && count && !isOn(found[0].tiles[0])) arm(found[0].tiles[0]);
        }} />
      <div class="rc-parts" role="tabpanel" aria-label=${typed ? "what's found" : info ? info.label : ""}>
      ${typed ? html`<h2 class="rc-parts-head" data-found=${count}>${count ? `${count} found` : "Nothing by that name"}</h2>
        ${found.map(shelf)}
        ${shelves.map(({ c, n }) => html`<button type="button" class="rc-btn rc-find-in" key=${c.id} data-find-in=${c.id}
          onClick=${() => {
            c.find(words);
            setCat(c.id);
          }}>${n} more in ${c.label}</button>`)}
        ${count || shelves.length ? null : html`<p class="rc-note">Try another word: what it is, or what it does.</p>`}` : html`
        ${info ? html`<h2 class="rc-parts-head">${info.label}</h2>` : null}
        ${info && info.panel ? html`<${info.panel} project=${project} room=${room} armed=${armed} onArm=${onArm} />` :
          null}
        ${headed(ordered, info && info.groups).map(shelf)}
        ${!grid && here === "ground" ? html`<p class="rc-note">This room is one flat floor: drag its edges to size it.</p>` :
          null}
        ${note ? html`<p class="rc-note" data-note=${here}>${note}</p>` : null}
        ${info && info.empty && info.empty.when(project) ? html`<p class="rc-note rc-empty" data-empty=${here}>
          ${info.empty.line}${info.empty.part ? html` <button type="button" class="rc-btn rc-empty-go"
            data-empty-go=${info.empty.part} onClick=${() => onArm({ type: "part", id: info.empty.part })}>${
            info.empty.button}</button>` : null}</p>` : null}`}
      </div>
    </div>
    ${tip ? html`<div class="rc-tip" role="tooltip" style=${`left:${Math.round(tip.rect.right + 10)}px;top:${
      Math.round(tip.rect.top + tip.rect.height / 2)}px`}><strong>${tip.t.label}</strong>${tip.t.tip ?
      html`<span>${tip.t.tip}</span>` : null}</div>` : null}
  </nav>`;
}
