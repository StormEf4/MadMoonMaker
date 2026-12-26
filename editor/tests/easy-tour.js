// The tour (README.md, "Simple mode: the frame"), played by the mouse in a browser of its own, so that it's a first
// visit: the welcome's first choice, Take the tour, makes a blank dungeon and shows the first step; each step is done
// as its card says, with the spotlight checked on what the card names (a ring round it), and waits on the project:
// the floor raised (Ground, Raise, a drag), Skip and Back, a chest holding a small key (Things, Chest, a click, the key
// in its bubble), the tour stopped with Escape and taken up again from Help where it stopped, + Room, the door locked
// with the key on the map, an enemy in the new room, and Build's game file. The project at the end has two rooms, a
// door a small key opens, a chest holding that key, an enemy and the raised floor; it checks clean and builds. Then
// Help's Show me puts the spotlight on + Room. It prints the clicks the tour took and its time.
"use strict";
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
  const card = (id, what, phase = null) => waitFor(([i, ph]) => {
    const c = document.querySelector(`[data-tour-card="${i}"]`);
    return c && c.style.visibility !== "hidden" && (!ph || c.dataset.phase === ph);
  }, what, 15000, [id, phase]);
  // The spotlight's ring round an element (the first the selector finds), or round what shows of it in the palette
  const spot = (sel, what) => waitFor((s) => {
    const el = document.querySelector(s);
    if (!el) return false;
    const r = el.getBoundingClientRect();
    const box = el.closest(".rc-parts"), p = box ? box.getBoundingClientRect() : r;
    const top = Math.max(r.top, p.top), bottom = Math.min(r.bottom, p.bottom);
    return [...document.querySelectorAll(".et-ring")].some((g) => {
      const b = g.getBoundingClientRect();
      return b.left <= r.left + 4 && b.top <= top + 4 && b.right >= r.right - 4 && b.bottom >= bottom - 4 &&
        b.bottom <= bottom + 12;
    });
  }, "the spotlight on " + what, 8000, sel);
  // A cell of the room shown, on the screen
  const cell = (c, r) => ed(([cc, rr]) => {
    const [x, y] = window.editor.roomView.clientOfCell(cc, rr);
    return { x, y };
  }, [c, r]);
  const checked = () => waitFor(() => {
    const c = window.editor.checks;
    return c.result && c.project === window.editor.store.project && !c.running && !c.waiting;
  }, "the check", 120000);
  try {
    await page.goto(openUrl);
    await waitFor(() => window.editor && (window.editor.ready || window.editor.error), "the editor's start", 30000);
    await waitFor(() => window.editor.status.state !== "loading", "makerkit's load", 180000);

    // The opening: the copy of the game; then the welcome, whose first choice is the tour
    await page.waitForSelector("#opening", { timeout: 10000 });
    await page.setInputFiles("#op-file", rom);
    await waitFor(() => window.editor.rom.state === "ok", "the copy of the game", 120000);
    await page.click("#op-start");
    await page.waitForSelector("#ez-welcome #ez-take-tour", { timeout: 10000 });
    if (!await ed(() => document.querySelector("#ez-welcome .ez-chooser button") ===
                        document.querySelector("#ez-take-tour"))) throw new Error("the tour isn't the first choice");
    const t0 = Date.now();
    await click("#ez-take-tour");
    await card("look", "the tour's first card");
    const start = await ed(() => ({ name: window.editor.store.project.name, rooms: window.editor.store.project.scenes
      .map((s) => s.rooms.length), at: decodeURI(location.hash.slice(1)), welcome: !!document.querySelector("#ez-welcome") }));
    if (start.name !== "My first dungeon" || start.rooms.join() !== "1" || start.at !== "/scenes/0/rooms/0" ||
        start.welcome) throw new Error("the tour didn't start on a blank dungeon: " + JSON.stringify(start));
    await spot(".rc-palette", "the palette");
    await spot(".rc-peek", "the 3D view");

    // 1. Your room: Next
    await click('[data-tour="next"]');
    await card("raise", "the step Raise the floor");

    // 2. Raise the floor: Ground, Raise, a drag across the floor
    await click('[data-category="ground"]');
    await spot('[data-part="raise"]', "Raise");
    await click('[data-part="raise"]');
    await waitFor(() => {  // (the ring round the room itself, inside the plan)
      const p = document.querySelector(".rc-plan").getBoundingClientRect();
      return [...document.querySelectorAll(".et-ring")].some((g) => {
        const b = g.getBoundingClientRect();
        return b.left >= p.left - 8 && b.right <= p.right + 8 && b.top >= p.top - 8 && b.bottom <= p.bottom + 8 &&
          b.width > 100;
      });
    }, "the spotlight on the room", 8000);
    const a = await cell(2, 3), b = await cell(3, 3);
    await page.mouse.move(a.x, a.y);
    await page.mouse.down();
    await page.mouse.move((a.x + b.x) / 2, a.y, { steps: 4 });
    await page.mouse.move(b.x, b.y, { steps: 4 });
    await page.mouse.up();
    clicks++;
    await card("raise", "Raise the floor said done", "did");
    await card("chest", "the step A chest with a key (by itself)");

    // Skip and Back
    await click('[data-tour="skip"]');
    await card("room", "Skip going on to A second room");
    await click('[data-tour="back"]');
    await card("chest", "Back going back to A chest with a key", "do");

    // 3. A chest holding a small key: Things, Chest, a click on the floor, the key in its bubble
    await click('[data-category="things"]');
    await spot('[data-part="chest"]', "Chest");
    await click('[data-part="chest"]');
    const c0 = await cell(0, 3);
    await page.mouse.click(c0.x, c0.y);
    clicks++;
    await spot('[data-bubble="chest"] [data-item="GI_KEY_SMALL"]', "the small key in the chest's bubble");
    await click('[data-bubble="chest"] [data-item="GI_KEY_SMALL"]');
    await card("chest", "A chest with a key said done", "did");
    await card("room", "the step A second room");

    // Escape stops it (the chest's choosing first: Escape is the room's while it has a use there)
    for (let i = 0; i < 4 && await page.$(".et-card"); i++) {
      await page.keyboard.press("Escape");
      await page.waitForTimeout(150);
    }
    if (await page.$(".et-card")) throw new Error("Escape didn't stop the tour");
    const kept = await ed(() => JSON.parse(localStorage.getItem("maker.tour")));
    if (!kept || kept.status !== "stopped" || kept.step !== 3) throw new Error("the tour kept " + JSON.stringify(kept));
    const stoppedSaid = () => [...document.querySelectorAll(".toast")].some((t) => /tour stopped/.test(t.textContent));
    await waitFor(stoppedSaid, "the toast saying where the tour stopped", 3000);

    // ... and Help takes it up again where it stopped
    await click("#ez-help-btn");
    await page.waitForSelector('#ez-help [data-help-tour="stopped"] #ez-tour-go', { timeout: 5000 });
    await click("#ez-tour-go");
    await card("room", "the tour taken up again at A second room");
    if (await ed(() => [...document.querySelectorAll(".toast")].some((t) => /tour stopped/.test(t.textContent)))) {
      throw new Error("the tour went on, and its toast still offered to go on");
    }
    await click("#ez-help-btn");
    await waitFor(() => !document.querySelector("#ez-help"), "Help closed", 5000);

    // 4. + Room
    await spot("#es-add-room", "+ Room");
    await click("#es-add-room");
    await card("room", "A second room said done", "did");
    await card("lock", "the step Lock the door");

    // 5. The door locked with the key, on the map
    await spot("#ez-map", "Map");
    await click("#ez-map");
    await waitFor(() => decodeURI(location.hash.slice(1)) === "/scenes/0", "the map", 10000);
    await spot("[data-door]", "the door on the map");
    await click('[data-door="0"]');
    await spot('[data-chosen="door"] [data-pick="key"]', "Small key");
    await click('[data-chosen="door"] [data-pick="key"]');
    await card("lock", "Lock the door said done", "did");
    await card("enemy", "the step An enemy");

    // 6. An enemy in the new room: its tile in the strip, Enemies, one of them, a click on the floor
    await spot('.es-tile[data-room="/scenes/0/rooms/1"]', "the new room's tile");
    await click('.es-tile[data-room="/scenes/0/rooms/1"]');
    await waitFor(() => decodeURI(location.hash.slice(1)) === "/scenes/0/rooms/1" && window.editor.roomView &&
                        window.editor.roomView.ptr === "/scenes/0/rooms/1", "the new room", 10000);
    await click('[data-category="enemies"]');
    await spot(".rc-tiles", "the enemies");
    await click('.rc-tile[data-part^="enemy:"]');
    const c1 = await cell(1, 2);
    await page.mouse.click(c1.x, c1.y);
    clicks++;
    await card("enemy", "An enemy said done", "did");
    await card("build", "the step Build your game");

    // 7. Build: the game file ready, then the tour's last card
    await spot("#ez-build-btn", "Build");
    await click("#ez-build-btn");
    await page.waitForSelector("#ez-build #ez-save-patch", { timeout: 180000 });
    await card("end", "the tour's last card");
    const secs = (Date.now() - t0) / 1000;
    await click('[data-tour="done"]');
    await waitFor(() => !document.querySelector(".et-card"), "the tour closed", 5000);
    if ((await ed(() => JSON.parse(localStorage.getItem("maker.tour")))).status !== "finished") {
      throw new Error("the tour isn't kept as finished");
    }
    await page.click("#ez-build .ez-x");

    // The project: two rooms, a door a small key opens, a chest holding it, an enemy, the raised floor
    const made = await ed(() => {
      const s = window.editor.store.project.scenes[0];
      const heights = new Set();
      const r0 = s.rooms[0];
      for (const row of r0.cells) for (const ch of row) heights.add(JSON.stringify(r0.legend[ch]));
      return {
        rooms: s.rooms.length,
        locked: (s.doors || []).filter((d) => d.lock && typeof d.lock === "object" && "key" in d.lock).length,
        keys: s.rooms.flatMap((r) => r.put || []).filter((t) => t.kind === "chest" && t.item === "GI_KEY_SMALL").length,
        enemies: (s.rooms[1].put || []).filter((t) => t.kind === "enemy").length,
        floors: heights.size,
      };
    });
    if (made.rooms !== 2 || made.locked !== 1 || made.keys !== 1 || made.enemies < 1 || made.floors < 2) {
      throw new Error("the tour's dungeon: " + JSON.stringify(made));
    }
    await checked();
    const diags = await ed(() => window.editor.checks.result.diagnostics.map((d) => `${d.level} ${d.code}: ` +
                                                                              d.message.slice(0, 120)));
    if (diags.length) throw new Error("the tour's dungeon doesn't check clean: " + diags.join("; "));
    if (!await ed(() => window.editor.checks.result.ok)) throw new Error("the tour's dungeon's check isn't ok");
    const built = await ed(() => window.editor.kit.build(window.editor.store.project).then((r) => r.ok, () => false));
    if (!built) throw new Error("the tour's dungeon doesn't build");
    console.log(`  (the tour: ${clicks} clicks and drags, ${secs.toFixed(1)} s from Take the tour to the last card)`);

    // Help's Show me: the spotlight on + Room, and Got it; Help offers the tour again
    await page.click("#ez-help-btn");
    await page.waitForSelector('#ez-help [data-help-tour="finished"] #ez-tour-again', { timeout: 5000 });
    await page.click('#ez-help [data-howto="room"] .ez-howto-head');
    await page.click('#ez-help [data-show="room"]');
    await card("show", "Show me's card");
    await spot("#es-add-room", "+ Room, from Show me");
    await page.click('[data-tour-card="show"] .et-next');
    await waitFor(() => !document.querySelector(".et-card, .et-ring"), "Show me put away", 5000);
    if (problems.length) throw new Error(problems.slice(0, 3).join("; "));
  } catch (e) {
    await page.screenshot({ path: path.join(work, "easy-tour-failed.png") }).catch(() => {});
    throw e;
  } finally {
    await context.close();
  }
};
