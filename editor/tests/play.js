// Test-play's test (README.md, "Test-play"; maker/FINISH.md, part 2). In advanced mode: Play with an error in the
// project plays nothing, and says what to fix (no build, no emulator). In simple mode, by the mouse: the core sample's
// second room played (Play, Play this room): the check, the test build in the worker, the play view with the emulator
// in its host page; the game's frames going on; RDRAM found in the core's memory, and found right (the pool's header,
// which the runtime reads into RAM at its start, read there byte for byte as the built ROM has it); the keys card the
// controls as they're kept, and another layout chosen in their panel, while the game waits, played with; the live block
// saying that room of the project's scene, with no button pressed (part 1's start here: until part 1's merge, a runtime
// with no live block is reported "skipped"); a key held that walks Link, with no click on the game first; Restart here
// (the game rebooted: the host page's frames counted from it, the pool's header cleared and read in again); Back to
// editing (the game and its frame gone, the editor as it was). It ends on the core sample, unedited and autosaved. No
// page errors (the harness's, the host page's included), and nothing fetched from outside the page's server while it
// plays.
"use strict";
const fs = require("fs");
const path = require("path");

const SAMPLE = "core.json";
const ROOM = 1;  // (its second room)
// A runtime without the live block ("&gModMaker.live" in runtime.json's values) fails: every runtime since
// start here's has one. (LIVE_GUARD true would make its check "skipped" instead, for an older runtime.)
const LIVE_GUARD = false;

module.exports = async ({ page, simpleUrl, out, editor: ed, waitFor }) => {
  const t0 = Date.now();
  const say = [];
  const checked = () => waitFor(() => {
    const c = window.editor.checks;
    return c.result && c.project === window.editor.store.project && !c.running && !c.waiting;
  }, "the check", 120000);
  const state = () => ed(() => (document.querySelector("#pv") || {}).dataset || null);
  const host = (fn, arg) => ed(([src, a]) => {
    const f = document.querySelector("#pv-game");
    const h = f && f.contentWindow && f.contentWindow.MakerHost;
    return h ? new Function("h", "w", "a", "return (" + src + ")(h, w, a)")(h, f.contentWindow, a) : null;
  }, [fn.toString(), arg]);
  const hostWait = (fn, arg, what, ms) => waitFor(([src, a]) => {
    const f = document.querySelector("#pv-game");
    const h = f && f.contentWindow && f.contentWindow.MakerHost;
    return !!h && new Function("h", "a", "return (" + src + ")(h, a)")(h, a);
  }, what, ms, [fn.toString(), arg]);
  const manifest = JSON.parse(fs.readFileSync(path.join(out, "runtime.json"), "utf8"));
  const values = manifest.values || {};
  const hasLive = typeof values["&gModMaker.live"] === "number";

  // Advanced mode: an error in the project, so Play plays nothing and says what to fix
  await page.click("#new-menu");
  await page.click(`[data-item="${SAMPLE}"]`);
  await waitFor((f) => window.editor.store.name === f, "opening " + SAMPLE, 10000, SAMPLE);
  await ed(() => window.editor.store.set("/scenes/0/rooms/0/height", 99999, "a mistake"));
  await checked();
  await page.click("#play-menu");
  await page.click('[data-item="play-start"]');
  await waitFor(() => { const p = document.querySelector("#pv"); return p && p.dataset.state === "fix"; },
                "Play with an error: its hints", 30000);
  const fix = await ed(() => [...document.querySelectorAll("#pv .pv-fix-list button")].map((b) => b.dataset.path));
  if (!fix.includes("/scenes/0/rooms/0/height")) throw new Error("Play with an error lists " + JSON.stringify(fix));
  if (await page.$("#pv-game")) throw new Error("Play with an error started the game");
  await page.click("#pv-back");
  await waitFor(() => !document.querySelector("#pv"), "Back to editing", 5000);
  await ed(() => window.editor.store.undo());
  say.push(`with an error, Play listed it (${fix.length} to fix) and started nothing`);

  // Simple mode: the core sample's second room, played by the mouse
  await page.goto(simpleUrl);
  await waitFor(() => window.editor && (window.editor.ready || window.editor.error), "the editor's start", 30000);
  await waitFor(() => window.editor.status.state !== "loading", "makerkit's load", 180000);
  await waitFor(() => window.editor.rom.state === "ok", "the copy of the game, kept", 120000);
  await page.click("#ez-menu");
  await page.click('[data-item="examples"]');
  await page.click(`#ez-welcome [data-example="${SAMPLE}"]`);
  await waitFor((f) => window.editor.store.name === f && !document.querySelector("#ez-welcome"), "the example opened",
                10000, SAMPLE);
  const ptr = `/scenes/0/rooms/${ROOM}`;
  await page.click(`.es-tile[data-room="${ptr}"]`);
  await waitFor((p) => decodeURI(location.hash.slice(1)) === p, "the second room", 10000, ptr);
  await checked();
  const before = await ed(() => JSON.stringify(window.editor.store.project));
  const roomName = await ed((i) => window.editor.store.project.scenes[0].rooms[i].name, ROOM);

  // (nothing fetched from outside the page's own server while it plays: the emulator's update check is gone)
  const outside = [];
  const watch = (r) => { if (!/^(http:\/\/127\.0\.0\.1[:/]|blob:|data:)/.test(r.url())) outside.push(r.url()); };
  page.on("request", watch);
  let t = Date.now();
  await page.click("#pv-play-btn");
  await page.click('[data-play="room"]');
  await waitFor(() => !!document.querySelector("#pv"), "the play view", 5000);
  await waitFor(() => { const p = document.querySelector("#pv"); return p && /^(loading|running|fix|stopped)$/.test(
    p.dataset.state); }, "the test build", 180000);
  const built = Date.now() - t;
  if ((await state()).state === "fix") {
    throw new Error("Play found things to fix: " + await ed(() => document.querySelector("#pv").innerText.slice(0, 400)));
  }
  t = Date.now();
  await waitFor(() => { const p = document.querySelector("#pv"); return p && p.dataset.state !== "loading"; },
                "the game's start", 120000);
  const st = await state();
  if (st.state !== "running") {
    throw new Error("the game didn't run: " + await ed(() => document.querySelector("#pv").innerText.slice(0, 400)));
  }
  const started = Date.now() - t;
  const title = await ed(() => document.querySelector(".pv-title b").textContent);
  if (!title.includes(roomName.replace(/_/g, " ").slice(1))) throw new Error("the play view's title: " + title);

  // The frames go on
  const f1 = await host((h) => h.emuFrames);
  await page.waitForTimeout(2000);
  const f2 = await host((h) => h.emuFrames);
  if (!(f2 > f1)) throw new Error(`the game's frames don't go on (${f1}, then ${f2})`);
  const fps = (f2 - f1) / 2;

  // RDRAM found, and found right: osMemSize at 0x80000318 (8 MB); the boot code at 0x80080060 the runtime's ROM's at
  // 0x1060, byte for byte (the stretch before the one the host page looks for); and the pool's header (the runtime reads
  // it into RAM as the first scene is entered) once in RDRAM, as runtime.json says it starts: its magic, its format and
  // the runtime's id
  await waitFor(() => { const f = document.querySelector("#pv-game"); const h = f && f.contentWindow.MakerHost;
                        return h && h.rdram; }, "RDRAM found", 30000);
  const rdram = await host((h) => h.rdram);
  const memSize = await host((h) => Array.from(h.read(0x80000318, 4)));
  if (memSize.join() !== "0,128,0,0") throw new Error("osMemSize in RDRAM: " + memSize);
  const runtimeRom = fs.readFileSync(path.join(out, "runtime.z64"));
  const boot = Array.from(runtimeRom.subarray(0x1060, 0x1100));
  if ((await host((h) => Array.from(h.read(0x80080060, 0xA0)))).join() !== boot.join()) {
    throw new Error("the boot code at 0x80080060 in RDRAM isn't the ROM's at 0x1060");
  }
  const be = (v, n) => Array.from({ length: n }, (_, i) => (v >>> (8 * (n - 1 - i))) & 0xFF);
  const header = [...be(values.MOD_MAKER_MAGIC, 4), ...be(values.MOD_MAKER_FORMAT, 2), 0, 0,
                  ...be(values.MOD_MAKER_RUNTIME_ID, 4)];
  let found = [];
  for (let i = 0; i < 60 && !found.length; i++) {  // (once the first scene is entered: the title's, after the logo)
    found = (await host((h, w, b) => h.find(b), header)) || [];
    if (!found.length) await page.waitForTimeout(1000);
  }
  if (found.length !== 1) throw new Error("the pool's header isn't in RDRAM once: " + JSON.stringify(found));
  say.push(`RDRAM found at the core's heap offset 0x${rdram.base.toString(16)} (${rdram.size >> 20} MB): osMemSize ` +
           `8 MB, the boot code at 0x80080060 the ROM's, the pool's header read at 0x${found[0].toString(16)}`);

  // The keys card, as the controls are kept (src/play/input.js); then the panel over the game, which waits for it: another
  // layout chosen is the card's and the game's, with no click on the game once it's closed (tests/controls.js has the rest)
  const card = () => ed(() => [...document.querySelectorAll("#pc-keys kbd")].map((k) => k.dataset.id + " " + k.textContent.trim()).join(", "));
  const N64 = "up W, left A, down S, right D, a Space, b J, r K, z L, cleft ←, cdown ↓, cright →, cup ↑, start Enter, l M, " +
    "soft Left Shift, fast F";
  if (await card() !== N64) throw new Error("the keys card: " + await card());
  await page.click("#pc-change");
  await page.waitForSelector("#pc-dialog .pc");
  await page.waitForTimeout(300);
  const frames = () => host((h, w) => w.EJS_emulator.gameManager.getFrameNum());
  const waits = await frames();
  await page.click('[data-layout="mupen"]');
  await page.waitForTimeout(700);
  if (await frames() !== waits) throw new Error("the game goes on behind the controls' panel");
  await page.keyboard.press("Escape");
  await waitFor(() => !document.querySelector("#pc-dialog") && document.activeElement.id === "pv-game", "back in the game", 5000);
  if (!(await card()).startsWith("up ↑, left ←, down ↓, right →, a Left Shift, b Left Ctrl")) {
    throw new Error("the keys card, another layout chosen: " + await card());
  }
  await page.keyboard.down("Shift");
  await page.keyboard.down("ArrowUp");
  await hostWait((h) => h.pad && h.pad.y === 85 && h.pad.on.a, null, "the other layout's keys, held in the game", 5000);
  await page.keyboard.up("ArrowUp");
  await page.keyboard.up("Shift");
  // (Ctrl is B in it, and Ctrl with W the browser's: the tab isn't closed under the game without asking)
  await page.keyboard.down("Control");
  await hostWait((h) => h.pad && h.pad.on.b, null, "Ctrl held in the game", 5000);
  const accepts = page.listeners("dialog");  // (the harness's own, which says yes to any)
  page.removeAllListeners("dialog");
  const asks = page.waitForEvent("dialog", { timeout: 5000 });
  await page.close({ runBeforeUnload: true });
  const leave = await asks;
  if (leave.type() !== "beforeunload") throw new Error("closing the tab with Ctrl held: " + leave.type());
  await leave.dismiss();
  for (const fn of accepts) page.on("dialog", fn);
  await page.keyboard.up("Control");
  await hostWait((h) => h.pad && !h.pad.y && !h.pad.on.a, null, "the keys let go", 5000);
  await ed(async () => (await import(new URL("src/play/input.js", document.baseURI).href)).keepControls({ keys: { layout: "n64",
    map: (await import(new URL("src/play/input.js", document.baseURI).href)).KEY_LAYOUTS.n64.map } }));
  await waitFor((w) => [...document.querySelectorAll("#pc-keys kbd")].map((k) => k.dataset.id + " " + k.textContent.trim())
    .join(", ") === w, "the maker's keys again", 5000, N64);
  say.push("the keys card and another layout, chosen while the game waited, are the game's");

  // The live block: that room of the project's scene, with no button pressed
  if (hasLive) {
    await waitFor((r) => { const l = document.querySelector("#pv-live"); return l && l.dataset.live === "maker" &&
                           l.dataset.scene === "0" && l.dataset.room === String(r); },
                  "the live block saying the second room", 60000, ROOM);
    const words = await ed(() => document.querySelector("#pv-live b").textContent);
    say.push(`the live block says "${words}" (scene 0, room ${ROOM}) with no button pressed`);
    // The keys are the game's with no click on it first: one of W, A, S and D held walks Link (a wall may be on one side)
    const spot = async () => (await host((h) => h.last && h.last.pos)) || [];
    let walked = 0, held = "";
    for (const key of ["s", "w", "d", "a"]) {
      const from = await spot();
      await page.keyboard.down(key);
      await page.waitForTimeout(1500);
      await page.keyboard.up(key);
      await page.waitForTimeout(600);  // (the live block is said a few times a second)
      const to = await spot();
      walked = Math.hypot(...[0, 2].map((i) => to[i] - from[i]));
      held = key;
      if (walked > 30) break;
    }
    if (!(walked > 30)) throw new Error("a held W, A, S or D doesn't walk Link with no click on the game first");
    say.push(`${held.toUpperCase()} held walked him ${Math.round(walked)} units with no click on the game first`);
  } else if (LIVE_GUARD) {
    await waitFor(() => { const l = document.querySelector("#pv-live"); return l && l.dataset.live === "none"; },
                  "the live block's place: none", 30000);
    say.push("the live block reads that room: skipped: the runtime has no live block");
  } else {
    throw new Error("the runtime has no live block (runtime.json's values have no &gModMaker.live)");
  }

  // Restart here: the game reboots (the host page's frames count from it; the game clears the pool's header, then
  // reads it in again) and goes on
  t = Date.now();
  await page.click("#pv-restart");
  await hostWait((h) => h.emuFrames < 40, null, "Restart here: the host page's frames counted from the reset", 5000);
  await hostWait((h, a) => !h.read(a, 4).some((x) => x), found[0], "Restart here: the game's reboot (the pool's " +
                 "header cleared)", 15000);
  await hostWait((h, a) => h.read(a, 4).some((x) => x) && h.state === "running", found[0], "Restart here: the game " +
                 "back (the pool's header read in again)", 30000);
  say.push(`Restart here rebooted it (the header cleared, then read in again ${((Date.now() - t) / 1000).toFixed(1)} s ` +
           "after the press)");
  // Back to editing: the game and its frame go, and the editor is as it was
  page.off("request", watch);
  if (outside.length) throw new Error("fetched from outside while playing: " + outside.slice(0, 3).join(", "));
  await page.click("#pv-back");
  await waitFor(() => !document.querySelector("#pv") && !document.querySelector("#pv-game"), "Back to editing", 5000);
  if (await ed(() => JSON.stringify(window.editor.store.project)) !== before) throw new Error("playing changed the project");
  if (await ed(() => decodeURI(location.hash.slice(1))) !== ptr) throw new Error("Back didn't come back to the room");
  // (Build's dialog offers Play, and says no "later update")
  await page.click("#ez-build-btn");
  await page.waitForSelector("#ez-build-play", { timeout: 180000 });
  if (/later update/.test(await ed(() => document.querySelector("#ez-build").innerText))) {
    throw new Error("Build's dialog still says test-play comes in a later update");
  }
  await page.click("#ez-build .ez-x");
  // (it ends on the sample, unedited, autosaved)
  await waitFor((s) => window.editor.files.autosaved >= s, "the autosave", 10000, t0);
  console.log(`  tests/play.js: Play built in ${(built / 1000).toFixed(1)} s, the game ran ${(started / 1000)
    .toFixed(1)} s later at about ${fps.toFixed(0)} frames a second; ` + say.join("; "));
};
