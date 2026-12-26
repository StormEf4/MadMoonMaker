// The play view (README.md, "Test-play"): over the editor in both modes, the game large in the host page
// (../emulator/play.html, given the test build's ROM by postMessage), and beside it what the live block says (the room
// Link is in), the controls in words, Restart here and Back to editing. Before the game: the check's hints (no play
// while the project has errors), the copy of the game asked for, the build's progress. Classes pv-.
import { html, useEffect, useRef } from "../lib/html.js";
import { isSimple } from "../mode.js";
import { useProject } from "../store.js";
import { Art } from "../ui/art.js";
import { sfx } from "../ui/sfx.js";
import { baseName } from "../app/files.js";
import { goTo } from "../app/bottom.js";
import { chooseRom, skippedKept, useKept, useRom } from "../app/rom.js";
import { manifest } from "../manifest.js";
import { HintButton, hintsOf } from "../easy/hints.js";
import { roomName, sceneTitle } from "../easy/words.js";
import { Dialog } from "../easy/dialog.js";
import { KeysCard } from "./controls.js";
import { ControlsPanel } from "./pad.js";
import { closePlay, liveSpec, play, playAgain, setPlay, usePlay } from "./state.js";

const HOST = new URL("../emulator/play.html", document.baseURI).href;
const arr = (v) => (Array.isArray(v) ? v : []);
const plural = (n, w) => `${n} ${w}${n === 1 ? "" : "s"}`;

let frameWindow = null;  // (the host page's window, while there's one)
const toHost = (msg) => {
  try {
    if (frameWindow) frameWindow.postMessage(msg, location.origin);
  } catch (e) {
    // (its frame is gone)
  }
};

function back() {
  toHost({ type: "stop" });
  sfx("undo");
  closePlay();
}

function restart() {
  toHost({ type: "reset" });
  sfx("pick");
  setPlay({ step: play.step === "stopped" ? "running" : play.step, stopped: null, live: null });
}

// A room of the project by its scene and number, in this mode's words
function roomWords(project, si, ri) {
  const scene = arr(project && project.scenes)[si];
  const room = scene && arr(scene.rooms)[ri];
  if (!room) return null;
  const name = isSimple() ? roomName(room, ri) : room.name || `room ${ri + 1}`;
  return arr(project.scenes).length > 1 ? `${name}, ${sceneTitle(project, si)}` : name;
}

// A scene of the game's, by its number: the first entrance's name ("Termina field")
function gameSceneWords(id) {
  const m = manifest || {};
  const name = Object.keys(m.scenes || {}).find((k) => m.scenes[k] === id);
  const into = name && m.game_scenes && m.game_scenes[name] && arr(m.game_scenes[name].entrances)[0];
  const t = String(into || name || "").replace(/^SCENE_/, "").replace(/_/g, " ").toLowerCase();
  return t ? t[0].toUpperCase() + t.slice(1) : "";
}

// Where Link is, as the live block says it: {kind, text, note}
function whereWords(p, project) {
  const L = p.live;
  if (p.step === "stopped") return { kind: "stopped", text: "The game stopped", note: null };
  if (p.step === "fix" || p.step === "no-copy") return { kind: "waiting", text: "Not playing yet", note: null };
  if (p.step === "building") return { kind: "waiting", text: "Making the game...", note: null };
  if (p.step === "idle" || p.step === "checking") return { kind: "waiting", text: "Looking over your dungeon...",
                                                            note: null };
  if (!L) return { kind: "waiting", text: p.step === "running" ? "The game is starting..." : "Starting the game...",
                   note: null };
  if (!L.magic) {
    return L.none ? { kind: "none", text: "Playing", note: "Where Link is isn't shown: this runtime doesn't say it." } :
      { kind: "waiting", text: "The game is starting...", note: null };
  }
  const hearts = L.health ? plural(L.health, "heart") : null;
  if (L.makerScene <= 3) {
    const words = L.room >= 0 ? roomWords(project, L.makerScene, L.room) : null;
    return { kind: "maker", text: words ? `In ${words}` : "Between rooms", note: hearts };
  }
  const outside = gameSceneWords(L.sceneId);
  return { kind: "game", text: "Outside your dungeon", note: [outside, hearts].filter(Boolean).join(", ") || null };
}

function GameFrame({ seq }) {
  const ref = useRef(null);
  useEffect(() => {
    const frame = ref.current;
    frameWindow = frame.contentWindow;
    const listen = (e) => {
      if (e.source !== frame.contentWindow || e.origin !== location.origin || !e.data) return;
      const m = e.data;
      if (m.type === "ready") {
        const bytes = play.rom;
        if (!bytes) return;
        const buf = bytes.byteOffset === 0 && bytes.byteLength === bytes.buffer.byteLength ? bytes.buffer :
          bytes.slice().buffer;
        frame.contentWindow.postMessage({ type: "rom", bytes: buf, name: baseName() + "-test.z64", live: liveSpec() },
                                        location.origin, [buf]);
        setPlay({ rom: null });  // (handed to the host page: nothing of it kept here)
      } else if (m.type === "started") {
        const first = play.step === "loading";
        setPlay({ step: "running", stopped: null, times: first ? { ...play.times,
          start: performance.now() - play.started } : play.times });
        if (first) frame.focus();
      } else if (m.type === "live") {
        setPlay({ live: m });
      } else if (m.type === "stopped" && m.reason !== "stop") {
        setPlay({ step: "stopped", stopped: m });
        sfx("hint");
      }
    };
    window.addEventListener("message", listen);
    return () => {
      window.removeEventListener("message", listen);
      if (frameWindow === frame.contentWindow) frameWindow = null;
    };
  }, [seq]);
  return html`<iframe ref=${ref} class="pv-game" id="pv-game" src=${HOST} title="The game"
    allow="autoplay; fullscreen; gamepad; screen-wake-lock"></iframe>`;
}

function Making({ step }) {
  const words = step === "building" ? "Putting your dungeon into the game. This takes a few seconds." :
    "Looking over your dungeon first...";
  return html`<div class="pv-card pv-making" data-step=${step}>
    <${Art} name="play:play" size=${56} class="pv-bob" />
    <p>${words}</p>
    <div class="pv-bar" aria-hidden="true"><span></span></div>
  </div>`;
}

function NoCopy() {
  const rom = useRom();
  const input = useRef(null);
  const kept = skippedKept();  // (the opening's Skip left it out)
  return html`<div class="pv-card pv-copy">
    <h2>First, your copy of the game</h2>
    <p>Your dungeon is played on your own copy of Majora's Mask (the US version for the N64), so the maker needs it
      once. It never leaves this computer.</p>
    ${rom.state === "bad" ? html`<p class="pv-bad">${rom.error}</p>` : null}
    <button type="button" class="pv-btn pv-primary" id="pv-choose-copy" disabled=${rom.state === "checking"}
      onClick=${() => (kept ? useKept().then(playAgain) : input.current && input.current.click())}>${rom.state ===
      "checking" ? "Checking it..." : kept ? "Use the copy kept here" : "Choose your copy of the game"}</button>
    <input ref=${input} type="file" hidden accept=".z64,.n64,.v64,.rom,.bin" onChange=${async (e) => {
      const f = e.currentTarget.files[0];
      e.currentTarget.value = "";
      const res = await chooseRom(f, { say: false });
      if (res && res.ok) playAgain();
    }} />
  </div>`;
}

function Fix({ p, project }) {
  const simple = isSimple();
  const hints = simple ? hintsOf({ diagnostics: p.problems }, project) : [];
  const rows = simple ? hints.map((h, i) => html`<li key=${i}><${HintButton} h=${h} onGo=${back} cls="pv-hint" />
      </li>`) :
    p.problems.map((d, i) => html`<li key=${i}><button type="button" class=${"pv-hint " + d.level} data-path=${d.path}
      onClick=${() => {
        back();
        goTo(d.path);
      }}><span>${d.message}</span><small>${d.path || "the project"}</small></button></li>`);
  const one = rows.length === 1;
  return html`<div class="pv-card pv-fix">
    <h2>${rows.length ? (one ? "One thing to fix first" : "A few things to fix first") : "It can't be played yet"}</h2>
    <p>${rows.length ? `Your dungeon can't be played yet. Fix ${one ? "this" : "these"}, then press Play again:` :
      "Something stopped the game being made: " + (p.error || "it isn't known what")}</p>
    ${rows.length ? html`<ul class="pv-fix-list">${rows}</ul>` : null}
  </div>`;
}

function Stopped({ p }) {
  const s = p.stopped || {};
  const why = s.reason === "failed" ? `The emulator couldn't run it: ${s.message || "it didn't start"}. It needs a ` +
    "browser with WebGL 2." : "Nothing has moved for a few seconds: the game may have crashed in this room. Restart " +
    "here to try again, or go back and look at what's in the room.";
  return html`<div class="pv-over"><div class="pv-card pv-stopped">
    <${Art} name="play:stopped" size=${48} />
    <h2>The game stopped</h2>
    <p>${why}</p>
    <div class="pv-actions">
      <button type="button" class="pv-btn pv-primary" id="pv-stopped-restart" onClick=${restart}>
        <${Art} name="play:restart" size=${22} />Restart here</button>
      <button type="button" class="pv-btn" id="pv-stopped-back" onClick=${back}>
        <${Art} name="play:back" size=${22} />Back to editing</button>
    </div>
  </div></div>`;
}

// The controls' panel, over the game (which waits while it's open)
function ChangeControls() {
  useEffect(() => {
    const keys = (e) => {
      if (e.key === "Escape" && !document.querySelector(".pc[data-asking]")) setPlay({ controls: false });
    };
    toHost({ type: "pause" });
    window.addEventListener("keydown", keys, true);  // (the dialog's own hears none: hold, below)
    return () => {
      window.removeEventListener("keydown", keys, true);
      toHost({ type: "resume" });
      setTimeout(() => {  // (after the dialog has given the focus back to the button that opened it)
        const frame = document.getElementById("pv-game");
        if (frame) frame.focus();
      }, 0);
    };
  }, []);
  return html`<${Dialog} id="pc-dialog" title="Controls" wide onClose=${() => setPlay({ controls: false })}>
    <${ControlsPanel} />
  <//>`;
}

function PlayView() {
  const p = usePlay();
  const project = useProject();
  const steps = p.step === "loading" || p.step === "running" || p.step === "stopped";
  const from = p.target ? roomWords(project, p.target.si, p.target.ri) : null;
  const title = p.target ? `Playing ${from || "this room"}` : "Playing from the start";
  const starts = !steps ? null : p.test ? (p.target ? `Link starts in ${from}` : "Link starts where your dungeon begins") :
    "This runtime starts the game at its title screen";
  const where = whereWords(p, project);
  // (a click beside the game, on no button: the keys are the game's again)
  const refocus = (e) => {
    const frame = e.currentTarget.querySelector("#pv-game");
    if (frame && p.step === "running" && !p.controls && !e.target.closest("button, a, input, select")) frame.focus();
  };
  return html`<div class="pv" id="pv" data-state=${p.step} role="dialog" aria-modal="true" aria-label=${title}
    onClick=${refocus}>
    <header class="pv-top">
      <button type="button" class="pv-btn" id="pv-back" onClick=${back}><${Art} name="play:back" size=${24} />
        Back to editing</button>
      <div class="pv-title"><b>${title}</b>${starts ? html`<span>${starts}</span>` : null}</div>
      <button type="button" class="pv-btn" id="pv-restart" disabled=${p.step !== "running" && p.step !== "stopped"}
        onClick=${restart} title="The game starts again, here"><${Art} name="play:restart" size=${24} />Restart here
        </button>
    </header>
    <div class="pv-main">
      <div class="pv-stage">
        ${steps ? html`<div class="pv-screen">
          <${GameFrame} seq=${p.seq} />
          ${p.step === "loading" ? html`<div class="pv-over pv-loading"><p>Starting the game...</p></div>` : null}
          ${p.step === "stopped" ? html`<${Stopped} p=${p} />` : null}
        </div>` : null}
        ${p.step === "idle" || p.step === "checking" || p.step === "building" ? html`<${Making} step=${p.step} />` : null}
        ${p.step === "no-copy" ? html`<${NoCopy} />` : null}
        ${p.step === "fix" ? html`<${Fix} p=${p} project=${project} />` : null}
      </div>
      <aside class="pv-side">
        <section class=${"pv-side-card pv-live " + where.kind} id="pv-live" data-live=${where.kind}
          data-scene=${p.live && p.live.magic ? p.live.makerScene : null}
          data-room=${p.live && p.live.magic ? p.live.room : null} aria-live="polite">
          <b>${where.text}</b>${where.note ? html`<span>${where.note}</span>` : null}
        </section>
        <${KeysCard} cls="pv-side-card" btn="pv-btn" onChange=${() => setPlay({ controls: true })} />
        <p class="pv-note">A test of your dungeon: nothing of this game is kept. Back to editing ends it.</p>
      </aside>
    </div>
    ${p.controls ? html`<${ChangeControls} />` : null}
  </div>`;
}

// While it's open, the editor behind it hears no keys (a Delete or an arrow mustn't change the room under the game, nor
// Ctrl+Z undo in it). Its own buttons still take Enter and Space: those are their default actions
function hold(e) {
  e.stopPropagation();
}

export function PlayLayer() {
  const p = usePlay();
  useEffect(() => {
    if (!p.open) return undefined;
    window.addEventListener("keydown", hold, true);
    window.addEventListener("keyup", hold, true);
    return () => {
      window.removeEventListener("keydown", hold, true);
      window.removeEventListener("keyup", hold, true);
    };
  }, [p.open]);
  return p.open ? html`<${PlayView} />` : null;
}
