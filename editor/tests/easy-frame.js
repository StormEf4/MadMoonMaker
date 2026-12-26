// Simple mode's frame (README.md, "Simple mode: the frame"), driven by the mouse in a browser of its own, so that it's
// a first visit (nothing kept: no copy of the game, no autosave): the welcome (step 1, the copy of the game; step 2, the
// tour first, then an example), the example opened on its first room with no tree, inspector or Problems panel; the
// room strip's tiles, their fullness (in words that say where every room starts) and a click from one room to another;
// Build's dialog, its patch saved and the command line's byte for byte, and the copy to play; + Room (a room and its door, one undo step); the hints light, a hint in plain words, its
// click going to the room it's about, undone to "All good"; the project's start shown from its dialog; Help's how-tos
// (the tour on offer, a Show me each); the Map button and back, and Map kept as Map in a view with its own way back; the
// strip made compact in a 1280 by 720 window; the mode switch both ways on the same route; the sound switch kept through
// a reload, and no welcome on a second visit. What it edited still checks clean and builds. (The tour itself is
// tests/easy-tour.js.)
"use strict";
const fs = require("fs");
const path = require("path");

const SAMPLE = "rooms.json";  // (the keep of six rooms: entry, gallery, court, pool, vault, lair)

module.exports = async ({ browser, openUrl, work, rom }) => {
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
  const at = (ptr, what) => waitFor((p) => decodeURI(location.hash.slice(1)) === p, what + " (" + ptr + ")", 10000, ptr);
  const checked = () => waitFor(() => {
    const c = window.editor.checks;
    return c.result && c.project === window.editor.store.project && !c.running && !c.waiting;
  }, "the check", 120000);
  const light = (state, what) => waitFor((s) => {
    const b = document.querySelector("#ez-hints");
    return b && b.dataset.state === s;
  }, what, 10000, state);
  const counts = () => ed(() => {
    const s = window.editor.store.project.scenes[0];
    return { rooms: s.rooms.length, doors: (s.doors || []).length };
  });
  const start = async () => {
    await waitFor(() => window.editor && (window.editor.ready || window.editor.error), "the editor's start", 30000);
    const err = await ed(() => window.editor.error);
    if (err) throw new Error("the editor didn't start: " + err);
    await waitFor(() => window.editor.status.state !== "loading", "makerkit's load", 180000);
    if (await ed(() => window.editor.status.state) !== "ready") throw new Error("makerkit didn't load");
  };
  try {
    await page.goto(openUrl);
    await start();

    // A first visit: the opening asks for the copy of the game (tests/opening.js), then the welcome what to make
    await page.waitForSelector("#opening", { timeout: 10000 });
    await page.setInputFiles("#op-file", rom);
    await waitFor(() => window.editor.rom.state === "ok" || window.editor.rom.state === "bad", "the copy's check", 120000);
    if (await ed(() => window.editor.rom.state) !== "ok") throw new Error("the opening refused the ROM");
    await page.click("#op-start");
    await page.waitForSelector("#ez-welcome .ez-chooser", { timeout: 10000 });
    if (await ed(() => !document.querySelector(".easy") || !!document.querySelector(".app"))) {
      throw new Error("simple mode's screen isn't the one shown");
    }
    if (!await ed(() => document.querySelector("#ez-welcome .ez-chooser button") ===
                        document.querySelector("#ez-take-tour"))) throw new Error("the tour isn't the first choice");
    const offered = () => page.$$eval("#ez-welcome [data-example]", (b) => b.map((x) => x.dataset.example));
    if ((await offered()).join() !== "blank") throw new Error("the welcome starts with " + JSON.stringify(await offered()));
    await page.click('#ez-welcome [data-way="examples"]');
    const cards = await offered();
    if (!cards.includes(SAMPLE) || cards.length < 7) throw new Error("its examples are " + JSON.stringify(cards));
    await page.click(`#ez-welcome [data-example="${SAMPLE}"]`);
    await waitFor((f) => window.editor.store.name === f && !document.querySelector("#ez-welcome"), "the example opened",
                  10000, SAMPLE);
    await at("/scenes/0/rooms/0", "the example's first room");
    if (await ed(() => !!document.querySelector(".tree, .inspector, .bottom, #ez-settings"))) {
      throw new Error("simple mode shows the tree, the inspector, the Problems panel or the project's form");
    }

    // The room strip: a tile for each room, the room you're in lit, each one's fullness once checked; a click goes there
    await checked();
    const c0 = await counts();
    const tiles = await page.$$eval(".es-tile", (t) => t.map((x) => x.dataset.room));
    if (tiles.length !== c0.rooms || tiles[2] !== "/scenes/0/rooms/2") throw new Error("the strip's tiles: " + tiles);
    if (!await page.$('.es-tile.here[data-room="/scenes/0/rooms/0"]')) throw new Error("the strip doesn't light Entry");
    // (from what an empty room uses: a room with things in it is on its way, never most of the way there)
    await waitFor(() => [...document.querySelectorAll(".es-tile .es-full")].every((b) => /^\d+$/.test(b.dataset.full)),
                  "each room's fullness", 10000);
    const full = await page.$$eval(".es-tile .es-full", (b) => b.map((x) => [+x.dataset.full, x.dataset.tip]));
    if (!full.some(([n]) => n > 0) || full.some(([n]) => n >= 75)) throw new Error("the rooms' fullness: " + full);
    const some = full.find(([n]) => n > 0);
    if (some[1] !== `This room is ${some[0]}% full.`) throw new Error("the fullness says " + some[1]);
    await page.click('.es-tile[data-room="/scenes/0/rooms/3"]');
    await at("/scenes/0/rooms/3", "a tile's click");
    if (!await page.$('.es-tile.here[data-room="/scenes/0/rooms/3"]')) throw new Error("the strip doesn't light Pool");

    // Build: its dialog, the patch saved (the command line's, byte for byte) and the copy to play
    await page.click("#ez-build-btn");
    await page.waitForSelector("#ez-build", { timeout: 5000 });
    await page.waitForSelector("#ez-save-patch", { timeout: 180000 });
    const [bps] = await Promise.all([page.waitForEvent("download", { timeout: 20000 }), page.click("#ez-save-patch")]);
    const saved = path.join(work, "easy-frame-" + bps.suggestedFilename());
    await bps.saveAs(saved);
    const cli = path.join(work, "cli", SAMPLE + ".bps");
    if (!bps.suggestedFilename().endsWith(".bps") || Buffer.compare(fs.readFileSync(saved), fs.readFileSync(cli))) {
      throw new Error(`Build's ${bps.suggestedFilename()} isn't the command line's patch`);
    }
    const [z64] = await Promise.all([page.waitForEvent("download", { timeout: 20000 }), page.click("#ez-save-copy")]);
    const copyName = z64.suggestedFilename();
    await z64.delete();  // (the whole game: never kept)
    if (!copyName.endsWith(".z64")) throw new Error("the copy to play is " + copyName);
    await page.click("#ez-build .ez-x");
    await waitFor(() => !document.querySelector("#ez-build"), "Build's dialog closed", 5000);

    // + Room: a room beside this one joined by a door, gone and back again with one Undo and one Redo
    await page.click("#es-add-room");
    await waitFor((n) => window.editor.store.project.scenes[0].rooms.length === n + 1, "+ Room's room", 5000, c0.rooms);
    const c1 = await counts();
    if (c1.doors !== c0.doors + 1) throw new Error(`+ Room made ${c1.doors - c0.doors} doors, not one`);
    await at(`/scenes/0/rooms/${c0.rooms}`, "+ Room going to the new room");
    if (await page.$$eval(".es-tile", (x) => x.length) !== c1.rooms) throw new Error("the strip has no tile for it");
    await page.click("#ez-undo");
    if (JSON.stringify(await counts()) !== JSON.stringify(c0)) throw new Error("one Undo doesn't take + Room back");
    await page.click("#ez-redo");
    if (JSON.stringify(await counts()) !== JSON.stringify(c1)) throw new Error("one Redo doesn't put + Room back");
    await checked();
    const errs = await ed(() => window.editor.checks.result.diagnostics.filter((d) => d.level === "error").length);
    if (errs) throw new Error(`the dungeon with + Room's room has ${errs} errors`);
    await light("good", "the hints light's All good");

    // The hints light: a door taken away (Entry and Gallery touch with no way between) lights it; its hint, in plain
    // words, goes to the room it's about; Undo puts the door back and the light to All good
    await page.click('.es-tile[data-room="/scenes/0/rooms/0"]');
    await ed(() => window.editor.store.remove("/scenes/0/doors/0", "take a door away"));
    await checked();
    await light("error", "the hints light's red");
    await page.click("#ez-hints");
    await page.waitForSelector('.ez-hint-list .ez-hint[data-code="room-touch"]', { timeout: 5000 });
    const words = await page.$eval('.ez-hint-list .ez-hint[data-code="room-touch"]', (b) => b.textContent.trim());
    if (!/Entry and Gallery/.test(words) || /\/scenes|'[a-z_0-9]+'|room-touch|\(\d/.test(words)) {
      throw new Error("the hint isn't in plain words: " + words);
    }
    await page.click('.ez-hint-list .ez-hint[data-code="room-touch"]');
    await at("/scenes/0/rooms/1", "the hint's click going to Gallery");
    await page.click("#ez-undo");
    await checked();
    await light("good", "Undo putting the light back to All good");

    // The project's dialog: where Link starts, shown in its room
    await page.click('.es-tile[data-room="/scenes/0/rooms/2"]');
    await page.click("#ez-menu");
    await page.click('[data-item="settings"]');
    await page.waitForSelector("#ez-settings #ez-show-start", { timeout: 5000 });
    await page.click("#ez-show-start");
    await at("/scenes/0/rooms/0", "Show me going to the start's room");

    // Help: the tour on offer, its how-tos each with Show me, and closed again
    await page.click("#ez-help-btn");
    await page.waitForSelector("#ez-help #ez-tour-again", { timeout: 5000 });
    if (await page.$$eval("#ez-help [data-howto]", (x) => x.length) < 6) throw new Error("Help has too few how-tos");
    await page.click('#ez-help [data-howto="build"] .ez-howto-head');
    await page.waitForSelector('#ez-help [data-show="build"]', { timeout: 5000 });
    await page.click("#ez-help-btn");
    await waitFor(() => !document.querySelector("#ez-help"), "Help closed", 5000);

    // The Map button, and back to the room
    await page.click('.es-tile[data-room="/scenes/0/rooms/1"]');
    await page.click("#ez-map");
    await at("/scenes/0", "the Map button");
    await page.click("#ez-map");
    await at("/scenes/0/rooms/1", "the Map button's way back");
    // (a view with its own way back, the words', keeps Map as Map: one way back, not two)
    await ed(() => window.editor.navigate("/text"));
    await at("/text", "the words' view");
    if (await page.$("#ez-map[data-back]") || !/^Map$/.test((await page.textContent("#ez-map")).trim())) {
      throw new Error("the top bar's Map is a second way back in the words' view");
    }
    await page.click('.es-tile[data-room="/scenes/0/rooms/1"]');
    await at("/scenes/0/rooms/1", "the strip back to Gallery");

    // A short window (1280 by 720): the strip lies down and the room gets the height
    await page.setViewportSize({ width: 1280, height: 720 });
    await waitFor(() => {
      const s = document.querySelector(".easy-strip").getBoundingClientRect();
      const m = document.querySelector(".easy-middle").getBoundingClientRect();
      return s.height <= 76 && m.height >= 580;
    }, "the strip made compact in a short window", 5000);
    await page.setViewportSize({ width: 1440, height: 900 });

    // The mode switch, both ways, on the same room
    await page.click("#ez-menu");
    await page.click('[data-item="advanced"]');
    await waitFor(() => document.querySelector(".app") && !document.querySelector(".easy"), "advanced mode", 10000);
    await at("/scenes/0/rooms/1", "advanced mode on the same room");
    await page.click("#to-simple");
    await waitFor(() => document.querySelector(".easy") && !document.querySelector(".app"), "simple mode again", 10000);
    await at("/scenes/0/rooms/1", "simple mode again on the same room");

    // What it edited still builds
    const built = await ed(() => window.editor.kit.build(window.editor.store.project).then((r) => r.ok, () => false));
    if (!built) throw new Error("the edited dungeon doesn't build");

    // The sound switch, kept through a reload; a second visit has no welcome
    if (await page.getAttribute("#ez-sound", "aria-pressed") !== "true") throw new Error("the sound isn't on at first");
    await page.click("#ez-sound");
    await waitFor(() => document.querySelector("#ez-sound").getAttribute("aria-pressed") === "false", "sound off", 5000);
    await waitFor(() => window.editor.files.autosaved > 0, "the autosave", 10000);
    await page.waitForTimeout(700);  // (the autosave writes half a second after the last change)
    await page.reload();
    await page.waitForSelector("#opening[data-ready]", { timeout: 30000 });  // (the copy kept here: one press goes on)
    await page.keyboard.press("Enter");
    await start();
    if (await page.getAttribute("#ez-sound", "aria-pressed") !== "false") throw new Error("the sound switch wasn't kept");
    if (await ed(() => window.editor.store.project.scenes[0].rooms.length) !== c1.rooms) {
      throw new Error("the autosave didn't keep + Room's room");
    }
    await page.waitForTimeout(800);
    if (await page.$("#ez-welcome")) throw new Error("the welcome showed again on a second visit");
    await page.click("#ez-sound");
    if (problems.length) throw new Error(problems.slice(0, 3).join("; "));
  } finally {
    await context.close();
  }
};
