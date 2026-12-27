// The game's own boss fights (README.md, "The game's own fights"), by the mouse as a first-time maker would, in a hall
// and an arena of its own: all twenty-two's tiles in the palette; Odolwa put in the arena, whose door waits for its room
// cleared, and what the arena hasn't got for him said in plain words in his bubble and on his page; his own room
// brought in, read from the maker's ROM, in one step of the undo: he's in it with his reward, a way out goes there from
// where he stood, and the door waits for nobody; its toast's Undo brings him back, and goes once there's another step.
// Goht, who can't be beaten without fire arrows: switched on for Link on his page, with the bow and the magic they need,
// and the magic taken away again said. A Wizrobe's stands dragged, added, refused on one another and taken away, its
// kind chosen, a fight of the maker's own made with its body and given back to the game. A pirate leader, and where she
// sends Link. In advanced mode, whose fight a boss is chosen from a list. The check says what it should of each, and
// the own room and the Wizrobe build.
"use strict";

const floor = (cols, rows) => Array(rows).fill("a".repeat(cols));
const PROJECT = {
  format: "maker-2", name: "Fights", begin: "dungeon", text: { hello: { text: "A" } }, flags: ["found"],
  scenes: [{ name: "keep", kind: "dungeon", rooms: [
    { name: "hall", at: [0, 0], cell: 100, height: 400, legend: { a: 0 }, cells: floor(10, 8), put: [] },
    { name: "arena", at: [1000, 0], cell: 100, height: 900, legend: { a: 0 }, cells: floor(12, 12), put: [] }],
    doors: [{ rooms: ["hall", "arena"], kind: "shutter", at: [1000, 400], lock: "clear" }],
    spawns: [{ room: "hall", cell: [2, 4], yaw: 90 }] }], start: { scene: "keep", spawn: 0 } };
const HALL = "/scenes/0/rooms/0", ARENA = "/scenes/0/rooms/1", BOSS = ARENA + "/put/0";
const BIG = ["odolwa", "goht", "gyorg", "twinmold", "majora", "igos"];
const SMALL = ["gekko_jelly", "gekko", "wizrobe", "gomess", "wart", "pirate"];
const OCARINAS = ["gohma", "king_dodongo", "barinade", "phantom_ganon", "volvagia", "morpha", "bongo_bongo", "twinrova",
  "ganondorf", "ganon"].map((n) => "oot_" + n);

module.exports = async ({ page, url, simpleUrl, editor, waitFor }) => {
  const lines = [], fail = (m) => { throw new Error(m); };
  const is = (a, b, what) => JSON.stringify(a) === JSON.stringify(b) || fail(`${what}: ${JSON.stringify(a)}, not ` +
    JSON.stringify(b));
  const until = (test, what, arg = null, ms = 8000) => waitFor(test, what, ms, arg);
  const get = (ptr) => editor((p) => window.editor.store.get(p), ptr);
  const text = (sel) => page.$eval(sel, (e) => e.textContent.replace(/\s+/g, " ").trim());
  const start = async (where) => {
    await page.goto(where);
    await waitFor(() => window.editor && (window.editor.ready || window.editor.error), "the editor's start", 30000);
    await waitFor(() => window.editor.status.state !== "loading", "makerkit's load", 180000);
    await waitFor(() => window.editor.rom.state === "ok", "the ROM", 60000);
  };
  const load = (project, route = ARENA) => editor(([p, r]) => {
    window.editor.store.load(p, { name: "fights.json", text: JSON.stringify(p) });
    window.editor.navigate(r);
  }, [project, route]);
  const roomShown = (ptr) => until((p) => window.editor.roomView && window.editor.roomView.ptr === p &&
    window.editor.roomView.plan && window.editor.roomView.plan.w > 0, "the plan of " + ptr, ptr);
  const checked = async () => {
    await waitFor(() => {
      const c = window.editor.checks;
      return c.result && c.project === window.editor.store.project && !c.running && !c.waiting;
    }, "the check", 120000);
    return editor(() => window.editor.checks.result.diagnostics.map((d) => `${d.level}:${d.code}`));
  };
  const says = async (what, warnings = []) => is((await checked()).sort(), warnings.map((w) => "warning:" + w).sort(),
                                                  "what the check says of " + what);
  const builds = async (what) => {
    await says(what);
    const r = await editor(() => window.editor.kit.build(window.editor.store.project).then(
      (a) => ({ ok: a.ok, error: a.error || null }), (e) => ({ ok: false, error: String(e.message || e) })));
    if (!r.ok) fail(`${what} doesn't build: ${r.error}`);
  };
  const at = (c, r) => editor(([c, r]) => window.editor.roomView.clientOfCell(c, r), [c, r]);
  const place = async (fight, c, r) => {
    await load(PROJECT);
    await roomShown(ARENA);
    await page.click('.rc-cat[data-category="boss"]');
    await page.click(`.rc-tile[data-part="fight:${fight}"]`);
    await until(() => window.editor.roomView.plan.d.placing, "holding " + fight);
    const [x, y] = await at(c, r);
    await page.mouse.move(x, y);
    await page.waitForTimeout(60);
    await page.mouse.click(x, y);
    await until((p) => window.editor.store.get(p), "putting " + fight, BOSS);
    await page.waitForSelector(".wb [data-open]");
    await checked();
    return get(BOSS);
  };
  const openPage = async (fight) => {
    await page.click(".wb [data-open]");
    await page.waitForSelector(`.ch-boss[data-easy="fight"][data-fight="${fight}"]`);
  };
  const drag = async ([x0, y0], [x1, y1]) => {
    await page.mouse.move(x0, y0);
    await page.mouse.down();
    await page.mouse.move(x1, y1, { steps: 8 });
    await page.mouse.up();
    await page.waitForTimeout(80);
  };

  // ------------------------------------------------------------------------------------------------ Odolwa
  await start(simpleUrl);
  is(await place("odolwa", 5, 5), { kind: "boss", fight: "odolwa", cell: [5, 5],
     reward: { flag: "odolwa_beaten", heart: "odolwa_heart", warp: "back" } }, "Odolwa as his tile puts him");
  is(await get("/flags"), ["found", "odolwa_beaten", "odolwa_heart"], "the flags of his reward");
  const tiles = await page.$$eval('.rc-tile[data-part^="fight:"]', (l) => l.map((e) => e.dataset.part.slice(6)).sort());
  is(tiles, [...BIG, ...SMALL, ...OCARINAS].sort(), "the fights' tiles");
  // (his arena is narrow for him: said in his bubble and on his page, with his own room offered)
  await says("Odolwa's arena", ["fight-narrow"]);
  if (!/^Arena is small for Odolwa's fight\./.test(await text(".wb .fi-says"))) {
    fail("his bubble says of his room: " + await text(".wb .fi-says"));
  }
  await openPage("odolwa");
  is(await text(".ch-boss h2.ch-name"), "Odolwa", "his page's heading");
  if (!/small for Odolwa's fight/.test(await text('[data-sec="room"]'))) fail("his page says nothing of his room");
  if (await page.$('[data-sec="needs"]')) fail("Odolwa's page says he needs something");
  // His own room: one step
  const before = await editor(() => window.editor.store.version);
  await page.click('[data-act="own-room"]');
  await until(() => window.editor.store.get("/scenes").length === 2, "his own room", null, 60000);
  is(await editor(() => window.editor.store.version), before + 1, "the steps his own room took");
  await until(() => location.hash === "#/scenes/1/rooms/0", "his own room shown");
  const [keep, lair] = await get("/scenes");
  is([lair.name, lair.rooms.length, lair.spawns.length], ["odolwa_lair", 1, 1], "his own room's scene");
  const boss = lair.rooms[0].put.find((t) => t.kind === "boss");
  is([boss.fight, boss.reward], ["odolwa", { warp: "back", flag: "odolwa_beaten", heart: "odolwa_heart" }],
     "Odolwa in his own room");
  is(keep.rooms[1].put, [], "what's left in the arena");
  const way = Object.keys(keep.rooms[1].legend).find((k) => keep.rooms[1].legend[k].exit);
  is(keep.rooms[1].legend[way].exit, { scene: "odolwa_lair", spawn: 0 }, "the way out where he stood");
  is(keep.rooms[1].cells[5][5], way, "the square he stood on");
  is("lock" in keep.doors[0], false, "the door still waiting for its room to be cleared");
  // Undone from its toast: he's back where he was
  await page.click('.toast:has-text("Odolwa is in its own room now") button');
  await until((p) => location.hash === "#" + p, "the arena again", ARENA);
  is([(await get("/scenes")).length, (await get(BOSS)).fight, (await get("/scenes/0/doors/0")).lock],
     [1, "odolwa", "clear"], "the arena after the Undo");
  // A toast's Undo is of the last step: another step takes it down
  await page.click('.wb [data-act="own-room"]');
  await until(() => window.editor.store.get("/scenes").length === 2 && document.querySelector(".toast button"),
              "his own room again", null, 60000);
  await editor(() => window.editor.store.set("/name", "Fights, again"));
  await until(() => !document.querySelector(".toast button"), "the toast gone with another step");
  await page.waitForSelector(".wb [data-open]");
  if (await page.$('.wb [data-act="own-room"]')) fail("his own room is offered in his own room");
  await builds("Odolwa in his own room");
  lines.push("Odolwa put, his own room brought in and undone");

  // ------------------------------------------------------------------------------------------------ Goht
  await place("goht", 5, 5);
  await says("Goht", ["fight-needs", "fight-needs", "fight-shape"]);
  await openPage("goht");
  const how = () => page.$$eval('[data-sec="needs"] [data-how]', (l) => l.map((e) => [e.closest("[data-toggle]")
    .dataset.toggle, e.dataset.how].join(" ")));
  is(await how(), ["has-bow none", "has-fire_arrow none", "has-magic none"], "what Goht needs");
  await page.click('[data-toggle="has-fire_arrow"]');
  is(await get("/link"), { magic: 1, has: ["bow", "fire_arrow"] }, "Link with fire arrows");
  is(await how(), ["has-bow begins", "has-fire_arrow begins", "has-magic begins"], "what Goht needs, given");
  await says("Goht with fire arrows", ["fight-shape"]);
  await page.click('[data-toggle="has-magic"]');
  is(await how(), ["has-bow begins", "has-fire_arrow begins", "has-magic none"], "what Goht needs, with no magic");
  await says("fire arrows and no magic", ["fight-shape", "link-magic"]);
  await page.click('[data-toggle="has-bow"]');
  is(await get("/link"), undefined, "Link with the bow taken away");
  lines.push("Goht's fire arrows given and taken away");

  // ------------------------------------------------------------------------------------------------ a Wizrobe
  is(await place("wizrobe", 5, 5), { kind: "boss", fight: "wizrobe", cell: [5, 5], reward: { flag: "wizrobe_beaten" } },
     "a Wizrobe as its tile puts it");
  const shown = () => page.$$eval(".wp-stop[data-stop]", (l) => l.map((e) => e.dataset.stop));
  is(await shown(), ["1", "2", "3", "4"], "its stands shown");
  const stop = (k) => page.$eval(`[data-stop="${k}"]`, (e) => {
    const r = e.getBoundingClientRect();
    return [r.left + r.width / 2, r.top + r.height / 2];
  });
  await drag(await stop(1), await at(1, 1));
  let stands = (await get(BOSS)).stands;
  is([stands.length, stands[0]], [4, [1, 1]], "its first stand, dragged");
  await page.click("[data-stand-more]");
  is((await get(BOSS)).stands.length, 5, "a stand added");
  // On another: it goes back, with why
  stands = (await get(BOSS)).stands;
  await drag(await stop(2), await stop(1));
  is((await get(BOSS)).stands, stands, "its stands after one was let go on another");
  if (!await editor(() => [...document.querySelectorAll(".toast")].some((t) => /a stand there already/.test(
    t.textContent)))) fail("nothing says why a stand went back");
  await page.click('[data-stop="5"]');
  await page.click("[data-stop-away]");
  is((await get(BOSS)).stands.length, 4, "a stand taken away");
  await page.click('.wb [data-pick="fire"]');
  is((await get(BOSS)).variant, "fire", "the kind it is");
  await builds("a Wizrobe on its stands");
  await openPage("wizrobe");
  await page.click('[data-act="make-own"]');
  await page.waitForSelector('.ch-boss[data-easy="boss"]');
  const own = await get(BOSS);
  if ("fight" in own || "stands" in own || own.look !== "wizrobe" || !own.phases.length ||
      !Object.keys(await get("/cards")).length) fail("a fight of the maker's own: " + JSON.stringify(own));
  await says("a Wizrobe of the maker's own");
  await page.click('[data-act="game-wizrobe"]');
  await page.waitForSelector('.ch-boss[data-easy="fight"]');
  is(await get(BOSS), { kind: "boss", cell: [5, 5], reward: { flag: "wizrobe_beaten" }, fight: "wizrobe" },
     "the game's Wizrobe again");
  is([await get("/cards") || {}, Object.keys(await get("/text"))], [{}, ["hello"]], "what its own fight left behind");
  lines.push("a Wizrobe's stands, kind and own fight");

  // ------------------------------------------------------------------------------------------------ a pirate leader
  await place("pirate", 5, 5);
  await openPage("pirate");
  await page.click('[data-sec="kind"] [data-pick="green"]');
  await page.selectOption("[data-lost]", "back");
  is([(await get(BOSS)).variant, (await get(BOSS)).lost], ["green", "back"], "the pirate leader's choices");
  await page.selectOption("[data-lost]", "0");
  is("lost" in await get(BOSS), false, "the start point said as nothing");
  await page.click('.ch-boss [data-toggle="refuse-heal"]');
  is((await get(BOSS)).refuse, ["heal"], "what her fight refuses");
  await says("a pirate leader");

  // ------------------------------------------------------------------------------------------------ advanced mode
  await start(url);
  const put = [{ kind: "boss", fight: "gomess", cell: [5, 5], reward: { flag: "found" } }];
  const [hall, arena] = PROJECT.scenes[0].rooms;
  await load({ ...PROJECT, scenes: [{ ...PROJECT.scenes[0], rooms: [hall, { ...arena, put }] }] }, BOSS);
  await page.waitForSelector('.bk.boss[data-fight="gomess"]');
  const list = 'select[aria-label="its fight"]', chosen = () => page.$eval(list, (e) => e.selectedOptions[0].textContent);
  is(await chosen(), "The game's own: Gomess", "whose fight it is");
  await page.selectOption(list, { label: "Of your own" });
  await page.waitForSelector(".bk.boss .hs-seg");
  is(["fight" in await get(BOSS), (await get(BOSS)).look], [false, "gomess"], "Gomess with a fight of the maker's own");
  await page.selectOption(list, { label: "The game's own: Wart" });
  await page.waitForSelector('.bk.boss[data-fight="wart"]');
  is(await get(BOSS), { kind: "boss", cell: [5, 5], reward: { flag: "found" }, fight: "wart" }, "Wart as in the game");
  await says("Wart as in the game");
  lines.push("a pirate leader; whose fight it is in advanced mode");
  return lines.join("\n");
};
