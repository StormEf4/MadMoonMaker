#!/usr/bin/env node
// The player's page's headless test (maker/README.md, "Testing"): the page's folder made (make-page.py, with the
// emulator: maker/web/emulator.py), served from a local http.server, and played in headless Chromium:
// - a file that isn't the game refused, the player's ROM taken (and in the other byte order, .v64, taken alike);
// - the core sample's patch (the command line's: python3 -m makerkit build ... --rom) refused when damaged, then
//   applied in the page: its game file, saved, is the command line's ROM byte for byte;
// - Play here: the emulator's host page boots the game (its frames go on, RDRAM found), Start again, Stop playing;
// - the page opened again keeps the ROM chosen before (this browser's store, the editor's);
// - a dungeon with Majora's Mask's own walls is filled from the player's ROM, byte for byte the command line's;
// - with your Ocarina of Time too (--oot, or MOD_OOT_ROM: US 1.0), a dungeon with its models (tests/ocarina.json): the
//   page asks for that game, plays without it (a game file the patch's alone), refuses another in its place, and with it
//   its game file is the command line's filled one byte for byte; a dungeon with none of them never asks;
// - no page errors, in the page or the emulator's.
// It prints the times: the ROM's check, the patch applied, the emulator's start and its frames a second.
//
// Usage: node maker/web/test-play-page.js --rom YOUR_ROM.z64 [--oot YOUR_OOT_ROM.z64] [--out maker/out] [--work DIR]
//   Playwright and its Chromium must be installed already (require("playwright")). The emulator's two npm packages are
//   fetched once into maker/web/.cache/ (emulator.py), so the first run needs registry.npmjs.org.
"use strict";
const { chromium } = require("playwright");
const { execFileSync, spawn } = require("child_process");
const fs = require("fs");
const net = require("net");
const os = require("os");
const path = require("path");

const MAKER = path.resolve(__dirname, "..");
const args = {};
for (let i = 2; i < process.argv.length; i += 2) args[process.argv[i].replace(/^--/, "")] = process.argv[i + 1];
if (!args.rom) {
  console.error("usage: node maker/web/test-play-page.js --rom YOUR_ROM.z64 [--out DIR] [--work DIR]");
  process.exit(2);
}
const OOT = args.oot || process.env.MOD_OOT_ROM;
const out = path.resolve(args.out || path.join(MAKER, "out"));
const work = args.work ? path.resolve(args.work) : fs.mkdtempSync(path.join(os.tmpdir(), "maker-play-page-"));
const serve = path.join(work, "serve");
const dist = path.join(serve, "dist");
const cli = path.join(work, "cli");
// Headless Chromium's WebGL 2, which the emulator needs: SwiftShader's
const FLAGS = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"];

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
    await page.waitForFunction(test, arg, { timeout: ms, polling: 100 });
  } catch (e) {
    throw new Error(what + ": not within " + ms / 1000 + " s (" + e.message.split("\n")[0] + ")");
  }
}

// The step's state and words (the page's three steps: copy, dungeon, play)
const step = (page, id) => page.evaluate((s) => {
  const li = document.querySelector(`li[data-step="${s}"]`);
  return li ? { state: li.dataset.state, words: li.querySelector("p").textContent } : null;
}, id);

// A step done with the file named, and shown: [which, its name] checked (ok or bad); a patch's name, its game
// made (or the patch refused)
const checked = ([which, name]) => window.playerPage[which].name === name &&
  ["ok", "bad"].includes(window.playerPage[which].state) &&
  document.querySelector(`li[data-step="${which}"]`).dataset.state === window.playerPage[which].state;
const made = (name) => {
  const p = window.playerPage;
  const shown = (id, state) => document.querySelector(`li[data-step="${id}"]`).dataset.state === state;
  return p.dungeon.name === name && (p.dungeon.state === "bad" ? shown("dungeon", "bad") :
    p.game.state === "ok" && shown("play", "ok"));
};

async function main() {
  const t0 = Date.now();
  fs.rmSync(serve, { recursive: true, force: true });
  fs.rmSync(cli, { recursive: true, force: true });
  fs.mkdirSync(cli, { recursive: true });
  execFileSync("python3", [path.join(__dirname, "make-page.py"), "--out", out, "--dist", dist], { stdio: "inherit" });
  const bps = path.join(cli, "core.bps");
  const want = path.join(cli, "core.z64");
  execFileSync("python3", ["-m", "makerkit", "build", path.resolve(args.rom), path.join(MAKER, "projects", "core.json"),
                           "--runtime", path.join(out, "runtime.json"), "-o", bps, "--rom", want],
               { cwd: MAKER, stdio: ["ignore", "ignore", "inherit"] });
  const filled = path.join(cli, "ocarina.z64");
  const damaged = path.join(cli, "damaged.bps");
  const patch = fs.readFileSync(bps);
  patch[patch.length >> 1] ^= 0x5a;
  fs.writeFileSync(damaged, patch);
  const v64 = path.join(cli, "copy.v64");  // (the ROM in the other byte order: each 16-bit word swapped)
  const rom = fs.readFileSync(path.resolve(args.rom));
  for (let i = 0; i + 1 < rom.length; i += 2) [rom[i], rom[i + 1]] = [rom[i + 1], rom[i]];
  fs.writeFileSync(v64, rom);

  const port = await freePort();
  const server = spawn("python3", ["-m", "http.server", String(port), "--bind", "127.0.0.1", "--directory", serve],
                       { stdio: "ignore" });
  const browser = await chromium.launch({ args: FLAGS });
  const failures = [];
  const lines = [];
  try {
    const context = await browser.newContext({ acceptDownloads: true, viewport: { width: 1280, height: 800 } });
    const page = await context.newPage();
    page.on("pageerror", (e) => failures.push("the page: " + e.message));
    page.on("console", (m) => {
      if (m.type() === "error" && !/Failed to load resource/.test(m.text())) failures.push("the console: " + m.text());
    });
    const outside = [];
    page.on("request", (r) => {
      const u = r.url();
      if (!u.startsWith(`http://127.0.0.1:${port}/`) && !u.startsWith("blob:") && !u.startsWith("data:")) outside.push(u);
    });
    const url = `http://127.0.0.1:${port}/dist/play/index.html`;
    for (let i = 0; ; i++) {  // (the server's start)
      try {
        await page.goto(url);
        break;
      } catch (e) {
        if (i > 50) throw e;
        await new Promise((r) => setTimeout(r, 100));
      }
    }
    await waitFor(page, () => window.playerPage && document.querySelector('li[data-step="copy"]'), "the page's load",
                  30000);

    // A file that isn't the game, then the game in the other byte order, then the player's own .z64
    await page.setInputFiles("#pp-rom-file", path.join(out, "runtime.json"));
    await waitFor(page, checked, "a file that isn't the game", 30000, ["copy", "runtime.json"]);
    if ((await step(page, "copy")).state !== "bad") failures.push("runtime.json taken for the game");
    lines.push(`  runtime.json refused: "${(await step(page, "copy")).words}"`);
    await page.setInputFiles("#pp-rom-file", v64);
    await waitFor(page, checked, "the .v64's check", 60000, ["copy", "copy.v64"]);
    const swapped = await step(page, "copy");
    if (swapped.state !== "ok") failures.push("the ROM as a .v64 refused: " + swapped.words);
    let t = Date.now();
    await page.setInputFiles("#pp-rom-file", path.resolve(args.rom));
    await waitFor(page, checked, "the ROM's check", 60000, ["copy", path.basename(args.rom)]);
    const romMs = Date.now() - t;
    const copy = await step(page, "copy");
    if (copy.state !== "ok") throw new Error("the page refused the ROM: " + copy.words);
    if (await page.isEnabled("#pp-play")) failures.push("Play here offered before the dungeon was chosen");

    // A damaged patch: refused, nothing to play or save; then the real one
    await page.setInputFiles("#pp-bps-file", damaged);
    await waitFor(page, made, "the damaged patch", 60000, "damaged.bps");
    const bad = await step(page, "dungeon");
    if (bad.state !== "bad") failures.push("a damaged patch made a game");
    if (await page.isEnabled("#pp-play") || await page.isEnabled("#pp-save")) {
      failures.push("a damaged patch's game offered to play or save");
    }
    lines.push(`  a damaged patch (one byte changed) refused: "${bad.words}"`);
    await page.setInputFiles("#pp-bps-file", bps);
    await waitFor(page, made, "the patch applied", 60000, "core.bps");
    const game = await page.evaluate(() => ({ state: window.playerPage.game.state, ms: window.playerPage.game.ms,
                                              error: window.playerPage.dungeon.error }));
    if (game.state !== "ok") throw new Error("the page couldn't apply the patch: " + game.error);

    // Save as a ROM: the command line's, byte for byte
    const [download] = await Promise.all([page.waitForEvent("download"), page.click("#pp-save")]);
    const saved = path.join(cli, "page.z64");
    await download.saveAs(saved);
    const same = Buffer.compare(fs.readFileSync(saved), fs.readFileSync(want)) === 0;
    if (!same) failures.push("the page's game file isn't the command line's ROM");
    if (download.suggestedFilename() !== "core.z64") failures.push("the game file saved as " + download.suggestedFilename());
    lines.push(`  the core sample's patch (${patch.length} bytes) applied in ${Math.round(game.ms)} ms, every checksum ` +
               `checked; its game file ${same ? "the command line's ROM byte for byte" : "NOT the command line's ROM"}`);

    // Play here: the game boots in the emulator's host page, its frames go on; Start again; Stop playing
    t = Date.now();
    await page.click("#pp-play");
    await waitFor(page, () => window.playerPage.run.state !== "loading", "the game's start", 60000);
    const run = await page.evaluate(() => window.playerPage.run);
    if (run.state !== "running") throw new Error("the game didn't start: " + run.message);
    const startMs = Date.now() - t;
    const host = page.frameLocator("#pp-game");
    const frame = page.frame({ url: /emulator\/play\.html/ });
    const hostState = () => frame.evaluate(() => ({ frames: window.MakerHost.emuFrames, rdram: window.MakerHost.rdram,
                                                    state: window.MakerHost.state }));
    await frame.waitForFunction(() => window.MakerHost.emuFrames > 30, null, { timeout: 30000, polling: 100 });
    const a = await hostState();
    const ta = Date.now();
    await new Promise((r) => setTimeout(r, 2000));
    const b = await hostState();
    const fps = (b.frames - a.frames) / ((Date.now() - ta) / 1000);
    if (b.frames <= a.frames) failures.push(`the game's frames didn't go on (${a.frames}, then ${b.frames})`);
    await frame.waitForFunction(() => window.MakerHost.rdram, null, { timeout: 30000, polling: 200 })
      .catch(() => { throw new Error("the host page didn't find the game's RDRAM"); });
    const found = await hostState();
    if (await host.locator("canvas").count() < 1) failures.push("no game screen in the host page");
    // The pool's header, once in RDRAM as runtime.json says it starts (the runtime reads it in as the first scene is
    // entered, after the logo): Start again reboots the game, which clears it, then reads it in again
    const values = JSON.parse(fs.readFileSync(path.join(out, "runtime.json"), "utf8")).values;
    const be = (v, n) => Array.from({ length: n }, (_, i) => (v >>> (8 * (n - 1 - i))) & 0xFF);
    const header = [...be(values.MOD_MAKER_MAGIC, 4), ...be(values.MOD_MAKER_FORMAT, 2), 0, 0,
                    ...be(values.MOD_MAKER_RUNTIME_ID, 4)];
    let at = [];
    for (let i = 0; i < 60 && at.length !== 1; i++) {
      at = await frame.evaluate((h) => window.MakerHost.find(h), header);
      if (at.length !== 1) await page.waitForTimeout(500);
    }
    if (at.length !== 1) throw new Error("the pool's header isn't in RDRAM once: " + JSON.stringify(at));
    // The controls, changed over the game, which waits for it: another layout is what the card says and the game hears
    const card = () => page.evaluate(() => [...document.querySelectorAll("#pc-keys kbd")].slice(0, 5)
      .map((k) => k.dataset.id + " " + k.textContent.trim()).join(", "));
    const first = await card();
    if (first !== "up W, left A, down S, right D, a Space") failures.push("the controls' card says " + first);
    await page.click("#pc-change");
    await page.waitForSelector("#pp-controls .pc", { timeout: 5000 });
    await page.waitForTimeout(300);
    const waits = (await hostState()).frames;
    await page.click('#pp-controls [data-layout="mupen"]');
    await page.waitForTimeout(500);
    if ((await hostState()).frames !== waits) failures.push("the game went on behind the controls' panel");
    await page.click("#pp-controls-done");
    await waitFor(page, () => !document.getElementById("pp-controls") && document.activeElement.id === "pp-game",
                  "back in the game", 5000);
    const then = await card();
    if (then !== "up ↑, left ←, down ↓, right →, a Left Shift") failures.push("another layout chosen, the card says " + then);
    await page.keyboard.down("ArrowUp");
    await frame.waitForFunction(() => window.MakerHost.pad && window.MakerHost.pad.y === 85, null, { timeout: 5000 })
      .catch(() => failures.push("another layout chosen, the game doesn't hear its keys"));
    await page.keyboard.up("ArrowUp");
    t = Date.now();
    await page.click("#pp-restart");
    const word = (a) => window.MakerHost.read(a, 4).some((x) => x !== 0);
    let again = "";
    try {
      // (the host page's frames count from the reset: the emulator's own go on through it)
      await frame.waitForFunction(() => window.MakerHost.emuFrames < 40, null, { timeout: 5000, polling: 20 })
        .catch(() => failures.push("Start again: the host page's frames didn't count from the reset"));
      await frame.waitForFunction((a) => !window.MakerHost.read(a, 4).some((x) => x !== 0), at[0],
                                  { timeout: 15000, polling: 20 });
      const cleared = Date.now() - t;
      await frame.waitForFunction(word, at[0], { timeout: 30000, polling: 100 });
      again = `Start again rebooted it (the pool's header at 0x${at[0].toString(16)} cleared ${(cleared / 1000)
        .toFixed(1)} s after the press, read in again ${((Date.now() - t) / 1000).toFixed(1)} s after)`;
    } catch (e) {
      failures.push("Start again didn't reboot the game: " + e.message.split("\n")[0]);
    }
    await page.click("#pp-stop");
    await waitFor(page, () => !document.getElementById("pp-game") && document.querySelector('li[data-step="play"]'),
                  "Stop playing", 10000);
    lines.push(`  Play here: the game ran ${(startMs / 1000).toFixed(1)} s after the press, at about ${Math.round(fps)} ` +
               `frames a second; RDRAM found at the core's heap offset 0x${found.rdram.base.toString(16)}; ${again}; ` +
               "Stop playing back to the steps");

    // A dungeon with Ocarina of Time's models: its step comes, and goes with the next dungeon's file
    if (await step(page, "ocarina")) failures.push("Ocarina of Time asked for by a dungeon with nothing of it");
    const keep = async (name) => {
      const [d] = await Promise.all([page.waitForEvent("download"), page.click("#pp-save")]);
      await d.saveAs(path.join(cli, name));
      return fs.readFileSync(path.join(cli, name));
    };
    // A dungeon with Majora's Mask's own walls: put in from the game the page has, no other asked for
    {
      const project = JSON.parse(fs.readFileSync(path.join(MAKER, "projects", "rooms.json"), "utf8"));
      const list = JSON.parse(fs.readFileSync(path.join(MAKER, "makerkit", "mm_textures.json"), "utf8")).list;
      const walls = list.map((t) => t.id).filter((id) => /wall/.test(id)).slice(0, 3);
      project.scenes[0].rooms.forEach((r, i) => { if (r.cells) r.look = { ...(r.look || {}), wall: walls[i % walls.length] }; });
      const at = path.join(cli, "walls.json"), theirs = path.join(cli, "walls.z64");
      fs.writeFileSync(at, JSON.stringify(project));
      execFileSync("python3", ["-m", "makerkit", "build", path.resolve(args.rom), at, "--runtime",
        path.join(out, "runtime.json"), "-o", path.join(cli, "walls.bps"), "--rom", theirs],
                   { cwd: MAKER, stdio: ["ignore", "ignore", "inherit"] });
      await page.setInputFiles("#pp-bps-file", path.join(cli, "walls.bps"));
      await waitFor(page, made, "the dungeon of Majora's walls", 60000, "walls.bps");
      if (await step(page, "ocarina")) failures.push("Ocarina of Time asked for by Majora's own walls");
      const same = (await keep("page.z64")).compare(fs.readFileSync(theirs)) === 0;
      if (!same) failures.push("the page's game with Majora's walls isn't the command line's");
      lines.push(`  Majora's Mask's own walls (${walls.length}): its game file ` +
                 (same ? "the command line's byte for byte" : "NOT the command line's"));
    }
    if (OOT) {
      execFileSync("python3", ["-m", "makerkit", "build", path.resolve(args.rom), path.join(MAKER, "tests", "ocarina.json"),
        "--runtime", path.join(out, "runtime.json"), "--oot", path.resolve(OOT), "-o", path.join(cli, "ocarina.bps"),
        "--rom", filled], { cwd: MAKER, stdio: ["ignore", "ignore", "inherit"] });
      const theirs = (what, pick, ms = 60000) => waitFor(page, (w) => {
        const p = window.playerPage;
        return p.ocarina.state === w && p.game.state === "ok" &&
          document.querySelector('li[data-step="ocarina"]').dataset.state === w;
      }, what, ms, pick);
      await page.setInputFiles("#pp-bps-file", path.join(cli, "ocarina.bps"));
      await waitFor(page, made, "Ocarina's dungeon", 60000, "ocarina.bps");
      await theirs("Ocarina's step", "none", 10000);
      const asks = (await step(page, "ocarina")).words;
      const whole = fs.readFileSync(filled);
      const hollow = await keep("page.z64");
      if (hollow.length !== whole.length || !hollow.compare(whole)) failures.push("without Ocarina's ROM its models are in");
      if (args.shots) await page.screenshot({ path: path.join(args.shots, "play-page-ocarina.png"), fullPage: true });
      await page.setInputFiles("#pp-oot-file", path.resolve(args.rom));
      await theirs("Majora's Mask in Ocarina's place", "bad");
      const refused = (await step(page, "ocarina")).words;
      const t1 = Date.now();
      await page.setInputFiles("#pp-oot-file", path.resolve(OOT));
      await theirs("Ocarina's ROM", "ok");
      const same = (await keep("page.z64")).compare(whole) === 0;
      if (!same) failures.push("the page's filled game isn't the command line's");
      if (args.shots) await page.screenshot({ path: path.join(args.shots, "play-page-ocarina-in.png"), fullPage: true });
      lines.push(`  Ocarina of Time's things: asked for ("${asks}"); another game refused ("${refused}"); the right one ` +
                 `checked and put in ${((Date.now() - t1) / 1000).toFixed(1)} s after, its game file ` +
                 (same ? "the command line's byte for byte" : "NOT the command line's"));
      await page.setInputFiles("#pp-bps-file", bps);
      await waitFor(page, made, "the core dungeon again", 60000, "core.bps");
      if (await step(page, "ocarina")) failures.push("Ocarina's step still there for a dungeon with nothing of it");
    } else {
      lines.push("  Ocarina of Time's models: not tried (no --oot)");
    }

    // Opened again: the ROM chosen before is kept (this browser's store), the steps start there
    await page.reload();
    await waitFor(page, () => window.playerPage && window.playerPage.copy.state === "ok", "the kept ROM", 30000);
    if (!(await page.evaluate(() => window.playerPage.copy.kept))) failures.push("the kept ROM not said to be kept");
    if (OOT) await waitFor(page, () => window.playerPage.ocarina.state === "ok" && window.playerPage.ocarina.kept,
                           "the kept Ocarina ROM", 30000);
    lines.push(`  opened again: "${(await step(page, "copy")).words}"`);
    if (outside.length) failures.push("the page fetched from outside: " + outside.slice(0, 3).join(", "));
    console.log("The player's page (headless Chromium, WebGL 2 by SwiftShader):");
    console.log(`  the ROM checked in ${(romMs / 1000).toFixed(2)} s (its SHA-1); as a .v64 ` +
                (swapped.state === "ok" ? "taken alike" : "REFUSED"));
    for (const line of lines) console.log(line);
  } finally {
    await browser.close();
    server.kill();
    for (const f of [want, v64, filled, path.join(cli, "page.z64")]) fs.rmSync(f, { force: true });  // (whole games)
  }
  if (failures.length) {
    for (const f of failures) console.error("FAIL: " + f);
    process.exit(1);
  }
  console.log(`The player's page: the patch applied the same as the command line's, the game booted and played ` +
              `(${((Date.now() - t0) / 1000).toFixed(1)} s in all)`);
}

main().catch((e) => {
  console.error("FAIL: " + e.message);
  process.exit(1);
});
