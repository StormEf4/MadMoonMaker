// The opening (README.md, "The opening"): each time the editor opens it asks for the maker's copies of the games, in a
// browser of its own so that the first time is a first visit. First: neither chosen, nothing to go on with but Skip, the
// editor's own look; a file that's no copy of the game says so; a copy chosen, and Ocarina of Time's with it (with
// MOD_OOT_ROM; the two dropped on the window at once), dresses the page as its game, and Enter goes on to the welcome.
// Again: asked again, the ones kept here ready before makerkit is there, their pictures drawn, and one press on to the
// project as it was left. Skip: the editor's own drawings for the whole visit, nothing of the games' read, the kept ones
// still kept and taken up again from the menu, or by Build; and the next visit has them ready. Advanced mode has the same
// opening. A copy forgotten is asked for as on a first visit.
"use strict";
const fs = require("fs");

module.exports = async ({ browser, openUrl, rom }) => {
  const OOT = process.env.MOD_OOT_ROM;
  const context = await browser.newContext({ viewport: { width: 1366, height: 768 } });
  const page = await context.newPage();
  const problems = [];
  page.on("pageerror", (e) => problems.push("the page: " + e.message));
  page.on("console", (m) => m.type() === "error" && !/Failed to load resource/.test(m.text()) &&
    problems.push("the console: " + m.text().slice(0, 300)));
  const waitFor = async (test, what, ms = 60000, arg = null) => {
    try {
      await page.waitForFunction(test, arg, { timeout: ms, polling: 50 });
    } catch (e) {
      throw new Error(what + ": not within " + ms / 1000 + " s");
    }
  };
  const must = (yes, what) => {
    if (!yes) throw new Error(what);
  };
  const see = () => page.evaluate(() => {
    const e = window.editor, slot = (g) => document.querySelector(`#opening [data-copy="${g}"]`);
    return { up: !!document.querySelector("#opening"), screen: !!document.querySelector(".easy, .app"),
             mm: slot("mm") && slot("mm").dataset.state, oot: slot("oot") && slot("oot").dataset.state,
             go: document.querySelector("#op-start") && !document.querySelector("#op-start").disabled,
             look: document.documentElement.dataset.look || "own", rom: e.rom.state, kept: e.rom.kept, kit: e.status.state };
  });
  const open = async (url = openUrl) => {
    await page.goto(url);
    await waitFor(() => window.editor && window.editor.ready, "the editor's start", 30000);
    await page.waitForSelector("#opening", { timeout: 5000 });
  };
  const start = async () => {
    await page.keyboard.press("Enter");
    await waitFor(() => !document.querySelector("#opening") && document.querySelector(".easy, .app"), "the editor's screen");
  };
  try {
    // A first visit
    await open();
    let s = await see();
    must(!s.screen && s.mm === "none" && s.oot === "none" && !s.go && s.look === "own", "first: " + JSON.stringify(s));
    await page.keyboard.press("Enter");
    must((await see()).up, "Enter went on with no copy");
    await page.setInputFiles("#op-file", { name: "holiday.z64", mimeType: "application/octet-stream",
                                           buffer: Buffer.alloc(4096, 1) });
    await page.waitForSelector('#opening [data-copy="mm"][data-state="bad"] [role="alert"]', { timeout: 120000 });
    must(!(await see()).go, "a file that's no copy of the game goes on");

    // Both dropped on the window at once: each to its own slot
    const files = [rom, ...(OOT ? [OOT] : [])].map((f, i) => ({ name: ["one.z64", "two.z64"][i], at: `/dropped-${i}` }));
    await page.route("**/dropped-*", (route) => route.fulfill({ contentType: "application/octet-stream",
      body: fs.readFileSync([rom, OOT][+route.request().url().slice(-1)]) }));
    await page.evaluate(async (list) => {
      const t = new DataTransfer();
      for (const f of list) t.items.add(new File([await (await fetch(f.at)).blob()], f.name));
      window.dispatchEvent(new DragEvent("dragover", { dataTransfer: t, cancelable: true }));
      window.dispatchEvent(new DragEvent("drop", { dataTransfer: t, cancelable: true }));
    }, files);
    await waitFor((n) => document.querySelectorAll('#opening [data-copy][data-state="ready"]').length === n, "the copies",
                  120000, files.length);
    await waitFor(() => document.documentElement.dataset.look === "mm", "the game's look", 30000);
    await waitFor(() => document.activeElement && document.activeElement.id === "op-start", "Start, for Enter", 5000);
    await waitFor(() => document.querySelector('.op-moon[data-drawn="model"] canvas'), "the game's moon", 30000);
    await start();
    await page.waitForSelector("#ez-welcome", { timeout: 10000 });
    await page.click('#ez-welcome [data-example="blank"]');
    await waitFor(() => !document.querySelector("#ez-welcome") && window.editor.roomView, "a blank dungeon", 15000);
    await page.evaluate(() => window.editor.store.set("/name", "The kept one"));
    await page.waitForTimeout(1500);  // (the autosave)

    // The next visit: asked again, ready before makerkit is there, and the project as it was left
    await open();
    s = await see();
    must(!s.screen && s.mm === "ready" && (!OOT || s.oot === "ready") && s.go && s.look === "mm", "again: " + JSON.stringify(s));
    must(await page.evaluate(() => [...document.querySelectorAll("#opening .op-moon, #opening [data-copy='mm'] .cp-pic .art")]
      .every((a) => a.dataset.drawn === "model")), "the moon isn't there from the first");
    await start();
    must(await page.evaluate(() => window.editor.store.project.name) === "The kept one", "the project isn't back");
    must(!await page.$("#ez-welcome"), "the welcome on a second visit");

    // Build, pressed before the copy has been read again: it waits for it
    await page.click("#ez-build-btn");
    await page.waitForSelector("#ez-build #ez-save-patch", { timeout: 180000 });
    await page.keyboard.press("Escape");

    // Skip: the editor's own drawings for this visit, and nothing read from the kept ones
    await open();
    await page.click("#op-skip");
    await waitFor(() => !document.querySelector("#opening") && document.querySelector(".easy"), "the editor after Skip", 10000);
    await waitFor(() => window.editor.status.state === "ready", "makerkit", 120000);
    await page.waitForTimeout(700);
    s = await see();
    must(s.look === "own" && s.rom === "none" && s.kept, "after Skip: " + JSON.stringify(s));
    must(await page.evaluate(() => !document.querySelector('.easy [data-drawn="model"], .easy .art-game')),
         "after Skip a picture of the game's shows");
    await page.click("#ez-menu");
    await page.click('[data-item="copy"]');
    await page.click("#ez-copy #cp-use-kept");
    await waitFor(() => window.editor.rom.state === "ok" && document.documentElement.dataset.look === "mm",
                  "the kept ones taken up", 60000);
    must(!await page.$("#cp-use-kept"), "still offered once they're in use");
    await page.keyboard.press("Escape");

    // Advanced mode asks too, and goes on to its own screen
    await open(openUrl.replace("mode=simple", "mode=advanced"));
    must((await see()).go, "advanced: not ready");
    await start();
    must(await page.$(".app .top"), "advanced mode's screen");
    await waitFor(() => window.editor.rom.state === "ok", "advanced: the copy read", 60000);

    // Forgotten: asked for as the first time
    await page.goto(openUrl.replace("&mode", "&opening=0&mode"));
    await waitFor(() => window.editor && window.editor.rom && window.editor.rom.state === "ok", "the copy read", 120000);
    await page.click("#ez-menu");
    await page.click('[data-item="copy"]');
    await page.click('#ez-copy [data-copy="mm"] .cp-forget');
    await page.waitForSelector('#ez-copy [data-copy="mm"][data-state="none"]', { timeout: 5000 });
    await page.waitForTimeout(300);
    await open();
    s = await see();
    must(s.mm === "none" && !s.go && !s.kept, "after Forget it: " + JSON.stringify(s));
    if (problems.length) throw new Error(problems.join("; "));
    console.log(`  the opening: ${OOT ? "both games" : "Majora's Mask"} dropped on it, kept, asked for again, skipped ` +
                "and taken up, and forgotten");
  } finally {
    await context.close();
  }
};
