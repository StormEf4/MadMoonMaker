// The audit (run by dev/run.js): every menu and dialog, simple then advanced mode, screenshotted in the theme THEME
// (light|dark) into SHOTS/THEME (SHOTS: /tmp/maker-audit by default). Editor screens only: no game frames
module.exports = async ({ page, simpleUrl, url, editor: ed, waitFor }) => {
  const T = process.env.THEME || "light";
  const D = (process.env.SHOTS || "/tmp/maker-audit") + "/" + T;
  require("fs").mkdirSync(D, { recursive: true });
  const notes = [];
  let n = 0;
  const shot = async (name) => { n++; await page.waitForTimeout(400); await page.screenshot({ path: `${D}/${String(n).padStart(2, "0")}-${name}.png` }); };
  const step = async (name, fn) => { try { await fn(); await shot(name); } catch (e) { notes.push(name + ": " + e.message.split("\n")[0]); try { await shot(name + "-FAIL"); } catch (x) {} } try { await page.keyboard.press("Escape"); await page.waitForTimeout(150); } catch (x) {} };
  await page.evaluate((t) => localStorage.setItem("maker-theme", t), T);
  await page.goto(simpleUrl);
  await waitFor(() => window.editor && (window.editor.ready || window.editor.error), "start", 30000);
  await waitFor(() => window.editor.status.state !== "loading", "makerkit", 180000);
  await waitFor(() => window.editor.rom.state === "ok", "rom", 120000);
  await page.waitForTimeout(500);
  await shot("simple-start");
  await step("menu", async () => { await page.click("#ez-menu"); });
  await step("menu-new", async () => { await page.click("#ez-menu"); await page.click('[data-item="new"]'); });
  await step("menu-examples", async () => { await page.click("#ez-menu"); await page.click('[data-item="examples"]'); });
  // open the Lantern Keep
  await page.click("#ez-menu"); await page.click('[data-item="examples"]');
  await page.click('#ez-welcome [data-example="lantern.json"]');
  await waitFor(() => window.editor.store.name === "lantern.json" && !document.querySelector("#ez-welcome"), "opened", 10000);
  await step("lantern-gate", async () => {});
  await step("lantern-hall", async () => { await page.click('.es-tile[data-room="/scenes/0/rooms/1"]'); await page.waitForTimeout(800); });
  await step("settings", async () => { await page.click("#ez-menu"); await page.click('[data-item="settings"]'); });
  await step("copy", async () => { await page.click("#ez-menu"); await page.click('[data-item="copy"]'); });
  await step("help", async () => { await page.click("#ez-help-btn"); });
  await step("play-pop", async () => { await page.click("#pv-play-btn"); });
  await step("build", async () => { await page.click("#ez-build-btn"); await waitFor(() => /ready/i.test((document.querySelector(".ez-dialog, [role=dialog]") || {}).innerText || ""), "build ready", 60000).catch(() => {}); });
  await step("map", async () => { await page.click("#ez-map"); await page.waitForTimeout(800); });
  await step("map-back", async () => { await page.click("#ez-map"); await page.waitForTimeout(500); });
  // palette categories
  const cats = await ed(() => [...document.querySelectorAll("[data-category]")].map((b) => b.dataset.category));
  notes.push("categories: " + JSON.stringify(cats));
  for (const c of cats.slice(0, 8)) await step("cat-" + c, async () => { await page.click(`[data-category="${c}"]`); });
  // advanced
  await step("advanced", async () => { await page.click("#ez-menu"); await page.click('[data-item="advanced"]'); await page.waitForTimeout(1000); });
  await step("adv-new-menu", async () => { await page.click("#new-menu"); });
  await step("adv-play-menu", async () => { await page.click("#play-menu"); });
  for (const h of ["/scenes/0/rooms/1", "/scenes/0", "/items", "/text", "/flags", "/scenes/0/rooms/6"]) {
    await step("adv" + h.replace(/\//g, "_"), async () => { await page.evaluate((x) => { location.hash = x; }, h); await page.waitForTimeout(800); });
  }
  await step("adv-to-simple", async () => { await page.click("#to-simple"); await page.waitForTimeout(800); });
  console.log("NOTES\n" + notes.join("\n"));
};
