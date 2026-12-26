// The player's page (index.html): their copy of the game, a dungeon's .bps, then Play here or Save a copy ready to
// play. A dungeon with things of Ocarina of Time's asks for their copy of that one too, and puts them in from it
// (fill.js); without it the dungeon plays with a crystal in each one's place, and the page says so. From the maker's Build, "Try it as a friend would" opens it as play/?try=TOKEN with the game file just built
// already in: the editor puts it in the browser's store (idb "try": {token, name, bytes}), and the page takes it once
// the token matches (a few tries while the editor's write lands), as though the player had chosen it.
// Everything runs in this page: the copy is checked (rom.js's plainRom), the patch applied (applyBps) and the game
// played in the emulator's host page (../emulator/play.html: the same postMessage contract as the editor's play view,
// with no live block). The copy is kept in this browser (the editor's own store: chosen once, for both). Classes pp-.
//
// window.playerPage is what the tests read: its state.
import { html, render, useEffect, useReducer, useRef } from "../editor/src/lib/html.js";
import { idbDelete, idbGet, idbSet } from "../editor/src/lib/idb.js";
import { Art } from "../editor/src/ui/art.js";
import "../editor/src/easy/art.js";
import "../editor/src/play/art.js";
import { KeysCard } from "../editor/src/play/controls.js";
import { ControlsPanel } from "../editor/src/play/pad.js";
import { OOT_SHA1, countOf, fillTable, filled, looksOot, plainOot } from "./fill.js";
import { PLAIN_SHA1, RomError, applyBps, bpsHead, plainRom } from "./rom.js";

const HOST = new URL("../emulator/play.html", location.href).href;

// copy / dungeon / ocarina / game: {state: "none" | "checking" | "ok" | "bad", name, error, bytes}; made: the dungeon's
// game as its file makes it, and table: what it takes from the player's own games (fill.js), or null; playing: whether the game
// is on
const S = {
  copy: { state: "none", name: "", error: null, bytes: null, kept: false },
  ocarina: { state: "none", name: "", error: null, bytes: null, kept: false },
  made: null,
  table: null,
  dungeon: { state: "none", name: "", error: null, bytes: null },
  game: { state: "none", error: null, bytes: null, ms: 0 },
  playing: false,
  run: { state: "none", message: "" },  // the game in the host page: none, loading, running, stopped
  controls: false,  // the controls' panel, over the game
};
window.playerPage = S;
const subs = new Set();
const emit = () => subs.forEach((f) => f());
function useS() {
  const [, force] = useReducer((n) => n + 1, 0);
  useEffect(() => {
    subs.add(force);
    return () => subs.delete(force);
  }, []);
  return S;
}

const why = (e) => (e instanceof RomError ? e.message : "it couldn't be read: " + (e && e.message ? e.message : e));
const stem = (name) => String(name || "dungeon").replace(/\.[^.]*$/, "").replace(/[^\w\-. ]+/g, "") || "dungeon";
const mb = (n) => (n / 1048576).toFixed(n < 10485760 ? 1 : 0) + " MB";

// Nothing made yet of what's been chosen
function unmake() {
  S.made = S.table = null;
  S.game = { state: "none", error: null, bytes: null, ms: 0 };
}

async function takeCopy(bytes, name, { keep = true, kept = false } = {}) {
  S.copy = { state: "checking", name, error: null, bytes: null, kept };
  unmake();
  emit();
  try {
    const plain = await plainRom(bytes);
    S.copy = { state: "ok", name, error: null, bytes: plain, kept };
    if (keep) await idbSet("rom", { name, sha1: PLAIN_SHA1, bytes }).catch(() => {});
  } catch (e) {
    S.copy = { state: "bad", name, error: why(e), bytes: null, kept };
  }
  emit();
  make();
}

async function takeOcarina(bytes, name, { keep = true, kept = false } = {}) {
  S.ocarina = { state: "checking", name, error: null, bytes: null, kept };
  emit();
  try {
    const plain = await plainOot(bytes);
    S.ocarina = { state: "ok", name, error: null, bytes: plain, kept };
    if (keep) await idbSet("oot", { name, sha1: OOT_SHA1, bytes }).catch(() => {});
  } catch (e) {
    S.ocarina = { state: "bad", name, error: why(e), bytes: null, kept };
  }
  emit();
  if (S.table) fill();
}

function takeDungeon(bytes, name, { fromMaker = false } = {}) {
  unmake();
  try {
    bpsHead(bytes);
    S.dungeon = { state: "ok", name, error: null, bytes, fromMaker };
  } catch (e) {
    S.dungeon = { state: "bad", name, error: why(e), bytes: null };
  }
  emit();
  make();
}

// The dungeon's game, once both are in
function make() {
  if (S.copy.state !== "ok" || S.dungeon.state !== "ok" || S.game.state !== "none") return;
  S.game = { state: "checking", error: null, bytes: null, ms: 0 };
  emit();
  setTimeout(() => {  // (after the words "Putting it together" are shown)
    const t = performance.now();
    try {
      S.made = applyBps(S.copy.bytes, S.dungeon.bytes);
      S.table = fillTable(S.made);
    } catch (e) {
      refuse(e);
      return;
    }
    fill(performance.now() - t);
  }, 30);
}

// (the copies are the games they should be, so what's wrong is the dungeon's file: damaged, or for another game)
function refuse(e) {
  S.dungeon = { state: "bad", name: S.dungeon.name, error: why(e), bytes: null };
  unmake();
  emit();
}

// The game to play, from what the dungeon's file made: what's Majora's Mask's own put in from the player's copy, and
// what's Ocarina of Time's, once theirs of it is here
async function fill(before = 0) {
  const { made, table, ocarina } = S;
  const t = performance.now();
  try {
    const bytes = table ? await filled(made, table, { mm: S.copy.bytes, oot: ocarina.bytes }) : made;
    if (S.made !== made) return;  // (another was chosen meanwhile)
    S.game = { state: "ok", error: null, bytes, ms: before + performance.now() - t };
  } catch (e) {
    if (S.made === made) refuse(e);
    return;
  }
  emit();
}

async function readFile(file) {
  return new Uint8Array(await file.arrayBuffer());
}

// A file picked or dropped: a .bps (by its name or its first bytes) is the dungeon, Ocarina of Time its own step's,
// anything else the copy (or, where the third step asked for it, that step's)
async function take(file, asked = "") {
  if (!file) return;
  const bytes = await readFile(file);
  const bps = /\.bps$/i.test(file.name) || (bytes[0] === 0x42 && bytes[1] === 0x50 && bytes[2] === 0x53 && bytes[3] === 0x31);
  if (bps) takeDungeon(bytes, file.name);
  else if (asked === "ocarina" || looksOot(bytes)) await takeOcarina(bytes, file.name);
  else await takeCopy(bytes, file.name);
}

function save() {
  if (!S.game.bytes) return;
  const url = URL.createObjectURL(new Blob([S.game.bytes], { type: "application/octet-stream" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = stem(S.dungeon.name) + ".z64";
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}

function Step({ n, id, art, title, state, children, input }) {
  return html`<li class=${"pp-step " + state} data-step=${id} data-state=${state}>
    <span class="pp-n" aria-hidden="true">${state === "ok" ? html`<${Art} name="ui:check" size=${22} />` : n}</span>
    <${Art} name=${art} size=${48} class="pp-pic" />
    <div class="pp-step-words"><h2>${title}</h2>${children}</div>
    ${input || null}
  </li>`;
}

// A file's button (the input itself hidden: a button the keyboard reaches, which opens it)
function Picker({ id, label, accept, disabled, asked }) {
  const ref = useRef(null);
  return html`<span class="pp-picker"><button type="button" class="pp-btn" disabled=${disabled}
    onClick=${() => ref.current && ref.current.click()}>${label}</button><input ref=${ref} type="file" id=${id} hidden
    accept=${accept} disabled=${disabled} onChange=${(e) => {
      const f = e.currentTarget.files[0];
      e.currentTarget.value = "";
      take(f, asked);
    }} /></span>`;
}

function Steps() {
  const s = useS();
  const c = s.copy;
  const d = s.dungeon;
  const g = s.game;
  const o = s.ocarina;
  const ready = g.state === "ok";
  const many = countOf(s.table, "oot");
  const without = many > 0 && o.state !== "ok";
  const ocarinaWords = o.state === "ok" ? `${o.name}: Ocarina of Time US 1.0${o.kept ? ", kept in this browser from " +
    "before" : ", kept in this browser for next time"}.` : o.state === "checking" ? "Checking it..." :
    o.state === "bad" ? `${o.name}: ${o.error}.` : "This dungeon has things from Ocarina of Time in it. " +
    "Choose your own copy of that game too (the US version, 1.0) to have them all. No copy? Play all the same: " +
    "something stands in for each of its things, and its creatures and bosses stay away.";
  const copyWords = c.state === "ok" ? `${c.name}: Majora's Mask US 1.0${c.kept ? ", kept in this browser from before" :
    ", kept in this browser for next time"}.` : c.state === "checking" ? "Checking it..." : c.state === "bad" ?
    `${c.name}: ${c.error}.` : "Your own Majora's Mask, the US version for the N64 (a .z64, .v64 or .n64 file). It " +
    "never leaves this computer.";
  const dungeonWords = d.state === "ok" ? `${d.name} (${mb(d.bytes.length)})${d.fromMaker ? ", from the maker: just " +
    "as a friend has it once they've chosen it" : ""}.` : d.state === "bad" ? `${d.name}: ${d.error}.` :
    d.state === "checking" ? "Bringing in the game file from the maker..." :
    "The .bps file the dungeon's maker shared: a small file, not a whole game.";
  const gameWords = g.state === "ok" ? `Ready: ${stem(d.name)}, put together in ${(g.ms / 1000).toFixed(1)} s, every ` +
    `checksum checked${without ? ", with crystals for what's Ocarina of Time's" : ""}.` : g.state === "checking" ? "Putting it together..." : g.state === "bad" ? g.error + "." :
    "Once both are here, the dungeon is put into your game, right in this page.";
  return html`<section class="pp-pick">
    <h1>Play a dungeon</h1>
    <p class="pp-lede">Someone made a dungeon with MadMoonMaker and shared its file. Put it on your own copy of the
      game here, then play it in this page, or save it as a ROM for your own emulator. Nothing is uploaded.</p>
    <ol class="pp-steps">
      <${Step} n="1" id="copy" art="ui:copy" title="Your copy of the game" state=${c.state}
        input=${html`<${Picker} id="pp-rom-file" label=${c.state === "ok" ? "Choose another" : "Choose it"}
          accept=".z64,.n64,.v64,.rom,.bin" disabled=${c.state === "checking"} />`}>
        <p class=${c.state === "bad" ? "pp-bad" : ""}>${copyWords}</p><//>
      <${Step} n="2" id="dungeon" art="ui:game-file" title="The dungeon" state=${d.state}
        input=${html`<${Picker} id="pp-bps-file" label=${d.state === "ok" ? "Choose another" : "Choose it"}
          accept=".bps" />`}>
        <p class=${d.state === "bad" ? "pp-bad" : ""}>${dungeonWords}</p><//>
      ${many ? html`<${Step} n="3" id="ocarina" art="ui:copy" title="Your copy of Ocarina of Time" state=${o.state}
        input=${html`<${Picker} id="pp-oot-file" label=${o.state === "ok" ? "Choose another" : "Choose it"}
          accept=".z64,.n64,.v64,.rom,.bin" disabled=${o.state === "checking"} asked="ocarina" />`}>
        <p class=${o.state === "bad" ? "pp-bad" : ""}>${ocarinaWords}</p><//>` : null}
      <${Step} n=${many ? "4" : "3"} id="play" art="play:play" title="Play it" state=${g.state}>
        <p class=${g.state === "bad" ? "pp-bad" : ""}>${gameWords}</p>
        <div class="pp-actions">
          <button type="button" class="pp-btn pp-primary" id="pp-play" disabled=${!ready} onClick=${() => {
            S.playing = true;
            S.run = { state: "loading", message: "" };
            emit();
          }}><${Art} name="play:play" size=${20} />Play here</button>
          <button type="button" class="pp-btn" id="pp-save" disabled=${!ready} onClick=${save}>Save as a
            ROM</button>
        </div>
        ${ready ? html`<p class="pp-small">The ROM is ${stem(d.name)}.z64, for your own emulator or a flash
          cartridge. It's the whole game: keep it to yourself, and share the .bps instead.</p>` : null}
      <//>
    </ol>
    <p class="pp-drop">Or drop the files anywhere on this page.</p>
  </section>`;
}

// The controls, changed over the game, which waits (../editor/src/play/pad.js)
function ChangeControls({ onClose }) {
  useEffect(() => {
    const keys = (e) => {
      if (e.key === "Escape" && !document.querySelector(".pc[data-asking]")) onClose();
    };
    window.addEventListener("keydown", keys, true);
    return () => window.removeEventListener("keydown", keys, true);
  }, []);
  return html`<div class="pp-change" onPointerDown=${(e) => {
      if (e.target === e.currentTarget) onClose();
    }}><section class="pp-card" id="pp-controls" role="dialog" aria-modal="true" aria-label="Controls">
    <header><h2>Controls</h2><button type="button" class="pp-btn" id="pp-controls-done" onClick=${onClose}>Done</button></header>
    <${ControlsPanel} btn="pp-btn" go="pp-go" link="pp-link" />
  </section></div>`;
}

function Game() {
  const s = useS();
  const ref = useRef(null);
  useEffect(() => {
    const frame = ref.current;
    const listen = (e) => {
      if (e.source !== frame.contentWindow || e.origin !== location.origin || !e.data) return;
      const m = e.data;
      if (m.type === "ready") {
        const copy = S.game.bytes.slice();  // (the page keeps its own, to save or play again)
        frame.contentWindow.postMessage({ type: "rom", bytes: copy.buffer, name: stem(S.dungeon.name) + ".z64",
                                          live: null }, location.origin, [copy.buffer]);
      } else if (m.type === "started") {
        S.run = { state: "running", message: "" };
        emit();
        frame.focus();
      } else if (m.type === "stopped" && m.reason !== "stop") {
        S.run = { state: "stopped", message: m.reason === "failed" ? `The emulator couldn't run it: ${m.message}. ` +
          "It needs a browser with WebGL 2." : "Nothing has moved for a few seconds: the game may have crashed." };
        emit();
      }
    };
    window.addEventListener("message", listen);
    return () => window.removeEventListener("message", listen);
  }, []);
  const to = (msg) => ref.current && ref.current.contentWindow && ref.current.contentWindow.postMessage(msg,
                                                                                                   location.origin);
  const stop = () => {
    to({ type: "stop" });
    S.playing = false;
    S.run = { state: "none", message: "" };
    emit();
  };
  const change = (on) => {
    to({ type: on ? "pause" : "resume" });
    S.controls = on;
    emit();
    if (!on && ref.current) ref.current.focus();
  };
  return html`<section class="pp-playing" data-run=${s.run.state}>
    <div class="pp-bar">
      <button type="button" class="pp-btn" id="pp-stop" onClick=${stop}><${Art} name="play:back" size=${20} />Stop
        playing</button>
      <b>${stem(s.dungeon.name)}</b>
      <button type="button" class="pp-btn" id="pp-restart" disabled=${s.run.state === "loading"} onClick=${() => {
        to({ type: "reset" });
        S.run = { state: "running", message: "" };
        emit();
      }}><${Art} name="play:restart" size=${20} />Start again</button>
    </div>
    <div class="pp-play-main">
      <div class="pp-stage"><div class="pp-screen">
        <iframe ref=${ref} id="pp-game" class="pp-game" src=${HOST} title="The game"
          allow="autoplay; fullscreen; gamepad; screen-wake-lock"></iframe>
        ${s.run.state === "loading" ? html`<div class="pp-over pp-quiet"><p>Starting the game...</p></div>` : null}
        ${s.run.state === "stopped" ? html`<div class="pp-over"><div class="pp-card pp-stopped"><h2>The game
          stopped</h2><p>${s.run.message}</p></div></div>` : null}
      </div></div>
      <${KeysCard} cls="pp-card pp-keys" btn="pp-btn" onChange=${() => change(true)} />
    </div>
    ${s.controls ? html`<${ChangeControls} onClose=${() => change(false)} />` : null}
  </section>`;
}

function Page() {
  const s = useS();
  return html`<div class=${"pp" + (s.playing ? " playing" : "")}>
    <header class="pp-top">
      <span class="pp-brand"><${Art} name="play:play" size=${22} />MadMoonMaker</span>
      <span class="pp-where">Play a dungeon</span>
    </header>
    <main class="pp-main">${s.playing ? html`<${Game} />` : html`<${Steps} />`}</main>
    <footer class="pp-foot">MadMoonMaker is a fan-made tool, not Nintendo's. A dungeon needs your own copy of
      Majora's Mask, the US version for the N64${s.table ? ", and yours of Ocarina of Time to have it whole" : ""}: every
      byte of it stays in this browser.</footer>
  </div>`;
}

window.addEventListener("dragover", (e) => {
  e.preventDefault();
  document.body.classList.add("pp-dropping");
});
window.addEventListener("dragleave", (e) => {
  if (!e.relatedTarget) document.body.classList.remove("pp-dropping");
});
window.addEventListener("drop", async (e) => {
  e.preventDefault();
  document.body.classList.remove("pp-dropping");
  if (S.playing) return;
  for (const f of [...(e.dataTransfer ? e.dataTransfer.files : [])]) await take(f);
});

const root = document.getElementById("pp");
root.textContent = "";
render(html`<${Page} />`, root);
idbGet("oot").then((kept) => {
  if (kept && kept.bytes && S.ocarina.state === "none") {
    takeOcarina(kept.bytes, kept.name || "your copy", { keep: false, kept: true });
  }
}, () => {});
idbGet("rom").then((kept) => {
  if (kept && kept.bytes && S.copy.state === "none") takeCopy(kept.bytes, kept.name || "your copy", { keep: false, kept: true });
}, () => {});

// The maker's "Try it as a friend would": its game file, found by the token in the address
const TRY = new URLSearchParams(location.search).get("try");
if (TRY) {
  S.dungeon = { state: "checking", name: "", error: null, bytes: null };
  emit();
  (async () => {
    for (let i = 0; i < 50; i++) {
      const t = await idbGet("try").catch(() => null);
      if (t && t.token === TRY && t.bytes) {
        idbDelete("try").catch(() => {});
        if (S.dungeon.state === "checking") takeDungeon(new Uint8Array(t.bytes), t.name || "dungeon.bps", { fromMaker: true });
        return;
      }
      await new Promise((r) => setTimeout(r, 100));
    }
    if (S.dungeon.state === "checking") {
      S.dungeon = { state: "none", name: "", error: null, bytes: null };
      emit();
    }
  })();
}
