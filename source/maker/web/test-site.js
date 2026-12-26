#!/usr/bin/env node
// MadMoonMaker's site's test (maker/README.md, "The site"): the site made (make-site.py) into a folder, served as
// GitHub Pages serves a project's site (under /MadMoonMaker/, a folder's index.html, a folder without its / sent on
// to it, 404.html for any address that isn't there), and played in headless Chromium, with nothing fetched from
// outside the machine:
// - every page opens with no page error: the front page, every page of the manual, the licenses, the 404 page (at a
//   missing address deep in the site), the build page and the editor; every picture a page names is drawn, the editor's
//   own (its art registry has it);
// - every link and resource of the site's pages resolves, a link to a heading to a page that has it, but for the play
//   part's folders (PLAY_PART) while the build hasn't them; and the 404 page's links, from deep in the site, reach its
//   pages;
// - the front page: its version is version.json's, Open the maker reaches the editor, light and dark differ, and a
//   phone's width scrolls no page sideways;
// - the manual's pages link to each other: each lists every page, and Next walks them all in the contents' order, Back
//   all the way back;
// - the editor's own words: its title, the welcome's heading, and Help's footer with the name, the version and the
//   manual's link, which reaches the manual.
// Screenshots (--shots DIR): the front page and a manual page, light and dark, and both at a phone's width.
//
// Usage: node maker/web/test-site.js [--out maker/out] [--work DIR] [--pyodide PYODIDE_DIR] [--shots DIR]
//   PYODIDE_DIR: the npm package of the editor's Pyodide version, unpacked: the editor's and the build page's Python
//   load from it (without it they're left without Python, as with no internet, and must say so with no page error).
//   Playwright and its Chromium must be installed already (require("playwright")).
"use strict";
const { chromium } = require("playwright");
const { execFileSync } = require("child_process");
const fs = require("fs");
const http = require("http");
const os = require("os");
const path = require("path");

// The play part's folders (maker/FINISH.md, "Part 2"): the site links to them, and a link into one is let off while
// the build hasn't the folder (until that part is merged); once it's there, its links are checked as any other
const PLAY_PART = ["play/", "emulator/"];
const BASE = "/MadMoonMaker/";  // (a project's site on GitHub Pages: https://<user>.github.io/MadMoonMaker/)

const MAKER = path.resolve(__dirname, "..");
const args = {};
for (let i = 2; i < process.argv.length; i += 2) args[process.argv[i].replace(/^--/, "")] = process.argv[i + 1];
const out = path.resolve(args.out || path.join(MAKER, "out"));
const work = args.work ? path.resolve(args.work) : fs.mkdtempSync(path.join(os.tmpdir(), "maker-site-"));
const dist = path.join(work, "site");
const pyodide = args.pyodide ? path.resolve(args.pyodide) : null;
const shots = args.shots ? path.resolve(args.shots) : null;

const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".mjs": "text/javascript",
                ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml", ".md": "text/markdown",
                ".wasm": "application/wasm", ".zip": "application/zip", ".txt": "text/plain",
                ".woff2": "font/woff2" };

// A static server as GitHub Pages is: the site under BASE, Pyodide (when given) under /pyodide/
function serve() {
  const served = [];
  const server = http.createServer((req, res) => {
    const url = new URL(req.url, "http://x");
    let p = decodeURIComponent(url.pathname);
    let root = null;
    if (p.startsWith(BASE)) {
      root = dist;
      p = p.slice(BASE.length);
    } else if (pyodide && p.startsWith("/pyodide/")) {
      root = pyodide;
      p = p.slice("/pyodide/".length);
    }
    let file = root && path.resolve(root, p);
    if (file && !file.startsWith(path.resolve(root))) file = null;
    if (file && fs.existsSync(file) && fs.statSync(file).isDirectory()) {
      if (!url.pathname.endsWith("/")) {
        res.writeHead(301, { Location: url.pathname + "/" + url.search });
        res.end();
        return;
      }
      file = path.join(file, "index.html");
    }
    if (!file || !fs.existsSync(file) || !fs.statSync(file).isFile()) {
      served.push([url.pathname, 404]);
      res.writeHead(404, { "Content-Type": TYPES[".html"] });
      res.end(root === dist ? fs.readFileSync(path.join(dist, "404.html")) : "not found");
      return;
    }
    served.push([url.pathname, 200]);
    res.writeHead(200, { "Content-Type": TYPES[path.extname(file)] || "application/octet-stream" });
    res.end(req.method === "HEAD" ? undefined : fs.readFileSync(file));
  });
  return new Promise((resolve) => server.listen(0, "127.0.0.1", () => resolve({ server, served,
    origin: `http://127.0.0.1:${server.address().port}` })));
}

async function waitFor(page, test, what, ms, arg = null) {
  try {
    await page.waitForFunction(test, arg, { timeout: ms, polling: 100 });
  } catch (e) {
    throw new Error(what + ": not within " + ms / 1000 + " s (" + e.message.split("\n")[0] + ")");
  }
}

async function main() {
  fs.rmSync(dist, { recursive: true, force: true });
  execFileSync("python3", [path.join(__dirname, "make-site.py"), "--out", out, "--dist", dist], { stdio: "inherit" });
  const about = JSON.parse(fs.readFileSync(path.join(__dirname, "version.json"), "utf8"));
  const missingParts = PLAY_PART.filter((f) => !fs.existsSync(path.join(dist, f)));
  const manual = fs.readdirSync(path.join(dist, "manual")).filter((f) => f.endsWith(".html")).sort();
  if (shots) fs.mkdirSync(shots, { recursive: true });

  const { server, origin } = await serve();
  const site = origin + BASE;
  const browser = await chromium.launch();
  const failures = [];
  const lines = [];
  const fail = (what) => failures.push(what);
  const expectedMissing = (u) => {
    const p = new URL(u).pathname;
    return p.startsWith(BASE) && missingParts.some((f) => p.slice(BASE.length).startsWith(f));
  };
  try {
    const context = await browser.newContext();
    // nothing from outside this machine: the CDN's Python only from --pyodide's folder
    await context.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, (route) => route.abort());
    const open = async (url, opts = {}) => {
      const page = await context.newPage();
      const errors = [];
      page.on("pageerror", (e) => errors.push(e.message));
      page.on("response", (r) => {
        const u = r.url();
        if (u.startsWith(origin) && r.status() >= 400 && !(opts.status && u === url) && !expectedMissing(u) &&
          !(opts.probes && opts.probes.test(u))) {
          errors.push(`${r.status()} for ${u.slice(origin.length)}`);
        }
      });
      const res = await page.goto(url);
      if ((res ? res.status() : 0) !== (opts.status || 200)) {
        fail(`${url.slice(origin.length)}: ${res && res.status()}`);
      }
      page.errors = errors;
      return page;
    };
    const drawn = async (page, what) => {
      await waitFor(page, () => window.site && window.site.art !== "drawing", what + ": its pictures", 30000);
      const s = await page.evaluate(() => ({ art: window.site.art, missing: window.site.missing,
                                              n: document.querySelectorAll("[data-art].drawn").length }));
      if (s.art !== "drawn") fail(`${what}: its pictures: ${s.art}`);
      if (s.missing.length) fail(`${what}: pictures the editor hasn't: ${s.missing.join(", ")}`);
      return s.n;
    };
    // Every link and resource on a page, as the browser resolves them: [url, the page's words for it]
    const refs = (page) => page.evaluate(() => [
      ...document.querySelectorAll("a[href], link[href], script[src], img[src]")]
      .map((el) => [el.href || el.src, (el.textContent || el.getAttribute("href") || el.getAttribute("src")).trim()
        .slice(0, 40)]));

    // 1. The site's pages: each opened, its pictures drawn, its links gathered
    const pages = ["index.html", "licenses/index.html", "build.html" + (pyodide ? "?pyodide=/pyodide/" : "")]
      .concat(manual.map((f) => "manual/" + f));
    const links = new Map();  // url -> [where from]
    const ids = new Map();    // page url (no hash) -> its ids
    let pictures = 0;
    for (const p of pages) {
      const page = await open(site + p);
      const name = p.split("?")[0];
      if (name !== "build.html") pictures += await drawn(page, name);
      else {
        await waitFor(page, () => window.makerPage && (window.makerPage.ready || window.makerPage.error),
                      "the build page's load", 180000);
        const st = await page.evaluate(() => ({ ready: window.makerPage.ready, error: window.makerPage.error }));
        if (pyodide && !st.ready) fail("the build page didn't load: " + st.error);
        lines.push(`  build.html: ${st.ready ? "loaded, Python ready" : "without Python, as with no internet: " +
          String(st.error).slice(0, 60)}`);
      }
      for (const [u, words] of await refs(page)) {
        if (!links.has(u)) links.set(u, []);
        links.get(u).push(`${name} ("${words}")`);
      }
      ids.set(page.url().split("#")[0],
              await page.evaluate(() => [...document.querySelectorAll("[id]")].map((e) => e.id)));
      if (page.errors.length) fail(`${name}: ${page.errors.join("; ")}`);
      await page.close();
    }
    lines.push(`  ${pages.length} pages opened with no page error, ${pictures} pictures drawn from the editor's art`);

    // 2. Every link inside the site resolves; one to a heading finds it; the outside ones are only counted
    let inside = 0, outside = 0;
    const let_off = new Set();
    for (const [u, from] of links) {
      if (!u.startsWith(origin)) {
        if (!/^https:\/\//.test(u) && !/^mailto:/.test(u)) fail(`a link that isn't https: ${u} (${from[0]})`);
        outside++;
        continue;
      }
      inside++;
      const [bare, hash] = u.split("#");
      if (expectedMissing(bare)) {
        let_off.add(new URL(bare).pathname.slice(BASE.length).split("/")[0] + "/");
        continue;
      }
      const r = await fetch(bare, { redirect: "follow" });
      if (r.status !== 200) {
        fail(`${bare.slice(origin.length)}: ${r.status} (from ${from.slice(0, 3).join(", ")})`);
        continue;
      }
      if (hash) {
        let have = ids.get(r.url);
        if (!have) {
          const text = await r.text();
          have = [...text.matchAll(/\sid="([^"]+)"/g)].map((m) => m[1]);
        }
        if (!have.includes(decodeURIComponent(hash))) fail(`${u.slice(origin.length)}: no heading #${hash} there ` +
                                                            `(from ${from[0]})`);
      }
    }
    lines.push(`  ${inside} links and resources inside the site resolve` +
               (let_off.size ? ` (but ${[...let_off].join(" and ")}: the play part's, not in this build yet)` : "") +
               `; ${outside} links outside it, all https`);

    // 3. The manual: each page lists every page; Next walks them in order, Back walks back
    {
      const page = await open(site + "manual/index.html");
      const order = await page.evaluate(() => [...document.querySelectorAll(".toc > details > ol > li > a")]
        .map((a) => a.getAttribute("href")));
      if (order.length !== manual.length || [...order].sort().join() !== manual.join()) {
        fail(`the manual's contents list ${order.length} pages, not its ${manual.length}`);
      }
      for (const f of manual) {
        const n = await (await fetch(site + "manual/" + f)).text();
        const listed = order.filter((h) => n.includes(`href="${h}"`)).length;
        if (listed !== order.length) fail(`manual/${f} lists ${listed} of the ${order.length} pages`);
      }
      const walked = ["index.html"];
      for (let k = 0; k < manual.length; k++) {
        const next = await page.$("a.later");
        if (!next) break;
        await Promise.all([page.waitForNavigation(), next.click()]);
        walked.push(page.url().split("/").pop());
      }
      if (walked.join() !== order.join()) fail(`Next walks ${walked.join(", ")}, not the contents' order`);
      let back = 0;
      while (await page.$("a.sooner")) {
        await Promise.all([page.waitForNavigation(), page.click("a.sooner")]);
        if (++back > manual.length) break;
      }
      if (back !== manual.length - 1 || !page.url().endsWith("manual/index.html")) {
        fail(`Back walked ${back} pages to ${page.url().slice(origin.length)}`);
      }
      if (page.errors.length) fail(`walking the manual: ${page.errors.join("; ")}`);
      lines.push(`  the manual: ${manual.length} pages, each listing all of them; Next walks them in order ` +
                 `(${order.map((h) => h.replace(".html", "")).join(", ")}), Back all the way back`);
      await page.close();
    }

    // 4. The front page: the version, light and dark, Open the maker reaching the editor
    {
      const page = await open(site);
      await drawn(page, "the front page");
      const v = await page.evaluate(() => document.querySelector(".version").textContent);
      if (!v.includes(about.version)) fail(`the front page says "${v}", not version ${about.version}`);
      const words = await page.evaluate(() => document.body.innerText);
      for (const want of ["MadMoonMaker", "Open the maker", "Play a dungeon someone shared", "your own copy of " +
                          "Majora's Mask", "isn't made, endorsed or supported by Nintendo"]) {
        if (!words.includes(want)) fail(`the front page doesn't say "${want}"`);
      }
      const bg = () => page.evaluate(() => getComputedStyle(document.body).backgroundColor);
      await page.emulateMedia({ colorScheme: "light" });
      const light = await bg();
      if (shots) await page.screenshot({ path: path.join(shots, "front-light.png"), fullPage: true });
      await page.emulateMedia({ colorScheme: "dark" });
      const dark = await bg();
      if (shots) await page.screenshot({ path: path.join(shots, "front-dark.png"), fullPage: true });
      if (light === dark) fail(`the front page is ${light} in both light and dark`);
      await page.emulateMedia({ colorScheme: "light" });
      await Promise.all([page.waitForURL(/\/editor\/$/), page.click("#open-maker")]);
      await waitFor(page, () => window.editor && (window.editor.ready || window.editor.error), "the editor's start",
                    60000);
      const ed = await page.evaluate(() => ({ ready: window.editor.ready, error: window.editor.error,
                                              title: document.title }));
      if (!ed.ready) fail("Open the maker: the editor didn't start: " + ed.error);
      if (page.errors.length) fail(`the front page, then the editor: ${page.errors.join("; ")}`);
      lines.push(`  the front page: version ${about.version}, light (${light}) and dark (${dark}); Open the maker ` +
                 `reaches the editor ("${ed.title}")`);
      await page.close();
    }

    // 5. A missing page, deep in the site: 404.html, its links found from the site's root
    {
      // (its search for the root asks each folder up the address for version.json: those that haven't one say 404)
      const page = await open(site + "manual/no/such/page.html", { status: 404, probes: /\/version\.json$/ });
      await waitFor(page, () => window.siteRoot !== undefined, "the 404 page's root", 10000);
      const root = await page.evaluate(() => window.siteRoot);
      if (root !== BASE) fail(`the 404 page found its root at ${root}, not ${BASE}`);
      let n = 0;
      for (const [u] of await refs(page)) {
        if (!u.startsWith(origin) || expectedMissing(u) || u.split("#")[0] === page.url()) continue;
        const r = await fetch(u.split("#")[0]);
        if (r.status !== 200) fail(`the 404 page's link ${u.slice(origin.length)}: ${r.status}`);
        n++;
      }
      if (page.errors.length) fail(`the 404 page: ${page.errors.join("; ")}`);
      lines.push(`  a missing address (manual/no/such/page.html): the 404 page, its ${n} links reaching the site ` +
                 `from its root, ${root}`);
      await page.close();
    }

    // 6. The editor's own words, on a first visit (a browser of its own): its title, the opening (skipped), the
    // welcome, Help's footer and its manual
    {
      const first = await browser.newContext();
      await first.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, (route) => route.abort());
      const page = await first.newPage();
      page.errors = [];
      page.on("pageerror", (e) => page.errors.push(e.message));
      await page.goto(site + "editor/?mode=simple" + (pyodide ? "&pyodide=/pyodide/" : ""));
      await waitFor(page, () => window.editor && (window.editor.ready || window.editor.error), "the editor's start",
                    60000);
      await waitFor(page, () => document.querySelector("#opening"), "the opening, asking for the games", 20000);
      await page.click("#op-skip");
      await waitFor(page, () => document.querySelector("#ez-welcome"), "the welcome", 20000);
      const welcome = await page.evaluate(() => document.querySelector("#ez-welcome h2").textContent.trim());
      if (welcome !== "Welcome to MadMoonMaker") fail(`the welcome says "${welcome}"`);
      await page.keyboard.press("Escape");
      await waitFor(page, () => !document.querySelector("#ez-welcome"), "the welcome put away", 5000);
      await page.click("#ez-help-btn");
      await waitFor(page, (v) => {
        const f = document.querySelector(".ez-help-foot");
        return f && f.dataset.about === v;
      }, "Help's footer with the version", 10000, about.version);
      const foot = await page.evaluate(() => ({ words: document.querySelector(".ez-help-app").textContent.trim(),
        manual: document.querySelector("#ez-manual").href, title: document.title }));
      if (foot.words !== `${about.name} ${about.version}`) fail(`Help's footer says "${foot.words}"`);
      if (!/MadMoonMaker$/.test(foot.title)) fail(`the editor's title is "${foot.title}"`);
      const r = await fetch(foot.manual);
      if (r.status !== 200 || !(await r.text()).includes("<h1>The manual</h1>")) {
        fail(`Help's manual link, ${foot.manual}: ${r.status}`);
      }
      if (page.errors.length) fail(`the editor: ${page.errors.join("; ")}`);
      lines.push(`  the editor: "${foot.title}", "${welcome}", Help's footer "${foot.words}" and its manual ` +
                 `(${foot.manual.slice(origin.length)}) there`);
      await first.close();
    }

    // 7. A phone's width: no page scrolls sideways; and the screenshots
    {
      const phone = await browser.newContext({ viewport: { width: 375, height: 760 }, deviceScaleFactor: 2 });
      await phone.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, (route) => route.abort());
      const wide = [];
      for (const p of ["index.html", "manual/index.html", "manual/first-dungeon.html", "manual/testing.html",
                       "licenses/index.html"]) {
        const page = await phone.newPage();
        await page.goto(site + p);
        await waitFor(page, () => window.site && window.site.art !== "drawing", p + ": its pictures", 30000);
        const w = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
        if (w[0] > w[1]) wide.push(`${p} (${w[0]} wide in ${w[1]})`);
        if (shots && p === "index.html") {
          await page.screenshot({ path: path.join(shots, "front-phone.png"), fullPage: true });
        }
        if (shots && p === "manual/first-dungeon.html") {
          await page.screenshot({ path: path.join(shots, "manual-phone.png"), fullPage: true });
        }
        await page.close();
      }
      await phone.close();
      if (wide.length) fail(`at a phone's width, scrolled sideways: ${wide.join(", ")}`);
      lines.push("  at a phone's width (375 px): the front page, the manual's and the licenses with no sideways " +
                 "scroll");
      if (shots) {
        const page = await context.newPage();
        await page.setViewportSize({ width: 1280, height: 900 });
        for (const scheme of ["light", "dark"]) {
          await page.emulateMedia({ colorScheme: scheme });
          await page.goto(site + "manual/first-dungeon.html");
          await waitFor(page, () => window.site && window.site.art === "drawn", "the manual's pictures", 30000);
          await page.screenshot({ path: path.join(shots, `manual-${scheme}.png`) });
        }
        await page.close();
        lines.push(`  screenshots: ${shots}`);
      }
    }
    await context.close();
  } finally {
    await browser.close();
    server.close();
  }
  console.log(`MadMoonMaker ${about.version}'s site (headless Chromium, served as GitHub Pages serves ${BASE}):`);
  for (const line of lines) console.log(line);
  if (failures.length) {
    for (const f of failures) console.error("FAIL: " + f);
    process.exit(1);
  }
  console.log("The site: every page opens with no error, every link inside it resolves, the manual's pages link to " +
              "each other, and Open the maker reaches the editor");
}

main().catch((e) => {
  console.error("FAIL: " + e.message);
  process.exit(1);
});
