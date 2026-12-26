// The controls' panel's test (README.md, "Test-play", "The controls"): no game is played here (tests/play.js does, and
// reads what of the controls gets to it). From simple mode's menu: the maker's own keys shown, a key held lighting its
// button on the picture; a button given another's key, which gets its old one; a second key added and taken off; Escape
// leaving a question before it closes the panel; the Mupen64Plus layout; a settings file of Rosalie's Mupen GUI's (made up
// here, in its own form) read for its keys and its pad, kept as a layout to come back to, and another file refused in
// words. Then game pads (made up too: navigator.getGamepads): one the browser knows, by its place and, a Nintendo one, by
// its letters; a button of it changed by pressing it; one it doesn't know, set up by pressing each button in turn, one of
// them skipped, a hat among them. What's kept is there after a reload, and advanced mode's Play menu has the same panel.
"use strict";

const RMG = "Rosalie's Mupen GUI - Input Plugin";
const NAMES = ["AnalogStickUp", "AnalogStickDown", "AnalogStickLeft", "AnalogStickRight", "A", "B", "ZTrigger", "RightTrigger",
               "LeftTrigger", "Start", "CButtonUp", "CButtonDown", "CButtonLeft", "CButtonRight", "DpadUp", "DpadDown",
               "DpadLeft", "DpadRight"];
// (each button's: [type, number, more]; types: -1 a key's scancode, 0 a pad's button, 1 its axis)
function settings(profile, of, more = "") {
  const list = (id, k) => (of[id] || []).map((x) => x[k]).join(";");
  return `[Core]\nVersion = 1.01\n\n[${RMG} Profile 0]\nUseProfile = "${profile}"\n\n[${RMG} User Profile "${profile}"]\n` +
    `DeviceName = "Test Pad"\nDeadzone = 15\nSensitivity = 110\n${more}` + NAMES.map((id) => `${id}_InputType = "${list(id, 0)}"\n` +
    `${id}_Name = "${(of[id] || []).map(() => "named").join(";")}"\n${id}_Data = "${list(id, 1)}"\n${id}_ExtraData = "${
      list(id, 2)}"\n`).join("");
}

module.exports = async ({ page, simpleUrl, url, editor: ed, waitFor }) => {
  const say = [];
  await page.addInitScript(() => {
    const pad = (id, mapping, n, axes) => ({ id, index: 0, connected: true, mapping, axes, buttons: Array.from({ length: n },
      () => ({ pressed: false, value: 0 })) });
    window.testPads = [];
    window.newPad = (id, mapping, n = 17, axes = [0, 0, 0, 0]) => { window.testPads = id ? [pad(id, mapping, n, axes)] : []; };
    window.push = (b, on) => { window.testPads[0].buttons[b] = { pressed: on, value: on ? 1 : 0 }; };
    window.lean = (a, v) => { window.testPads[0].axes[a] = v; };
    Object.defineProperty(navigator, "getGamepads", { value: () => window.testPads });
  });
  const input = (fn, arg) => ed(async ([src, a]) => {
    const m = await import(new URL("src/play/input.js", document.baseURI).href);
    return new Function("m", "a", "return (" + src + ")(m, a)")(m, a);
  }, [fn.toString(), arg]);
  const keysOf = (id) => input((m, i) => m.controls().keys.map[i], id);
  const same = (got, want, what) => {
    if (JSON.stringify(got) !== JSON.stringify(want)) throw new Error(`${what}: ${JSON.stringify(got)}, not ${JSON.stringify(want)}`);
  };
  const said = () => ed(() => document.querySelector(".pc-say").textContent.trim());
  const lit = () => ed(() => [...document.querySelectorAll(".pc-b.on")].map((b) => b.dataset.pick).sort().join());
  const open = async () => {
    await page.click("#ez-menu");
    await page.click('[data-item="controls"]');
    await page.waitForSelector("#pc-dialog .pc");
  };
  const start = async (to) => {
    await page.goto(to);
    await waitFor(() => window.editor && (window.editor.ready || window.editor.error), "the editor's start", 30000);
  };

  await start(simpleUrl);
  if (await page.$("#ez-welcome")) await page.keyboard.press("Escape");
  await open();
  same(await ed(() => document.querySelector(".pc-layout.on").dataset.layout), "n64", "the layout it starts with");
  same(await ed(() => [...document.querySelectorAll('.pc-row .pc-key')].slice(0, 6).map((k) => k.textContent)),
       ["W", "A", "S", "D", "Space", "J"], "the first rows' keys");

  // Held, a key lights its button; a diagonal is the N64's corner
  await page.keyboard.down("w");
  await page.keyboard.down("d");
  await page.keyboard.down("l");
  await waitFor(() => document.querySelector(".pc-knob.on") && document.querySelector('.pc-b.on[data-pick="z"]'), "the keys held, lit", 5000);
  same(await lit(), "z", "the buttons lit");
  same(await input((m) => { const s = m.padState(new Set(["KeyW", "KeyD", "KeyL"]), []); return [s.x, s.y, s.on]; }),
       [69, 69, { z: true }], "W, D and L held");
  for (const k of ["w", "d", "l"]) await page.keyboard.up(k);
  await waitFor(() => !document.querySelector(".pc-b.on, .pc-knob.on"), "the keys let go, dark", 5000);

  // K given to B: J is the shield's then. A second key for A, and off again. Escape leaves a question first
  await page.click('[data-pick="b"]');
  await waitFor(() => /^Press a key for B/.test(document.querySelector(".pc-say").textContent), "the key asked for", 5000);
  await page.keyboard.press("k");
  await waitFor(() => !document.querySelector(".pc[data-asking]"), "the key taken", 5000);
  same([await keysOf("b"), await keysOf("r"), await said()], [["KeyK"], ["KeyJ"], "K is B now, and J is R."], "K given to B");
  await page.click('[data-add="a"]');
  await page.keyboard.press("Space");  // (its own already: nothing changes, and no button is clicked by it)
  await page.click('[data-add="a"]');
  await page.keyboard.press("e");
  same(await keysOf("a"), ["Space", "KeyE"], "a second key for A");
  await page.hover('[data-bind="a"][data-index="0"]');
  await page.click('[data-of="a"] .pc-one:first-child .pc-x');
  same(await keysOf("a"), ["KeyE"], "the first taken off");
  same(await ed(() => document.querySelectorAll(".pc-layout.on").length), 0, "a layout of their own: none is marked");
  await page.click('[data-bind="start"]');
  await page.keyboard.press("Escape");
  await waitFor(() => document.querySelector("#pc-dialog") && !document.querySelector(".pc[data-asking]"), "the question left", 5000);
  same(await keysOf("start"), ["Enter"], "Start, left as it was");
  say.push("keys changed, swapped, added and taken off");

  await page.click('[data-layout="mupen"]');
  same([await keysOf("up"), await keysOf("a"), await keysOf("b"), await keysOf("cright")], [["ArrowUp"], ["ShiftLeft"],
       ["ControlLeft"], ["KeyL"]], "the Mupen64Plus layout");

  // Rosalie's Mupen GUI's settings file: a profile with keys and a pad's buttons
  const file = (text, name = "mupen64plus.cfg") => page.setInputFiles("#pc-file", { name, mimeType: "text/plain",
                                                                                    buffer: Buffer.from(text) });
  await file("[Core]\nVersion = 1.01\n");
  await waitFor(() => /no controls of Rosalie/.test(document.querySelector(".pc-say.bad")?.textContent || ""), "a file with none refused", 5000);
  await file("hello");
  await waitFor(() => /isn't Rosalie's/.test(document.querySelector(".pc-say.bad")?.textContent || ""), "another file refused", 5000);
  await page.click('[data-layout="read"]');
  await page.waitForSelector(".pc-emulator code");
  await file(settings("Mine", { A: [[-1, 27, 0], [0, 0, 0]], B: [[-1, 6, 0], [0, 2, 0]], ZTrigger: [[1, 4, 1]],
    AnalogStickUp: [[-1, 82, 0], [1, 1, 0]], AnalogStickDown: [[-1, 81, 0], [1, 1, 1]], AnalogStickLeft: [[-1, 80, 0], [1, 0, 0]],
    AnalogStickRight: [[-1, 79, 0], [1, 0, 1]], Start: [[-1, 40, 0], [0, 6, 0]], CButtonDown: [[1, 3, 1]] }));
  await waitFor(() => document.querySelector('.pc-layout.on[data-layout="emulator"]'), "the emulator's controls taken", 5000);
  same([await keysOf("a"), await keysOf("b"), await keysOf("up"), await keysOf("start"), await keysOf("z") || null, await keysOf("soft")],
       [["KeyX"], ["KeyC"], ["ArrowUp"], ["Enter"], null, ["ShiftLeft"]], "its keys");
  same(await input((m) => { const k = m.controls(); return [k.dead, k.reach, k.emulator.pad.a, k.emulator.pad.b, k.emulator.pad.z,
       k.emulator.pad.up, k.emulator.pad.start]; }), [15, 110, ["b0"], ["b2"], ["b6"], ["a1-"], ["b9"]], "its pad's buttons");
  if (!/Rosalie's Mupen GUI now/.test(await said())) throw new Error("the file read, in words: " + await said());
  await page.click('[data-layout="n64"]');
  same(await keysOf("a"), ["Space"], "back to the maker's keys");
  await page.click('[data-layout="emulator"]');
  same(await keysOf("a"), ["KeyX"], "and to the emulator's again");
  say.push("Rosalie's Mupen GUI's file read, and two others refused");
  await page.click('[data-layout="n64"]');

  // A game pad: none, then one the browser knows (the emulator's file has its buttons), and by its place on the N64's pad
  await page.click('[data-controls="pad"]');
  await page.waitForSelector(".pc-none");
  await ed(() => window.newPad("Xbox 360 Controller (XInput STANDARD GAMEPAD)", "standard"));
  await page.waitForSelector("#pc-set-up", { timeout: 5000 });
  same(await ed(() => document.querySelector(".pc-layout.on").dataset.layout), "emulator", "a pad after the emulator's file");
  await page.click('[data-layout="place"]');
  await ed(() => { window.push(2, true); window.lean(0, 1); window.lean(3, -1); });
  await waitFor(() => document.querySelector('.pc-b.on[data-pick="b"]') && document.querySelector('.pc-b.on[data-pick="cup"]') &&
    document.querySelector(".pc-knob.on"), "the pad's buttons, lit", 5000);
  await ed(() => { window.push(2, false); window.lean(0, 0); window.lean(3, 0); });
  await page.click('[data-pick="a"]');
  await page.waitForTimeout(200);
  await ed(() => window.push(5, true));
  await waitFor(() => document.querySelector('[data-bind="a"]').textContent === "RB", "A given RB", 5000);
  await ed(() => window.push(5, false));
  await waitFor(() => !document.querySelector(".pc[data-asking]"), "RB let go", 5000);
  same(await input((m) => { const p = m.padMap(navigator.getGamepads()[0]); return [p.layout, p.map.a, p.map.r]; }),
       ["own", ["b5"], ["b7"]], "A given RB (the shield has RT still)");
  await ed(() => window.newPad("Pro Controller (STANDARD GAMEPAD Vendor: 057e Product: 2009)", "standard"));
  await input((m) => m.keepControls({ emulator: null }));
  await waitFor(() => { const l = document.querySelector(".pc-layout.on"); return l && l.dataset.layout === "letters"; },
                "a Nintendo pad, by its letters", 5000);
  same(await ed(() => ["a", "b"].map((b) => document.querySelector(`[data-bind="${b}"]`).textContent)), ["A", "B"], "its A and B");

  // One the browser doesn't know: each button pressed in turn (its direction pad a hat, on axis 9), and L skipped
  await ed(() => window.newPad("USB gamepad (Vendor: 0e8f Product: 3013)", "", 12, [0, 0, 0, 0, 0, 0, 0, 0, 0, 1.29]));
  await waitFor(() => document.querySelectorAll('.pc-key.none').length > 10, "a pad with nothing set", 5000);
  await page.click("#pc-set-up");
  const turn = [["a", 1, -1], ["a", 1, 1], ["a", 0, -1], ["a", 0, 1], ["b", 2], ["b", 1], ["b", 6], ["b", 5], null, ["b", 9], ["a", 2, -1],
                ["a", 2, 1], ["a", 5, -1], ["a", 5, 1], ["a", 9, -1], ["a", 9, 0.14], ["a", 9, 0.71], ["a", 9, -0.43]];
  const order = ["up", "down", "left", "right", "a", "b", "z", "r", "l", "start", "cup", "cdown", "cleft", "cright", "dup", "ddown",
                 "dleft", "dright"];
  for (let i = 0; i < turn.length; i++) {
    await waitFor((id) => document.querySelector(".pc").dataset.asking === id, `${order[i]} asked for`, 5000, order[i]);
    if (!turn[i]) {
      await page.click("[data-skip]");
      continue;
    }
    await page.waitForTimeout(60);  // (how it lies is read first)
    const [kind, n, v] = turn[i];
    await ed(([k, x, y]) => (k === "b" ? window.push(x, true) : window.lean(x, y)), [kind, n, v]);
    await page.waitForTimeout(60);
    await ed(([k, x]) => (k === "b" ? window.push(x, false) : window.lean(x, x === 9 ? 1.29 : 0)), [kind, n]);
  }
  await waitFor(() => !document.querySelector(".pc[data-asking]"), "the last one given", 5000);
  same(await input((m) => m.padMap(navigator.getGamepads()[0]).map), { up: ["a1-"], down: ["a1+"], left: ["a0-"], right: ["a0+"],
    a: ["b2"], b: ["b1"], z: ["b6"], r: ["b5"], start: ["b9"], cup: ["a2-"], cdown: ["a2+"], cleft: ["a5-"], cright: ["a5+"], dup: ["h9:1"],
    ddown: ["h9:4"], dleft: ["h9:8"], dright: ["h9:2"] }, "the pad set up");
  say.push("three game pads: by place, by letters, and one set up button by button");

  // Kept after a reload, and the same panel from advanced mode's Play menu
  await page.keyboard.press("Escape");
  await waitFor(() => !document.querySelector("#pc-dialog"), "the panel closed", 5000);
  await start(url);
  await page.click("#play-menu");
  await page.click('[data-item="play-controls"]');
  await page.waitForSelector("#pc-dialog .pc");
  same(await input((m) => Object.keys(m.controls().pads).length), 2, "the pads kept");
  await page.keyboard.press("Escape");
  await waitFor(() => !document.querySelector("#pc-dialog"), "the panel closed again", 5000);
  await ed(() => localStorage.removeItem("maker-controls"));
  console.log("  tests/controls.js: " + say.join("; ") + "; kept after a reload");
};
