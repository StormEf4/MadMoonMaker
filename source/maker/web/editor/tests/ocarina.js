// Ocarina of Time's models in simple mode (README.md, "The game's models"): the shelf's other game, its kinds and a
// search in it, one of its people put in a room; without the maker's own copy of that game, one hint that asks for it
// (and Build the same), whose click opens the place to choose it. With your copy (MOD_OOT_ROM: US 1.0): the hint goes,
// the picture is read from it, the dungeon builds, and Build says what a friend sees with that game and without.
"use strict";

module.exports = async ({ page, simpleUrl, editor, waitFor }) => {
  const R = "/scenes/0/rooms/0";
  const OOT = process.env.MOD_OOT_ROM;
  await page.goto(simpleUrl);
  await waitFor(() => window.editor && (window.editor.ready || window.editor.error), "the editor's start", 30000);
  await waitFor(() => window.editor.status.state !== "loading", "makerkit's load", 180000);
  await editor(() => fetch("../samples/rooms.json").then((r) => r.text())
    .then((t) => window.editor.store.load(JSON.parse(t), { name: "rooms.json", text: t })));
  await editor((p) => window.editor.navigate(p), R);
  await waitFor(() => window.editor.roomView && window.editor.roomView.plan, "the room", 10000);
  const checked = async (what) => {
    await waitFor(() => {
      const c = window.editor.checks;
      return c.result && c.project === window.editor.store.project && !c.running && !c.waiting;
    }, "the check of " + what, 120000);
    return editor(() => window.editor.checks.result.diagnostics.filter((d) => d.level === "error").map((d) => d.code));
  };
  await editor(async () => (await import(new URL("src/app/rom.js", document.baseURI))).forgetRom("oot"));

  // The shelf's other game: its own kinds, a search, and one of its people held and put
  await page.click('.rc-cat[data-category="models"]');
  await page.click('[data-md-game="oot"]');
  await page.waitForSelector('.md-shelf[data-shelf="oot"] [data-group="people"]', { timeout: 5000 });
  await page.waitForSelector('[data-md-rom="oot"]', { timeout: 5000 });
  await page.fill(".md-search", "saria");
  const tile = '.rc-tile[data-part="model:oot:sa/gSariaSkel"]';
  await page.waitForSelector(tile, { timeout: 5000 });
  const count = () => editor((p) => (window.editor.store.get(p + "/put") || []).length, R);
  for (const cell of [[2, 1], [2, 3]]) {
    const n = await count();
    await page.click(tile);
    await waitFor(() => window.editor.roomView.plan.d.placing, "holding Saria", 5000);
    const at = await editor(([c, r]) => window.editor.roomView.clientOfCell(c, r), cell);
    await page.mouse.move(at[0], at[1]);
    await page.mouse.down();
    await page.mouse.up();
    await waitFor(([p, k]) => (window.editor.store.get(p + "/put") || []).length === k + 1, "Saria put", 5000, [R, n]);
    await page.keyboard.press("Escape");
  }

  // Without that game: one hint for the two of them, and its click opens the place to choose it
  const codes = await checked("two of Ocarina's people");
  if (codes.join() !== "oot-none,oot-none") throw new Error("without Ocarina's ROM the check finds " + codes.join());
  await page.click("#ez-build-btn");
  await page.waitForSelector('#ez-build [data-code="oot-none"]', { timeout: 60000 });
  const hints = await page.locator('#ez-build [data-code="oot-none"]').count();
  if (hints !== 1) throw new Error(`${hints} hints say Ocarina's copy is missing, not one`);
  await page.click('#ez-build [data-code="oot-none"]');
  await page.waitForSelector('#ez-copy [data-choose="oot"]', { timeout: 5000 });
  if (!OOT) {
    await page.keyboard.press("Escape");
    console.log("  Ocarina of Time's models: one hint asks for the game (the rest needs MOD_OOT_ROM)");
    return;
  }

  // With it: the hint goes, her picture is read from it, and Build, its file to share saved, says what a friend sees
  await page.setInputFiles("#rom-file", OOT);
  await page.waitForSelector('#ez-copy [data-copy="oot"][data-state="ready"]', { timeout: 60000 });
  await page.keyboard.press("Escape");
  await waitFor(() => window.editor.checks.result && !window.editor.checks.result.diagnostics
    .some((d) => d.level === "error"), "the check with Ocarina's ROM", 60000);
  await waitFor(async () => (await import(new URL("src/app/rom.js", document.baseURI))).oot.state === "ok",
                "Ocarina's ROM kept", 5000);
  await page.click("#ez-build-btn");
  await page.waitForSelector("#ez-build #ez-save-patch", { timeout: 120000 });
  const [bps] = await Promise.all([page.waitForEvent("download"), page.click("#ez-build #ez-save-patch")]);
  await bps.delete();
  await page.waitForSelector('#ez-build [data-needs="oot"]', { timeout: 5000 });
  if (process.env.SHOTS) await page.screenshot({ path: process.env.SHOTS + "/ocarina-build.png" });
  await page.keyboard.press("Escape");
  console.log("  Ocarina of Time's models: found, put, asked for, read, and built in");
};
