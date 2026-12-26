// How a project's game begins, and its clock (maker/README.md, "How its game begins"; the project's "begin" and
// "clock"): the ways each can be and what each means in plain words, and the row of them to choose from. Simple mode's
// Build and Your project show it, and advanced mode's Project view.
//
//   beginOf(project), clockOf(project)      the way it is ("game" and "runs" with none said, as the format has it)
//   html`<${BeginPick} onPick=${after} />`  the three ways to begin, one chosen (each choice one step of the undo)
//   html`<${ClockPick} />`                  time going by, or standing still
import { html } from "../lib/html.js";
import { store, useProject } from "../store.js";
import { Art } from "../ui/art.js";
import { sfx } from "../ui/sfx.js";

// [the project's word, the picture, its name, what it means]
export const BEGINS = [
  ["dungeon", "ui:kind-dungeon", "In your dungeon",
   "A new game starts right at your start point. What players do in there is saved as they go."],
  ["town", "ui:kind-town", "In Clock Town",
   "A new game starts in Clock Town on the first day, past the game's opening, with the ocarina. Players walk in by " +
   "your door in Termina."],
  ["game", "moon", "As the game does",
   "A new game plays Majora's Mask's own opening first. Players walk in by your door in Termina."],
];
export const CLOCKS = [
  ["runs", "ui:clock-runs", "Time goes by",
   "Three days, then the moon falls and they start again, as in Majora's Mask."],
  ["still", "ui:clock-still", "Time stands still",
   "No clock in your dungeon, and no moon: players take all the time they like, as in Ocarina of Time."],
];

const said = (ways, word, none) => (ways.some(([w]) => w === word) ? word : none);
export const beginOf = (project) => said(BEGINS, project && project.begin, "game");
export const clockOf = (project) => said(CLOCKS, project && project.clock, "runs");

function Pick({ id, label, ways, value, onPick }) {
  const at = ways.find(([w]) => w === value) || ways[0];
  const keys = (e) => {
    const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
    if (!step) return;
    e.preventDefault();
    const k = (ways.indexOf(at) + step + ways.length) % ways.length;
    e.currentTarget.children[k].focus();
    onPick(ways[k][0]);
  };
  return html`<div class="bgn" id=${id}>
    <div class="bgn-ways" role="radiogroup" aria-label=${label} onKeyDown=${keys}>${ways.map(([w, art, name]) => html`
      <button type="button" key=${w} role="radio" data-way=${w} class=${w === value ? "on" : ""}
        aria-checked=${w === value} tabindex=${w === value ? 0 : -1} onClick=${() => w !== value && onPick(w)}>
        <${Art} name=${art} size=${26} /><span>${name}</span></button>`)}</div>
    <p class="bgn-words" aria-live="polite">${at[3]}</p>
  </div>`;
}

export function BeginPick({ onPick = null }) {
  const value = beginOf(useProject());
  return html`<${Pick} id="begin-pick" label="how your game begins" ways=${BEGINS} value=${value} onPick=${(w) => {
    store.set("/begin", w, "change how your game begins");
    sfx("pick");
    if (onPick) onPick(w);
  }} />`;
}

export function ClockPick() {
  const value = clockOf(useProject());
  return html`<${Pick} id="clock-pick" label="how time goes" ways=${CLOCKS} value=${value} onPick=${(w) => {
    store.set("/clock", w, "change how time goes");
    sfx("pick");
  }} />`;
}
