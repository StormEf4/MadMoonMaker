// Build (EASY.md, "The screen": Build makes the game file and says what to do with it). A dialog: without the maker's
// copy of the game it asks for it first; with things to fix it lists them in plain words (the hints', each with Show
// me); else "Making your game file..." while makerkit builds, then "Your game file is ready": Save it (the patch, what
// players share) and Save a copy ready to play (the game with the dungeon in it, for an emulator: the maker's alone).
// Each is saved by its own click (a browser holds back a page's second download from one click). Once the game file is
// saved, the next step: Share it (how a friend plays it, on the site's player's page beside the editor, ../play/),
// with Try it as a friend would (the player's page opened with this game file already in it: handed over in the
// browser's own store, idb "try", by a token in the address) and the page's link to copy. A dungeon with no way in
// from the game's world (no door in Termina) is said first, with a button that adds one and makes the file again.
// Its foot, Or play it right here: test-play (src/play/), this room or from the start, the Play menu's own two.
import { html, useEffect, useState } from "../lib/html.js";
import { idbSet } from "../lib/idb.js";
import { checks, useCheck } from "../checks.js";
import { store, useProject } from "../store.js";
import { Art } from "../ui/art.js";
import { sfx } from "../ui/sfx.js";
import { build, builtPatch, saveBuiltPatch, saveBuiltRom, useRom } from "../app/rom.js";
import { addTerminaDoor, waysIn } from "../map/actions.js";
import { startIndex } from "../wires/parts.js";
import { Dialog } from "./dialog.js";
import { HintButton, hintsOf } from "./hints.js";
import { closeDialog, openDialog } from "./state.js";
import { currentRoute } from "../nav.js";
import { openPlay, roomAt } from "../play/index.js";

// The player's page: the site's Play a dungeon, beside the editor (a relative address, so it's right on the site and
// served from any folder)
export const PLAYER_PAGE = new URL("../play/", document.baseURI).href;

// The player's page opened with the game file just built already in it, as a friend has it once they've chosen it.
// The tab is opened in the click (a browser lets only a click open one), and the page finds the file by its token
export function tryAsPlayer() {
  const patch = builtPatch();
  if (!patch) return false;
  const token = Math.random().toString(36).slice(2, 10) + Date.now().toString(36);
  window.open(`${PLAYER_PAGE}?try=${token}`, "_blank", "noopener");
  idbSet("try", { token, name: patch.name, bytes: patch.bytes, time: Date.now() }).catch(() => {});
  sfx("open");
  return true;
}

// The check of the project as it is now, done: its result
function checkedNow() {
  return new Promise((resolve) => {
    const t = setInterval(() => {
      if (checks.result && checks.project === store.project && !checks.running && !checks.waiting) {
        clearInterval(t);
        resolve(checks.result);
      }
    }, 60);
  });
}

// No way in from the game's world: said before the game file is shared, with the button that adds a door in Termina
// (in Clock Town, where the game begins: the map moves it) and makes the game file again
function WayIn({ onAdded }) {
  const project = useProject();
  if (waysIn(project).length) return null;
  const scenes = Array.isArray(project && project.scenes) ? project.scenes : [];
  const si = Math.max(0, scenes.findIndex((s) => s && Array.isArray(s.spawns) && s.spawns.length));
  if (!scenes[si]) return null;
  return html`<div class="ez-way-in" data-way-in="none" role="note">
    <${Art} name="ui:hint-warn" size=${26} />
    <p><b>A friend can't get in yet.</b> Players start in Clock Town and walk in by a door in Termina: your dungeon
      has none yet.</p>
    <button type="button" class="ez-btn" id="ez-add-way-in" onClick=${() => {
      addTerminaDoor(si, startIndex(project, si));
      sfx("place");
      onAdded();
    }}>Add a door in Termina</button>
  </div>`;
}

// A dungeon with anything of Ocarina of Time's: what a friend sees with that game and without
function NeedsOcarina({ needs }) {
  if (!(needs || []).includes("oot")) return null;
  return html`<div class="ez-needs" data-needs="oot" role="note">
    <${Art} name="group:items/oot" size=${44} />
    <p><b>Your dungeon has things from Ocarina of Time.</b> Your game file holds none of that game, only where they go. A
      friend who has their own copy of it chooses it on the player's page and gets them all; for a friend who hasn't,
      something stands in for each (a violet crystal, a plain wall, another song), and the dungeon plays the same.</p>
  </div>`;
}

// The next step once the game file is saved: how a friend plays it, the player's page, and trying it as they would
function Share({ name }) {
  const [copied, setCopied] = useState(false);
  const copy = () => {
    const clip = navigator.clipboard;
    if (!clip || !clip.writeText) return;
    clip.writeText(PLAYER_PAGE).then(() => {
      setCopied(true);
      sfx("pick");
    }, () => {});
  };
  return html`<section class="ez-share" id="ez-share" aria-label="share it">
    <h3><${Art} name="ui:play-copy" size=${28} />Share it with a friend</h3>
    <p>Send them your game file, <b>${name}.bps</b>. On MadMoonMaker's player's page they choose their own copy of
      the game and your file, and play it right there: nothing to install.</p>
    <div class="ez-share-acts">
      <button type="button" class="ez-btn ez-primary" id="ez-try-player" onClick=${tryAsPlayer}>
        <${Art} name="play:play" size=${20} />Try it as a friend would</button>
      <a class="ez-btn" id="ez-open-player" href=${PLAYER_PAGE} target="_blank" rel="noopener">Open the player's
        page</a>
      <button type="button" class="ez-link" id="ez-copy-player" onClick=${copy} title=${PLAYER_PAGE}>${copied ?
        "The link is copied" : "Copy the link"}</button>
    </div>
  </section>`;
}

export function BuildDialog() {
  const rom = useRom();
  useCheck();
  const [st, setSt] = useState({ step: "start" });
  const [saved, setSaved] = useState(false);
  const go = async () => {
    setSaved(false);
    if (rom.state !== "ok") {
      setSt({ step: "no-copy" });
      return;
    }
    setSt({ step: "checking" });
    const r = await checkedNow();
    const errors = (r.diagnostics || []).filter((d) => d.level === "error");
    if (!r.ok || errors.length) {
      setSt({ step: "fix", hints: hintsOf({ diagnostics: errors.length ? errors : r.diagnostics }, store.project),
              error: r.error });
      sfx("hint");
      return;
    }
    setSt({ step: "building" });
    const res = await build({ download: false });
    if (!res) return;  // (a build already running)
    if (res.ok) {
      setSt({ step: "ready", res });
      sfx("done");
    } else {
      setSt({ step: "fix", hints: hintsOf({ diagnostics: (res.diagnostics || []).filter((d) => d.level === "error") },
                                         store.project), error: res.error });
      sfx("hint");
    }
  };
  useEffect(() => {
    go();
  }, []);
  const close = st.step === "building" ? null : closeDialog;
  const s = st.step;
  const name = rom.last && rom.last.name ? rom.last.name : "your-game";
  const title = s === "ready" ? (saved ? "Your game file is saved" : "Your game file is ready") :
    s === "fix" ? (st.hints && st.hints.length === 1 ? "One thing to fix first" : "A few things to fix first") :
    s === "no-copy" ? "First, your copy of the game" : "Making your game file...";
  return html`<${Dialog} id="ez-build" title=${title} onClose=${close} class=${"ez-build-dialog " + s}>
    ${s === "start" || s === "checking" || s === "building" ? html`<div class="ez-making" data-step=${s}>
      <${Art} name="ui:game-file" size=${64} class="ez-bob" />
      <p>${s === "building" ? "Putting your dungeon into the game. This takes a few seconds." :
        "Looking over your dungeon first..."}</p>
      <div class="ez-bar" aria-hidden="true"><span></span></div>
    </div>` : null}
    ${s === "no-copy" ? html`<div class="ez-copy-ask">
      <${Art} name="ui:copy" size=${64} />
      <p>Your game file is made from your own copy of Majora's Mask, so the maker needs it once. It never leaves this
        computer.</p>
      <div class="ez-actions"><button type="button" class="ez-btn ez-primary" onClick=${() => openDialog("rom",
        { then: "build" })}>Choose your copy of the game</button></div>
    </div>` : null}
    ${s === "fix" ? html`<div class="ez-fix">
      <p>Your game can't be made yet. Fix ${st.hints.length === 1 ? "this" : "these"}, then press Build again:</p>
      <ul class="ez-fix-list">${(st.hints.length ? st.hints : [{ text: "Something stopped the build: " +
        (st.error || "it isn't known what"), level: "error", go: { settings: true } }]).map((h, i) => html`<li
        key=${i}><${HintButton} h=${h} onGo=${closeDialog} /></li>`)}</ul>
    </div>` : null}
    ${s === "ready" ? html`<div class="ez-ready">
      <${WayIn} onAdded=${go} />
      <${NeedsOcarina} needs=${st.res && st.res.needs} />
      <div class="ez-choices">
        <button type="button" class=${"ez-choice ez-primary" + (saved ? " done" : "")} id="ez-save-patch"
          data-saved=${saved ? "1" : null} onClick=${() => {
            saveBuiltPatch();
            setSaved(true);
            sfx("place");
          }}>
          <${Art} name=${saved ? "ui:hint-ok" : "ui:game-file"} size=${56} />
          <span class="ez-choice-words"><b>${saved ? "Saved" : "Save it"}</b><span>${saved ? `Your game file, ${
            name}.bps, is with your downloads. Press again to save it again.` : `Your game file, ${name}.bps: what ` +
            "you share. Players put it on their own copy of the game to play your dungeon."}</span></span>
        </button>
        <button type="button" class="ez-choice" id="ez-save-copy" onClick=${() => {
          saveBuiltRom();
          sfx("place");
        }}>
          <${Art} name="ui:play-copy" size=${56} />
          <span class="ez-choice-words"><b>Save a copy ready to play</b><span>${`The game with your dungeon in it, ${
            name}.z64, to open in an emulator. It's yours alone: never share it, it's the whole game.`}</span></span>
        </button>
      </div>
      ${saved ? html`<${Share} name=${name} />` : null}
      <div class="ez-dialog-foot pv-after-build">
        <span class="pv-after-note"><b>Or play it right here</b><span class="ez-after-sub">In the editor, from the start
          or from the room you're in.</span></span>
        <button type="button" class="ez-btn" id="ez-build-play-room" disabled=${!roomAt(currentRoute().ptr)}
          onClick=${() => {
            closeDialog();
            openPlay("room");
          }}><${Art} name="play:room" size=${22} />Play this room</button>
        <button type="button" class="ez-btn ez-primary" id="ez-build-play" onClick=${() => {
          closeDialog();
          openPlay("start");
        }}><${Art} name="play:play" size=${20} />Play from the start</button>
      </div>
    </div>` : null}
  <//>`;
}
