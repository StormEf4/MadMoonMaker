// Simple mode's Exit tool (README.md, "Simple mode: the room canvas"; EASY.md, "Ground tools"), by the mouse in the
// rooms sample's entry: its tile among the ground tools (a picture, its name, a tip); a way out painted on two floor
// squares, back where Link came in by default (one letter, one undo step, the hover's words, no letter seen); on a
// floor two steps up, its height kept; one leading to a place of the game's, picked from the hand's Leads; refused, with
// its reason and nothing painted, over a pit, under the start point and in front of a door; the eraser making them
// floor again, the way out's letter dropped once no square has it. The edited project checks with no error and builds.
"use strict";

module.exports = async ({ page, simpleUrl, editor, waitFor }) => {
  const lines = [];
  const R = "/scenes/0/rooms/0";

  await page.goto(simpleUrl);
  await waitFor(() => window.editor && (window.editor.ready || window.editor.error), "the editor's start", 30000);
  await waitFor(() => window.editor.status.state !== "loading", "makerkit's load", 180000);
  await editor(() => fetch("../samples/rooms.json").then((r) => r.text())
    .then((t) => window.editor.store.load(JSON.parse(t), { name: "rooms.json", text: t })));
  await waitFor(() => window.editor.store.name === "rooms.json", "opening the rooms sample", 10000);
  await editor((p) => window.editor.navigate(p), R);
  await waitFor((p) => window.editor.roomView && window.editor.roomView.easy && window.editor.roomView.ptr === p &&
    !!document.querySelector('[data-easy="1"]'), "the simple room view", 10000, R);
  // (the doors on its walls come with the 3D view's answer: the Exit keeps off the floor in front of them)
  await waitFor(() => {
    const a = window.editor.roomView.preview && window.editor.roomView.preview.answer;
    return a && (a.markers || []).some((m) => m.type === "way");
  }, "the room's doors", 60000);

  const room = () => editor((p) => window.editor.store.get(p), R);
  const brushAt = async (c, r) => {
    const v = await room();
    return v.legend[v.cells[r][c]];
  };
  const at = (c, r) => editor(([c, r]) => window.editor.roomView.clientOfCell(c, r), [c, r]);
  const stroke = async (a, b = a) => {
    const [x0, y0] = await at(...a), [x1, y1] = await at(...b);
    await page.mouse.move(x0, y0);
    await page.mouse.down();
    await page.mouse.move(x1, y1, { steps: 6 });
    await page.mouse.up();
    await page.waitForTimeout(30);
  };
  const arm = async (id) => {
    await page.click(`.rc-tile[data-part="${id}"]`);
    await waitFor((i) => document.querySelector(`.rc-tile[data-part="${i}"][aria-pressed="true"]`) &&
      window.editor.roomView.plan.d.ground, "holding " + id, 5000, id);
  };
  const toasted = (re) => waitFor((s) => [...document.querySelectorAll(".toast")].some((t) => new RegExp(s).test(
    t.textContent)), "a toast saying " + re, 5000, re.source);
  const hoverSays = async (c, r, re) => {
    const [x, y] = await at(c, r);
    await page.mouse.move(x, y);
    await waitFor((s) => new RegExp(s).test(document.querySelector(".rc-status").textContent),
                  `the hover's words ${re}`, 5000, re.source);
  };
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

  // Its tile: among the ground tools, before the eraser, a picture with its name and a tip
  await page.click('.rc-cat[data-category="ground"]');
  const tiles = await editor(() => [...document.querySelectorAll(".rc-tile")].map((t) => t.dataset.part));
  if (tiles.indexOf("exit") < 0 || tiles.indexOf("exit") !== tiles.indexOf("eraser") - 1) {
    throw new Error("the ground tools: " + tiles.join(", "));
  }
  if (!(await editor(() => {
    const t = document.querySelector('.rc-tile[data-part="exit"]');
    return t && t.querySelector("svg, img") && /Exit/.test(t.textContent);
  }))) throw new Error("the Exit tile has no picture or no name");
  await page.hover('.rc-tile[data-part="exit"]');
  await waitFor(() => {
    const t = document.querySelector(".rc-tip");
    return t && t.getBoundingClientRect().width > 0 && /way out/i.test(t.textContent);
  }, "the Exit tile's tip", 5000);

  // Two floor squares made a way out, back where Link came in: one letter, one undo step, in words
  const before = await room();
  await arm("exit");
  if (await editor(() => document.querySelector("[data-exit-to]").value) !== "back") {
    throw new Error("the Exit's Leads isn't back where Link came in at first");
  }
  await stroke([0, 2], [1, 2]);
  let v = await room();
  const X = v.cells[2][0];
  if (v.cells[2][1] !== X || !same(v.legend[X], { floor: 0, exit: "back" })) {
    throw new Error(`the way out: row 2 is ${v.cells[2]}, its brush ${JSON.stringify(v.legend[X])}`);
  }
  for (let r = 0; r < v.cells.length; r++) {
    for (let c = 0; c < v.cells[r].length; c++) {
      if (!(r === 2 && c < 2) && v.cells[r][c] !== before.cells[r][c]) throw new Error(`the Exit changed ${c}, ${r} too`);
    }
  }
  const now = JSON.stringify(v);
  await editor(() => window.editor.store.undo());
  if (JSON.stringify(await room()) !== JSON.stringify(before)) throw new Error("the Exit's stroke isn't one undo step");
  await editor(() => window.editor.store.redo());
  if (JSON.stringify(await room()) !== now) throw new Error("Redo didn't bring the way out back");
  await hoverSays(1, 2, /A way out, back where Link came in/);
  const said = await editor(() => document.querySelector('[data-easy="1"]').innerText);
  if (/\b(legend|letter|brush|exit: back)\b/i.test(said)) throw new Error("the room canvas shows a code: " + said.slice(0, 200));
  lines.push(`a way out painted on two squares (${JSON.stringify(v.legend[X])}, one undo step), its hover "A way out, ` +
             "back where Link came in\", no letter shown");

  // On a floor two steps up, its height kept
  await arm("floor");
  await page.click('.rc-step[data-steps="2"]');
  await stroke([1, 4]);
  await arm("exit");
  await stroke([1, 4]);
  if (!same(await brushAt(1, 4), { floor: 80, exit: "back" })) {
    throw new Error("a way out on the raised floor: " + JSON.stringify(await brushAt(1, 4)));
  }
  lines.push(`a way out on a floor two steps up keeps its height (${JSON.stringify(await brushAt(1, 4))})`);

  // Leading to a place of the game's, picked from the hand's Leads
  await page.selectOption("[data-exit-to]", "game:SOUTH_CLOCK_TOWN");
  await waitFor(() => window.editor.roomView.plan.d.ground && document.querySelector("[data-exit-to]").value ===
    "game:SOUTH_CLOCK_TOWN", "South Clock Town chosen", 5000);
  await stroke([4, 2]);
  if (!same(await brushAt(4, 2), { floor: 0, exit: { game: "SOUTH_CLOCK_TOWN", spawn: 0 } })) {
    throw new Error("the way out to South Clock Town: " + JSON.stringify(await brushAt(4, 2)));
  }
  await hoverSays(4, 2, /A way out, to South Clock Town/);
  lines.push("a way out to a place of the game's, picked from Leads (\"A way out, to South Clock Town\")");

  // Refused, with its reason: over a pit, under the start point (cell 3, 3), under a column (1, 1), in front of the
  // east door (5, 4)
  await arm("pit");
  await stroke([2, 3]);
  const pit = await brushAt(2, 3);
  await arm("exit");
  await page.selectOption("[data-exit-to]", "back");
  const refused = async (cell, re) => {
    const was = await brushAt(...cell);
    await stroke(cell);
    await toasted(re);
    if (!same(await brushAt(...cell), was)) throw new Error(`a way out went on ${cell}: ${JSON.stringify(await brushAt(...cell))}`);
  };
  await refused([2, 3], /flat, dry floor/);
  // (a press on the start point takes it: the stroke passes over it from the square beside it)
  const startWas = await brushAt(3, 3);
  await stroke([4, 3], [3, 3]);
  await toasted(/Link starts there/);
  if (!same(await brushAt(3, 3), startWas)) throw new Error("a way out went under the start point");
  if (!same(await brushAt(4, 3), { floor: 0, exit: "back" })) throw new Error("the square beside the start point: " +
    JSON.stringify(await brushAt(4, 3)));
  await stroke([0, 1], [1, 1]);
  await toasted(/Scenery stands there/);
  if (!same(await brushAt(1, 1), 0)) throw new Error("a way out went under the column");
  await refused([5, 4], /in front of/);
  lines.push(`refused over a pit (${JSON.stringify(pit)}), under the start point, under a column and in front of the ` +
             "door, each with its reason");

  // The eraser makes them floor again; the way out's letter goes once no square has it
  await arm("eraser");
  await stroke([0, 2], [1, 2]);
  v = await room();
  if (v.legend[v.cells[2][0]] !== 0 || v.legend[v.cells[2][1]] !== 0) throw new Error("the eraser left " + v.cells[2]);
  if (!Object.values(v.legend).some((b) => same(b, { floor: 0, exit: "back" }))) {
    throw new Error("a way out still on two squares left the legend");
  }
  await stroke([0, 1]);
  await stroke([4, 3]);
  v = await room();
  if (Object.values(v.legend).some((b) => same(b, { floor: 0, exit: "back" }))) {
    throw new Error("the unused way out stays in the legend: " + JSON.stringify(v.legend));
  }
  lines.push("the eraser makes them floor again, the unused way out dropped");

  // The edited project checks with no error, and builds
  await waitFor(() => {
    const c = window.editor.checks;
    return c.result && c.project === window.editor.store.project && !c.running && !c.waiting;
  }, "the check", 120000);
  const errors = await editor(() => window.editor.checks.result.diagnostics.filter((d) => d.level === "error"));
  if (errors.length) throw new Error("the edited rooms sample: the check finds " + JSON.stringify(errors).slice(0, 900));
  const b = await editor(() => window.editor.kit.build(window.editor.store.project)
    .then((r) => ({ ok: r.ok, error: r.error, size: r.patch ? r.patch.length : 0 })));
  if (!b.ok) throw new Error("the edited rooms sample doesn't build: " + b.error);
  lines.push(`the edited sample checks with no error and builds (a patch of ${b.size} bytes)`);
  for (const l of lines) console.log("    easy-exit: " + l);

  // (left on a sample no other test waits for by its name, and autosaved, as easy-make.js leaves it)
  const t0 = await editor(() => Date.now());
  await editor(() => fetch("../samples/core.json").then((r) => r.text())
    .then((t) => window.editor.store.load(JSON.parse(t), { name: "core.json", text: t })));
  await waitFor((t) => window.editor.files.autosaved > t, "the autosave of core.json", 10000, t0);
};
