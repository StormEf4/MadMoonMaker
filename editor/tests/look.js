// The game's look (README.md, "The game's look"): with a copy of Majora's Mask chosen, the editor's windows, letters,
// icons and sounds are its own, read in the page; the menu changes them to the editor's own and back (and to Ocarina of
// Time's, with MOD_OOT_ROM); the next visit starts dressed, before the copy is read again; and nothing of a game is
// asked of the server or kept anywhere but this browser's own store.
"use strict";

module.exports = async ({ page, simpleUrl, editor, waitFor }) => {
  const asked = [];
  page.on("request", (r) => asked.push(r.url()));
  const open = async () => {
    await page.goto(simpleUrl);
    await waitFor(() => window.editor && (window.editor.ready || window.editor.error), "start", 30000);
  };
  const state = () => editor(() => {
    const root = document.documentElement, at = getComputedStyle(root);
    const bar = getComputedStyle(document.querySelector(".easy-top")), menu = document.querySelector("#ez-menu .art");
    return { on: window.editor.look.state.on, have: window.editor.look.state.have.join(), attr: root.dataset.look || null,
             stone: at.getPropertyValue("--g-stone").trim().slice(0, 9), bar: bar.backgroundImage.slice(0, 9),
             letters: [...document.fonts].filter((f) => /^"?Game letters/.test(f.family) && f.status === "loaded").length,
             font: getComputedStyle(document.body).fontFamily, menu: menu.classList.contains("art-game") };
  });
  const is = async (game, what) => {
    await waitFor((g) => (window.editor.look.state.on || "own") === g, what, 60000, game);
    const s = await state(), dressed = s.attr === game && s.stone.startsWith("url(") && s.bar.startsWith("url(") &&
      s.letters >= 2 && s.font.includes("Game letters " + game) && s.menu;
    const plain = !s.attr && !s.stone && !s.menu && !s.font.includes("Game letters");
    if (game === "own" ? !plain : !dressed) throw new Error(`${what}: ${JSON.stringify(s)}`);
  };
  const choose = async (game) => {
    await page.click("#ez-menu");
    await page.click(`[data-item="look-${game}"]`);
    await page.keyboard.press("Escape");
  };
  await editor(() => localStorage.removeItem("maker-look"));
  await open();
  await is("mm", "dressed from the last visit's");
  if (await editor(() => window.editor.rom.state) === "ok") console.log("look: the copy was read before the look was seen");

  // Every icon of the list is there, in one game's pictures or the other's
  const missing = () => editor(async () => {
    const at = (f) => new URL("src/" + f, document.baseURI).href;
    const [{ ICONS }, { artSource }] = await Promise.all([import(at("look/icons.js")), import(at("ui/art.js"))]);
    return Object.keys(ICONS).filter((n) => !artSource(n) || !(artSource(n).image(n) || n.startsWith("cat:")));
  });
  const gone = await missing();
  if (gone.length) throw new Error("no picture for " + gone.join(", "));

  // Its sounds: each of the editor's has the game's, played without a fault
  const quiet = await editor(async () => {
    const at = (f) => new URL("src/" + f, document.baseURI).href;
    const { SOUND_NAMES, gameSounds, sfx } = await import(at("ui/sfx.js"));
    const have = gameSounds();
    for (const n of SOUND_NAMES) sfx(n);
    return SOUND_NAMES.filter((n) => !have || !have.sounds[n] || !have.sounds[n].length);
  });
  if (quiet.length) throw new Error("no sound of the game's for " + quiet.join(", "));

  await choose("own");
  await is("own", "the editor's own");
  await open();
  await is("own", "the editor's own, kept");
  await choose("mm");
  await is("mm", "Majora's Mask's again");
  if (process.env.MOD_OOT_ROM) {
    if (!(await state()).have.includes("oot")) await page.setInputFiles("#rom-file", process.env.MOD_OOT_ROM);
    await waitFor(() => window.editor.look.state.have.includes("oot"), "Ocarina's copy", 60000);
    await choose("oot");
    await is("oot", "Ocarina of Time's");
    const none = await missing();
    if (none.length) throw new Error("Ocarina's: no picture for " + none.join(", "));
    await choose("mm");
    await is("mm", "Majora's Mask's after Ocarina's");
  }
  const out = asked.filter((u) => /\.z64/.test(u) || !/^(http:\/\/127\.0\.0\.1|blob:|data:)/.test(u));
  if (out.length) throw new Error("asked for " + out.join(", "));
  const kept = await editor(() => Object.entries(localStorage).filter(([, v]) => v.length > 200000 || /^data:image/.test(v)).map(([k]) => k));
  if (kept.length) throw new Error("kept in localStorage: " + kept.join(", "));
};
