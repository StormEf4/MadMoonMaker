// Simple mode's characters (README.md, "Simple mode: characters"), by the mouse in simple mode: in the people sample, a
// person's name shown as its heading and typed in place, their look changed, a line of their conversation written in
// place, a question with two answers added and an answer typed, a gift added and its item picked by its picture; in the
// boss sample, its own numbers a lit Custom, the boss made Hard (its health and its pause from makerkit's ranges),
// an attack card added and taken away, a second phase by "Gets angrier at half health", an attack made stronger on its
// slider; in the items sample, an item's use changed by its picture and the item laid in a room; a message written with
// a colour from the toolbar and its box changed; the words list; the palette's People, Boss and Items parts put by
// their place(ctx). Each edited project checks clean and builds.
"use strict";

module.exports = async ({ page, simpleUrl, editor, waitFor }) => {
  const checked = (what) => waitFor(() => {
    const c = window.editor.checks;
    return c.result && c.project === window.editor.store.project && !c.running && !c.waiting;
  }, "the check of " + what, 120000);
  const clean = async (what) => {
    await checked(what);
    const errors = await editor(() => window.editor.checks.result.diagnostics.filter((d) => d.level === "error"));
    if (errors.length) throw new Error(`${what}: the check finds ${JSON.stringify(errors).slice(0, 500)}`);
    const r = await editor(() => window.editor.kit.build(window.editor.store.project).then(
      (a) => ({ ok: a.ok, error: a.error || null, size: a.patch ? a.patch.length : 0 }),
      (e) => ({ ok: false, error: String(e.message || e) })));
    if (!r.ok || !r.size) throw new Error(`${what}: kit.build answers ${JSON.stringify(r)}`);
  };
  const p = () => editor(() => window.editor.store.project);
  const at = (ptr) => editor((q) => window.editor.store.get(q), ptr);
  const go = async (ptr, sel) => {
    await editor((q) => window.editor.navigate(q), ptr);
    await page.waitForSelector(sel);
  };
  const load = async (file) => {
    await editor(async (f) => {
      const r = await fetch(new URL("../samples/" + f, document.baseURI));
      window.editor.store.load(await r.json(), { name: f });
    }, file);
    await waitFor((f) => window.editor.store.name === f, "opening " + file, 10000, file);
    await checked(file);
  };
  const must = (ok, what) => {
    if (!ok) throw new Error(what);
  };
  // Words typed in place in the writer that's open (all of its words replaced)
  const typeIn = async (sel, words) => {
    await page.click(sel);
    await page.keyboard.press("Control+A");
    await page.keyboard.type(words);
  };

  await page.goto(simpleUrl);
  await waitFor(() => window.editor && window.editor.ready && window.editor.status.state === "ready",
                "the editor in simple mode", 180000);
  must(await editor(() => new URLSearchParams(location.search).get("mode") === "simple"), "not in simple mode");

  // ------------------------------------------------------------------------------------------------ people
  await load("people.json");
  const day = "/scenes/0/rooms/0/put/1";
  await go(day, '.ch-person[data-easy="person"]');
  // Their name is the heading, shown as a name; a click on it types it in place, as written
  const heading = () => page.$eval(".ch-person .ch-name-shown [data-rename]", (e) => e.firstChild.textContent.trim());
  must(await heading() === "Day", "the person's heading is " + JSON.stringify(await heading()));
  await page.click(".ch-person [data-rename]");
  await page.waitForSelector(".ch-person input.ch-name");
  const written = (await at(day)).name;
  must(written === "day" && await page.$eval(".ch-person input.ch-name", (e, w) => e.value === w &&
       document.activeElement === e, written), "a click on the person's name didn't type it in place, as written");
  await page.keyboard.press("Escape");
  await page.waitForSelector(".ch-person .ch-name-shown [data-rename]");
  await page.click('[data-sec="look"] [data-pick="scholar"]');
  must((await at(day)).look === "scholar", "the person's look didn't change by its picture");

  // Their conversation, a line written in place
  await page.click('[data-act="open-talk"]');
  await page.waitForSelector('.ch-talk[data-easy="talk"]');
  const say0 = (await at(day)).talk[0].say;
  await page.click('.ch-step[data-node="0"] [data-act="write"]');
  await page.waitForSelector(".ch-talk .bw-edit");
  await typeIn(".ch-talk .bw-edit", "Good morning, Link!");
  await page.keyboard.press("Escape");
  const said = (await p()).text[say0];
  must((typeof said === "string" ? said : said.text) === "Good morning, Link!",
       `the line written in place is ${JSON.stringify(said)}`);

  // A question with two answers, after it
  await page.locator(".ch-script > .ch-thread > li.ch-join .ch-join-b").last().click();
  await page.click('.ch-pop [data-step="ask"]');
  let talk = (await at(day)).talk;
  const ask = talk.find((n) => n && n.ask);
  must(ask && Array.isArray(ask.choices) && ask.choices.length === 2, "the question hasn't two answers: " +
       JSON.stringify(talk));
  await page.click('input[data-answer="0"]');
  await page.keyboard.press("Control+A");
  await page.keyboard.type("Sure!");
  await page.keyboard.press("Tab");
  const asked = (await p()).text[ask.ask];
  must(/\{two-choice\}/.test(typeof asked === "string" ? asked : asked.text) &&
       /Sure!/.test(typeof asked === "string" ? asked : asked.text), "the answer typed isn't in the question's box: " +
       JSON.stringify(asked));

  // A gift before the question, its item picked by its picture
  await page.click('.ch-join-b[data-add^="a1:"]');
  await page.click('.ch-pop [data-step="give"]');
  await page.click('.ch-step[data-kind="give"] [data-act="gift"]');
  await page.click('.ch-pop [data-item="tea"]');
  talk = (await at(day)).talk;
  must(talk.some((n) => n && n.give === "tea"), "the gift isn't the tea: " + JSON.stringify(talk));
  must(!(await page.textContent(".ch-talk")).match(/bram_day|\{|mira_gift/), "the conversation shows names or marks");
  await clean("the people sample, edited");

  // The words: a colour from the toolbar, painted on a word picked by the mouse
  await go("/text/mira_bye", '.ch-words[data-easy="words"] .bw-edit');
  await typeIn(".ch-words .bw-edit", "Find the red key");
  const box = await editor(() => {
    const el = document.querySelector(".ch-words .bw-edit");
    const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    for (let n = walk.nextNode(); n; n = walk.nextNode()) {
      const k = n.data.indexOf("red");
      if (k === -1) continue;
      const r = document.createRange();
      r.setStart(n, k);
      r.setEnd(n, k + 3);
      const b = r.getBoundingClientRect();
      return { x: b.x + b.width / 2, y: b.y + b.height / 2 };
    }
    return null;
  });
  must(box, "the words typed aren't in the box");
  await page.mouse.dblclick(box.x, box.y);
  await page.click('[data-colour="red"]');
  const bye = (await p()).text.mira_bye;
  must((typeof bye === "string" ? bye : bye.text) === "Find the {red}red{/} key", "the colour: " + JSON.stringify(bye));
  must(!(await page.textContent(".ch-words .bw-edit")).includes("{"), "the writer shows a mark");
  await page.click('[data-sec="box"] [data-pick="tatl"]');
  must((await at("/text/mira_bye")).box === "tatl", "its box isn't Tatl's");
  await go("/text", '.ch-wordlist[data-easy="words-list"]');
  const shown = await page.$$eval(".ch-wordlist .ch-say-b", (l) => l.length);
  must(shown === Object.keys((await p()).text).length, `the words list shows ${shown} bits of words`);

  // The palette's parts, by their place(ctx)
  const placed = await editor(async () => {
    const pal = await import(new URL("src/rooms/palette.js", document.baseURI).href);
    const st = window.editor.store;
    const ctx = () => ({ ptr: "/scenes/0/rooms/0", si: 0, ri: 0, room: st.get("/scenes/0/rooms/0"), project: st.project,
                         at: [120, 260], cell: null, y: 0 });
    const out = {};
    const person = pal.palettePart("person:goron");
    out.person = person.place(ctx());
    const boss = pal.palettePart("boss");
    out.fitsBefore = boss.fits(ctx());
    out.boss = boss.place(ctx());
    out.fitsAfter = boss.fits(ctx());
    out.item = pal.palettePart("item:0").place(ctx());
    out.parts = pal.paletteParts().map((x) => x.id);
    return out;
  });
  const q = await p();
  const person = await at(placed.person);
  must(person && person.kind === "person" && person.look === "goron" && person.talk && q.text[person.talk[0].say],
       "the People part put " + JSON.stringify(person));
  must(placed.fitsBefore === null && /boss already/.test(placed.fitsAfter || ""), "the Boss part's fits: " +
       JSON.stringify(placed));
  must((await at(placed.boss)).kind === "boss", "the Boss part put no boss");
  const laid = await at(placed.item);
  must(laid.kind === "item" && laid.item === "charm" && q.flags.includes(laid.once), "the item part put " +
       JSON.stringify(laid));
  for (const id of ["person:man", "person:zora", "boss", "item:0", "item:1", "item:new"]) {
    must(placed.parts.includes(id), "the palette has no " + id);
  }
  await go(placed.person, '.ch-person[data-easy="person"]');
  await clean("the people sample, its parts put");
  const made = await editor(async () => {
    const pal = await import(new URL("src/rooms/palette.js", document.baseURI).href);
    const st = window.editor.store;
    return pal.palettePart("item:new").place({ ptr: "/scenes/0/rooms/0", si: 0, ri: 0, room: st.get("/scenes/0/rooms/0"),
                                               project: st.project, at: [-120, 260], cell: null, y: 0 });
  });
  await page.waitForSelector('.ch-item[data-easy="item"]');
  must((await at(made)).kind === "item", "New item put nothing");
  await clean("the people sample, a new item made");

  // ------------------------------------------------------------------------------------------------ the boss
  await load("boss.json");
  const bossPtr = "/scenes/0/rooms/1/put/0";
  await go(bossPtr, '.ch-boss[data-easy="boss"]');
  const t = await editor(() => window.editor.kit.call("parts.boss.tables"));
  must(Array.isArray(t.health) && Array.isArray(t.pause), "makerkit's boss tables have no health or pause ranges");
  // The sample's boss has numbers of its own (its blows no level's): Custom is lit, its words the level they're nearest;
  // a level picked takes its place
  const own = (await at(bossPtr)).health;
  must(![t.health[0], Math.round(t.health[0] / 2), t.health[0] * 2].includes(own), "the sample's boss is at a level");
  must(await page.$('[data-sec="level"] [data-pick="custom"][aria-checked="true"]'), "Custom isn't lit");
  must(/nearest to Normal/.test(await page.$eval('[data-sec="level"]', (e) => e.textContent)),
       "Custom doesn't say the level it's nearest");
  await page.click('[data-sec="level"] [data-pick="hard"]');
  await page.waitForFunction(() => !document.querySelector('[data-sec="level"] [data-pick="custom"]') &&
                             document.querySelector('[data-sec="level"] [data-pick="hard"][aria-checked="true"]'));
  let b = await at(bossPtr);
  const hard = { health: Math.min(t.health[2], t.health[0] * 2), pause: Math.max(t.pause[1], Math.round(t.pause[0] / 2)) };
  must(b.health === hard.health && b.phases[0].pause === hard.pause, `Hard is health ${b.health}, pause ` +
       `${b.phases[0].pause}; makerkit's ranges make it ${JSON.stringify(hard)}`);
  must(b.health >= t.health[1] && b.health <= t.health[2] && b.phases.every((ph) => ph.pause >= t.pause[1] &&
       ph.pause <= t.pause[2]), "Hard is out of makerkit's ranges");
  const cardsBefore = await page.$$eval(".ch-attacks .ch-card", (l) => l.length);
  await page.click('[data-act="add-attack"]');
  await page.click('.ch-pop [data-pick="slam"]');
  await page.waitForFunction((n) => document.querySelectorAll(".ch-attacks .ch-card").length === n + 1, cardsBefore);
  let cards = (await p()).cards;
  const slam = Object.keys(cards).find((k) => cards[k].kind === "slam");
  b = await at(bossPtr);
  must(slam && b.phases.some((ph) => ph.cards.includes(slam)), "the new attack isn't dealt");
  await page.click(`.ch-card[data-card="${slam}"] [data-act="take-away"]`);
  await page.waitForFunction((n) => document.querySelectorAll(".ch-attacks .ch-card").length === n, cardsBefore);
  cards = (await p()).cards;
  b = await at(bossPtr);
  must(!cards[slam] && !b.phases.some((ph) => ph.cards.includes(slam)), "the attack taken away is still there");
  await page.click('[data-toggle="angrier"]');
  must((await at(bossPtr)).phases.length === 1, "it's still angrier at half health");
  await page.click('[data-toggle="angrier"]');
  b = await at(bossPtr);
  must(b.phases.length === 2 && b.phases[1].from === 0.5 &&
       JSON.stringify(b.phases[1].cards) === JSON.stringify(b.phases[0].cards.map((c) => (typeof c === "string" ? c :
         c.card))), "Gets angrier at half health made " + JSON.stringify(b.phases));
  // An attack, stronger on its slider
  const first = await page.getAttribute(".ch-attacks .ch-card", "data-card");
  await page.click(".ch-attacks .ch-card .ch-card-pic");
  await page.waitForSelector('.ch-attack[data-easy="attack"]');
  const before = await at("/cards/" + first);
  const top = t.limits[before.kind].damage[2];
  // (clicked at its right end once the view has settled: Playwright's click waits for the slider to stand still, and
  // the store is read once it's written, not at once)
  const bar = page.locator('[data-slider="damage"] input');
  const r = await bar.boundingBox();
  await bar.click({ position: { x: r.width - 2, y: r.height / 2 } });
  await waitFor(([q, n]) => (window.editor.store.get(q) || {}).damage === n, "the slider's damage written", 5000,
                ["/cards/" + first, top]).catch(() => {});
  const after = await at("/cards/" + first);
  must(after.damage === top, `the slider made it ${after.damage} (it was ${before.damage})`);
  must(!/frames|units/.test(await page.textContent(".ch-attack")), "the attack's view shows frames or units");
  await clean("the boss sample, edited");

  // ------------------------------------------------------------------------------------------------ items
  await load("items.json");
  await editor(() => window.editor.navigate("/scenes/0/rooms/0"));  // (the room the maker was last in)
  await go("/items/0", '.ch-item[data-easy="item"]');
  await page.click('[data-sec="use"] [data-pick="rupees"]');
  const it = await at("/items/0");
  must(it.use === "rupees" && it.amount > 0, "the item's use by its picture: " + JSON.stringify(it));
  const puts = (await at("/scenes/0/rooms/0/put")).length;
  await page.click('[data-act="lay-it"]');
  const room = await at("/scenes/0/rooms/0/put");
  must(room.length === puts + 1 && room[puts].item === (it.id || it.name) && room[puts].once,
       "Lay it in the room put " + JSON.stringify(room[puts]));
  must(/lies in/i.test(await page.textContent('[data-sec="gets"]')), "where Link gets it doesn't say so");
  await clean("the items sample, edited");
  // (left on a sample no other test waits for by its name, and autosaved: restored after the page's reload, an edited
  // items.json would answer the items test's wait for its own items.json before the menu's had opened it)
  const t0 = await editor(() => Date.now());
  await load("core.json");
  await waitFor((t) => window.editor.files.autosaved > t, "the autosave of core.json", 10000, t0);
};
