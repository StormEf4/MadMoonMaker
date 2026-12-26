// The maker's copies of the games, a slot for each: Majora's Mask, which a dungeon is built into, and Ocarina of Time.
// A slot says whether its copy is here, being checked, wrong (and why) or not chosen, and its button chooses one. The
// opening shows them each time the editor opens (opening.js), and simple mode's "Your copies of the games" any time after
// (easy/welcome.js), where one can be forgotten, and where the ones this browser has are taken up after the opening's
// Skip.
//   onPick   opens the file picker (whose files go to chooseRom: either game's, whichever slot asked)
//   forget   offers to forget each
import { html } from "../lib/html.js";
import { status } from "../kit.js";
import { Art } from "../ui/art.js";
import { sfx } from "../ui/sfx.js";
import "../easy/art.js";
import { forgetRom, isHere, skippedKept, useKept, useOot, useRom } from "./rom.js";

const COPIES = [
  { game: "mm", art: "moon:night", title: "Majora's Mask", what: "The US version. What you make is built into it.",
    wrong: "That file isn't Majora's Mask for the N64 (the US version). Choose another: a .z64, .n64 or .v64 file of " +
           "the whole game." },
  { game: "oot", art: "group:items/oot", title: "Ocarina of Time",
    what: "The US version, 1.0. Adds its dungeons, creatures and people." },
];

// What asks for a copy anywhere else (advanced mode's top bar, a room of the game's to be shown): the ones this browser
// has, where the opening's Skip left them out, else its file picker
export const askForCopy = () => (skippedKept() ? useKept() : document.getElementById("rom-file")?.click());

function say(of, state, wrong) {
  if (state === "ready") return html`<${Art} name="ui:hint-ok" size=${18} /><span>Ready: ${of.name || of.kept}</span>`;
  if (state === "checking") {
    return html`<span>${status.state === "loading" ? "Starting the maker, then checking it..." : "Checking it..."}</span>`;
  }
  if (state === "bad") {
    return html`<span>${of.unchecked ? `Sorry: ${of.error}.` : wrong || `That file won't do: ${of.error}.`}</span>`;
  }
  return html`<span>${of.kept ? `Not in use: ${of.kept}` : "Not chosen yet"}</span>`;
}

function Slot({ copy: { game, art, title, what, wrong }, of, onPick, forget }) {
  const state = isHere(of) ? "ready" : of.state;
  return html`<div class="cp-slot" data-copy=${game} data-state=${state}>
    <span class="cp-pic"><${Art} name=${art} size=${72} /></span>
    <div class="cp-words">
      <h3>${title}</h3>
      <p>${what}</p>
      <p class="cp-say" role=${state === "bad" ? "alert" : "status"}>${say(of, state, wrong)}</p>
      <div class="cp-do">
        <button type="button" class=${"ez-btn" + (state === "ready" ? "" : " ez-primary")} data-choose=${game}
          disabled=${of.state === "checking"} onClick=${onPick}>${state === "ready" ? "Choose another" :
            "Choose your copy"}</button>
        ${forget && of.state === "ok" ? html`<button type="button" class="ez-link cp-forget" onClick=${() => {
          forgetRom(game);
          sfx("erase");
        }}>Forget it</button>` : null}
      </div>
    </div>
  </div>`;
}

export function Copies({ onPick, forget = false }) {
  const here = { mm: useRom(), oot: useOot() };
  return html`<div class="cp-slots">${COPIES.map((copy) => html`<${Slot} key=${copy.game} copy=${copy}
      of=${here[copy.game]} onPick=${onPick} forget=${forget} />`)}</div>
    ${skippedKept() ? html`<p class="cp-kept">This browser still has the ones you used before.
      <button type="button" class="ez-btn ez-primary" id="cp-use-kept" onClick=${() => {
        useKept();
        sfx("open");
      }}>Use them</button></p>` : null}`;
}
