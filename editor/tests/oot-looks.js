// The games' floors and walls, and Ocarina of Time's music, in the editor (README.md, "The games' floors and walls" and
// "Ocarina of Time's music"): in the keys sample, the room is given a wall of Majora's Mask's from the picker and then one
// of Ocarina's, its floor one of Ocarina's too and then the maker's own again; the scene a song of its, and the boss one in its page: each step checking
// with no errors but that Ocarina's ROM isn't chosen.
"use strict";

module.exports = async ({ page, editor, waitFor }) => {
  const clean = async (what) => {
    await waitFor(() => {
      const c = window.editor.checks;
      return c.result && c.project === window.editor.store.project && !c.running && !c.waiting;
    }, "the check of " + what, 120000);
    const errors = await editor(() => window.editor.checks.result.diagnostics
      .filter((d) => d.level === "error" && d.code !== "oot-none"));
    if (errors.length) throw new Error(`${what}: the check finds ${JSON.stringify(errors).slice(0, 500)}`);
  };
  const get = (ptr) => editor((p) => window.editor.store.get(p), ptr);
  await page.click("#new-menu");
  await page.click('[data-item="keys.json"]');
  await waitFor(() => window.editor.store.name === "keys.json", "opening keys.json", 10000);
  await editor(() => window.editor.navigate("/scenes/0/rooms/0"));
  const look = (part) => `[data-ptr="/scenes/0/rooms/0/look/${part}"]`;
  const fold = await page.waitForSelector('[data-fold="look"] > .f-sec-head .f-toggle', { timeout: 20000 });
  if (await fold.getAttribute("aria-expanded") !== "true") await fold.click();
  await page.waitForSelector(look("wall"), { timeout: 10000 });
  const pick = async (part, group, id) => {
    const box = `${look(part)} [data-game="${id.slice(0, id.indexOf(":"))}"]`;
    if (await page.$eval(box + " .rv-oot-open", (b) => b.getAttribute("aria-expanded")) !== "true") {
      await page.click(box + " .rv-oot-open");
    }
    await page.selectOption(box + ' [aria-label="which place\'s"]', group);
    await page.click(`${box} [data-texture="${id}"]`);
  };
  const mm = await editor(() => import(new URL("src/manifest.js", location.href)).then((m) =>
    m.ootLists.textures.list.find((t) => t.id.startsWith("mm:") && t.use === "wall")));
  await pick("wall", mm.group, mm.id);
  if (await get("/scenes/0/rooms/0/look/wall") !== mm.id) throw new Error("the wall isn't Majora's");
  await clean("a wall of Majora's");
  await pick("wall", "forest_temple", "oot:forest_temple/wall_2");
  if (await get("/scenes/0/rooms/0/look/wall") !== "oot:forest_temple/wall_2") {
    throw new Error("the wall isn't Ocarina's: " + JSON.stringify(await get("/scenes/0/rooms/0/look")));
  }
  // (what's for this part of a room comes first)
  const ours = look("floor") + ' [data-game="oot"]';
  await page.click(ours + " .rv-oot-open");
  await page.selectOption(ours + ' [aria-label="which place\'s"]', "fire_temple");
  const first = await page.$eval(ours + " .rv-sw", (b) => b.dataset.texture);
  if (!/fire_temple\/floor_/.test(first)) throw new Error("the floor's list begins with " + first);
  await pick("floor", "fire_temple", "oot:fire_temple/floor_1");
  await clean("a room of Ocarina's looks");
  if (process.env.SHOTS) await page.screenshot({ path: process.env.SHOTS + "/oot-looks.png" });
  await page.click(look("floor") + ' [data-texture="tiles"]');
  const floor = await get("/scenes/0/rooms/0/look/floor");
  if (floor.texture !== "tiles" || String(floor.color) === "255,255,255" || floor.size !== undefined) {
    throw new Error("the maker's own floor again: " + JSON.stringify(floor));
  }

  // Its music
  await editor(() => window.editor.navigate("/scenes/0"));
  await page.waitForSelector('select[aria-label="music"]', { timeout: 10000 });
  await page.selectOption('select[aria-label="music"]', "oot:forest_temple");
  if (await get("/scenes/0/music") !== "oot:forest_temple") throw new Error("the scene's song: " + await get("/scenes/0/music"));
  const boss = await editor(() => {
    const p = window.editor.store.project;
    for (const [r, room] of p.scenes[0].rooms.entries()) {
      const k = (room.put || []).findIndex((t) => t.kind === "boss");
      if (k >= 0) return `/scenes/0/rooms/${r}/put/${k}`;
    }
    return null;
  });
  await editor(() => window.editor.mode.set("simple"));
  try {
    await editor((ptr) => window.editor.navigate(ptr), boss);
    // (the welcome, which simple mode begins with here)
    await page.waitForSelector(".ez-backdrop", { timeout: 1500 }).then(() => page.keyboard.press("Escape"), () => null);
    await page.click('[aria-label="Its music"] [data-pick="other"]');
    await page.selectOption('select[aria-label="Its song"]', "oot:ganondorf");
    if (await get(boss + "/music") !== "oot:ganondorf") throw new Error("the boss's song: " + await get(boss + "/music"));
    await clean("songs of Ocarina's");
  } finally {
    await editor(() => window.editor.mode.set("advanced"));
  }
};
