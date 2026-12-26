// The games' menu pictures as canvases: their formats read, their greys coloured as the game colours them, and parts of
// them put together (a window is twenty pieces, a page of the pause screen fifteen).
import { pieceOf } from "./rom.js";

export function canvas(w, h) {
  const c = document.createElement("canvas");
  c.width = w;
  c.height = h;
  c.getContext("2d", { willReadFrequently: true });  // (small ones, read back a few times each)
  return c;
}

const five = (v) => (v << 3) | (v >> 2);
// Texel n of each format: [red, green, blue, alpha]. A picture of one channel (i4, i8) is its own alpha, as the menus
// draw it
const READ = {
  i4: (d, n) => { const v = (n & 1 ? d[n >> 1] & 15 : d[n >> 1] >> 4) * 17; return [255, 255, 255, v]; },
  i8: (d, n) => [255, 255, 255, d[n]],
  ia4: (d, n) => { const v = n & 1 ? d[n >> 1] & 15 : d[n >> 1] >> 4; const g = Math.round((v >> 1) * 255 / 7);
    return [g, g, g, v & 1 ? 255 : 0]; },
  ia8: (d, n) => { const g = (d[n] >> 4) * 17; return [g, g, g, (d[n] & 15) * 17]; },
  ia16: (d, n) => [d[2 * n], d[2 * n], d[2 * n], d[2 * n + 1]],
  rgba16: (d, n) => { const v = (d[2 * n] << 8) | d[2 * n + 1];
    return [five(v >> 11), five((v >> 6) & 31), five((v >> 1) & 31), v & 1 ? 255 : 0]; },
  rgba32: (d, n) => [d[4 * n], d[4 * n + 1], d[4 * n + 2], d[4 * n + 3]],
};

// A game's pictures by name, each made once: pictures(files, numbers.js's game)(name) -> a canvas, or null
export function pictures(files, game) {
  const made = new Map();
  return (name) => {
    if (made.has(name)) return made.get(name);
    const e = game.pictures[name];
    let c = null;
    if (e) {
      const [row, at, format, w, h, ...palette] = e;
      const d = game.packed.includes(row) ? pieceOf(files[row], at) : files[row].subarray(at);
      const read = format === "ci8" ? (_, n) => READ.rgba16(files[palette[0]].subarray(palette[1]), d[n]) : READ[format];
      c = canvas(w, h);
      const g = c.getContext("2d");
      const im = g.createImageData(w, h);
      for (let n = 0; n < w * h; n++) im.data.set(read(d, n), 4 * n);
      g.putImageData(im, 0, 0);
    }
    made.set(name, c);
    return c;
  };
}

// Every dot through fn([r, g, b, a], x, y) -> [r, g, b, a]
export function each(c, fn) {
  const out = canvas(c.width, c.height);
  const g = out.getContext("2d");
  const im = c.getContext("2d").getImageData(0, 0, c.width, c.height);
  for (let i = 0; i < im.data.length; i += 4) {
    const n = i / 4;
    im.data.set(fn([im.data[i], im.data[i + 1], im.data[i + 2], im.data[i + 3]], n % c.width, Math.floor(n / c.width)), i);
  }
  g.putImageData(im, 0, 0);
  return out;
}

// Coloured as the console does it: from `low` where it's black to `high` where it's white (low black: just its colour)
export const tint = (c, high, low = [0, 0, 0]) => each(c, ([r, g, b, a]) =>
  [r, g, b].map((v, k) => low[k] + (high[k] - low[k]) * v / 255).concat(a));

// Pieces put side by side: rows of canvases, each row as high as its first
export function join(rows) {
  const w = Math.max(...rows.map((r) => r.reduce((n, c) => n + c.width, 0)));
  const out = canvas(w, rows.reduce((n, r) => n + r[0].height, 0));
  const g = out.getContext("2d");
  let y = 0;
  for (const row of rows) {
    let x = 0;
    for (const c of row) {
      g.drawImage(c, x, y);
      x += c.width;
    }
    y += row[0].height;
  }
  return out;
}

export function crop(c, x, y, w, h) {
  const out = canvas(w, h);
  out.getContext("2d").drawImage(c, x, y, w, h, 0, 0, w, h);
  return out;
}

// Turned over, left for right
export function flip(c) {
  const out = canvas(c.width, c.height), g = out.getContext("2d");
  g.setTransform(-1, 0, 0, 1, c.width, 0);
  g.drawImage(c, 0, 0);
  return out;
}

// Made k times the size, smoothed as the console smooths what's near
export function grow(c, k) {
  const out = canvas(c.width * k, c.height * k);
  const g = out.getContext("2d");
  g.imageSmoothingQuality = "high";
  g.drawImage(c, 0, 0, out.width, out.height);
  return out;
}

// A patch that can be laid over and over: itself, turned over beside and below itself, so no seam shows
export function tile(c) {
  const { width: w, height: h } = c;
  const out = canvas(2 * w, 2 * h);
  const g = out.getContext("2d");
  for (const [x, y] of [[0, 0], [1, 0], [0, 1], [1, 1]]) {
    g.setTransform(x ? -1 : 1, 0, 0, y ? -1 : 1, x ? 2 * w : 0, y ? 2 * h : 0);
    g.drawImage(c, 0, 0);
  }
  return out;
}

// A picture without the empty edge round it
export function trim(c) {
  const { data } = c.getContext("2d").getImageData(0, 0, c.width, c.height);
  let [x0, y0, x1, y1] = [c.width, c.height, 0, 0];
  for (let n = 0; n < c.width * c.height; n++) {
    if (data[4 * n + 3] < 24) continue;
    const x = n % c.width, y = Math.floor(n / c.width);
    [x0, y0, x1, y1] = [Math.min(x0, x), Math.min(y0, y), Math.max(x1, x + 1), Math.max(y1, y + 1)];
  }
  return x1 > x0 ? crop(c, x0, y0, x1 - x0, y1 - y0) : c;
}

export const address = (c) => new Promise((done) => c.toBlob((b) => done(URL.createObjectURL(b))));
