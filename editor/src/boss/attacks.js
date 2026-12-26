// A fighter's attacks as picture cards, shared by the boss's and the creature's pages: each kind's words, each card in a
// few words, and the row of them, added to and taken from.
import { html, useState } from "../lib/html.js";
import { join } from "../lib/pointer.js";
import { book } from "../manifest.js";
import { navigate } from "../nav.js";
import { store } from "../store.js";
import { Art } from "../ui/art.js";
import { sfx } from "../ui/sfx.js";
import { Tiles, arr, capital, obj, undoToast } from "../people/easy-ui.js";
import { ATTACK_WORDS } from "./art.js";
import { numberOf } from "./cards.js";
import { hearts, plural } from "./common.js";

export const KINDS = Object.keys(ATTACK_WORDS);
export const words3 = (v, lo, hi, list) => list[hi <= lo ? 0 : Math.min(list.length - 1, Math.floor(((v - lo) /
  (hi - lo)) * list.length))];
export const kindOf = (card) => (card && KINDS.includes(card.kind) ? card.kind : "charge");

// A card in a few words ("Strong and quick", "Calls 2 enemies")
export function attackWords(card, t = book) {
  const kind = kindOf(card);
  const n = (k) => numberOf(card, k, t);
  const d = n("damage");
  const strong = d === 0 ? "harmless" : d <= 8 ? "light" : d <= 16 ? "strong" : d <= 40 ? "fierce" : "deadly";
  const lim = t && t.limits[kind] && t.limits[kind].speed;
  const fast = lim && lim[2] > lim[1] ? words3(n("speed"), lim[1], lim[2], ["slow", "steady", "fast"]) : "";
  const made = card.element && card.element !== "plain" ? `, ${card.element}` : "";
  if (kind === "summon") return `Calls ${plural(n("count") || 1, "enemy", "enemies")}`;
  if (kind === "vanish" || kind === "rest") return ATTACK_WORDS[kind][1];
  if (kind === "volley" || kind === "orbs" || kind === "rain") {
    return capital(`${plural(n("count") || 1, strong + (kind === "volley" ? " shot" : kind === "orbs" ? " ball" : " rock"))}` +
      `${fast ? ", " + fast : ""}${made}`);
  }
  return capital((fast ? `${strong} and ${fast}` : strong) + made);
}

function AddAttack({ disabled, onAdd }) {
  const [open, setOpen] = useState(false);
  return html`<div class="ch-pop-wrap">
    <button type="button" class="ch-card-add" data-act="add-attack" data-opens-pop disabled=${disabled}
      title=${disabled ? "Its attacks are full: take one away first" : "Give it another attack"}
      onClick=${() => setOpen(!open)}><b>+</b><span>Add an attack</span></button>
    ${open ? html`<div class="ch-pop" ref=${(el) => {
      if (!el || el._ez) return;
      el._ez = true;
      const off = (e) => {
        if (!el.isConnected) return document.removeEventListener("pointerdown", off, true);
        if (!el.contains(e.target) && !e.target.closest("[data-opens-pop]")) {
          setOpen(false);
          document.removeEventListener("pointerdown", off, true);
        }
      };
      document.addEventListener("pointerdown", off, true);
    }}><p class="ch-pop-title">Which attack?</p>
      <${Tiles} label="Which attack" options=${KINDS.map((k) => ({ id: k, art: `attack:${k}`, label: ATTACK_WORDS[k][0],
        tip: ATTACK_WORDS[k][1] }))} value=${null} size=${48} cls="small" onPick=${(k) => {
          setOpen(false);
          onAdd(k);
        }} /></div>` : null}
  </div>`;
}

// The row: attacks [{name, card, note}], a card opened by its name (open(a) names it first where it has none)
export function AttackRow({ attacks, t, least = 1, full, open, takeAway, onAdd }) {
  const go = (a) => {
    const name = a.name || open(a);
    if (!name) return;
    navigate(join("/cards", name));
    sfx("open");
  };
  return html`<div class="ch-attacks">
    ${attacks.map((a, i) => {
      const kind = obj(a.card).kind;
      const word = ATTACK_WORDS[kind] ? ATTACK_WORDS[kind][0] : "Attack";
      return html`<div class="ch-card" key=${(a.name || "") + i} role="button" tabindex="0" data-card=${a.name || ""}
        data-kind=${kind} title=${`Change this ${word.toLowerCase()}`} onClick=${() => go(a)}
        onKeyDown=${(e) => e.key === "Enter" && go(a)}>
        <span class="ch-card-pic"><${Art} name=${`attack:${kind}`} size=${88} title=${word} /></span>
        <span class="ch-card-words"><b>${word}</b><span>${attackWords(a.card, t)}</span>
          ${a.note ? html`<span class="ch-note">${a.note}</span>` : null}</span>
        ${attacks.length > least ? html`<button type="button" class="ch-x" data-act="take-away" title="Take it away"
          aria-label="Take it away" onClick=${(e) => {
            e.stopPropagation();
            takeAway(a);
            sfx("erase");
            undoToast(`${word} taken away.`);
          }}>×</button>` : null}
      </div>`;
    })}
    <${AddAttack} disabled=${full} onAdd=${(k) => {
      onAdd(k);
      sfx("place");
    }} />
  </div>`;
}

// A creature's: a list of cards of its own (list: as it reads, a ready-made one's too; set writes it; name gives each
// one written in place a name of the project's)
export function AttackCards({ list, most, set, name }) {
  const cards = obj(store.get("/cards"));
  const attacks = arr(list).map((c, i) => {
    const called = typeof c === "string" ? c : c && c.card;
    return { name: called || null, card: called ? cards[called] : c, i };
  });
  const own = (then, label) => store.batch(label, () => then(name(arr(list))));
  return html`<${AttackRow} attacks=${attacks} least=${0} full=${attacks.length >= most}
    open=${(a) => {
      let got = null;
      own((l) => {
        got = typeof l[a.i] === "string" ? l[a.i] : l[a.i] && l[a.i].card;
        set(l);
      }, "make its attacks its own");
      return got;
    }}
    takeAway=${(a) => own((l) => set(l.filter((_, i) => i !== a.i)), "take an attack away")}
    onAdd=${(k) => own((l) => set([...l, ...name([k === "summon" ? { kind: k, creature: "keese" } : { kind: k }])]),
      "add an attack")} />`;
}
export { hearts };
