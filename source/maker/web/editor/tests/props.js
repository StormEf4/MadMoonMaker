// The game's own things (README.md, "The game's own things"): every one the format has is a part of the palette with words
// for all its choices and a picture (of models there are) or a mark, and none that isn't; each put by its part, in a
// place that suits it, checks with no error. Then a few as a maker would, by the mouse, in a room of its own: found by
// the search and put (a web across the way it shuts, a lift over the pit from edge to edge, a boat only on the water, a
// blade trap that slides straight however its stop is dragged), set in their bubbles, connected (the web burned away
// starts the lift, a ring of fire goes out on a switch, and one nothing sets off says so), a statue's way home, copied
// with flags of their own, made another in More. And how they go along a path in the 3D view.
"use strict";

// (floor under a wall, two pits and a pool; as many rooms as keep each within what the game has for one)
const HALL = [...Array(4).fill("aaaaaaaaaaaa"), ...Array(3).fill("apppaaaapppa"), "aaaaaaaaaaaa",
              ...Array(3).fill("awwwwwwwwwwa"), "aaaaaaaaaaaa"];
const LEGEND = { a: 0, p: "pit", w: { floor: -120, water: -6 } };
const times = (n, make) => Array.from({ length: n }, (_, i) => make(i));
const scene = (name, rooms, extra) => ({ name, ...extra, spawns: times(rooms, (i) => ({ room: "hall" + i, cell: [0, 7] })),
  rooms: times(rooms, (i) => ({ name: "hall" + i, at: [1600 * i, 0], cell: 100, height: 400, cells: HALL, legend: LEGEND,
                                put: [] })) });
const EVERY = { format: "maker-2", name: "Every thing", scenes: [scene("keep", 9, { kind: "dungeon" }),
  scene("field", 2, { kind: "normal", outdoor: true })], start: { scene: "keep", spawn: 0 } };

const CELLS = ["aaaaa.aaaaaaaa",
               "aaaaa.aaaaaaaa",
               "aaaaaaaaapppaa",
               "aaaaaaaaapppaa",
               "aaaaa.aaapppaa",
               "wwwwa.aaapppaa",
               "wwwwa.aaapppaa"];
const PROJECT = {
  format: "maker-2", name: "The game's own", scenes: [{ name: "keep", kind: "dungeon", rooms: [{ name: "hall", at: [0, 0],
    cell: 100, height: 300, cells: CELLS, legend: LEGEND, put: [] }], spawns: [{ room: "hall", cell: [1, 0] }] }],
  start: { scene: "keep", spawn: 0 } };

module.exports = async ({ page, simpleUrl, editor, waitFor }) => {
  const lines = [], R = "/scenes/0/rooms/0";
  const fail = (m) => { throw new Error(m); };
  const until = (test, what, arg = null, ms = 8000) => waitFor(test, what, ms, arg);
  const put = () => editor((p) => window.editor.store.get(p + "/put"), R);
  const load = async (project) => {
    await editor(([p, r]) => {
      window.editor.store.load(p, { name: "props.json", text: JSON.stringify(p) });
      window.editor.navigate(r);
    }, [project, R]);
    await until((name) => window.editor.store.project.name === name && window.editor.roomView && window.editor.roomView.easy &&
      window.editor.roomView.plan && window.editor.roomView.plan.w > 0, "the room's plan", project.name);
    await page.waitForTimeout(120);
  };
  const errors = async () => {
    await waitFor(() => {
      const c = window.editor.checks;
      return c.result && c.project === window.editor.store.project && !c.running && !c.waiting;
    }, "the check", 120000);
    return editor(() => window.editor.checks.result.diagnostics.filter((d) => d.level === "error").map((d) => d.message));
  };

  await page.goto(simpleUrl);
  await waitFor(() => window.editor && (window.editor.ready || window.editor.error), "the editor's start", 30000);
  await waitFor(() => window.editor.status.state !== "loading", "makerkit's load", 180000);

  // The format's table, the words, the palette and the pictures: one list
  await load(EVERY);
  const all = await editor(async () => {
    const at = (p) => import(new URL("src/" + p, document.baseURI));
    const [table, words, looks, palette, art, catalog] = await Promise.all(["props/table.js", "props/words.js",
      "props/looks.js", "rooms/palette.js", "ui/art.js", "models/catalog.js"].map(at));
    const rows = table.propRows(), names = words.propNames(), wrong = [];
    const headings = Object.fromEntries(palette.paletteCategories().map((c) => [c.id, (c.groups || []).map(([id]) => id)]));
    for (const n of Object.keys(rows)) if (!names.includes(n)) wrong.push(`${n} has no words`);
    for (const n of names) {
      const row = rows[n], v = { kind: "prop", prop: n }, where = words.propPlace(n), part = palette.palettePart("prop:" + n);
      if (!row) { wrong.push(`${n} isn't in the format`); continue; }
      if (!part || part.category !== where.category) wrong.push(`${n} has no part`);
      if (!(headings[where.category] || []).includes(where.group)) wrong.push(`${n}'s heading ${where.group} isn't in ${where.category}`);
      if (!looks.propParts(v) && !art.artSvg("prop:" + n)) wrong.push(`${n} has neither a look nor a mark`);
      for (const k of ["variant", "size", "colour"]) {
        for (const id of row[k] || []) {
          if (!words.choiceWords(n, k, id).label || /_/.test(words.choiceWords(n, k, id).label)) wrong.push(`${n}'s ${id} has no words`);
          const parts = looks.propParts({ ...v, [k]: id });
          if (looks.propParts(v) && !parts) wrong.push(`${n}'s ${id} has no look`);
          for (const p of parts || []) if (!catalog.modelOf(p.id)) wrong.push(`${n}'s ${id} is drawn as ${p.id}: no such model`);
        }
      }
      for (const p of looks.propParts(v) || []) if (!catalog.modelOf(p.id)) wrong.push(`${n} is drawn as ${p.id}: no such model`);
      const flags = Object.keys(row.flags || {}).filter((k) => k !== "sets");
      if (flags.length > 1 || (table.waitsKey(v) || undefined) !== flags[0]) wrong.push(`${n} waits on ${flags}`);
      if (table.waitsKey(v) && !words.waitsWords(v, table.waitsKey(v)).ask) wrong.push(`${n}'s wait has no words`);
    }
    return { n: names.length, wrong };
  });
  if (all.wrong.length) fail("the game's own things: " + all.wrong.join("; "));

  // Every one of them put by its part, each kind of it too, where it fits
  const laid = await editor(async () => {
    const at = (p) => import(new URL("src/" + p, document.baseURI));
    const [{ store }, words, palette, model, table] = await Promise.all(["store.js", "props/words.js", "rooms/palette.js",
      "rooms/model.js", "props/table.js"].map(at));
    const rows = table.propRows(), wrong = [];
    let n = 0;
    const spots = { floor: (k) => [k % 12, 1 + Math.floor(k / 12)], wall: (k) => [k, 0], pit: (k) => [2 + 7 * (k % 2),
      4 + Math.floor(k / 2)], pool: (k) => [2 + 2 * (k % 4), 8 + (k % 3)] };
    for (const si of [0, 1]) {
      const rooms = store.get(`/scenes/${si}/rooms`).map(() => ({ floor: 0, wall: 0, pit: 0, pool: 0 }));
      for (const [i, name] of words.propNames().entries()) {
        const ri = i % rooms.length, next = rooms[ri], ptr = `/scenes/${si}/rooms/${ri}`, room = () => store.get(ptr);
        const part = palette.palettePart("prop:" + name);
        if (!part.shown(store.project, room()) || (si && rows[name].keep !== "field")) continue;
        const grid = model.gridOf(room()), kind = rows[name].water ? "pool" : table.overPits({ kind: "prop", prop: name }) ? "pit" : "floor";
        let why = null, made = null;
        for (const where of kind === "floor" ? ["floor", "wall"] : [kind]) {
          const cell = spots[where](next[where]), [x, z] = model.cellMiddle(grid, ...cell);
          const ctx = { project: store.project, room: room(), si, ri, ptr, cell, at: [x, z - (where === "wall" ? 30 : 0)], y: 0 };
          why = part.fits(ctx);
          if (why) continue;
          made = part.place(ctx);
          next[where]++;
          break;
        }
        if (!made) { wrong.push(`${name}: ${why}`); continue; }
        n++;
        const [x, z] = model.cellMiddle(grid, 5, 3), over = part.spot({ project: store.project, room: room(), si, ri, ptr,
          cell: [5, 3], at: [x, z], y: 0 });
        if (kind === "floor" && (!over || Math.hypot(over[0] - x, over[1] - z) > 60)) wrong.push(`${name}'s spot is ${over}`);
      }
    }
    return { n, wrong };
  });
  if (laid.wrong.length || laid.n !== all.n) fail(`${laid.n} of ${all.n} were put: ` + laid.wrong.join("; "));
  // Each part of the palette held with the pointer anywhere: over a wall, a pit or water, or off the squares
  const held = await editor(async () => {
    const at = (p) => import(new URL("src/" + p, document.baseURI));
    const [{ store }, palette, model] = await Promise.all(["store.js", "rooms/palette.js", "rooms/model.js"].map(at));
    const ptr = "/scenes/0/rooms/0", room = store.get(ptr), grid = model.gridOf(room), wrong = [];
    const cells = grid.cells.flatMap((row, r) => [...row].map((_, c) => [c, r]));
    const over = [...cells.map((cell) => [cell, model.cellMiddle(grid, ...cell)]), [null, [grid.at[0] - 200, grid.at[1] - 200]]];
    const parts = palette.paletteParts().filter((p) => !p.shown || p.shown(store.project, room));
    for (const part of parts) {
      for (const [cell, pos] of over) {
        const ctx = { project: store.project, room, si: 0, ri: 0, ptr, cell, at: pos, y: 0 };
        try {
          const why = part.fits ? part.fits(ctx) : null, spot = part.spot ? part.spot(ctx) : null;
          if (!cell && (spot || (part.fits && !why))) wrong.push(`${part.id} off the squares: ${spot}, ${why}`);
        } catch (e) {
          wrong.push(`${part.id} at ${cell}: ${e.message}`);
          break;
        }
      }
    }
    return { n: parts.length, wrong };
  });
  if (held.wrong.length || held.n < 200) fail(`${held.n} parts held: ` + held.wrong.slice(0, 8).join("; "));
  const bad = await errors();
  if (bad.length) fail("what the parts put doesn't check: " + bad.slice(0, 6).join("; "));
  lines.push(`${all.n} things of the game's own, each a part with words and a look for all it can be; each put where it fits, ` +
             `and all of them check with no error; ${held.n} parts held over every square and off them`);

  // --------------------------------------------------------------------------------------------- a few, by the mouse

  await load(PROJECT);
  const at = (c, r) => editor(([c, r]) => window.editor.roomView.clientOfCell(c, r), [c, r]);
  const bubble = () => editor(() => document.querySelector(".wb").innerText.replace(/\s+/g, " "));
  const free = () => page.keyboard.press("Escape").then(() => page.keyboard.press("Escape"));
  const click = async (cell) => {
    const [x, y] = await at(...cell);
    await page.mouse.move(x, y);
    await page.waitForTimeout(60);
    await page.mouse.click(x, y);
  };
  const lay = async (words, id, cell) => {  // (found by the search, put, its bubble open)
    const n = (await put()).length;
    await free();
    await page.keyboard.press("/");
    await page.keyboard.type(words);
    await until((i) => !!document.querySelector(`.rc-tile[data-part="prop:${i}"]`), "finding " + words, id);
    if (await editor((i) => document.querySelector(".rc-tile").dataset.part === "prop:" + i, id)) await page.keyboard.press("Enter");
    else await page.click(`.rc-tile[data-part="prop:${id}"]`);
    await until((i) => window.editor.roomView.plan.d.placing && !!document.querySelector(`.rc-tile[data-part="prop:${i}"][aria-pressed="true"]`),
                "holding " + id, id);
    const [cx, cy] = await at(-1, 0);
    await page.mouse.move(cx, cy);  // (off the squares on its way, where it can't go)
    await page.waitForTimeout(60);
    await click(cell);
    await until(([p, k]) => window.editor.store.get(p + "/put").length === k + 1, "putting " + id, [R, n]);
    await until((ptr) => document.querySelector(`.wb[data-ptr="${ptr}"]`), "its bubble", `${R}/put/${n}`);
    return (await put())[n];
  };

  const web = await lay("spider", "web", [5, 2]);
  if (web.on || web.yaw !== 90 || !web.sets) fail("the web put in the way: " + JSON.stringify(web));
  if (!/When it is burned away Nothing yet/.test(await bubble())) fail("the web's bubble: " + await bubble());
  const lift = await lay("wooden lift", "wooden_lift", [9, 4]);
  if (!lift.path || lift.path.length !== 1 || lift.path[0][0] - lift.pos[0] < 150) fail("the lift put: " + JSON.stringify(lift));
  await page.click('.wb [data-pick="round"]');
  await page.click('.wb [data-pick="fast"]');
  await page.click(".wb [data-stop-more]");
  await page.click('.wb [aria-label="higher"]');
  await page.click('.wb [data-pick="when"]');
  await page.click('.wb [data-cause$="/put/0"]');
  await until((p) => {
    const [a, b] = window.editor.store.get(p + "/put");
    return JSON.stringify(a.sets) === JSON.stringify(b.moves_on) && b.round && b.speed === "fast" && b.path.length === 2 && b.raise === 20;
  }, "the lift set in its bubble, the web its cause", R);
  await until(() => /web is burned away, the wooden lift starts to move/.test(document.querySelector(".wb").innerText), "the lift's words");
  lines.push("a web found by the search shuts the way it's put in, and burned away starts a lift that goes over the pit");

  // A boat is for the water; a blade trap goes straight, however its stop is dragged
  await lay("boat", "boat", [1, 5]);
  const n = (await put()).length;
  await click([2, 2]);
  await page.waitForTimeout(80);
  if ((await put()).length !== n) fail("a boat went on dry floor: " + JSON.stringify((await put())[n]));
  await lay("blade", "blade_trap", [7, 1]);
  const stop = await page.$eval('.wp-stop[data-stop="1"]', (e) => {
    const r = e.getBoundingClientRect();
    return [r.x + r.width / 2, r.y + r.height / 2];
  });
  await page.mouse.move(...stop);
  await page.mouse.down();
  await page.mouse.move(...await at(12, 0), { steps: 10 });
  await page.mouse.up();
  await page.waitForTimeout(80);
  const trap = (await put())[n];
  if (trap.path.length !== 1 || JSON.stringify(trap.path[0]) !== "[12,1]") fail("the blade trap's stop: " + JSON.stringify(trap));
  if (await page.$(".wb [data-stop-more]")) fail("a trap that slides straight offers another stop");

  // A ring of fire: from the start, then once something does; what nothing sets off says so
  const ring = await lay("ring of fire", "fire_ring", [8, 3]);
  if (ring.gone_on) fail("the ring of fire put: " + JSON.stringify(ring));
  await page.click('.wb [data-pick="when"]');
  await until(() => [...document.querySelectorAll(".wh-mark")].length > 0, "the hint that nothing puts it out");
  await page.click('.wb [data-cause$="/put/0"]');
  await until(() => /web is burned away, the ring of fire goes out/.test(document.querySelector(".wb").innerText), "the ring's words");
  await page.click('.wb [data-pick="start"]');
  await until((p) => window.editor.store.get(p + "/put/4").gone_on === undefined && !!window.editor.store.get(p + "/put/1").moves_on,
              "the ring burning for ever again, the lift still waiting", R);

  // A statue's pushes, and a copy of it: its own flag
  await lay("armos", "armos_statue", [2, 1]);
  await page.click('.wb [aria-label="one push less"]');
  const statue = (await put())[5];
  const home = await editor(async ([p, v]) => {
    const { homeOf } = await import(new URL("src/props/parts.js", document.baseURI));
    return { ...homeOf(window.editor.store.get(p), v), drawn: window.editor.roomView.plan.layers.some((l) => l.id === "home") };
  }, [R, statue]);
  const went = home.to.map((n, i) => n - home.from[i]), way = { 0: [0, 1], 90: [1, 0], 180: [0, -1], 270: [-1, 0] }[statue.yaw];
  if (!home.free || !home.drawn || went[0] !== way[0] * 120 || went[2] !== way[1] * 120) {
    fail("where the statue is home: " + JSON.stringify([statue, home]));
  }
  await page.keyboard.press("Control+d");
  await until(() => window.editor.roomView.plan.d.placing, "holding a copy of the statue");
  await click([3, 3]);
  await until((p) => window.editor.store.get(p + "/put").length === 7, "the statue's copy", R);
  const copy = (await put())[6];
  if (statue.cells !== 2 || copy.cells !== 2 || JSON.stringify(copy.sets) === JSON.stringify(statue.sets) || !copy.sets) {
    fail("the statue and its copy: " + JSON.stringify([statue, copy]));
  }

  // Made another of them in More, with what they both have
  await free();
  await lay("barrel", "barrel", [7, 5]);
  await page.click('.wb [data-pick="fairy"]');
  await page.click('.wb [data-act="more"]');
  await page.selectOption('[data-drawer] select[aria-label="which of the game\'s things"]', "flowerpot");
  await until((p) => {
    const t = window.editor.store.get(p + "/put/7");
    return t.prop === "flowerpot" && t.drop === "fairy";
  }, "the barrel made a flowerpot", R);
  await page.selectOption('[data-drawer] select[aria-label="which of the game\'s things"]', "web_tent");
  await until((p) => {
    const t = window.editor.store.get(p + "/put/7");
    return t.prop === "web_tent" && t.drop === undefined && !!t.sets;
  }, "the flowerpot made a web tent", R);
  lines.push("a boat goes only on water and a blade trap only straight; a ring of fire goes out as it's told; a copied statue " +
             "has a flag of its own; one thing is made another in More");

  // Along their paths in the 3D view: there and back, a rest, a ball that rolls and one that breaks
  const goes = await editor(async () => {
    const [{ along }, { propPace }] = await Promise.all(["rooms/room3d.js", "props/looks.js"].map((p) =>
      import(new URL("src/" + p, document.baseURI))));
    const path = [[0, 0, 0], [300, 0, 0]], of = (item, n) => {
      const v = { kind: "prop", path: [[3, 0]], ...item };
      return along({ item: v, path, pace: propPace(v) }, n);
    };
    return [of({ prop: "blade_trap" }, 15), of({ prop: "blade_trap" }, 45), of({ prop: "boulder", breaks: true }, 24),
            of({ prop: "dog" }, 100), of({ prop: "tower_block", moves_on: 3 }, 9)];
  });
  const [trapAt, rests, ball, dog, block] = goes;
  if (trapAt[0][0] !== 150 || rests[0][0] !== 300 || ball[0][0] !== 288 || Math.abs(ball[3].by - 4.8) > 0.01 ||
      Math.abs(dog[1].to + Math.PI / 2) > 0.01 || block !== null) fail("along their paths: " + JSON.stringify(goes));

  const left = await errors();
  if (left.length) fail("the check finds errors: " + left.join("; "));
  const built = await editor(() => window.editor.kit.build(window.editor.store.project)
    .then((r) => ({ ok: r.ok, error: r.error || null }), (e) => ({ ok: false, error: e.message })));
  if (!built.ok) fail("it doesn't build: " + built.error);
  lines.push("they go along their paths in the 3D view as in the game; the project checks with no error and builds");
  return lines.join("\n");
};
