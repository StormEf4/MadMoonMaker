// The parts that move, and the switches that aren't a floor's (README.md, "Simple mode: the parts that move"), put, set
// and connected by the mouse as a first-time maker would, in a room of its own: two halls joined by a way two squares
// wide, and a pit. A gate put in the way fits it, wall to wall, and says nothing opens it; Connect joins it to a crystal
// switch, whose bubble and the gate's say so. An eye switch goes on the wall the pointer's nearest, never on open floor.
// A platform put over the pit has a path across it: its stop dragged on the plan (one undo step), one more made by the +
// on a leg, put higher, taken away; a stop let go behind a wall goes back, with why. It starts on the eye switch. A
// guard walks a beat and sends Link back. A rule waits for the foes round its spot. A gate turned, moved, copied and
// made wider is refitted. The whole checks with no error, and builds.
"use strict";

const CELLS = ["aaaaa.aaaaaaaa",
               "aaaaa.aaaaaaaa",
               "aaaaaaaaapppaa",
               "aaaaaaaaapppaa",
               "aaaaa.aaapppaa",
               "aaaaa.aaapppaa",
               "aaaaa.aaapppaa"];
const PROJECT = {
  format: "maker-2", name: "Moving parts", scenes: [{ name: "keep", kind: "dungeon", rooms: [{ name: "hall", at: [0, 0],
    cell: 100, height: 300, cells: CELLS, legend: { a: 0, p: { pit: true } }, put: [] }],
    spawns: [{ room: "hall", cell: [1, 5] }] }], start: { scene: "keep", spawn: 0 } };

module.exports = async ({ page, simpleUrl, editor, waitFor }) => {
  const lines = [], R = "/scenes/0/rooms/0";
  const fail = (m) => { throw new Error(m); };
  const until = (test, what, arg = null, ms = 8000) => waitFor(test, what, ms, arg);
  const put = () => editor((p) => window.editor.store.get(p + "/put"), R);
  const undo = () => editor(() => window.editor.store.undo());

  await page.goto(simpleUrl);
  await waitFor(() => window.editor && (window.editor.ready || window.editor.error), "the editor's start", 30000);
  await waitFor(() => window.editor.status.state !== "loading", "makerkit's load", 180000);
  await editor(([p, r]) => {
    window.editor.store.load(p, { name: "movers.json", text: JSON.stringify(p) });
    window.editor.navigate(r);
  }, [PROJECT, R]);
  await until((p) => window.editor.roomView && window.editor.roomView.easy && window.editor.roomView.ptr === p &&
    window.editor.roomView.plan && window.editor.roomView.plan.w > 0, "the room's plan", R);
  await page.waitForTimeout(120);

  const at = (c, r) => editor(([c, r]) => window.editor.roomView.clientOfCell(c, r), [c, r]);
  const spot = (x, z) => editor(([x, z]) => window.editor.roomView.clientOf(x, z), [x, z]);
  const arm = async (cat, id) => {
    await page.click(`.rc-cat[data-category="${cat}"]`);
    await page.click(`.rc-tile[data-part="${id}"]`);
    await until((i) => document.querySelector(`.rc-tile[data-part="${i}"][aria-pressed="true"]`) &&
      window.editor.roomView.plan.d.placing, "holding " + id, id);
  };
  const place = async (cat, id, [x, y]) => {
    const n = (await put()).length;
    await arm(cat, id);
    await page.mouse.move(x, y);
    await page.waitForTimeout(60);
    await page.mouse.click(x, y);
    await until(([p, k]) => window.editor.store.get(p + "/put").length === k + 1, "putting " + id, [R, n]);
    return (await put())[n];
  };
  const drag = async ([x0, y0], [x1, y1]) => {
    await page.mouse.move(x0, y0);
    await page.mouse.down();
    await page.mouse.move(x1, y1, { steps: 10 });
    await page.mouse.up();
    await page.waitForTimeout(60);
  };
  const checked = () => waitFor(() => {
    const c = window.editor.checks;
    return c.result && c.project === window.editor.store.project && !c.running && !c.waiting;
  }, "the check", 120000);
  const problems = async () => {
    await checked();
    return editor(() => window.editor.checks.result.diagnostics.filter((d) => d.level === "error"));
  };
  const free = () => page.keyboard.press("Escape").then(() => page.keyboard.press("Escape"));

  const near = (a, b, d = 6) => a.every((x, i) => Math.abs(x - b[i]) <= d);
  const covers = (k) => editor(async ([p, k]) => {  // (what it covers of the floor: [x0, z0, x1, z1])
    const { footprint } = await import(new URL("src/rooms/movers.js", document.baseURI));
    const room = window.editor.store.get(p), c = footprint(room, room.put[k]);
    return [0, 1, 0, 1].map((i, n) => Math.round(Math[n < 2 ? "min" : "max"](...c.map((q) => q[i]))));
  }, [R, k]);
  const pick = async (k, [x, y]) => {  // (a part chosen by a click: its bubble)
    await free();
    for (let i = 0; ; i++) {
      await page.mouse.click(x, y);
      try {
        await until((ptr) => document.querySelector(`.wb[data-ptr="${ptr}"]`), "its bubble", `${R}/put/${k}`, 2500);
        return;
      } catch (e) {
        if (i === 2) throw e;
      }
    }
  };
  const bubble = () => editor(() => document.querySelector(".wb").innerText.replace(/\s+/g, " "));
  const oneStep = async (what, was) => {
    const now = JSON.stringify(await put());
    await undo();
    const back = JSON.stringify(await put());
    await editor(() => window.editor.store.redo());
    if (back !== JSON.stringify(was) || JSON.stringify(await put()) !== now) fail(what + " isn't one undo step");
  };

  // A gate in the way between the halls: across it, wall to wall, shut
  const gate = await place("puzzles", "gate", await at(5, 2));
  if (gate.kind !== "thing" || gate.solid !== "box" || !gate.moves_on || gate.moves !== "up") fail("the gate put: " + JSON.stringify(gate));
  const g0 = await covers(0);
  if (Math.abs(g0[1] - 200) > 2 || Math.abs(g0[3] - 400) > 2 || g0[0] < 490 || g0[2] > 610) {
    fail("the gate doesn't shut the way from wall to wall: it covers " + g0);
  }
  const said = await bubble();
  if (!/Nothing opens it yet/.test(said)) fail("the gate's bubble doesn't say that nothing opens it: " + said);

  // The two switches that aren't a floor's
  const crystal = await place("puzzles", "switch:crystal", await at(3, 1));
  if (crystal.type !== "crystal" || crystal.on) fail("the crystal switch put: " + JSON.stringify(crystal));
  await arm("puzzles", "switch:eye");
  const open = await at(2, 3);
  await page.mouse.move(...open);
  await page.waitForTimeout(80);
  await page.mouse.click(...open);
  await page.waitForTimeout(80);
  if ((await put()).length !== 2) fail("an eye switch went on open floor: " + JSON.stringify((await put())[2]));
  const [ex, ey] = await at(0, 3);
  await page.mouse.click(ex - 8, ey);
  await until((p) => window.editor.store.get(p + "/put").length === 3, "the eye switch on the wall", R);
  const eye = (await put())[2];
  if (eye.type !== "eye" || eye.on !== "wall" || eye.yaw !== 90) fail("the eye switch put: " + JSON.stringify(eye));

  // Connected: the crystal opens the gate, in words
  await pick(1, await at(3, 1));
  await page.click('.wb [data-act="connect"]');
  await until(() => document.querySelector("[data-connecting]"), "connecting");
  await page.mouse.click(...await editor(([x, z]) => window.editor.roomView.clientOf(x, z), [550, 300]));
  await until((p) => {
    const t = window.editor.store.get(p + "/put");
    return JSON.stringify(t[0].moves_on) === JSON.stringify({ switch: t[1].flag });
  }, "the crystal switch connected to the gate", R);
  await pick(0, await spot(550, 300));
  const how = await bubble();
  if (!/crystal switch/.test(how)) fail("the gate's bubble doesn't say what opens it: " + how);
  lines.push("a gate put in the way covers it wall to wall (" + g0 + "); an eye switch goes on a wall and never on open " +
             "floor; the crystal switch connected to the gate opens it, and its bubble says so");

  // A platform over the pit, its path across it
  const plat = await place("platforms", "platform", await at(9, 4));
  if (!plat.path || plat.path.length !== 1 || plat.motion !== "path") fail("the platform put: " + JSON.stringify(plat));
  const stopAt = (k) => page.$eval(`.wp-stop[data-stop="${k}"]`, (e) => {
    const r = e.getBoundingClientRect();
    return [r.x + r.width / 2, r.y + r.height / 2];
  });
  const hidden = await editor(() => {
    const b = document.querySelector(".wb").getBoundingClientRect();
    return [...document.querySelectorAll(".wp-stop")].filter((e) => {
      const r = e.getBoundingClientRect(), x = r.x + r.width / 2, y = r.y + r.height / 2;
      return x > b.left && x < b.right && y > b.top && y < b.bottom;
    }).length;
  });
  if (hidden) fail("the platform's bubble hides its path's stops");
  let was = await put();
  await drag(await stopAt(1), await at(12, 6));
  let now = (await put())[3];
  if (JSON.stringify(now.path) === JSON.stringify(plat.path)) fail("dragging the stop left the path as it was: " + JSON.stringify(now));
  await oneStep("dragging a stop", was);

  // One more stop from the + on its leg, dragged along the pit; put higher; one behind a wall goes back, with why
  const plus = await page.$eval('.wp-add[data-stop-add="1"]', (e) => {
    const r = e.getBoundingClientRect();
    return [r.x + r.width / 2, r.y + r.height / 2];
  });
  was = await put();
  await drag(plus, await at(10, 2));
  now = (await put())[3];
  if (now.path.length !== 2 || !near([now.path[0][0], now.path[0][2]], [1050, 250])) fail("the stop added: " + JSON.stringify(now));
  await oneStep("adding a stop", was);
  await page.click('.wp-stop[data-stop="1"]');
  await page.waitForSelector('.wp-pop[data-stop-pop="1"]');
  await page.click(".wp-pop [data-stop-up]");
  const up = (await put())[3];
  if (up.path[0][1] !== now.path[0][1] + 20) fail("Higher put the stop at " + JSON.stringify(up.path));
  await page.keyboard.press("Escape");
  await drag(await stopAt(2), await at(5, 5));
  if (JSON.stringify((await put())[3]) !== JSON.stringify(up)) fail("a stop let go in a wall stayed: " + JSON.stringify((await put())[3]));
  if (!await editor(() => [...document.querySelectorAll(".toast")].some((t) => /wall/.test(t.textContent)))) {
    fail("a stop let go in a wall doesn't say why it went back");
  }
  await page.click('.wp-stop[data-stop="1"]');
  await page.click(".wp-pop [data-stop-away]");
  if ((await put())[3].path.length !== 1) fail("the stop wasn't taken away");
  lines.push("a platform over the pit has a path across it: its stop dragged, one added by the + on its leg, put higher " +
             "and taken away, each one undo step; one let go in a wall goes back, with why");

  // It waits for the eye switch, then starts: chosen in its bubble, and said there
  await page.click('.wb [data-pick="starts"]');
  await until((p) => window.editor.store.get(p + "/put/3").moves === "starts", "the platform set to wait", R);
  await page.click(`.wb [data-cause$="/put/2"]`);
  await until((p) => {
    const t = window.editor.store.get(p + "/put");
    return JSON.stringify(t[3].moves_on) === JSON.stringify({ switch: t[2].flag });
  }, "the eye switch chosen in the platform's bubble", R);
  await until(() => /eye switch is shot, the platform starts/.test(document.querySelector(".wb").innerText), "its words");
  lines.push("the platform waits for the eye switch, chosen in its bubble, and its words say so");

  // A guard, his beat, and his other ways; the beaten foes of a rule's part of the room
  await free();
  const guard = await place("creatures", "guard", await at(2, 1));
  if (guard.kind !== "creature" || guard.idle !== "patrol" || !guard.catches || !guard.path) fail("the guard put: " + JSON.stringify(guard));
  if (!/Its beat/.test(await bubble()) || !(await page.$('.wp-stop[data-stop="1"]'))) fail("the guard's bubble: " + await bubble());
  await place("enemies", "enemy:keese", await at(7, 0));
  await place("puzzles", "rule", await at(7, 1));
  await page.click(".wb [data-foes]");
  await until((p) => Array.isArray(window.editor.store.get(p + "/put/6").when.beaten), "the rule's foes", R);
  const rule = (await put())[6];
  if (rule.when.beaten.join() !== "600,0,900,300") fail("the foes round the rule: " + JSON.stringify(rule));
  if (!/the foes near the spot are beaten/.test(await bubble())) fail("the rule's words: " + await bubble());
  lines.push("a guard walks a beat drawn the same way and catches Link; a rule waits for the foes round its spot");

  // The gate dragged across the way beside the pit, made narrower, turned and copied: fitted anew each time
  await free();
  was = await put();
  await drag(await spot(550, 300), await at(7, 5));
  const across = [600, 550, 900, 550];
  if (!near(await covers(0), across)) fail("the gate moved covers " + await covers(0));
  await oneStep("moving the gate", was);
  await pick(0, await spot(750, 550));
  await page.click('.wb [aria-label="how wide it is"] [data-pick="1"]');
  let c = await covers(0);
  if (c[2] - c[0] < 90 || c[2] - c[0] > 110) fail("the gate made one square wide covers " + c);
  await page.click('.wb [aria-label="how wide it is"] [data-pick="fit"]');
  await page.click('.wb [data-act="turn"]');
  c = await covers(0);
  if (c[2] - c[0] > 12 || Math.abs(c[3] - c[1] - 100) > 6) {  // (that way the floor's open: one square of it)
    fail("the gate turned covers " + c);
  }
  await undo();
  await page.keyboard.press("Control+d");
  await until(() => window.editor.roomView.plan.d.placing, "holding a copy of the gate");
  await page.mouse.click(...await at(5, 3));
  await until((p) => window.editor.store.get(p + "/put").length === 8, "the gate's copy", R);
  await free();
  now = await put();
  if (!near(await covers(7), [550, 200, 550, 400]) || now[7].yaw !== 90 ||
      JSON.stringify(now[7].moves_on) !== JSON.stringify(now[0].moves_on)) fail("the gate's copy: " + JSON.stringify(now[7]));
  lines.push("the gate moved, narrowed, turned and copied is fitted anew: across its way each time, its copy opened by the " +
             "same switch");

  // It checks with no error, and builds
  const bad = await problems();
  if (bad.length) fail("the check finds errors: " + JSON.stringify(bad).slice(0, 900));
  const built = await editor(() => window.editor.kit.build(window.editor.store.project)
    .then((r) => ({ ok: r.ok, error: r.error || null }), (e) => ({ ok: false, error: e.message })));
  if (!built.ok) fail("it doesn't build: " + built.error);
  lines.push("the project checks with no error and builds");
  return lines.join("\n");
};
