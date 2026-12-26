// The boss, items and text part's test of the text (README.md, "The boss, items and text"): in the people sample, the
// text's list (every message, its box, what uses it); a message edited in its own view (MessageEditor, in the box
// makerkit gives it) with its preview following, one step for a run of typing; a line typed too wide shown at its own
// line, then mended; the message renamed from its view's head with its uses following; the project checking clean.
"use strict";

module.exports = async ({ page, editor, waitFor }) => {
  const checked = (what) => waitFor(() => {
    const c = window.editor.checks;
    return c.result && c.project === window.editor.store.project && !c.running && !c.waiting;
  }, "the check of " + what, 120000);
  const p = () => editor(() => window.editor.store.project);
  // (it may be the project that's open already: opened again, it's another object)
  await editor(() => { window.textTestWas = window.editor.store.project; });
  await page.click("#new-menu");
  await page.click('[data-item="people.json"]');
  await waitFor(() => window.editor.store.name === "people.json" && window.editor.store.project !== window.textTestWas,
    "opening people.json", 10000);
  await checked("people.json");

  // The list: a row for every message, and what uses it
  await editor(() => window.editor.navigate("/text"));
  await page.waitForSelector(".text-list .tx-table");
  const q = await p();
  const names = Object.keys(q.text);
  const rows = await editor(() => [...document.querySelectorAll(".text-list tr[data-message]")].map((r) =>
    r.dataset.message));
  if (JSON.stringify(rows) !== JSON.stringify(names)) throw new Error("the list's messages: " + rows.join(", "));
  // A message a talk says (its first line of a "say")
  let name = null;
  JSON.stringify(q.talks, (k, v) => {
    if (!name && k === "say" && typeof v === "string" && q.text[v] !== undefined) name = v;
    return v;
  });
  if (!name) throw new Error("the people sample has no message a talk says");
  const words = (m) => (typeof m === "string" ? m : m && m.text);
  const used = await editor((n) => document.querySelector(`.text-list tr[data-message="${n}"] .tx-uses`).textContent,
                            name);
  if (/not used/.test(used)) throw new Error(`${name} is said by a talk, but the list says it's not used`);

  // Its own view: typed (one step), the preview following
  await editor((n) => window.editor.navigate("/text/" + n), name);
  await page.waitForSelector('.message-view textarea[data-field="text"]');
  await page.fill('.message-view textarea[data-field="text"]', "");
  await page.type('.message-view textarea[data-field="text"]', "Hello there,\nfriend.", { delay: 5 });
  if (words((await p()).text[name]) !== "Hello there,\nfriend.") throw new Error("the message wasn't written");
  // (the run, from clearing it to its last letter, is one step: one undo gives the message back as it was)
  await editor(() => window.editor.store.undo());
  if (words((await p()).text[name]) !== words(q.text[name])) throw new Error("a run of typing isn't one step");
  await editor(() => window.editor.store.redo());
  if (words((await p()).text[name]) !== "Hello there,\nfriend.") throw new Error("the typing wasn't redone");
  await waitFor(() => (document.querySelector(".message-view .mp, .message-view svg, .message-view canvas") || {})
    .textContent !== undefined, "the preview", 3000).catch(() => {});
  const preview = await editor(() => document.querySelector(".message-view").textContent);
  if (!preview.includes("friend.")) throw new Error("the preview doesn't show the words typed");
  // A line too wide, shown at its own line (the second), then mended
  const wide = "Hello there,\n" + "W".repeat(40);
  await page.fill('.message-view textarea[data-field="text"]', wide);
  await waitFor(() => document.querySelector('.message-view .me-problem[data-row="2"]'), "the overflow at line 2",
                5000);
  if (!await page.$('.message-view .me-row.me-bad[data-row="2"]')) throw new Error("line 2 isn't marked as too wide");
  await checked("the message too wide");
  const at = await editor((n) => window.editor.checks.result.diagnostics.filter((d) => d.level === "error")
    .map((d) => d.path), name);
  if (!at.some((path) => path === "/text/" + name || path.startsWith("/text/" + name + "/"))) {
    throw new Error("makerkit's check doesn't find it: " + at);
  }
  await page.fill('.message-view textarea[data-field="text"]', "Hello there,\nfriend.");
  await waitFor(() => !document.querySelector(".message-view .me-problem"), "the mended line", 5000);

  // Renamed from the view's head: the talks that say it following
  // (a talk's "say" and "ask" name messages; its "if" and "set" name flags, which may have the same name)
  const saying = (talks, n) => {
    let c = 0;
    JSON.stringify(talks, (k, v) => {
      if ((k === "say" || k === "ask") && v === n) c++;
      return v;
    });
    return c;
  };
  const said = saying(q.talks, name);
  await page.fill(".rename input", name + "_2");
  await page.press(".rename input", "Enter");
  const r = await p();
  if (r.text[name] !== undefined || saying(r.talks, name + "_2") !== said || saying(r.talks, name)) {
    throw new Error("the talks didn't follow the message's rename");
  }
  await checked("people.json edited");
  const errors = await editor(() => window.editor.checks.result.diagnostics.filter((d) => d.level === "error"));
  if (errors.length) throw new Error("people.json edited: " + JSON.stringify(errors).slice(0, 400));
  const built = await editor(() => window.editor.kit.build(window.editor.store.project).then(
    (a) => ({ ok: a.ok, size: a.patch ? a.patch.length : 0, error: a.error || null }),
    (e) => ({ ok: false, error: String(e.message || e) })));
  if (!built.ok || !built.size) throw new Error("people.json edited doesn't build: " + JSON.stringify(built));
};
