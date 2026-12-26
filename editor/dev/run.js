// The dev runner: serves the editor with its src/ live (edits show on a reload, no make-page between), opens it in
// headless Chromium with your ROM chosen and a sample autosaved (as test-editor.js leaves it before the parts' tests), and
// runs the given scripts the way test-editor.js runs tests/*.js: each exports an async function taking {page, base, url,
// simpleUrl, openUrl, browser, context, work, rom, out, dist, editor, waitFor}. For one part's test alone, a look at a screen,
// or screenshots (dev/audit.js: every menu and dialog in both modes).
//
// Usage (from anywhere): MAKER_ROM=YOUR_ROM.z64 node maker/web/editor/dev/run.js SCRIPT.js [SCRIPT.js ...]
//   MAKER_ROM  your ROM (never copied anywhere but the browser's own storage)
//   OUT        the runtime's out/ (maker/out by default: maker/build-runtime.sh writes it)
//   DEV        where the served copy goes (made once: REMAKE=1 makes it again, after a change outside src/ or a new
//              runtime); a folder in /tmp by default, one for each checkout
//   PYODIDE    a local copy of the editor's pinned Pyodide (npm pack pyodide@VERSION, unpacked: its package/)
//   GL=1       WebGL by SwiftShader (the 3D view's and Play's), W and H the window (1440x900), DSF its pixel ratio
//   SHOTS      where a failing script's screenshot goes
"use strict";
const { chromium } = require("playwright");
const { spawn, execFileSync } = require("child_process");
const fs = require("fs"), path = require("path"), net = require("net"), os = require("os"), crypto = require("crypto");
const REPO = process.env.REPO || path.resolve(__dirname, "../../../..");
const EDITOR = REPO + "/maker/web/editor";
const DEV = process.env.DEV || path.join(os.tmpdir(), "maker-dev-" + crypto.createHash("sha1").update(REPO).digest("hex").slice(0, 8));
const OUT = process.env.OUT || REPO + "/maker/out";
const ROM = process.env.MAKER_ROM;
const PYODIDE = process.env.PYODIDE;
if (!ROM || !PYODIDE) {
  console.error("dev/run.js: set MAKER_ROM (your ROM) and PYODIDE (a local copy of the editor's Pyodide: its package/)");
  process.exit(2);
}
const serve = DEV + "/serve", dist = serve + "/dist";
const tests = process.argv.slice(2).map((f) => path.resolve(f));
const width = +(process.env.W || 1440), height = +(process.env.H || 900);
(async () => {
  if (!fs.existsSync(dist + "/editor") || process.env.REMAKE) {
    fs.rmSync(serve, { recursive: true, force: true });
    fs.mkdirSync(serve, { recursive: true });
    execFileSync("python3", [REPO + "/maker/web/make-page.py", "--out", OUT, "--dist", dist], { stdio: "inherit" });
    fs.symlinkSync(path.resolve(PYODIDE), serve + "/pyodide");
  }
  // (left as it is where it's right already: runs at the same time share it)
  const src = dist + "/editor/src", real = fs.existsSync(src) ? fs.realpathSync(src) : "";
  if (real !== fs.realpathSync(EDITOR + "/src")) {
    fs.rmSync(src, { recursive: true, force: true });
    fs.symlinkSync(EDITOR + "/src", src);
  }
  for (const f of ["index.html", "theme.css", "style.css"]) {
    if (fs.existsSync(EDITOR + "/" + f)) fs.copyFileSync(EDITOR + "/" + f, dist + "/editor/" + f);
  }
  const port = await new Promise((r) => { const s = net.createServer(); s.listen(0, "127.0.0.1", () => { const p = s.address().port; s.close(() => r(p)); }); });
  const server = spawn("python3", ["-m", "http.server", String(port), "--bind", "127.0.0.1", "--directory", serve], { stdio: "ignore" });
  const browser = await chromium.launch(process.env.GL ? { args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"] } : {});
  const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: +(process.env.DSF || 1), acceptDownloads: true });
  const page = await context.newPage();
  const problems = [];
  page.on("pageerror", (e) => problems.push("pageerror: " + e.message + "\n" + (e.stack || "").split("\n").slice(0, 4).join("\n")));
  page.on("console", (m) => m.type() === "error" && !/Failed to load resource/.test(m.text()) && problems.push("console: " + m.text().slice(0, 400)));
  page.on("dialog", (d) => d.accept());
  const base = `http://127.0.0.1:${port}/dist/editor/`;
  // (the opening left out of both; `openUrl` is simple mode with it, as a maker meets it: tests/opening.js)
  const url = base + "index.html?pyodide=/pyodide/&pickers=0&opening=0&mode=advanced";
  const simpleUrl = base + "index.html?pyodide=/pyodide/&pickers=0&opening=0&mode=simple";
  const openUrl = base + "index.html?pyodide=/pyodide/&pickers=0&mode=simple";
  const editor = (fn, arg) => page.evaluate(fn, arg);
  const waitFor = async (test, what, ms = 60000, arg = null) => {
    try { await page.waitForFunction(test, arg, { timeout: ms, polling: 50 }); }
    catch (e) { throw new Error(what + ": not within " + ms / 1000 + " s"); }
  };
  const open = async () => {
    for (let i = 0; ; i++) { try { await page.goto(url); break; } catch (e) { if (i > 50) throw e; await new Promise((r) => setTimeout(r, 100)); } }
    await waitFor(() => window.editor && (window.editor.ready || window.editor.error), "start", 30000);
    await waitFor(() => window.editor.status.state !== "loading", "makerkit", 180000);
    await waitFor(() => window.editor.rom.state !== "checking" && window.editor.rom.state !== "loading", "rom state", 60000).catch(() => {});
  };
  const t0 = Date.now();
  let failed = 0;
  try {
    await open();
    if (await editor(() => window.editor.rom.state) !== "ok") {
      await page.setInputFiles("#rom-file", ROM);
      await waitFor(() => window.editor.rom.state === "ok" || window.editor.rom.state === "bad", "the ROM", 120000);
    }
    // As the harness leaves it before the parts' tests: a project autosaved (so simple mode's welcome stays away)
    const t2 = Date.now();
    await editor(async () => { const text = await (await fetch(new URL("../samples/people.json", document.baseURI))).text(); window.editor.store.load(JSON.parse(text), { name: "people.json", text }); });
    await waitFor((t) => window.editor.files.autosaved > t, "the autosave", 10000, t2 - 1);
    console.log("ready in", (Date.now() - t0) / 1000, "s; rom", await editor(() => window.editor.rom.state));
    for (const testFile of tests) {
      const t1 = Date.now();
      try {
        if (!page.url().includes("mode=advanced")) await open();
        await require(testFile)({ page, base, url, simpleUrl, openUrl, browser, context, work: DEV, rom: ROM, out: OUT, dist, editor, waitFor });
        console.log(path.basename(testFile), "passed in", (Date.now() - t1) / 1000, "s");
      } catch (e) {
        failed++;
        console.log("FAIL:", path.basename(testFile), e.message.split("\n").slice(0, 12).join("\n"));
        try { await page.screenshot({ path: (process.env.SHOTS || os.tmpdir()) + "/_fail-" + path.basename(testFile, ".js") + ".png" }); } catch (x) {}
      }
    }
  } catch (e) {
    failed++;
    console.log("FAIL:", e.message);
  } finally {
    for (const p of problems) console.log(p);
    await browser.close();
    server.kill();
    process.exit(failed ? 1 : 0);
  }
})();
