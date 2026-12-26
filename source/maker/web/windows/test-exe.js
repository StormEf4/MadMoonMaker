// MadMoonMaker.exe, run by Mono where there's no Windows (maker/README.md, "The Windows app"): built with a site in it and
// without, every kind of page and file it gives, that it takes its own address back from another build of it and leaves a
// stranger's alone, the editor opened in a browser, and that it ends once the last page is closed. Its window, its icon by
// the clock and the browser it picks are Windows' own, tried by hand.
//
//   node maker/web/windows/test-exe.js --site maker/web/dist-site     (make-site.py's folder; port 8642 has to be free)
const { spawn, execFileSync } = require("child_process");
const fs = require("fs");
const http = require("http");
const os = require("os");
const path = require("path");
const { chromium } = require("playwright");

const site = path.resolve(process.argv[process.argv.indexOf("--site") + 1]);
const work = fs.mkdtempSync(path.join(os.tmpdir(), "maker-exe-"));
const PORT = 8642;
const sleep = (ms) => new Promise((ok) => setTimeout(ok, ms));
const check = (ok, what) => {
  if (!ok) throw new Error(what);
};
const running = [];

function build(out, ...args) {
  execFileSync("python3", [path.join(__dirname, "make-exe.py"), "--out", out, ...args], { stdio: "inherit" });
  return out;
}

// One started, once it says its address: {address, ended (null while it runs)}
function start(exe) {
  const app = spawn("mono", [exe, "--serve"], { stdio: ["ignore", "pipe", "inherit"] });
  const it = { address: null, ended: null, stop: () => app.kill() };
  running.push(it);
  const over = new Promise((ok) => app.on("exit", (code) => ok((it.ended = code))));
  const said = new Promise((ok) => app.stdout.once("data", (d) => ok((it.address = String(d).trim()))));
  return Promise.race([said, over, sleep(15000)]).then(() => it);
}

function get(at, headers = {}) {
  return new Promise((ok, no) => http.get({ host: "localhost", port: PORT, path: at, headers }, (r) => {
    const all = [];
    r.on("data", (d) => all.push(d));
    r.on("end", () => ok({ status: r.statusCode, type: r.headers["content-type"], to: r.headers.location,
                           data: Buffer.concat(all) }));
  }).on("error", no));
}

async function until(what, ready, ms) {
  for (const end = Date.now() + ms; Date.now() < end; await sleep(100)) if (ready()) return;
  throw new Error(what);
}

async function files(exe) {
  const app = await start(exe);
  check(app.address === `http://localhost:${PORT}/`, `its address: ${app.address}`);
  for (const [at, type] of [["/", "text/html"], ["/editor/", "text/html"], ["/editor/index.html", "text/html"],
                            ["/version.json", "application/json"], ["/editor/src/main.js", "text/javascript"],
                            ["/runtime.bps", "application/octet-stream"], ["/makerkit.zip", "application/zip"]]) {
    const r = await get(at), whole = fs.readFileSync(path.join(site, at.endsWith("/") ? at + "index.html" : at));
    check(r.status === 200 && r.type.startsWith(type) && r.data.subarray(0, whole.length).equals(whole), `${at}: ${r.status}`);
    check(r.data.length === whole.length || type === "text/html", `${at}: more than the file`);
  }
  check((await get("/editor")).to === "/editor/", "a folder with no slash after it");
  for (const at of ["/nothing.html", "/%2e%2e/MadMoonMaker.exe", "/..%2fMadMoonMaker.exe"]) {
    check((await get(at)).status === 404, `${at} is there`);
  }
  check((await get("/app/quit")).status === 404 && app.ended === null, "a page could end it");
  return app;
}

async function main() {
  const whole = build(path.join(work, "whole", "MadMoonMaker.exe"), "--site", site);
  const beside = build(path.join(work, "beside", "MadMoonMaker.exe"));
  fs.cpSync(site, path.join(work, "beside", "site"), { recursive: true });
  const first = await files(whole);
  const again = await start(whole);
  check(again.ended === 0 && !again.address && first.ended === null, "opened twice, it ran twice");
  const other = await files(beside);  // (another build: it asks the first to go, and has the address)
  await until("the first build stayed", () => first.ended !== null, 5000);
  other.stop();
  await until("it wouldn't stop", () => other.ended !== null || !running.length, 5000).catch(() => {});

  const stranger = http.createServer((q, a) => a.end("something else")).listen(PORT, "localhost");
  await sleep(300);
  const beyond = await start(whole);
  check(/:86[45]\d\/$/.test(beyond.address) && beyond.address !== `http://localhost:${PORT}/`, "on a stranger's address");
  beyond.stop();
  stranger.close();
  await sleep(300);

  const app = await start(whole), browser = await chromium.launch(), page = await browser.newPage(), bad = [];
  page.on("pageerror", (e) => bad.push(String(e)));
  await page.goto(app.address + "editor/index.html");
  await page.waitForFunction(() => document.body.innerText.includes("Your copies of the games"), null, { timeout: 20000 });
  check(!bad.length, `the editor: ${bad}`);
  await sleep(9000);
  check(app.ended === null, "it ended with the editor open");
  await page.goto("about:blank");
  await until("it stayed with its last page closed", () => app.ended !== null, 14000);
  check(app.ended === 0, `it ended with ${app.ended}`);
  await browser.close();
  console.log("MadMoonMaker.exe: ok");
}

main().catch((e) => {
  console.error("MadMoonMaker.exe:", e.message);
  process.exitCode = 1;
}).finally(() => {
  running.forEach((r) => r.stop());
  fs.rmSync(work, { recursive: true });
  process.exit();
});
