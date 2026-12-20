// Build (EASY.md, "The screen": Build makes the game file and says what to do with it). A dialog: without the maker's
// copy of the game it asks for it first; with things to fix it lists them in plain words (the hints'); else "Making
// your game file..." while makerkit builds, then "Your game file is ready": Save it (the patch, what players share)
// and Save a copy ready to play (the game with the dungeon in it, for an emulator: the maker's alone). Each is saved by
// its own click (a browser holds back a page's second download from one click). And Play it here: test-play
// (src/play/), from the start or from the room on screen.
import { html, useEffect, useState } from "../lib/html.js";
import { checks, useCheck } from "../checks.js";
import { store } from "../store.js";
import { Art } from "../ui/art.js";
import { sfx } from "../ui/sfx.js";
import { build, saveBuiltPatch, saveBuiltRom, useRom } from "../app/rom.js";
import { Dialog } from "./dialog.js";
import { goHint, hintsOf } from "./hints.js";
import { closeDialog, openDialog } from "./state.js";
import { currentRoute } from "../nav.js";
import { openPlay, roomAt } from "../play/index.js";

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

export function BuildDialog() {
  const rom = useRom();
  useCheck();
  const [st, setSt] = useState({ step: "start" });
  const go = async () => {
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
  const title = s === "ready" ? "Your game file is ready" :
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
        key=${i}><button type="button" class=${"ez-hint " + h.level} onClick=${() => {
          closeDialog();
          goHint(h);
        }}><${Art} name=${h.level === "error" ? "ui:hint-error" : "ui:hint-warn"} size=${22} /><span>${h.text}</span>
        </button></li>`)}</ul>
    </div>` : null}
    ${s === "ready" ? html`<div class="ez-ready">
      <div class="ez-choices">
        <button type="button" class="ez-choice ez-primary" id="ez-save-patch" onClick=${() => {
          saveBuiltPatch();
          sfx("place");
        }}>
          <${Art} name="ui:game-file" size=${56} />
          <span class="ez-choice-words"><b>Save it</b><span>${`Your game file, ${name}.bps: what you share. ${
            ""}Players put it on their own copy of the game to play your dungeon.`}</span></span>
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
      <div class="ez-dialog-foot pv-after-build">
        <span class="pv-after-note"><b>Or play it right here</b>In the editor, from the start or from the room you're
          in.</span>
        <button type="button" class="ez-btn" id="ez-build-play-room" disabled=${!roomAt(currentRoute().ptr)}
          onClick=${() => {
            closeDialog();
            openPlay("room");
          }}><${Art} name="play:room" size=${22} />Play this room</button>
        <button type="button" class="ez-btn ez-primary" id="ez-build-play" onClick=${() => {
          closeDialog();
          openPlay("start");
        }}><${Art} name="play:play" size=${20} />Play it here</button>
      </div>
    </div>` : null}
  <//>`;
}
