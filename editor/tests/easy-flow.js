// The flow from opening MadMoonMaker to a shared dungeon (EASY.md, "The screen"; README, "Simple mode: the frame"), in a
// browser of its own so that it's a first visit: the empty room's invite (Start with a chest arms the chest), an empty
// Items category's line and button, the map with one room (its card's button adds the next, said in the strip's
// words), Help's drawer (over the room, never resizing it; Escape and its × close it; its Show me still works),
// Build's share step once the game file is saved (the player's page beside the editor; Try it as a friend would opens
// it with this game file in; a dungeon with no way in from Termina said, and its door added), the replace toast's
// words (Opened X, and its button, Back to Y: back in the room left), and coming back (the room left, and where you
// are in a toast).
"use strict";

module.exports = async ({ browser, openUrl, rom }) => {
  const context = await browser.newContext({ acceptDownloads: true, viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();
  const problems = [];
  const listen = (p) => {
    p.on("pageerror", (e) => problems.push("the page: " + e.message));
    p.on("console", (m) => m.type() === "error" && !/Failed to load resource/.test(m.text()) &&
      problems.push("the console: " + m.text().slice(0, 300)));
  };
  listen(page);
  const ed = (fn, arg) => page.evaluate(fn, arg);
  const waitFor = async (test, what, ms = 60000, arg = null) => {
    try {
      await page.waitForFunction(test, arg, { timeout: ms, polling: 50 });
    } catch (e) {
      throw new Error(what + ": not within " + ms / 1000 + " s");
    }
  };
  const at = () => ed(() => decodeURI(location.hash.slice(1)));
  const waitToast = (re, what) => waitFor((src) => {
    const t = [...document.querySelectorAll(".toasts .toast")].pop();
    return t && new RegExp(src).test(t.innerText.replace(/\s+/g, " "));
  }, what, 10000, re.source);
  const planWidth = () => ed(() => Math.round(document.querySelector(".rc-plan").getBoundingClientRect().width));
  const open = async () => {
    await waitFor(() => window.editor && (window.editor.ready || window.editor.error), "the editor's start", 30000);
    await waitFor(() => window.editor.status.state !== "loading", "makerkit's load", 180000);
  };
  try {
    await page.goto(openUrl);
    await open();
    await page.waitForSelector("#opening", { timeout: 10000 });
    await page.setInputFiles("#op-file", rom);
    await waitFor(() => window.editor.rom.state === "ok", "the copy of the game", 120000);
    await page.click("#op-start");
    await page.waitForSelector('#ez-welcome [data-example="blank"]', { timeout: 10000 });
    await page.click('#ez-welcome [data-example="blank"]');
    await waitFor(() => !document.querySelector("#ez-welcome") && window.editor.roomView, "the blank dungeon", 15000);

    // The first empty room: its invite, whose button opens Things with the chest in hand
    await page.waitForSelector('[data-invite="empty-room"]', { timeout: 5000 });
    await page.click("[data-invite-go]");
    await waitFor(() => document.querySelector('.rc-hand[data-hand="chest"]') &&
      document.querySelector('[data-category="things"][aria-selected="true"]') &&
      !document.querySelector('[data-invite="empty-room"]'), "Start with a chest: the chest in hand, Things open", 5000);
    await page.keyboard.press("Escape");
    await waitFor(() => !document.querySelector(".rc-hand") && document.querySelector('[data-invite="empty-room"]'),
      "the chest put down: the invite back", 5000);

    // Items, with none of the project's own: its line and the button that makes one
    await page.click('[data-category="items"]');
    await page.waitForSelector('[data-empty="items"] [data-empty-go="item:new"]', { timeout: 5000 });
    await page.click('[data-empty="items"] [data-empty-go="item:new"]');
    await waitFor(() => document.querySelector('.rc-hand[data-hand="item:new"]'), "Make an item: the new item in hand",
      5000);
    await page.keyboard.press("Escape");
    await page.click('[data-category="ground"]');

    // Help: a drawer over the room's right side that doesn't resize it; Escape and its × close it; Show me still works
    const w0 = await planWidth();
    await page.click("#ez-help-btn");
    await page.waitForSelector("#ez-help.ez-drawer", { timeout: 5000 });
    await page.waitForTimeout(400);  // (the room would have been laid out again by now)
    const w1 = await planWidth();
    if (Math.abs(w1 - w0) > 1) throw new Error(`Help resized the room: ${w0} wide, then ${w1}`);
    await page.keyboard.press("Escape");
    await waitFor(() => !document.querySelector("#ez-help"), "Escape closing Help", 5000);
    await page.click("#ez-help-btn");
    await page.waitForSelector("#ez-help", { timeout: 5000 });
    const show = await page.$("#ez-help [data-show]");
    if (show) {
      await show.click();
      await waitFor(() => {
        const c = document.querySelector('[data-tour-card="show"]');
        return c && c.style.visibility === "visible";
      }, "Show me's card", 5000);
      await page.waitForTimeout(200);  // (its keys are listened to from the frame after it shows, as a person would)
      await page.keyboard.press("Escape");
      await waitFor(() => !document.querySelector('[data-tour-card="show"]') && document.querySelector("#ez-help"),
        "Escape ending Show me and keeping Help", 5000);
    }
    await page.click('#ez-help [aria-label="Close help"]');
    await waitFor(() => !document.querySelector("#ez-help"), "Help's × closing it", 5000);

    // The map with one room: its card invites the next, in the strip's words
    await page.click("#ez-map");
    await page.waitForSelector('[data-map-empty="one-room"] [data-act="add-room"]', { timeout: 10000 });
    await page.click('[data-map-empty="one-room"] [data-act="add-room"]');
    await waitFor(() => window.editor.store.project.scenes[0].rooms.length === 2, "the map's Add a room beside it", 5000);
    await waitToast(/^Added a room beside Room 1, joined to it by a door\./, "the map's + Room toast");
    if (await page.$('[data-map-empty="one-room"]')) throw new Error("the one-room card stayed with two rooms");
    await page.click("#ez-map");
    await page.click('.es-tile[data-room="/scenes/0/rooms/1"]');
    await waitFor(() => window.editor.roomView && window.editor.roomView.ptr === "/scenes/0/rooms/1", "room 2", 10000);

    // Build: a blank dungeon's game begins in it, so nobody needs a way in; saved as a ROM, what opens it is said
    await page.click("#ez-build-btn");
    await page.waitForSelector("#ez-build #ez-save-patch", { timeout: 180000 });
    if (!(await page.$('#ez-build [data-way="dungeon"][aria-checked="true"]'))) {
      throw new Error("a blank dungeon's game doesn't begin in it");
    }
    if (await page.$("#ez-build [data-way-in]")) throw new Error("Build asks for a way in to a game that begins in the dungeon");
    const [z64] = await Promise.all([page.waitForEvent("download"), page.click("#ez-build #ez-save-copy")]);
    await z64.delete();  // (the whole game: never kept)
    await page.waitForSelector('#ez-build #ez-save-copy[data-saved="1"]', { timeout: 5000 });
    const next = await ed(() => ({ title: document.querySelector("#ez-build h2").textContent,
      words: document.querySelector("#ez-open-rom").innerText }));
    if (!/\.z64$/.test(z64.suggestedFilename()) || next.title !== "Your ROM is saved" ||
        !next.words.includes(z64.suggestedFilename()) || !/Rosalie's Mupen GUI/.test(next.words) ||
        !/begins in your dungeon/.test(next.words)) {
      throw new Error(`the ROM's next step, ${z64.suggestedFilename()}: ${JSON.stringify(next)}`);
    }

    // Beginning in Clock Town instead: made again; no way in from Termina yet, said; once the file to share is saved, the
    // share step; and the way in's door added
    await page.click('#ez-build [data-way="town"]');
    await page.waitForSelector('#ez-build #ez-save-copy:not([data-saved])', { timeout: 180000 });
    if (await ed(() => window.editor.store.project.begin) !== "town") throw new Error("In Clock Town didn't stay chosen");
    if (await page.$("#ez-share")) throw new Error("Build showed the share step before the game file was saved");
    if (!(await page.$('#ez-build [data-way-in="none"] #ez-add-way-in'))) {
      throw new Error("Build didn't say nobody can get in (a dungeon with no door in Termina)");
    }
    const [dl] = await Promise.all([page.waitForEvent("download"), page.click("#ez-build #ez-save-patch")]);
    if (!/\.bps$/.test(dl.suggestedFilename())) throw new Error("Save it saved " + dl.suggestedFilename());
    await page.waitForSelector('#ez-build #ez-save-patch[data-saved="1"]', { timeout: 5000 });
    await page.waitForSelector("#ez-build #ez-share", { timeout: 5000 });
    const share = await ed(() => ({ words: document.querySelector("#ez-share").innerText,
      href: document.querySelector("#ez-open-player").href, title: document.querySelector("#ez-build h2").textContent }));
    if (share.title !== "Your game file is saved") throw new Error("Build's title once saved: " + share.title);
    if (!/game file, .+\.bps/.test(share.words) || !/player's page/.test(share.words)) {
      throw new Error("the share step's words: " + JSON.stringify(share.words));
    }
    if (!/\/dist\/play\/$/.test(share.href)) throw new Error("Open the player's page goes to " + share.href);
    const fits = await ed(() => {
      const r = document.querySelector("#ez-build").getBoundingClientRect();
      return r.top >= 0 && r.bottom <= innerHeight;
    });
    if (!fits) throw new Error("Build's dialog with the share step doesn't fit the window");
    // Try it as a friend would: the player's page, with this game file already in it
    const [tab] = await Promise.all([context.waitForEvent("page"), page.click("#ez-try-player")]);
    listen(tab);
    try {
      await tab.waitForFunction(() => window.playerPage && window.playerPage.dungeon &&
        window.playerPage.dungeon.state === "ok" && window.playerPage.game.state === "ok", null,
        { timeout: 60000, polling: 100 });
      const steps = await tab.$eval(".pp-steps", (e) => e.innerText);
      if (!/from the maker/.test(steps)) throw new Error("the player's page didn't say the file came from the maker");
      await tab.waitForFunction(() => /every checksum checked/.test(document.querySelector(".pp-steps").innerText), null,
        { timeout: 60000 });
    } catch (e) {
      throw new Error("Try it as a friend would: " + e.message.split("\n")[0]);
    } finally {
      await tab.close();
    }
    // The way in: a door in Termina, and the game file made again
    await page.click("#ez-add-way-in");
    await page.waitForSelector("#ez-build #ez-save-patch:not([data-saved])", { timeout: 180000 });
    if (await page.$('[data-way-in="none"]')) throw new Error("the way in stayed missing after its door was added");
    const ways = await ed(() => (window.editor.store.project.places || []).filter((p) => p.to &&
      p.to.scene === window.editor.store.project.scenes[0].name).length);
    if (ways !== 1) throw new Error(`Add a door in Termina: ${ways} ways in`);
    await page.keyboard.press("Escape");
    await waitFor(() => !document.querySelector("#ez-build"), "Build closed", 5000);

    // An example over the project: the toast names both, and Undo comes back to the room left
    await page.click("#ez-menu");
    await page.click('[data-item="examples"]');
    await page.click('#ez-welcome [data-example="lantern.json"]');
    await waitToast(/^Opened The Lantern Keep\. ?Back to A new project$/, "the replace toast");
    await page.click(".toasts .toast button");
    await waitToast(/^Back to A new project\.$/, "Undo's toast");
    await waitFor(() => window.editor.store.project.scenes[0].rooms.length === 2 &&
      decodeURI(location.hash.slice(1)) === "/scenes/0/rooms/1", "Undo back in room 2", 10000);

    // A template over the project: a new project of the maker's own (no file name: Save asks for one), the template's
    // rooms, the toast in its words, and Undo back to the project left
    await page.click("#ez-menu");
    await page.click('[data-item="new"]');
    await page.click('#ez-welcome [data-template="keys.json"]');
    await waitToast(/^Started from a dungeon of keys\. ?Back to A new project$/, "the template's toast");
    if (await ed(() => window.editor.store.name) !== "") throw new Error("a template opened with a file name");
    if (await ed(() => window.editor.store.project.scenes[0].rooms.length) < 5) {
      throw new Error("the template's rooms didn't open");
    }
    await page.click(".toasts .toast button");
    await waitToast(/^Back to A new project\.$/, "Undo's toast after the template");
    await waitFor(() => window.editor.store.project.scenes[0].rooms.length === 2 &&
      decodeURI(location.hash.slice(1)) === "/scenes/0/rooms/1", "Undo back from the template", 10000);

    // Closed and come back: the room left, and where you are
    const t = Date.now();
    await ed(() => window.editor.store.set("/about", "made in the flow test"));
    await waitFor((t0) => window.editor.files.autosaved > t0, "the autosave", 10000, t);
    await page.reload();
    await page.waitForSelector("#opening[data-ready]", { timeout: 30000 });  // (the copy kept here: one press goes on)
    await page.keyboard.press("Enter");
    await open();
    if (await at() !== "/scenes/0/rooms/1") throw new Error("came back at " + (await at()) + ", not the room left");
    await waitToast(/^Welcome back to A new project\. You're in Room 2, where you left off\. Next: /, "the welcome back");
    if (await page.$("#ez-welcome")) throw new Error("the welcome showed on coming back");
    if (problems.length) throw new Error(problems.join("; "));
  } finally {
    await context.close();
  }
};
