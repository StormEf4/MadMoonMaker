// The map part's test (a tests/<part>.js, which test-editor.js runs): the scene's map, the game's places and the
// project's start, driven as a maker would with the mouse. On the rooms sample: its six rooms and five ways on the map;
// the keys panel's small key and boss key with their doors; a room dragged a cell (its "at" changes, its ways follow,
// one undo step); a room added beside the lair, its door deleted (the check's problem then on the map) and a way drawn
// again with the "Add a way" tool, locked by a key (the keys panel says there's no key for it, then that there is);
// a spawn dragged to another cell; the music changed; the whole scene in 3D. On the core sample: its place shown in
// South Clock Town, put on a floor by a click and turned by a drag from its mark; a new place put in North Clock Town;
// the start changed. Each edited project still checks clean and builds.
"use strict";

module.exports = async ({ page, editor, waitFor }) => {
  const fail = (m) => { throw new Error(m); };
  const checked = (what) => waitFor(() => {
    const c = window.editor.checks;
    return c.result && c.project === window.editor.store.project && !c.running && !c.waiting;
  }, "the check of " + what, 120000);
  const errors = () => editor(() => window.editor.checks.result.diagnostics.filter((d) => d.level === "error"));
  const clean = async (what) => {
    await checked(what);
    const e = await errors();
    if (e.length) fail(`${what}: the check finds errors: ${JSON.stringify(e).slice(0, 600)}`);
  };
  const project = () => editor(() => window.editor.store.project);
  const undoLabel = () => editor(() => window.editor.store.undoLabel);
  const go = async (ptr, sel) => {
    await editor((p) => window.editor.navigate(p), ptr);
    await page.waitForSelector(sel, { timeout: 15000 });
  };
  const choose = async (file) => {
    await page.click("#new-menu");
    await page.click(`[data-item="${file}"]`);
    await waitFor((f) => window.editor.store.name === f, "opening " + file, 10000, file);
    await checked(file);
  };
  const drag = async ([x0, y0], [x1, y1]) => {
    await page.mouse.move(x0, y0);
    await page.mouse.down();
    for (let i = 1; i <= 8; i++) await page.mouse.move(x0 + (x1 - x0) * i / 8, y0 + (y1 - y0) * i / 8);
    await page.mouse.up();
  };
  const build = async (what) => {
    await clean(what);
    await waitFor(() => window.editor.rom.state === "ok" && !document.querySelector("#build").disabled,
                  what + ": Build offered", 30000);
    const n = await editor(() => window.editor.rom.builds.length);
    await Promise.all([page.waitForEvent("download", { timeout: 180000 }), page.click("#build")]);
    await waitFor((k) => window.editor.rom.builds.length > k, what + ": its build", 180000, n);
    const b = await editor(() => window.editor.rom.last);
    if (!b || !b.ok) fail(`${what}: its build failed: ${b && b.error}`);
  };
  // The map: a point of the scene on the page, a room's box, a spot on a room clear of its marks
  const mapAt = (x, z) => editor(([x, z]) => document.querySelector(".map-plan").mapView.toScreen(x, z), [x, z]);
  const plan = (name) => editor((n) => {
    const p = document.querySelector(".map-plan").mapView.plans().find((q) => q && q.name === n);
    return p && { x0: p.x0, z0: p.z0, x1: p.x1, z1: p.z1, cell: p.cell, index: p.index };
  }, name);
  const roomSpot = (name) => editor((n) => {
    const mv = document.querySelector(".map-plan").mapView, p = mv.plans().find((q) => q && q.name === n);
    for (const c of p.cells.values()) {
      const [sx, sy] = mv.toScreen(p.xs[c.i] + p.cell / 2, p.zs[c.j] + p.cell / 2);
      const el = document.elementFromPoint(sx, sy), hit = el && el.closest("[data-hit]");
      if (hit && hit.getAttribute("data-hit") === "room:" + p.index) return [sx, sy];
    }
    return null;
  }, name);
  const keysPanel = () => editor(() => ({
    small: (document.querySelector('[data-keyset="small"]') || {}).innerText || "",
    boss: (document.querySelector('[data-keyset="boss"]') || {}).innerText || "",
    notes: [...document.querySelectorAll("[data-keys] [data-note]")].map((n) => [n.dataset.note, n.innerText]) }));

  // Afresh: a page of its own (the downloads of the tests before it), the ROM kept from before
  await page.reload();
  await waitFor(() => window.editor && window.editor.ready && window.editor.status.state === "ready" &&
                window.editor.rom.state === "ok", "the editor's start, with the ROM", 180000);

  // The rooms sample's map: six rooms, five ways, two spawns
  await choose("rooms.json");
  await go("/scenes/0", ".map-plan [data-room]");
  const shown = await editor(() => {
    const n = (a) => new Set([...document.querySelectorAll(`.map-plan [${a}]`)].map((e) => e.getAttribute(a))).size;
    return { rooms: n("data-room"), ways: n("data-way"), spawns: n("data-spawn") };
  });
  if (shown.rooms !== 6 || shown.ways !== 5 || shown.spawns !== 2) {
    fail(`the rooms sample's map shows ${JSON.stringify(shown)}, not its six rooms, five ways and two spawns`);
  }

  // The keys panel: the small key on the floor in the pool and the door it opens, the boss key and the boss door
  let keys = await keysPanel();
  if (!/on the floor in pool/.test(keys.small) || !/the door from pool to vault/.test(keys.small) ||
      !/a chest in vault/.test(keys.boss) || !/the boss door from lair to vault/.test(keys.boss) ||
      keys.notes.some(([level]) => level !== "ok")) {
    fail("the keys panel: " + JSON.stringify(keys));
  }

  // A room dragged a cell west: its "at" changes, its ways follow, one step of the undo puts all back
  const before = await project();
  const wayPos = () => editor(() => document.querySelector(".map-plan").mapView.ways().map((w) => w.pos));
  const waysBefore = await wayPos();
  const court = await plan("court");
  const grab = await roomSpot("court");
  await drag(grab, [grab[0] - (await mapAt(court.cell, 0))[0] + (await mapAt(0, 0))[0], grab[1]]);
  let p = await project();
  const [at0, at1] = [before.scenes[0].rooms[2].at, p.scenes[0].rooms[2].at];
  if (at1[0] !== at0[0] - court.cell || at1[1] !== at0[1]) fail(`court dragged a cell west: at ${at0} became ${at1}`);
  const waysAfter = await wayPos();
  const followed = before.scenes[0].doors.map((d, k) => d.rooms.includes("court") ? k : -1).filter((k) => k >= 0);
  if (followed.some((k) => JSON.stringify(waysAfter[k]) === JSON.stringify(waysBefore[k])) ||
      JSON.stringify(p.scenes[0].doors[2].at) === JSON.stringify(before.scenes[0].doors[2].at)) {
    fail(`court's ways didn't follow it: ${JSON.stringify(waysBefore)} -> ${JSON.stringify(waysAfter)}`);
  }
  if (await undoLabel() !== "move room court") fail(`the drag's undo step is "${await undoLabel()}"`);
  await editor(() => window.editor.store.undo());
  if (JSON.stringify(await project()) !== JSON.stringify(before)) fail("one undo didn't put court and its ways back");
  await editor(() => window.editor.store.redo());
  await clean("the rooms sample, court moved");

  // A room added beside the lair (the room chosen on the map, then "Add a room"): joined to it by a door
  await page.mouse.click(...await roomSpot("lair"));
  await page.waitForSelector('[data-room-inspector][data-ptr="/scenes/0/rooms/5"]', { timeout: 10000 });
  await page.click("#map-add-room");
  p = await project();
  const added = p.scenes[0].rooms[6], door = p.scenes[0].doors[5];
  if (!added || !door || door.kind !== "door" || door.rooms.join() !== ["lair", added.name].join()) {
    fail("Add a room: " + JSON.stringify({ added, door }));
  }
  await clean("a room added beside the lair");
  await editor(() => document.querySelector(".map-plan").mapView.fit());  // (the new room in view)
  await editor(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
  // ...its door deleted: the check says the rooms touch with no way between, and the map shows it
  const doorAt = (await editor(() => document.querySelector(".map-plan").mapView.ways()[5].pos));
  await page.mouse.click(...await mapAt(doorAt[0], doorAt[1]));
  await page.waitForSelector('[data-way-inspector][data-ptr="/scenes/0/doors/5"]', { timeout: 10000 });
  await page.click("#map-delete-way");
  if ((await project()).scenes[0].doors.length !== 5) fail("the way wasn't deleted");
  await checked("the way deleted");
  const touch = (await errors()).filter((d) => (d.path || "").startsWith("/scenes/0/rooms/"));
  if (!touch.length) fail("two rooms touching with no way between them: the check says nothing");
  await waitFor(() => document.querySelector(".map-plan .map-badge"), "the problem on the map", 10000);
  // ...and a way drawn again between them with the "Add a way" tool, then locked by a small key
  await page.click("#map-add-way");
  await page.mouse.click(...await roomSpot("lair"));
  await page.mouse.click(...await roomSpot(added.name));
  p = await project();
  const way = p.scenes[0].doors[5];
  if (!way || way.rooms.join() !== ["lair", added.name].join()) fail("Add a way: " + JSON.stringify(way));
  await page.waitForSelector('[data-way-inspector][data-ptr="/scenes/0/doors/5"]', { timeout: 10000 });
  await page.selectOption('[data-way-inspector] select[aria-label="its lock"]', { label: "Locked by a small key" });
  p = await project();
  const lock = p.scenes[0].doors[5].lock;
  if (!lock || typeof lock.key !== "number" || lock.key === 5 || lock.key === 6) {
    fail("the way's lock, set to a key: " + JSON.stringify(lock));
  }
  await clean("a way locked by a key");
  keys = await keysPanel();
  if (!keys.small.includes(`the door from lair to ${added.name}`) || !keys.notes.some(([level]) => level === "warn")) {
    fail("the keys panel, a door locked with no key for it: " + JSON.stringify(keys));
  }
  // (a small key for it, put in by another part: the panel counts it)
  await editor((ptr) => {
    const r = window.editor.store.get(ptr);
    window.editor.store.set(ptr + "/put", [...(r.put || []), { kind: "pickup", cell: [1, 1], item: "small_key",
                                                              flag: 2 }], "put a small key");
  }, "/scenes/0/rooms/6");
  await waitFor(() => [...document.querySelectorAll("[data-keys] [data-note]")].every((n) => n.dataset.note === "ok"),
                "the keys panel with a key for each locked door", 10000);

  // A spawn dragged a cell west
  const sp = await editor(() => document.querySelector(".map-plan").mapView.spawns()[1].pos);
  const cell = (await plan("pool")).cell;
  await drag(await mapAt(sp[0], sp[1]), await mapAt(sp[0] - cell, sp[1]));
  p = await project();
  if (JSON.stringify(p.scenes[0].spawns[1].cell) !== "[3,3]") {
    fail("spawn 1 dragged a cell west: " + JSON.stringify(p.scenes[0].spawns[1]));
  }

  // The scene's music changed
  const music = p.scenes[0].music;
  const pick = await editor(() => {
    const s = document.querySelector('select[aria-label="music"]');
    return [...s.options].findIndex((o, k) => k > 0 && k !== s.selectedIndex);
  });
  await page.selectOption('select[aria-label="music"]', { index: pick });
  p = await project();
  if (p.scenes[0].music === music || !/^NA_BGM_/.test(p.scenes[0].music || "")) {
    fail(`the music: ${music} became ${p.scenes[0].music}`);
  }

  // The whole scene in 3D
  await page.click('[data-tab="3d"]');
  await waitFor(() => { const el = document.querySelector(".map-3d"); return el && el.room3d; }, "the scene in 3D", 120000);
  const view3d = await editor(() => {
    const h = document.querySelector(".map-3d").room3d;
    return { stats: h.stats(), pixels: h.pixels() };
  });
  if (view3d.stats.meshes < 7 || view3d.pixels.filled < 0.03 || view3d.pixels.colours < 16) {
    fail("the scene's 3D view: " + JSON.stringify(view3d));
  }
  await page.click('[data-tab="map"]');
  await build("the rooms sample, edited");

  // The core sample's place: in South Clock Town, moved by a click on a floor, turned by a drag from its mark
  await choose("core.json");
  await go("/places/0", '.map-place-room[data-loaded="SCENE_CLOCKTOWER/0"] .game-room-picker');
  if (!/South Clock Town/.test(await page.textContent("[data-place] .map-scene-button"))) {
    fail("the place's game scene isn't said in words: " + await page.textContent("[data-place] .map-scene-button"));
  }
  await waitFor(() => document.querySelector(".game-room-picker").picker.toScreen(0, 0), "the room from above", 30000);
  const floorNear = (near) => editor(([nx, nz]) => {
    const b = document.querySelector(".game-room-picker"), pk = b.picker;
    const c = b.querySelector("canvas").getBoundingClientRect();
    for (let r = 150; r < 4000; r += 50) {
      for (let a = 0; a < 16; a++) {
        const x = Math.round(nx + r * Math.cos(a * Math.PI / 8)), z = Math.round(nz + r * Math.sin(a * Math.PI / 8));
        const f = pk.floorAt(x, z), s = pk.toScreen(x, z);
        if (f && s && s[0] > 30 && s[1] > 40 && s[0] < c.width - 30 && s[1] < c.height - 60) {
          return { x, z, y: Math.round(f.y), at: [c.left + s[0], c.top + s[1]] };
        }
      }
    }
    return null;
  }, near);
  const markOf = (pos) => editor(([x, z]) => {
    const b = document.querySelector(".game-room-picker"), c = b.querySelector("canvas").getBoundingClientRect();
    const s = b.picker.toScreen(x, z);
    return [c.left + s[0], c.top + s[1]];
  }, [pos[0], pos[2]]);
  const onFloor = (pos, f, what) => {
    if (Math.abs(pos[0] - f.x) > 2 || Math.abs(pos[2] - f.z) > 2 || pos[1] !== f.y) {
      fail(`${what}: a click on the floor at ${JSON.stringify(f)} put it at ${JSON.stringify(pos)}`);
    }
  };
  const place0 = (await project()).places[0];
  const f0 = await floorNear([place0.pos[0], place0.pos[2]]);
  if (!f0) fail("no floor found near the place in South Clock Town");
  await page.mouse.click(...f0.at);
  p = await project();
  onFloor(p.places[0].pos, f0, "the core sample's place");
  const [yaw0, pos0] = [p.places[0].yaw, p.places[0].pos];
  const mark = await markOf(pos0);
  await drag(mark, [mark[0] - 70, mark[1] + 20]);
  p = await project();
  if (p.places[0].yaw === yaw0 || JSON.stringify(p.places[0].pos) !== JSON.stringify(pos0)) {
    fail(`the place turned by a drag from its mark: yaw ${yaw0} became ${p.places[0].yaw}, at ${p.places[0].pos}`);
  }
  await clean("the core sample, its place moved and turned");

  // A new place in another of the game's rooms: North Clock Town, found by a search
  await go("/places", "#map-add-place");
  await page.click("#map-add-place");
  await page.waitForSelector('[data-place][data-ptr="/places/1"]', { timeout: 10000 });
  await page.click("[data-place] .map-scene-button");
  await page.fill(".map-scene-pop input", "north clock");
  await page.click('.map-scene-pop [data-scene="SCENE_BACKTOWN"]');
  await go("/places/1", '.map-place-room[data-loaded="SCENE_BACKTOWN/0"] .game-room-picker');
  await waitFor(() => document.querySelector(".game-room-picker").picker.toScreen(0, 0), "North Clock Town", 30000);
  const mid = await editor(() => {
    const b = document.querySelector(".game-room-picker"), c = b.querySelector("canvas").getBoundingClientRect();
    return b.picker.toWorld(c.width / 2, c.height / 2);
  });
  const f1 = await floorNear(mid);
  if (!f1) fail("no floor found in North Clock Town");
  await page.mouse.click(...f1.at);
  p = await project();
  if (p.places.length !== 2 || p.places[1].scene !== "SCENE_BACKTOWN") fail("the new place: " + JSON.stringify(p.places));
  onFloor(p.places[1].pos, f1, "the new place in North Clock Town");

  // The project's start: the annex's spawn
  await go("", '[data-ptr="/start"]');
  await page.selectOption('[data-ptr="/start"] select[aria-label="scene"]', { label: "annex" });
  p = await project();
  if (JSON.stringify(p.start) !== JSON.stringify({ scene: "annex", spawn: 0 })) fail("the start: " + JSON.stringify(p.start));
  if (!/begins in annex/.test(await page.textContent(".map-start-words"))) fail("the start isn't said in words");
  await build("the core sample, edited");

  // (the tests after it start with no toast of this one's left: a toast's button is theirs to find)
  await waitFor(() => !document.querySelector(".toast"), "the toasts gone", 30000);
};
