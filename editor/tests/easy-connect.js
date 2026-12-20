// Simple mode's connections, bubbles and map (a tests/<part>.js, which test-editor.js runs; README.md, "Simple mode:
// connections, bubbles and the map"), driven by the mouse as a first-time maker would. On the puzzles sample: a chest's
// bubble (the treasures a maker wants most first, the rest behind More items) and what it holds changed; a rule said
// once in a bubble, in words with no raw room name; the room beaten connected to a chest after its connection is cut; a
// switch's connection to bars cut on the plan and made again with Connect (the same switch flag on both, the bars
// facing the switch's room, no number seen); a small key deleted and the hint on its door fixed with Fix it. On the
// rooms sample's map: a room added, its door deleted, a door drawn between the two rooms and locked with a key, the
// keys put right with Fix it, the start flag dragged to another room; the room names written as names, off the door
// marks. On the items sample: the vault's chest of the berry, its bubble showing the project's items first by their
// icons (the berry's marked and named) and holding another once its picture's clicked. Each edited project checks clean
// and builds.
"use strict";

module.exports = async ({ page, simpleUrl, editor, waitFor }) => {
  const fail = (m) => { throw new Error(m); };
  const until = (test, what, arg = null, ms = 8000) => waitFor(test, what, ms, arg);
  const get = (ptr) => editor((p) => window.editor.store.get(p), ptr);
  const checked = (what) => waitFor(() => {
    const c = window.editor.checks;
    return c.result && c.project === window.editor.store.project && !c.running && !c.waiting;
  }, "the check of " + what, 120000);
  const clean = async (what) => {
    await checked(what);
    const errors = await editor(() => window.editor.checks.result.diagnostics.filter((d) => d.level === "error"));
    if (errors.length) fail(`${what}: the check finds errors: ${JSON.stringify(errors).slice(0, 600)}`);
    const built = await editor(() => window.editor.kit.build(window.editor.store.project)
      .then((r) => ({ ok: r.ok, error: r.error || null }), (e) => ({ ok: false, error: e.message })));
    if (!built.ok) fail(`${what} doesn't build: ${built.error}`);
  };
  const load = async (file) => {
    await editor(async (f) => {
      const text = await (await fetch(new URL("../samples/" + f, document.baseURI))).text();
      window.editor.store.load(JSON.parse(text), { name: f, text });
    }, file);
    await until((f) => window.editor.store.name === f, "opening " + file, file);
  };
  const room = async (ri) => {
    const ptr = `/scenes/0/rooms/${ri}`;
    await editor((p) => window.editor.navigate(p), ptr);
    await until((p) => window.editor.roomView && window.editor.roomView.ptr === p && window.editor.roomView.plan &&
      window.editor.roomView.plan.w > 0, "the room's plan", ptr);
  };
  const clickAt = async (x, z) => {
    const [cx, cy] = await editor(([a, b]) => window.editor.roomView.clientOf(a, b), [x, z]);
    await page.mouse.click(cx, cy);
  };
  // A part's bubble opened by a click on it: clicked again (its spot read again) while it isn't up, as a room just shown
  // may still be fitting itself to the view when the first click lands
  const openBubble = async (sel, pos) => {
    for (let i = 0; ; i++) {
      await clickAt(pos[0], pos[2]);
      try {
        await page.waitForSelector(sel, { timeout: 2500 });
        return;
      } catch (e) {
        if (i === 3) throw e;
      }
    }
  };
  const putOf = (ri, test) => editor(([r, t]) => window.editor.store.project.scenes[0].rooms[r].put
    .findIndex(new Function("t", "return " + t)), [ri, test]);
  const noNumber = async (sel) => {
    // (but an item's own name, as the game says it: "Blue Rupee (5)")
    const text = await editor((s) => [...document.querySelectorAll(s)].map((e) => {
      const c = e.cloneNode(true);
      c.querySelectorAll(".wb-holds, select").forEach((x) => x.remove());
      document.body.appendChild(c);
      const t = c.innerText;
      c.remove();
      return t;
    }).join(" "), sel);
    if (/\d/.test(text)) fail(`${sel} shows a number: ${text.replace(/\s+/g, " ").slice(0, 300)}`);
  };
  const drag = async ([x0, y0], [x1, y1]) => {
    await page.mouse.move(x0, y0);
    await page.mouse.down();
    for (let i = 1; i <= 10; i++) await page.mouse.move(x0 + (x1 - x0) * i / 10, y0 + (y1 - y0) * i / 10);
    await page.mouse.up();
  };

  await page.goto(simpleUrl);
  await waitFor(() => window.editor && window.editor.ready && window.editor.status.state === "ready",
                "the editor's start in simple mode", 180000);
  await waitFor(() => window.editor.rom.state === "ok", "the ROM kept", 120000);

  // ------------------------------------------------------------------------------------------------- puzzles
  await load("puzzles.json");

  // A chest's bubble, and what it holds changed by a picture
  await room(1);
  const chest = `/scenes/0/rooms/1/put/${await putOf(1, "t.kind === 'chest'")}`;
  const chestPos = await get(chest + "/pos");
  await openBubble(`.wb[data-bubble="chest"][data-ptr="${chest}"]`, chestPos);
  await noNumber(".wb");
  // (the treasures a maker wants most first, the rest behind More items)
  const few = await editor(() => [...document.querySelectorAll(".wb .wb-item")].map((b) => b.dataset.item));
  for (const gi of ["GI_RUPEE_GREEN", "GI_KEY_SMALL", "GI_KEY_BOSS", "GI_MAP", "GI_COMPASS", "GI_RECOVERY_HEART"]) {
    if (!few.includes(gi)) fail(`a chest's bubble doesn't offer ${gi} first: ${few.join(", ")}`);
  }
  if (few.length > 12 || few.includes("GI_HOOKSHOT")) fail(`a chest's bubble shows ${few.length} treasures at first`);
  await page.click(".wb [data-more-items]");
  await page.waitForSelector('.wb [data-item="GI_HOOKSHOT"]', { timeout: 5000 });
  await page.click('.wb [data-item="GI_HOOKSHOT"]');
  await until((p) => window.editor.store.get(p) === "GI_HOOKSHOT", "the chest holding the hookshot", chest + "/item");
  await page.click(".wb [data-more-items]");
  await until(() => !document.querySelector('.wb [data-item="GI_HOOKSHOT"]'), "the rest put away again");
  await page.click('.wb [data-item="GI_RUPEE_RED"]');
  await until((p) => window.editor.store.get(p) === "GI_RUPEE_RED", "the chest holding a red rupee", chest + "/item");

  // The room beaten, cut from the chest and connected again from the room's All beaten badge
  await page.click(`.wb [data-linked="room:1"] [data-cut-link]`);
  await until((p) => window.editor.store.get(p) === undefined, "the chest there from the start", chest + "/appear");
  await page.click(".wb .wb-close");
  await until(() => !document.querySelector('.wb[data-bubble="chest"]'), "the chest's bubble closed");
  await page.click('[data-cleared="1"]');
  await page.waitForSelector('.wb[data-bubble="room"] [data-act="connect"]', { timeout: 5000 });
  await page.click('.wb[data-bubble="room"] [data-act="connect"]');
  await page.click(`[data-target="${chest}"]`);
  await until((p) => window.editor.store.get(p) === "cleared", "the chest appearing when the room's beaten",
              chest + "/appear");
  if (!/connect/.test(await editor(() => window.editor.store.undoLabel || ""))) fail("the connection isn't one undo step");

  // A rule's connections said once in a bubble: the chest both floor switches make appear has one line for it, and
  // the rooms by their names as names
  await room(2);
  const ruled = `/scenes/0/rooms/2/put/${await putOf(2, "t.kind === 'chest'")}`;
  // (clicked again if the plan was still settling into the room as it was clicked: its bubble opens)
  for (let n = 0; ; n++) {
    const at = await get(ruled + "/pos");
    await clickAt(at[0], at[2]);
    const opened = await page.waitForSelector(`.wb[data-ptr="${ruled}"]`, { timeout: 2500 }).catch(() => null);
    if (opened) break;
    if (n === 2) fail("the chest's bubble doesn't open");
    await page.waitForTimeout(300);
  }
  await page.waitForSelector(`.wb[data-ptr="${ruled}"] .wb-link`, { timeout: 5000 });
  const lines = await editor(() => [...document.querySelectorAll(".wb .wb-link > span:not(.art)")]
    .map((e) => e.textContent.trim()));
  if (lines.length !== 1 || !/^When both floor switches are pressed, the chest appears/.test(lines[0])) {
    fail(`the chest's rule isn't said once: ${JSON.stringify(lines)}`);
  }
  await page.click(".wb .wb-close");
  const sentences = await editor(async () => {
    const M = await import(new URL("src/wires/model.js", document.baseURI));
    const m = M.readScene(window.editor.store.project, 0);
    return m.links.map((l) => M.linkWords(m, l, l.from.ri ?? 0));
  });
  for (const w of sentences) {
    if (/\bthe (hall|arena|switches|vault|keyhall|events|final)\b/.test(w)) fail(`a room's raw name in "${w}"`);
  }
  if (!sentences.includes("When the floor switch is pressed, the bars to Vault open.")) {
    fail("no sentence for the switch and the bars to Vault: " + sentences.join(" | "));
  }

  // A switch's connection to bars: cut on its line, made again with Connect, the same switch flag on both
  const sw = `/scenes/0/rooms/2/put/${await putOf(2, "t.kind === 'switch' && t.flag === 5")}`;
  const bars = "/scenes/0/doors/2";
  await page.click(`.wr-knob[data-link="${sw}>${bars}"]`);
  await page.waitForSelector(".wr-pop [data-cut]", { timeout: 5000 });
  await noNumber(".wr-pop");
  await page.click(".wr-pop [data-cut]");
  await until((p) => window.editor.store.get(p) === undefined, "the bars' lock cut", bars + "/lock");
  const swPos = await get(sw + "/pos");
  await openBubble(`.wb[data-bubble="switch"][data-ptr="${sw}"]`, swPos);
  await page.click('.wb [data-act="connect"]');
  await page.waitForSelector(`[data-target="${bars}"]`, { timeout: 5000 });
  await page.click(`[data-target="${bars}"]`);
  await until((p) => { const l = window.editor.store.get(p); return l && typeof l === "object" && "switch" in l; },
              "the bars locked by the switch", bars + "/lock");
  const lock = await get(bars + "/lock"), flag = await get(sw + "/flag"), door = await get(bars);
  if (lock.switch !== flag) fail(`the bars wait on switch flag ${lock.switch}, the switch sets ${flag}`);
  if (door.kind !== "shutter" || door.rooms[1] !== "switches") fail(`the bars don't face the switch's room: ${JSON.stringify(door)}`);
  await noNumber(".wb");

  // A small key deleted from its bubble; the hint on the door it opened, fixed with Fix it
  await room(3);
  const key = `/scenes/0/rooms/3/put/${await putOf(3, "t.kind === 'pickup' && t.item === 'small_key'")}`;
  const keyPos = await get(key + "/pos");
  await clickAt(keyPos[0], keyPos[2]);
  await page.waitForSelector(`.wb[data-ptr="${key}"] [data-act="delete"]`, { timeout: 5000 });
  await page.click(`.wb[data-ptr="${key}"] [data-act="delete"]`);
  await until(() => !window.editor.store.project.scenes[0].rooms[3].put.some((t) => t.item === "small_key"),
              "the small key deleted");
  let hinted = null;
  for (const ri of [3, 4, 5]) {
    await room(ri);
    try {
      await waitFor(() => document.querySelector('.wh-mark[data-hint^="/scenes/0/doors/"]') !== null, "", 3000);
      hinted = ri;
      break;
    } catch (e) {
      // (not on this room's walls)
    }
  }
  if (hinted === null) fail("no hint on the door the deleted key opened");
  const chestsBefore = await editor((r) => window.editor.store.project.scenes[0].rooms[r].put
    .filter((t) => t.kind === "chest").length, hinted);
  await page.click('.wh-mark[data-hint^="/scenes/0/doors/"] .wh-dot');
  await page.waitForSelector(".wh-card [data-fix]", { timeout: 5000 });
  await noNumber(".wh-card");
  await page.click(".wh-card [data-fix]");
  await until(([r, n]) => window.editor.store.project.scenes[0].rooms[r].put.filter((t) => t.kind === "chest" &&
    t.item === "GI_KEY_SMALL").length > 0 && window.editor.store.project.scenes[0].rooms[r].put
    .filter((t) => t.kind === "chest").length === n + 1, "a chest with a key put in", [hinted, chestsBefore]);
  await until(() => !document.querySelector('.wh-mark[data-hint^="/scenes/0/doors/"]'), "the hint gone");
  await clean("puzzles.json, connected and cut");

  // ------------------------------------------------------------------------------------------- the rooms' map
  await load("rooms.json");
  await editor(() => window.editor.navigate("/scenes/0"));
  await page.waitForSelector(".em .em-room", { timeout: 15000 });
  const rooms = () => editor(() => window.editor.store.project.scenes[0].rooms.map((r) => r.name));
  // (each room's name on the map as a name, never under a door's mark)
  const labels = await editor(() => {
    const marks = [...document.querySelectorAll(".em-door .em-door-ring")].map((c) => c.getBoundingClientRect());
    return [...document.querySelectorAll(".em-label")].map((t) => {
      const r = t.getBoundingClientRect();
      return { text: t.textContent.trim(), hit: marks.some((k) => r.left < k.right - 2 && k.left + 2 < r.right &&
        r.top < k.bottom - 2 && k.top + 2 < r.bottom) };
    });
  });
  for (const l of labels) {
    if (!/^[A-Z]/.test(l.text)) fail(`a room's name on the map isn't a name: "${l.text}"`);
    if (l.hit) fail(`"${l.text}" on the map is under a door's mark`);
  }
  const lair = (await rooms()).indexOf("lair");
  await page.click(`.em-room[data-room="${lair}"]`);
  await page.waitForSelector('.em-card[data-chosen="room"]', { timeout: 5000 });
  const doors0 = (await get("/scenes/0/doors")).length;
  await page.click("[data-add-room]");
  await until((n) => window.editor.store.project.scenes[0].doors.length === n + 1, "a room added with its door", doors0);
  const added = (await rooms()).length - 1;
  await page.click(`.em-door[data-door="${doors0}"]`);
  await page.click('.em-card[data-chosen="door"] [data-act="delete"]');
  await until((n) => window.editor.store.project.scenes[0].doors.length === n, "the new room's door deleted", doors0);
  await checked("rooms.json, a door deleted");
  await page.waitForSelector('[data-map-hints] [data-hint="room-touch"]', { timeout: 10000 });

  // A door drawn from one room's wall to the other
  const ends = await editor(([a, b]) => {
    const box = (i) => {
      const el = document.querySelector(`.em-room[data-room="${i}"]`);
      const bb = el.getBBox(), m = el.getScreenCTM();
      return { bb, pt: (x, y) => [m.a * x + m.c * y + m.e, m.b * x + m.d * y + m.f] };
    };
    const A = box(a), B = box(b);
    const centre = (o) => [o.bb.x + o.bb.width / 2, o.bb.y + o.bb.height / 2];
    const [bx, by] = centre(B);
    const from = A.pt(Math.max(A.bb.x, Math.min(A.bb.x + A.bb.width, bx)), Math.max(A.bb.y, Math.min(A.bb.y + A.bb.height, by)));
    const hit = document.elementFromPoint(from[0], from[1]);
    const edge = hit && hit.getAttribute("data-edge");
    const other = edge === String(a) ? B : A;
    return { from, to: other.pt(...centre(other)), edge };
  }, [lair, added]);
  if (ends.edge === null) fail("the shared wall isn't there to drag a door from");
  await drag(ends.from, ends.to);
  await until((n) => window.editor.store.project.scenes[0].doors.length === n + 1, "a door drawn", doors0);
  const drawn = await get(`/scenes/0/doors/${doors0}`);
  const names = await rooms();
  if (!drawn.rooms.includes("lair") || !drawn.rooms.includes(names[added])) fail(`the door drawn: ${JSON.stringify(drawn)}`);

  // Locked with a key, the keys put right with Fix it
  await page.waitForSelector('.em-card[data-chosen="door"] [data-pick="key"]', { timeout: 5000 });
  await page.click('.em-card[data-chosen="door"] [data-pick="key"]');
  await until((p) => { const l = window.editor.store.get(p); return l && typeof l === "object" && "key" in l; },
              "the door locked with a key", `/scenes/0/doors/${doors0}/lock`);
  await until(() => /no key/.test(document.querySelector("[data-keys-words]").textContent), "the keys short a key");
  await page.click('[data-fix="key"]');
  await until(() => /all good/.test(document.querySelector("[data-keys-words]").textContent), "the keys all good");

  // The start flag dragged to the gallery
  const gallery = (await rooms()).indexOf("gallery");
  const startFlag = await page.locator(".em-flag").boundingBox();
  const target = await page.locator(`.em-room[data-room="${gallery}"]`).boundingBox();
  await drag([startFlag.x + startFlag.width / 2, startFlag.y + startFlag.height / 2], [target.x + target.width / 2, target.y + target.height / 2]);
  await until(() => window.editor.store.project.scenes[0].spawns[0].room === "gallery", "the start in the gallery");
  await clean("rooms.json, on the map");

  // ------------------------------------------------------------------------------------------------- items
  // The vault's chest of the project's berry: its bubble shows the project's items first, each its icon, the berry's
  // marked and named (no More opened for it); the gem put in it by its picture
  await load("items.json");
  const vault = "/scenes/1/rooms/0";
  await editor((p) => window.editor.navigate(p), vault);
  await until((p) => window.editor.roomView && window.editor.roomView.ptr === p && window.editor.roomView.plan &&
    window.editor.roomView.plan.w > 0, "the vault's plan", vault);
  const own = `${vault}/put/${await editor(() => window.editor.store.project.scenes[1].rooms[0].put
    .findIndex((t) => t.kind === "chest"))}`;
  const ownPos = await get(own + "/pos");
  await openBubble(`.wb[data-bubble="chest"][data-ptr="${own}"] [data-own-items] [data-item]`, ownPos);
  await noNumber(".wb");
  const tiles = await editor(() => [...document.querySelectorAll(".wb [data-own-items] [data-item]")].map((b) => ({
    item: b.dataset.item, on: b.getAttribute("aria-checked") === "true", img: !!b.querySelector("img"),
    pic: !!b.querySelector("img, .art") })));
  const refs = await editor(() => window.editor.store.project.items.map((x) => x.id || x.name));
  if (tiles.map((x) => x.item).join() !== refs.join() || !tiles.every((x) => x.pic)) {
    fail(`the chest's bubble doesn't offer every item of the project by its picture: ${JSON.stringify(tiles)}`);
  }
  if (tiles.filter((x) => x.on).map((x) => x.item).join() !== "berry" || !tiles.find((x) => x.item === "berry").img) {
    fail(`the chest's bubble doesn't mark the berry it holds by its painted icon: ${JSON.stringify(tiles)}`);
  }
  const holds = await editor(() => document.querySelector(".wb .wb-holds b").textContent.trim());
  if (holds !== "Heart Berry") fail(`the chest's bubble says it holds "${holds}", not the Heart Berry`);
  if (await page.$(".wb select.wb-select")) fail("the chest's bubble opened More for one of the project's items");
  await page.click('.wb [data-own-items] [data-item="gem"]');
  await until((p) => window.editor.store.get(p) === "gem", "the chest holding the gem", own + "/item");
  await until(() => document.querySelector(".wb .wb-holds b").textContent.trim() === "Lucky Gem",
              "the bubble naming the gem");
  await clean("items.json, the gem in the vault's chest");

  // (left on a sample no other test waits for by its name, and autosaved: restored after the page's reload, an edited
  // rooms.json would answer the map test's wait for its own rooms.json before its menu had opened it)
  const t0 = await editor(() => Date.now());
  await editor(() => fetch("../samples/core.json").then((r) => r.text())
    .then((t) => window.editor.store.load(JSON.parse(t), { name: "core.json", text: t })));
  await waitFor((t) => window.editor.files.autosaved > t, "the autosave of core.json", 10000, t0);
};
