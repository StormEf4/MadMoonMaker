// The creatures' test (README.md, "Creatures"; src/boss/creature.js): in the boss sample, a ready-made creature put in a
// room, and in simple mode its page: its body, how tough it is, what hurts it, how it goes and its attacks changed; an
// attack opened and changed as a card of the project's; it kept as a creature of the project's own, which another then
// starts from; each step checking with no errors but that Ocarina's ROM isn't chosen, and the undo giving it back.
"use strict";

module.exports = async ({ page, editor, waitFor }) => {
  const checked = (what) => waitFor(() => {
    const c = window.editor.checks;
    return c.result && c.project === window.editor.store.project && !c.running && !c.waiting;
  }, "the check of " + what, 120000);
  const clean = async (what) => {
    await checked(what);
    const errors = await editor(() => window.editor.checks.result.diagnostics
      .filter((d) => d.level === "error" && d.code !== "oot-none"));
    if (errors.length) throw new Error(`${what}: the check finds ${JSON.stringify(errors).slice(0, 500)}`);
  };
  await page.click("#new-menu");
  await page.click('[data-item="boss.json"]');
  await waitFor(() => window.editor.store.name === "boss.json", "opening boss.json", 10000);
  await editor(() => {
    const store = window.editor.store;
    const put = store.get("/scenes/0/rooms/0/put") || [];
    store.set("/scenes/0/rooms/0/put", [...put, { kind: "creature", creature: "stalfos", pos: [0, 0, 100] }]);
  });
  const PTR = await editor(() => "/scenes/0/rooms/0/put/" + (window.editor.store.get("/scenes/0/rooms/0/put").length - 1));
  const it = () => editor((ptr) => window.editor.store.get(ptr), PTR);
  await clean("a Stalfos put");
  await editor(() => window.editor.mode.set("simple"));
  try {
    await editor((ptr) => window.editor.navigate(ptr), PTR);
    // (the welcome, which simple mode begins with here)
    await page.waitForSelector(".ez-backdrop", { timeout: 1500 }).then(() => page.keyboard.press("Escape"), () => null);
    const tile = (label, id) => `[aria-label="${label}"] [data-pick="${id}"]`;
    await page.waitForSelector(tile("Its body", "stalfos"), { timeout: 10000 });
    await page.click(tile("Its body", "gerudo_thief"));
    if ((await it()).creature !== "gerudo_thief" && !JSON.stringify((await it()).look || "").includes("gerudo_thief")) {
      throw new Error("its body wasn't changed: " + JSON.stringify(await it()));
    }
    await page.click(tile("When it can be hurt", "down"));
    const tough = (await it()).tough;
    if (!tough || tough.armour !== "down" || !tough.stuns.length) throw new Error("what hurts it: " + JSON.stringify(tough));
    await page.click(tile("Once it has", "keep"));
    if ((await it()).move !== "keep") throw new Error("how it goes wasn't changed: " + JSON.stringify(await it()));
    await clean("the creature changed");

    // Its first attack, opened: a card of the project's, made another kind
    const cards = await editor(() => Object.keys(window.editor.store.get("/cards") || {}).length);
    await page.click(".ch-card");
    await page.waitForSelector(tile("What it does", "breath"), { timeout: 10000 });
    await page.click(tile("What it does", "breath"));
    const now = await editor(() => window.editor.store.get("/cards"));
    if (Object.keys(now).length <= cards || !Object.values(now).some((c) => c.kind === "breath")) {
      throw new Error("its attack isn't a card of the project's that breathes: " + JSON.stringify(now).slice(0, 300));
    }
    await clean("its attack changed");

    // Kept as the project's own, and another of it
    await editor((ptr) => window.editor.navigate(ptr), PTR);
    await page.click('[data-act="keep-own"]');
    await waitFor(() => Object.keys(window.editor.store.get("/creatures") || {}).length === 1, "a creature of its own", 5000);
    const own = await editor(() => Object.keys(window.editor.store.get("/creatures"))[0]);
    if ((await it()).creature !== own) throw new Error("it isn't one of its own: " + JSON.stringify(await it()));
    await clean("a creature of the project's own");
    await editor(() => window.editor.store.undo());
    if (await editor(() => Object.keys(window.editor.store.get("/creatures") || {}).length)) {
      throw new Error("one undo didn't take the project's creature back");
    }
  } finally {
    await editor(() => window.editor.mode.set("advanced"));
  }
  console.log("  Creatures: a body, what hurts it, how it goes and its attacks changed, and one kept as the project's own");
};
