// Ocarina of Time's creatures as a maker uses them (README.md, "The enemies"), by the mouse in a room of its own, a hall
// with a pool: the palette's Enemies has both games' under a heading each. One of Ocarina's put on the floor; one that
// lives in water goes in the pool and nowhere else; the one that clings to a wall goes on the wall the pointer's nearest.
// In a bubble, whose enemies to choose from is chosen first, and an enemy's changed for one of the other game's. A Bubble
// made white has a path to fly along, its stops on the plan and one more made with Add a stop, going round and round with
// no "there and back"; made blue again it has none. One made to cling to a wall has one beside it, or says it needs one,
// and is off it again as another. The whole checks with no error, and with SHOT set, the views are pictures there.
"use strict";

const CELLS = ["aaaaaaaaaa", "aaaaaaaaaa", "aaaaaaaaaa", "aaaaaawwwa", "aaaaaawwwa", "aaaaaaaaaa", "aaaaaaaaaa"];
const PROJECT = {
  format: "maker-2", name: "Creatures", scenes: [{ name: "keep", kind: "dungeon", rooms: [{ name: "hall", at: [0, 0],
    cell: 100, height: 300, cells: CELLS, legend: { a: 0, w: { floor: -100, water: -10 } }, put: [] }],
    spawns: [{ room: "hall", cell: [1, 5] }] }], start: { scene: "keep", spawn: 0 } };

module.exports = async ({ page, simpleUrl, editor, waitFor }) => {
  const lines = [], R = "/scenes/0/rooms/0", SHOT = process.env.SHOT;
  const fail = (m) => { throw new Error(m); };
  const until = (test, what, arg = null, ms = 8000) => waitFor(test, what, ms, arg);
  const put = () => editor((p) => window.editor.store.get(p + "/put"), R);
  const same = (what, got, want) => {
    if (JSON.stringify(got) !== JSON.stringify(want)) fail(`${what}: ${JSON.stringify(got)}, not ${JSON.stringify(want)}`);
  };
  const shot = async (name) => SHOT && page.screenshot({ path: `${SHOT}/creatures-${name}.png` });

  await page.goto(simpleUrl);
  await waitFor(() => window.editor && (window.editor.ready || window.editor.error), "the editor's start", 30000);
  await waitFor(() => window.editor.status.state !== "loading", "makerkit's load", 180000);
  if (process.env.MOD_OOT_ROM) {
    await page.setInputFiles("#rom-file", [process.env.MOD_OOT_ROM]);
    await waitFor(() => window.editor.look.state.have.length === 2, "Ocarina's ROM", 90000);
  }
  await editor(([p, r]) => {
    window.editor.store.load(p, { name: "creatures.json", text: JSON.stringify(p) });
    window.editor.navigate(r);
  }, [PROJECT, R]);
  await until((p) => window.editor.roomView && window.editor.roomView.easy && window.editor.roomView.ptr === p &&
    window.editor.roomView.plan && window.editor.roomView.plan.w > 0, "the room's plan", R);
  await page.waitForTimeout(120);

  const at = (c, r) => editor(([c, r]) => window.editor.roomView.clientOfCell(c, r), [c, r]);
  const spot = (x, z) => editor(([x, z]) => window.editor.roomView.clientOf(x, z), [x, z]);
  const free = () => page.keyboard.press("Escape").then(() => page.keyboard.press("Escape"));
  const arm = async (id) => {
    await free();
    await page.click('.rc-cat[data-category="enemies"]');
    await page.click(`.rc-tile[data-part="${id}"]`);
    await until((i) => document.querySelector(`.rc-tile[data-part="${i}"][aria-pressed="true"]`) &&
      window.editor.roomView.plan.d.placing, "holding " + id, id);
  };
  const place = async (id, [x, y]) => {
    const n = (await put()).length;
    await arm(id);
    await page.mouse.move(x, y);
    await page.waitForTimeout(60);
    await page.mouse.click(x, y);
    await until(([p, k]) => window.editor.store.get(p + "/put").length === k + 1, "putting " + id, [R, n]);
    return (await put())[n];
  };
  const pick = async (k, [x, y]) => {
    await free();
    await page.mouse.click(x, y);
    await until((ptr) => document.querySelector(`.wb[data-ptr="${ptr}"]`), "its bubble", `${R}/put/${k}`);
  };
  const press = async (sel, what) => {
    await until((s) => document.querySelector(s), what, sel);
    await page.click(sel);
    await page.waitForTimeout(80);
  };
  const word = async (w) => {
    await page.click(`.wb .wb-word:text-is("${w}")`);
    await page.waitForTimeout(80);
  };

  // The palette: a heading a game
  await page.click('.rc-cat[data-category="enemies"]');
  const heads = await editor(() => [...document.querySelectorAll(".rc-parts-sub[data-group]")].map((h) => h.dataset.group));
  same("the enemies' headings", heads, ["mm", "oot"]);
  const tiles = await editor(() => document.querySelectorAll('.rc-tile[data-part^="enemy:oot_"]').length);
  if (tiles < 49) fail(`${tiles} of Ocarina's creatures in the palette`);
  if (SHOT) await page.waitForTimeout(4000);
  await shot("palette");

  // On the floor, in the water, on a wall
  same("a Stalfos", await place("enemy:oot_stalfos", await at(2, 2)), { kind: "enemy", cell: [2, 2], enemy: "oot_stalfos" });
  await arm("enemy:oot_octorok");
  await page.mouse.click(...(await at(4, 1)));
  await page.waitForTimeout(150);
  same("an Octorok on a floor", (await put()).length, 1);
  same("an Octorok", (await place("enemy:oot_octorok", await at(7, 3))).cell, [7, 3]);
  const spider = await place("enemy:oot_skullwalltula", await spot(450, 20));
  same("a Skullwalltula", [spider.cell, spider.on, spider.yaw, spider.raise], [[4, 0], "wall", 0, 40]);
  lines.push(`${tiles} of Ocarina's creatures; one on the floor, one in the water, one on a wall`);

  // Changed for another in its bubble: the other game's shown first
  await pick(0, await at(2, 2));
  await press('.wb [data-pick="mm"]', "Majora's");
  await press('.wb [data-pick="keese"]', "a Keese of Majora's");
  same("the Stalfos made Majora's Keese", (await put())[0], { kind: "enemy", cell: [2, 2], enemy: "keese" });
  await press('.wb [data-pick="oot"]', "Ocarina's");
  await press('.wb [data-pick="oot_bubble"]', "a Bubble");
  await word("White");
  const white = (await put())[0];
  if (white.variant !== "white" || !Array.isArray(white.path) || white.path.length !== 1) fail("a white Bubble's path: " +
    JSON.stringify(white));
  if (await editor(() => !!document.querySelector('.wb [data-pick="back"]'))) fail("a Bubble can't fly there and back");
  await press(".wb [data-stop-more]", "Add a stop");
  same("its stops", (await put())[0].path.length, 2);
  await shot("bubble");
  await word("Blue");
  same("made blue again", (await put())[0], { kind: "enemy", cell: [2, 2], enemy: "oot_bubble" });
  await press('.wb [data-pick="oot_skullwalltula"]', "a Skullwalltula with no wall by it");
  same("no wall by it", (await put())[0].enemy, "oot_bubble");
  lines.push("a Bubble's path made with its kind, and gone with it");

  // One by a wall: on it, and off it again
  await place("enemy:oot_keese", await at(0, 3));
  await pick(3, await at(0, 3));
  await press('.wb [data-pick="oot_skullwalltula"]', "a Skullwalltula by a wall");
  const on = (await put())[3];
  same("on the wall by it", [on.on, on.yaw, on.raise], ["wall", 90, 40]);
  await press('.wb [data-pick="oot_wolfos"]', "a Wolfos");
  same("off the wall", (await put())[3].on, undefined);

  await waitFor(() => {
    const c = window.editor.checks;
    return c.result && c.project === window.editor.store.project && !c.running && !c.waiting;
  }, "the check", 120000);
  const said = await editor(() => window.editor.checks.result.diagnostics.map((d) => `${d.level}: ${d.message}`));
  if (said.length) fail("the check: " + said.join("; "));
  if (SHOT) {
    await free();
    await page.waitForTimeout(1500);
    await shot("room");
  }
  return lines;
};
