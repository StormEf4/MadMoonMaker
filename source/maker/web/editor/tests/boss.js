// The boss, items and text part's test of the boss (README.md, "The boss, items and text"): in the boss sample, the
// boss's inspector shown beside its room; a card added to a phase, a card's weight changed and the deck's shares
// following, a phase added, its look changed; a card's numbers changed and its timeline following; a card, a message,
// a flag (in the boss sample) and a talk (in the people sample) renamed, every use following in one step of the undo;
// each edited project checking clean and building.
"use strict";

module.exports = async ({ page, editor, waitFor }) => {
  const checked = (what) => waitFor(() => {
    const c = window.editor.checks;
    return c.result && c.project === window.editor.store.project && !c.running && !c.waiting;
  }, "the check of " + what, 120000);
  const clean = async (what) => {
    await checked(what);
    const errors = await editor(() => window.editor.checks.result.diagnostics.filter((d) => d.level === "error"));
    if (errors.length) throw new Error(`${what}: the check finds ${JSON.stringify(errors).slice(0, 500)}`);
  };
  const builds = async (what) => {
    const r = await editor(() => window.editor.kit.build(window.editor.store.project).then(
      (a) => ({ ok: a.ok, error: a.error || null, size: a.patch ? a.patch.length : 0 }),
      (e) => ({ ok: false, error: String(e.message || e) })));
    if (!r.ok || !r.size) throw new Error(`${what}: kit.build answers ${JSON.stringify(r)}`);
  };
  const open = async (file) => {
    await page.click("#new-menu");
    await page.click(`[data-item="${file}"]`);
    await waitFor((name) => window.editor.store.name === name, "opening " + file, 10000, file);
    await checked(file);
  };
  const p = () => editor(() => window.editor.store.project);
  const steps = () => editor(() => window.editor.store.version);
  const BOSS = "/scenes/0/rooms/1/put/0";
  const boss = async () => (await p()).scenes[0].rooms[1].put[0];
  const f = "boss.json";

  await open(f);
  // The boss's inspector, beside its room
  await editor((ptr) => {
    window.editor.navigate("/scenes/0/rooms/1");
    window.editor.select(ptr);
  }, BOSS);
  await waitFor(() => document.querySelector(".inspector .bk.boss"), "the boss's inspector", 10000);
  const insp = ".inspector .bk.boss";
  if (!await page.$(`${insp} .hs-seg.ph-1`)) throw new Error("the inspector doesn't show the boss's two phases");

  // Its look (the maker's page of Majora's Mask's bodies)
  await page.click(`${insp} [data-game="mm"]`);
  await page.click(`${insp} [data-pick="eeno"]`);
  if ((await boss()).look !== "eeno") throw new Error("the look wasn't changed to eeno");

  // A card added to its first phase (dealt in turn), from the project's cards
  await page.click(`${insp} #add-card-0`);
  await page.click(`${insp} [data-item="card:quake"]`);
  let b = await boss();
  if (JSON.stringify(b.phases[0].cards) !== JSON.stringify(["rush", "hug", "spit", "quake"])) {
    throw new Error("the card wasn't added to the first phase: " + JSON.stringify(b.phases[0].cards));
  }
  // A card's weight changed in the second (shuffled) phase, and the shares following: spit 1 in 5 to 2 in 6
  const share = (name) => editor((n) => {
    const el = document.querySelector(`.inspector [data-phase="1"] .card-face[data-card="${n}"] .dc-words`);
    return el ? el.textContent.trim() : null;
  }, name);
  if (await share("spit") !== "1 in 5: 20%") throw new Error("spit's share before: " + await share("spit"));
  await page.click(`${insp} [data-phase="1"] .card-face[data-card="spit"] .st-up`);
  b = await boss();
  if (JSON.stringify(b.phases[1].cards[2]) !== JSON.stringify({ card: "spit", weight: 2 })) {
    throw new Error("spit's weight wasn't 2 in the second phase: " + JSON.stringify(b.phases[1].cards));
  }
  await waitFor(() => {
    const t = (n) => document.querySelector(`.inspector [data-phase="1"] .card-face[data-card="${n}"] .dc-words`);
    return t("spit").textContent.trim() === "2 in 6: 33%" && t("quake").textContent.trim() === "1 in 6: 17%" &&
      t("rush").textContent.trim() === "2 in 6: 33%";
  }, "the shares following the weight", 5000);
  // A phase added: from half the last one's share, shuffled, with a card
  await page.click(`${insp} #add-phase`);
  b = await boss();
  if (b.phases.length !== 3 || b.phases[2].from !== 0.25 || !b.phases[2].cards.length) {
    throw new Error("the phase wasn't added: " + JSON.stringify(b.phases[2]));
  }
  if (!await page.$(`${insp} .hs-seg.ph-2`)) throw new Error("the health strip doesn't show the third phase");
  await clean(f + " with its boss edited");
  await builds(f + " with its boss edited");

  // Given the middle: the boss's own view
  await page.click(`${insp} .boss-head .btn`);
  await waitFor((ptr) => location.hash === "#" + ptr && document.querySelector(".view-body[data-view=boss] .bk.boss"),
                "the boss's view", 5000, BOSS);

  // A card's numbers, and its timeline following: rush's run, 700 units at 13 a frame (53 frames), then at 20 (35)
  await editor(() => window.editor.navigate("/cards/rush"));
  await waitFor(() => document.querySelector(".card-view .tl-blow .tl-time"), "the card's view", 10000);
  const blow = () => editor(() => document.querySelector(".card-view .tl-blow .tl-time").textContent.trim());
  if (await blow() !== "2.7 seconds") throw new Error("rush's attack before: " + await blow());
  await page.fill('[data-ptr="/cards/rush/speed"] input.num', "20");
  await page.fill('[data-ptr="/cards/rush/damage"] input.num', "24");
  if ((await p()).cards.rush.speed !== 20 || (await p()).cards.rush.damage !== 24) {
    throw new Error("rush's numbers weren't changed: " + JSON.stringify((await p()).cards.rush));
  }
  await waitFor(() => document.querySelector(".card-view .tl-blow .tl-time").textContent.trim() === "1.8 seconds",
                "the timeline following its speed", 5000);
  const dealt = await editor(() => [...document.querySelectorAll(".card-view .cv-used .use-where")].length);
  if (dealt !== 1) throw new Error(`rush is dealt by one boss, not ${dealt}`);
  await clean(f + " with a card's numbers changed");

  // Renames: each use following, one step of the undo
  const rename = async (route, to) => {
    await editor((r) => window.editor.navigate(r), route);
    await page.waitForSelector(".rename input");
    const before = await steps();
    await page.fill(".rename input", to);
    await page.press(".rename input", "Enter");
    return before;
  };
  const oneStep = async (what, before, undone) => {
    const after = await steps();
    if (after !== before + 1) throw new Error(`${what}: ${after - before} steps, not one`);
    await editor(() => window.editor.store.undo());
    if (!await undone(await p())) throw new Error(`${what}: one undo didn't put every use back`);
    await editor(() => window.editor.store.redo());
  };
  let before = await rename("/cards/rush", "dash");
  let q = await p();
  b = q.scenes[0].rooms[1].put[0];
  if (!q.cards.dash || q.cards.rush || b.phases[0].cards[0] !== "dash" || b.phases[1].cards[1].card !== "dash") {
    throw new Error("the card's uses didn't follow its rename: " + JSON.stringify(b.phases));
  }
  await oneStep("the card's rename", before, (x) => x.cards.rush && x.scenes[0].rooms[1].put[0].phases[0].cards[0] ===
    "rush" && x.scenes[0].rooms[1].put[0].phases[1].cards[1].card === "rush");
  before = await rename("/text/boss_title", "gekko_title");
  q = await p();
  if (q.scenes[0].rooms[1].put[0].title !== "gekko_title" || !q.text.gekko_title || q.text.boss_title) {
    throw new Error("the message's use didn't follow its rename");
  }
  await oneStep("the message's rename", before, (x) => x.scenes[0].rooms[1].put[0].title === "boss_title" &&
    x.text.boss_title);
  // A flag renamed in the flags view: the boss's reward and the thing it shows
  await editor(() => window.editor.navigate("/flags"));
  await page.waitForSelector('[data-flag="boss_beaten"] .flag-name');
  if (!await page.$('[data-flag="boss_beaten"] .flag-del[disabled]')) {
    throw new Error("a flag in use can be deleted");
  }
  const uses = await editor(() => document.querySelectorAll('[data-flag="boss_beaten"] .use-link').length);
  if (uses !== 2) throw new Error(`boss_beaten shows ${uses} uses, not 2 (the boss sets it, a thing reads it)`);
  before = await steps();
  await page.fill('[data-flag="boss_beaten"] .flag-name', "gekko_beaten");
  await page.press('[data-flag="boss_beaten"] .flag-name', "Enter");
  q = await p();
  const shown = q.scenes[0].rooms[1].put.find((t) => t.kind === "thing");
  if (q.flags[0] !== "gekko_beaten" || q.scenes[0].rooms[1].put[0].reward.flag !== "gekko_beaten" ||
      shown.need !== "gekko_beaten") {
    throw new Error("the flag's uses didn't follow its rename");
  }
  await oneStep("the flag's rename", before, (x) => x.flags[0] === "boss_beaten" &&
    x.scenes[0].rooms[1].put[0].reward.flag === "boss_beaten" &&
    x.scenes[0].rooms[1].put.find((t) => t.kind === "thing").need === "boss_beaten");
  // A flag chosen in the tree: its row in the flags' view, marked
  await page.click('[data-tree="/flags/1"] .t-go');
  await waitFor(() => window.editor.marked === "/flags/1", "the flag's row marked from the tree", 5000);
  // An unused flag deleted
  await page.click("#add-flag");
  const n = (await p()).flags.length;
  await page.click(`[data-flag="flag1"] .flag-del`);
  if ((await p()).flags.length !== n - 1) throw new Error("an unused flag wasn't deleted");
  await clean(f + " renamed");
  await builds(f + " renamed");

  // A talk renamed (the people sample): every person and sign that says it following
  await open("people.json");
  q = await p();
  const said = new Map();
  JSON.stringify(q, (k, v) => {
    if (k === "talk" && typeof v === "string") said.set(v, (said.get(v) || 0) + 1);
    return v;
  });
  const [talk, count] = [...said.entries()].sort((x, y) => y[1] - x[1])[0] || [];
  if (!talk) throw new Error("the people sample has no talk a person names");
  before = await rename("/talks/" + talk, talk + "_renamed");
  q = await p();
  const now = new Map();
  JSON.stringify(q, (k, v) => {
    if (k === "talk" && typeof v === "string") now.set(v, (now.get(v) || 0) + 1);
    return v;
  });
  if (now.get(talk + "_renamed") !== count || now.has(talk) || !q.talks[talk + "_renamed"]) {
    throw new Error(`the talk's ${count} uses didn't follow its rename`);
  }
  await oneStep("the talk's rename", before, (x) => !!x.talks[talk] && JSON.stringify(x).includes(`"talk":"${talk}"`));
  await clean("people.json renamed");
  await builds("people.json renamed");
};
