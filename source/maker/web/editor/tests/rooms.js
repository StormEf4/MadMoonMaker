// The rooms part's test (README.md, "Rooms"; run by test-editor.js with the editor loaded and the ROM chosen): the
// rooms sample's room view for each of its rooms; a stroke painting cells (one step of the undo), a rectangle and a
// fill; a piece added, moved and deleted; a thing added; a column and a row added and taken away at an edge with
// everything kept in place; a brush added and edited; a texture chosen from its swatch; the 3D view drawn and drawn
// again after an edit; a pick in 3D choosing a thing; a box room (the puzzles sample's) sized by its edge. Each project
// edited still checks with no error and builds (kit.build answers ok).
"use strict";

module.exports = async ({ page, editor, waitFor }) => {
  const lines = [];
  const checked = () => waitFor(() => {
    const c = window.editor.checks;
    return c.result && c.project === window.editor.store.project && !c.running && !c.waiting;
  }, "the check", 120000);
  const clean = async (what) => {
    await checked();
    const errors = await editor(() => window.editor.checks.result.diagnostics.filter((d) => d.level === "error"));
    if (errors.length) throw new Error(`${what}: the check finds ${JSON.stringify(errors).slice(0, 700)}`);
  };
  const builds = async (what) => {
    const r = await editor(() => window.editor.kit.build(window.editor.store.project)
      .then((b) => ({ ok: b.ok, error: b.error, size: b.patch ? b.patch.length : 0 })));
    if (!r.ok) throw new Error(`${what} doesn't build: ${r.error}`);
    return r;
  };
  const room = (i = 0) => editor((n) => window.editor.store.project.scenes[0].rooms[n], i);
  const open = async (file) => {
    await page.click("#new-menu");
    await page.click(`[data-item="${file}"]`);
    await waitFor((f) => window.editor.store.name === f, "opening " + file, 10000, file);
  };
  const show = async (ptr, kind = "grid") => {
    await page.click(`[data-tree="${ptr}"] .t-go`);
    await waitFor(([p, k]) => window.editor.roomView && window.editor.roomView.ptr === p &&
      !!document.querySelector(`.rv[data-room-view="${k}"]`), "the room view of " + ptr, 10000, [ptr, kind]);
    await page.waitForTimeout(60);  // (the plan's first frame)
  };
  const at = (c, r) => editor(([c, r]) => window.editor.roomView.clientOfCell(c, r), [c, r]);
  // A cell where it rests: the plan fits the room again when the canvas's size changes (the inspector opening or
  // closing) until the maker pans or zooms, so a cell's spot is read once two reads a little apart agree
  const atRest = async (c, r) => {
    let was = await at(c, r);
    for (let i = 0; i < 40; i++) {
      await page.waitForTimeout(100);
      const now = await at(c, r);
      if (now[0] === was[0] && now[1] === was[1]) return now;
      was = now;
    }
    return was;
  };
  const drag = async (from, to) => {
    await page.mouse.move(from[0], from[1]);
    await page.mouse.down();
    await page.mouse.move(to[0], to[1], { steps: 8 });
    await page.mouse.up();
  };
  const tool = (id) => page.click(`.rv-tool[data-tool="${id}"]`);
  const cellsOf = async () => (await room()).cells.join("/");

  // Every room of the rooms sample shows as a room on a grid, its palette its legend's letters and the solid wall
  await open("rooms.json");
  const sample = await editor(() => window.editor.store.project);
  for (let i = 0; i < sample.scenes[0].rooms.length; i++) {
    await show(`/scenes/0/rooms/${i}`);
    const shown = await editor(() => [...document.querySelectorAll(".rv-palette .rv-brush")].map((b) => b.dataset.letter));
    const want = [...Object.keys(sample.scenes[0].rooms[i].legend), "."];
    if (shown.join("") !== want.join("")) throw new Error(`room ${i}'s palette shows ${shown.join("")}, not ${want.join("")}`);
    const drawn = await editor(() => window.editor.roomView.plan.draws);
    if (!drawn) throw new Error(`room ${i}'s plan wasn't drawn`);
  }
  lines.push(`${sample.scenes[0].rooms.length} rooms shown, each with its palette`);

  // The entry: a brush added (a floor), its height edited
  await show("/scenes/0/rooms/0");
  await page.click("#rv-add-brush");
  await page.click('[data-item="brush-floor"]');
  const added = Object.keys((await room()).legend).find((k) => k !== "a");
  if (!added) throw new Error("no brush was added");
  await page.fill(`.rv-bedit [data-ptr="/scenes/0/rooms/0/legend/${added}/floor"] input`, "40");
  if ((await room()).legend[added] !== 40) throw new Error("the new brush's height: " + JSON.stringify((await room()).legend));

  // A stroke paints cells, one step of the undo
  await tool("paint");
  const before = await cellsOf();
  await drag(await at(1, 3), await at(4, 3));
  const painted = await room();
  if (painted.cells[3] !== `a${added.repeat(4)}a`) throw new Error("the stroke painted " + painted.cells.join("/"));
  const undo = await editor(() => {
    const s = window.editor.store;
    s.undo();
    const undone = s.project.scenes[0].rooms[0].cells.join("/");
    s.redo();
    return { undone, redone: s.project.scenes[0].rooms[0].cells.join("/") };
  });
  if (undo.undone !== before || undo.redone !== painted.cells.join("/")) {
    throw new Error("a stroke isn't one step of the undo: " + JSON.stringify(undo));
  }
  // A click painting a cell its own letter changes nothing (no step of the undo)
  await editor(() => { window.__roomsBefore = window.editor.store.project; });
  await page.mouse.click(...await at(2, 3));
  if (!await editor(() => window.editor.store.project === window.__roomsBefore)) {
    throw new Error("a stroke that painted nothing new changed the project");
  }
  // A rectangle, and a fill (the B, R and G keys choose the tools too)
  await page.focus(".rv-canvas");
  await page.keyboard.press("r");
  if (!await page.$('.rv-tool.on[data-tool="rect"]')) throw new Error("the R key didn't choose the rectangle");
  await drag(await at(0, 0), await at(1, 1));
  const rect = (await room()).cells;
  if (rect[0].slice(0, 2) !== added + added || rect[1].slice(0, 2) !== added + added || rect[0][2] !== "a") {
    throw new Error("the rectangle painted " + rect.join("/"));
  }
  await page.click('.rv-brush[data-letter="."]');
  await tool("fill");
  await page.mouse.click(...await at(0, 0));
  const filled = (await room()).cells;
  if (filled[0].slice(0, 2) !== ".." || filled[1].slice(0, 2) !== ".." || filled[3][1] !== added) {
    throw new Error("the fill made " + filled.join("/"));
  }
  await page.click('.rv-brush[data-letter="a"]');
  await page.mouse.click(...await at(0, 0));  // (the fill again: back to the floor)
  if ((await room()).cells[0].slice(0, 2) !== "aa") throw new Error("the second fill: " + (await room()).cells.join("/"));
  lines.push("a stroke (one step of the undo), a rectangle and a fill painted");
  await clean("the painted entry");

  // A piece added, moved and deleted
  await page.click("#rv-add-piece");
  await page.click('[data-item="piece-block"]');
  await page.mouse.click(...await at(3, 0));
  let pieces = (await room()).pieces;
  const block = pieces.length - 1;
  if (pieces[block].piece !== "block" || pieces[block].cell.join() !== "3,0") {
    throw new Error("the piece added: " + JSON.stringify(pieces));
  }
  if (!await page.$(".inspector .rv-insp")) throw new Error("the new piece isn't in the inspector");
  if (!await page.$('.inspector input[type="range"]')) throw new Error("the piece's inspector has no sizes");
  // (made a tree: its leaves have a look of their own; a block again has none)
  const kindIs = async (kind) => {
    await page.selectOption('.inspector select[aria-label="what it is"]', { label: kind[0].toUpperCase() + kind.slice(1) });
    await waitFor(([k, n]) => window.editor.store.get(`/scenes/0/rooms/0/pieces/${n}/piece`) === k, "a " + kind, 5000,
                  [kind, block]);
  };
  await kindIs("tree");
  await page.click('.inspector [data-ptr$="/second"] [data-texture="snow"]');
  const tree = (await room()).pieces[block];
  if (!tree.second || tree.second.texture !== "snow" || tree.look) throw new Error("the tree: " + JSON.stringify(tree));
  await kindIs("block");
  if ((await room()).pieces[block].second) throw new Error("a block kept a tree's leaves");
  await tool("select");
  await drag(await atRest(3, 0), await at(2, 1));
  pieces = (await room()).pieces;
  if (pieces[block].cell.join() !== "2,1") throw new Error("the piece moved to " + JSON.stringify(pieces[block]));
  await page.click(".rv-canvas", { position: { x: 5, y: 5 } });
  await page.mouse.click(...await atRest(2, 1));
  await page.keyboard.press("Delete");
  if ((await room()).pieces.length !== block) throw new Error("the piece wasn't deleted");
  lines.push("a block added, dragged to another cell and deleted");

  // A thing added (a pot)
  await page.click("#rv-add-thing");
  await page.click('[data-item="thing-pot"]');
  await page.mouse.click(...await at(5, 0));
  const put = (await room()).put || [];
  const pot = put.length - 1;
  if (!put.length || put[pot].kind !== "pot" || put[pot].cell.join() !== "5,0") {
    throw new Error("the thing added: " + JSON.stringify(put));
  }
  const potPtr = `/scenes/0/rooms/0/put/${pot}`;
  if (!await editor((p) => !!document.querySelector(".inspector") && window.editor.roomView.plan.d.selected === p, potPtr)) {
    throw new Error("the new pot isn't chosen");
  }
  await clean("the entry with its pot");
  lines.push("a pot put on a cell");

  // A column and a row added and taken away at the west and north edges: everything stays where it is
  const keep = await editor(() => JSON.stringify({ room: window.editor.store.project.scenes[0].rooms[0],
                                                   spawns: window.editor.store.project.scenes[0].spawns }));
  const fold = await page.$('[data-fold="room"] > .f-sec-head .f-toggle');
  if (await fold.getAttribute("aria-expanded") !== "true") await fold.click();
  await page.click('[data-edge="w+"]');
  await clean("the entry a column wider on the west");
  await page.click('[data-edge="n+"]');  // (the court is north of it: a row there overlaps it, as the check says)
  const grown = await editor(() => ({ room: window.editor.store.project.scenes[0].rooms[0],
                                      spawns: window.editor.store.project.scenes[0].spawns }));
  const old = JSON.parse(keep);
  const ok = grown.room.at.join() === `${old.room.at[0] - 100},${old.room.at[1] - 100}` &&
    grown.room.cells.length === old.room.cells.length + 1 &&
    grown.room.cells.every((row) => row.length === old.room.cells[0].length + 1) &&
    grown.room.cells.slice(1).every((row, r) => row.slice(1) === old.room.cells[r]) &&
    grown.room.pieces.every((p, i) => p.cell.join() === `${old.room.pieces[i].cell[0] + 1},${old.room.pieces[i].cell[1] + 1}`) &&
    grown.room.put[pot].cell.join() === "6,1" && grown.spawns[0].cell.join() === "4,4" &&
    grown.spawns[1].cell.join() === old.spawns[1].cell.join();
  if (!ok) throw new Error("a column and a row added: " + JSON.stringify(grown).slice(0, 900));
  await page.click('[data-edge="n-"]');
  await page.click('[data-edge="w-"]');
  const back = await editor(() => JSON.stringify({ room: window.editor.store.project.scenes[0].rooms[0],
                                                   spawns: window.editor.store.project.scenes[0].spawns }));
  if (back !== keep) throw new Error("a column and a row taken away again: not the room it was");
  lines.push("a column and a row added at the west and north edges and taken away, everything kept in place");

  // The brush edited: a slope
  await page.click(`.rv-brush[data-letter="${added}"]`);
  await page.click('.rv-bedit [data-kind="slope"]');
  const slope = (await room()).legend[added];
  if (!slope || slope.slope !== "n" || slope.from !== 40 || slope.to !== 80) throw new Error("the slope: " + JSON.stringify(slope));
  await page.click('.rv-compass [data-dir="s"]');
  if ((await room()).legend[added].slope !== "s") throw new Error("the slope's way didn't change");
  lines.push(`a brush added and made a slope: ${JSON.stringify((await room()).legend[added])}`);

  // The 3D view drawn; a texture from its swatch; the 3D view drawn again after it
  await waitFor(() => {
    const v = window.editor.roomView;
    return v && v.three && v.preview && v.preview.answer && v.three.stats().triangles > 0;
  }, "the 3D view", 60000);
  const count = await editor(() => window.editor.roomView.preview.count);
  const lookFold = await page.$('[data-fold="look"] > .f-sec-head .f-toggle');
  if (await lookFold.getAttribute("aria-expanded") !== "true") await lookFold.click();
  await page.waitForSelector('[data-ptr="/scenes/0/rooms/0/look/floor"] [data-texture="planks"]', { timeout: 30000 });
  await page.click('[data-ptr="/scenes/0/rooms/0/look/floor"] [data-texture="planks"]');
  const floor = (await room()).look.floor;
  if (!floor || floor.texture !== "planks") throw new Error("the texture chosen: " + JSON.stringify(floor));
  await waitFor((n) => window.editor.roomView.preview.count > n && !window.editor.roomView.preview.busy,
                "the 3D view drawn again after an edit", 60000, count);
  const groups = await editor(() => window.editor.roomView.preview.answer.rooms
    .flatMap((r) => (r.groups || []).map((g) => g.texture)));
  if (!groups.includes("planks")) throw new Error("the 3D view after the edit has no planks: " + groups.join());
  lines.push("the 3D view drawn, a texture chosen from its swatch, and drawn again with it");

  // A pick in 3D chooses the pot
  await editor(() => window.editor.navigate("/scenes/0/rooms/0"));
  await page.click('.rv-layout [data-layout="3d"]');
  await page.waitForTimeout(200);
  const spot = await editor((p) => {
    const v = window.editor.roomView;
    const m = v.preview.answer.markers.find((x) => x.ptr === p);
    return m ? v.three.screenOf([m.pos[0], m.pos[1] + 15, m.pos[2]]) : null;
  }, potPtr);
  if (!spot) throw new Error("the pot has no marker in the 3D view");
  await page.mouse.click(spot[0], spot[1]);
  const picked = await editor(() => document.querySelector(".inspector") && window.editor.roomView &&
    window.editor.roomView.three && window.editor.roomView.three.selected());
  if (picked !== potPtr) throw new Error(`a pick in 3D chose ${picked}, not ${potPtr}`);
  await page.click('.rv-layout [data-layout="both"]');
  lines.push("a pick in 3D chose the pot");

  await clean("the rooms sample, edited");
  const b1 = await builds("the rooms sample, edited");
  lines.push(`the edited rooms sample checks with no error and builds (a patch of ${b1.size} bytes)`);

  // A box room sized by dragging its east edge
  await open("puzzles.json");
  await show("/scenes/0/rooms/0", "box");
  const box = (await room()).box;
  const mid = (box[1] + box[3]) / 2;
  await drag(await editor(([x, z]) => window.editor.roomView.clientOf(x, z), [box[2], mid]),
             await editor(([x, z]) => window.editor.roomView.clientOf(x, z), [box[2] + 100, mid]));
  const sized = (await room()).box;
  if (sized[2] !== box[2] + 100 || sized[0] !== box[0]) throw new Error(`the box ${box} dragged to ${sized}`);
  await clean("the puzzles sample, its hall sized");
  const b2 = await builds("the puzzles sample, edited");
  lines.push(`a box room sized by its east edge (${box.join(", ")} to ${sized.join(", ")}), checked and built ` +
             `(${b2.size} bytes)`);
  for (const l of lines) console.log("    rooms: " + l);
};
