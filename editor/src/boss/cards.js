// A boss's card (/cards/NAME): its kind, that kind's numbers in plain words with their ranges (makerkit's
// CARD_LIMITS, by the boss part's tables call), a timeline of one deal of it as the runtime plays it (its wind-up, its
// attack, its rest), and the bosses that deal it. And the project's cards side by side (/cards).
import { html, useMemo } from "../lib/html.js";
import { get, join, last } from "../lib/pointer.js";
import { navigate } from "../nav.js";
import { store, useProject } from "../store.js";
import { usesOf } from "../refs.js";
import { book, lists } from "../manifest.js";
import { Combo, NumberInput, Row, Select, fresh } from "../forms/index.js";
import { useProblems } from "../checks.js";
import { Badge, Button } from "../ui/index.js";
import { modelOf, movesOf } from "../models/catalog.js";
import { creatures, dealers, dealersBody, fighter, obj } from "./fighters.js";
import { Choice, FPS, FormFallback, Glyph, Section, Slider, Stepper, hearts, plural, seconds, useTables, whereOf }
  from "./common.js";

// Its kinds: each one's name and what it does (makerkit's own words for it are the book's kind_words)
export const CARD_KINDS = {
  charge: { label: "Charge", what: "A run along the ground at Link" },
  slam: { label: "Slam", what: "A leap onto where he stood, and a shockwave ringing out where it lands" },
  volley: { label: "Volley", what: "Shots at him: in a stream, side by side, or in a ring" },
  summon: { label: "Summon", what: "Enemies called up round it, gone once it's beaten" },
  grab: { label: "Grab", what: "A lunge that takes hold of him, then a throw or a crush, unless he struggles free" },
  swipe: { label: "Strike", what: "A blow in front of it, with a step" },
  spin: { label: "Spin", what: "It spins after Link" },
  beam: { label: "Beam", what: "A beam that turns after Link" },
  breath: { label: "Breath", what: "Fire, ice or worse breathed over what's before it" },
  rain: { label: "Rain", what: "Rocks (or lightning) falling round Link, each marked first" },
  burrow: { label: "Burrow", what: "It digs under and comes up beneath him" },
  orbs: { label: "Orbs", what: "Balls that follow him: a blade strikes them back at it" },
  vanish: { label: "Vanish", what: "Gone, and back somewhere near him" },
  rest: { label: "Rest", what: "It rests: a moment to strike it" },
};

const steps = (n) => Math.max(1, Math.round(n / 40));
const GRIPS = ["", "easy: a player mashing hard is free in about three seconds", "firm", "hard to struggle free of",
               "hardly ever let go"];

// Each number's name and what a value of it means, by the card's kind
const COUNTED = { summon: ["enemy", "enemies"], volley: ["shot"], rain: ["rock"], orbs: ["ball"], vanish: ["time"] };
export const NUMBERS = {
  damage: { label: "Damage", words: (n) => `${hearts(n)} off Link a blow` },
  speed: { label: "Speed", words: (n, kind) => (kind === "volley" || kind === "orbs" ? `they fly ${n} units a frame` :
    kind === "slam" ? `it leaps ${n} units a frame` : `${n} units a frame`) },
  range: { label: "Range", words: (n, kind) => (kind === "summon" ? `called up ${n} units round it` : kind === "beam" ?
    `${n} units thick` : `${n} units, about ${plural(steps(n), "step")}`) },
  count: { label: "Count", words: (n, kind) => plural(n, ...(COUNTED[kind] || ["time"])) },
  windup: { label: "Wind-up", words: (n) => `${seconds(n)} of its tell before it strikes` },
  recovery: { label: "Rest", words: (n) => `${seconds(n)} standing open afterwards` },
  hold: { label: "Hold", words: (n, kind) => (kind === "grab" ? `it holds him ${seconds(n)}, then finishes` :
    `it goes on ${seconds(n)}`) },
  grip: { label: "Grip", words: (n) => GRIPS[n] || "" },
  rally: { label: "Struck back", words: (n) => (n ? `it strikes a ball back ${plural(n, "time")}` : "the first one struck back hits it") },
};
const ORDER = ["damage", "speed", "range", "count", "windup", "recovery", "hold", "grip", "rally"];

const clamp = (n, lo, hi) => Math.max(lo, Math.min(hi, n));

// A card's number as the runtime reads it: its own, or its kind's default, in its kind's range
export function numberOf(card, key, t) {
  const lim = t && t.limits[card && card.kind] && t.limits[card.kind][key];
  if (!lim) return 0;
  const v = card[key];
  return clamp(typeof v === "number" ? v : lim[0], lim[1], lim[2]);
}

// One deal of a card, in frames, as the runtime's ModMakerFight_Play times it: its tell, its blow, its opening
export function dealFrames(card, t) {
  if (!t || !card || !t.limits[card.kind]) return null;
  const n = (k) => numberOf(card, k, t);
  const lunge = () => Math.floor((n("range") * 10) / Math.max(1, Math.round(n("speed") * 10)));
  const by = { charge: lunge, slam: () => t.blow.slam, volley: () => (card.spread && card.spread !== "stream" ? 12 : n("count") * t.blow.shot_every),
               grab: () => lunge() + n("hold"), summon: () => t.blow.summon, rain: () => n("count") * t.blow.rock_every +
               t.blow.rock_falls, orbs: () => n("count") * t.blow.orb_every, vanish: () => n("count") * (n("hold") + 12),
               burrow: () => n("hold") + 12 };
  const blow = by[card.kind] ? by[card.kind]() : n("hold");
  return { windup: n("windup"), blow, rest: n("recovery") };
}

const ATTACK = { charge: "its run", slam: "its leap and the shockwave", volley: "its shots", summon: "the call",
                 grab: "its lunge and its hold", swipe: "its strike", spin: "its spin", beam: "its beam", breath: "its breath",
                 rain: "what falls", burrow: "under the ground, then up", orbs: "its throws", vanish: "gone, and back",
                 rest: "nothing" };

// A small timeline of one deal: the wind-up, the attack, the rest, over a scale of seconds
export function Timeline({ card, t, compact = false }) {
  const f = dealFrames(card, t);
  if (!f) return null;
  const total = f.windup + f.blow + f.rest;
  const secs = Math.ceil(total / FPS);
  const part = (cls, frames, label, words) => html`<div class=${"tl-part " + cls}
    style=${`flex: ${frames} 0 0`} title=${`${label}: ${frames} frames, ${seconds(frames)}`}>
    ${compact ? null : html`<span class="tl-label">${label}</span><span class="tl-time">${seconds(frames)}</span>`}
    ${words && !compact ? html`<span class="tl-words">${words}</span>` : null}</div>`;
  return html`<div class=${"timeline" + (compact ? " compact" : "")} role="img"
    aria-label=${`One deal: a wind-up of ${seconds(f.windup)}, the attack about ${seconds(f.blow)}, a rest of ${
      seconds(f.rest)}`}>
    <div class="tl-bar">${part("tl-wind", f.windup, "Wind-up", "its tell")}${part("tl-blow", f.blow, "Attack",
      ATTACK[card.kind])}${part("tl-rest", f.rest, "Rest", "open to a blow")}</div>
    ${compact ? null : html`<div class="tl-scale">${Array.from({ length: secs + 1 }, (_, i) => html`<span
      style=${`left: ${(i * FPS * 100) / total}%`} class=${i * FPS > total ? "past" : ""}>${i}s</span>`)}</div>
      <p class="tl-note">One deal takes about ${seconds(total)}${card.kind === "grab" ? ", if it holds him to the end" :
        ""}; then the phase's pause before its next card.</p>`}
  </div>`;
}

// A card's face: its kind's colour and glyph, its name, its kind, and its blow
export function CardFace({ name, card, t, children, onOpen, cls = "" }) {
  const kind = card && CARD_KINDS[card.kind] ? card.kind : null;
  const k = kind ? CARD_KINDS[kind] : { label: "No such card", what: "" };
  const facts = [];
  if (kind && t) {
    if (kind === "summon") facts.push(plural(numberOf(card, "count", t), "enemy", "enemies"));
    else if (t.limits[kind].damage) facts.push(hearts(numberOf(card, "damage", t)));
    if (kind === "volley") facts.push(plural(numberOf(card, "count", t), "shot"));
    facts.push(`${seconds(numberOf(card, "windup", t))} tell`);
  }
  return html`<div class=${"card-face k-" + (kind || "none") + " " + cls} data-card=${name || ""}>
    <div class="cf-band"><${Glyph} name=${kind || "none"} size=${18} /><span class="cf-kind">${k.label}</span></div>
    ${onOpen ? html`<button type="button" class="cf-name linkish-plain" title=${"Open " + (name || "the card")}
      onClick=${onOpen}>${name || "(written here)"}</button>` : html`<span class="cf-name">${name || "(written here)"}
      </span>`}
    ${facts.length ? html`<span class="cf-facts">${facts.join(", ")}</span>` : null}
    ${children}
  </div>`;
}

// A new card of the project's: a free name, a kind, one step (its name)
export function addCard(kind = "charge", stem = "card") {
  const cards = store.get("/cards");
  const name = fresh(Object.keys(cards && typeof cards === "object" ? cards : {}), stem);
  store.batch("add card " + name, () => {
    if (!cards || typeof cards !== "object" || Array.isArray(cards)) store.set("/cards", {});
    store.insert(join("/cards", name), { kind });
  });
  return name;
}

// A card made another kind: its numbers that kind has kept (in its range), the rest left out
export function asKind(card, kind, t) {
  const out = { kind };
  const lim = t ? t.limits[kind] : null;
  for (const [key, v] of Object.entries(card || {})) {
    if (key === "kind") continue;
    if (key === "weight") out.weight = v;
    else if (lim && lim[key] && lim[key][1] < lim[key][2] && typeof v === "number") {
      out[key] = clamp(v, lim[key][1], lim[key][2]);
    } else if (kind === "grab" && key === "finish") out.finish = v;
    else if (kind === "summon" && ["actor", "params", "object", "creature"].includes(key)) out[key] = v;
    else if (kind === "volley" && key === "spread") out.spread = v;
    else if (["element", "near", "far", "windup_anim", "attack_anim"].includes(key)) out[key] = v;
  }
  if (kind === "summon" && !out.actor && !out.creature) out.creature = "keese";
  return out;
}

// Who deals a card: each boss's pointer and its phases that deal it, each creature's with none
export function bossesDealing(name, project) {
  const by = new Map();
  for (const u of usesOf("card", name, project)) {
    const m = /^(.*)\/phases\/(\d+)\/cards\/(\d+)/.exec(u.ptr);
    if (!m) continue;
    if (!by.has(m[1])) by.set(m[1], new Set());
    by.get(m[1]).add(+m[2]);
  }
  return [...[...by.entries()].map(([ptr, phases]) => ({ ptr, phases: [...phases].sort((a, b) => a - b) })),
    ...dealers(project, name).filter((ptr) => !by.has(ptr)).map((ptr) => ({ ptr, phases: [] }))];
}

function NumberRow({ ptr, card, keyName, t }) {
  const lim = t.limits[card.kind][keyName];
  const problems = useProblems(join(ptr, keyName));
  const v = card[keyName];
  const shown = numberOf(card, keyName, t);
  const info = NUMBERS[keyName];
  const set = (n) => store.set(join(ptr, keyName), n, "edit its " + info.label.toLowerCase());
  return html`<${Row} ptr=${join(ptr, keyName)} label=${info.label} problems=${problems}
    help=${`${lim[1]} to ${lim[2]}${typeof v === "number" ? "" : `; ${lim[0]} unless it's given`}`}>
    <div class="num-row"><${Slider} value=${v} min=${lim[1]} max=${lim[2]} step=${1} fallback=${lim[0]}
      label=${info.label} onChange=${set} /><span class="num-words">${info.words(shown, card.kind)}</span></div><//>`;
}

export function CardView({ ptr }) {
  const name = last(ptr);
  const card = useProject((p) => get(p, ptr));
  const project = useProject();
  const t = useTables("boss");
  const kindProblems = useProblems(join(ptr, "kind"), true);
  const dealing = useMemo(() => bossesDealing(name, project), [name, project]);
  if (!card || typeof card !== "object") {
    return html`<div class="empty"><p>This card isn't a card of the project's: its form shows what it is.</p></div>`;
  }
  const kind = CARD_KINDS[card.kind] ? card.kind : null;
  const its = dealersBody(project, name);
  const moves = its && modelOf(its.model) ? movesOf(modelOf(its.model)) : [];
  const called = [...Object.keys(obj(project.creatures)), ...creatures().map(([k]) => k)];
  const setKind = (k) => store.set(ptr, asKind(card, k, t), "make it a " + k);
  const keys = kind && t ? ORDER.filter((k) => t.limits[kind][k] && t.limits[kind][k][1] < t.limits[kind][k][2]) : [];
  return html`<div class="bk card-view">
    <div class="cv-top">
      <${CardFace} name=${name} card=${card} t=${t} cls="big">
        ${kind ? html`<span class="cf-what">${CARD_KINDS[kind].what}</span>` : null}<//>
      <div class="cv-kinds">
        <h3 class="bk-h">What it does</h3>
        <div class="kind-tiles" role="radiogroup" aria-label="its kind" data-ptr=${join(ptr, "kind")}>${Object.entries(CARD_KINDS).map(([k, w]) =>
          html`<button type="button" role="radio" aria-checked=${k === kind} data-kind=${k}
            class=${"kind-tile k-" + k + (k === kind ? " on" : "")} onClick=${() => k !== kind && setKind(k)}>
            <${Glyph} name=${k} size=${20} /><b>${w.label}</b><span>${w.what}</span></button>`)}</div>
        ${kindProblems.length ? html`<div class="bk-problems">${kindProblems.map((d) => html`<p class=${d.level}>
          ${d.message}</p>`)}</div>` : null}
      </div>
    </div>
    ${kind && t ? html`<${Section} title="One deal of it" cls="cv-deal"><${Timeline} card=${card} t=${t} /><//>` : null}
    ${kind && !t ? html`<p class="bk-wait">Its numbers' ranges come from makerkit, which is still loading.</p>` : null}
    ${kind && t ? html`<${Section} title="Its numbers" note="Each in its kind's range: the game keeps it there">
      <div class="form">
        ${keys.map((k) => html`<${NumberRow} key=${k} ptr=${ptr} card=${card} keyName=${k} t=${t} />`)}
        ${kind === "grab" ? html`<${Row} ptr=${join(ptr, "finish")} label="Its finish"
          help="What it does at the end of its hold"><${Choice} label="its finish" value=${card.finish || "throw"}
          options=${[{ id: "throw", label: "Throws him" }, { id: "crush", label: "Crushes him" }]}
          onChange=${(v) => store.set(join(ptr, "finish"), v, "change its finish")} /><//>` : null}
        ${kind === "volley" ? html`<${Row} ptr=${join(ptr, "spread")} label="Its spread" help="How the shots go"><${Choice}
          label="its spread" value=${card.spread || "stream"} options=${[{ id: "stream", label: "A stream" }, { id: "fan",
          label: "A fan" }, { id: "ring", label: "A ring" }]} onChange=${(v) => store.set(join(ptr, "spread"), v,
          "change its spread")} /><//>` : null}
        ${kind === "summon" ? html`<${Row} ptr=${join(ptr, "creature")} label="The creature"
          help="A creature of the maker's: a ready-made one, or the project's own"><${Select} label="the creature"
          options=${called} labels=${called.map((k) => (fighter(k) ? fighter(k).name : k))} value=${card.creature}
          blank="(an enemy of the game's)" onChange=${(v) => {
            const { actor, params, object, creature, ...rest } = store.get(ptr);
            store.set(ptr, v ? { ...rest, creature: v } : { ...rest, actor: "ACTOR_EN_FIREFLY" }, "change whom it calls");
          }} /><//>
          ${card.creature ? null : html`<${Row} ptr=${join(ptr, "actor")} label="The enemy"
          help="The game's enemy it calls up, by its ACTOR_ name"><${Combo} value=${card.actor} list=${lists.actors}
          listId="dl-actors" label="the enemy" placeholder="ACTOR_EN_FIREFLY"
          onChange=${(v) => store.set(join(ptr, "actor"), v, "change its enemy")} /><//>
          <${Row} ptr=${join(ptr, "params")} label="Its params" help="The enemy's params (which kind of it)">
          <${NumberInput} value=${card.params} s=${{ type: "integer", minimum: -32768, maximum: 65535 }}
            label="its params" placeholder="0" onChange=${(v) => store.set(join(ptr, "params"), v, "edit its params")}
            /><//>`}` : null}
        <${Row} ptr=${join(ptr, "element")} label="Made of" help="Its colours; fire burns, lightning throws him down"><${Select}
          label="what it's made of" options=${book.elements || []} value=${card.element || "plain"}
          onChange=${(v) => store.set(join(ptr, "element"), v, "change what it's made of")} /><//>
        ${["near", "far"].map((k) => html`<${Row} key=${k} ptr=${join(ptr, k)} label=${k === "near" ? "Not nearer than" :
          "Not further than"} help="Only played while Link is this far off (0: any distance)"><${NumberInput} small
          value=${card[k]} s=${{ type: "integer", minimum: 0, maximum: book.near || 2000 }} label=${k} placeholder="0"
          onChange=${(v) => store.set(join(ptr, k), v, "change when it's played")} /><//>`)}
        ${moves.length ? ["windup_anim", "attack_anim"].map((k) => html`<${Row} key=${k} ptr=${join(ptr, k)}
          label=${k === "windup_anim" ? "Tell's animation" : "Blow's animation"} help="Its body's own by default"><${Select}
          label=${k} options=${moves.map(([v]) => v)} labels=${moves.map(([, w]) => w)} value=${card[k]}
          blank="(its body's)" onChange=${(v) => (v ? store.set(join(ptr, k), v, "change how it moves") :
            store.remove(join(ptr, k), "change how it moves"))} /><//>`) : null}
        <${Row} ptr=${join(ptr, "weight")} label="Weight" help=${`How many times it's in a shuffled phase's deck,
          unless the phase gives its own (1 to ${t.deck_max})`}><${Stepper} label="its weight"
          value=${typeof card.weight === "number" ? card.weight : 1} min=${1} max=${t.deck_max}
          onChange=${(n) => store.set(join(ptr, "weight"), n, "edit its weight")} /><//>
      </div><//>` : null}
    <${Section} title="Who deals it" cls="cv-used">${dealing.length ? html`<ul class="uses">${dealing.map(
      (d) =>
      html`<li key=${d.ptr}><button type="button" class="use-link" onClick=${() => navigate(d.ptr)}>
        <span class="use-where">${whereOf(d.ptr, project)}</span>
        <span class="use-what">${!d.phases.length ? "one of its attacks" : html`in ${d.phases.length > 1 ? "phases" : "phase"} ${d.phases.map((n) => n + 1)
          .join(" and ")}`}</span></button></li>`)}</ul>` :
      html`<p class="uses-none">Nothing deals it yet: add it to a boss's phase, or to a creature's attacks.</p>`}<//>
    <${FormFallback} ptr=${ptr} />
  </div>`;
}

// The project's cards side by side (/cards)
export function CardsView() {
  const cards = useProject((p) => p && p.cards);
  const project = useProject();
  const t = useTables("boss");
  const names = Object.keys(cards && typeof cards === "object" ? cards : {});
  return html`<div class="bk cards-view">
    <p class="bk-lead">A boss's attacks are cards: each boss deals them in its phases, in turn or shuffled. A card
      here can be dealt by any boss.</p>
    <div class="deck-row">${names.map((n) => html`<${CardFace} key=${n} name=${n} card=${cards[n]} t=${t}
      onOpen=${() => navigate(join("/cards", n))}>
      <span class="cf-used">${(() => {
        const d = bossesDealing(n, project).length;
        return d ? `dealt by ${plural(d, "boss", "bosses")}` : "not dealt yet";
      })()}</span><${CardBadge} name=${n} /><//>`)}
      <button type="button" class="card-add" onClick=${() => navigate(join("/cards", addCard()))}>
        <${Glyph} name="plus" size=${20} /><span>A new card</span></button></div>
  </div>`;
}

function CardBadge({ name }) {
  return html`<${Badge} problems=${useProblems(join("/cards", name))} />`;
}

export { Button };
