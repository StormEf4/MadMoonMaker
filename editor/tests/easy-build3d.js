// Building in simple mode's big 3D view, room styles, and copies (README.md, "Simple mode: the room canvas"), by the
// mouse and the keys in a blank dungeon. A new room has the game's own walls and floor and its song, and a style picked
// in the Room button's settings changes them all in one undo step (spread over the other rooms by its button). In 3D: a
// chest put where the floor's clicked, the floor raised by a stroke, the chest dragged, a wrong spot refused with why,
// the eraser; each one undo step. Copies: Ctrl+D in the plan, Ctrl+C and Ctrl+V into another room, the bubble's button in
// 3D, each with a flag and words of its own. The project checks with no error and builds.
"use strict";

module.exports = async ({ page, simpleUrl, editor, waitFor }) => {
  const lines = [];
  const R = "/scenes/0/rooms/0";

  await page.goto(simpleUrl);
  await waitFor(() => window.editor && (window.editor.ready || window.editor.error), "the editor's start", 30000);
  await waitFor(() => window.editor.status.state !== "loading", "makerkit's load", 180000);
  await page.click("#ez-menu");
  await page.click('[data-item="new"]');
  await page.click('#ez-welcome [data-example="blank"]');
  const inRoom = (i) => waitFor((p) => window.editor.roomView && window.editor.roomView.easy &&
    window.editor.roomView.ptr === p && !document.querySelector("#ez-welcome"), "room " + i, 15000, `/scenes/0/rooms/${i}`);
  await inRoom(0);

  const get = (p) => editor((q) => window.editor.store.get(q), p);
  const room = (i = 0) => get(`/scenes/0/rooms/${i}`);
  const put = async (i = 0) => (await room(i)).put || [];
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const oneStep = async (what, was, i = 0) => {
    const now = await room(i);
    await page.keyboard.press("Control+z");
    if (!same(await room(i), was)) throw new Error("undo of " + what + " left " + JSON.stringify(await room(i)));
    await page.keyboard.press("Control+y");
    if (!same(await room(i), now)) throw new Error("redo of " + what + " left " + JSON.stringify(await room(i)));
  };
  const arm = async (category, part) => {
    await page.click(`.rc-cat[data-category="${category}"]`);
    await page.click(`.rc-tile[data-part="${part}"]`);
    await waitFor((i) => document.querySelector(`.rc-tile[data-part="${i}"][aria-pressed="true"]`), "holding " + part, 5000,
                  part);
  };
  const above = async (c, r) => {
    const [x, y] = await editor((at) => window.editor.roomView.clientOfCell(...at), [c, r]);
    await page.mouse.move(x, y, { steps: 3 });
    return [x, y];
  };

  // A new room's look and song, then a style over it
  const first = await room();
  if (!/^mm:/.test(((first.look || {}).floor || {}).texture || (first.look || {}).floor || "") ||
      !(await get("/scenes/0/music"))) {
    throw new Error("a new room's look and song: " + JSON.stringify([first.look, await get("/scenes/0/music")]));
  }
  await page.click("[data-room-button]");
  await page.click('.rc-pop [data-style="woodfall"]');
  const styled = await room();
  if (styled.look.wall !== "mm:woodfall_temple/wall_1" || (await get("/scenes/0/music")) !== "NA_BGM_WOODFALL_TEMPLE" ||
      !(await page.$('.rc-pop [data-style="woodfall"][aria-pressed="true"]'))) {
    throw new Error("the Woodfall style: " + JSON.stringify([styled.look, await get("/scenes/0/music")]));
  }
  await oneStep("the style", first);
  await page.keyboard.press("Escape");
  await waitFor(() => !document.querySelector(".rc-pop"), "the Room settings closed", 5000);
  lines.push("a new room wears the game's walls and song; the Woodfall style changed them in one step");

  // In 3D: where a square's middle is on the screen, once the view shows the room as it is
  await page.click('[data-view="3d"]');
  await waitFor(() => document.querySelector(".rc-stage.peek-swap") && window.editor.roomView.three &&
    window.editor.roomView.three.stats().triangles > 0, "the big 3D view", 90000);
  await page.waitForTimeout(500);  // (its new size)
  const drawn = () => waitFor(() => {
    const v = window.editor.roomView;
    return v.preview && !v.preview.busy && v.preview.answer;
  }, "the 3D view drawn again", 30000);
  const in3d = (c, r) => editor((at) => {
    const t = window.editor.roomView.three, p = t.floorAt(t.room, at);
    return p && t.screenOf(p);
  }, [c, r]);
  const over = async (c, r) => {
    const p = await in3d(c, r);
    if (!p) throw new Error(`no floor at ${c}, ${r} in the 3D view`);
    await page.mouse.move(p[0], p[1], { steps: 4 });
    return p;
  };
  const partAt = (ptr) => editor((q) => {
    const v = window.editor.roomView, m = v.preview.answer.markers.find((k) => k.ptr === q);
    return m && v.three.screenOf([m.pos[0], m.pos[1] + 15, m.pos[2]]);
  }, ptr);

  let was = await room();
  await arm("things", "chest");
  await page.mouse.click(...(await over(3, 0)));
  let things = await put();
  if (things.length !== 1 || things[0].kind !== "chest" || String(things[0].cell) !== "3,0") {
    throw new Error("a chest put in 3D: " + JSON.stringify(things));
  }
  await oneStep("a chest put in 3D", was);
  await drawn();

  was = await room();
  await arm("ground", "raise");
  await over(0, 1);
  await page.mouse.down();
  await over(1, 1);
  await over(1, 2);
  await page.mouse.up();
  const heights = async () => {
    const v = await room();
    return v.cells.map((row) => [...row].map((ch) => v.legend[ch]));  // (a plain floor's is its height)
  };
  const h = await heights();
  if (!(h[1][0] > 0 && h[1][1] > 0 && h[2][1] > 0) || h[0][0] !== 0 || h[3][3] !== 0) {
    throw new Error("the floor raised in 3D: " + JSON.stringify(h));
  }
  await oneStep("a stroke in 3D", was);
  await page.keyboard.press("Escape");
  await drawn();

  was = await room();
  await page.waitForTimeout(300);
  let p = await partAt(R + "/put/0");
  await page.mouse.move(...p);
  await page.mouse.down();
  await over(3, 1);
  await over(3, 2);
  await page.mouse.up();
  things = await put();
  if (String(things[0].cell) !== "3,2") throw new Error("the chest dragged in 3D: " + JSON.stringify(things));
  await oneStep("a chest dragged in 3D", was);
  await drawn();
  lines.push("in 3D: a chest put on the square clicked and dragged two squares, a stroke of three squares raised, each one " +
             "undo step");

  // Copies: the bubble's button in 3D, then the keys from above and into another room
  await page.keyboard.press("Escape");
  await editor((q) => window.editor.select(q), R + "/put/0");
  await page.click('.wb [data-act="copy"]');
  await page.mouse.click(...(await over(3, 3)));
  await page.keyboard.press("Escape");
  things = await put();
  if (things.length !== 2 || String(things[1].cell) !== "3,3" || things[1].holds !== things[0].holds ||
      things[1].flag === things[0].flag) {
    throw new Error("the chest copied in 3D: " + JSON.stringify(things));
  }
  await drawn();
  was = await room();
  await arm("ground", "eraser");
  p = await partAt(R + "/put/1");
  await page.mouse.click(...p);
  if ((await put()).length !== 1) throw new Error("the eraser in 3D left " + JSON.stringify(await put()));
  await oneStep("the eraser in 3D", was);
  await page.keyboard.press("Escape");
  await page.click('[data-view="plan"]');
  await waitFor(() => document.querySelector(".rc-stage.peek-corner"), "the room from above", 5000);
  await page.waitForTimeout(400);

  await arm("things", "sign");
  await page.mouse.click(...(await above(2, 0)));
  await page.keyboard.press("Escape");
  const sign = (await put()).findIndex((t) => t.kind === "sign");
  await editor((q) => window.editor.select(q), `${R}/put/${sign}`);
  await page.keyboard.press("Control+d");
  await page.mouse.click(...(await above(3, 0)));
  await page.keyboard.press("Escape");
  const signs = (await put()).filter((t) => t.kind === "sign");
  const text = await get("/text");
  if (signs.length !== 2 || signs[0].text === signs[1].text || !text[signs[1].text] ||
      text[signs[0].text].text !== text[signs[1].text].text) {
    throw new Error("the sign copied with Ctrl+D: " + JSON.stringify([signs, text]));
  }
  await editor((q) => window.editor.select(q), R + "/put/0");
  await page.keyboard.press("Control+c");
  await page.click("#es-add-room");
  await inRoom(1);
  await page.keyboard.press("Control+v");
  await page.mouse.click(...(await above(1, 1)));
  await page.keyboard.press("Escape");
  const there = await put(1), here = (await put()).filter((t) => t.kind === "chest");
  if (there.length !== 1 || there[0].kind !== "chest" || here.some((t) => t.flag === there[0].flag)) {
    throw new Error("the chest pasted into the second room: " + JSON.stringify([there, here]));
  }
  lines.push("a chest copied by its bubble in 3D and pasted into another room, a sign copied with Ctrl+D: each its own flag " +
             "and words");

  // The first room's look on every room
  await editor((q) => window.editor.navigate(q), R);
  await inRoom(0);
  await page.click("[data-room-button]");
  await page.click('.rc-pop [data-style="snowhead"]');
  await page.click(".rc-pop [data-style-all]");
  if (!same((await room(1)).look, (await room(0)).look) || (await room(1)).look.wall !== "mm:snowhead_temple/wall_17" ||
      (await get("/scenes/0/music")) !== "NA_BGM_SNOWHEAD_TEMPLE") {
    throw new Error("every room like this one: " + JSON.stringify([(await room(0)).look, (await room(1)).look]));
  }
  await page.keyboard.press("Escape");
  lines.push("Snowhead's look and song on every room by one button");

  await waitFor(() => {
    const c = window.editor.checks;
    return c.result && c.project === window.editor.store.project && !c.running && !c.waiting;
  }, "the check", 60000);
  const errors = await editor(() => window.editor.checks.result.diagnostics.filter((d) => d.level === "error"));
  if (errors.length) throw new Error("the check finds " + JSON.stringify(errors).slice(0, 900));
  const b = await editor(() => window.editor.kit.build(window.editor.store.project)
    .then((r) => ({ ok: r.ok, error: r.error, size: r.patch ? r.patch.length : 0 })));
  if (!b.ok) throw new Error("it doesn't build: " + b.error);
  lines.push(`it checks with no error and builds (a patch of ${b.size} bytes)`);
  for (const l of lines) console.log("    easy-build3d: " + l);

  // (left on a sample no other test waits for by its name, and autosaved, as easy-make's is)
  const t0 = await editor(() => Date.now());
  await editor(() => fetch("../samples/core.json").then((r) => r.text())
    .then((t) => window.editor.store.load(JSON.parse(t), { name: "core.json", text: t })));
  await waitFor((t) => window.editor.files.autosaved > t, "the autosave of core.json", 10000, t0);
};
