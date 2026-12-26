// The cutscenes part's test (src/cutscenes/; README.md, "Cutscenes"). In the cutscenes sample: the list shows its three
// cutscenes, and the first's editor its tracks and clips, the preview's marks and its box of words where the film
// has them; the film's model puts Ada where her walk ends; a clip dragged (moved, then made longer by its edge, each one
// step of the undo), one added by a double click and taken out with Delete; a recipe adding its clips (and its words to
// the text); a shot changed in the clip panel; a walk's end chosen with a click in the preview; Play stopping where a
// box waits; an animation picked from the library (Link's by group and by a search, a person's their look's); a pose
// clip made a ready animation on the rig, gone round more times, a bend between keys keyed there and one that takes them
// up, mirrored; an epic animation put in for Link from the picker, its flashes and sounds with it as it's dragged and
// gone as it's deleted; the puppet studio: a film begun, a hand and the hips dragged, pictures snapped, held, moved and
// deleted, a move acted out over a few, one filled in, the film played, the timeline's clip its pictures; the sample's
// film opened from its clip; a new cutscene made from the list, started from a recipe, its spot chosen (an event made in its room to
// play it), renamed (the event following) and deleted (the event going too, Undo bringing both back). Each edited
// project checks clean and builds. Then simple mode's top bar opens the list.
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
  const at = (ptr) => editor((q) => window.editor.store.get(q), ptr);
  const go = async (ptr, sel) => {
    await editor((q) => window.editor.navigate(q), ptr);
    await page.waitForSelector(sel, { timeout: 10000 });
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
  const undo = () => editor(() => window.editor.store.undo());
  const model = (fn, arg) => editor(([f, a]) => import(new URL("src/cutscenes/model.js", document.baseURI).href)
    .then((m) => new Function("m", "p", "a", f)(m, window.editor.store.project, a)), [fn, arg]);
  const box = async (sel) => {
    const el = await page.waitForSelector(sel);
    await el.scrollIntoViewIfNeeded();
    const b = await el.boundingBox();
    must(b, `${sel} isn't on the page`);
    return b;
  };

  // ------------------------------------------------------------------------------------------------ the sample
  await load("cutscenes.json");
  await go("/cutscenes", ".ct-list-view");
  must((await page.$$("[data-cutscene]")).length === 3, "the list doesn't show the sample's three cutscenes");
  await page.click('[data-cutscene="0"] .ct-card-open');
  await page.waitForSelector('.ct-edit[data-ptr="/cutscenes/0"]');
  const cs = await at("/cutscenes/0");
  must((await page.$$(".ct-track")).length === cs.tracks.length, "the timeline's tracks aren't the cutscene's");
  const clips = cs.tracks.reduce((n, t) => n + t.clips.length, 0);
  must((await page.$$(".ct-clip")).length === clips, `the timeline shows ${(await page.$$(".ct-clip")).length} clips of ${clips}`);
  for (const who of ["link", "ada"]) await page.waitForSelector(`.ct-mark[data-mark="${who}"]`, { state: "attached" });

  // The film's model: Ada where her walk ends once it's over, and the first box up from its clip on
  const ada = await model("return m.filmAt(p, p.cutscenes[0], 2.0).cast.ada.pos");
  must(Math.hypot(ada[0] - 80, ada[2] - 260) < 1, `the model puts Ada at ${ada} after her walk, not (80, 260)`);
  const words = await model("return m.filmAt(p, p.cutscenes[0], 3.0).words");
  must(words && words.text === "ada_line1" && words.wait, "the model has no waiting box at 3 s: " + JSON.stringify(words));
  // ...Link waving from the library, and Ada's pose (the rig) at its key a second into its clip
  const cast = await model("const c = m.filmAt(p, p.cutscenes[0], 3.2).cast; return [m.filmAt(p, p.cutscenes[0], 1.0)" +
                           ".cast.link.act, c.ada.pose && c.ada.pose.head, c.ada.look]");
  must(cast[0] === "wave" && JSON.stringify(cast[1]) === "[20,15,0]" && cast[2] === "woman",
       "the model hasn't Link waving at 1 s and Ada's head posed at 3.2 s: " + JSON.stringify(cast));
  const ruler = await box("[data-ruler]");
  const zoom = Number(await page.$eval(".ct-tl", (e) => e.dataset.zoom));
  await page.mouse.click(ruler.x + 3 * zoom, ruler.y + 10);
  await page.waitForSelector('.ct-words[data-words="ada_line1"]');

  // A clip dragged a second on, one step of the undo; then longer by its right edge; Undo takes both back
  const walk = cs.tracks.findIndex((t) => t.kind === "actor" && t.who === "ada");
  const wptr = `/cutscenes/0/tracks/${walk}/clips/0`;
  const before = await at(wptr);
  let b = await box(`[data-clip="${walk}/0"]`);
  await page.mouse.move(b.x + b.width / 2, b.y + b.height / 2);
  await page.mouse.down();
  await page.mouse.move(b.x + b.width / 2 + zoom * 0.5, b.y + b.height / 2, { steps: 4 });
  await page.mouse.move(b.x + b.width / 2 + zoom * 1.0, b.y + b.height / 2, { steps: 4 });
  await page.mouse.up();
  let moved = await at(wptr);
  must(Math.abs(moved.at - (before.at + 1)) < 0.11 && moved.seconds === before.seconds,
       `the dragged clip is at ${moved.at} for ${moved.seconds} s, not ${before.at + 1} for ${before.seconds}`);
  b = await box(`[data-clip="${walk}/0"] .ct-edge.r`);
  await page.mouse.move(b.x + 3, b.y + b.height / 2);
  await page.mouse.down();
  await page.mouse.move(b.x + 3 + zoom * 0.5, b.y + b.height / 2, { steps: 5 });
  await page.mouse.up();
  const longer = await at(wptr);
  must(longer.at === moved.at && Math.abs(longer.seconds - (before.seconds + 0.5)) < 0.11,
       `the clip made longer is at ${longer.at} for ${longer.seconds} s`);
  await undo();
  await undo();
  moved = await at(wptr);
  must(moved.at === before.at && moved.seconds === before.seconds, "two undos don't bring the clip back");

  // A double click in the screen's lane adds a clip there; Delete takes it out
  const screen = cs.tracks.findIndex((t) => t.kind === "screen");
  const lane = await box(`.ct-track[data-track="${screen}"] .ct-lane`);
  await page.mouse.dblclick(lane.x + 6.5 * zoom, lane.y + lane.height / 2);
  let list = await at(`/cutscenes/0/tracks/${screen}/clips`);
  must(list.length === cs.tracks[screen].clips.length + 1, "a double click in a lane adds no clip");
  must(Math.abs(list[list.length - 1].at - 6.5) < 0.2, `the clip added is at ${list[list.length - 1].at}, not 6.5`);
  await page.focus(".ct-tl");
  await page.keyboard.press("Delete");
  list = await at(`/cutscenes/0/tracks/${screen}/clips`);
  must(list.length === cs.tracks[screen].clips.length, "Delete doesn't take the chosen clip out");

  // A shot changed in the clip panel: the first camera clip circles round a spot
  await page.click('[data-clip="0/0"]');
  await page.waitForSelector('[data-clip-panel="camera"]');
  await page.click('[data-clip-panel="camera"] [data-pick="orbit"]');
  const shot = await at("/cutscenes/0/tracks/0/clips/0");
  must(shot.shot === "orbit" && Array.isArray(shot.look), "the shot didn't become a circle round a spot: " + JSON.stringify(shot));
  await clean("the cutscenes sample with a shot changed");

  // A walk's end chosen with a click in the preview
  await page.click(`[data-clip="${walk}/0"]`);
  await page.waitForSelector('[data-clip-panel="actor"]');
  await page.click('[data-choose="to"]');
  await page.waitForSelector(".ct-stage.picking");
  const stage = await box(".ct-stage");
  await waitFor(() => !document.querySelector(".ct-stage-state"), "the preview drawn", 60000);
  await page.mouse.click(stage.x + stage.width / 2, stage.y + stage.height * 0.8);
  const to = (await at(wptr)).to;
  must(Array.isArray(to) && to.join() !== before.to.join(), `the walk's end didn't take the spot clicked (${to})`);
  await page.click('[data-sec="clip"] .ch-sec-head button');

  // Play stops where the box waits (its clip's end)
  await page.click('[data-act="to-start"]');
  await page.click('[data-act="play"]');
  const wait = await model("return m.waitsOf(p.cutscenes[0])[0]");
  await waitFor((w) => {
    const t = document.querySelector(".ct-time");
    return t && Math.abs(Number(t.dataset.time) - w) < 0.06 && !document.querySelector('[data-act="play"][aria-pressed="true"]');
  }, "Play stopping where the box waits", 20000, wait);

  // A recipe: someone speaks (a face clip, a turn, words written into the text)
  const texts = Object.keys(await at("/text")).length;
  await page.click('[data-recipe="speaks"]');
  const after = await at("/cutscenes/0");
  must(after.tracks.reduce((n, t) => n + t.clips.length, 0) === clips + 3, "the recipe didn't add its three clips");
  must(Object.keys(await at("/text")).length === texts + 1, "the recipe's words aren't in the text");
  await clean("the cutscenes sample with a recipe");

  // The animation library: Link's act clip lists his by group and by a search, and a pick is its animation and its
  // length; Ada's lists her look's
  const linkTrack = cs.tracks.findIndex((t) => t.kind === "actor" && t.who === "link");
  const adaAct = cs.tracks.findIndex((t) => t.kind === "actor" && t.who === "ada" && t.clips.some((c) => c.do === "act"));
  const actIndex = (ti) => cs.tracks[ti].clips.findIndex((c) => c.do === "act");
  await page.click(`[data-clip="${linkTrack}/${actIndex(linkTrack)}"]`);
  await page.waitForSelector('[data-anims="link"]');
  const groups = await page.$$('[data-anims="link"] [data-group]');
  must(groups.length > 10, `Link's animations show ${groups.length} groups`);
  await page.click('[data-anims="link"] [data-group="sit_lie"]');
  const sits = await page.$$eval('[data-anims="link"] .ct-anim', (es) => es.map((e) => e.dataset.anim));
  must(sits.length > 5 && sits.includes("sit"), "the sitting group hasn't sit: " + sits.slice(0, 8));
  await page.fill('[data-anims="link"] .ct-anim-search', "nod");
  await page.click('[data-anims="link"] .ct-anim[data-anim="nod"]');
  const actPtr = `/cutscenes/0/tracks/${linkTrack}/clips/${actIndex(linkTrack)}`;
  const nod = await at(actPtr);
  const nodLength = await model("const n = m.animOf('link', 'nod'); return n && n.frames / 20");
  must(nod.act === "nod" && Math.abs(nod.seconds - nodLength) < 0.06, "the pick isn't Link nodding for its length: " +
       JSON.stringify(nod) + ` (${nodLength} s)`);
  await page.click(`[data-clip="${adaAct}/${actIndex(adaAct)}"]`);
  await page.waitForSelector('[data-anims="woman"]');
  must((await page.$$('[data-anims="woman"] .ct-anim')).length === 4, "Ada's look's four animations aren't listed");

  // The rig: Ada's pose clip made a ready animation (its keys diamonds on the timeline), gone round more times, a bend between keys a key of its
  // own there (auto-key), mirrored; it checks clean and builds
  const posing = cs.tracks.findIndex((t) => t.kind === "actor" && t.who === "ada" && t.clips.some((c) => c.do === "pose"));
  const posePtr = `/cutscenes/0/tracks/${posing}/clips/0`;
  await page.click(`[data-clip="${posing}/0"]`);
  await page.waitForSelector('.ct-rig[data-rig="woman"] .ct-rig-canvas canvas');
  await page.click('[data-sec="moves"] summary');
  const moves = (fn, arg) => editor(([f, a]) => import(new URL("src/cutscenes/moves.js", document.baseURI).href)
    .then((m) => new Function("m", "a", f)(m, a)), [fn, arg]);
  const slide = (sel, v) => page.$eval(sel + " input", (e, n) => {
    e.value = n;
    e.dispatchEvent(new Event("input", { bubbles: true }));
    e.dispatchEvent(new Event("change", { bubbles: true }));
  }, String(v));
  await page.click('[data-sec="moves"] [data-move-group="idle"]');
  await page.click('[data-sec="moves"] [data-move="breathe"]');
  must((await at(posePtr)).name === "breathe", "the ready animation isn't the clip's");
  await page.waitForSelector('[data-slider="times"]');
  await slide('[data-slider="times"]', 3);
  const breath = await at(posePtr);
  must(await moves("return m.timesOf(m.moveOf('breathe'), a.keys)", breath) === 3 &&
       breath.seconds === breath.keys[breath.keys.length - 1].at, "the breathing doesn't go round three times: " +
       JSON.stringify(breath.keys.map((k) => k.at)));
  await page.click('[data-sec="moves"] [data-move-group="gesture"]');
  await page.click('[data-sec="moves"] [data-move="wave"]');
  const waved = await at(posePtr);
  const waveKeys = await moves("return m.keysOf(m.moveOf('wave'), 1).length");
  must(waved.name === "wave" && waved.keys.length === waveKeys, "the ready animation isn't the clip's: " +
       JSON.stringify(waved));
  must((await page.$$(`[data-clip="${posing}/0"] .ct-clip-key`)).length === waveKeys, "the keys aren't on the timeline");
  await page.mouse.click(ruler.x + (waved.at + 0.52) * zoom, ruler.y + 10);
  await page.waitForSelector('[data-act="key-add"]');
  await page.$eval('[data-bend="right_shoulder/0"] input', (e) => {
    e.value = "40";
    e.dispatchEvent(new Event("change", { bubbles: true }));
  });
  const keyed = await at(posePtr);
  const added = keyed.keys.find((k) => !waved.keys.some((w) => w.at === k.at));
  must(keyed.keys.length === waveKeys + 1 && added && added.bends.right_shoulder[0] === 40 && !keyed.name,
       "a bend between keys didn't make a key there: " + JSON.stringify(keyed.keys.map((k) => k.at)));
  await slide('[data-slider="up"]', 30);
  const up = (await at(posePtr)).keys.find((k) => k.at === added.at);
  must(up && up.move && up.move[1] === 30, "the key doesn't take her up: " + JSON.stringify(up));
  await page.click('[data-act="mirror"]');
  const mirror = (await at(posePtr)).keys.find((k) => k.at === added.at);
  must(mirror && mirror.bends.left_shoulder && mirror.bends.left_shoulder[0] === 40,
       "Mirror didn't swap the pose's sides: " + JSON.stringify(mirror));
  await clean("the cutscenes sample with an animation picked and a pose keyed");

  // ------------------------------------------------------------------------------------------------ an epic one
  // From the picker, for Link: on a track of his with room for it, its flashes, shakes and sounds with it; they go where
  // it's dragged, and are gone when it's deleted
  await page.click('[data-sec="clip"] .ch-sec-head button');
  await page.click('[data-act="to-start"]');
  const all = async () => (await at("/cutscenes/0")).tracks.flatMap((t, i) => t.clips.map((c) => ({ t: i, kind: t.kind,
    who: t.who, ...c })));
  const calm = await all();
  must((await page.$$('[data-sec="animations"] [data-move-group]')).length === 10, "the picker hasn't its ten groups");
  await page.click('[data-sec="animations"] [data-move-group="epic"]');
  await page.click('[data-sec="animations"] [data-move="rising_fist"]');
  const effects = await moves("return m.effectsOf(m.moveOf('rising_fist'), a, 1).map((e) => e.clip.at)", 0);
  const epic = await all();
  const fist = epic.find((c) => c.name === "rising_fist");
  must(fist && fist.who === "link" && fist.exact && fist.keys.some((k) => k.spin === 720) && epic.length === calm.length + 1 +
       effects.length, `the epic animation came with ${epic.length - calm.length - 1} effects of ${effects.length}`);
  must(!calm.some((c) => c.t === fist.t && c.at < fist.at + fist.seconds && c.at + (c.seconds || 1) > fist.at),
       "it was put over a clip of his");
  const ci = (await at(`/cutscenes/0/tracks/${fist.t}/clips`)).findIndex((c) => c.name === "rising_fist");
  b = await box(`[data-clip="${fist.t}/${ci}"]`);
  await page.mouse.move(b.x + 20, b.y + b.height / 2);
  await page.mouse.down();
  await page.mouse.move(b.x + 20 + zoom * 0.5, b.y + b.height / 2, { steps: 4 });
  await page.mouse.move(b.x + 20 + zoom, b.y + b.height / 2, { steps: 4 });
  await page.mouse.up();
  const later = await all();
  const by = later.find((c) => c.name === "rising_fist").at - fist.at;
  const boom = (list) => list.filter((c) => c.sound === "NA_SE_EV_EXPLOSION").map((c) => c.at);
  must(by > 0.5 && Math.abs(boom(later)[0] - boom(epic)[0] - by) < 0.02,
       `dragged ${by} s on, its explosion went from ${boom(epic)} to ${boom(later)}`);
  await clean("the cutscenes sample with an epic animation");
  await page.focus(".ct-tl");
  await page.keyboard.press("Delete");
  must((await all()).length === calm.length, "deleted, it left something behind");

  // ------------------------------------------------------------------------------------------------ the puppet studio
  await page.click('[data-mode-tab="puppets"]');
  await page.click('[data-act="begin"]');
  await page.waitForSelector('[data-studio="open"][data-count="1"]');
  await waitFor(() => !document.querySelector(".ct-stage-state"), "the set", 60000);
  const track = (await at("/cutscenes/0")).tracks.findIndex((t) => t.kind === "puppet");
  const film = `/cutscenes/0/tracks/${track}/clips/0`;
  const doll = async (n, who = "link") => (await at(`${film}/pictures/${n}/dolls/${who}`));
  const pictures = async () => (await at(`${film}/pictures`)).length;
  must(await doll(0) && await doll(0, "ada"), "Link and Ada aren't both on the set");
  const pullDot = async (id, dx, dy) => {
    const d = await box(`[data-handle="${id}"]`);
    const x = d.x + d.width / 2, y = d.y + d.height / 2;
    await page.mouse.move(x, y);
    await page.mouse.down();
    await page.mouse.move(x + dx / 2, y + dy / 2, { steps: 3 });
    await page.mouse.move(x + dx, y + dy, { steps: 3 });
    await page.mouse.up();
  };
  await pullDot("right_hand", -40, -120);
  const raised = await doll(0);
  must(raised.bends && raised.bends.right_shoulder && !raised.bends.left_shoulder && !raised.lift,
       "the hand dragged didn't take only its arm: " + JSON.stringify(raised));
  await page.click('[data-act="snap"]');
  must(await pictures() === 2 && JSON.stringify(await doll(1)) === JSON.stringify(raised),
       "Snap didn't keep the picture and put its copy after it");
  await pullDot("hips", 0, 40);
  const crouched = await doll(1);
  must(crouched.lift < -3 && crouched.bends.left_knee[0] > 10 && crouched.bends.right_knee[0] > 10 && !(await doll(0)).lift,
       "the body pulled down didn't bend the knees, in that picture only: " + JSON.stringify(crouched));
  await undo();
  await pullDot("hips", 0, -25);
  must(!(await doll(1)).lift, "its feet don't hold it down: " + JSON.stringify(await doll(1)));
  await pullDot("hips", 0, -110);
  must((await doll(1)).lift > 12, "pulled hard, it doesn't leave the ground: " + JSON.stringify(await doll(1)));
  await undo();
  await pullDot("hips", 0, 40);
  must((await doll(1)).lift < -3, "the body isn't pulled down again");
  await undo();
  must(!(await doll(1)).lift, "one Undo didn't take the pull back");
  await editor(() => window.editor.store.redo());
  await page.keyboard.press("s");
  must(await pictures() === 3, "the S key takes no picture");
  await page.click('[data-act="hold-more"]');
  must((await at(`${film}/pictures/2`)).hold === 2, "the picture isn't held twice as long");
  await page.click('[data-act="earlier"]');
  must((await at(`${film}/pictures/1`)).hold === 2, "the picture didn't move earlier");
  await page.keyboard.press("Delete");
  must(await pictures() === 2, "Delete takes no picture out");
  // A move acted out, its pictures after this one; a gap filled in; a walk to a spot clicked
  const n0 = await pictures();
  await page.click('[data-sec="acts"] [data-move-group="jump"]');
  await page.click('[data-sec="acts"] [data-move="back_flip"]');
  const flips = await pictures();
  must(flips > n0 + 5, `a back flip acted out is ${flips - n0} pictures`);
  const high = Math.max(...await Promise.all([...Array(flips)].map(async (_, i) => (await doll(i)).lift || 0)));
  must(high > 25, `the flip's highest is ${high}`);
  await page.click('[data-picture="0"]');
  await page.click('[data-act="fill"]');
  must(await pictures() === flips + 3, "three pictures weren't filled in");
  await page.click('[data-doll="ada"]');
  await page.click('[data-act="walk-to"]');
  const set = await box(".pp-stage");
  await page.mouse.click(set.x + set.width * 0.3, set.y + set.height * 0.85);
  await page.waitForFunction(() => !document.querySelector(".pp-stage.picking"));
  const walked = await pictures();
  must(walked > flips + 3, "Ada's walk to a spot added no pictures");
  const n1 = Number(await page.$eval(".pp-studio", (e) => e.dataset.n));
  const [from1, to1] = [(await doll(0, "ada")).pos, (await doll(n1, "ada")).pos];
  must(Math.hypot(from1[0] - to1[0], from1[2] - to1[2]) > 10, `Ada walked from ${from1} to ${to1}`);
  // Played: other pictures come up, and the project's as it was
  await page.click('[data-picture="0"]');
  await page.click('[data-act="hold-more"]');
  await page.click('[data-act="hold-less"]');
  await page.keyboard.press("Space");  // (not the button just clicked, again)
  await waitFor(() => Number(document.querySelector(".pp-frame.on").dataset.picture) >= 3, "the film playing", 10000);
  await page.click('[data-act="play-film"]');
  must(await pictures() === walked, "playing changed the film");
  await clean("a stop motion film made in the puppet studio");
  await page.click('[data-act="done"]');
  await page.waitForSelector(`[data-clip="${track}/0"]`);
  must((await page.$$(`[data-clip="${track}/0"] .ct-clip-cut`)).length === walked - 1, "the clip doesn't show its pictures");
  // The sample's own film, opened from its clip
  await go("/cutscenes/2", '.ct-edit[data-ptr="/cutscenes/2"]');
  await page.dblclick('[data-clip="1/0"]');
  await page.waitForSelector('[data-studio="open"][data-count="10"]');
  must((await page.$$(".pp-frame")).length === 10, "the strip hasn't the film's ten pictures");
  await go("/cutscenes/0", '.ct-edit[data-ptr="/cutscenes/0"]');

  // ------------------------------------------------------------------------------------------------ a new one
  await page.click(".ct-back");
  await page.waitForSelector(".ct-list-view");
  await page.selectOption('[data-field="room"] select', "0/1");
  await page.click('[data-sec="make"] [data-pick="event"]');
  await page.click('[data-act="make"]');
  await page.waitForSelector('.ct-edit[data-ptr="/cutscenes/3"]');
  const made = await at("/cutscenes/3");
  must(made.room === "hall" && made.plays === "event", "the new cutscene isn't the hall's, played by an event");
  await page.click('[data-recipe="reveal"]');
  await page.click('[data-act="choose-spot"]');
  await page.waitForSelector(".ct-stage.picking");
  await waitFor(() => !document.querySelector(".ct-stage-state"), "the new cutscene's preview drawn", 60000);
  const s2 = await box(".ct-stage");
  await page.mouse.click(s2.x + s2.width / 2, s2.y + s2.height * 0.75);
  const events = await model("return m.eventsOf(p, p.cutscenes[3].name).map((e) => e.ptr)");
  must(events.length === 1 && events[0].startsWith("/scenes/0/rooms/1/put/"), "no event in the hall plays it: " + events);
  await clean("a new cutscene with its spot");
  // Renamed: its event follows
  await page.click(".ct-head [data-rename]");
  await page.fill(".ct-head input.ct-name", "the_reveal");
  await page.keyboard.press("Enter");
  must((await at(events[0])).cutscene === "the_reveal", "the event didn't follow the cutscene's new name");
  // Deleted from the list: its event goes too; Undo brings both back
  await page.click(".ct-back");
  await page.click('[data-delete="3"]');
  must((await at("/cutscenes")).length === 3, "the cutscene wasn't deleted");
  must((await model("return m.eventsOf(p, 'the_reveal').length")) === 0, "its event stayed");
  await undo();
  must((await at("/cutscenes")).length === 4 && (await model("return m.eventsOf(p, 'the_reveal').length")) === 1,
       "Undo didn't bring the cutscene and its event back");
  await clean("the cutscene and its event back");

  // ------------------------------------------------------------------------------------------------ simple mode
  await page.goto(simpleUrl);
  await waitFor(() => window.editor && window.editor.ready && window.editor.status.state === "ready",
                "the editor in simple mode", 180000);
  await load("cutscenes.json");
  await page.keyboard.press("Escape");
  await page.click("#ez-cutscenes");
  await page.waitForSelector(".ct-list-view");
  must((await page.$$("[data-cutscene]")).length === 3, "simple mode's list doesn't show the three cutscenes");
};
