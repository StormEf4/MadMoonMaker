#!/usr/bin/env node
// The 3D view's headless test (maker/README.md, "The 3D view"): its page (dev/room3d.html) in headless Chromium,
// served from a local http.server:
// - every scene of every sample previewed by the command line (python3 -m makerkit.preview, its fixture) and drawn: a
//   canvas that isn't empty, the rooms' triangles merged into a draw call a texture;
// - clicks on known cells of the rooms sample (a floor, a raised platform, a slope; the whole scene and one room alone)
//   answer their room and cell, clicks on known markers (a spawn, a chest, an exit's pad) their pointers, and the
//   marker picked is marked; a click on nothing answers nothing, and a drag (an orbit) isn't a click;
// - the view follows its box's size, and frees its WebGL context when it's unmounted;
// - with --pyodide, makerkit itself in a local copy of the build page's Pyodide (the build page's folder made by
//   make-page.py): the rooms sample previewed in the page, the same answer as the command line's, its times.
// It prints the times: each preview in CPython, and in Pyodide its start, the first call in the process, a call
// again, a cached one and each room alone. With --shots DIR it saves a picture of each (deviceScaleFactor 1).
//
// Usage: node maker/web/editor/dev/test-room3d.js [--pyodide PYODIDE_DIR] [--out maker/out] [--work DIR] [--shots DIR]
//   Playwright and its Chromium must be installed already (require("playwright")).
"use strict";
const { chromium } = require("playwright");
const { execFileSync, spawn } = require("child_process");
const fs = require("fs");
const net = require("net");
const os = require("os");
const path = require("path");

const EDITOR = path.resolve(__dirname, "..");
const MAKER = path.resolve(EDITOR, "..", "..");
const args = {};
for (let i = 2; i < process.argv.length; i += 2) args[process.argv[i].replace(/^--/, "")] = process.argv[i + 1];
const out = path.resolve(args.out || path.join(MAKER, "out"));
const work = args.work ? path.resolve(args.work) : fs.mkdtempSync(path.join(os.tmpdir(), "maker-room3d-"));
const shots = args.shots ? path.resolve(args.shots) : null;
const serve = path.join(work, "serve");
const fixtures = path.join(serve, "fixtures");

// Clicks on the rooms sample (projects/rooms.json): [what, the room shown (null: the whole scene), how to find the
// spot, what the pick answers]
const CLICKS = [
  ["the entry's floor", null, { floor: [0, [2, 3]] }, { type: "cell", room: 0, cell: [2, 3], ptr: "/scenes/0/rooms/0" }],
  ["the spawn in the entry", null, { at: [350, 22, 356] }, { type: "spawn", room: 0, ptr: "/scenes/0/spawns/0" }],
  ["the gallery's platform", 1, { floor: [1, [1, 1]] }, { type: "cell", room: 1, cell: [1, 1] }],
  ["the court's slope", 2, { floor: [2, [4, 2]] }, { type: "cell", room: 2, cell: [4, 2] }],
  ["the vault's chest", 4, { at: [950, 115, -650] }, { type: "thing", room: 4, ptr: "/scenes/0/rooms/4/put/0" }],
  ["the lair's way out", 5, { floor: [5, [3, 0]] }, { type: "exit", room: 5, cell: [3, 0],
                                                       ptr: "/scenes/0/rooms/5/legend/x" }],
];

function freePort() {
  return new Promise((resolve) => {
    const s = net.createServer();
    s.listen(0, "127.0.0.1", () => {
      const { port } = s.address();
      s.close(() => resolve(port));
    });
  });
}

async function waitFor(page, test, what, ms, arg = null) {
  try {
    await page.waitForFunction(test, arg, { timeout: ms, polling: 50 });
  } catch (e) {
    throw new Error(what + ": not within " + ms / 1000 + " s (" + e.message.split("\n")[0] + ")");
  }
}

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

async function open(browser, port, query, failures) {
  const page = await browser.newPage({ viewport: { width: 1000, height: 640 }, deviceScaleFactor: 1 });
  page.on("pageerror", (e) => failures.push(`${query}: the page: ${e.message}`));
  await page.goto(`http://127.0.0.1:${port}/editor/dev/room3d.html?${query}`);
  await waitFor(page, () => window.room3d.ready || window.room3d.error, query, query.includes("pyodide") ? 240000 : 30000);
  const error = await page.evaluate(() => window.room3d.error);
  if (error) throw new Error(query + ": " + error);
  return page;
}

async function main() {
  fs.rmSync(serve, { recursive: true, force: true });
  fs.mkdirSync(fixtures, { recursive: true });
  if (shots) fs.mkdirSync(shots, { recursive: true });
  fs.symlinkSync(EDITOR, path.join(serve, "editor"));
  const failures = [], lines = [];
  // The fixtures: every scene of every sample, and the rooms sample's pool alone
  const made = [];
  for (const file of fs.readdirSync(path.join(MAKER, "projects")).filter((f) => f.endsWith(".json")).sort()) {
    const project = JSON.parse(fs.readFileSync(path.join(MAKER, "projects", file), "utf8"));
    const name = file.replace(/\.json$/, "");
    const runs = project.scenes.map((_, n) => [`${name}-${n}`, ["--scene", String(n)]]);
    if (name === "rooms") runs.push([`${name}-0-room3`, ["--scene", "0", "--room", "3"]]);
    for (const [fixture, more] of runs) {
      const dest = path.join(fixtures, fixture + ".json");
      execFileSync("python3", ["-m", "makerkit.preview", path.join("projects", file), ...more, "--runtime",
                               path.join(out, "runtime.json"), "--out", dest], { cwd: MAKER, stdio: "ignore" });
      made.push({ fixture, answer: JSON.parse(fs.readFileSync(dest, "utf8")) });
    }
  }
  if (args.pyodide) {
    execFileSync("python3", [path.join(MAKER, "web", "make-page.py"), "--out", out, "--dist", path.join(serve, "dist")],
                 { stdio: "ignore" });
    fs.symlinkSync(path.resolve(args.pyodide), path.join(serve, "pyodide"));
  }
  const port = await freePort();
  const server = spawn("python3", ["-m", "http.server", String(port), "--bind", "127.0.0.1", "--directory", serve],
                       { stdio: "ignore" });
  const browser = await chromium.launch();
  let signature = null;
  try {
    for (let i = 0; i < 50; i++) {  // (the server's start)
      try {
        await fetch(`http://127.0.0.1:${port}/editor/dev/room3d.html`);
        break;
      } catch (e) {
        await new Promise((r) => setTimeout(r, 100));
      }
    }
    // Every fixture drawn
    for (const { fixture, answer } of made) {
      const page = await open(browser, port, `fixture=/fixtures/${fixture}.json`, failures);
      const { stats, pixels } = await page.evaluate(() => ({ stats: window.room3d.handle.stats(),
                                                             pixels: window.room3d.handle.pixels() }));
      const keys = new Set(answer.rooms.filter((r) => r.drawn).flatMap((r) => r.groups.map((g) =>
        JSON.stringify([g.texture, g.tint, g.scroll]))));
      if (!answer.ok) failures.push(`${fixture}: the preview has problems: ${answer.error}`);
      if (pixels.filled < 0.03 || pixels.colours < 16) {
        failures.push(`${fixture}: the canvas is (nearly) empty: ${JSON.stringify(pixels)}`);
      }
      if (stats.meshes !== keys.size) failures.push(`${fixture}: ${stats.meshes} meshes for ${keys.size} textures`);
      if (fixture === "rooms-0") signature = await page.evaluate(() => window.room3d.signature());
      if (shots) await page.screenshot({ path: path.join(shots, fixture + ".png") });
      const tris = answer.rooms.reduce((a, r) => a + r.triangles, 0);
      lines.push(`  ${fixture}: ${answer.name}, ${answer.rooms.filter((r) => r.drawn).length} rooms, ${tris} triangles, ` +
                 `${answer.markers.length} markers: CPython ${answer.times.total.toFixed(1)} ms (the command line's ` +
                 `first call); drawn in ${stats.calls} calls (${stats.meshes} for the rooms), ` +
                 `${Math.round(pixels.filled * 100)}% of the view`);
      await page.close();
    }

    // Clicks on the rooms sample
    const page = await open(browser, port, "fixture=/fixtures/rooms-0.json", failures);
    for (const [what, room, spot, want] of CLICKS) {
      const shown = await page.evaluate(() => window.room3d.readies);
      const label = room === null ? "The whole scene" : `${room}. `;
      await page.locator("button.item", { hasText: label }).first().click();
      if (room !== null || shown > 1) await waitFor(page, (n) => window.room3d.readies > n, what + ": its room shown", 5000, shown);
      const at = await page.evaluate((spot) => {
        const h = window.room3d.handle;
        const p = spot.floor ? h.floorAt(spot.floor[0], spot.floor[1]) : spot.at;
        return p && h.screenOf(p);
      }, spot);
      if (!at) {
        failures.push(`${what}: not in the view`);
        continue;
      }
      const before = await page.evaluate(() => window.room3d.picks.length);
      await page.mouse.click(at[0], at[1]);
      await waitFor(page, (n) => window.room3d.picks.length > n, what + ": a pick", 5000, before);
      const got = await page.evaluate(() => window.room3d.picks[window.room3d.picks.length - 1]);
      const bad = Object.keys(want).filter((k) => !same(got[k], want[k]));
      if (bad.length) failures.push(`${what}: picked ${JSON.stringify(got)}, not ${JSON.stringify(want)}`);
      if (got.type !== "cell") {  // (the page selects what's picked: the view marks it)
        try {
          await waitFor(page, (ptr) => window.room3d.handle.selected() === ptr, what + ": marked", 3000, want.ptr);
        } catch (e) {
          failures.push(`${what}: ${await page.evaluate(() => window.room3d.handle.selected())} marked, not ${want.ptr}`);
        }
      }
      lines.push(`  click on ${what} at (${Math.round(at[0])}, ${Math.round(at[1])}): ${JSON.stringify(got)}`);
      if (shots) await page.screenshot({ path: path.join(shots, `pick-${what.replace(/\W+/g, "-")}.png`) });
    }
    // The whole scene again: a pointer inside a marker's (one of its fields, as a problem has it) marks the marker
    const shown = await page.evaluate(() => window.room3d.readies);
    await page.locator("button.item", { hasText: "The whole scene" }).first().click();
    await waitFor(page, (n) => window.room3d.readies > n, "the whole scene shown again", 5000, shown);
    await page.evaluate(() => window.room3d.select("/scenes/0/rooms/4/put/0/pos"));
    try {
      await waitFor(page, () => window.room3d.handle.selected() === "/scenes/0/rooms/4/put/0", "a field's marker", 3000);
    } catch (e) {
      failures.push(`a field's pointer marks ${await page.evaluate(() => window.room3d.handle.selected())}`);
    }
    // Nothing under the pointer; a drag isn't a click
    const box = await page.locator("main").boundingBox();
    const before = await page.evaluate(() => window.room3d.picks.length);
    await page.mouse.click(box.x + 8, box.y + 8);
    await waitFor(page, (n) => window.room3d.picks.length > n, "a click on nothing", 5000, before);
    const nothing = await page.evaluate(() => window.room3d.picks[window.room3d.picks.length - 1]);
    if (nothing.ptr !== null || nothing.cell !== null) failures.push(`a click on nothing picked ${JSON.stringify(nothing)}`);
    const centre = [box.x + box.width / 2, box.y + box.height / 2];
    await page.mouse.move(centre[0], centre[1]);
    await page.mouse.down();
    await page.mouse.move(centre[0] + 60, centre[1] + 20, { steps: 6 });
    await page.mouse.up();
    await page.waitForTimeout(200);
    if (await page.evaluate((n) => window.room3d.picks.length !== n + 1, before)) failures.push("a drag picked");
    // Its box's size, then unmounted
    const sizes = [await page.evaluate(() => [window.room3d.handle.canvas.width, window.room3d.handle.canvas.height])];
    await page.setViewportSize({ width: 800, height: 500 });
    await page.waitForTimeout(300);
    sizes.push(await page.evaluate(() => [window.room3d.handle.canvas.width, window.room3d.handle.canvas.height]));
    if (!same(sizes[1], [800 - 270, 500])) failures.push(`the canvas didn't follow its box: ${JSON.stringify(sizes)}`);
    const freed = await page.evaluate(async () => {
      const gl = window.room3d.handle.renderer.getContext();
      window.room3d.unmount();
      await new Promise((r) => setTimeout(r, 100));
      return { lost: gl.isContextLost(), canvases: document.querySelectorAll("canvas").length };
    });
    if (!freed.lost || freed.canvases) failures.push(`unmounted, its context isn't freed: ${JSON.stringify(freed)}`);
    lines.push(`  the canvas ${sizes.map((s) => s.join(" x ")).join(", then ")}; unmounted: context lost ${freed.lost}`);
    await page.close();

    // makerkit itself in Pyodide
    if (args.pyodide) {
      const py = await open(browser, port, "pyodide=/pyodide/&dist=/dist/&project=rooms.json&scene=0", failures);
      const { times, mine } = await py.evaluate(() => ({ times: window.room3d.times, mine: window.room3d.signature() }));
      if (mine !== signature) failures.push("the rooms sample's preview in Pyodide isn't the command line's");
      if (!times.jsnull) failures.push("JavaScript's null for no room isn't taken as None");
      const ms = (v) => `${Math.round(v)} ms`;
      const steps = (t) => Object.entries(t).map(([k, v]) => `${k} ${v.toFixed(1)}`).join(", ");
      lines.push(`  Pyodide: its start ${ms(times.pyodide)}, makerkit's load ${ms(times.load)}; the rooms sample's ` +
                 `scene: the first call ${ms(times.first)} (${steps(times.first_python)}), again ${ms(times.again)} ` +
                 `(${steps(times.again_python)}), cached ${times.cached.toFixed(1)} ms; each room alone ` +
                 `${times.rooms.map((t) => t.toFixed(0)).join(", ")} ms; ${mine === signature ? "the same answer as " +
                 "the command line's" : "NOT the command line's answer"}`);
      if (shots) await py.screenshot({ path: path.join(shots, "pyodide-rooms-0.png") });
      await py.close();
    }
  } finally {
    await browser.close();
    server.kill();
  }
  console.log("room3d:\n" + lines.join("\n"));
  if (failures.length) {
    console.log("FAILED:\n  " + failures.join("\n  "));
    process.exit(1);
  }
  console.log("room3d: all good");
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
