// icon.ico, the Windows app's icon: the editor's own (../editor/icon.svg) at Windows' sizes, drawn by a browser. Run it
// again only when that changes:  node maker/web/windows/make-icon.js   (Playwright and Chromium: HANDOFF.md, "Setup")
const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

const SIZES = [16, 20, 24, 32, 40, 48, 64, 256];
const PICTURE = 256;  // From this size on it's kept as a PNG, the smaller as plain pixels, as Windows has always read them

// A picture's pixels as an icon keeps them: its size with the mask's under it, its rows from the last one up (blue,
// green, red, alpha), and a mask nothing's cut out by
function plain(size, rgba) {
  const head = Buffer.alloc(40), rows = Buffer.alloc(size * size * 4);
  head.writeUInt32LE(40, 0);
  head.writeInt32LE(size, 4);
  head.writeInt32LE(size * 2, 8);
  head.writeUInt16LE(1, 12);
  head.writeUInt16LE(32, 14);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const from = 4 * (y * size + x), to = 4 * ((size - 1 - y) * size + x);
      rows.set([rgba[from + 2], rgba[from + 1], rgba[from], rgba[from + 3]], to);
    }
  }
  return Buffer.concat([head, rows, Buffer.alloc(Math.ceil(size / 32) * 4 * size)]);
}

(async () => {
  const svg = fs.readFileSync(path.join(__dirname, "../editor/icon.svg"), "utf8");
  const browser = await chromium.launch();
  const page = await browser.newPage();
  const drawn = [];
  for (const size of SIZES) {
    const { png, rgba } = await page.evaluate(async ([source, px]) => {
      const img = new Image();
      img.src = "data:image/svg+xml," + encodeURIComponent(source.replace("<svg ", `<svg width="${px}" height="${px}" `));
      await img.decode();
      const canvas = document.createElement("canvas");
      canvas.width = canvas.height = px;
      const ctx = canvas.getContext("2d");
      ctx.drawImage(img, 0, 0, px, px);
      return { png: canvas.toDataURL("image/png").split(",")[1], rgba: Array.from(ctx.getImageData(0, 0, px, px).data) };
    }, [svg, size]);
    drawn.push([size, size >= PICTURE ? Buffer.from(png, "base64") : plain(size, rgba)]);
  }
  await browser.close();
  const head = Buffer.alloc(6 + 16 * drawn.length);
  head.writeUInt16LE(1, 2);
  head.writeUInt16LE(drawn.length, 4);
  let at = head.length;
  drawn.forEach(([size, data], i) => {
    const row = 6 + 16 * i;
    head[row] = head[row + 1] = size % 256;
    head.writeUInt16LE(1, row + 4);
    head.writeUInt16LE(32, row + 6);
    head.writeUInt32LE(data.length, row + 8);
    head.writeUInt32LE(at, row + 12);
    at += data.length;
  });
  fs.writeFileSync(path.join(__dirname, "icon.ico"), Buffer.concat([head, ...drawn.map(([, data]) => data)]));
})();
