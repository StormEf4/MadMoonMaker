// The welcome (EASY.md, "The rules": a guided start), on a first visit and from New: step 1, the maker's copy of the
// game (what it's for in a sentence, that it never leaves this computer, its button, and "Later"); step 2, what to
// make: first the tour (tour.js: a blank dungeon made step by step), then a blank dungeon or a file opened, then the
// examples, each a card with a drawing of its dungeon as the map shows it (dungeonpic.js), a plain title and a line
// (the editor's own words for the samples, not their files'), the finished dungeon first and marked so. The menu's
// Examples opens the same dialog with the examples first. The menu's "Your copy of the game" is step 1 on its own,
// with the copy kept or forgotten.
import { html, useEffect, useState } from "../lib/html.js";
import { files, newProject, openFile, restore, samples, snapshot } from "../app/files.js";
import { blankProject } from "../app/outline.js";
import { chooseRom, forgetRom, useRom } from "../app/rom.js";
import { Art } from "../ui/art.js";
import { sfx } from "../ui/sfx.js";
import { toast } from "../ui/index.js";
import { store } from "../store.js";
import { Dialog } from "./dialog.js";
import { DungeonPic } from "./dungeonpic.js";
import { closeDialog, openDialog, useEasy } from "./state.js";
import { startTour } from "./tour.js";

// The samples in the editor's words: the order they're offered in, a title and a line each; `done` marks the finished
// one, a dungeon to play from start to end
export const EXAMPLES = {
  "lantern.json": { title: "The Lantern Keep", line: "A finished dungeon to play from start to end: keys, switches, " +
                    "a fire rod and a boss.", done: true },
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

const firstScenes = new Map();  // file -> its first scene (read once)
async function firstScene(file) {
  if (firstScenes.has(file)) return firstScenes.get(file);
  let out = null;
  try {
    const r = await fetch(new URL("../samples/" + file, document.baseURI));
    const p = await r.json();
    out = p && Array.isArray(p.scenes) && p.scenes[0] ? p.scenes[0] : null;
  } catch (e) {
    out = null;
  }
  firstScenes.set(file, out);
  return out;
}

// A project in words, for the toasts that put one away and bring it back: an example by the title the welcome gives
// it, else its own name (cut short), else its file's
export function projectWords(project, file) {
  if (file && EXAMPLES[file]) return EXAMPLES[file].title;
  const n = project && typeof project.name === "string" ? project.name.trim() : "";
  if (n) return n.length > 40 ? n.slice(0, 38).trimEnd() + "..." : n;
  return file ? file.replace(/\.json$/i, "") : "your last project";
}

// The toast of a project put away (by New, Open, an example or the tour): what happened, in the words of the choice
// that did it, and what Undo brings back; Undo puts it back where it was shown, and says so
export function replacedToast(snap, did) {
  const before = projectWords(snap.project, snap.name);
  return toast(`${did}. Undo to go back to ${before}.`, { ms: 9000, action: { label: "Undo", fn: () => {
    restore(snap);
    sfx("undo");
    toast(`Back to ${before}.`);
  } } });
}

// The project put away by New, Open or an example: offered back by a toast's Undo (nothing asks "are you sure?").
// did(): what happened, in words ("Opened The Lantern Keep"), once it has
export async function replaceWith(fn, did = () => `Opened ${projectWords(store.project, store.name)}`) {
  const snap = snapshot();
  const worth = files.dirty || !!snap.name;
  const ok = await fn();
  if (ok === false || ok === "picker") return;
  sfx("open");
  if (worth) replacedToast(snap, did());
}

export const startBlank = () => replaceWith(() => newProject(null, { ask: false }), () => "Started a blank dungeon");
export const startExample = (file) => replaceWith(() => newProject(file, { ask: false }),
                                                  () => `Opened ${projectWords(null, file)}`);
export const openAFile = () => openFile({ ask: false });

const pickCopy = () => document.getElementById("rom-file") && document.getElementById("rom-file").click();

// Step 1: the copy of the game
function CopyStep({ onLater, laterLabel = "Later", forget = false }) {
  const rom = useRom();
  return html`<div class="ez-copy" data-rom=${rom.state}>
    <${Art} name="ui:copy" size=${72} class="ez-copy-art" />
    <div class="ez-copy-words">
      <p class="ez-lead">MadMoonMaker builds your dungeon into your own copy of Majora's Mask (the N64 game, US
        version), so it needs that copy once.</p>
      <p>It never leaves this computer: it's kept in this browser for next time. You can choose it later, too: it's
        needed only to play your dungeon and to build it.</p>
      <div class="ez-actions">
        <button type="button" class="ez-btn ez-primary" id="ez-choose-copy" disabled=${rom.state === "checking"}
          onClick=${pickCopy}>${rom.state === "checking" ? "Checking it..." : rom.state === "ok" ?
            "Choose another copy" : "Choose your copy of the game"}</button>
        ${onLater ? html`<button type="button" class="ez-link" id="ez-later" onClick=${onLater}>${laterLabel}</button>` :
          null}
        ${forget && rom.state === "ok" ? html`<button type="button" class="ez-link ez-forget" onClick=${() => {
          forgetRom();
          sfx("erase");
        }}>Forget it in this browser</button>` : null}
      </div>
      ${rom.state === "bad" ? html`<p class="ez-say bad" role="alert">That file isn't Majora's Mask for the N64 (the
        US version). Choose another: a .z64 file of the whole game.</p>` : null}
      ${rom.state === "ok" ? html`<p class="ez-say good"><${Art} name="ui:hint-ok" size=${20} /> Ready: your copy of
        the game is here.</p>` : null}
    </div>
  </div>`;
}

const rooms = (n) => `${n} room${n === 1 ? "" : "s"}`;

// An example: its dungeon from above, its title and line; the finished one wider, marked Finished
function Card({ file, onPick }) {
  const [scene, setScene] = useState(firstScenes.get(file) || null);
  useEffect(() => {
    let live = true;
    firstScene(file).then((x) => live && setScene(x));
    return () => {
      live = false;
    };
  }, [file]);
  const e = EXAMPLES[file] || { title: file.replace(/\.json$/, ""), line: "" };
  const n = scene && Array.isArray(scene.rooms) ? scene.rooms.length : 0;
  return html`<button type="button" class=${"ez-card" + (e.done ? " done" : "")} data-example=${file}
    onClick=${() => onPick(file)}>
    <span class="ez-card-pic">${scene ? html`<${DungeonPic} scene=${scene} width=${e.done ? 236 : 200}
      height=${e.done ? 168 : 112} />` : null}${n ? html`<span class="ez-card-rooms">${rooms(n)}</span>` : null}</span>
    <span class="ez-card-words">
      ${e.done ? html`<span class="ez-card-flag"><${Art} name="ui:check" size=${14} />Finished: play it through</span>` :
        null}
      <b>${e.title}</b><span class="ez-card-line">${e.line}</span>
    </span>
  </button>`;
}

const BLANK = blankProject();

// A small choice beside the examples: the tour, a blank dungeon, a file
function Start({ id, example, pic, title, line, onClick }) {
  return html`<button type="button" class="ez-alt" id=${id} data-example=${example} onClick=${onClick}>
    <span class="ez-alt-pic">${pic}</span>
    <span class="ez-alt-words"><b>${title}</b><span>${line}</span></span>
  </button>`;
}

// Step 2, what to make. From New (and on a first visit): the tour first (a blank dungeon made in seven steps), then a
// blank dungeon or a file, then the examples. From Examples: the examples first, then those three
function Chooser({ onDone, lead = "tour" }) {
  const [list, setList] = useState(null);
  useEffect(() => {
    samples().then((s) => setList(s.map((x) => x.file)));
  }, []);
  const files = list ? [...ORDER.filter((f) => list.includes(f)), ...list.filter((f) => !ORDER.includes(f))] : [];
  const tour = async () => {
    onDone();
    await startTour();
  };
  const blank = html`<${Start} example="blank" title="A blank dungeon" line="One empty room: you make the rest."
    pic=${html`<${DungeonPic} scene=${BLANK.scenes[0]} width=${56} height=${44} />`} onClick=${async () => {
      onDone();
      await startBlank();
    }} />`;
  const open = html`<${Start} id="ez-open-file" title="Open a file" line="A project you saved before."
    pic=${html`<${Art} name="ui:open" size=${28} />`} onClick=${() => {
      onDone();
      replaceWith(() => openAFile());
    }} />`;
  const gallery = html`<div class="ez-cards">${files.map((f) => html`<${Card} key=${f} file=${f} onPick=${async (file) => {
      onDone();
      await startExample(file);
    }} />`)}${list ? null : html`<span class="ez-cards-wait">Finding the examples...</span>`}</div>`;
  if (lead === "examples") {
    return html`<div class="ez-chooser lead-examples">
      ${gallery}
      <p class="ez-or">Or start another way:</p>
      <div class="ez-alts three">
        <${Start} id="ez-take-tour" title="Take the tour" line="Your first dungeon in seven steps."
          pic=${html`<${Art} name="tour:start" size=${34} />`} onClick=${tour} />
        ${blank}${open}
      </div>
    </div>`;
  }
  return html`<div class="ez-chooser">
    <button type="button" class="ez-tour-start" id="ez-take-tour" onClick=${tour}>
      <span class="ez-tour-pic"><${Art} name="tour:start" size=${56} /></span>
      <span class="ez-tour-words"><b>Take the tour</b><span>Make your first dungeon in seven short steps: a room, a key
        in a chest, a locked door, an enemy, and your game file. About 5 minutes.</span></span>
      <span class="ez-tour-go">Start</span>
    </button>
    <div class="ez-alts">${blank}${open}</div>
    <p class="ez-or">Or start from an example:</p>
    ${gallery}
  </div>`;
}

export function Welcome() {
  const e = useEasy();
  const rom = useRom();
  const [step, setStep] = useState(e.opts.step || (rom.state === "ok" ? 2 : 1));
  // (the steps are shown on a first visit, and from the menu while the copy isn't chosen yet)
  const [steps] = useState(() => !e.opts.title || rom.state !== "ok");
  useEffect(() => {  // (the copy chosen, or the one kept found: on to what to make)
    if (step === 1 && rom.state === "ok") {
      const t = setTimeout(() => setStep(2), 650);
      return () => clearTimeout(t);
    }
    return undefined;
  }, [rom.state, step]);
  const title = e.opts.title || "Welcome to MadMoonMaker";
  return html`<${Dialog} id="ez-welcome" title=${title} onClose=${closeDialog} wide class="ez-welcome">
    ${steps ? html`<ol class="ez-steps" aria-label="the steps">
      <li class=${step === 1 ? "on" : rom.state === "ok" ? "done" : ""}><button type="button"
        onClick=${() => setStep(1)}><span class="ez-step-n">${rom.state === "ok" ? html`<${Art} name="ui:check"
        size=${16} />` : "1"}</span>Your copy of the game</button></li>
      <li class=${step === 2 ? "on" : ""}><button type="button" onClick=${() => setStep(2)}><span
        class="ez-step-n">2</span>What will you make?</button></li>
    </ol>` : null}
    ${step === 1 ? html`<${CopyStep} onLater=${() => setStep(2)} laterLabel=${rom.state === "ok" ? "Next" :
      "Later"} />` : html`<${Chooser} onDone=${closeDialog} lead=${e.opts.lead || "tour"} />`}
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
    <${CopyStep} forget />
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
