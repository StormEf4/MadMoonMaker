#!/usr/bin/env node
// The places part's test (maker/README.md, "The game's rooms"): GameRoomPicker on its page (dev/places.html) in
// headless Chromium (Playwright, installed already), on fixtures that makerkit.gameroom writes from your ROM into the
// work folder (in /tmp: they're the ROM's, never committed). South Clock Town's room 0: it renders; the door of every
// sample project in it lies on a floor; a mark is named on hover; a click on a known floor answers a pos on it, its y
// the floor's; a click again
// at the same spot the floor below; a drag from the value's mark its yaw, each way; the wheel zooms about the pointer,
// a drag pans without a change, and the canvas follows its box. With --pyodide, the reader itself in Pyodide (the
// build page's makerkit.zip, its pinned version from a local copy): South Clock Town's room timed, the same answer
// as CPython's. Screenshots (deviceScaleFactor 1) go to --shots: they show the game's rooms, so they stay in /tmp.
//
// Usage: node maker/web/editor/dev/test-places.js --rom YOUR_ROM.z64 [--runtime maker/out/runtime.json]
//          [--pyodide PYODIDE_DIR] [--work DIR] [--shots DIR]

const { chromium } = require("playwright");
const { execFileSync, spawn } = require("child_process");
const fs = require("fs");
const net = require("net");
const os = require("os");
const path = require("path");

const EDITOR = path.resolve(__dirname, "..");
const MAKER = path.resolve(EDITOR, "../..");
const args = { runtime: path.join(MAKER, "out/runtime.json"), work: path.join(os.tmpdir(), "places-test"),
               shots: path.join(os.tmpdir(), "places-shots") };
for (let i = 2; i < process.argv.length; i += 2) args[process.argv[i].replace(/^--/, "")] = process.argv[i + 1];
if (!args.rom) {
  console.error("usage: node maker/web/editor/dev/test-places.js --rom YOUR_ROM.z64 [--runtime FILE] [--pyodide DIR] " +
                "[--work DIR] [--shots DIR]");
  process.exit(2);
}
const ROOMS = [["SCENE_CLOCKTOWER", 0], ["SCENE_YADOYA", 0], ["SCENE_00KEIKOKU", 0]];
const ROOM_MS = 1000; // South Clock Town's room in Pyodide, the first time (well under a second)

function freePort() {
  return new Promise((resolve) => {
    const s = net.createServer();
    s.listen(0, "127.0.0.1", () => { const { port } = s.address(); s.close(() => resolve(port)); });
  });
}

function fixture(scene, room) {
  const out = path.join(args.work, "fixtures", `${scene}-${room}.json`);
  const t = Date.now();
  execFileSync("python3", ["-m", "makerkit.gameroom", path.resolve(args.rom), "--scene", scene, "--room", String(room),
                           "--runtime", path.resolve(args.runtime), "--out", out], { cwd: MAKER, stdio: "pipe" });
  return { file: out, ms: Date.now() - t, room: JSON.parse(fs.readFileSync(out, "utf8")) };
}

function floorAt(room, x, z, below = Infinity) { // (the picker's, in Node: what a click must answer)
  const v = room.vertices, t = room.triangles;
  let best = null;
  room.kinds.forEach((k, i) => {
    if (k !== 0) return;
    const [a, b, c] = [0, 1, 2].map((j) => 3 * t[3 * i + j]);
    const d = (v[b + 2] - v[c + 2]) * (v[a] - v[c]) + (v[c] - v[b]) * (v[a + 2] - v[c + 2]);
    if (d === 0) return;
    const u = ((v[b + 2] - v[c + 2]) * (x - v[c]) + (v[c] - v[b]) * (z - v[c + 2])) / d;
    const w = ((v[c + 2] - v[a + 2]) * (x - v[c]) + (v[a] - v[c]) * (z - v[c + 2])) / d;
    if (u < -1e-9 || w < -1e-9 || 1 - u - w < -1e-9) return;
    const y = u * v[a + 1] + w * v[b + 1] + (1 - u - w) * v[c + 1];
    if (y < below - 0.5 && (!best || y > best.y)) best = { y, tri: i };
  });
  return best;
}

async function main() {
  fs.rmSync(args.work, { recursive: true, force: true });
  fs.mkdirSync(path.join(args.work, "fixtures"), { recursive: true });
  fs.mkdirSync(args.shots, { recursive: true });
  const fixtures = ROOMS.map(([s, r]) => fixture(s, r));
  const town = fixtures[0].room;
  // The served folder: the editor as it is, the fixtures beside it
  const serve = path.join(args.work, "serve");
  fs.mkdirSync(serve);
  fs.symlinkSync(EDITOR, path.join(serve, "editor"));
  fs.symlinkSync(path.join(args.work, "fixtures"), path.join(serve, "fixtures"));
  const port = await freePort();
  const server = spawn("python3", ["-m", "http.server", String(port), "--bind", "127.0.0.1", "--directory", serve],
                       { stdio: "ignore" });
  const failures = [], lines = [];
  const check = (ok, what) => { (ok ? lines : failures).push((ok ? "  ok   " : "  FAIL ") + what); };
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({ viewport: { width: 1000, height: 720 }, deviceScaleFactor: 1 });
    page.on("pageerror", (e) => failures.push("the page: " + e.message));
    const samples = fs.readdirSync(path.join(MAKER, "projects")).filter((f) => f.endsWith(".json")).sort();
    const doors = [];
    for (const f of samples) {
      const p = JSON.parse(fs.readFileSync(path.join(MAKER, "projects", f), "utf8"));
      (p.places || []).forEach((pl, k) => {
        if (pl.what === "door" && pl.scene === "SCENE_CLOCKTOWER" && pl.room === 0) doors.push({ f, k, pl });
      });
    }
    const door = doors[0].pl;
    const open = async (fx, value) => {
      const url = `http://127.0.0.1:${port}/editor/dev/places.html?fixture=/fixtures/${path.basename(fx.file)}` +
                  (value ? `&value=${value.join(",")}` : "");
      for (let i = 0; ; i++) {
        try { await page.goto(url); break; } catch (e) { if (i > 50) throw e; await new Promise((r) => setTimeout(r, 100)); }
      }
      await page.waitForFunction(() => window.placesPage.ready || window.placesPage.error, null, { timeout: 30000 });
      const err = await page.evaluate(() => window.placesPage.error);
      if (err) throw new Error("the page: " + err);
      await page.waitForFunction(() => document.querySelector(".game-room-picker").picker.toScreen(0, 0));
    };
    const box = async () => page.evaluate(() => { // (the canvas's place: the picker's own coordinates are its)
      const el = document.querySelector(".game-room-picker canvas"), r = el.getBoundingClientRect();
      return { left: r.left, top: r.top, width: r.width, height: r.height };
    });
    const screen = async (x, z) => {
      const b = await box();
      const [sx, sy] = await page.evaluate(([x, z]) => document.querySelector(".game-room-picker").picker.toScreen(x, z),
                                           [x, z]);
      return [b.left + sx, b.top + sy];
    };
    const value = () => page.evaluate(() => window.placesPage.value);
    const changes = () => page.evaluate(() => window.placesPage.changes);

    // 1. South Clock Town, with the core sample's door as the value
    await open(fixtures[0], [...door.pos, door.yaw]);
    await page.waitForTimeout(100);
    const drawn = await page.evaluate(() => {
      const c = document.querySelector(".game-room-picker canvas"), d = c.getContext("2d")
        .getImageData(0, 0, c.width, c.height).data;
      let lit = 0, value = 0;
      for (let i = 0; i < d.length; i += 4) {
        if (d[i] !== 0x14 || d[i + 1] !== 0x18 || d[i + 2] !== 0x1d) lit++;
        if (d[i] === 0xff && d[i + 1] === 0x5a && d[i + 2] === 0x36) value++;
      }
      return { lit: lit / (d.length / 4), value, w: c.width, h: c.height };
    });
    check(drawn.lit > 0.15 && drawn.value > 50, `South Clock Town renders: ${(drawn.lit * 100).toFixed(0)}% of the ` +
          `${drawn.w}x${drawn.h} canvas drawn, the value's mark ${drawn.value} pixels`);
    await page.screenshot({ path: path.join(args.shots, "town.png") });
    for (const d of doors) {
      const f = await page.evaluate(([x, z]) => document.querySelector(".game-room-picker").picker.floorAt(x, z),
                                    [d.pl.pos[0], d.pl.pos[2]]);
      check(f && Math.abs(f.y - d.pl.pos[1]) <= 1, `${d.f}'s door (place ${d.k}) at ${JSON.stringify(d.pl.pos)} lies ` +
            `on a floor of its room (y ${f ? Math.round(f.y) : "none"})`);
    }
    const onFloor = await page.textContent("#onfloor");
    check(onFloor.startsWith("on a floor"), `the page says the door is ${onFloor}`);

    // 2. A mark is named on hover: a spawn with no other mark near it
    const fitted = (await page.evaluate(() => document.querySelector(".game-room-picker").picker.view())).scale;
    const others = [...town.spawns.map((s) => s.pos), ...town.actors.map((a) => a.pos), ...town.doors.map((d) => d.pos)];
    const alone = town.spawns.find((s) => others.filter((o) => Math.hypot(o[0] - s.pos[0], o[2] - s.pos[2]) * fitted < 30)
      .length === 1);
    const [hx, hy] = await screen(alone.pos[0], alone.pos[2]);
    await page.mouse.move(hx, hy);
    const tip = await page.waitForSelector(".game-room-picker-tip", { timeout: 5000 }).then((e) => e.textContent());
    check(tip.includes(`Spawn ${alone.spawn}`) && tip.includes(`faces ${alone.yaw}°`),
          `hovering spawn ${alone.spawn}'s mark names it: "${tip.replace(/\s+/g, " ").trim()}"`);
    await page.screenshot({ path: path.join(args.shots, "town-hover.png") });

    // 3. A click on a known floor: the biggest flat floor that's the highest at its middle
    const v = town.vertices, t = town.triangles;
    const flat = town.kinds.map((k, i) => {
      const [a, b, c] = [0, 1, 2].map((j) => 3 * t[3 * i + j]);
      const area = Math.abs((v[b] - v[a]) * (v[c + 2] - v[a + 2]) - (v[c] - v[a]) * (v[b + 2] - v[a + 2])) / 2;
      const ys = [v[a + 1], v[b + 1], v[c + 1]];
      return { i, k, area, x: (v[a] + v[b] + v[c]) / 3, z: (v[a + 2] + v[b + 2] + v[c + 2]) / 3, y: ys[0],
               flat: Math.max(...ys) === Math.min(...ys) };
    }).filter((f) => f.k === 0 && f.flat && floorAt(town, f.x, f.z).tri === f.i).sort((a, b) => b.area - a.area)[0];
    let n = await changes();
    const [px, py] = await screen(flat.x, flat.z);
    await page.mouse.click(px, py);
    let got = await value();
    const scale = (await page.evaluate(() => document.querySelector(".game-room-picker").picker.view())).scale;
    check(await changes() === n + 1 && Math.hypot(got.pos[0] - flat.x, got.pos[2] - flat.z) <= 1 / scale + 1 &&
          got.pos[1] === flat.y && got.yaw === door.yaw,
          `a click on a floor (triangle ${flat.i}, y ${flat.y}, at ${flat.x.toFixed(0)}, ${flat.z.toFixed(0)}) answers ` +
          `${JSON.stringify(got)}: on it, its y the floor's, the yaw kept`);

    // 4. A spot with two floors (a ledge over the ground): the highest, then again the one below
    const stacked = town.spawns.map((s) => ({ s, top: floorAt(town, s.pos[0], s.pos[2]) }))
      .find(({ s, top }) => top && top.y > s.pos[1] + 50 && floorAt(town, s.pos[0], s.pos[2], top.y));
    if (stacked) {
      const { s, top } = stacked, below = floorAt(town, s.pos[0], s.pos[2], top.y);
      const [sx, sy] = await screen(s.pos[0], s.pos[2]);
      await page.mouse.click(sx, sy);
      const first = (await value()).pos[1];
      await page.mouse.click(sx, sy);
      const second = (await value()).pos[1];
      check(first === Math.round(top.y) && second === Math.round(below.y), `two floors at spawn ${s.spawn}'s spot: ` +
            `a click answers the top one (y ${first}), a click again the one below (y ${second})`);
    } else {
      check(false, "no spot with a floor over another among South Clock Town's spawns");
    }

    // 5. A drag from the value's mark sets its yaw: east is 90, south (+z, down the screen) 0, west 270, north 180
    for (const [dx, dy, want] of [[80, 0, 90], [0, 80, 0], [-80, 0, 270], [0, -80, 180], [60, 60, 45]]) {
      const cur = await value();
      const [mx, my] = await screen(cur.pos[0], cur.pos[2]);
      n = await changes();
      await page.mouse.move(mx, my);
      await page.mouse.down();
      await page.mouse.move(mx + dx / 2, my + dy / 2, { steps: 3 });
      await page.mouse.move(mx + dx, my + dy, { steps: 3 });
      await page.mouse.up();
      got = await value();
      check(got.yaw === want && got.pos.join() === cur.pos.join() && await changes() === n + 1,
            `a drag from the mark by (${dx}, ${dy}) px turns it to ${got.yaw} (want ${want}), in one change, its pos kept`);
    }

    // 6. The wheel zooms about the pointer; a drag elsewhere pans and changes nothing
    const b = await box();
    const before = await page.evaluate(() => document.querySelector(".game-room-picker").picker.view());
    const at = [Math.round(b.left + b.width * 0.3), Math.round(b.top + b.height * 0.4)]; // (a wheel's place: whole pixels)
    const under = await page.evaluate(([x, y]) => document.querySelector(".game-room-picker").picker.toWorld(x, y),
                                      [at[0] - b.left, at[1] - b.top]);
    await page.mouse.move(at[0], at[1]);
    await page.mouse.wheel(0, -400);
    await page.waitForTimeout(100);
    const zoomed = await page.evaluate(() => document.querySelector(".game-room-picker").picker.view());
    const still = await page.evaluate(([x, y]) => document.querySelector(".game-room-picker").picker.toWorld(x, y),
                                      [at[0] - b.left, at[1] - b.top]);
    const drift = Math.hypot(still[0] - under[0], still[1] - under[1]);
    check(zoomed.scale > before.scale * 1.5 && drift < 2, `the wheel zooms ${(zoomed.scale / before.scale).toFixed(2)} ` +
          `times, the point under the pointer kept (${drift.toFixed(2)} units off)`);
    await page.screenshot({ path: path.join(args.shots, "town-zoomed.png") });
    n = await changes();
    const was = JSON.stringify(await value());
    await page.mouse.move(b.left + 100, b.top + 100);
    await page.mouse.down();
    await page.mouse.move(b.left + 250, b.top + 180, { steps: 5 });
    await page.mouse.up();
    const panned = await page.evaluate(() => document.querySelector(".game-room-picker").picker.view());
    check(Math.abs((zoomed.cx - panned.cx) * zoomed.scale - 150) < 1 && Math.abs((zoomed.cz - panned.cz) * zoomed.scale - 80) < 1 &&
          await changes() === n && JSON.stringify(await value()) === was, "a drag pans the view by as much, with no change");

    // The keys: + zooms, an arrow pans, F fits again (and so does the Fit button), with no change
    const view = () => page.evaluate(() => document.querySelector(".game-room-picker").picker.view());
    n = await changes();
    await page.focus(".game-room-picker canvas");
    await page.keyboard.press("+");
    const keyed = await view();
    await page.keyboard.press("ArrowRight");
    const right = await view();
    await page.keyboard.press("f");
    const refit = await view();
    await page.mouse.move(b.left + 300, b.top + 300);
    await page.mouse.wheel(0, 300);
    await page.waitForTimeout(100);
    await page.click(".game-room-picker button");
    const button = await view();
    check(Math.abs(keyed.scale / panned.scale - 1.25) < 1e-6 && right.cx > keyed.cx && right.cz === keyed.cz &&
          Math.abs(refit.scale - fitted) < 1e-9 && Math.abs(button.scale - fitted) < 1e-9 && await changes() === n,
          "+ zooms, an arrow pans, F and the Fit button fit the room again, with no change");

    // 7. The canvas follows its box
    await page.setViewportSize({ width: 640, height: 480 });
    await page.waitForTimeout(200);
    const small = await page.evaluate(() => {
      const el = document.querySelector(".game-room-picker"), c = el.querySelector("canvas");
      return { box: [el.clientWidth, el.clientHeight], canvas: [c.width, c.height] };
    });
    check(small.box.join() === small.canvas.join() && small.box[0] < 640, `resized: the canvas ${small.canvas.join("x")}, ` +
          `its box ${small.box.join("x")}`);
    await page.setViewportSize({ width: 1000, height: 720 });

    // 8. A room of a scene of several (Stock Pot Inn), and Termina Field: each renders, fitted
    for (const fx of fixtures.slice(1)) {
      const t0 = Date.now();
      await open(fx, null);
      await page.waitForTimeout(100);
      const lit = await page.evaluate(() => {
        const c = document.querySelector(".game-room-picker canvas"), d = c.getContext("2d")
          .getImageData(0, 0, c.width, c.height).data;
        let n = 0;
        for (let i = 0; i < d.length; i += 4) if (d[i] !== 0x14 || d[i + 1] !== 0x18 || d[i + 2] !== 0x1d) n++;
        return n / (d.length / 4);
      });
      check(lit > 0.15, `${fx.room.name}, room ${fx.room.room} (${fx.room.kinds.length} triangles): ` +
            `${(lit * 100).toFixed(0)}% drawn, shown in ${Date.now() - t0} ms`);
      await page.screenshot({ path: path.join(args.shots, `${fx.room.scene}-${fx.room.room}.png`) });
    }

    // 9. The reader in Pyodide: the build page's makerkit.zip, South Clock Town's room timed, CPython's answer
    if (args.pyodide) {
      const dist = path.join(serve, "dist");
      execFileSync("python3", [path.join(MAKER, "web/make-page.py"), "--out", path.dirname(path.resolve(args.runtime)),
                               "--dist", dist], { stdio: "pipe" });
      fs.symlinkSync(path.resolve(args.pyodide), path.join(serve, "pyodide"));
      fs.symlinkSync(path.resolve(args.rom), path.join(serve, "rom.z64"));
      await page.goto(`http://127.0.0.1:${port}/dist/build.html?pyodide=/pyodide/`);
      await page.waitForFunction(() => window.makerPage.ready || window.makerPage.error, null, { timeout: 180000 });
      const manifest = fs.readFileSync(path.resolve(args.runtime), "utf8");
      const py = await page.evaluate(async (manifest) => {
        const rom = new Uint8Array(await (await fetch("/rom.z64")).arrayBuffer());
        py.globals.set("rom_js", rom); // (the build page's Pyodide: a global of its script)
        py.globals.set("manifest_text", manifest);
        const t = performance.now();
        py.runPython(`
import json, time
from types import SimpleNamespace
from makerkit import gameroom
from makerkit.runtime import Runtime
_S = SimpleNamespace(manifest=Runtime(json.loads(manifest_text)), plain=rom_js.to_py().tobytes(), bps=None)
_t = []
for _i in range(2):
    _t0 = time.perf_counter()
    _a = gameroom.room(_S, "SCENE_CLOCKTOWER", 0)
    _t.append((time.perf_counter() - _t0) * 1000)
_t0 = time.perf_counter()
_n = 0
for _s in gameroom.scenes(_S)["scenes"]:
    for _r in range(_s["rooms"]):
        gameroom.room(_S, _s["scene"], _r)
        _n += 1
_all = (time.perf_counter() - _t0) * 1000
_a = dict(_a); _a.pop("ms")
gameroom_result = json.dumps({"first": _t[0], "again": _t[1], "rooms": _n, "all": _all, "answer": json.dumps(_a, sort_keys=True)})
`);
        return { ...JSON.parse(py.globals.get("gameroom_result")), total: performance.now() - t };
      }, manifest);
      const mine = { ...town };
      delete mine.ms;
      const same = JSON.stringify(sortKeys(JSON.parse(py.answer))) === JSON.stringify(sortKeys(mine));
      check(py.first < ROOM_MS && same, `in Pyodide: South Clock Town's room in ${py.first.toFixed(0)} ms the first ` +
            `time (its file table read; CPython's ${town.ms} ms), ${py.again.toFixed(1)} ms again, ` +
            `${same ? "CPython's answer" : "NOT CPython's answer"}; every room (${py.rooms}) in ${(py.all / 1000).toFixed(2)} s`);
    }
  } finally {
    await browser.close();
    server.kill();
  }
  console.log("places: South Clock Town's fixture in " + fixtures[0].ms + " ms (the CLI, CPython's start included)");
  for (const l of lines) console.log(l);
  for (const f of failures) console.log(f);
  console.log(failures.length ? `places: ${failures.length} failed` : `places: every check passed (screenshots: ${args.shots})`);
  process.exit(failures.length ? 1 : 0);
}

function sortKeys(o) {
  if (Array.isArray(o)) return o.map(sortKeys);
  if (o && typeof o === "object") return Object.fromEntries(Object.keys(o).sort().map((k) => [k, sortKeys(o[k])]));
  return o;
}

main().catch((e) => { console.error(e); process.exit(1); });
