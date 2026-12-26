#!/usr/bin/env node
// The build page's headless test (maker/README.md, "Testing"): the page's folder made (make-page.py), served from a
// local http.server with a local copy of Pyodide (the page's own version), and played in headless Chromium:
// - the kit's scene backend in the page: each sample's scenes with rooms on a grid translated (the kit's checks on) and
//   written as the game's bytes (scenekit.scene_files, with the manifest's names), the same bytes as CPython's (a
//   scene that can't be written alone, needing the rest of its project, failing alike in both);
// - a file that isn't the ROM refused, the player's ROM chosen;
// - every sample checked in the page (makerkit/api.py's check, the same answer as CPython's: every diagnostic with its
//   place, the meter's readings), each problem and each room's reading shown; and every sample the command line
//   builds (python3 -m makerkit build) built in the page, its patch saved and compared with the command line's byte
//   for byte; a sample the command line can't build refused by the page's check, its errors shown;
// - a broken project (a sample with mistakes put in) shown with each of its problems where it is, errors first.
// It prints the times: Pyodide's start, the load (makerkit and the kit's modules, runtime.bps, runtime.json), the grid
// scenes' translate and backend (in the page and in CPython), the ROM's check, and each sample's check and build.
//
// Usage: node maker/web/test-page.js --rom YOUR_ROM.z64 --pyodide PYODIDE_DIR [--out maker/out] [--work DIR]
//        [--oot YOUR_OOT_ROM.z64] (or MOD_OOT_ROM: a project with Ocarina of Time's models too)
//   PYODIDE_DIR: the npm package of the page's Pyodide version (its pyodide.js, .wasm and stdlib), unpacked.
//   Playwright and its Chromium must be installed already (require("playwright")).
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
args.oot = args.oot || process.env.MOD_OOT_ROM;
if (!args.rom || !args.pyodide) {
  console.error("usage: node maker/web/test-page.js --rom YOUR_ROM.z64 --pyodide PYODIDE_DIR [--out DIR] [--work DIR]");
  process.exit(2);
}
const out = path.resolve(args.out || path.join(MAKER, "out"));
const work = args.work ? path.resolve(args.work) : fs.mkdtempSync(path.join(os.tmpdir(), "maker-page-"));
const serve = path.join(work, "serve");
const dist = path.join(serve, "dist");
const cli = path.join(work, "cli");

// Python run alike in the page (Pyodide) and on the command line (CPython, from maker/), so their answers compare
const PY = String.raw`
import hashlib
import json
import time

from makerkit import api, rooms
import scenekit


def t_check(project_text, manifest_text):
    r = api.check(project_text, manifest_text)
    keep = ("ok", "error", "diagnostics", "measures", "pool", "files", "files_size", "messages", "records")
    return json.dumps({k: r.get(k) for k in keep}, sort_keys=True)


def t_grid(project_text, manifest_text):
    # Each scene with rooms on a grid, twice (the first in the process, then again): rooms.translate with the kit's
    # checks, then scenekit.scene_files with the manifest's names (and its values: a raw params' GI_ name)
    project, man = json.loads(project_text), json.loads(manifest_text)
    names = dict(man["scene_names"])
    names.update((k, v) for k, v in man["values"].items() if isinstance(v, int) and k not in names)
    out = []
    for s in project.get("scenes") or []:
        if not any("cells" in r for r in s.get("rooms") or []):
            continue
        runs = []
        try:
            for _ in range(2):
                t0 = time.perf_counter()
                tr = rooms.translate(s, check=True)
                t1 = time.perf_counter()
                files = scenekit.scene_files(tr.scene, names)
                t2 = time.perf_counter()
                runs.append({"translate": (t1 - t0) * 1000, "files": (t2 - t1) * 1000})
        except Exception as e:  # (it needs the rest of its project: its build, with the samples, covers it)
            out.append({"scene": s.get("name"), "error": f"{type(e).__name__}: {e}"})
            continue
        data = files[0] + b"".join(files[1])
        out.append({"scene": s.get("name"), "sha1": hashlib.sha1(data).hexdigest(),
                    "sizes": [len(files[0])] + [len(r) for r in files[1]], "runs": runs})
    return json.dumps(out)
`;

function cpython(fn, project, manifest) {
  const code = PY + "\nimport sys\nprint(" + fn + "(open(sys.argv[1]).read(), open(sys.argv[2]).read()))\n";
  return execFileSync("python3", ["-c", code, project, manifest], { cwd: MAKER, encoding: "utf8" }).trim();
}

const hasGrid = (p) => (p.scenes || []).some((s) => (s.rooms || []).some((r) => "cells" in r));

// A sample with mistakes put in: what the page must show, each where it is
function broken(core) {
  const p = JSON.parse(core);
  p.scenes[0].rooms[1].put[2].kind = "thingy";
  p.scenes[0].rooms[0].box = [1, 2];
  p.text.hall_title = { text: 7 };
  p.flags.push({ name: "pad_pressed" });
  p.scenes[0].rooms[1].colour = [1, 2, 3];
  return JSON.stringify(p, null, 1);
}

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

async function main() {
  fs.rmSync(serve, { recursive: true, force: true });
  fs.mkdirSync(cli, { recursive: true });
  execFileSync("python3", [path.join(__dirname, "make-page.py"), "--out", out, "--dist", dist], { stdio: "inherit" });
  fs.symlinkSync(path.resolve(args.pyodide), path.join(serve, "pyodide"));
  const samples = JSON.parse(fs.readFileSync(path.join(dist, "samples.json"), "utf8"));
  const manifest = path.join(out, "runtime.json");
  const cliMs = {}, cliCheck = {}, cliBuilt = {}, cliGrid = {}, texts = {};
  for (const s of samples) {
    const file = path.join(dist, "samples", s.file);
    texts[s.file] = fs.readFileSync(file, "utf8");
    const t = Date.now();
    try {
      execFileSync("python3", ["-m", "makerkit", "build", path.resolve(args.rom), file, "--runtime", manifest, "-o",
                               path.join(cli, s.file + ".bps")], { cwd: MAKER, stdio: ["ignore", "ignore", "pipe"] });
      cliBuilt[s.file] = true;
    } catch (e) {
      cliBuilt[s.file] = false;  // (its check in the page must refuse it too, and show why)
    }
    cliMs[s.file] = Date.now() - t;
    cliCheck[s.file] = cpython("t_check", file, manifest);
    if (hasGrid(JSON.parse(texts[s.file]))) cliGrid[s.file] = JSON.parse(cpython("t_grid", file, manifest));
  }
  const brokenFile = path.join(work, "broken.json");
  fs.writeFileSync(brokenFile, broken(texts["core.json"]));
  const cliBroken = JSON.parse(cpython("t_check", brokenFile, manifest));

  const port = await freePort();
  const server = spawn("python3", ["-m", "http.server", String(port), "--bind", "127.0.0.1", "--directory", serve],
                       { stdio: "ignore" });
  const browser = await chromium.launch();
  const failures = [];
  try {
    const page = await browser.newPage({ acceptDownloads: true });
    page.on("pageerror", (e) => failures.push("the page: " + e.message));
    const url = `http://127.0.0.1:${port}/dist/build.html?pyodide=/pyodide/`;
    for (let i = 0; ; i++) {  // (the server's start)
      try {
        await page.goto(url);
        break;
      } catch (e) {
        if (i > 50) throw e;
        await new Promise((r) => setTimeout(r, 100));
      }
    }
    await waitFor(page, () => window.makerPage.ready || window.makerPage.error, "the page's load", 180000);
    const loaded = await page.evaluate(() => window.makerPage);
    if (loaded.error) throw new Error("the page didn't load: " + loaded.error);

    // The kit's scene backend in the page, first (its first scene in the process, as an app's would be)
    const define = await page.evaluate((code) => {
      const t = performance.now();
      py.runPython(code);
      return performance.now() - t;
    }, PY);
    const grid = [];
    for (const s of samples) {
      if (!cliGrid[s.file]) continue;
      const mine = JSON.parse(await page.evaluate(async (f) => py.globals.get("t_grid")(
        await (await fetch("samples/" + f)).text(), await (await fetch("runtime.json")).text()), s.file));
      for (const [k, sc] of mine.entries()) {
        const theirs = cliGrid[s.file][k];
        if (sc.error || (theirs && theirs.error)) {
          if (!theirs || sc.error !== theirs.error) failures.push(`${s.file}: scene ${sc.scene}: the page's ${sc.error}, ` +
                                                                   `CPython's ${theirs && theirs.error}`);
          grid.push(`  ${s.file}, scene ${sc.scene}: not translated alone (${sc.error}), in the page as in CPython`);
          continue;
        }
        const same = theirs && sc.sha1 === theirs.sha1 && JSON.stringify(sc.sizes) === JSON.stringify(theirs.sizes);
        if (!same) failures.push(`${s.file}: scene ${sc.scene}'s files in the page aren't CPython's`);
        const ms = (r) => `translate and check ${Math.round(r.translate)} ms, files ${Math.round(r.files)} ms`;
        grid.push(`  ${s.file}, scene ${sc.scene} (${sc.sizes.length - 1} rooms, ${sc.sizes.reduce((a, b) => a + b)} ` +
                  `bytes): in the page ${ms(sc.runs[0])} (then ${ms(sc.runs[1])}); in CPython ${ms(theirs.runs[0])} ` +
                  `(then ${ms(theirs.runs[1])}); ${same ? "the same bytes" : "NOT the same bytes"}`);
      }
    }

    await page.setInputFiles("#rom", path.join(out, "runtime.json"));
    await waitFor(page, () => window.makerPage.rom, "a file that isn't the ROM", 60000);
    const wrong = await page.evaluate(() => window.makerPage.rom);
    if (wrong.ok) failures.push("the page took runtime.json for the ROM");
    await page.evaluate(() => { window.makerPage.rom = null; });
    await page.setInputFiles("#rom", path.resolve(args.rom));
    await waitFor(page, () => window.makerPage.rom, "the ROM's check", 60000);
    const rom = await page.evaluate(() => window.makerPage.rom);
    if (!rom.ok) throw new Error("the page refused the ROM: " + rom.error);
    const romMs = await page.evaluate(() => window.makerPage.times.rom);

    // What the page shows of a check: each problem's place, level and words, and each room's line
    const shown = () => page.evaluate(() => {
      const list = (id) => [...document.querySelectorAll(id + " li")].map((li) => ({
        level: li.className, place: li.querySelector(".where").textContent, message: li.querySelector(".what").textContent,
      }));
      return { problems: list("#problems"), meter: list("#meter-problems"),
               rooms: document.querySelectorAll("#meter-rooms li").length,
               build: !document.getElementById("build").disabled };
    });
    // The page shows exactly the command line's diagnostics: each with its place, errors first (the meter's in its own list)
    function compare(what, theirs, view) {
      const meter = (d) => d.code.startsWith("meter.");
      const want = theirs.diagnostics.filter((d) => !meter(d)).concat(theirs.diagnostics.filter(meter))
        .map((d) => ({ level: d.level, place: d.place, message: d.message }));
      const all = view.problems.concat(view.meter);
      if (JSON.stringify(all) !== JSON.stringify(want)) {
        failures.push(`${what}: the page shows ${JSON.stringify(all).slice(0, 300)}, not the command line's ` +
                      JSON.stringify(want).slice(0, 300));
      }
      const levels = view.problems.map((d) => d.level);
      const rooms = (theirs.measures.scenes || []).reduce((n, sc) => n + (sc.rooms || []).length, 0);
      if (view.rooms !== rooms) failures.push(`${what}: ${view.rooms} rooms' lines on the meter, not ${rooms}`);
      return levels;
    }

    const lines = [];
    for (const s of samples) {
      const n = await page.evaluate(() => window.makerPage.builds.length);
      await page.selectOption("#sample", s.file);
      await waitFor(page, (f) => window.makerPage.check && window.makerPage.check.name === f, "the check of " + s.file,
                    60000, s.file);
      const check = await page.evaluate(() => window.makerPage.check);
      const mine = await page.evaluate(async (f) => py.globals.get("t_check")(
        await (await fetch("samples/" + f)).text(), await (await fetch("runtime.json")).text()), s.file);
      if (mine !== cliCheck[s.file]) failures.push(`${s.file}: its check in the page isn't CPython's`);
      const theirs = JSON.parse(cliCheck[s.file]);
      compare(s.file, theirs, await shown());
      const checked = `checked in ${Math.round(check.ms)} ms (${theirs.diagnostics.length} diagnostics)`;
      if (!cliBuilt[s.file]) {
        if (check.ok) failures.push(`${s.file}: the command line can't build it, but the page's check passed it`);
        if ((await shown()).build) failures.push(`${s.file}: its build offered after its check failed`);
        lines.push(`  ${s.file}: ${checked}; refused, as the command line refuses it (` +
                   `${theirs.diagnostics.filter((d) => d.level === "error").length} errors shown, the first: ` +
                   `${theirs.diagnostics[0].place}: ${theirs.diagnostics[0].message.slice(0, 60)}...)`);
        continue;
      }
      if (!check.ok) {
        failures.push(s.file + ": its check: " + check.error);
        continue;
      }
      await page.click("#build");
      await waitFor(page, (k) => window.makerPage.builds.length > k, "the build of " + s.file, 120000, n);
      const b = await page.evaluate(() => window.makerPage.builds[window.makerPage.builds.length - 1]);
      if (!b.ok) {
        failures.push(s.file + ": its build: " + b.error);
        continue;
      }
      const [download] = await Promise.all([page.waitForEvent("download"), page.click("#save-patch")]);
      const saved = path.join(work, "page-" + s.file + ".bps");
      await download.saveAs(saved);
      const same = Buffer.compare(fs.readFileSync(saved), fs.readFileSync(path.join(cli, s.file + ".bps"))) === 0;
      if (!same) failures.push(s.file + ": the page's patch isn't the command line's");
      const t = b.times;
      lines.push(`  ${s.file}: ${checked}; built in ${(b.ms / 1000).toFixed(2)} s in the page (` +
                 ["rom", "runtime", "write", "compress", "place", "patch"].map((k) => `${k} ${Math.round(t[k])}`)
                   .join(", ") +
                 ` ms), the command line's ${(cliMs[s.file] / 1000).toFixed(2)} s; its patch ${b.sizes.patch} bytes` +
                 `, ${same ? "the same as the command line's" : "NOT the command line's"}`);
    }

    // A broken project, chosen as a file: each problem shown where it is, errors first, and no build
    await page.setInputFiles("#project", { name: "broken.json", mimeType: "application/json",
                                           buffer: fs.readFileSync(brokenFile) });
    await waitFor(page, () => window.makerPage.check && window.makerPage.check.name === "broken.json",
                  "the broken project's check", 60000);
    const view = await shown();
    const levels = compare("broken.json", cliBroken, view);
    const errors = cliBroken.diagnostics.filter((d) => d.level === "error");
    if (errors.length < 4) failures.push(`broken.json: only ${errors.length} errors found`);
    if (levels.indexOf("warning") !== -1 && levels.lastIndexOf("error") > levels.indexOf("warning")) {
      failures.push("broken.json: an error shown after a warning");
    }
    if (view.build) failures.push("broken.json: its build offered");
    const broke = view.problems.concat(view.meter).map((d) => `    ${d.level}: ${d.place}: ${d.message.slice(0, 70)}`);

    // A project with Ocarina of Time's models: refused without the maker's ROM of it, checked again and built with it
    if (args.oot) {
      const friends = path.join(MAKER, "tests", "ocarina.json"), theirs = path.join(work, "ocarina.bps");
      execFileSync("python3", ["-m", "makerkit", "build", path.resolve(args.rom), friends, "--runtime",
                               path.join(out, "runtime.json"), "-o", theirs, "--oot", path.resolve(args.oot)], { cwd: MAKER });
      await page.evaluate(() => { window.makerPage.check = null; });
      await page.setInputFiles("#project", friends);
      await waitFor(page, () => window.makerPage.check, "the Ocarina project's check", 60000);
      const without = await page.evaluate(() => window.makerPage.check);
      if (without.ok || !without.diagnostics.some((d) => d.code === "oot-none")) {
        failures.push("ocarina.json: not refused without Ocarina of Time's ROM");
      }
      await page.evaluate(() => { window.makerPage.check = null; });
      await page.setInputFiles("#oot", path.resolve(args.oot));
      await waitFor(page, () => window.makerPage.check || (window.makerPage.oot && !window.makerPage.oot.ok),
                    "the Ocarina project's check with its ROM", 60000);
      const n = await page.evaluate(() => window.makerPage.builds.length);
      await page.click("#build");
      await page.waitForFunction((k) => window.makerPage.builds.length > k, n, { timeout: 120000 });
      const [download] = await Promise.all([page.waitForEvent("download"), page.click("#save-patch")]);
      const saved = path.join(work, "page-ocarina.bps");
      await download.saveAs(saved);
      const same = Buffer.compare(fs.readFileSync(saved), fs.readFileSync(theirs)) === 0;
      if (!same) failures.push("ocarina.json: the page's patch isn't the command line's");
      lines.push(`  ocarina.json: refused without Ocarina of Time's ROM; with it ${same ? "the same patch as the command line's" :
                 "NOT the command line's patch"}`);
    }

    const zip = fs.statSync(path.join(dist, "makerkit.zip")).size;
    console.log(`The build page (Pyodide ${await page.evaluate(() => PYODIDE_VERSION)}, headless Chromium):`);
    console.log(`  Pyodide's start ${(loaded.times.pyodide / 1000).toFixed(2)} s, the load (makerkit.zip ${zip} bytes, ` +
                `runtime.bps, runtime.json) ${(loaded.times.load / 1000).toFixed(2)} s, the kit's modules imported ` +
                `${(define / 1000).toFixed(2)} s, the ROM's check ${(romMs / 1000).toFixed(2)} s`);
    console.log("The grid scenes, by the kit's backend:");
    for (const line of grid) console.log(line);
    console.log("The samples:");
    for (const line of lines) console.log(line);
    console.log(`A broken project (core.json with mistakes put in), as the page shows it:`);
    for (const line of broke) console.log(line);
  } finally {
    await browser.close();
    server.kill();
  }
  if (failures.length) {
    for (const f of failures) console.error("FAIL: " + f);
    process.exit(1);
  }
  console.log("The build page: the grid scenes' bytes CPython's, every check the command line's and shown, every " +
              "sample built the same as the command line's");
}

main().catch((e) => {
  console.error("FAIL: " + e.message);
  process.exit(1);
});
