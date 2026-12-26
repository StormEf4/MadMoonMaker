// What each of the N64's buttons does in the game, in words, and the card that shows the keys and the game pad's buttons
// for them beside a game being played (the editor's play view and the player's page). They're the player's own as set in
// the controls' panel (pad.js), kept by input.js.
import { html, useEffect, useLayoutEffect, useReducer, useState } from "../lib/html.js";
import { Art } from "../ui/art.js";
import { controls, gamePads, keyName, onControls, padMap, padName } from "./input.js";

// `ids` are input.js's buttons; `more`: only in the panel
export const ROWS = [
  { what: "Move", button: "Stick", ids: ["up", "left", "down", "right"] },
  { what: "Act, talk, roll", button: "A", ids: ["a"] },
  { what: "Sword", button: "B", ids: ["b"] },
  { what: "Shield", button: "R", ids: ["r"] },
  { what: "Look at, lock on", button: "Z", ids: ["z"], note: "hold it" },
  { what: "Items", button: "C", ids: ["cleft", "cdown", "cright"] },
  { what: "Look around", button: "C up", ids: ["cup"] },
  { what: "Pause menu", button: "Start", ids: ["start"] },
  { what: "Small map", button: "L", ids: ["l"] },
  { what: "Walk softly", ids: ["soft"], note: "hold it" },
  { what: "Faster", ids: ["fast"], note: "hold it" },
  { what: "Keep this moment", ids: ["keep"], more: true },
  { what: "Go back to it", ids: ["again"], more: true },
  { what: "Direction pad", button: "Pad", ids: ["dup", "dleft", "ddown", "dright"], more: true },
];

// The controls as they are, drawn again as they change
export function useControls() {
  const [, again] = useReducer((n) => n + 1, 0);
  useLayoutEffect(() => onControls(again), []);
  return controls();
}

// The game pad plugged in, or null: a browser shows one once a button on it has been pressed
export function usePad() {
  const [pad, setPad] = useState(() => gamePads()[0] || null);
  useEffect(() => {
    const look = () => {
      const p = gamePads()[0] || null;  // (a browser gives a new object each time it's asked)
      setPad((was) => (was && p && was.id === p.id && was.mapping === p.mapping ? was : p));
    };
    const t = setInterval(look, 1000);
    for (const e of ["gamepadconnected", "gamepaddisconnected"]) window.addEventListener(e, look);
    return () => {
      clearInterval(t);
      for (const e of ["gamepadconnected", "gamepaddisconnected"]) window.removeEventListener(e, look);
    };
  }, []);
  return pad;
}

const first = (list) => (list || [])[0];

// The card: each thing Link does, its button on the N64's pad, and what's pressed for it. `cls`: the page's own class for
// a card and its button's; `onChange`: opens the panel
export function KeysCard({ cls, btn, onChange }) {
  const k = useControls();
  const pad = usePad();
  const its = pad && padMap(pad, k).map;
  return html`<section class=${"pc-card " + cls} id="pc-keys" aria-label="The controls">
    <h3><${Art} name="play:keys" size=${22} />${pad ? "Keys and pad" : "Keys"}</h3>
    <table><tbody>${ROWS.filter((r) => !r.more).map((r) => html`<tr key=${r.what} data-button=${r.button}>
      <th scope="row">${r.what}${r.button ? html`<small>${r.button}</small>` : null}</th>
      <td>${r.ids.map((id) => first(k.keys.map[id]) && html`<kbd key=${id} data-id=${id}>${keyName(first(k.keys.map[id]))}
        </kbd>`)}${r.note ? html`<small class="pc-note">${r.note}</small>` : null}</td>
      ${pad ? html`<td class="pc-pad-names">${r.ids.length > 1 && r.ids.every((id) => first(its[id])) ? padWords(r, its, pad) :
        r.ids.map((id) => first(its[id])).filter(Boolean).map((x) => padName(x, pad)).join(", ")}</td>` : null}
    </tr>`)}</tbody></table>
    <button type="button" class=${btn} id="pc-change" onClick=${onChange}><${Art} name="play:pad" size=${20} />Change the
      controls</button>
    ${pad ? null : html`<p class="pc-small">A game pad works too: plug it in and press a button on it.</p>`}
  </section>`;
}

// Several of a stick's ways, or of the pad's, in as few words as they take: "Left stick"
function padWords(row, map, pad) {
  const names = row.ids.map((id) => padName(first(map[id]), pad));
  const same = names.every((n) => n.replace(/ \S+$/, "") === names[0].replace(/ \S+$/, "")) && /[↑↓←→]$/.test(names[0]);
  return same ? names[0].replace(/ \S+$/, "") : names.join(", ");
}
