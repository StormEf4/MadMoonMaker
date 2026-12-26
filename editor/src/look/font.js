// The game's letters as a real font, made in the page. The game keeps each as a soft grey picture 16 dots a side
// (nes_font_static): the line where the grey is half is followed round, and that line is the letter's shape, so it's
// sharp at any size. A bolder one follows a fainter grey. Nothing of a letter is kept here: only how to read one.
const DOT = 64;  // units a dot

class Bytes {
  constructor() {
    this.b = [];
  }
  n8(...v) {
    for (const x of v) this.b.push(x & 255);
    return this;
  }
  n16(...v) {
    for (const x of v) this.b.push((x >> 8) & 255, x & 255);
    return this;
  }
  n32(...v) {
    for (const x of v) this.b.push((x >>> 24) & 255, (x >>> 16) & 255, (x >>> 8) & 255, x & 255);
    return this;
  }
  pad() {
    while (this.b.length % 4) this.b.push(0);
    return this;
  }
}

// The loops where `level(x, y)` (0 to 1) crosses `half`, the bright on their right: [[x, y], ...] in dots
export function trace(level, w, h, half) {
  const next = new Map();  // {a crossing's name: [where it is, the next one's name]}
  const cross = (x, y, across) => {
    const [a, b] = [level(x, y), across ? level(x + 1, y) : level(x, y + 1)];
    const t = (half - a) / (b - a);
    return across ? [x + t, y] : [x, y + t];
  };
  for (let y = -1; y < h; y++) {
    for (let x = -1; x < w; x++) {
      // The corners' bits, clockwise from the top left; the sides: 0 the top, 1 right, 2 the foot, 3 left
      const c = [level(x, y), level(x + 1, y), level(x + 1, y + 1), level(x, y + 1)].map((v) => v > half);
      const side = [[x, y, true], [x + 1, y, false], [x, y + 1, true], [x, y, false]];
      const name = (s) => side[s].join();
      const into = [], out = [];
      for (let s = 0; s < 4; s++) {
        if (c[s] && !c[(s + 1) % 4]) out.push(s);  // (going round the cell, the bright is left here)
        if (!c[s] && c[(s + 1) % 4]) into.push(s);
      }
      // Two lines through one cell: each keeps to its own bright corner
      for (const s of out) {
        const to = into.length === 1 ? into[0] : into.find((i) => i === (s + 3) % 4);
        next.set(name(s), [cross(...side[s]), name(to)]);
      }
    }
  }
  const loops = [];
  while (next.size) {
    const loop = [];
    let k = next.keys().next().value;
    while (next.has(k)) {
      const [at, to] = next.get(k);
      next.delete(k);
      loop.push(at);
      k = to;
    }
    if (loop.length > 2) loops.push(loop);
  }
  return loops;
}

// `letters`: {a character: {wide: in dots, loops}}; `em` dots to the type's size, the baseline `up` dots down
export function fontFile(letters, em, up, name) {
  const chars = Object.keys(letters).sort((a, b) => a.charCodeAt(0) - b.charCodeAt(0));
  const glyf = new Bytes(), loca = new Bytes(), hmtx = new Bytes();
  const box = { wide: 0, points: 0, loops: 0 };
  const shape = ({ wide, loops }) => {
    loca.n32(glyf.b.length);
    const lines = loops.map((l) => l.map(([x, y]) => [Math.round((x + 0.5) * DOT), Math.round((up - y - 0.5) * DOT)]));
    const all = lines.flat();
    const side = (k, f) => (all.length ? f(...all.map((p) => p[k])) : 0);
    hmtx.n16(Math.round(wide * DOT), side(0, Math.min));
    box.wide = Math.max(box.wide, Math.round(wide * DOT));
    if (!all.length) return;
    box.points = Math.max(box.points, all.length);
    box.loops = Math.max(box.loops, lines.length);
    glyf.n16(lines.length, side(0, Math.min), side(1, Math.min), side(0, Math.max), side(1, Math.max));
    let last = -1;
    for (const l of lines) glyf.n16((last += l.length));
    glyf.n16(0);
    // (every point's a curve's pull, none on the line: the letter's as round as its picture)
    for (let i = 0; i < all.length; i++) glyf.n8(0);
    for (const k of [0, 1]) all.forEach((p, i) => glyf.n16(p[k] - (i ? all[i - 1][k] : 0)));
    glyf.pad();
  };
  shape({ wide: 6, loops: [] });
  for (const c of chars) shape(letters[c]);
  loca.n32(glyf.b.length);
  const count = chars.length + 1;
  const codes = chars.map((c) => c.charCodeAt(0));
  const pow = 2 ** Math.floor(Math.log2(count));  // (a segment a letter, and the closing one)
  const map = new Bytes().n16(4, 16 + count * 8, 0, count * 2, pow * 2, Math.log2(pow), (count - pow) * 2);
  map.n16(...codes, 0xffff, 0, ...codes, 0xffff, ...codes.map((c, i) => i + 1 - c), 1, ...Array(count).fill(0));
  const text = new Bytes(), names = new Bytes().n16(0, 4, 54);
  for (const [id, t] of [[1, name], [2, "Regular"], [4, name], [6, name]]) {
    names.n16(3, 1, 0x409, id, t.length * 2, text.b.length);
    text.n16(...[...t].map((c) => c.charCodeAt(0)));
  }
  names.b.push(...text.b);
  const [top, foot, size] = [up * DOT, (up - 16) * DOT, Math.round(em * DOT)];
  const tables = {
    "OS/2": new Bytes().n16(4, box.wide, 400, 5, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0).n8(...Array(10).fill(0))
      .n32(1, 0, 0, 0).n32(0).n16(0x40, codes[0], codes[codes.length - 1], top, foot, 0, top, -foot).n32(1, 0)
      .n16(Math.round(8 * DOT), Math.round(11 * DOT), 0, 32, 1),
    cmap: new Bytes().n16(0, 1, 3, 1).n32(12),
    glyf, hmtx, loca, name: names,
    head: new Bytes().n32(0x10000, 0x10000, 0, 0x5f0f3cf5).n16(3, size).n32(0, 0, 0, 0)
      .n16(-DOT, foot, box.wide, top, 0, 8, 2, 1, 0),
    hhea: new Bytes().n32(0x10000).n16(top, foot, 0, box.wide, 0, 0, box.wide, 1, 0, 0, 0, 0, 0, 0, 0, count),
    maxp: new Bytes().n32(0x10000).n16(count, box.points, box.loops, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0),
    post: new Bytes().n32(0x30000, 0, 0, 0, 0, 0, 0, 0),
  };
  tables.cmap.b.push(...map.b);
  const tags = Object.keys(tables).sort();
  const two = 2 ** Math.floor(Math.log2(tags.length));
  const head = new Bytes().n32(0x10000).n16(tags.length, two * 16, Math.log2(two), (tags.length - two) * 16);
  const body = [];
  for (const tag of tags) {
    const long = tables[tag].b.length;
    const b = tables[tag].pad().b;
    let sum = 0;
    for (let i = 0; i < b.length; i += 4) sum = (sum + ((b[i] << 24) | (b[i + 1] << 16) | (b[i + 2] << 8) | b[i + 3])) >>> 0;
    head.n8(...[...tag].map((c) => c.charCodeAt(0))).n32(sum, 12 + tags.length * 16 + body.length, long);
    for (const x of b) body.push(x);
  }
  return Uint8Array.from([...head.b, ...body]).buffer;
}

// The characters after the plain ones (0x20 to 0x7D), in each game's order
const MORE = { mm: "ÀÁÂÄÇÈÉÊËÌÍÎÏÑÒÓÔÖÙÚÛÜßàáâäçèéêëìíîïñòóôöùúûü¡¿ª", oot: "ÀîÂÄÇÈÉÊËÏÔÖÙÛÜßàáâäçèéêëïôöùûü" };
// What the games have no letter of, but one that looks it: "a" as it is, "a3" three times
const LIKE = { "\u2019": "'", "\u2018": "'", "\u201C": '"', "\u201D": '"', "\u2013": "-", "\u2026": "...", "\u00A0": " " };
const NOT = "\\^`~|{}";  // (the game's are other things, or nothing)

const CLOSE = 0.93;  // (how near each stands to the next: small words on a sharper screen want less air than the game's)

// The font of a game, {em: the dots its size is, faces: [{weight, file}]}: `file` its letters' file, `widths` how wide each is
export function facesOf(file, widths, game) {
  const at = (n) => (x, y) => (x < 0 || y < 0 || x > 15 || y > 15 ? 0 :
    ((x & 1 ? file[n * 128 + y * 8 + (x >> 1)] & 15 : file[n * 128 + y * 8 + (x >> 1)] >> 4) / 15));
  const all = [];
  for (let n = 0; n < 94; n++) all.push([String.fromCharCode(32 + n), n]);
  [...MORE[game]].forEach((c, i) => all.push([c, 96 + i]));
  const have = all.filter(([c]) => !NOT.includes(c));
  // The baseline and the size, by a capital's top and foot
  const rows = [...Array(16).keys()].filter((y) => [...Array(16).keys()].some((x) => at("H".charCodeAt(0) - 32)(x, y) > 0.5));
  const up = rows[rows.length - 1] + 1, em = rows.length / 0.67;
  return { em, faces: [["400 500", 0.33], ["600 900", 0.17]].map(([weight, half]) => {
    const letters = {};
    for (const [c, n] of have) letters[c] = { wide: widths[n] * CLOSE, loops: trace(at(n), 16, 16, half) };
    for (const [c, same] of Object.entries(LIKE)) {
      const { wide, loops } = letters[same[0]];
      letters[c] = { wide: wide * same.length, loops: [...same].flatMap((_, i) => loops.map((l) =>
        l.map(([x, y]) => [x + i * wide, y]))) };
    }
    return { weight, file: fontFile(letters, em, up, "Game letters") };
  }) };
}
