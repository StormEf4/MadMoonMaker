// A first-time maker on their own (EASY.md, "Round 2"): in a browser of its own, so that it's a first visit, from the
// welcome to a built dungeon by the mouse alone, without the tour: the copy of the game, a blank dungeon, a chest
// holding a small key (Things, Chest, a click, the key in its bubble), + Room, the door between them locked with the
// key (the map, the door, Small key), an enemy in the second room, a third room with the boss (Boss, a click), and
// Build's game file saved. The dungeon checks clean and builds; it prints the clicks and drags it took and its time.
"use strict";
const fs = require("fs");
const path = require("path");

module.exports = async ({ browser, openUrl, rom, work }) => {
  const context = await browser.newContext({ acceptDownloads: true, viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();
  const problems = [];
  page.on("pageerror", (e) => problems.push("the page: " + e.message));
  page.on("console", (m) => m.type() === "error" && !/Failed to load resource/.test(m.text()) &&
    problems.push("the console: " + m.text().slice(0, 300)));
  const ed = (fn, arg) => page.evaluate(fn, arg);
  const waitFor = async (test, what, ms = 60000, arg = null) => {
    try {
      await page.waitForFunction(test, arg, { timeout: ms, polling: 50 });
    } catch (e) {
      throw new Error(what + ": not within " + ms / 1000 + " s");
    }
  };
  let clicks = 0;
  const click = async (sel) => {
    await page.click(sel);
    clicks++;
  };
  const at = () => ed(() => decodeURI(location.hash.slice(1)));
  const inRoom = (ptr) => waitFor((p) => decodeURI(location.hash.slice(1)) === p && window.editor.roomView &&
    window.editor.roomView.ptr === p, "the room " + ptr, 10000, ptr);
  // A part put in the room shown, as a maker would: its category, its tile, a click on a free square of the floor
  // (inside the room, where nothing stands: a press on a part with another in hand chooses that part instead)
  const put = async (category, part, ri) => {
    await click(`[data-category="${category}"]`);
    await click(`.rc-tile[data-part${part.endsWith("*") ? "^" : ""}="${part.replace(/\*$/, "")}"]`);
    const free = await ed((i) => {
      const s = window.editor.store.project.scenes[0];
      const room = s.rooms[i];
      const rows = room.cells.length, cols = room.cells[0].length;
      const taken = new Set((room.put || []).filter((t) => Array.isArray(t.cell)).map((t) => t.cell.join()));
      for (const sp of s.spawns || []) if (sp.room === room.name && Array.isArray(sp.cell)) taken.add(sp.cell.join());
      for (let r = 1; r < rows - 1; r++) {
        for (let c = 1; c < cols - 1; c++) if (!taken.has(c + "," + r) && room.cells[r][c] !== ".") return [c, r];
      }
      return null;
    }, ri);
    if (!free) throw new Error("no free square inside room " + (ri + 1));
    const xy = await ed(([cc, rr]) => window.editor.roomView.clientOfCell(cc, rr), free);
    await page.mouse.click(xy[0], xy[1]);
    clicks++;
  };
  const scene = () => ed(() => window.editor.store.project.scenes[0]);
  try {
    await page.goto(openUrl);
    await waitFor(() => window.editor && (window.editor.ready || window.editor.error), "the editor's start", 30000);
    await waitFor(() => window.editor.status.state !== "loading", "makerkit's load", 180000);
    const t0 = Date.now();

    // The opening: the copy of the game; then the welcome: a blank dungeon
    await page.waitForSelector("#opening", { timeout: 10000 });
    await page.setInputFiles("#op-file", rom);
    clicks++;  // (the file chosen in its dialog)
    await waitFor(() => window.editor.rom.state === "ok", "the copy of the game", 120000);
    await click("#op-start");
    await click('#ez-welcome [data-example="blank"]');
    await waitFor(() => !document.querySelector("#ez-welcome") && window.editor.roomView &&
      window.editor.store.project.scenes[0].rooms.length === 1, "the blank dungeon's room", 15000);
    const opened = await at();
    if (opened !== "/scenes/0/rooms/0") {
      throw new Error("the blank dungeon opened at " + JSON.stringify(opened) + ", not its room");
    }

    // A chest holding a small key
    await put("things", "chest", 0);
    await page.waitForSelector('[data-bubble="chest"] [data-item="GI_KEY_SMALL"]', { timeout: 8000 });
    await click('[data-bubble="chest"] [data-item="GI_KEY_SMALL"]');
    await waitFor(() => window.editor.store.project.scenes[0].rooms[0].put.some((t) => t.kind === "chest" &&
      t.item === "GI_KEY_SMALL"), "the small key in the chest", 5000);

    // A second room, its door locked with the key on the map
    await click("#es-add-room");
    await waitFor(() => window.editor.store.project.scenes[0].rooms.length === 2, "the second room", 5000);
    await click("#ez-map");
    await waitFor(() => decodeURI(location.hash.slice(1)) === "/scenes/0", "the map", 10000);
    await click('[data-door="0"]');
    await click('[data-chosen="door"] [data-pick="key"]');
    await waitFor(() => (window.editor.store.project.scenes[0].doors || []).some((d) => d.lock &&
      typeof d.lock === "object" && "key" in d.lock), "the door locked by the key", 5000);

    // An enemy in the second room
    await click('.es-tile[data-room="/scenes/0/rooms/1"]');
    await inRoom("/scenes/0/rooms/1");
    await put("enemies", "enemy:*", 1);
    await waitFor(() => (window.editor.store.project.scenes[0].rooms[1].put || []).some((t) => t.kind === "enemy"),
                  "the enemy", 5000);

    // A third room beside it, with the boss
    await click("#es-add-room");
    await waitFor(() => window.editor.store.project.scenes[0].rooms.length === 3, "the third room", 5000);
    if (await at() !== "/scenes/0/rooms/2") {
      await click('.es-tile[data-room="/scenes/0/rooms/2"]');
    }
    await inRoom("/scenes/0/rooms/2");
    await put("boss", "boss", 2);
    await waitFor(() => (window.editor.store.project.scenes[0].rooms[2].put || []).some((t) => t.kind === "boss"),
                  "the boss", 5000);

    // Build, and the game file saved
    await click("#ez-build-btn");
    await page.waitForSelector("#ez-build #ez-save-patch", { timeout: 180000 });
    const [download] = await Promise.all([page.waitForEvent("download"), click("#ez-build #ez-save-patch")]);
    const saved = path.join(work, "easy-first.bps");
    await download.saveAs(saved);
    const secs = (Date.now() - t0) / 1000;
    if (fs.readFileSync(saved).subarray(0, 4).toString() !== "BPS1") throw new Error("the saved game file isn't a patch");
    fs.unlinkSync(saved);

    // The dungeon: three rooms, a door the key opens, the chest holding it, an enemy, the boss; clean, and it builds
    const s = await scene();
    const things = s.rooms.map((r) => (r.put || []).map((t) => t.kind));
    if (s.rooms.length !== 3 || !things[0].includes("chest") || !things[1].includes("enemy") ||
        !things[2].includes("boss")) throw new Error("the dungeon: " + JSON.stringify(things));
    await waitFor(() => {
      const c = window.editor.checks;
      return c.result && c.project === window.editor.store.project && !c.running && !c.waiting;
    }, "the check", 120000);
    const diags = await ed(() => window.editor.checks.result.diagnostics.filter((d) => d.level === "error")
      .map((d) => `${d.code}: ${d.message.slice(0, 120)}`));
    if (diags.length) throw new Error("the dungeon doesn't check clean: " + diags.join("; "));
    if (problems.length) throw new Error(problems.slice(0, 3).join("; "));
    console.log(`  (a first-time maker on their own: from the welcome to a built dungeon of 3 rooms, a locked door, ` +
                `a key in a chest, an enemy and a boss, in ${clicks} clicks and ${secs.toFixed(1)} s)`);
  } catch (e) {
    await page.screenshot({ path: path.join(work, "easy-first-failed.png") }).catch(() => {});
    throw e;
  } finally {
    await context.close();
  }
};
