// The ready-made items, Ocarina of Time's item icons and the uses beyond a shot (README.md, "The items' view" and
// src/items/ready.js, oot.js), in simple mode: the palette has the ready-made ones, each laid from it becomes an item
// of the project's own that checks clean (laid twice, it's one item); an item's page gives it what it's made of, what
// it costs and what flies; and with MOD_OOT_ROM, its icon is chosen from Ocarina's, read from it.
"use strict";

module.exports = async ({ page, editor, waitFor }) => {
  const OOT = process.env.MOD_OOT_ROM;
  const must = (ok, what) => { if (!ok) throw new Error(what); };
  const clean = async (what) => {
    await waitFor(() => {
      const c = window.editor.checks;
      return c.result && c.project === window.editor.store.project && !c.running && !c.waiting;
    }, "the check of " + what, 120000);
    const errors = await editor(() => window.editor.checks.result.diagnostics.filter((d) => d.level === "error"));
    must(!errors.length, `${what}: the check finds ${JSON.stringify(errors).slice(0, 500)}`);
  };
  const items = () => editor(() => window.editor.store.project.items || []);
  await page.click("#new-menu");
  await page.click('[data-item="keys.json"]');
  await waitFor(() => window.editor.store.name === "keys.json", "opening keys.json", 10000);
  await editor(() => window.editor.mode.set("simple"));
  try {
    await page.waitForSelector(".ez-backdrop", { timeout: 1500 }).then(() => page.keyboard.press("Escape"), () => null);
    await editor(() => window.editor.navigate("/scenes/0/rooms/0"));
    await page.click('[data-category="items"]');
    await page.waitForSelector('.rc-tile[data-part="item:ready:boomerang"]', { timeout: 10000 });
    if (process.env.SHOTS) await page.screenshot({ path: process.env.SHOTS + "/items-ready.png" });

    // Every one of them laid: an item each, and the project checks clean
    const had = (await items()).length;
    const lay = (ids) => editor(async (list) => {
      const pal = await import(new URL("src/rooms/palette.js", document.baseURI).href);
      const st = window.editor.store;
      const out = [];
      for (const [i, id] of list.entries()) {
        const room = st.get("/scenes/0/rooms/0");
        out.push(st.get(pal.palettePart("item:ready:" + id).place({ ptr: "/scenes/0/rooms/0", si: 0, ri: 0, room,
          project: st.project, at: [240 + 24 * i, 900], cell: null, y: 0 })));
      }
      return out;
    }, ids);
    const all = await editor(async () => (await import(new URL("src/items/ready.js", document.baseURI).href)).READY
      .map((r) => r.id));
    const laid = await lay(all);
    must(laid.every((t, i) => t && t.kind === "item" && t.item === all[i]), "laid: " + JSON.stringify(laid).slice(0, 300));
    must((await items()).length === had + all.length, "the ready-made items aren't the project's");
    await lay(["boomerang"]);
    must((await items()).length === had + all.length, "the boomerang laid twice is two items");
    await clean("every ready-made item laid");
    await waitFor(() => !document.querySelector('.rc-tile[data-part="item:ready:boomerang"]'),
                  "the boomerang the project's own in the palette", 5000);

    // An item's page: what it does, what it's made of, what it costs
    const at = (id) => editor((x) => "/items/" + window.editor.store.project.items.findIndex((i) => i.id === x), id);
    const ptr = await at("boomerang");
    const it = () => editor((p) => window.editor.store.get(p), ptr);
    await editor((p) => window.editor.navigate(p), ptr);
    await page.waitForSelector('.ch-item [data-pick="smash"]', { timeout: 8000 });
    await page.click('.ch-item [data-pick="ice"]');
    must((await it()).element === "ice", "the boomerang isn't ice: " + JSON.stringify(await it()));
    await page.$eval('.ch-item [data-slider="cost"] input', (e) => {
      e.value = "8";
      e.dispatchEvent(new Event("input", { bubbles: true }));
      e.dispatchEvent(new Event("change", { bubbles: true }));
    });
    must((await it()).cost === 8, "the boomerang's cost: " + JSON.stringify(await it()));
    if (process.env.SHOTS) await page.screenshot({ path: process.env.SHOTS + "/items-page.png" });
    // (a guard has none of a blow's numbers, and a time of its own)
    await page.click('.ch-item [data-pick="guard"]');
    const guard = await it();
    must(guard.use === "guard" && guard.element === undefined && guard.damage === undefined && guard.model === undefined &&
         guard.cost === 8, "a guard keeps what isn't its own: " + JSON.stringify(guard));
    must(await page.$('.ch-item [data-slider="seconds"]'), "a guard's page has no time");
    await clean("the boomerang made a guard");

    // Its picture from Ocarina of Time
    await page.click(".ch-item [data-oot-icons]");
    await page.waitForSelector('.ch-item [data-icon="oot:megaton_hammer"]', { timeout: 5000 });
    if (!OOT) {
      console.log("  the ready-made items: laid, changed (Ocarina's pictures need MOD_OOT_ROM)");
      return;
    }
    await page.setInputFiles("#rom-file", OOT);
    await waitFor(async () => (await import(new URL("src/app/rom.js", document.baseURI))).oot.state === "ok",
                  "Ocarina's ROM", 60000);
    await page.keyboard.press("Escape");
    await page.waitForSelector('.ch-item [data-icon="oot:megaton_hammer"] img', { timeout: 60000 });
    await page.click('.ch-item [data-icon="oot:megaton_hammer"]');
    must((await it()).icon === "oot:megaton_hammer", "its icon: " + JSON.stringify(await it()));
    if (process.env.SHOTS) await page.screenshot({ path: process.env.SHOTS + "/items-icons.png" });
    // (a ready-made one laid now has Ocarina's picture and model)
    const made = await editor(async () => {
      const m = await import(new URL("src/items/ready.js", document.baseURI).href);
      return m.readyItem(m.READY.find((r) => r.id === "hammer"));
    });
    must(made.icon === "oot:megaton_hammer" && made.model === "oot:gi_hammer/hammer", JSON.stringify(made));
    await clean("an icon of Ocarina's");
    console.log("  the ready-made items: laid, changed, and pictured from Ocarina of Time");
  } finally {
    await editor(() => window.editor.mode.set("advanced"));
  }
};
