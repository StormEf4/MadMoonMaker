// What a person does as they stand (makerkit/parts/people.py's "act"): as their look stands in the game, or one of the
// maker's ready moves over and over (cutscenes/moves.js: actOf), chosen from its picker's little figures. Both modes'
// person has it. Someone who's one of the game's models plays that model's own animations instead (models/settings.js).
import { html, useState } from "../lib/html.js";
import { join } from "../lib/pointer.js";
import { store } from "../store.js";
import { Button } from "../ui/index.js";
import { MovePicker } from "../cutscenes/movepick.js";
import { actOf, moveOf } from "../cutscenes/moves.js";

export const moveWords = (act) => {
  if (!act || typeof act !== "object") return "They stand as they do in the game";
  const m = moveOf(act.name);
  return m ? m.words : typeof act.name === "string" && act.name ? act.name : "A move of their own";
};

// A person given another look keeps their move, come down as far as that look's legs let it
export function relook(v, look) {
  const m = v.act && moveOf(v.act.name);
  if (look === "sign") delete v.act;
  else if (m) v.act = actOf(m, look);
  return v;
}

// (`Act`: the mode's own button)
export function PersonMove({ ptr, t, Act = Button }) {
  const [open, setOpen] = useState(false);
  const p = join(ptr, "act");
  return html`<div class="pp-move" data-move=${t.act ? t.act.name || "own" : ""}>
    <div class="pp-inline"><strong>${moveWords(t.act)}</strong>
      <${Act} small onClick=${() => setOpen(!open)} name="moves" data-act="moves">${open ? "Close" : t.act ? "Another move" :
        "Have them do something"}<//>
      ${t.act ? html`<${Act} small onClick=${() => store.remove(p, "they only stand")} name="stand" data-act="stand">Just
        stand<//>` : null}</div>
    ${open ? html`<${MovePicker} value=${t.act && t.act.name}
      onPick=${(m) => store.set(p, actOf(m, t.look), "have them " + m.words.toLowerCase())} />` : null}
    ${t.act ? html`<p class="pp-sub">Over and over, until Link talks to them or they walk somewhere.</p>` : null}
  </div>`;
}
