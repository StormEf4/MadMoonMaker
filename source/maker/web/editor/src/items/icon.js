// IconPainter: a project item's own icon, painted or imported. Its format is the game's item icon (makerkit's items
// part, maker/schema/items.schema.json): 32 by 32, RGBA32 (any colour, 8 bits of alpha), held in the project as
//   {"rows": [32 rows of 32 characters], "palette": {"r": [r, g, b], ...}}  ("." and " " clear; each colour opaque)
//   {"rgba": "rrggbbaa..."}  (8192 hex digits, row by row from the top left: what the app makes of a PNG)
//   {"rgba": [[r, g, b(, a)], ...]} or 4096 numbers (read, written back as hex)
// or one of the game's item icons by name ("ITEM_ROOM_KEY": not the painter's; it offers a picture of its own instead).
// The painter writes what it reads back the way it came while it can (rows while every pixel is clear or opaque and
// the colours fit the palette's letters), hex otherwise; a clear pixel is always 0, 0, 0, 0 (as rows write it).
//
//   html`<${IconPainter} value=${item.icon} onChange=${(icon) => ...} />`
// onChange gets the new value once a stroke, a fill, an undo or an import is done.
import { html, useLayoutEffect, useMemo, useRef, useState } from "../lib/html.js";

export const SIZE = 32;
const COUNT = SIZE * SIZE;
const CLEAR = [".", " "];
// The letters a new colour of rows takes, in this order ("." and " " are clear; no quote or backslash)
const LETTERS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789#$%&*+-/:;<=>?@^_~!|()[]{},`'";

const hex2 = (n) => n.toString(16).padStart(2, "0");

// A value as the project holds it, read: {pixels (Uint8ClampedArray, 4096: RGBA), form ("rows" | "rgba" | "game" |
// "none"), palette (rows' letters by colour), game (an ITEM_ name), problem (what makerkit would refuse, or null)}
export function decodeIcon(value) {
  const pixels = new Uint8ClampedArray(COUNT * 4);
  const out = { pixels, form: "none", palette: [], game: null, problem: null };
  if (value === undefined || value === null) return out;
  if (typeof value === "string") return { ...out, form: "game", game: value };
  if (typeof value !== "object") return { ...out, problem: "an icon is a game item's name, {rgba} or {rows}" };
  if (value.rgba !== undefined) {
    out.form = "rgba";
    const v = value.rgba;
    if (typeof v === "string") {
      const digits = v.replace(/\s+/g, "");
      if (digits.length !== COUNT * 8 || !/^[0-9a-fA-F]*$/.test(digits)) {
        out.problem = `an icon's "rgba" is ${COUNT * 8} hex digits`;
      } else {
        for (let i = 0; i < COUNT * 4; i++) pixels[i] = parseInt(digits.substr(i * 2, 2), 16);
      }
    } else if (Array.isArray(v) && v.length === COUNT * 4 && v.every((n) => Number.isInteger(n))) {
      pixels.set(v);
    } else if (Array.isArray(v) && v.length === COUNT) {
      v.forEach((p, i) => {
        if (Array.isArray(p) && (p.length === 3 || p.length === 4)) {
          pixels.set([p[0], p[1], p[2], p.length === 3 ? 255 : p[3]], i * 4);
        }
        else out.problem = "a pixel is [red, green, blue] or [red, green, blue, alpha]";
      });
    } else out.problem = `an icon's "rgba" is ${COUNT} pixels or ${COUNT * 4} numbers`;
  } else if (value.rows !== undefined) {
    out.form = "rows";
    const palette = value.palette || {};
    for (const [c, rgb] of Object.entries(palette)) {
      if (Array.isArray(rgb)) out.palette.push([c, [rgb[0], rgb[1], rgb[2], rgb.length === 4 ? rgb[3] : 255]]);
    }
    const colours = new Map(out.palette);
    const rows = value.rows;
    const bad = (r) => typeof r !== "string" || [...r].length !== SIZE;
    if (!Array.isArray(rows) || rows.length !== SIZE || rows.some(bad)) {
      out.problem = 'an icon\'s "rows" are 32 rows of 32 characters';
    } else {
      rows.forEach((r, y) => [...r].forEach((c, x) => {
        const p = colours.get(c);
        if (p) pixels.set(p, (y * SIZE + x) * 4);
        else if (!CLEAR.includes(c)) out.problem = `the icon's "${c}" has no colour in its palette: drawn clear`;
      }));
    }
  } else out.problem = "an icon is a game item's name, {rgba} or {rows}";
  clearZero(pixels);
  return out;
}

// Every clear pixel 0, 0, 0, 0
function clearZero(px) {
  for (let i = 0; i < px.length; i += 4) if (px[i + 3] === 0) px[i] = px[i + 1] = px[i + 2] = 0;
  return px;
}

// The pixels as the project holds them: rows (its palette's letters kept for the colours still there) when `form` is
// "rows" and every pixel is clear or opaque and the colours fit the letters, else {"rgba": hex}
export function encodeIcon(pixels, form = "rgba", palette = []) {
  if (form === "rows") {
    const rows = rowsOf(pixels, palette);
    if (rows) return rows;
  }
  let hex = "";
  for (let i = 0; i < COUNT * 4; i++) hex += hex2(pixels[i]);
  return { rgba: hex };
}

function rowsOf(pixels, palette) {
  const key = (r, g, b) => `${r},${g},${b}`;
  const byColour = new Map();
  const used = new Set();
  for (const [c, p] of palette) {
    const k = key(p[0], p[1], p[2]);
    if (p[3] === 255 && !byColour.has(k) && !CLEAR.includes(c)) byColour.set(k, c);
  }
  const free = [...LETTERS].filter((c) => !palette.some(([d]) => d === c));
  const rows = [];
  for (let y = 0; y < SIZE; y++) {
    let row = "";
    for (let x = 0; x < SIZE; x++) {
      const i = (y * SIZE + x) * 4;
      const a = pixels[i + 3];
      if (a === 0) { row += "."; continue; }
      if (a !== 255) return null;
      const k = key(pixels[i], pixels[i + 1], pixels[i + 2]);
      let c = byColour.get(k);
      if (!c) {
        if (!free.length) return null;
        c = free.shift();
        byColour.set(k, c);
      }
      used.add(c);
      row += c;
    }
    rows.push(row);
  }
  const out = {};
  for (const [k, c] of byColour) if (used.has(c)) out[c] = k.split(",").map(Number);
  // the palette's own order first, then the new colours as they came
  const order = [...palette.map(([c]) => c), ...LETTERS];
  const sorted = {};
  for (const c of order) if (out[c] && !(c in sorted)) sorted[c] = out[c];
  return { rows, palette: sorted };
}

// An image's RGBA (w by h) fitted into the icon: kept whole and in its shape, in the middle, the rest clear; made
// smaller by each pixel's share of the image's (by its alpha), larger by the nearest pixel
export function fitImage(src, w, h) {
  const out = new Uint8ClampedArray(COUNT * 4);
  const s = Math.min(SIZE / w, SIZE / h);
  const tw = Math.max(1, Math.min(SIZE, Math.round(w * s)));
  const th = Math.max(1, Math.min(SIZE, Math.round(h * s)));
  const ox = Math.floor((SIZE - tw) / 2);
  const oy = Math.floor((SIZE - th) / 2);
  const sx = w / tw;
  const sy = h / th;
  for (let ty = 0; ty < th; ty++) {
    for (let tx = 0; tx < tw; tx++) {
      const o = ((oy + ty) * SIZE + ox + tx) * 4;
      if (sx <= 1 && sy <= 1) {
        const i = (Math.min(h - 1, Math.floor(ty * sy)) * w + Math.min(w - 1, Math.floor(tx * sx))) * 4;
        out.set(src.subarray(i, i + 4), o);
        continue;
      }
      const x0 = tx * sx; const x1 = x0 + sx; const y0 = ty * sy; const y1 = y0 + sy;
      let r = 0; let g = 0; let b = 0; let a = 0; let area = 0;
      for (let y = Math.floor(y0); y < Math.min(h, Math.ceil(y1)); y++) {
        const wy = Math.min(y + 1, y1) - Math.max(y, y0);
        for (let x = Math.floor(x0); x < Math.min(w, Math.ceil(x1)); x++) {
          const wgt = wy * (Math.min(x + 1, x1) - Math.max(x, x0));
          const i = (y * w + x) * 4;
          const al = src[i + 3] * wgt;
          r += src[i] * al; g += src[i + 1] * al; b += src[i + 2] * al; a += al; area += wgt;
        }
      }
      if (a > 0) {
        out[o] = Math.round(r / a); out[o + 1] = Math.round(g / a); out[o + 2] = Math.round(b / a);
        out[o + 3] = Math.round(a / area);
      }
    }
  }
  return clearZero(out);
}

// A PNG (or any image the browser reads) from the maker's machine: its RGBA as it is, no colour space or alpha change
export async function readImage(file) {
  const bmp = await createImageBitmap(file, { premultiplyAlpha: "none", colorSpaceConversion: "none" });
  const c = document.createElement("canvas");
  c.width = bmp.width;
  c.height = bmp.height;
  const g = c.getContext("2d", { willReadFrequently: true });
  g.drawImage(bmp, 0, 0);
  return { data: g.getImageData(0, 0, bmp.width, bmp.height).data, w: bmp.width, h: bmp.height };
}

function flood(px, at, rgba) {
  const same = (i, c) => px[i] === c[0] && px[i + 1] === c[1] && px[i + 2] === c[2] && px[i + 3] === c[3];
  const from = Array.from(px.subarray(at * 4, at * 4 + 4));
  if (same(at * 4, rgba)) return false;
  const todo = [at];
  while (todo.length) {
    const p = todo.pop();
    if (!same(p * 4, from)) continue;
    px.set(rgba, p * 4);
    const x = p % SIZE;
    const y = (p / SIZE) | 0;
    if (x > 0) todo.push(p - 1);
    if (x < SIZE - 1) todo.push(p + 1);
    if (y > 0) todo.push(p - SIZE);
    if (y < SIZE - 1) todo.push(p + SIZE);
  }
  return true;
}

const CSS = `
.ip { display: flex; flex-direction: column; gap: 8px; font: 13px/1.4 var(--font, system-ui); color: var(--ink, #1d2330);
  width: max-content; outline: none; }
.ip-bar { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.ip-group { display: flex; gap: 2px; align-items: center; padding: 2px; border-radius: 6px;
  background: var(--sunk, #eef1f5); }
.ip-bar button { font: inherit; font-size: 12px; border: 1px solid var(--line, #c9d0da); background: var(--panel, #fff);
  color: inherit; border-radius: 4px; padding: 2px 8px; cursor: pointer; }
.ip-bar button[aria-pressed=true] { background: var(--accent, #3b6fd8); color: #fff;
  border-color: var(--accent, #3b6fd8); }
.ip-bar button:disabled { opacity: 0.45; cursor: default; }
.ip-bar input[type=color] { width: 34px; height: 24px; padding: 0; border: 1px solid var(--line, #c9d0da);
  border-radius: 4px; }
.ip-bar input[type=range] { width: 80px; }
.ip-main { display: flex; gap: 12px; align-items: flex-start; }
.ip-grid { cursor: crosshair; border-radius: 4px; box-shadow: 0 0 0 1px var(--line, #c9d0da); touch-action: none; }
.ip-side { display: flex; flex-direction: column; gap: 8px; font-size: 12px; color: var(--ink-3, #6b7585);
  max-width: 190px; }
.ip-show { display: flex; gap: 10px; align-items: flex-end; padding: 10px; border-radius: 8px;
  background: radial-gradient(circle at 30% 30%, #3a3f5c, #15172a); }
.ip-show canvas { image-rendering: auto; }
.ip-swatches { display: flex; flex-wrap: wrap; gap: 3px; }
.ip-swatches button { width: 18px; height: 18px; padding: 0; border: 1px solid #0003; border-radius: 3px;
  cursor: pointer; }
.ip-problem { color: #b3261e; }
`;
let styled = false;
function style() {
  if (styled || typeof document === "undefined") return;
  styled = true;
  const el = document.createElement("style");
  el.dataset.part = "icon-painter";
  el.textContent = CSS;
  document.head.appendChild(el);
}

const CELL = 12; // screen pixels an icon pixel, in the grid
const DEFAULTS = [[255, 255, 255], [0, 0, 0], [214, 30, 46], [255, 200, 40], [40, 150, 50], [60, 120, 230],
  [150, 90, 40], [200, 200, 210]];

export function IconPainter({ value, onChange }) {
  style();
  const grid = useRef(null);
  const small = useRef(null);
  const big = useRef(null);
  const file = useRef(null);
  const emitted = useRef(undefined); // the last value the painter gave: the same coming back isn't read again
  const stroke = useRef(null);
  const [pic, setPic] = useState(() => ({ ...decodeIcon(value), value }));
  const [undo, setUndo] = useState([]);
  const [redo, setRedo] = useState([]);
  const [tool, setTool] = useState("pencil");
  const [colour, setColour] = useState([214, 30, 46]);
  const [alpha, setAlpha] = useState(255);
  const [note, setNote] = useState(null);

  // A value from outside (not the painter's own coming back) is a new picture: read as it renders, never a step late
  // (an effect run after a later change of the painter's own would take the value it gave before for a new one)
  useLayoutEffect(() => {
    if (value === emitted.current) return;
    if (emitted.current !== undefined && JSON.stringify(value) === JSON.stringify(emitted.current)) return;
    emitted.current = value;
    setPic({ ...decodeIcon(value), value });
    setUndo([]);
    setRedo([]);
  }, [value]);

  const paintable = pic.form !== "game";
  useLayoutEffect(() => draw(), [pic]); // drawn as it renders: the canvases are never a step behind

  function draw() {
    const px = pic.pixels;
    const img = new ImageData(new Uint8ClampedArray(px), SIZE, SIZE);
    const c = document.createElement("canvas");
    c.width = c.height = SIZE;
    c.getContext("2d").putImageData(img, 0, 0);
    if (grid.current) {
      const g = grid.current.getContext("2d");
      for (let y = 0; y < SIZE; y++) for (let x = 0; x < SIZE; x++) {
        g.fillStyle = (x + y) % 2 ? "#d9dde3" : "#f4f6f8";
        g.fillRect(x * CELL, y * CELL, CELL, CELL);
      }
      g.imageSmoothingEnabled = false;
      g.drawImage(c, 0, 0, SIZE * CELL, SIZE * CELL);
      g.strokeStyle = "rgba(0,0,0,0.08)";
      g.beginPath();
      for (let i = 0; i <= SIZE; i++) {
        g.moveTo(i * CELL + 0.5, 0); g.lineTo(i * CELL + 0.5, SIZE * CELL);
        g.moveTo(0, i * CELL + 0.5); g.lineTo(SIZE * CELL, i * CELL + 0.5);
      }
      g.stroke();
    }
    for (const [ref, n] of [[small, SIZE], [big, SIZE * 2]]) {
      if (!ref.current) continue;
      const g = ref.current.getContext("2d");
      g.clearRect(0, 0, n, n);
      g.imageSmoothingEnabled = n !== SIZE; // the game's own filter, near enough, at twice its size
      g.drawImage(c, 0, 0, n, n);
    }
  }

  function commit(next, form = pic.form === "none" || pic.form === "game" ? "rows" : pic.form) {
    // A finished change: kept for undo, given to onChange in the project's form
    const v = encodeIcon(next.pixels, form, next.palette);
    const palette = v.rows ? Object.entries(v.palette).map(([c, p]) => [c, [...p, 255]]) : next.palette;
    emitted.current = v;
    setPic({ ...next, value: v, form: v.rows ? "rows" : form === "rows" ? "rows" : "rgba", palette, problem: null });
    if (onChange) onChange(v);
  }
  function restore(to) {
    // back to a picture undo kept: one with no pixels of its own (none, or a game's icon) gives its value back as it
    // was
    if (to.form === "none" || to.form === "game") {
      emitted.current = to.value;
      setPic(to);
      if (onChange) onChange(to.value);
    } else commit(to, to.form);
  }
  function snapshot() {
    setUndo((u) => [...u.slice(-99), pic]);
    setRedo([]);
  }

  const rgba = () => (tool === "eraser" || alpha === 0 ? [0, 0, 0, 0] : [...colour, alpha]);
  function cellAt(e) {
    const r = grid.current.getBoundingClientRect();
    const x = Math.floor(((e.clientX - r.left) / r.width) * SIZE);
    const y = Math.floor(((e.clientY - r.top) / r.height) * SIZE);
    return x >= 0 && y >= 0 && x < SIZE && y < SIZE ? [x, y] : null;
  }
  function down(e) {
    if (!paintable) return;
    const at = cellAt(e);
    if (!at) return;
    const i = at[1] * SIZE + at[0];
    if (tool === "picker") {
      const p = pic.pixels.subarray(i * 4, i * 4 + 4);
      setColour([p[0], p[1], p[2]]);
      setAlpha(p[3]);
      setTool("pencil");
      return;
    }
    if (tool === "fill") {
      const px = new Uint8ClampedArray(pic.pixels);
      if (flood(px, i, rgba())) {
        snapshot();
        commit({ ...pic, pixels: px });
      }
      return;
    }
    grid.current.setPointerCapture(e.pointerId);
    const px = new Uint8ClampedArray(pic.pixels);
    px.set(rgba(), i * 4);
    stroke.current = { px, last: at, before: pic };
    setPic({ ...pic, pixels: px });
  }
  function move(e) {
    const s = stroke.current;
    if (!s) return;
    const at = cellAt(e);
    if (!at) return;
    // every cell on the way from the last (Bresenham's line)
    let [x0, y0] = s.last;
    const [x1, y1] = at;
    const dx = Math.abs(x1 - x0); const dy = -Math.abs(y1 - y0);
    const stepX = x0 < x1 ? 1 : -1; const stepY = y0 < y1 ? 1 : -1;
    let err = dx + dy;
    const c = rgba();
    for (;;) {
      s.px.set(c, (y0 * SIZE + x0) * 4);
      if (x0 === x1 && y0 === y1) break;
      const e2 = 2 * err;
      if (e2 >= dy) { err += dy; x0 += stepX; }
      if (e2 <= dx) { err += dx; y0 += stepY; }
    }
    s.last = at;
    setPic((p) => ({ ...p, pixels: new Uint8ClampedArray(s.px) }));
  }
  function up() {
    const s = stroke.current;
    if (!s) return;
    stroke.current = null;
    setUndo((u) => [...u.slice(-99), s.before]);
    setRedo([]);
    commit({ ...s.before, pixels: s.px });
  }
  function back() {
    if (!undo.length) return;
    const prev = undo[undo.length - 1];
    setUndo(undo.slice(0, -1));
    setRedo([...redo, pic]);
    restore(prev);
  }
  function forth() {
    if (!redo.length) return;
    const next = redo[redo.length - 1];
    setRedo(redo.slice(0, -1));
    setUndo([...undo, pic]);
    restore(next);
  }
  async function imported(e) {
    const f = e.target.files && e.target.files[0];
    e.target.value = "";
    if (!f) return;
    try {
      const img = await readImage(f);
      snapshot();
      commit({ ...pic, pixels: fitImage(img.data, img.w, img.h), palette: [] }, "rgba");
      setNote(`${f.name}: ${img.w}\u00d7${img.h}, fitted into 32\u00d732`);
    } catch (err) {
      setNote(`${f.name} isn't a picture the browser reads`);
    }
  }
  function start() {
    // a picture of its own, in place of one of the game's icons
    snapshot();
    commit({ ...decodeIcon(null), form: "rows" }, "rows");
  }

  const used = useMemo(() => {
    const seen = new Map();
    const px = pic.pixels;
    for (let i = 0; i < px.length && seen.size < 24; i += 4) {
      const c = [px[i], px[i + 1], px[i + 2], px[i + 3]];
      if (c[3]) seen.set(c.join(), c);
    }
    return [...seen.values()];
  }, [pic]);
  const hex = "#" + colour.map(hex2).join("");
  const pick = (c) => {
    setColour(c.slice(0, 3));
    setAlpha(c[3]);
    if (tool !== "fill") setTool("pencil");
  };
  const toolButton = (id, label, title) => html`<button data-tool=${id} aria-pressed=${tool === id} title=${title}
    disabled=${!paintable} onClick=${() => setTool(id)}>${label}</button>`;
  const v = pic.value;
  const shown = v && v.rows ? `rows, ${Object.keys(v.palette || {}).length} colours` : v && v.rgba ? "rgba"
    : "nothing yet";

  function keys(e) {
    // the painter's own undo while it has the focus (the editor's own undo isn't asked)
    if (!(e.ctrlKey || e.metaKey)) return;
    const k = e.key.toLowerCase();
    if (k === "z" && !e.shiftKey) back();
    else if (k === "y" || (k === "z" && e.shiftKey)) forth();
    else return;
    e.preventDefault();
    e.stopPropagation();
  }

  return html`<div class="ip" data-form=${pic.form} tabIndex="0" onKeyDown=${keys}>
    <div class="ip-bar">
      <span class="ip-group">
        ${toolButton("pencil", "Pencil", "Paint a pixel, or drag")}
        ${toolButton("fill", "Fill", "Fill the pixels of one colour that touch")}
        ${toolButton("picker", "Eyedropper", "Take a pixel's colour")}
        ${toolButton("eraser", "Eraser", "Make pixels clear (the format has alpha)")}
      </span>
      <span class="ip-group">
        <input type="color" value=${hex} data-field="colour" title="The colour" onInput=${(e) => {
          const v = e.target.value;
          setColour([1, 3, 5].map((k) => parseInt(v.substr(k, 2), 16)));
          if (tool === "eraser" || tool === "picker") setTool("pencil");
        }} />
        <label title="How opaque (255: solid; the format keeps 8 bits of alpha)">\u03b1 <input type="range" min="0"
          max="255" value=${alpha} data-field="alpha" onInput=${(e) => setAlpha(Number(e.target.value))} /></label>
      </span>
      <span class="ip-group">
        <button data-act="undo" disabled=${!undo.length} onClick=${back} title="Undo (the painter's own)">Undo</button>
        <button data-act="redo" disabled=${!redo.length} onClick=${forth} title="Redo">Redo</button>
      </span>
      <span class="ip-group">
        <button data-act="import" onClick=${() => file.current && file.current.click()}
          title="A PNG from your machine, fitted into 32\u00d732">Import PNG\u2026</button>
        ${pic.form === "game" ? html`<button data-act="own" onClick=${start}>Paint its own</button>` : null}
      </span>
      <input type="file" accept="image/png,image/*" ref=${file} style=${{ display: "none" }} onChange=${imported} />
    </div>
    <div class="ip-main">
      <canvas class="ip-grid" ref=${grid} width=${SIZE * CELL} height=${SIZE * CELL}
        style=${{ opacity: paintable ? 1 : 0.35 }}
        onPointerDown=${down} onPointerMove=${move} onPointerUp=${up} onPointerCancel=${up}></canvas>
      <div class="ip-side">
        <div class="ip-show" title="As the game shows it: 32\u00d732, and twice that">
          <canvas ref=${small} width=${SIZE} height=${SIZE} data-preview="1"></canvas>
          <canvas ref=${big} width=${SIZE * 2} height=${SIZE * 2}></canvas>
        </div>
        <div>32\u00d732, RGBA32 (any colour, 8 bits of alpha): the game's own item icons. Kept as ${shown}.</div>
        ${pic.form === "game"
          ? html`<div>The game's icon <b>${pic.game}</b>: paint one of its own, or import a PNG.</div>` : null}
        ${pic.problem ? html`<div class="ip-problem">${pic.problem}</div>` : null}
        ${note ? html`<div data-note>${note}</div>` : null}
        <div class="ip-swatches" title="Its colours">
          ${[...used, ...DEFAULTS.map((c) => [...c, 255])].slice(0, 32).map((c) => html`<button
            style=${{ background: `rgba(${c[0]},${c[1]},${c[2]},${c[3] / 255})` }} title=${c.join(", ")}
            onClick=${() => pick(c)}></button>`)}
        </div>
      </div>
    </div>
  </div>`;
}
