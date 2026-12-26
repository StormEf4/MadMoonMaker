#!/usr/bin/env node
// The editor's headless test (maker/web/editor/README.md, "Testing"): the page's folder made (make-page.py, the editor
// in dist/editor/), served from a local http.server with a local copy of Pyodide (the editor's own version: its pinned
// hash is checked against the copy first), and played in headless Chromium:
// - the editor loads, makerkit in its worker; an app call (appinfo.info) answers;
// - every sample opens (New, then the sample) and its tree shows every part of it (each scene, room, place, item,
//   talk, person, card, cutscene, message and flag), each part's view shows without an error, and its check in the
//   editor is CPython's (python3 -m makerkit's api.check), every diagnostic with its place;
// - a field edited through its form changes the project, and the check runs again; Ctrl+Z and Ctrl+Shift+Z undo and
//   redo it;
// - a mistake put in (typed in a form, and one put in the store deep in a room's things) shows in Problems, and its
//   click goes to its view and marks its field;
// - the meter shows each room the check measured;
// - the ROM is chosen once: a reload keeps it;
// - a build in the editor makes the same patch, byte for byte, as `python3 -m makerkit build` on the same project, for
//   every sample the command line builds, and saves the ROM for an emulator beside it;
// - Save writes a project opened and unchanged as its very file, and an edited one as a file that opens to the same
//   project (key for key) and saves again to the same bytes;
// - the autosave survives a reload;
// - and every tests/<part>.js there is (each exports an async function taking {page, base, ...}), round 2's parts'.
// It prints the times: Pyodide's start and makerkit's load in the worker, each sample's check, each build.
//
// Usage: node maker/web/editor/test-editor.js --rom YOUR_ROM.z64 --pyodide PYODIDE_DIR [--out maker/out] [--work DIR]
//        [--parts none|people,map] (which tests/<part>.js to run after its own steps: all of them when it isn't given;
//        dev/run.js runs one alone, so the parts can be run beside its own steps)
//   PYODIDE_DIR: the npm package of the editor's Pyodide version (its pyodide.mjs, .wasm and stdlib), unpacked.
//   Playwright and its Chromium must be installed already (require("playwright")).
"use strict";
const { chromium } = require("playwright");
const { execFileSync, spawn } = require("child_process");
const crypto = require("crypto");
const fs = require("fs");
const net = require("net");
const os = require("os");
const path = require("path");

const EDITOR = __dirname;
const MAKER = path.resolve(EDITOR, "..", "..");
const args = {};
for (let i = 2; i < process.argv.length; i += 2) args[process.argv[i].replace(/^--/, "")] = process.argv[i + 1];
if (!args.rom || !args.pyodide) {
  console.error("usage: node maker/web/editor/test-editor.js --rom YOUR_ROM.z64 --pyodide PYODIDE_DIR [--out DIR] " +
                "[--work DIR]");
  process.exit(2);
}
const out = path.resolve(args.out || path.join(MAKER, "out"));
const work = args.work ? path.resolve(args.work) : fs.mkdtempSync(path.join(os.tmpdir(), "maker-editor-"));
const serve = path.join(work, "serve");
const dist = path.join(serve, "dist");
const cli = path.join(work, "cli");
const saved = path.join(work, "saved");

const PY_CHECK = String.raw`
import json, sys
from makerkit import api
r = api.check(open(sys.argv[1]).read(), open(sys.argv[2]).read())
print(json.dumps({k: r.get(k) for k in ("ok", "error", "diagnostics", "measures")}, sort_keys=True))
`;

function freePort() {
  return new Promise((resolve) => {
    const s = net.createServer();
    s.listen(0, "127.0.0.1", () => {
      const { port } = s.address();
      s.close(() => resolve(port));
    });
  });
}

const sorted = (v) => JSON.stringify(v, (k, x) => (x && typeof x === "object" && !Array.isArray(x) ?
  Object.fromEntries(Object.keys(x).sort().map((key) => [key, x[key]])) : x));

// Every part of a project the tree shows, by its data-tree mark: each thing's pointer (a flag's, its place in the list)
function parts(p) {
  const want = [];
  const esc = (k) => String(k).replace(/~/g, "~0").replace(/\//g, "~1");
  (p.scenes || []).forEach((s, i) => {
    want.push(`/scenes/${i}`);
    (s.rooms || []).forEach((r, j) => {
      want.push(`/scenes/${i}/rooms/${j}`);
      (r.put || []).forEach((t, n) => t && t.kind === "person" && want.push(`/scenes/${i}/rooms/${j}/put/${n}`));
    });
  });
  (p.places || []).forEach((_, i) => want.push(`/places/${i}`));
  (p.items || []).forEach((_, i) => want.push(`/items/${i}`));
  for (const k of Object.keys(p.talks || {})) want.push(`/talks/${esc(k)}`);
  for (const k of Object.keys(p.cards || {})) want.push(`/cards/${esc(k)}`);
  (p.cutscenes || []).forEach((_, i) => want.push(`/cutscenes/${i}`));
  for (const k of Object.keys(p.text || {})) want.push(`/text/${esc(k)}`);
  (p.flags || []).forEach((_, i) => want.push(`/flags/${i}`));
  return want;
}

async function main() {
  // The editor's pinned Pyodide is the local copy's version
  const worker = fs.readFileSync(path.join(EDITOR, "src", "kit", "worker.js"), "utf8");
  const pinned = /PYODIDE_SHA384 = "([^"]+)"/.exec(worker)[1];
  const local = crypto.createHash("sha384").update(fs.readFileSync(path.join(args.pyodide, "pyodide.mjs")))
    .digest("base64");
  if (pinned !== local) {
    throw new Error(`${args.pyodide}/pyodide.mjs isn't the editor's pinned Pyodide (its SHA-384 ${local}, the ` +
                    `editor's ${pinned})`);
  }
  fs.rmSync(serve, { recursive: true, force: true });
  for (const d of [cli, saved]) fs.mkdirSync(d, { recursive: true });
  execFileSync("python3", [path.join(MAKER, "web", "make-page.py"), "--out", out, "--dist", dist], { stdio: "inherit" });
  fs.symlinkSync(path.resolve(args.pyodide), path.join(serve, "pyodide"));
  const samples = JSON.parse(fs.readFileSync(path.join(dist, "samples.json"), "utf8"));
  const manifest = path.join(out, "runtime.json");
  const texts = {}, cliBuilt = {}, cliMs = {}, cliCheck = {};
  for (const s of samples) {
    const file = path.join(dist, "samples", s.file);
    texts[s.file] = fs.readFileSync(file, "utf8");
    const t = Date.now();
    try {
      execFileSync("python3", ["-m", "makerkit", "build", path.resolve(args.rom), file, "--runtime", manifest, "-o",
                               path.join(cli, s.file + ".bps")], { cwd: MAKER, stdio: ["ignore", "ignore", "pipe"] });
      cliBuilt[s.file] = true;
    } catch (e) {
      cliBuilt[s.file] = false;
    }
    cliMs[s.file] = Date.now() - t;
    cliCheck[s.file] = JSON.parse(execFileSync("python3", ["-c", PY_CHECK, file, manifest], { cwd: MAKER,
                                                                                               encoding: "utf8" }));
  }

  const port = await freePort();
  const server = spawn("python3", ["-m", "http.server", String(port), "--bind", "127.0.0.1", "--directory", serve],
                       { stdio: "ignore" });
  // (WebGL 2 for the emulator, tests/play.js's: headless Chromium has it by SwiftShader)
  const browser = await chromium.launch({ args: ["--use-gl=angle", "--use-angle=swiftshader",
                                                 "--enable-unsafe-swiftshader"] });
  const failures = [];
  const lines = [];
  const fail = (what) => failures.push(what);
  const base = `http://127.0.0.1:${port}/dist/editor/`;
  // (its own steps, and the parts' tests as they were written, in advanced mode; simpleUrl is the maker's simple mode,
  // EASY.md)
  // (the opening left out of both; `openUrl` is simple mode with it, as a maker meets it: tests/opening.js)
  const url = base + "index.html?pyodide=/pyodide/&pickers=0&opening=0&mode=advanced";
  const simpleUrl = base + "index.html?pyodide=/pyodide/&pickers=0&opening=0&mode=simple";
  const openUrl = base + "index.html?pyodide=/pyodide/&pickers=0&mode=simple";
  try {
    const context = await browser.newContext({ acceptDownloads: true, viewport: { width: 1440, height: 900 } });
    const page = await context.newPage();
    page.on("pageerror", (e) => fail("the page: " + e.message));
    page.on("dialog", (d) => d.accept());  // (New and Open ask before they put an edited project away)
    page.on("console", (m) => m.type() === "error" && !/Failed to load resource/.test(m.text()) &&
      fail("the console: " + m.text().slice(0, 300)));
    const ed = (fn, arg) => page.evaluate(fn, arg);
    const waitFor = async (test, what, ms = 60000, arg = null) => {
      try {
        await page.waitForFunction(test, arg, { timeout: ms, polling: 50 });
      } catch (e) {
        throw new Error(what + ": not within " + ms / 1000 + " s");
      }
    };
    const open = async () => {
      for (let i = 0; ; i++) {  // (the server's start)
        try {
          await page.goto(url);
          break;
        } catch (e) {
          if (i > 50) throw e;
          await new Promise((r) => setTimeout(r, 100));
        }
      }
      await waitFor(() => window.editor && (window.editor.ready || window.editor.error), "the editor's start", 30000);
      const err = await ed(() => window.editor.error);
      if (err) throw new Error("the editor didn't start: " + err);
      await waitFor(() => window.editor.status.state !== "loading", "makerkit's load", 180000);
      const st = await ed(() => window.editor.status);
      if (st.state !== "ready") throw new Error("makerkit didn't load: " + st.error);
      return st;
    };
    // The check of the project in the store, done (not a stale one, nor one waiting)
    const checked = (what) => waitFor(() => {
      const c = window.editor.checks;
      return c.result && c.project === window.editor.store.project && !c.running && !c.waiting;
    }, "the check of " + what, 120000);
    const choose = async (file) => {
      await page.click("#new-menu");
      await page.click(`[data-item="${file}"]`);
      await waitFor((f) => window.editor.store.name === f, "opening " + file, 10000, file);
      await checked(file);
    };

    // The editor, makerkit in its worker, and an app call
    let t = Date.now();
    const st = await open();
    lines.push(`  the editor's start: Pyodide ${(st.info.times.pyodide / 1000).toFixed(2)} s, makerkit's load ` +
               `${(st.info.times.load / 1000).toFixed(2)} s (in the worker), ready ${((Date.now() - t) / 1000)
                 .toFixed(2)} s after the page's load began`);
    const info = await ed(() => window.editor.kit.call("appinfo.info"));
    if (info.runtime !== st.info.runtime || info.format !== "maker-2") fail("appinfo.info: " + JSON.stringify(info));
    const refused = await ed(() => window.editor.kit.call("api.build").then(() => "answered", (e) => e.message));
    if (!/APP_CALLS/.test(refused)) fail("a call that isn't an app call: " + refused);

    // Every sample: its tree, each part's view, and its check (CPython's)
    for (const s of samples) {
      t = Date.now();
      await choose(s.file);
      const ms = await ed(() => window.editor.checks.ms);
      const project = JSON.parse(texts[s.file]);
      const want = parts(project);
      const shown = await ed(() => [...document.querySelectorAll("[data-tree]")].map((e) => e.dataset.tree));
      const missing = want.filter((p) => !shown.includes(p));
      if (missing.length) fail(`${s.file}: the tree doesn't show ${missing.join(", ")}`);
      if (!await ed((p) => JSON.stringify(window.editor.store.project) === p, JSON.stringify(project))) {
        fail(`${s.file}: the project in the store isn't its file's`);
      }
      const mine = await ed(() => {
        const r = window.editor.checks.result;
        return { ok: r.ok, error: r.error, diagnostics: r.diagnostics, measures: r.measures };
      });
      if (sorted(mine) !== sorted(cliCheck[s.file])) fail(`${s.file}: its check in the editor isn't CPython's`);
      let views = 0;
      for (const p of want) {
        await page.click(`[data-tree="${p}"] .t-go`);
        const ok = await ed(() => !!document.querySelector(".view-body [data-ptr]"));
        if (!ok) fail(`${s.file}: ${p}'s view shows nothing`);
        views++;
      }
      const d = cliCheck[s.file].diagnostics;
      lines.push(`  ${s.file}: opened and checked in ${((Date.now() - t) / 1000).toFixed(2)} s (the check ${Math.round(ms)}` +
                 ` ms, ${d.length} diagnostics, CPython's), ${want.length} parts in the tree, ${views} views shown`);
    }

    // A field edited through its form; the check again; undo and redo with the keys
    await choose("core.json");
    await page.click('[data-tree="/scenes/0/rooms/0"] .t-go');
    const height = '[data-ptr="/scenes/0/rooms/0/height"] input';
    let count = await ed(() => window.editor.checks.count);
    await page.fill(height, "250");
    if (await ed(() => window.editor.store.project.scenes[0].rooms[0].height) !== 250) fail("the edit didn't reach the project");
    await waitFor((n) => window.editor.checks.count > n, "the check after an edit", 60000, count);
    await checked("the edit");
    await page.locator(height).blur();
    await page.keyboard.press("Control+z");
    const undone = await ed(() => window.editor.store.project.scenes[0].rooms[0].height);
    await page.keyboard.press("Control+Shift+z");
    const redone = await ed(() => window.editor.store.project.scenes[0].rooms[0].height);
    const input = await page.inputValue(height);
    if (undone !== 260 || redone !== 250 || input !== "250") {
      fail(`undo and redo: ${undone} then ${redone} (the field ${input}), not 260 then 250`);
    }
    await page.click("#undo");
    if (await ed(() => window.editor.store.project.scenes[0].rooms[0].height) !== 260) fail("the Undo button");
    lines.push("  a field edited (core.json, room entry's height), checked again; undone and redone (keys, buttons)");

    // Mistakes: one typed, one put in deep; each in Problems, and its click goes to it and marks the field
    await page.fill(height, "99999");
    await checked("a mistake");
    for (const [what, ptr] of [["typed", "/scenes/0/rooms/0/height"], ["put in", "/scenes/0/rooms/1/put/0/pos"]]) {
      if (what === "put in") {
        await ed(() => window.editor.store.set("/scenes/0/rooms/1/put/0/pos", [1, 2], "a mistake"));
        await checked("a mistake put in");
        await page.click('[data-tree=""] .t-go');
      } else await page.click('[data-tree="/places/0"] .t-go');
      await page.click('[data-tab="problems"]');
      const row = `.p-row button[data-path="${ptr}"]`;
      if (!await page.$(row)) {
        fail(`the mistake ${what} (${ptr}) isn't in Problems`);
        continue;
      }
      await page.click(row);
      await waitFor((p) => window.editor.marked === p, `the field of the mistake ${what}, marked`, 5000, ptr)
        .catch((e) => fail(e.message + ` (marked: ${"?"})`));
      const where = await ed(() => ({ hash: decodeURI(location.hash), marked: window.editor.marked,
                                      cls: (document.querySelector(".marked") || {}).className || "" }));
      if (where.hash !== "#" + ptr.split("/").slice(0, 5).join("/")) fail(`the mistake ${what}: shown at ${where.hash}`);
      lines.push(`  the mistake ${what} (${ptr}): in Problems; its click shows ${where.hash} and marks ${where.marked}`);
    }

    // A key the format doesn't know: shown, read-only, with a warning, and kept; a variant switched; a kind changed
    await ed(() => window.editor.store.set("/scenes/0/rooms/0/colour", [1, 2, 3], "a key of its own"));
    await page.click('[data-tree="/scenes/0/rooms/0"] .t-go');
    if (!await page.$('.f-row.unknown[data-ptr="/scenes/0/rooms/0/colour"]')) fail("a key the format doesn't know: not shown");
    await page.click('[data-tree=""] .t-go');
    await page.selectOption('[data-ptr="/start"] select >> nth=0', { label: "Back out the way Link came in" });
    if (await ed(() => window.editor.store.project.start) !== "back") fail("the start's variant wasn't switched");
    await page.click('[data-tree="/scenes/0/rooms/1"] .t-go');
    const toggle = '[data-ptr="/scenes/0/rooms/1/put/0"] > .f-sec-head .f-toggle';
    if (await page.getAttribute(toggle, "aria-expanded") !== "true") await page.click(toggle);
    await page.selectOption('[data-ptr="/scenes/0/rooms/1/put/0/kind"] select', "pickup");
    const kinded = await ed(() => window.editor.store.project.scenes[0].rooms[1].put[0]);
    if (kinded.kind !== "pickup" || "motion" in kinded) fail("a thing's kind changed: " + JSON.stringify(kinded));
    if (await ed(() => window.editor.store.project.scenes[0].rooms[0].colour.join()) !== "1,2,3") {
      fail("a key the format doesn't know wasn't kept");
    }
    lines.push(`  a key the format doesn't know shown read-only and kept; the start switched to "back"; a thing's kind ` +
               `changed to a pickup: ${JSON.stringify(kinded)}`);
    for (let n = 0; n < 3; n++) await ed(() => window.editor.store.undo());

    // A change while a check runs: that check's answer is stale, dropped, and the next one is the project's
    await choose("rooms.json");
    const dropped = await ed(() => window.editor.checks.dropped);
    await ed(() => window.editor.store.set("/about", "one"));
    await waitFor(() => window.editor.checks.running, "a check running", 10000);
    await ed(() => window.editor.store.set("/about", "two"));
    await checked("a change while a check ran");
    const stale = await ed((n) => ({ dropped: window.editor.checks.dropped - n, about: window.editor.checks.project.about }),
                           dropped);
    if (stale.dropped < 1 || stale.about !== "two") fail("a stale check: " + JSON.stringify(stale));
    lines.push(`  a change while a check ran: its answer dropped (${stale.dropped}), the next check the project's`);
    await choose("core.json");

    // The meter: each room the check measured
    await page.click('[data-tab="meter"]');
    const rooms = await ed(() => (window.editor.checks.result.measures.scenes || []).reduce((n, s) =>
      n + (s.rooms || []).length, 0));
    const bars = await ed(() => document.querySelectorAll(".m-room").length);
    if (!rooms || bars !== rooms) fail(`the meter shows ${bars} rooms, not ${rooms}`);
    lines.push(`  the meter: ${bars} rooms, each its heap and objects`);

    // The ROM, chosen once; a reload keeps it
    await ed(() => {
      window.editor.rom.state = "none";
    });
    await page.setInputFiles("#rom-file", path.join(out, "runtime.json"));
    await waitFor(() => window.editor.rom.state === "bad", "a file that isn't the ROM refused", 60000);
    t = Date.now();
    await ed(() => {
      window.editor.rom.state = "none";
    });
    await page.setInputFiles("#rom-file", path.resolve(args.rom));
    await waitFor(() => window.editor.rom.state === "ok" || window.editor.rom.state === "bad", "the ROM's check", 120000);
    if (await ed(() => window.editor.rom.state) !== "ok") throw new Error("the editor refused the ROM");
    const romMs = Date.now() - t;
    await page.reload();
    await open();
    await waitFor(() => window.editor.rom.state === "ok" || window.editor.rom.state === "bad", "the ROM kept", 120000);
    if (await ed(() => window.editor.rom.state) !== "ok") fail("the ROM wasn't kept through a reload");
    lines.push(`  the ROM: refused a file that isn't it, took the ROM in ${(romMs / 1000).toFixed(2)} s, kept it through ` +
               "a reload");

    // Builds: the same patch as the command line's
    for (const s of samples) {
      await choose(s.file);
      const ok = await ed(() => window.editor.checks.result.ok);
      if (!cliBuilt[s.file]) {
        if (ok) fail(`${s.file}: the command line can't build it, but the editor's check passes it`);
        if (await page.isEnabled("#build")) fail(`${s.file}: Build offered after its check failed`);
        lines.push(`  ${s.file}: not built, as the command line refuses it`);
        continue;
      }
      if (!await page.isEnabled("#build")) {
        fail(`${s.file}: Build isn't offered`);
        continue;
      }
      const [bps] = await Promise.all([page.waitForEvent("download", { timeout: 180000 }), page.click("#build")]);
      const b = await ed(() => window.editor.rom.last);
      const [z64] = await Promise.all([page.waitForEvent("download"), page.click("#save-rom")]);
      const downloads = [bps, z64];
      if (!b || !b.ok || !bps.suggestedFilename().endsWith(".bps") || !z64.suggestedFilename().endsWith(".z64")) {
        fail(`${s.file}: its build: ${b && b.error} (${downloads.map((d) => d.suggestedFilename())})`);
        continue;
      }
      const file = path.join(saved, s.file + ".bps");
      await bps.saveAs(file);
      await z64.delete();
      const same = Buffer.compare(fs.readFileSync(file), fs.readFileSync(path.join(cli, s.file + ".bps"))) === 0;
      if (!same) fail(`${s.file}: the editor's patch isn't the command line's`);
      lines.push(`  ${s.file}: built in ${(b.ms / 1000).toFixed(2)} s in the editor (the command line's ` +
                 `${(cliMs[s.file] / 1000).toFixed(2)} s), its patch ${b.sizes.patch} bytes, ` +
                 `${same ? "the same as the command line's" : "NOT the command line's"}; ${z64.suggestedFilename()} saved too`);
    }

    // Save and Open: a project opened and saved unchanged is its file; an edited one opens to the same project
    const saveText = async (what) => {
      const [d] = await Promise.all([page.waitForEvent("download", { timeout: 20000 }).catch(async (e) => {
        if (process.env.SHOTS) await page.screenshot({ path: path.join(process.env.SHOTS, "save-failed.png") });
        throw new Error(`${what}: no file saved (${await ed(() => JSON.stringify({ name: window.editor.store.name,
          saves: window.editor.files.saves.length, toasts: [...document.querySelectorAll(".toast")].map((t) =>
            t.textContent) }))})`);
      }), page.click("#save")]);
      const f = path.join(saved, "save-" + Date.now() + "-" + d.suggestedFilename());
      await d.saveAs(f);
      return [f, fs.readFileSync(f, "utf8")];
    };
    for (const [n, s] of samples.entries()) {
      if (n % 3 === 0) {  // (Chromium holds back a page's eleventh download in a few seconds: a new page every nine)
        await page.reload();
        await open();
      }
      await page.setInputFiles("#open-file", path.join(dist, "samples", s.file));
      await waitFor((f) => window.editor.store.name === f, "opening " + s.file, 10000, s.file);
      const [, first] = await saveText(s.file + ", unchanged");
      if (first !== texts[s.file]) fail(`${s.file}: saved unchanged, it isn't its file`);
      await ed(() => window.editor.store.set("/about", "Saved by the editor's test: ünïcödé, \"quotes\", a/b~c"));
      const project = await ed(() => JSON.stringify(window.editor.store.project));
      const [f2, second] = await saveText(s.file + ", edited");
      if (JSON.stringify(JSON.parse(second)) !== project) fail(`${s.file}: saved edited, it isn't the project`);
      await page.setInputFiles("#open-file", f2);
      await waitFor((n) => window.editor.store.name === n, "opening the saved file", 10000, path.basename(f2));
      if (await ed(() => JSON.stringify(window.editor.store.project)) !== project) {
        fail(`${s.file}: the saved file opens to another project`);
      }
      await ed(() => window.editor.store.set("/name", window.editor.store.project.name));  // (changed, the same)
      const [, third] = await saveText(s.file + ", opened again");
      if (third !== second) fail(`${s.file}: saved again, it isn't the same bytes`);
    }
    lines.push(`  save and open: ${samples.length} samples saved unchanged as their files byte for byte, and edited, ` +
               "opened again to the same project, saved again to the same bytes");

    // The autosave survives a reload
    await choose("people.json");
    await ed(() => window.editor.store.set("/about", "autosaved " + 42));
    const before = await ed(() => JSON.stringify(window.editor.store.project));
    t = Date.now();
    await waitFor((t0) => window.editor.files.autosaved > t0, "the autosave", 10000, t - 1);
    await page.reload();
    await open();
    if (await ed(() => JSON.stringify(window.editor.store.project)) !== before) fail("the autosave didn't survive a reload");
    else lines.push("  the autosave: an edit kept through a reload");

    // The parts' tests
    const dir = path.join(EDITOR, "tests");
    const chosen = args.parts && args.parts.split(",").map((n) => n + ".js");
    for (const f of fs.readdirSync(dir).filter((n) => n.endsWith(".js") && (!chosen || chosen.includes(n))).sort()) {
      t = Date.now();
      try {
        if (!page.url().includes("mode=advanced")) await open();  // (a test of simple mode left the page there)
        await require(path.join(dir, f))({ page, base, url, simpleUrl, openUrl, browser, context, work,
                                           rom: path.resolve(args.rom), out, dist, editor: ed, waitFor });
        lines.push(`  tests/${f}: passed in ${((Date.now() - t) / 1000).toFixed(2)} s`);
      } catch (e) {
        fail(`tests/${f}: ${e.message}`);
      }
    }
  } catch (e) {
    fail(e.message.split("\n")[0]);
  } finally {
    await browser.close();
    server.kill();
  }
  console.log("The editor (headless Chromium):");
  for (const line of lines) console.log(line);
  if (failures.length) {
    for (const f of failures) console.error("FAIL: " + f);
    process.exit(1);
  }
  console.log("The editor: every sample opened, shown and checked as CPython checks it, edited, undone and redone, its " +
              "mistakes shown where they are, built the same as the command line, saved and opened exactly, autosaved");
}

main().catch((e) => {
  console.error("FAIL: " + e.message);
  process.exit(1);
});
