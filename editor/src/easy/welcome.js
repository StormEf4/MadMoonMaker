// The welcome (EASY.md, "The rules": a guided start), on a first visit and from New: step 1, the maker's copy of the
// game (what it's for in a sentence, that it never leaves this computer, its button, and "Later"); step 2, what to
// make: first the tour (tour.js: a blank dungeon made step by step), then a blank dungeon, or one of the examples, each
// a card with a drawing of a room of it (its first, or the one its entry names), a plain title and a line (the
// editor's own words for the samples, not their files'), the finished dungeon first, or a file opened. The menu's
// "Your copy of the game" is step 1 on its own, with the copy kept or forgotten.
import { html, useEffect, useState } from "../lib/html.js";
import { files, newProject, openFile, restore, samples, snapshot } from "../app/files.js";
import { blankProject } from "../app/outline.js";
import { chooseRom, forgetRom, useRom } from "../app/rom.js";
import { Art } from "../ui/art.js";
import { sfx } from "../ui/sfx.js";
import { toast } from "../ui/index.js";
import { Dialog } from "./dialog.js";
import { RoomPic } from "./roompic.js";
import { closeDialog, openDialog, useEasy } from "./state.js";
import { startTour } from "./tour.js";

// The samples in the editor's words: the order they're offered in, a title and a line each, and the room its card draws
// when it isn't the first
export const EXAMPLES = {
  "lantern.json": { title: "A finished dungeon to play", line: "The Lantern Keep, start to end: keys, switches, a " +
                    "fire rod and a boss.", room: "hall" },
  "rooms.json": { title: "A keep of six rooms", line: "Floors at many heights, stairs, a pit, a pool and every kind " +
                  "of door." },
  "puzzles.json": { title: "A puzzle dungeon", line: "Switches, chests, torches, a push block, and keys for locked " +
                    "doors." },
  "boss.json": { title: "A boss fight", line: "A keep with an arena, and a boss with two stages of attacks." },
  "people.json": { title: "A town square", line: "People who talk, give gifts, keep their hours and run a shop." },
  "items.json": { title: "A hall of treasures", line: "New items to find: a berry, a key, a wand, a fire rod and " +
                  "two masks." },
  "core.json": { title: "Two little places", line: "Rooms joined by a door, a few things to find and a way out." },
};
const ORDER = Object.keys(EXAMPLES);

const firstRooms = new Map();  // file -> {room, scene} (read once)
async function firstRoom(file) {
  if (firstRooms.has(file)) return firstRooms.get(file);
  let out = null;
  try {
    const r = await fetch(new URL("../samples/" + file, document.baseURI));
    const p = await r.json();
    const scene = p.scenes[0];
    const named = EXAMPLES[file] && EXAMPLES[file].room;
    out = { room: scene.rooms.find((x) => x.name === named) || scene.rooms[0], scene };
  } catch (e) {
    out = null;
  }
  firstRooms.set(file, out);
  return out;
}

// The project put away by New, Open or an example: offered back by a toast's Undo (nothing asks "are you sure?")
export async function replaceWith(fn) {
  const snap = snapshot();
  const worth = files.dirty || !!snap.name;
  const ok = await fn();
  if (ok === false || ok === "picker") return;
  sfx("open");
  if (worth) toast("Your last project is put away.", { ms: 9000, action: { label: "Undo", fn: () => {
    restore(snap);
    sfx("undo");
  } } });
}

export const startBlank = () => replaceWith(() => newProject(null, { ask: false }));
export const startExample = (file) => replaceWith(() => newProject(file, { ask: false }));
export const openAFile = () => openFile({ ask: false });

const pickCopy = () => document.getElementById("rom-file") && document.getElementById("rom-file").click();

// Step 1: the copy of the game
function CopyStep({ onLater, laterLabel = "Later" }) {
  const rom = useRom();
  return html`<div class="ez-copy" data-rom=${rom.state}>
    <${Art} name="ui:copy" size=${72} class="ez-copy-art" />
    <div class="ez-copy-words">
      <p class="ez-lead">MadMoonMaker builds your dungeon into your own copy of Majora's Mask (the N64 game, US
        version), so it needs that copy once.</p>
      <p>It never leaves this computer: it's kept in this browser for next time.</p>
      <div class="ez-actions">
        <button type="button" class="ez-btn ez-primary" id="ez-choose-copy" disabled=${rom.state === "checking"}
          onClick=${pickCopy}>${rom.state === "checking" ? "Checking it..." : rom.state === "ok" ?
            "Choose another copy" : "Choose your copy of the game"}</button>
        ${onLater ? html`<button type="button" class="ez-link" id="ez-later" onClick=${onLater}>${laterLabel}</button>` :
          null}
      </div>
      ${rom.state === "bad" ? html`<p class="ez-say bad" role="alert">That file isn't Majora's Mask for the N64 (the
        US version). Choose another: a .z64 file of the whole game.</p>` : null}
      ${rom.state === "ok" ? html`<p class="ez-say good"><${Art} name="ui:hint-ok" size=${20} /> Ready: your copy of
        the game is here.</p>` : null}
    </div>
  </div>`;
}

function Card({ file, onPick }) {
  const [pic, setPic] = useState(firstRooms.get(file) || null);
  useEffect(() => {
    let live = true;
    firstRoom(file).then((x) => live && setPic(x));
    return () => {
      live = false;
    };
  }, [file]);
  const e = EXAMPLES[file] || { title: file.replace(/\.json$/, ""), line: "" };
  return html`<button type="button" class="ez-card" data-example=${file} onClick=${() => onPick(file)}>
    <span class="ez-card-pic">${pic ? html`<${RoomPic} room=${pic.room} scene=${pic.scene} width=${196}
      height=${104} />` : html`<span class="ez-card-wait" />`}</span>
    <b>${e.title}</b><span>${e.line}</span>
  </button>`;
}

const BLANK = blankProject();

// Step 2: what to make. The tour first (a blank dungeon made in seven steps), then a blank dungeon, the examples, a file
function Chooser({ onDone }) {
  const [list, setList] = useState(null);
  useEffect(() => {
    samples().then((s) => setList(s.map((x) => x.file)));
  }, []);
  const files = list ? [...ORDER.filter((f) => list.includes(f)), ...list.filter((f) => !ORDER.includes(f))] : [];
  return html`<div class="ez-chooser">
    <button type="button" class="ez-tour-start" id="ez-take-tour" onClick=${async () => {
      onDone();
      await startTour();
    }}>
      <span class="ez-tour-pic"><${Art} name="tour:start" size=${60} /></span>
      <span class="ez-tour-words"><b>Take the tour</b><span>Make your first dungeon in seven short steps: a room, a key
        in a chest, a locked door, an enemy, and your game file. About 5 minutes.</span></span>
      <span class="ez-tour-go">Start</span>
    </button>
    <p class="ez-or">Or start on your own:</p>
    <div class="ez-cards">
      <button type="button" class="ez-card blank" data-example="blank" onClick=${async () => {
        onDone();
        await startBlank();
      }}>
        <span class="ez-card-pic"><${RoomPic} room=${BLANK.scenes[0].rooms[0]} scene=${BLANK.scenes[0]} width=${196}
          height=${104} /></span>
        <b>A blank dungeon</b><span>One empty room to start from: you make the rest.</span>
      </button>
      ${files.map((f) => html`<${Card} key=${f} file=${f} onPick=${async (file) => {
        onDone();
        await startExample(file);
      }} />`)}
    </div>
    <div class="ez-open-row">
      <button type="button" class="ez-btn" id="ez-open-file" onClick=${() => {
        onDone();
        replaceWith(() => openAFile());
      }}><${Art} name="ui:open" size=${22} /> Open a file</button>
      <span>A project you saved before.</span>
    </div>
  </div>`;
}

export function Welcome() {
  const e = useEasy();
  const rom = useRom();
  const [step, setStep] = useState(e.opts.step || (rom.state === "ok" ? 2 : 1));
  useEffect(() => {  // (the copy chosen, or the one kept found: on to what to make)
    if (step === 1 && rom.state === "ok") {
      const t = setTimeout(() => setStep(2), 650);
      return () => clearTimeout(t);
    }
    return undefined;
  }, [rom.state, step]);
  const title = e.opts.title || "Welcome to MadMoonMaker";
  return html`<${Dialog} id="ez-welcome" title=${title} onClose=${closeDialog} wide class="ez-welcome">
    <ol class="ez-steps" aria-label="the steps">
      <li class=${step === 1 ? "on" : rom.state === "ok" ? "done" : ""}><button type="button"
        onClick=${() => setStep(1)}><span class="ez-step-n">${rom.state === "ok" ? html`<${Art} name="ui:check"
        size=${16} />` : "1"}</span>Your copy of the game</button></li>
      <li class=${step === 2 ? "on" : ""}><button type="button" onClick=${() => setStep(2)}><span
        class="ez-step-n">2</span>What will you make?</button></li>
    </ol>
    ${step === 1 ? html`<${CopyStep} onLater=${() => setStep(2)} laterLabel=${rom.state === "ok" ? "Next" :
      "Later"} />` : html`<${Chooser} onDone=${closeDialog} />`}
  <//>`;
}

// The menu's "Your copy of the game": chosen, kept or forgotten (and Build again, where Build asked for it)
export function CopyDialog() {
  const e = useEasy();
  const rom = useRom();
  useEffect(() => {
    if (rom.state === "ok" && e.opts.then === "build") {
      const t = setTimeout(() => openDialog("build"), 600);
      return () => clearTimeout(t);
    }
    return undefined;
  }, [rom.state]);
  return html`<${Dialog} id="ez-copy" title="Your copy of the game" onClose=${closeDialog} class="ez-copy-dialog">
    <${CopyStep} />
    ${rom.state === "ok" ? html`<p class="ez-forget"><button type="button" class="ez-link" onClick=${() => {
      forgetRom();
      sfx("erase");
    }}>Forget it in this browser</button></p>` : null}
  <//>`;
}

// The hidden file pickers the frame keeps (#rom-file, #open-file: the same ids as advanced mode's top bar)
export function Pickers({ onOpen }) {
  return html`<input type="file" id="rom-file" hidden accept=".z64,.n64,.v64,.rom,.bin" onChange=${(ev) => {
      chooseRom(ev.currentTarget.files[0], { say: false });
      ev.currentTarget.value = "";
    }} />
    <input type="file" id="open-file" hidden accept=".json,application/json" onChange=${(ev) => {
      onOpen(ev.currentTarget.files[0]);
      ev.currentTarget.value = "";
    }} />`;
}
