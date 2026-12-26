// A fighter's body, for the boss's and the creature's views: the ready-made ones in pictures (each game's), any model of
// either game's instead, its size, what it does each thing in (its model's animations), and what hurts it.
import { html, useState } from "../lib/html.js";
import { join } from "../lib/pointer.js";
import { book } from "../manifest.js";
import { store } from "../store.js";
import { sfx } from "../ui/sfx.js";
import { Art } from "../ui/art.js";
import { canMove, modelArt, modelOf, movesOf } from "../models/catalog.js";
import { chooseModel } from "../models/picker.js";
import { EzButton, Tiles } from "../people/easy-ui.js";
import { FLAME, arr, bodyOf, bosses, creatures, fighter, isOot, likeOf, lookName, obj } from "./fighters.js";

// The picture of a body: a ready-made one's, its own model's, or the flame's
export function lookArt(look) {
  const like = likeOf(look);
  const body = bodyOf(look);
  if (!body) return "boss:flame";
  if (fighter(like) && !obj(look).model) return "fighter:" + like;
  return modelArt(body.model, body.model_look);
}
export const lookWords = (look) => {
  const name = lookName(look);
  if (name) return name;
  const m = modelOf(obj(look).model);
  return m ? m.name : "A model";
};

const GAMES = [["oot", "Ocarina of Time"], ["mm", "Majora's Mask"]];
// The ready-made ones in tiles, a game at a time, and any model of the games' instead. (`as`: "boss" or "creature")
export function BodyPick({ look, as, onLike, onModel }) {
  const like = likeOf(look);
  const list = as === "boss" ? bosses() : creatures();
  const [game, setGame] = useState(like && fighter(like) && !isOot(fighter(like)) ? "mm" : "oot");
  const own = !!obj(look).model;
  const shown = list.filter(([, f]) => isOot(f) === (game === "oot"));
  const options = [...(as === "boss" && game === "mm" ? [{ id: FLAME, art: "boss:flame", label: "Flame",
    tip: "A living flame of the maker's own" }] : []),
    ...shown.map(([k, f]) => ({ id: k, art: "fighter:" + k, label: f.name, tip: f.name }))];
  const any = async () => {
    const id = await chooseModel({ title: "What should it look like?", value: own ? look.model : null, only: canMove,
                                   group: "enemies" });
    if (id) onModel(id);
  };
  return html`<div class="bk-bodies">
    <div class="wb-words" role="radiogroup" aria-label="which game's">${GAMES.map(([g, w]) => html`<button type="button"
      key=${g} role="radio" aria-checked=${g === game} data-game=${g} class=${"wb-word" + (g === game ? " on" : "")}
      onClick=${() => setGame(g)}>${w}</button>`)}</div>
    <div class="bk-body-tiles"><${Tiles} label="Its body" value=${own ? null : look ? like : as === "boss" ? FLAME : null}
      options=${options} size=${56} onPick=${onLike} /></div>
    <div class="ch-row">
      ${own ? html`<span class="bk-own"><${Art} name=${lookArt(look)} size=${56} title=${lookWords(look)} />
        <b>${lookWords(look)}</b></span>` : null}
      <${EzButton} name="any-model" art="cat:models" onClick=${any} title="Any character or creature of either game's">${
        own ? "Another model" : "Use any other model"}<//></div>
  </div>`;
}

// What it does each thing in, in plain words: each its model's animation. (The first four are what's seen most)
const POSE_WORDS = { stand: "Standing", walk: "Moving", windup: "About to attack", attack: "Attacking", jump: "Leaping",
                     roar: "Beginning the fight", hurt: "Hurt", down: "Knocked down", die: "Beaten", rest: "Resting" };
export function PosesPick({ look, onChange }) {
  const body = bodyOf(look);
  const m = body && modelOf(body.model);
  const moves = m ? movesOf(m) : [];
  if (!moves.length) return html`<p class="ch-help">This one has no animations: it floats and turns as it is.</p>`;
  const said = obj(body.poses);
  const row = (p) => html`<label class="md-field" key=${p}><span>${POSE_WORDS[p] || p}</span><select class="in"
    data-pose=${p} value=${said[p] || ""} onChange=${(e) => {
      onChange(p, e.currentTarget.value || undefined);
      sfx("pick");
    }}><option value="">${p === "stand" ? "Its first" : "As it stands"}</option>${moves.map(([v, w]) => html`<option
    key=${v} value=${v}>${w}</option>`)}</select></label>`;
  return html`<div class="bk-poses">${arr(book.poses).map(row)}</div>`;
}

export const ARMOUR_WORDS = [
  ["none", "Always", "Any blow hurts it"],
  ["opening", "After its attacks", "Only while it rests after an attack"],
  ["down", "Knocked down", "Only once something has knocked it down"],
  ["front", "From behind", "Its shield turns blows from the front, but not while it rests after an attack"]];
export const WEAPON_WORDS = { blade: ["Sword", "item:sword"], arrow: ["Arrows", "item:bow"],
  fire: ["Fire arrows", "item:fire_arrow"], ice: ["Ice arrows", "item:ice_arrow"],
  light: ["Light arrows", "item:light_arrow"], bomb: ["Bombs", "item:bomb"], nut: ["Deku Nuts", "item:deku_nuts"],
  hookshot: ["Hookshot", "item:hookshot"], goron: ["Goron punches", null], zora: ["Zora fins", null],
  deku: ["Deku bubbles", null], other: ["Anything else", null] };

const Weapons = ({ list, onChange, name }) => html`<div class="wb-words bk-weapons" data-weapons=${name}>${
  arr(book.weapons).map((w) => html`<button type="button" key=${w} data-weapon=${w} aria-pressed=${list.includes(w)}
    class=${"wb-word" + (list.includes(w) ? " on" : "")} onClick=${() => {
      onChange(list.includes(w) ? list.filter((x) => x !== w) : arr(book.weapons).filter((x) => x === w ||
        list.includes(x)));
      sfx("pick");
    }}>${WEAPON_WORDS[w] ? WEAPON_WORDS[w][0] : w}</button>`)}</div>`;

// What hurts it: when, what knocks it down, and (folded away) the only weapons that do
export function ToughPick({ tough, onChange }) {
  const t = obj(tough);
  const armour = t.armour || "none";
  const stuns = arr(t.stuns), hurts = arr(t.hurts);
  const put = (changes, label) => {
    const next = { ...t, ...changes };
    for (const k of ["stuns", "hurts"]) if (!arr(next[k]).length) delete next[k];
    if (!next.armour || next.armour === "none") delete next.armour;
    onChange(next, label);
  };
  return html`<div class="bk-tough">
    <${Tiles} label="When it can be hurt" value=${armour} options=${ARMOUR_WORDS.map(([id, label, tip]) => ({ id, label,
      tip, art: "armour:" + id }))} onPick=${(v) => put({ armour: v, ...(v === "down" && !stuns.length ?
      { stuns: ["bomb"] } : {}) }, "change what hurts it")} />
    <p class="ch-help">${(ARMOUR_WORDS.find(([k]) => k === armour) || ARMOUR_WORDS[0])[2]}.</p>
    <b class="bk-sub">What knocks it down</b>
    <${Weapons} name="stuns" list=${stuns} onChange=${(v) => (armour === "down" && !v.length ? null : put({ stuns: v },
      "change what knocks it down"))} />
    ${armour === "down" && stuns.length === 1 ? html`<p class="ch-help">It's only hurt while it's down, so something has
      to knock it down.</p>` : null}
    <details class="md-fold" data-fold="hurts"><summary>Only some weapons hurt it</summary>
      <${Weapons} name="hurts" list=${hurts} onChange=${(v) => put({ hurts: v }, "change which weapons hurt it")} />
      <p class="ch-help">${hurts.length ? "Nothing else does anything to it." : "None chosen: every weapon hurts it."}</p>
    </details>
  </div>`;
}

// The look at `ptr` (a boss's or a creature's "look") given a model of its own: from what it was, only how it holds
// itself is kept
export function lookAs(ptr, id, label = "change its body") {
  const like = likeOf(store.get(join(ptr, "look")));
  const f = fighter(like);
  store.set(join(ptr, "look"), f && f.model === id ? like : { model: id }, label);
}
export function setPose(ptr, look, pose, anim) {
  const o = typeof look === "string" ? { like: look } : { ...obj(look) };
  const poses = { ...obj(o.poses) };
  if (anim === undefined) delete poses[pose];
  else poses[pose] = anim;
  o.poses = poses;
  if (!Object.keys(poses).length) delete o.poses;
  store.set(join(ptr, "look"), Object.keys(o).length === 1 && o.like ? o.like : o, "change how it moves");
}
