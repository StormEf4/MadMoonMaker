#!/usr/bin/env node
// The text and icons part's test (maker/README.md, "Text and icons in the editor"), in headless Chromium on its dev
// pages (text.html, icon.html), served as the build page's folder is (the editor at /editor/, runtime.json and the
// samples beside it):
// - the layout agrees with makerkit on every case maker/tests/text_cases.py writes (every sample's message, the
//   made-up ones at the edges, the random ones): each first problem's code, words and line, each line's box and width,
//   the widest, the bytes;
// - the message editor: a mark put in at the caret from its button (a new box, a colour round the selection, a
//   button's glyph, a pause), the preview following; a line typed too wide warned at its own line, in makerkit's words;
// - the icon painter: pencil, fill, undo, eraser and eyedropper on a rows icon and a hex one, a PNG made here imported
//   and fitted; each value it gave checked by makerkit (the items sample with it builds clean) and drawn the same
//   (makerkit's pixels of it are the painter's preview's).
// Screenshots (deviceScaleFactor 1) go to --shots (default /tmp/p4-text-shots).
//
// Usage: node maker/web/editor/dev/test-text.js [--out maker/out] [--work DIR] [--shots DIR]
//   Playwright and its Chromium must be installed already (require("playwright")).
"use strict";
const { chromium } = require("playwright");
const { execFileSync } = require("child_process");
const fs = require("fs");
const http = require("http");
const os = require("os");
const path = require("path");
const zlib = require("zlib");

const EDITOR = path.resolve(__dirname, "..");
const MAKER = path.resolve(EDITOR, "../..");
const args = {};
for (let i = 2; i < process.argv.length; i += 2) args[process.argv[i].replace(/^--/, "")] = process.argv[i + 1];
const out = path.resolve(args.out || path.join(MAKER, "out"));
const work = args.work ? path.resolve(args.work) : fs.mkdtempSync(path.join(os.tmpdir(), "maker-text-"));
const shots = path.resolve(args.shots || "/tmp/p4-text-shots");
fs.mkdirSync(work, { recursive: true });
fs.mkdirSync(shots, { recursive: true });

let failed = 0;
function ok(cond, what) {
  console.log(`${cond ? "ok  " : "FAIL"} ${what}`);
  if (!cond) failed++;
}

function python(code, ...argv) {
  return JSON.parse(execFileSync("python3", ["-c", code, ...argv], { cwd: MAKER, encoding: "utf8" }));
}
const MEASURE = String.raw`
import json, sys, types
from makerkit import text
from makerkit.runtime import Runtime
S = types.SimpleNamespace(manifest=Runtime(sys.argv[1]))
print(json.dumps(text.measure(S, {"text": sys.argv[2]}, sys.argv[3], sys.argv[4])))
`;
const ICON = String.raw`
import json, sys
from makerkit import api
from makerkit.parts import items
value = json.load(open(sys.argv[1]))
p = json.load(open(sys.argv[3]))
for it in p["items"]:
    if it.get("id") == sys.argv[4]:
        it["icon"] = value
r = api.check(json.dumps(p), open(sys.argv[2]).read())
if "rgba" in value:
    data = items.rgba(value["rgba"], "icon")
else:
    data = items.rows(value["rows"], value.get("palette") or {}, "icon")
print(json.dumps({"ok": r["ok"], "error": r["error"], "hex": data.hex()}))
`;

// The site: the editor's folder at /editor/, the runtime's manifest, the samples and the cases beside it
const samples = fs.readdirSync(path.join(MAKER, "projects")).filter((f) => f.endsWith(".json")).sort();
const ROUTES = [
  ["/editor/", EDITOR],
  ["/samples/", path.join(MAKER, "projects")],
  ["/fixtures/", work],
];
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json",
  ".png": "image/png", ".css": "text/css" };
function serve() {
  const server = http.createServer((req, res) => {
    const url = decodeURIComponent(new URL(req.url, "http://x").pathname);
    let file = null;
    if (url === "/runtime.json") file = path.join(out, "runtime.json");
    else if (url === "/samples.json") {
      res.writeHead(200, { "content-type": "application/json" });
      return res.end(JSON.stringify(samples.map((f) => ({ file: f, name: f.replace(/\.json$/, "") }))));
    } else {
      for (const [prefix, dir] of ROUTES) {
        if (url.startsWith(prefix)) {
          const f = path.resolve(dir, "." + url.slice(prefix.length - 1));
          if (f.startsWith(dir)) file = f;
        }
      }
    }
    if (!file || !fs.existsSync(file) || !fs.statSync(file).isFile()) {
      res.writeHead(404);
      return res.end("not found");
    }
    res.writeHead(200, { "content-type": TYPES[path.extname(file)] || "application/octet-stream" });
    fs.createReadStream(file).pipe(res);
  });
  return new Promise((resolve) => server.listen(0, "127.0.0.1", () => resolve(server)));
}

// A PNG of RGBA pixels, made here (no picture is committed)
const CRC = Array.from({ length: 256 }, (_, n) => {
  let c = n;
  for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  return c >>> 0;
});
const crc32 = (buf) => {
  let c = 0xffffffff;
  for (const b of buf) c = CRC[(c ^ b) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
};
function png(w, h, rgba) {
  const chunk = (type, data) => {
    const len = Buffer.alloc(4);
    len.writeUInt32BE(data.length);
    const body = Buffer.concat([Buffer.from(type, "ascii"), data]);
    const crc = Buffer.alloc(4);
    crc.writeUInt32BE(crc32(body));
    return Buffer.concat([len, body, crc]);
  };
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(w, 0);
  ihdr.writeUInt32BE(h, 4);
  ihdr[8] = 8; // 8 bits a channel
  ihdr[9] = 6; // RGBA
  const raw = Buffer.alloc((w * 4 + 1) * h);
  for (let y = 0; y < h; y++) Buffer.from(rgba.subarray(y * w * 4, (y + 1) * w * 4)).copy(raw, y * (w * 4 + 1) + 1);
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk("IHDR", ihdr),
    chunk("IDAT", zlib.deflateSync(raw)), chunk("IEND", Buffer.alloc(0))]);
}

async function main() {
  const t0 = Date.now();
  console.log(execFileSync("python3", [path.join(MAKER, "tests", "text_cases.py"), "--runtime",
    path.join(out, "runtime.json"), "-o", path.join(work, "text-cases.json")], { encoding: "utf8" }).trim());
  const server = await serve();
  const base = `http://127.0.0.1:${server.address().port}`;
  const browser = await chromium.launch();
  const context = await browser.newContext({ deviceScaleFactor: 1, viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });

  // 1. The layout against makerkit
  await page.goto(`${base}/editor/dev/text.html?cases=/fixtures/text-cases.json`);
  await page.waitForFunction(() => window.__textResults, null, { timeout: 60000 });
  const r = await page.evaluate(() => window.__textResults);
  ok(r.runtime, "the cases are this runtime's");
  ok(r.failures.length === 0, `the layout agrees with makerkit on ${r.passed} of ${r.total} messages (${r.samples} ` +
    `from the samples, ${r.boxes} of them the project's text, each in makerkit's box; ${r.refused} that makerkit ` +
    `refuses)`);
  for (const f of r.failures.slice(0, 10)) {
    console.log(`     ${f.id} ${JSON.stringify(f.text)}\n       ${f.why.join("\n       ")}`);
  }

  // 2. The editor: marks from their buttons, at the caret
  await page.goto(`${base}/editor/dev/text.html?message=scratch/message`);
  const area = page.locator("textarea[data-field=text]");
  await area.waitFor();
  const value = () => area.inputValue();
  const caretAt = (s, e = s) => area.evaluate((el, [a, b]) => { el.focus(); el.setSelectionRange(a, b); }, [s, e]);
  ok((await value()) === "Type here.", "the scratch message is shown");
  await caretAt(4);
  await page.click("button[data-mark=break]");
  ok((await value()) === "Type{break} here.", "New box puts {break} in at the caret");
  ok(await page.locator(".mp").getAttribute("data-boxes") === "2", "the preview shows two boxes");
  const changes = await page.evaluate(() => window.__changes.map((c) => c.text));
  ok(changes[changes.length - 1] === "Type{break} here.", "onChange gave the new text");
  ok(await area.evaluate((el) => el.selectionStart) === 11, "the caret is after the mark");
  await caretAt(12, 16);
  await page.click("button[data-mark=red]");
  ok((await value()) === "Type{break} {red}here{/}.", "a colour goes round the selection");
  await caretAt(0);
  await page.selectOption("select[data-mark=button]", "A");
  ok((await value()).startsWith("{A}Type"), "a button's glyph from its list");
  await page.fill("input[data-field=number]", "45");
  await caretAt(3);
  await page.click("button[data-mark=delay]");
  ok((await value()).startsWith("{A}{delay:45}Type"), "a pause of the frames given");
  ok(await page.locator(".mp-mark[data-mark=delay]").count() === 1, "the pause is a mark in the preview");
  await caretAt(0);
  await page.click("button[data-mark=two-choice]");
  ok(await page.locator(".me-problem[data-first=true]").getAttribute("data-code") === "text-choices",
    "choices on a box of one line are a problem");
  await page.screenshot({ path: path.join(shots, "text-marks.png") });

  // 3. A line typed too wide: the warning at its line, in makerkit's words
  await area.click();
  await page.keyboard.press("Control+A");
  await page.keyboard.press("Backspace");
  const typed = "Hello there, traveller.\nA second line.\n" +
    "This third line goes on and on, wider than any box takes.\nThe fourth.";
  await page.keyboard.type(typed);
  ok((await value()) === typed, "typed into the editor");
  const bad = await page.$$eval(".me-row.me-bad", (els) => els.map((e) => e.dataset.row));
  ok(bad.join() === "3", `the gutter marks line 3 only (${bad.join() || "none"})`);
  const first = page.locator(".me-problem[data-first=true]");
  ok(await first.getAttribute("data-code") === "text-width" && await first.getAttribute("data-row") === "3",
    "the first problem is line 3's width");
  const mk = python(MEASURE, path.join(out, "runtime.json"), typed, "plain", "message");
  ok(!mk.ok && (await first.locator("small").innerText()) === mk.error, `in makerkit's words: ${mk.error}`);
  ok(await page.locator(".mp-line.mp-over").getAttribute("data-line") === "2", "the preview marks the third line");
  ok(await page.locator(".me-backdrop mark").count() >= 1, "what's past the box is marked in the text");
  await page.screenshot({ path: path.join(shots, "text-overflow.png") });
  await page.keyboard.press("Backspace");
  for (let i = 0; i < 40; i++) await page.keyboard.press("ArrowLeft");
  await page.keyboard.press("Enter");
  // fixed: broken in two, it's five lines: the fifth is the problem now
  const five = await page.locator(".me-problem[data-first=true]").getAttribute("data-code");
  ok(five === "text-lines", `broken in two, the box has five lines (${five})`);
  await caretAt((await value()).lastIndexOf("\n"), (await value()).lastIndexOf("\n") + 1);
  await page.click("button[data-mark=break]");
  ok(await page.locator(".me-problem").count() === 0 && await page.locator(".me-ok").count() === 1,
    "a new box in its place: no problem left");
  const fixed = await value();
  const mk2 = python(MEASURE, path.join(out, "runtime.json"), fixed, "plain", "message");
  ok(mk2.ok, "makerkit takes it too");

  // every sample's message in the editor, one after another, and the previews at once
  for (const id of ["items/berry_got", "people/sign_text", "boss/boss_title"]) {
    const b = page.locator(`button[data-message="${id}"]`);
    if (await b.count()) await b.click();
  }
  await page.screenshot({ path: path.join(shots, "text-sample.png") });
  await page.goto(`${base}/editor/dev/text.html?gallery`);
  await page.locator(".gallery figure").first().waitFor();
  await page.screenshot({ path: path.join(shots, "text-gallery.png"), fullPage: true });

  // 4. The icon painter
  const icon = async (item) => {
    await page.goto(`${base}/editor/dev/icon.html?item=${item}`);
    await page.locator("canvas.ip-grid").waitFor();
  };
  const cell = async (x, y) => {
    const box = await page.locator("canvas.ip-grid").boundingBox();
    return [box.x + (x + 0.5) * (box.width / 32), box.y + (y + 0.5) * (box.height / 32)];
  };
  const click = async (x, y) => {
    const [px, py] = await cell(x, y);
    await page.mouse.click(px, py);
  };
  const setColour = (hex) => page.$eval("input[data-field=colour]", (el, v) => {
    el.value = v;
    el.dispatchEvent(new Event("input", { bubbles: true }));
  }, hex);
  const preview = () => page.$eval("canvas[data-preview='1']", (c) => {
    const d = c.getContext("2d").getImageData(0, 0, 32, 32).data;
    return Array.from(d, (n) => n.toString(16).padStart(2, "0")).join("");
  });
  const valueNow = () => page.evaluate(() => window.__icon.value);
  const pixel = (hex, x, y) => hex.substr((y * 32 + x) * 8, 8);
  const throughMakerkit = async (what, item) => {
    const v = await valueNow();
    const f = path.join(work, `icon-${item}.json`);
    fs.writeFileSync(f, JSON.stringify(v));
    const mk = python(ICON, f, path.join(out, "runtime.json"), path.join(MAKER, "projects", "items.json"), item);
    ok(mk.ok, `${what}: makerkit takes the value (${Object.keys(v).join(", ")})${mk.ok ? "" : ": " + mk.error}`);
    ok(mk.hex === (await preview()), `${what}: makerkit's pixels are the painter's preview's`);
    return mk.hex;
  };

  await icon("berry");
  ok(await page.locator(".ip").getAttribute("data-form") === "rows", "the berry's icon is rows");
  const before = await preview();
  await setColour("#10e040");
  await click(2, 2);
  let px = await preview();
  ok(pixel(px, 2, 2) === "10e040ff" && pixel(before, 2, 2) === "00000000", "the pencil paints a pixel");
  let v = await valueNow();
  ok(v && v.rows && v.rows[2][2] !== "." && JSON.stringify(v.palette[v.rows[2][2]]) === "[16,224,64]",
    "kept as rows, the new colour a letter of its palette");
  // a stroke: pressed, dragged, let go
  {
    const [ax, ay] = await cell(0, 31);
    const [bx, by] = await cell(31, 31);
    await page.mouse.move(ax, ay);
    await page.mouse.down();
    await page.mouse.move(bx, by, { steps: 4 });
    await page.mouse.up();
    px = await preview();
    let row = 0;
    for (let x = 0; x < 32; x++) row += pixel(px, x, 31) === "10e040ff" ? 1 : 0;
    ok(row === 32, `a dragged stroke paints the bottom row whole (${row} of 32)`);
  }
  await throughMakerkit("the berry painted", "berry");
  await page.click("button[data-tool=fill]");
  await setColour("#2040c0");
  await page.click("button[data-tool=fill]");
  await click(0, 0);
  px = await preview();
  let filled = 0;
  for (let i = 0; i < 1024; i++) filled += px.substr(i * 8, 8) === "2040c0ff" ? 1 : 0;
  const clearBefore = before.match(/.{8}/g).filter((p) => p === "00000000").length;
  ok(pixel(px, 0, 0) === "2040c0ff" && filled > 500 && pixel(px, 12, 15) === pixel(before, 12, 15),
    `the fill fills the clear round the berry (${filled} pixels of ${clearBefore} clear) and not the berry`);
  await throughMakerkit("the berry filled", "berry");
  await page.click("button[data-act=undo]");
  px = await preview();
  ok(pixel(px, 0, 0) === "00000000" && pixel(px, 2, 2) === "10e040ff", "undo takes the fill back, not the pencil");
  await page.click("button[data-act=redo]");
  ok(pixel(await preview(), 0, 0) === "2040c0ff", "redo gives it again");
  await page.focus(".ip"); // (the redo button, disabled now it has nothing to redo, let the focus go)
  await page.keyboard.press("Control+z");
  ok(pixel(await preview(), 0, 0) === "00000000", "Ctrl+Z in the painter is its own undo");
  await page.keyboard.press("Control+Shift+z");
  ok(pixel(await preview(), 0, 0) === "2040c0ff", "and Ctrl+Shift+Z its redo");
  await page.click("button[data-tool=eraser]");
  await click(12, 15);
  ok(pixel(await preview(), 12, 15) === "00000000", "the eraser clears a pixel");
  await page.click("button[data-tool=picker]");
  await click(2, 2);
  ok(await page.$eval("input[data-field=colour]", (el) => el.value) === "#10e040", "the eyedropper takes a colour");
  ok(await page.locator("button[data-tool=pencil]").getAttribute("aria-pressed") === "true",
    "and goes back to the pencil");
  await throughMakerkit("the berry erased", "berry");
  await page.screenshot({ path: path.join(shots, "icon-berry.png") });

  // the gem (hex): painted, kept as hex
  await icon("gem");
  ok(await page.locator(".ip").getAttribute("data-form") === "rgba", "the gem's icon is hex");
  await setColour("#ff8800");
  await click(16, 16);
  v = await valueNow();
  ok(v && typeof v.rgba === "string" && v.rgba.length === 8192 && pixel(v.rgba, 16, 16) === "ff8800ff",
    "the gem painted: kept as 8192 hex digits");
  await throughMakerkit("the gem painted", "gem");

  // a PNG made here, imported: 64x48, its top 8 rows clear, red on the left and blue on the right
  const w = 64;
  const h = 48;
  const img = new Uint8Array(w * h * 4);
  for (let y = 8; y < h; y++) {
    for (let x = 0; x < w; x++) img.set(x < 32 ? [230, 40, 40, 255] : [40, 80, 230, 255], (y * w + x) * 4);
  }
  const pngFile = path.join(work, "import.png");
  fs.writeFileSync(pngFile, png(w, h, img));
  await page.setInputFiles("input[type=file]", pngFile);
  await page.waitForFunction(() => window.__icon.changes >= 2);
  px = await preview();
  let right = true;
  for (let y = 0; y < 32; y++) for (let x = 0; x < 32; x++) {
    const want = y < 8 || y >= 28 ? "00000000" : x < 16 ? "e62828ff" : "2850e6ff";
    if (pixel(px, x, y) !== want) right = false;
  }
  ok(right, "the PNG fitted into 32x32: kept in its shape, in the middle, the rest clear");
  v = await valueNow();
  ok(v && typeof v.rgba === "string", "an imported PNG is kept as hex (what the app makes of a PNG)");
  await throughMakerkit("the PNG imported", "gem");
  await page.screenshot({ path: path.join(shots, "icon-import.png") });

  // an item with the game's icon: painted one of its own
  await icon("key");
  ok(await page.locator(".ip").getAttribute("data-form") === "game", "the key has the game's icon");
  await page.click("button[data-act=own]");
  await setColour("#c0a020");
  await click(5, 5);
  v = await valueNow();
  ok(v && v.rows && v.rows[5][5] !== ".", "a picture of its own, painted");
  await throughMakerkit("the key's own", "key");
  await page.click("button[data-act=undo]");
  await page.click("button[data-act=undo]");
  ok(await page.evaluate(() => window.__icon.value) === "ITEM_ROOM_KEY", "undone, it's the game's icon again");

  ok(errors.length === 0, `no errors on the pages${errors.length ? ": " + errors.join(" | ") : ""}`);
  await browser.close();
  server.close();
  const took = ((Date.now() - t0) / 1000).toFixed(1);
  console.log(`== ${failed ? `${failed} failed` : "every check passed"} (${took} s); ` +
    `screenshots in ${shots}`);
  process.exit(failed ? 1 : 0);
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
