// The games' dungeons on the welcome (easy/temples.js, makerkit/temple.py): a card for every one makerkit has, its game's
// tab at a time, the temples and the smaller ones apart. With a copy of the game chosen, a card builds its dungeon in the
// worker and opens it as a new project with no file name; the check finds nothing wrong and it builds; Undo goes back.
// With no copy chosen, a card asks for it and goes on once it's there. One of Ocarina of Time's asks for that game's copy
// too, and with MOD_OOT_ROM (US 1.0) it's chosen and the dungeon opens, a smaller one as well.
module.exports = async ({ page, browser, simpleUrl, rom, waitFor }) => {
  const waitToast = (re, what, ms = 60000) => waitFor((s) => [...document.querySelectorAll(".toasts .toast")]
    .some((t) => new RegExp(s).test(t.textContent)), what, ms, re.source);
  await page.goto(simpleUrl);
  await waitFor(() => window.editor && window.editor.ready && window.editor.rom.state === "ok", "the editor and the ROM",
    180000);
  const before = await page.evaluate(() => window.editor.store.project.name);
  await page.click("#ez-menu");
  await page.click('[data-item="dungeons"]');
  await page.waitForSelector('#ez-welcome [data-temple="woodfall"]');
  const known = await page.evaluate(async () => (await window.editor.kit.call("temple.temples")).temples);
  for (const game of ["oot", "mm"]) {
    await page.click(`#ez-welcome [data-dungeons="${game}"]`);
    await page.waitForSelector(`#ez-welcome .temples[data-game="${game}"]`);
    for (const small of [false, true]) {
      const ids = await page.$$eval(`#ez-welcome .temples${small ? ".small" : ":not(.small)"} [data-temple]`,
                                    (els) => els.map((e) => e.dataset.temple));
      const want = known.filter((t) => (t.game || "mm") === game && !!t.small === small).map((t) => t.id);
      if (!want.length || ids.join() !== want.join()) throw new Error(`the ${game} cards are ${ids}, makerkit's ${want}`);
    }
  }
  const t = Date.now();
  await page.click('#ez-welcome [data-temple="woodfall"]');
  await waitToast(/^Started from Woodfall Temple\. ?Back to /, "the temple's toast");
  const took = Date.now() - t;
  const got = await page.evaluate(() => ({ name: window.editor.store.project.name, file: window.editor.store.name,
    rooms: window.editor.store.project.scenes[0].rooms.length }));
  if (got.file !== "" || got.rooms < 10 || got.name !== "Woodfall Temple") throw new Error(JSON.stringify(got));
  if (took > 40000) throw new Error(`the temple took ${took} ms`);
  await page.evaluate(() => { window.temple = window.editor.store.project; });
  await page.click(".toasts .toast button");
  await waitFor((n) => window.editor.store.project.name === n, "Undo back", 10000, before);
  const res = await page.evaluate(async () => {
    const r = await window.editor.kit.build(window.temple);
    return { ok: r.ok, error: r.error || null, bad: (r.diagnostics || []).filter((d) => d.level !== "info").length };
  });
  if (!res.ok || res.bad) throw new Error("the temple doesn't build clean: " + JSON.stringify(res));

  // Ocarina of Time's: that game's copy is asked for, and the dungeon opens once it's there
  await page.click("#ez-menu");
  await page.click('[data-item="new"]');
  await page.click('#ez-welcome [data-way="dungeons"]');
  await page.click('#ez-welcome [data-dungeons="oot"]');
  await page.click('#ez-welcome [data-temple="forest"]');
  await page.waitForSelector("#ez-copy #ez-copy-both");
  const oot = process.env.MOD_OOT_ROM;
  if (oot) {
    await page.setInputFiles("#rom-file", oot);
    await waitFor(() => window.editor.store.project.name === "Forest Temple", "the Forest Temple", 180000);
    const bad = await page.evaluate(async () => {
      const r = await window.editor.kit.build(window.editor.store.project);
      return r.ok ? null : r.error || "refused";
    });
    if (bad) throw new Error("the Forest Temple doesn't build: " + bad);
    await page.click("#ez-menu");
    await page.click('[data-item="dungeons"]');
    await page.click('#ez-welcome [data-temple="icecavern"]');  // (Ocarina of Time's tab, where it was left)
    await waitFor(() => window.editor.store.project.name === "Ice Cavern", "the Ice Cavern", 60000);
  }

  // No copy of the game yet: the card asks for it, and the temple opens once it's chosen
  const context = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  try {
    const p = await context.newPage();
    await p.goto(simpleUrl);
    await p.waitForFunction(() => window.editor && window.editor.ready, null, { timeout: 60000 });
    await p.click('#ez-welcome [data-way="dungeons"]');
    await p.click('#ez-welcome [data-temple="snowhead"]');
    await p.waitForSelector('#ez-copy [data-choose="mm"]');
    await p.setInputFiles("#rom-file", rom);
    await p.waitForFunction(() => window.editor.store.project.name === "Snowhead Temple", null, { timeout: 180000 });
  } finally {
    await context.close();
  }
  console.log(`  a temple opened from its card in ${(took / 1000).toFixed(1)} s`);
};
