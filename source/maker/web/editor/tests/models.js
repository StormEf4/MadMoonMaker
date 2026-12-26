// The models part's test (README.md, "The game's models"), as a first-time maker meets it in simple mode: the palette's
// Models (its kinds, a search, a tile drawn from the maker's own ROM) and its tools' icons drawn from it too, a cow put
// in a room and changed from its bubble (its size, how it moves, solid, broken by a hit, a colour washed over it,
// another model chosen in the dialog), seen in the room's 3D view as itself; a person given any character's look, with a
// face and a move for talking, and one of the eight looks again; an enemy of the new ones put; the project clean and
// building. Then every setting in advanced mode's inspector.
"use strict";

module.exports = async ({ page, url, simpleUrl, editor, waitFor }) => {
  const R = "/scenes/0/rooms/0";
  const start = async (u) => {
    await page.goto(u);
    await waitFor(() => window.editor && (window.editor.ready || window.editor.error), "the editor's start", 30000);
    await waitFor(() => window.editor.status.state !== "loading", "makerkit's load", 180000);
    await editor(() => fetch("../samples/rooms.json").then((r) => r.text())
      .then((t) => window.editor.store.load(JSON.parse(t), { name: "rooms.json", text: t })));
    await editor((p) => window.editor.navigate(p), R);
    await waitFor(() => window.editor.roomView && window.editor.roomView.plan, "the room", 10000);
  };
  const clean = async (what) => {
    await waitFor(() => {
      const c = window.editor.checks;
      return c.result && c.project === window.editor.store.project && !c.running && !c.waiting;
    }, "the check of " + what, 120000);
    const errors = await editor(() => window.editor.checks.result.diagnostics.filter((d) => d.level === "error"));
    if (errors.length) throw new Error(`${what}: the check finds ${JSON.stringify(errors).slice(0, 500)}`);
  };
  const last = () => editor((p) => {
    const put = window.editor.store.get(p + "/put");
    return { n: put.length - 1, v: put[put.length - 1] };
  }, R);
  const expect = async (want, what) => {
    const { v } = await last();
    for (const [k, x] of Object.entries(want)) {
      if (JSON.stringify(v[k]) !== JSON.stringify(x)) throw new Error(`${what}: ${k} is ${JSON.stringify(v[k])}, not ` +
        JSON.stringify(x));
    }
  };
  const put = async (category, part, cell) => {
    await page.click(`.rc-cat[data-category="${category}"]`);
    if (category === "models") await page.fill(".md-search", part.words);
    const tile = `.rc-tile[data-part="${part.id}"]`;
    await page.waitForSelector(tile, { timeout: 5000 });
    await page.click(tile);
    await waitFor(() => window.editor.roomView.plan.d.placing, "holding " + part.id, 5000);
    const at = await editor(([c, r]) => window.editor.roomView.clientOfCell(c, r), cell);
    await page.mouse.move(at[0], at[1]);
    await page.mouse.down();
    await page.mouse.up();
    await waitFor(([p, k]) => {
      const t = (window.editor.store.get(p + "/put") || []).slice(-1)[0];
      return t && (t.model === k || t.enemy === k);
    }, "the " + part.id, 5000, [R, part.id.replace(/^\w+:/, "")]);
  };

  await start(simpleUrl);
  await page.click('.rc-cat[data-category="models"]');
  const kinds = await page.$$eval(".md-groups .rc-tile", (l) => l.length);
  if (kinds < 10) throw new Error(`the palette's Models show ${kinds} kinds`);

  // The tools' own icons: each names a model this runtime has, and the Things are drawn from the ROM, the pot as the pot
  const lost = await editor(async () => {
    const { iconNames, iconOf } = await import("./src/models/icons.js");
    return iconNames().filter((n) => !iconOf(n));
  });
  if (lost.length) throw new Error("icons whose models aren't in the list: " + lost.join(" "));
  await page.click('.rc-cat[data-category="things"]');
  for (const what of ["chest", "pot", "crate", "sign", "pickup"]) {
    await waitFor((n) => document.querySelector(`.rc-tile [data-art="${n}"][data-drawn="model"] canvas`),
                  `the ${what}'s icon from the ROM`, 20000, what);
  }
  await page.click('.rc-cat[data-category="models"]');

  // A cow: found by its name, drawn from the ROM, put, and changed from its bubble
  await put("models", { id: "model:cow/gCowSkel", words: "cow" }, [4, 3]);
  await waitFor(() => document.querySelector('.rc-tile[data-part="model:cow/gCowSkel"] [data-drawn="model"]'),
                "the cow's picture from the ROM", 20000);
  await page.waitForSelector('.wb[data-bubble="thing"]');
  await page.click('.wb [data-size="Big"]');
  await page.click('.wb [data-pick="slide"]');
  await expect({ scale: 1.5, motion: "slide" }, "the cow's size and motion");
  await page.click('.wb [data-pick="box"]');
  await page.click('.wb [data-fold="more"] > summary');
  await page.click('.wb [data-pick="break"]');
  await page.selectOption(".wb [data-drop]", "heart");
  await page.click('.wb [data-fold="looks"] > summary');
  await page.selectOption('.wb [data-look="anim"]', "Chew");
  await page.$eval('.wb [data-look="tint"]', (e) => {
    e.value = "#ff0000";
    e.dispatchEvent(new Event("change", { bubbles: true }));
  });
  await expect({ solid: "box", hit: "break", drop: "heart", model_look: { anim: "Chew", tint: [255, 0, 0] } },
               "the cow's settings");
  await clean("the cow");
  // In the 3D view it's the cow, not a box
  const body = await editor(async (p) => {
    const { bodyOf } = await import("./src/models/shelf.js");
    const { standOf } = await import("./src/models/stand.js");
    const put = window.editor.store.get(p + "/put");
    const node = await bodyOf(standOf(put[put.length - 1]), () => true);
    let n = 0;
    if (node) node.traverse((o) => { if (o.isMesh) n += o.geometry.attributes.position.count; });
    return n;
  }, R);
  if (body < 300) throw new Error(`the cow's body in 3D has ${body} points`);

  // Another model, from the dialog
  await page.click(".wb [data-md-change]");
  await page.fill(".md-dialog .md-search", "barrel");
  await page.click('.md-dialog .rc-tile[data-part="model:taru/gObjTaruBarrelDL"]');
  await expect({ model: "taru/gObjTaruBarrelDL", model_look: undefined, motion: "slide" }, "the model changed");
  await waitFor(() => !document.querySelector(".md-dialog"), "the dialog closed", 3000);

  // One of the new enemies
  await put("enemies", { id: "enemy:dinolfos" }, [1, 3]);
  await expect({ kind: "enemy", enemy: "dinolfos" }, "the enemy");
  await clean("the enemy");

  // A person as any character
  await editor((p) => window.editor.store.insert(p + "/put/-", { kind: "person", name: "ann", cell: [2, 3] }), R);
  const { n } = await last();
  await editor((p) => window.editor.navigate(p), `${R}/put/${n}`);
  await page.waitForSelector('[data-easy="person"]');
  await page.click('[data-pick="any"]');
  await page.fill(".md-dialog .md-search", "anju");
  await page.click('.md-dialog .rc-tile[data-part="model:an1/gAnju1Skel"]');
  await expect({ model: "an1/gAnju1Skel", look: undefined }, "the person's look");
  await page.selectOption('.md-person [data-look="talk"]', "Bow");
  await page.selectOption('.md-person [data-look="face0"]', { index: 1 });
  const look = (await last()).v.model_look;
  if (look.talk !== "Bow" || !look.faces || !look.faces[0]) throw new Error("the person's looks: " + JSON.stringify(look));
  await clean("the person");
  const built = await editor(() => window.editor.kit.build(window.editor.store.project));
  if (!built || !built.ok) throw new Error("it doesn't build: " + JSON.stringify(built && built.error));
  await page.click('[data-pick="goron"]');
  await expect({ look: "goron", model: undefined, model_look: undefined }, "one of the eight looks again");

  // Advanced mode: every setting of a model
  await start(url);
  await editor((p) => {
    const put = window.editor.store.get(p + "/put") || [];
    window.editor.store.set(p + "/put", [...put, { kind: "thing", model: "cow/gCowSkel", cell: [4, 3], hit: "break" }]);
  }, R);
  const id = (await last()).n;
  await editor((p) => window.editor.select(p), `${R}/put/${id}`);
  await page.waitForSelector('[data-md-change]', { timeout: 5000 });
  const have = await page.$$eval(".pp-line[data-ptr]", (l) => l.map((e) => e.dataset.ptr.split("/").pop()));
  const lacks = ["model", "model_look", "scale", "stretch", "lean", "raise", "motion", "touch", "solid", "hit", "shadow",
                 "once", "need"].filter((k) => !have.includes(k));
  if (lacks.length) throw new Error("the inspector lacks " + lacks.join(", "));
  await page.fill('.pp-line[data-ptr$="/stretch"] input[aria-label="tall"]', "2");
  await page.keyboard.press("Tab");
  await expect({ stretch: [1, 2, 1] }, "stretched");
  await clean("the settings");
};
