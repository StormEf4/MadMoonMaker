// The boss, items and text part's test of the items (README.md, "The boss, items and text"): in the items sample, an
// item's icon painted in its view (a stroke of the pencil) and its use changed (its numbers following), the vault's
// chest of the project's berry in its inspector (the project's items by their pictures, the berry's marked) holding the
// wand once its picture's clicked, a flag item made in a project with no flag (a flag made for it, the same step), the
// project still checking clean and building.
"use strict";

module.exports = async ({ page, editor, waitFor }) => {
  const checked = (what) => waitFor(() => {
    const c = window.editor.checks;
    return c.result && c.project === window.editor.store.project && !c.running && !c.waiting;
  }, "the check of " + what, 120000);
  const clean = async (what) => {
    await checked(what);
    const errors = await editor(() => window.editor.checks.result.diagnostics.filter((d) => d.level === "error"));
    if (errors.length) throw new Error(`${what}: the check finds ${JSON.stringify(errors).slice(0, 500)}`);
  };
  const p = () => editor(() => window.editor.store.project);
  await page.click("#new-menu");
  await page.click('[data-item="items.json"]');
  await waitFor(() => window.editor.store.name === "items.json", "opening items.json", 10000);
  await checked("items.json");

  // The berry's icon: a stroke of the pencil along its top row (clear in the sample), one step of the undo
  await editor(() => window.editor.navigate("/items/0"));
  await page.waitForSelector(".item-view .ip-grid");
  const before = (await p()).items[0].icon;
  if (!/^\.+$/.test(before.rows[0])) throw new Error("the berry's top row isn't clear in the sample");
  const box = await (await page.$(".item-view .ip-grid")).boundingBox();
  const cell = box.width / 32;
  const v0 = await editor(() => window.editor.store.version);
  await page.mouse.move(box.x + cell * 2.5, box.y + cell * 0.5);
  await page.mouse.down();
  await page.mouse.move(box.x + cell * 6.5, box.y + cell * 0.5, { steps: 6 });
  await page.mouse.up();
  await waitFor(() => window.editor.store.project.items[0].icon.rows[0] !== "." .repeat(32), "the stroke", 5000);
  const row = (await p()).items[0].icon.rows[0];
  if (!/^\.\.[^.]{5}\.+$/.test(row)) throw new Error("the stroke didn't paint cells 3 to 7 of the top row: " + row);
  if (await editor(() => window.editor.store.version) !== v0 + 1) throw new Error("the stroke isn't one step");

  // Its use: from a heal to magic (an amount of its own), then a shot (its numbers, no amount)
  await page.click('.item-view [data-use-kind="magic"]');
  let it = (await p()).items[0];
  if (it.use !== "magic" || !(it.amount > 0)) throw new Error("its use isn't magic: " + JSON.stringify(it).slice(0, 99));
  if (!await page.$('.item-view [data-ptr="/items/0/amount"]')) throw new Error("the magic's amount isn't shown");
  await page.click('.item-view [data-use-kind="shot"]');
  it = (await p()).items[0];
  if (it.use !== "shot" || it.amount !== undefined) throw new Error("its use isn't a shot: " + JSON.stringify(it));
  await page.fill('.item-view [data-ptr="/items/0/damage"] input.num', "5");
  if ((await p()).items[0].damage !== 5) throw new Error("the shot's damage wasn't changed");
  await clean("items.json with an icon painted and a use changed");
  const built = await editor(() => window.editor.kit.build(window.editor.store.project).then(
    (a) => ({ ok: a.ok, size: a.patch ? a.patch.length : 0, error: a.error || null }),
    (e) => ({ ok: false, error: String(e.message || e) })));
  if (!built.ok || !built.size) throw new Error("items.json edited doesn't build: " + JSON.stringify(built));

  // The vault's chest of the berry: the project's items by their pictures beside its list, the berry's marked; the wand
  // picked by its picture, the list and the inspector's words naming it
  const chest = await editor(() => "/scenes/1/rooms/0/put/" +
    window.editor.store.project.scenes[1].rooms[0].put.findIndex((t) => t.kind === "chest"));
  await editor(() => window.editor.navigate("/scenes/1/rooms/0"));
  await editor((c) => window.editor.select(c), chest);
  await page.waitForSelector(`.inspector .pp-insp[data-kind="chest"][data-ptr="${chest}"] .pp-own [data-item]`,
                             { timeout: 8000 });
  const tiles = await editor(() => [...document.querySelectorAll(".inspector .pp-own [data-item]")].map((b) => ({
    item: b.dataset.item, on: b.getAttribute("aria-checked") === "true", pic: !!b.querySelector("img, .art") })));
  const refs = (await p()).items.map((x) => x.id || x.name);
  if (tiles.map((x) => x.item).join() !== refs.join() || !tiles.every((x) => x.pic)) {
    throw new Error("the chest's inspector doesn't show every item of the project by its picture: " +
                    JSON.stringify(tiles));
  }
  if (tiles.filter((x) => x.on).map((x) => x.item).join() !== "berry") {
    throw new Error("the chest's inspector doesn't mark the berry it holds: " + JSON.stringify(tiles));
  }
  if (!await editor(() => !!document.querySelector('.inspector .pp-own [data-item="berry"] img'))) {
    throw new Error("the berry's picture in the chest's inspector isn't its painted icon");
  }
  await page.click('.inspector .pp-own [data-item="wand"]');
  await waitFor((c) => window.editor.store.get(c + "/item") === "wand", "the chest holding the wand", 5000, chest);
  await waitFor(() => /Star Wand/.test(document.querySelector(".inspector .pp-insp .pp-say").textContent) &&
    document.querySelector(".inspector select.pp-item").selectedOptions[0].textContent.trim() === "Star Wand",
                "the chest's words and list naming the wand", 5000);
  await clean("items.json with the wand in the vault's chest");

  // A flag item where the project has no flags: a flag made for it in the same step
  await editor(() => {
    const s = window.editor.store;
    s.batch("no flags", () => {
      s.set("/flags", []);
      s.set("/items/1/use", "none");
      s.remove("/items/1/flag");
    });
  });
  const v1 = await editor(() => window.editor.store.version);
  await editor(() => window.editor.navigate("/items/1"));
  await page.click('.item-view [data-use-kind="flag"]');
  const q = await p();
  if (q.items[1].use !== "flag" || !q.items[1].flag || !q.flags.includes(q.items[1].flag)) {
    throw new Error("the flag item has no flag of the project's: " + JSON.stringify([q.items[1], q.flags]));
  }
  if (await editor(() => window.editor.store.version) !== v1 + 1) throw new Error("the flag item isn't one step");
};
