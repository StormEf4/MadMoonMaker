// The shell's own part test (and an example of a tests/<part>.js, which test-editor.js runs): a blank project, every
// section's add button, a room added to a new scene (joined to it by a door), a person put in a room; the check finds
// no error in what they made; a delete from the tree, undone from its toast.
"use strict";

module.exports = async ({ page, editor, waitFor }) => {
  const checked = () => waitFor(() => {
    const c = window.editor.checks;
    return c.result && c.project === window.editor.store.project && !c.running && !c.waiting;
  }, "the check", 120000);
  await page.click("#new-menu");
  await page.click('[data-item="blank"]');
  await waitFor(() => window.editor.store.name === "" && window.editor.store.project.name === "A new project",
                "a blank project", 10000);
  for (const section of ["/scenes", "/places", "/items", "/talks", "/cards", "/text", "/flags"]) {
    await page.click(`[data-tree="${section}"] .t-act`);
  }
  await page.hover('[data-tree="/scenes/1"]');                          // (a thing's buttons show on hover)
  await page.click('[data-tree="/scenes/1"] .t-act:not(.t-del)');      // a room for the new scene
  await page.hover('[data-tree="group:People"]');
  await page.click('[data-tree="group:People"] .t-act');               // a person in the first room
  const p = await editor(() => window.editor.store.project);
  const want = { scenes: 2, rooms: 2, places: 1, items: 1, talks: 1, cards: 1, text: 3, flags: 1, doors: 1, people: 1 };
  const got = { scenes: p.scenes.length, rooms: p.scenes[1].rooms.length, places: p.places.length,
                items: p.items.length, talks: Object.keys(p.talks).length, cards: Object.keys(p.cards).length,
                text: Object.keys(p.text).length, flags: p.flags.length, doors: (p.scenes[1].doors || []).length,
                people: p.scenes[0].rooms[0].put.filter((t) => t.kind === "person").length };
  if (JSON.stringify(got) !== JSON.stringify(want)) {
    throw new Error(`the add buttons made ${JSON.stringify(got)}, not ${JSON.stringify(want)}`);
  }
  await checked();
  const errors = await editor(() => window.editor.checks.result.diagnostics.filter((d) => d.level === "error"));
  if (errors.length) throw new Error("what the add buttons made has errors: " + JSON.stringify(errors).slice(0, 600));
  for (const ptr of ["/scenes/1/rooms/1", "/places/0", "/items/0", "/talks/talk1", "/cards/card1", "/text/message2",
                     "/flags/0", "/scenes/0/rooms/0/put/0"]) {
    if (!await page.$(`[data-tree="${ptr}"]`)) throw new Error(`the tree doesn't show the new ${ptr}`);
  }
  // A message renamed from its view's head
  await page.click('[data-tree="/text/message2"] .t-go');
  await page.fill(".rename input", "greeting");
  await page.press(".rename input", "Enter");
  if (!await editor(() => "greeting" in window.editor.store.project.text && location.hash === "#/text/greeting")) {
    throw new Error("the message wasn't renamed, or isn't shown by its new name");
  }
  // A delete from the tree, and its Undo
  await page.hover('[data-tree="/scenes/1"]');
  await page.click('[data-tree="/scenes/1"] .t-del');
  if (await editor(() => window.editor.store.project.scenes.length) !== 1) throw new Error("the scene wasn't deleted");
  await page.click(".toast button");
  if (await editor(() => window.editor.store.project.scenes.length) !== 2) throw new Error("the delete wasn't undone");
};
