// Simple mode's room canvas (README.md, "Simple mode: the room canvas"; EASY.md), played by the mouse as a first-time
// maker would, in the rooms sample: the palette's categories and their parts (each tile a picture with a tip; the
// switch, the torch and the push block in Puzzles only); floor painted at a height (two steps up, picked from the stair
// picture: the project's cells and legend right, and no letter seen); cells raised and lowered; a pit, deep water,
// stairs dragged uphill, a wall and the eraser; a chest and an enemy put (their kinds and cells), the chest moved (one
// undo step) and turned, the enemy erased and brought back by the toast's Undo; Shift keeps putting and Escape stops; a
// part that can't go somewhere says why and isn't put, nor moved there by a drag, a person's part too; a scenery piece
// put; a crystal put and made to heal and bob from its bubble; the room made bigger by dragging its edge, and a side
// that meets another room refused; the 3D peek drawn, a part chosen in it, swapped and hidden; the Room button's name,
// ceiling and floor's look. The edited project checks with no error and builds (kit.build answers ok).
"use strict";

module.exports = async ({ page, simpleUrl, editor, waitFor }) => {
  const lines = [];
  const R = "/scenes/0/rooms/0";
  const checked = () => waitFor(() => {
    const c = window.editor.checks;
    return c.result && c.project === window.editor.store.project && !c.running && !c.waiting;
  }, "the check", 120000);

  // Simple mode, the rooms sample, its first room
  await page.goto(simpleUrl);
  await waitFor(() => window.editor && (window.editor.ready || window.editor.error), "the editor's start", 30000);
  await waitFor(() => window.editor.status.state !== "loading", "makerkit's load", 180000);
  if (await page.$("#new-menu")) {
    await page.click("#new-menu");
    await page.click('[data-item="rooms.json"]');
  } else {  // (a shell that opens samples another way: the sample put in the store as New would)
    await editor(() => fetch("../samples/rooms.json").then((r) => r.text())
      .then((t) => window.editor.store.load(JSON.parse(t), { name: "rooms.json", text: t })));
  }
  await waitFor(() => window.editor.store.name === "rooms.json", "opening the rooms sample", 10000);
  await editor((p) => window.editor.navigate(p), R);
  await waitFor((p) => window.editor.roomView && window.editor.roomView.easy && window.editor.roomView.ptr === p &&
    !!document.querySelector('[data-easy="1"]'), "the simple room view", 10000, R);
  if (await page.$(".rv-palette, .rv-tools")) throw new Error("simple mode shows advanced mode's palette or tools");
  await page.waitForTimeout(80);  // (the plan's first frame)

  const room = () => editor((p) => window.editor.store.get(p), R);
  const at = (c, r) => editor(([c, r]) => window.editor.roomView.clientOfCell(c, r), [c, r]);
  const plan = (fn, arg) => editor(([f, a]) => new Function("p", "a", "return (" + f + ")(p, a)")(
    window.editor.roomView.plan, a), [String(fn), arg]);
  const heightAt = async (c, r) => {
    const v = await room();
    return v.legend[v.cells[r][c]];
  };
  const category = async (id) => {
    await page.click(`.rc-cat[data-category="${id}"]`);
    await waitFor((i) => document.querySelector(`.rc-cat[data-category="${i}"][aria-selected="true"]`) &&
      document.querySelector(".rc-tile"), "the category " + id, 5000, id);
  };
  const arm = async (id) => {  // (a tile chosen: the plan holds it before the next press)
    await page.click(`.rc-tile[data-part="${id}"]`);
    await waitFor((i) => {
      const d = window.editor.roomView.plan.d;
      return document.querySelector(`.rc-tile[data-part="${i}"][aria-pressed="true"]`) && (d.ground || d.placing);
    }, "holding " + id, 5000, id);
  };
  const drag = async (from, to) => {
    await page.mouse.move(from[0], from[1]);
    await page.mouse.down();
    await page.mouse.move(to[0], to[1], { steps: 8 });
    await page.mouse.up();
    await page.waitForTimeout(30);
  };
  const stroke = async (a, b = a) => drag(await at(...a), await at(...b));
  const clickCell = async (c, r) => {
    const [x, y] = await at(c, r);
    await page.mouse.click(x, y);
    await page.waitForTimeout(30);
  };
  // One undo step: Undo once puts the room back as it was before, and Redo brings the change back
  const oneStep = async (what, was) => {
    const now = JSON.stringify(await room());
    await editor(() => window.editor.store.undo());
    const back = JSON.stringify(await room());
    await editor(() => window.editor.store.redo());
    if (back !== JSON.stringify(was) || JSON.stringify(await room()) !== now) throw new Error(what + " isn't one undo step");
  };
  const toasted = (re) => waitFor((s) => [...document.querySelectorAll(".toast")].some((t) => new RegExp(s).test(
    t.textContent)), "a toast saying " + re, 5000, re.source);

  // The palette: each category a picture with its name, each holding parts (an empty one isn't shown); every tile a
  // picture with its name and a tip
  const cats = await editor(() => [...document.querySelectorAll(".rc-cat")].map((b) => b.dataset.category));
  for (const c of ["ground", "scenery", "things", "enemies", "puzzles"]) {
    if (!cats.includes(c)) throw new Error(`the palette has no ${c}: ${cats.join(", ")}`);
  }
  const want = {
    ground: ["floor", "raise", "lower", "pit", "water", "stairs", "slope", "wall", "exit", "eraser"],
    things: ["chest", "pot", "crate", "sign", "pickup", "thing"],
    scenery: ["piece:column", "piece:broken_column", "piece:block", "piece:wall", "piece:arch", "piece:stairs",
              "piece:spire", "piece:hut"],
    enemies: (await editor(() => fetch("schema/puzzles.schema.json").then((r) => r.json()).then((schema) => {
      let kinds = null;  // (the format's enemy kinds: one part each)
      const walk = (o) => {
        if (!o || typeof o !== "object" || kinds) return;
        if (o.enemy && Array.isArray(o.enemy.enum)) kinds = o.enemy.enum;
        else Object.values(o).forEach(walk);
      };
      walk(schema);
      return kinds || [];
    }))).map((k) => "enemy:" + k),
    puzzles: ["switch", "torch", "block", "rule"],
  };
  let tiles = 0;
  const tileNames = [];
  for (const c of cats) {
    await category(c);
    const shown = await editor(() => [...document.querySelectorAll(".rc-tile")].map((t) => ({
      id: t.dataset.part, name: t.textContent.trim(), picture: !!t.querySelector("svg, img, canvas, .art-game"),
    })));
    if (!shown.length) throw new Error(`the category ${c} is shown with no parts`);
    for (const t of shown) {
      if (!t.picture || !t.name) throw new Error(`${c}'s tile ${t.id} has no picture or no name`);
    }
    const ids = shown.map((t) => t.id);
    for (const id of want[c] || []) if (!ids.includes(id)) throw new Error(`${c} lacks ${id}: ${ids.join(", ")}`);
    if (c === "ground" && ids.slice(0, want.ground.length).join() !== want.ground.join()) {
      throw new Error("the ground tools aren't first, in order: " + ids.join(", "));
    }
    tiles += shown.length;
    tileNames.push(...shown.map((t) => t.name));
  }
  // (each part in one category: the switch, the torch and the push block are puzzles only)
  for (const n of ["Switch", "Torch", "Push block", "Crystal"]) {
    if (tileNames.filter((x) => x === n).length !== 1) throw new Error(`the palette has ${n} ${tileNames.filter((x) =>
      x === n).length} times`);
  }
  await category("ground");
  await page.hover('.rc-tile[data-part="raise"]');
  await waitFor(() => {
    const t = document.querySelector(".rc-tip");
    return t && t.getBoundingClientRect().width > 0 && /step/.test(t.textContent);
  }, "the Raise tile's tip", 5000);
  lines.push(`the palette: ${cats.length} categories (${cats.join(", ")}), ${tiles} tiles, each a picture with its ` +
             "name, the ground tools first, a tip on hover");

  // Floor two steps up, picked from the stair picture, painted along a row; the hover says it in words, no letter
  const before = await room();
  await arm("floor");
  await page.click('.rc-step[data-steps="2"]');
  await waitFor(() => window.editor.roomView.plan.d.ground && window.editor.roomView.plan.d.ground.height === 80,
                "the floor's height chosen", 5000);
  await stroke([0, 1], [1, 1]);
  let v = await room();
  const L = v.cells[1][0];
  if (v.cells[1][1] !== L || v.legend[L] !== 80) {
    throw new Error(`floor two steps up: row 1 is ${v.cells[1]}, its letter ${JSON.stringify(v.legend[L])}`);
  }
  for (let r = 0; r < v.cells.length; r++) {
    for (let c = 0; c < v.cells[r].length; c++) {
      if (r === 1 && c < 2) continue;
      if (v.cells[r][c] !== before.cells[r][c]) throw new Error(`the floor's stroke changed cell ${c}, ${r} too`);
    }
  }
  await oneStep("the floor's stroke", before);
  const [hx, hy] = await at(0, 1);
  await page.mouse.move(hx, hy);
  await waitFor(() => /Floor, 2 steps up/.test(document.querySelector(".rc-status").textContent),
                "the hover's words for the floor", 5000);
  const said = await editor(() => document.querySelector('[data-easy="1"]').innerText);
  for (const word of ["legend", "letter", "cells", "brush"]) {
    if (new RegExp("\\b" + word + "\\b", "i").test(said)) throw new Error(`the room canvas shows the word "${word}"`);
  }
  if (await plan((p) => p.d.simple !== true)) throw new Error("the plan doesn't draw simple mode's way (pictures, no letters)");
  lines.push(`floor painted two steps up (cells 0 and 1 of row 1 at ${JSON.stringify(v.legend[L])}, one undo step); ` +
             "its hover says \"Floor, 2 steps up\", no letter shown");

  // Raise twice and lower once: two steps, then one
  await arm("raise");
  await stroke([1, 3]);
  await stroke([1, 3]);
  if (await heightAt(1, 3) !== 80) throw new Error("raised twice: " + JSON.stringify(await heightAt(1, 3)));
  await arm("lower");
  await stroke([1, 3]);
  if (await heightAt(1, 3) !== 40) throw new Error("lowered: " + JSON.stringify(await heightAt(1, 3)));
  lines.push("a cell raised twice (80) and lowered once (40)");

  // A pit along a row; deep water in two cells
  await arm("pit");
  await stroke([4, 0], [5, 0]);
  const pit = await heightAt(5, 0);
  if (!(pit === "pit" || (pit && pit.pit === true)) || JSON.stringify(await heightAt(4, 0)) !== JSON.stringify(pit)) {
    throw new Error("the pit: " + JSON.stringify(pit));
  }
  await arm("water");
  await page.click('.rc-seg button[data-depth="deep"]');
  await stroke([4, 3], [4, 4]);
  const water = await heightAt(4, 4);
  if (!water || typeof water.water !== "number" || !(water.water - water.floor >= 60) || JSON.stringify(await heightAt(4, 3)) !== JSON.stringify(water)) {
    throw new Error("the water: " + JSON.stringify(water));
  }
  lines.push(`a pit (${JSON.stringify(pit)}) and deep water (${JSON.stringify(water)})`);

  // Stairs dragged uphill (north, from the floor to the raised row); a wall, and the eraser taking it back to floor
  await arm("stairs");
  await stroke([0, 3], [0, 2]);
  const stairs = await heightAt(0, 2);
  if (!stairs || stairs.stairs !== "n" || stairs.from !== 0 || stairs.to !== 80 ||
      JSON.stringify(await heightAt(0, 3)) !== JSON.stringify(stairs)) {
    throw new Error("the stairs: " + JSON.stringify(stairs));
  }
  await arm("wall");
  await stroke([5, 2]);
  if ((await room()).cells[2][5] !== ".") throw new Error("the wall: " + (await room()).cells[2]);
  await arm("eraser");
  await stroke([5, 2]);
  if (await heightAt(5, 2) !== 0) throw new Error("the eraser on the wall: " + JSON.stringify(await heightAt(5, 2)));
  await page.keyboard.press("Escape");
  await waitFor(() => !document.querySelector(".rc-tile[aria-pressed=\"true\"]"), "Escape putting the tool down", 5000);
  lines.push(`stairs uphill north (${JSON.stringify(stairs)}), a wall, and the eraser making it floor again`);

  // A chest and an enemy put; the chest moved (one undo step) and turned; the enemy erased and brought back by Undo
  const puts = async () => (await room()).put || [];
  await category("things");
  await arm("chest");
  await clickCell(1, 4);
  let put = await puts();
  const ci = put.findIndex((t) => t.kind === "chest");
  if (ci < 0 || String(put[ci].cell) !== "1,4") throw new Error("the chest put: " + JSON.stringify(put));
  if (await editor(() => window.editor.roomView.plan.d.placing)) throw new Error("the chest is still held after a click");
  const chest = `${R}/put/${ci}`;
  if (await editor(() => window.editor.roomView.plan.d.selected) !== chest) throw new Error("the chest put isn't chosen");
  await category("enemies");
  await arm("enemy:keese");
  await clickCell(2, 3);
  put = await puts();
  const ei = put.findIndex((t) => t.kind === "enemy");
  if (ei < 0 || put[ei].enemy !== "keese" || String(put[ei].cell) !== "2,3") throw new Error("the keese: " + JSON.stringify(put));
  const unmoved = await room();
  await drag(await at(1, 4), await at(2, 4));
  if (String((await puts())[ci].cell) !== "2,4") throw new Error("the chest moved: " + JSON.stringify((await puts())[ci]));
  await oneStep("the chest's move", unmoved);
  await page.keyboard.press("e");
  await page.keyboard.press("e");
  if ((await puts())[ci].yaw !== 90) throw new Error("the chest turned twice by E: " + JSON.stringify((await puts())[ci]));
  await clickCell(2, 3);
  if (await editor(() => window.editor.roomView.plan.d.selected) !== `${R}/put/${ei}`) throw new Error("the keese isn't chosen");
  await page.keyboard.press("Delete");
  if ((await puts()).some((t) => t.kind === "enemy")) throw new Error("Delete didn't take the keese away");
  await toasted(/Keese taken away/);
  await page.click('.toast:has-text("Keese taken away") button');
  if (!(await puts()).some((t) => t.kind === "enemy" && t.enemy === "keese")) throw new Error("Undo didn't bring the keese back");
  lines.push("a chest and a keese put where clicked, the chest dragged a cell (one undo step) and turned by E, the " +
             "keese taken away by Delete and brought back by the toast's Undo");

  // Shift keeps putting; Escape stops; where a part can't go it says why, and nothing is put
  await category("things");
  await arm("pot");
  const n0 = (await puts()).length;
  await page.keyboard.down("Shift");
  await clickCell(3, 4);
  await clickCell(4, 2);
  await page.keyboard.up("Shift");
  if ((await puts()).length !== n0 + 2) throw new Error("Shift didn't keep putting pots");
  if (!await editor(() => window.editor.roomView.plan.d.placing)) throw new Error("the pot isn't held after Shift");
  const [px, py] = await at(5, 0);
  await page.mouse.move(px, py);
  await waitFor(() => window.editor.roomView.plan.fitNow && /pit/i.test(window.editor.roomView.plan.fitNow.why || ""),
                "the pot over the pit saying why it can't go", 5000);
  const why = await editor(() => window.editor.roomView.plan.fitNow.why);
  await page.mouse.click(px, py);
  if ((await puts()).length !== n0 + 2) throw new Error("a pot was put in the pit");
  await page.keyboard.press("Escape");
  if (await editor(() => window.editor.roomView.plan.d.placing)) throw new Error("Escape didn't put the pot down");
  lines.push(`Shift put two pots and kept the pot; over the pit it says "${why}" and puts nothing; Escape stops`);

  // A part dragged over the pit is red with why as it goes; let go there, it stays where it was and a toast says why.
  // A person (another lane's part) can't go in the pit either.
  const potAt = (await puts()).findIndex((t) => t.kind === "pot" && String(t.cell) === "4,2");
  const [ax, ay] = await at(4, 2);
  await page.mouse.move(ax, ay);
  await page.mouse.down();
  await page.mouse.move(px, py, { steps: 8 });
  await waitFor(() => /pit/i.test((window.editor.roomView.plan.drag || {}).why || ""), "the pot dragged over the pit " +
                "saying why", 5000);
  await page.mouse.up();
  await toasted(/pit/);
  if (String((await puts())[potAt].cell) !== "4,2") throw new Error("the pot was dragged into the pit");
  await category("people");
  await arm("person:man");
  await page.mouse.move(ax + 30, ay + 30);
  await page.mouse.move(px, py);
  await waitFor(() => window.editor.roomView.plan.fitNow && /pit/i.test(window.editor.roomView.plan.fitNow.why || ""),
                "the person over the pit saying why", 5000);
  await page.mouse.click(px, py);
  if ((await puts()).some((t) => t.kind === "person")) throw new Error("a person was put in the pit");
  await page.keyboard.press("Escape");
  lines.push("a pot dragged over the pit refused (red as it went, a toast when let go), a person over it too");

  // A scenery piece
  await category("scenery");
  await arm("piece:spire");
  await clickCell(4, 2);  // (a pot is there: the click chooses the pot, and puts the spire down)
  if (((await room()).pieces || []).some((p) => p.piece === "spire")) throw new Error("a spire was put on the pot");
  if (!/\/put\/\d+$/.test(await editor(() => window.editor.roomView.plan.d.selected) || "") ||
      await editor(() => window.editor.roomView.plan.d.placing)) {
    throw new Error("a click on the pot with a spire in hand didn't choose the pot and put the spire down");
  }
  await arm("piece:spire");
  await clickCell(3, 1);
  const pieces = (await room()).pieces || [];
  if (!pieces.some((p) => p.piece === "spire" && String(p.cell) === "3,1")) throw new Error("the spire: " + JSON.stringify(pieces));
  lines.push(`a spire put (the room has ${pieces.length} pieces)`);

  // A crystal put and chosen: its bubble says what touching it does and how it moves
  await category("things");
  await arm("thing");
  await clickCell(5, 2);
  const crystal = ((await room()).put || []).findIndex((t) => t.kind === "thing" && String(t.cell) === "5,2");
  if (crystal < 0) throw new Error("the crystal wasn't put");
  await page.waitForSelector(`.wb[data-ptr="${R}/put/${crystal}"]`, { timeout: 5000 });
  await page.click('.wb [data-pick="heal"]');
  await page.click('.wb [data-pick="bob"]');
  const gem = (await room()).put[crystal];
  if (gem.touch !== "heal" || gem.amount !== 16 || gem.motion !== "bob" || !(gem.radius > 0)) {
    throw new Error("the crystal's bubble: " + JSON.stringify(gem));
  }
  if (!/Crystal/.test(await page.textContent(".wb .wb-head"))) throw new Error("the crystal's bubble isn't named so");
  await page.click(".wb .wb-close");
  await waitFor(() => !document.querySelector(".wb"), "the crystal's bubble closed", 5000);
  lines.push("a crystal put, made to heal a heart and bob by its bubble's pictures");

  // The room made a row bigger by its south edge (everything kept in place); its east side, which meets the gallery,
  // stays where it is
  const sizeBefore = await room();
  const per = (await at(0, 1))[1] - (await at(0, 0))[1];
  const [sx0, sy0] = await at(2, sizeBefore.cells.length - 1);
  await drag([sx0, sy0 + per / 2 + 9], [sx0, sy0 + per / 2 + 9 + per]);
  const grown = await room();
  if (grown.cells.length !== sizeBefore.cells.length + 1 || String(grown.at || [0, 0]) !== String(sizeBefore.at || [0, 0]) ||
      grown.cells[1] !== sizeBefore.cells[1]) {
    throw new Error(`the south edge: ${sizeBefore.cells.length} rows to ${grown.cells.length}, at ${grown.at}`);
  }
  const [ex0, ey0] = await at(sizeBefore.cells[0].length - 1, 2);
  await drag([ex0 + per / 2 + 9, ey0], [ex0 + per / 2 + 9 + per, ey0]);
  if ((await room()).cells[0].length !== sizeBefore.cells[0].length) throw new Error("the east side moved into the gallery");
  await toasted(/meets Gallery/);
  lines.push(`the room dragged a row bigger by its south edge (${sizeBefore.cells.length} to ${grown.cells.length} rows), ` +
             "its east side (meeting the gallery) kept where it is");

  // The 3D peek drawn; a pick in it chooses the chest; swapped big and back; hidden and shown
  const cellSize = (await room()).cell || 100;
  await waitFor(([p, x, z]) => {  // (drawn from the room as it is now: the chest's marker where the chest is)
    const v = window.editor.roomView;
    const m = v && v.preview && v.preview.answer && v.preview.answer.markers.find((k) => k.ptr === p);
    return m && Math.abs(m.pos[0] - x) < 1 && Math.abs(m.pos[2] - z) < 1 && !v.preview.busy && v.three &&
      v.three.stats().triangles > 0;
  }, "the 3D peek", 90000, [chest, 2.5 * cellSize, 4.5 * cellSize]);
  await editor(() => window.editor.select(null));  // (nothing chosen: the page as it'll be for the click)
  await page.click('[data-peek="swap"]');
  await waitFor(() => document.querySelector(".rc-stage.peek-swap"), "the 3D view made big", 5000);
  await page.waitForTimeout(600);  // (the 3D view's new size)
  const spot = await editor((p) => {
    const v = window.editor.roomView;
    const m = v.preview.answer.markers.find((x) => x.ptr === p);
    return m ? v.three.screenOf([m.pos[0], m.pos[1] + 15, m.pos[2]]) : null;
  }, chest);
  if (!spot) throw new Error("the chest has no marker in the 3D view");
  const inset = await editor(() => document.querySelector(".rc-plan").getBoundingClientRect().toJSON());
  if (spot[0] > inset.left && spot[0] < inset.right && spot[1] > inset.top && spot[1] < inset.bottom) {
    throw new Error("the chest is under the plan's inset in the big 3D view: " + JSON.stringify(spot));
  }
  await page.mouse.click(spot[0], spot[1]);
  try {
    await waitFor((p) => window.editor.roomView.plan.d.selected === p, "the chest chosen in 3D", 5000, chest);
  } catch (e) {
    throw new Error(e.message + ` (clicked at ${spot.map(Math.round)}, chosen: ` +
                    `${await editor(() => window.editor.roomView.plan.d.selected)}; ` + await editor((p) => {
                      const t = window.editor.roomView.three;
                      const m = window.editor.roomView.preview.answer.markers.find((x) => x.ptr === p);
                      return JSON.stringify({ connected: t.canvas.isConnected, rect: t.canvas.getBoundingClientRect().toJSON(),
                                              aspect: t.camera.aspect, now: t.screenOf([m.pos[0], m.pos[1] + 15, m.pos[2]]),
                                              pick: t.pickAt ? t.pickAt(...t.screenOf([m.pos[0], m.pos[1] + 15, m.pos[2]])) : null,
                                              n: document.querySelectorAll(".room3d").length });
                    }, chest) + ")");
  }
  await page.click('[data-peek="swap"]');
  await waitFor(() => document.querySelector(".rc-stage.peek-corner"), "the plan made big again", 5000);
  await page.click('[data-peek="hide"]');
  await waitFor(() => !document.querySelector(".rc-peek") && document.querySelector('[data-peek="show"]'), "the peek hidden", 5000);
  await page.click('[data-peek="show"]');
  await waitFor(() => {
    const v = window.editor.roomView;
    return document.querySelector(".rc-peek .room3d canvas") && v.three && v.three.canvas.isConnected &&
      v.three.stats().triangles > 0;
  }, "the peek shown and drawn again", 30000);
  const tri = await editor(() => window.editor.roomView.three.stats().triangles);
  lines.push(`the 3D peek drawn (${tri} triangles), the chest chosen in it, swapped big and back, hidden and shown`);

  // The Room button: a new name (the doors and starts that named it follow), open sky, and the floor's look
  await page.click("[data-room-button]");
  await page.waitForSelector(".rc-pop");
  await page.fill('.rc-pop input[aria-label="the room\'s name"]', "front hall");
  await page.keyboard.press("Enter");
  v = await room();
  const named = await editor(() => JSON.stringify(window.editor.store.project.scenes[0].doors || []));
  if (v.name !== "front hall" || /"entry"/.test(named)) throw new Error(`the rename: ${v.name}, the doors ${named.slice(0, 300)}`);
  await page.click('.rc-pop [data-ceiling="off"]');
  if ((await room()).ceiling !== false) throw new Error("open sky: " + (await room()).ceiling);
  await page.waitForSelector(`.rc-pop [data-ptr="${R}/look/floor"] [data-texture="planks"]`, { timeout: 30000 });
  await page.click(`.rc-pop [data-ptr="${R}/look/floor"] [data-texture="planks"]`);
  const look = (await room()).look;
  if (!look || !look.floor || look.floor.texture !== "planks") throw new Error("the floor's look: " + JSON.stringify(look));
  await page.mouse.click(5, 5);  // (a click away closes it)
  await waitFor(() => !document.querySelector(".rc-pop"), "the Room popover closed", 5000);
  lines.push("the Room button: renamed (its doors follow), open to the sky, its floor planks");

  // The edited project checks with no error, and builds
  await checked();
  const errors = await editor(() => window.editor.checks.result.diagnostics.filter((d) => d.level === "error"));
  if (errors.length) throw new Error("the edited rooms sample: the check finds " + JSON.stringify(errors).slice(0, 900));
  const b = await editor(() => window.editor.kit.build(window.editor.store.project)
    .then((r) => ({ ok: r.ok, error: r.error, size: r.patch ? r.patch.length : 0 })));
  if (!b.ok) throw new Error("the edited rooms sample doesn't build: " + b.error);
  lines.push(`the edited rooms sample checks with no error and builds (a patch of ${b.size} bytes)`);
  for (const l of lines) console.log("    easy-make: " + l);

  // (left on a sample no other test waits for by its name, and autosaved: restored after the page's reload, an edited
  // rooms.json would answer the map test's wait for its own rooms.json before its menu had opened it)
  const t0 = await editor(() => Date.now());
  await editor(() => fetch("../samples/core.json").then((r) => r.text())
    .then((t) => window.editor.store.load(JSON.parse(t), { name: "core.json", text: t })));
  await waitFor((t) => window.editor.files.autosaved > t, "the autosave of core.json", 10000, t0);
};
