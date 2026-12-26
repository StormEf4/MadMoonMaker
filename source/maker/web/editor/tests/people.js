// The puzzles' and people's part (src/people/; README.md, "Puzzles and people"). In the puzzles sample: each kind's
// inspector shows (its sentence, its fields, the format's form a click away); a chest's item, a switch's flag (a new
// free one), an enemy's kind and its count are changed through them; an event's condition (any one flag) and action
// (clear the flag) are changed, and a new event added. In the people sample: a person's look changed in their view,
// a stretch of their hours dragged and resized on the timeline (its times follow), a shop's price changed; in a talk's
// view a line's message written in place (its preview there), a third choice added with a line in its way, a flag
// branch added; in another a line moved up and one taken out. Each edited project checks with no error and builds
// (kit.build answers ok).
"use strict";

module.exports = async ({ page, base, editor, waitFor }) => {
  const checked = (what) => waitFor(() => {
    const c = window.editor.checks;
    return c.result && c.project === window.editor.store.project && !c.running && !c.waiting;
  }, "the check of " + what, 120000);
  const choose = async (file) => {
    await page.click("#new-menu");
    await page.click(`[data-item="${file}"]`);
    await waitFor((f) => window.editor.store.name === f, "opening " + file, 10000, file);
    await checked(file);
  };
  const nav = (fn, ptr) => editor(([b, f, p]) => import(b + "src/nav.js").then((m) => m[f](p)), [base, fn, ptr]);
  const go = (ptr) => nav("navigate", ptr);
  const inspect = async (ptr, kind) => {
    await nav("select", ptr);
    await page.waitForSelector(`.inspector .pp-insp[data-kind="${kind}"][data-ptr="${ptr}"]`, { timeout: 5000 });
  };
  const get = (ptr) => editor((p) => window.editor.store.get(p), ptr);
  const until = (test, what, arg = null) => waitFor(test, what, 5000, arg);
  const clean = async (what) => {
    await checked(what);
    const errors = await editor(() => window.editor.checks.result.diagnostics.filter((d) => d.level === "error"));
    if (errors.length) throw new Error(`${what} has errors: ${JSON.stringify(errors).slice(0, 600)}`);
    const built = await editor(() => window.editor.kit.build(window.editor.store.project)
      .then((r) => ({ ok: r.ok, error: r.error || null }), (e) => ({ ok: false, error: e.message })));
    if (!built.ok) throw new Error(`${what} doesn't build: ${built.error}`);
  };

  // ------------------------------------------------------------------------------------------------- puzzles
  await choose("puzzles.json");
  const shown = [];
  const kinds = { "0/0": "pot", "0/2": "crate", "0/4": "pickup", "0/5": "torch", "1/0": "enemy", "1/6": "chest",
                  "1/7": "event", "2/0": "switch", "3/1": "block", "3/3": "thing" };
  for (const [at, kind] of Object.entries(kinds)) {
    const [ri, k] = at.split("/");
    await go(`/scenes/0/rooms/${ri}`);
    await inspect(`/scenes/0/rooms/${ri}/put/${k}`, kind);
    const say = await page.$eval(".inspector .pp-insp .pp-say", (e) => e.textContent.trim());
    if (say.length < 12) throw new Error(`the ${kind}'s inspector says only "${say}"`);
    shown.push(kind);
  }
  // the format's whole form, a click away
  await page.click(".inspector .pp-more-go");
  await page.waitForSelector(".inspector .pp-form [data-ptr]", { timeout: 5000 });

  // a chest's item
  const chest = "/scenes/0/rooms/1/put/6";
  await go("/scenes/0/rooms/1");
  await inspect(chest, "chest");
  await page.selectOption(".inspector .pp-insp select.pp-item", "GI_RUPEE_RED");
  await until((p) => window.editor.store.get(p).item === "GI_RUPEE_RED", "the chest's new item", chest);

  // an enemy's kind (its variant goes with the old kind), and how many: another beside it
  const keese = "/scenes/0/rooms/1/put/1";
  await inspect(keese, "enemy");
  await page.click('.inspector .pp-card[data-enemy="deku_baba"]');
  await until((p) => window.editor.store.get(p).enemy === "deku_baba", "the enemy's new kind", keese);
  const before = (await get("/scenes/0/rooms/1/put")).length;
  const count = await page.$eval(".inspector .pp-count strong", (e) => +e.dataset.count);
  await page.click('.inspector .pp-count button:has-text("Add another")');
  await until((n) => window.editor.store.get("/scenes/0/rooms/1/put").length === n, "another enemy", before + 1);
  await page.waitForSelector(`.inspector .pp-count strong[data-count="${count + 1}"]`, { timeout: 5000 });

  // a switch's flag: a new one, the scene's first free
  const sw = "/scenes/0/rooms/2/put/5";
  await go("/scenes/0/rooms/2");
  await inspect(sw, "switch");
  const oldFlag = (await get(sw)).flag;
  await page.selectOption(".inspector .pp-insp .pp-flag select", "new:s");
  await until(([p, old]) => JSON.stringify(window.editor.store.get(p).flag) !== JSON.stringify(old),
              "the switch's new flag", [sw, oldFlag]);
  const newFlag = (await get(sw)).flag;
  const rooms = (await get("/scenes/0")).rooms;
  const same = rooms.flatMap((r) => r.put || []).filter((t) => t && (t.kind === "switch" || t.kind === "torch") &&
    JSON.stringify(t.flag) === JSON.stringify(newFlag));
  if (typeof newFlag !== "number" || same.length !== 1) {
    throw new Error(`the switch's new flag ${JSON.stringify(newFlag)} isn't a free one`);
  }

  // an event: any one of its flags, and it clears its flag
  const ev = "/scenes/0/rooms/2/put/2";
  await inspect(ev, "event");
  await page.click('.inspector [data-part="when"] .pp-seg button[data-value="true"]');
  await until((p) => window.editor.store.get(p).when.any === true, "the event's any", ev);
  await page.click('.inspector [data-part="then"] .pp-seg button[data-value="clear"]');
  await until((p) => { const t = window.editor.store.get(p).then; return t && t.clear !== undefined && t.set === undefined; },
              "the event's clear", ev);
  const sentence = await page.$eval(".inspector .pp-say", (e) => e.textContent);
  if (!/any one of/i.test(sentence) || !/clears/i.test(sentence)) {
    throw new Error("the event's sentence doesn't follow: " + sentence);
  }
  // a new event in the room, chosen at once
  const n2 = (await get("/scenes/0/rooms/2/put")).length;
  await page.click('.inspector button:has-text("Another event in this room")');
  await until((n) => window.editor.store.get("/scenes/0/rooms/2/put").length === n + 1, "a new event", n2);
  await page.waitForSelector(`.inspector .pp-insp[data-kind="event"][data-ptr="/scenes/0/rooms/2/put/${n2}"]`,
                             { timeout: 5000 });
  await clean("the puzzles sample, edited");

  // -------------------------------------------------------------------------------------------------- people
  await choose("people.json");
  // a person's look, in their own view
  const day = "/scenes/0/rooms/0/put/1";
  await go(day);
  await page.waitForSelector(`.view-body .pp-insp[data-kind="person"][data-ptr="${day}"]`, { timeout: 5000 });
  await page.click('.view-body .pp-look[data-look="goron"]');
  await until((p) => window.editor.store.get(p).look === "goron", "the person's new look", day);

  // a move of theirs: found, put on, kept (come down less) as their look changes, and taken away again
  await page.click('.view-body .pp-move [data-act="moves"]');
  await page.fill(".view-body [data-move-search]", "floor");
  await page.click('.view-body .mv-tile[data-move="sit_floor"]');
  await until((p) => (window.editor.store.get(p).act || {}).name === "sit_floor", "the person's move", day);
  const down = async () => (await get(day)).act.keys[0].move[1];
  const goron = await down();
  await clean("a person who sits");
  await page.click('.view-body .pp-look[data-look="zora"]');
  await until((p) => window.editor.store.get(p).look === "zora", "the sitting person's look", day);
  if (!(await down() < goron && goron < 0)) throw new Error("a Zora sits no lower than a Goron");
  await page.click('.view-body .pp-look[data-look="goron"]');
  await page.click('.view-body .pp-move [data-act="stand"]');
  await until((p) => window.editor.store.get(p).act === undefined, "the person only standing", day);

  // a stretch of their hours dragged two hours later, then its end an hour earlier
  const bar = '.view-body .pp-day[data-day="1"] .pp-bar[data-stretch="0"]';
  const track = await page.$eval('.view-body .pp-day[data-day="1"] .pp-track', (e) => {
    e.scrollIntoView({ block: "center" });
    const r = e.getBoundingClientRect();
    return { x: r.x, w: r.width };
  });
  const box = await page.$eval(bar, (e) => {
    const r = e.getBoundingClientRect();
    return { x: r.x, y: r.y, w: r.width, h: r.height };
  });
  const hour = track.w / 24;
  await page.mouse.move(box.x + box.w / 2, box.y + box.h / 2);
  await page.mouse.down();
  await page.mouse.move(box.x + box.w / 2 + hour, box.y + box.h / 2, { steps: 4 });
  await page.mouse.move(box.x + box.w / 2 + 2 * hour, box.y + box.h / 2, { steps: 4 });
  await page.mouse.up();
  await until((p) => { const h = window.editor.store.get(p).hours[0]; return h.from === "8:00" && h.to === "20:00"; },
              "the stretch dragged to 8:00 to 20:00", day);
  const grip = await page.$eval(bar + " .pp-grip.r", (e) => {
    const r = e.getBoundingClientRect();
    return { x: r.x + r.width / 2, y: r.y + r.height / 2 };
  });
  await page.mouse.move(grip.x, grip.y);
  await page.mouse.down();
  await page.mouse.move(grip.x - hour / 2, grip.y, { steps: 3 });
  await page.mouse.move(grip.x - hour, grip.y, { steps: 3 });
  await page.mouse.up();
  await until((p) => { const h = window.editor.store.get(p).hours[0]; return h.from === "8:00" && h.to === "19:00"; },
              "the stretch's end dragged to 19:00", day);

  // a shop's price
  const gor = "/scenes/0/rooms/0/put/4";
  await go(gor);
  await page.waitForSelector(`.view-body .pp-insp[data-ptr="${gor}"] .pp-stock`, { timeout: 5000 });
  await page.fill('.view-body .pp-stock tr[data-item="1"] input[aria-label="price"]', "7");
  await page.keyboard.press("Tab");
  await until((p) => window.editor.store.get(p).shop.items[1].price === 7, "the shop's new price", gor);

  // a talk: a line's message written in place, with its preview
  await go("/talks/mira");
  await page.waitForSelector('.view-body .pp-talk[data-ptr="/talks/mira"]', { timeout: 5000 });
  await page.click('.pp-talk [data-node="3"] [data-act="edit"]');
  await page.waitForSelector(".pp-talk .pp-msgedit textarea", { timeout: 5000 });
  await page.fill(".pp-talk .pp-msgedit textarea", "Suit yourself!\nCome back any time.");
  await until(() => {
    const m = window.editor.store.get("/text/mira_bye");
    return (typeof m === "string" ? m : m.text) === "Suit yourself!\nCome back any time.";
  }, "the line's new words");
  await page.waitForSelector(".pp-talk .pp-msgedit .mp-box .mp-i", { timeout: 5000 });
  await page.waitForSelector('.pp-talk [data-node="3"] .pp-bubble:has-text("Come back any time.")', { timeout: 5000 });

  // a question added after the line said while mira_gift is set; a third choice, and a line in its way
  const added = (await get("/talks/mira")).length;
  await page.locator('.pp-talk [data-node="0"] .pp-way[data-slot="then"] .pp-add .menu > button').last().click();
  await page.click('.pp-talk [data-item="add-ask"]');
  await until((n) => window.editor.store.get("/talks/mira").length === n + 1, "a question", added);
  const ask = `.pp-talk [data-node="${added}"]`;
  await page.click(`${ask} [data-act="third-choice"]`);
  await until((i) => {
    const n = window.editor.store.get("/talks/mira/" + i);
    const m = window.editor.store.get("/text/" + n.ask);
    return /\{three-choice\}/.test(typeof m === "string" ? m : m.text) && n.choices.length === 3;
  }, "a third choice", added);
  await page.click(`${ask} .pp-way[data-slot="choice2"] .pp-add .menu > button`);
  await page.click('.pp-talk [data-item="add-say"]');
  await until((i) => {
    const t = window.editor.store.get("/talks/mira");
    const c = t[i].choices[2];
    const to = typeof c === "string" ? t.find((n) => n.name === c) : t[c];
    return to && typeof to.say === "string" && window.editor.store.get("/text/" + to.say) !== undefined;
  }, "a line in the third choice's way", added);

  // a branch on a flag, in the question's first way
  const ifs = (await get("/talks/mira")).filter((n) => n.if !== undefined).length;
  await page.click(`${ask} .pp-way[data-slot="choice0"] .pp-add .menu > button`);
  await page.click('.pp-talk [data-item="add-if"]');
  await until((n) => window.editor.store.get("/talks/mira").filter((x) => x.if !== undefined).length === n + 1,
              "a flag branch", ifs);
  await page.waitForSelector(`${ask} .pp-node[data-kind="if"] .pp-way[data-slot="else"]`, { timeout: 5000 });
  // and mira's own question has no room for a third (its box would hold five lines)
  if (await page.$('.pp-talk [data-node="1"] [data-act="third-choice"]')) {
    throw new Error("a third choice is offered where the box has no room");
  }
  // pip's talk: a line moved up past the one above it, and a line taken out
  await go("/talks/pip");
  await page.waitForSelector('.view-body .pp-talk[data-ptr="/talks/pip"]', { timeout: 5000 });
  await page.click('.pp-talk [data-node="3"] [data-act="up"]');
  await until(() => {
    const t = window.editor.store.get("/talks/pip");
    return t[1].next === "give" && t[3].next === "set" && t[2].next === undefined;
  }, "the item given before the flag set");
  await page.click('.pp-talk [data-node="2"] [data-act="delete"]');
  await until(() => {
    const t = window.editor.store.get("/talks/pip");
    return t.length === 4 && t.every((n) => n.set === undefined) && t.find((n) => n.give !== undefined).next === undefined;
  }, "the flag's line taken out");
  await clean("the people sample, edited");
  return `inspectors shown for ${shown.join(", ")}; chest, enemy, switch and event edited; a person's look, hours ` +
    "and price, a talk's line, choice and flag branch edited, a line moved and one taken out; both projects check " +
    "clean and build";
};
