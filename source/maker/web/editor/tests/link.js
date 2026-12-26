// What Link begins with (README.md, "What Link begins with"), by the mouse. In simple mode, from Your project: a project
// that says nothing begins as a new file does, and says so; his hearts on their slider, a sword by its picture, a light
// arrow with the bow and the magic it needs, the bow taken away with it; a song with its ocarina; a bottle given and
// taken away; what's on his C buttons; with everything, and its Undo; as a new file, which writes nothing. The start
// point's bubble opens it too. In advanced mode it's in the Project view, folded till it's opened. What the check finds
// wrong with it is said there in plain words, and a project with it checks clean and builds.
"use strict";

const PROJECT = {
  format: "maker-2", name: "Link", begin: "dungeon", text: {}, scenes: [{ name: "keep", kind: "dungeon", rooms: [
    { name: "hall", at: [0, 0], cell: 100, height: 400, legend: { a: 0 }, cells: Array(8).fill("a".repeat(10)),
      put: [] }], spawns: [{ room: "hall", cell: [5, 4], yaw: 90 }] }], start: { scene: "keep", spawn: 0 } };
const HALL = "/scenes/0/rooms/0";

module.exports = async ({ page, url, simpleUrl, editor, waitFor }) => {
  const lines = [], fail = (m) => { throw new Error(m); };
  const is = (a, b, what) => JSON.stringify(a) === JSON.stringify(b) || fail(`${what}: ${JSON.stringify(a)}, not ` +
    JSON.stringify(b));
  const until = (test, what, arg = null, ms = 8000) => waitFor(test, what, ms, arg);
  const link = () => editor(() => window.editor.store.get("/link"));
  const text = (sel) => page.$eval(sel, (e) => e.textContent.replace(/\s+/g, " ").trim());
  const pick = (list, id) => page.click(`[data-lk="${list}"] [data-pick="${id}"]`);
  const start = async (where, route) => {
    await page.goto(where);
    await waitFor(() => window.editor && (window.editor.ready || window.editor.error), "the editor's start", 30000);
    await waitFor(() => window.editor.status.state !== "loading", "makerkit's load", 180000);
    await editor(([p, r]) => {
      window.editor.store.load(p, { name: "link.json", text: JSON.stringify(p) });
      window.editor.navigate(r);
    }, [PROJECT, route]);
  };
  const checked = async () => {
    await waitFor(() => {
      const c = window.editor.checks;
      return c.result && c.project === window.editor.store.project && !c.running && !c.waiting;
    }, "the check", 120000);
    return editor(() => window.editor.checks.result.diagnostics.map((d) => `${d.level}:${d.code}`));
  };

  // ------------------------------------------------------------------------------------------------ simple mode
  await start(simpleUrl, HALL);
  await until((p) => window.editor.roomView && window.editor.roomView.ptr === p && window.editor.roomView.plan &&
    window.editor.roomView.plan.w > 0, "the room's plan", HALL);
  // From the start point's bubble
  const [x, y] = await editor(() => window.editor.roomView.clientOfCell(5, 4));
  await page.mouse.click(x, y);
  await page.waitForSelector(".wb [data-link-open]");
  is(/3 hearts, a sword and a shield/.test(await text(".wb")), true, "a new file's Link said in the start's bubble");
  await page.click(".wb [data-link-open]");
  await page.waitForSelector("#ez-link");
  is(await page.$$eval("#ez-link .lk-hearts > *", (l) => l.length), 3, "his hearts");
  // His hearts and his sword
  await page.$eval('[data-slider="link-hearts"] input', (e) => {
    e.value = "10";
    e.dispatchEvent(new Event("input", { bubbles: true }));
    e.dispatchEvent(new Event("change", { bubbles: true }));
  });
  await pick("sword", "gilded");
  is(await link(), { hearts: 10, sword: "gilded" }, "ten hearts and the best sword");
  // Light arrows come with their bow and their magic; without the bow, neither
  await pick("things", "light_arrow");
  is(await link(), { hearts: 10, magic: 1, sword: "gilded", has: ["bow", "light_arrow"] }, "light arrows");
  await page.click('[data-lk="arrows"] [data-pick="50"]');
  is((await link()).arrows, 50, "his quiver");
  await pick("things", "bow");
  is(await link(), { hearts: 10, magic: 1, sword: "gilded" }, "the bow taken away");
  // A song with its ocarina, two bottles and one taken away, and his C buttons
  await pick("songs", "sonata");
  await pick("things", "hookshot");
  is(await page.$$eval("[data-c]", (l) => l.map((e) => e.value)), ["ocarina", "hookshot", ""], "his C buttons");
  await page.selectOption('[data-c="2"]', "ocarina");
  is((await link()).buttons, [null, "hookshot", "ocarina"], "the ocarina moved to another button");
  await page.click('[data-fold="bottles"] summary');
  await pick("bottles", "fairy");
  await pick("bottles", "milk");
  await page.click('[data-bottle="0"]');
  is((await link()).bottles, ["milk"], "his bottles");
  is(await checked(), [], "what the check says of him");
  // With everything, undone; and as a new file, which is nothing said
  await page.click('[data-act="link-all"]');
  const all = await link();
  is([all.hearts, all.magic, all.shield, all.bottles.length, all.has.length > 30], [20, 2, "mirror", 6, true],
     "Link with everything");
  is(await checked(), [], "what the check says of him with everything");
  const built = await editor(() => window.editor.kit.build(window.editor.store.project).then(
    (a) => ({ ok: a.ok, error: a.error || null }), (e) => ({ ok: false, error: String(e.message || e) })));
  if (!built.ok) fail("a project with everything doesn't build: " + built.error);
  await page.click('.toast:has-text("everything there is") button');
  is((await link()).hearts, 10, "his hearts after the Undo");
  await page.click('[data-act="link-new"]');
  is(await link(), undefined, "Link as in a new file");
  await page.keyboard.press("Escape");
  await until(() => !document.querySelector("#ez-link"), "the dialog closed");
  // From Your project; what's wrong with him is said there
  await editor(() => window.editor.store.set("/link", { has: ["ice_arrow", "bow"] }));
  is(await checked(), ["warning:link-magic"], "what the check says of ice arrows with no magic");
  await page.click("#ez-menu");
  await page.click('[data-item="settings"]');
  await page.click("#ez-set-link");
  await page.waitForSelector("#ez-link [data-link-hints]");
  if (!/magic/.test(await text("#ez-link [data-link-hints]"))) fail("its hint: " + await text("#ez-link [data-link-hints]"));
  await page.click('[data-lk="magic"] [data-pick="1"]');
  is(await checked(), [], "what the check says of them with magic");
  lines.push("what Link begins with, chosen from the start point's bubble and from Your project");

  // ------------------------------------------------------------------------------------------------ advanced mode
  await start(url, "");
  await page.waitForSelector("[data-link-toggle]");
  is(!!await page.$("[data-link]"), false, "it folded in the Project view");
  await page.click("[data-link-toggle]");
  await page.waitForSelector("[data-link]");
  await pick("masks", "deku_mask");
  await pick("shield", "mirror");
  is(await link(), { shield: "mirror", has: ["deku_mask"] }, "chosen in advanced mode");
  is(await checked(), [], "what the check says of it");
  lines.push("and in advanced mode's Project view");
  return lines.join("\n");
};
