// The browser patcher's Python entry under real Pyodide (check.yml): the page tools/test_fill.py --write-case built
// from tools/templates/patcher/mm-mod-patcher.html, its page-glue and its embedded patcher run by the npm package of
// the very Pyodide version the page pins, on the case's made-up files (a .bps and three ROMs in other byte orders,
// one zipped), as the page passes them: the game it makes must be the command line's, byte for byte (its sha1 in the
// case's expected.txt). Numbers and names only.
//
// Usage: node tools/test_fill_page.js CASE_DIR PYODIDE_PACKAGE_DIR
"use strict";
const fs = require("fs");
const path = require("path");
const crypto = require("crypto");

function fail(message) {
  console.error("error: " + message);
  process.exit(1);
}

function between(text, start, end) {
  const i = text.indexOf(start);
  if (i < 0) fail("the page has no " + start);
  const j = text.indexOf(end, i + start.length);
  return text.slice(i + start.length, j);
}

async function main() {
  const [caseDir, pkgDir] = process.argv.slice(2);
  if (!caseDir || !pkgDir) fail("usage: node tools/test_fill_page.js CASE_DIR PYODIDE_PACKAGE_DIR");
  const page = fs.readFileSync(path.join(caseDir, "mm-mod-patcher.html"), "utf8");
  const pinned = /const PYODIDE_VERSION = "([^"]+)"/.exec(page);
  if (!pinned) fail("the page names no PYODIDE_VERSION");
  const pkg = JSON.parse(fs.readFileSync(path.join(pkgDir, "package.json"), "utf8"));
  if (pkg.version !== pinned[1]) fail("the page pins Pyodide " + pinned[1] + ", this package is " + pkg.version);
  if (page.indexOf("cdn.jsdelivr.net/npm/pyodide@" + pinned[1] + "/pyodide.js") < 0) {
    fail("the page's script isn't Pyodide " + pinned[1] + "'s");
  }
  const glue = between(page, '<script type="text/x-python" id="page-glue">', "</script>");
  const b64 = between(page, '<script type="text/plain" id="patcher-py">', "</script>").trim();
  const source = Buffer.from(b64, "base64").toString("utf8");
  if (source.indexOf("FORMAT_VERSION") < 0) fail("the page holds no patcher (still the template?)");

  const { loadPyodide } = require(path.resolve(pkgDir));
  const py = await loadPyodide();
  py.runPython(glue);
  const format = py.globals.get("load_patcher")(source);

  const dir = path.join(caseDir, "files");
  const items = fs.readdirSync(dir).sort().map((name) => [name, new Uint8Array(fs.readFileSync(path.join(dir, name)))]);
  const lines = [];
  for (const [name, data] of items) lines.push(py.globals.get("page_describe")(name, data));
  const proxy = py.globals.get("page_patch")(items);
  const res = proxy.toJs({ dict_converter: Object.fromEntries });
  proxy.destroy();
  if (!res.ok || !res.data) fail("the page's patcher stopped: " + res.log[res.log.length - 1]);
  const sha1 = crypto.createHash("sha1").update(res.data).digest("hex");
  const expected = fs.readFileSync(path.join(caseDir, "expected.txt"), "utf8").trim().split("\n");
  const [wantName, wantSha1] = expected[0].split(" ");
  console.log("== Pyodide " + pkg.version + ", fill table format " + format + ": " + items.length + " files");
  for (const line of lines) console.log("   " + line.split(": not the dump")[0]);
  console.log("== the page made " + res.name + ", " + res.data.length + " bytes, sha1 " + sha1);
  if (res.name !== wantName || sha1 !== wantSha1 || res.sha1 !== sha1) {
    fail("the page's game isn't the command line's (" + wantName + " " + wantSha1 + ")");
  }
  console.log("== the same game as the command line's");
  // The item pool's tick boxes: the first entry unticked (page_pool), the game the command line's with it left out
  if (!res.pool || res.pool.length === 0) fail("the page lists no item pool");
  const poolProxy = py.globals.get("page_pool")([res.pool[0][0]]);
  const pool = poolProxy.toJs({ dict_converter: Object.fromEntries });
  poolProxy.destroy();
  const poolSha1 = pool.ok ? crypto.createHash("sha1").update(pool.data).digest("hex") : "";
  if (!pool.ok || "pool " + poolSha1 !== expected[1]) fail("the page's game without " + res.pool[0][0] + " isn't the "
    + "command line's: " + pool.log[pool.log.length - 1]);
  console.log("== " + res.pool.length + " item pool entries; without the first, the command line's game too");
}

main().catch((e) => fail(String(e)));
