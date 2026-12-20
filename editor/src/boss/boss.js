// The boss (a room's {"kind": "boss"}): its look, size and health, its title card, its music, its phases (each a share
// of its health and a deck of the project's cards with their weights, side by side), what its fight refuses, and its
// reward and blue warp. The same editor is the boss's inspector (beside its room) and, given the middle, its view.
import { html } from "../lib/html.js";
import { get, join } from "../lib/pointer.js";
import { manifest } from "../manifest.js";
import { navigate } from "../nav.js";
import { store, useProject } from "../store.js";
import { useProblems } from "../checks.js";
import { Combo, Field, NumberInput, Row, Select, TextInput, fresh, schemaAt } from "../forms/index.js";
import { lists } from "../manifest.js";
import { Button, Menu } from "../ui/index.js";
import { MessagePreview } from "../text/preview.js";
import { CARD_KINDS, CardFace, addCard } from "./cards.js";
import { Choice, Glyph, Section, Slider, Stepper, plural, seconds, useTables, FormFallback } from "./common.js";

export const LOOKS = {
  flame: { label: "Flame", what: "A living flame: the kit's own stand-in, and the lightest" },
  odolwa: { label: "Odolwa", what: "Woodfall's masked jungle warrior, with his sword and shield" },
  gekko: { label: "Gekko", what: "The frog mini-boss who rides the Snapper and the Mad Jelly" },
  eeno: { label: "Eeno", what: "A snowman of the mountain's slopes, throwing snowballs" },
  dinolfos: { label: "Dinolfos", what: "A fire-breathing lizard warrior" },
  garo_master: { label: "Garo Master", what: "The cloaked ninja master of Ikana" },
  white_wolfos: { label: "White Wolfos", what: "A wolf of the snow, quick to pounce" },
};

export const REFUSALS = {
  heal: { label: "Healing", what: "Potions, fairies and the project's healing items" },
  magic: { label: "Magic refills", what: "Whatever restores his magic" },
  masks: { label: "Masks", what: "Every mask and transformation" },
  explosives: { label: "Explosives", what: "Bombs, bombchus and powder kegs" },
};

const arr = (v) => (Array.isArray(v) ? v : []);
const obj = (v) => (v && typeof v === "object" && !Array.isArray(v) ? v : {});
const own = (card) => (card && typeof card.weight === "number" ? card.weight : 1);
const pct = (share) => `${Math.round(share * 100)}%`;

// A phase's card, read: its name (null for one written in place), the card, its weight in this phase
export function readEntry(c, cards) {
  if (typeof c === "string") return { name: c, card: cards[c], weight: own(cards[c]) };
  if (c && typeof c === "object" && typeof c.card === "string") {
    return { name: c.card, card: cards[c.card], weight: typeof c.weight === "number" ? c.weight : own(cards[c.card]) };
  }
  return { name: null, card: c, weight: own(c), inline: true };
}

// A phase's card with a weight of its own: the card's name alone when it's the card's own weight
function weighted(c, w, cards) {
  if (typeof c === "string" || (c && typeof c === "object" && typeof c.card === "string")) {
    const name = typeof c === "string" ? c : c.card;
    return w === own(cards[name]) ? name : { card: name, weight: w };
  }
  const out = { ...c, weight: w };
  if (w === 1) delete out.weight;
  return out;
}

// Each phase's start: the share of its health it's dealt from (the first, its whole health)
const startOf = (ph, k) => (k === 0 ? 1 : ph && typeof ph.from === "number" ? ph.from : 0);

// The boss's health, full to beaten, cut where each phase begins: the fight at a glance
function HealthStrip({ phases, health }) {
  const starts = phases.map(startOf);
  const blows = typeof health === "number" && health > 0 ? health : 8;
  return html`<div class="health">
    <div class="hs-bar" role="img" aria-label=${`${plural(blows, "blow")} in ${plural(phases.length, "phase")}`}>
      ${starts.map((s, k) => {
        const end = k + 1 < starts.length ? starts[k + 1] : 0;
        return html`<div key=${k} class=${"hs-seg ph-" + k} style=${`flex: ${Math.max(0.0001, s - end)} 0 0`}
          title=${`Phase ${k + 1}: from ${pct(s)} of its health`}><span>Phase ${k + 1}</span></div>`;
      })}
      ${blows <= 60 ? html`<div class="hs-ticks">${Array.from({ length: blows - 1 }, (_, i) => html`<i key=${i}
        style=${`left: ${((i + 1) * 100) / blows}%`} />`)}</div>` : null}
    </div>
    <div class="hs-ends"><span>Full health</span><span>Beaten</span></div>
  </div>`;
}

function LookPick({ value, onChange, t }) {
  const biggest = t ? Math.max(1, ...Object.values(t.looks).map((l) => l.size)) : 1;
  return html`<div class="look-tiles" role="radiogroup" aria-label="its look">${Object.entries(LOOKS).map(([k, l]) => {
    const size = t && t.looks[k] ? t.looks[k].size : null;
    return html`<button key=${k} type="button" role="radio" aria-checked=${k === value} data-look=${k}
      class=${"look-tile" + (k === value ? " on" : "")} title=${l.what} onClick=${() => k !== value && onChange(k)}>
      <b>${l.label}</b><span class="lt-what">${l.what}</span>
      ${size === null ? null : html`<span class="lt-cost" title="Its object, in the room's object space">
        <i style=${`width: ${Math.max(2, (size * 100) / biggest)}%`} />
        <em>${size ? `${Math.round(size / 1024)} KB of the room's objects` : "no object of its own"}</em></span>`}
    </button>`;
  })}</div>`;
}

// One card of a phase's deck: its face, its weight and its share
function DeckCard({ ptr, k, j, entry, total, turn, count, cards, t, onWeight }) {
  const problems = useProblems(join(ptr, "phases", k, "cards", j));
  const share = total ? entry.weight / total : 0;
  const move = (d) => store.move(join(ptr, "phases", k, "cards", j), join(ptr, "phases", k, "cards", j + d),
                                 "move a card");
  return html`<${CardFace} name=${entry.name} card=${entry.card} t=${t}
    cls=${"deck-card" + (problems.some((d) => d.level === "error") ? " bad" : "")}
    onOpen=${entry.name ? () => navigate(join("/cards", entry.name)) : null}>
    <div class="dc-weight" data-ptr=${join(ptr, "phases", k, "cards", j)}>
      <span class="dc-label">Weight</span>
      <${Stepper} label=${"the weight of " + (entry.name || "this card")} value=${entry.weight} min=${1}
        max=${t ? t.deck_max : 12} onChange=${onWeight} />
    </div>
    <div class=${"dc-share" + (turn ? " turn" : "")}>
      <span class="dc-bar"><i style=${`width: ${turn ? 100 / count : share * 100}%`} /></span>
      <span class="dc-words">${turn ? "once a round, in turn" : `${entry.weight} in ${total}: ${pct(share)}`}</span>
    </div>
    ${problems.length ? html`<p class="dc-problem">${problems[0].message}</p>` : null}
    <div class="dc-actions">
      <button type="button" class="dc-b" title="Deal it earlier" aria-label="earlier" disabled=${j === 0}
        onClick=${() => move(-1)}><${Glyph} name="left" /></button>
      <button type="button" class="dc-b" title="Deal it later" aria-label="later" disabled=${j === count - 1}
        onClick=${() => move(1)}><${Glyph} name="right" /></button>
      <button type="button" class="dc-b dc-x" title="Take it out of this phase" aria-label="take it out"
        disabled=${count <= 1} onClick=${() => store.remove(join(ptr, "phases", k, "cards", j), "take out a card")}>
        <${Glyph} name="minus" /></button>
    </div>
  <//>`;
}

function Phase({ ptr, k, phase, phases, cards, t, health }) {
  const pp = join(ptr, "phases", k);
  const list = arr(phase.cards);
  const entries = list.map((c) => readEntry(c, cards));
  const turn = (phase.order || "turn") === "turn";
  const total = entries.reduce((n, e) => n + e.weight, 0);
  const deckMax = t ? t.deck_max : 12;
  const most = t ? t.phase_cards : 6;
  const start = startOf(phase, k);
  const before = startOf(phases[k - 1], k - 1);
  const blows = typeof health === "number" ? health : 8;
  const problems = useProblems(pp, true);
  const deckProblems = useProblems(join(pp, "cards"), true);
  const names = Object.keys(cards);
  const put = (name) => store.insert(join(pp, "cards", "-"), name, "add a card");
  const setWeight = (j, w) => store.set(join(pp, "cards", j), weighted(list[j], w, cards), "change a card's weight");
  const addNew = (kind) => store.batch("add a new card", () => put(addCard(kind)));
  const menu = [...names.map((n) => ({ id: "card:" + n, label: n, hint: cards[n] && CARD_KINDS[cards[n].kind] ?
      CARD_KINDS[cards[n].kind].label : "", onClick: () => put(n) })), names.length ? null : undefined,
    ...Object.entries(CARD_KINDS).map(([kind, w]) => ({ id: "new:" + kind, label: "A new " + w.label.toLowerCase() +
      " card", onClick: () => addNew(kind) }))].filter((x) => x !== undefined);
  return html`<section class=${"phase ph-" + k} data-phase=${k} data-ptr=${pp}>
    <header class="ph-head">
      <h4><span class=${"ph-dot ph-" + k} />Phase ${k + 1}</h4>
      <span class="ph-from">${k === 0 ? "From its whole health" : `From ${pct(start)} of its health: ${
        plural(Math.max(1, Math.round(start * blows)), "blow")} left`}</span>
      ${phases.length > 1 ? html`<${Button} small icon="trash" title="Take this phase out"
        onClick=${() => store.remove(pp, "take out phase " + (k + 1))}>Remove<//>` : null}
    </header>
    ${problems.length ? html`<div class="bk-problems">${problems.map((d) => html`<p class=${d.level}>${d.message}</p>`)}
      </div>` : null}
    <div class="ph-rules">
      ${k > 0 ? html`<label class="ph-rule" data-ptr=${join(pp, "from")}><span>It begins at</span>
        <${Slider} label="the share of its health it begins at" value=${phase.from} fallback=${0.5} step=${0.05}
          min=${0.05} max=${Math.max(0.05, Math.round((before - 0.05) * 100) / 100)}
          onChange=${(n) => store.set(join(pp, "from"), Math.round(n * 100) / 100, "change when a phase begins")} />
        </label>` : null}
      <div class="ph-rule" data-ptr=${join(pp, "order")}><span>Its cards are dealt</span>
        <${Choice} label="how its cards are dealt" value=${turn ? "turn" : "random"} onChange=${(v) =>
          store.set(join(pp, "order"), v, "change how a phase deals")} options=${[
          { id: "turn", label: "In turn", help: "Each card once a round, in the order they're laid out" },
          { id: "random", label: "Shuffled", help: "A shuffled deck: each card as many times as its weight" }]} />
      </div>
      <label class="ph-rule" data-ptr=${join(pp, "pause")}><span>A pause between cards</span>
        <${Slider} label="the pause between cards, in frames" value=${phase.pause} fallback=${40} min=${10} max=${200}
          onChange=${(n) => store.set(join(pp, "pause"), n, "change a phase's pause")} />
        <em>${seconds(typeof phase.pause === "number" ? phase.pause : 40)}</em></label>
      <label class="ph-rule" data-ptr=${join(pp, "speed")}><span>Its walk between them</span>
        <${Slider} label="its walking speed, units a frame" value=${phase.speed} fallback=${2.5} step=${0.5} min=${0.5}
          max=${8} onChange=${(n) => store.set(join(pp, "speed"), n, "change a phase's walk")} />
        <em>units a frame</em></label>
    </div>
    <div class="ph-deck-head">
      <span>${turn ? `${plural(list.length, "card")}, dealt in turn` : `A deck of ${total}: each card dealt as often as
        its weight`}${turn ? null : html` <em class=${total > deckMax ? "over" : ""}>(${deckMax} at most)</em>`}</span>
      ${list.length < most ? html`<${Menu} label="Add a card" icon="plus" items=${menu} id=${"add-card-" + k} />` :
        html`<span class="ph-full">${most} cards: a phase's most</span>`}
    </div>
    ${deckProblems.length ? html`<div class="bk-problems">${deckProblems.map((d) => html`<p class=${d.level}>
      ${d.message}</p>`)}</div>` : null}
    <div class="deck-row">${entries.map((e, j) => html`<${DeckCard} key=${j + ":" + (e.name || "")} ptr=${ptr} k=${k}
      j=${j} entry=${e} total=${total} turn=${turn} count=${list.length} cards=${cards} t=${t}
      onWeight=${(w) => setWeight(j, w)} />`)}</div>
  </section>`;
}

const WARPS = [
  { id: "none", label: "No blue warp" },
  { id: "back", label: "Back where Link came into the scene" },
  { id: "scene", label: "To a spawn of one of the project's scenes" },
  { id: "game", label: "To an entrance of the game's" },
];

function WarpPick({ ptr, value }) {
  const scenes = useProject((p) => arr(p && p.scenes));
  const mode = value === undefined || value === false ? "none" : value === true || value === "back" ? "back" :
    value && typeof value === "object" ? ("game" in value ? "game" : "scene") : "none";
  const names = scenes.map((s) => s && s.name).filter((n) => typeof n === "string");
  const sc = mode === "scene" ? scenes.find((s) => s && s.name === value.scene) : null;
  const spawns = arr(sc && sc.spawns);
  const set = (v, label = "change its blue warp") => (v === undefined ? store.remove(ptr, label) :
    store.set(ptr, v, label));
  return html`<div class="pick warp-pick">
    <${Select} label="its blue warp" options=${WARPS.map((w) => w.id)} labels=${WARPS.map((w) => w.label)}
      value=${mode} onChange=${(m) => set(m === "none" ? undefined : m === "back" ? "back" : m === "scene" ?
        { scene: names[0] || "", spawn: 0 } : { game: "SOUTH_CLOCK_TOWN", spawn: 0 })} />
    ${mode === "scene" ? html`<${Select} label="its scene" options=${names} value=${value.scene}
        onChange=${(n) => set({ ...value, scene: n, spawn: 0 })} blank="(choose a scene)" />
      <${Select} label="its spawn" options=${spawns.map((_, i) => i)} value=${value.spawn === undefined ? 0 :
        value.spawn} labels=${spawns.map((s, i) => `spawn ${i + 1}${s && s.room !== undefined ? ", in " + s.room :
        ""}`)} onChange=${(n) => set({ ...value, spawn: n })} />` : null}
    ${mode === "game" ? html`<${Combo} value=${value.game} list=${lists.entrances} listId="dl-entrances"
        label="the game's entrance" placeholder="SOUTH_CLOCK_TOWN" onChange=${(n) => set({ ...value, game: n })} />
      <${NumberInput} small value=${value.spawn} s=${{ type: "integer", minimum: 0, maximum: 31 }} label="its spawn"
        placeholder="0" onChange=${(n) => set({ ...value, spawn: n })} />` : null}
  </div>`;
}

// The project's first flag's name (a new heart container's, until the maker picks one), or "" with none
const firstFlag = (p) => {
  const f = arr(p && p.flags)[0];
  return typeof f === "string" ? f : f && typeof f.name === "string" ? f.name : "";
};

const textOf = (m) => (typeof m === "string" ? m : m && typeof m.text === "string" ? m.text : "");

function TitleCard({ ptr, title, project }) {
  const msg = typeof title === "string" ? obj(project.text)[title] : undefined;
  const has = msg !== undefined;
  const write = (words) => store.set(typeof msg === "string" ? join("/text", title) : join("/text", title, "text"),
                                     words, "write its title");
  const make = () => {
    const name = fresh(Object.keys(obj(project.text)), "boss_title");
    store.batch("give it a title", () => {
      if (!project.text || typeof project.text !== "object") store.set("/text", {});
      store.insert(join("/text", name), "A New Foe");
      store.set(join(ptr, "title"), name);
    });
  };
  return html`<div class="title-card">
    <${Field} sref=${schemaAt(join(ptr, "title"), project)} ptr=${join(ptr, "title")} label="Its title card" />
    ${has ? html`<div class="tc-words"><${TextInput} label="its title's words" value=${textOf(msg)} onChange=${write} />
        <${Button} small icon="link" title="The message's own view" onClick=${() => navigate(join("/text", title))}>
        The message<//></div>
      <div class="tc-preview"><${MessagePreview} text=${textOf(msg)} box="title" manifest=${manifest} name=${title}
        scale=${1} /></div>` :
      html`<p class="bk-note">No title card yet. <button type="button" class="linkish" onClick=${make}>Write one
        </button>
        </p>`}
  </div>`;
}

export function BossEditor({ ptr, wide = true }) {
  const boss = useProject((p) => get(p, ptr));
  const project = useProject();
  const t = useTables("boss");
  const cards = obj(project.cards);
  const b = obj(boss);
  const phases = arr(b.phases);
  const reward = obj(b.reward);
  const refuse = arr(b.refuse);
  const most = t ? t.phases_max : 4;
  const set = (key, v, label) => store.set(join(ptr, key), v, label);
  const addPhase = () => {
    const last = startOf(phases[phases.length - 1], phases.length - 1);
    const from = Math.max(0.05, Math.round((last / 2) * 20) / 20);
    store.batch("add a phase", () => {
      let first = Object.keys(obj(store.get("/cards")))[0];
      if (!first) first = addCard("charge");
      store.insert(join(ptr, "phases", "-"), { from: from < last ? from : last / 2, order: "random", cards: [first] });
    });
  };
  const toggle = (r) => {
    const next = refuse.includes(r) ? refuse.filter((x) => x !== r) :
      Object.keys(REFUSALS).filter((x) => x === r || refuse.includes(x));
    if (next.length) set("refuse", next, "change what its fight refuses");
    else store.remove(join(ptr, "refuse"), "change what its fight refuses");
  };
  const looks = html`<${LookPick} value=${b.look || "flame"} t=${t} onChange=${(l) => set("look", l, "change its look")}
    />`;
  return html`<div class=${"bk boss" + (wide ? " wide" : " narrow")} data-boss=${ptr}>
    <div class="boss-head">
      <input class="in boss-name" aria-label="its name" placeholder="Its name, for you"
        title="Its name in the editor: the game shows its title card"
        value=${typeof b.name === "string" ? b.name : ""} onInput=${(e) => (e.currentTarget.value ? set("name",
          e.currentTarget.value, "name it") : store.remove(join(ptr, "name"), "name it"))} />
      ${wide ? null : html`<${Button} small icon="panel" title="Show the boss in the middle, with room for its cards"
        onClick=${() => navigate(ptr)}>Open<//>`}
    </div>
    <${HealthStrip} phases=${phases} health=${b.health} />
    <div class="boss-cols">
      <div class="boss-who">
        <${Section} title="Its look">${looks}
          <div class="form"><${Row} ptr=${join(ptr, "scale")} label="Its size"
            problems=${useProblems(join(ptr, "scale"))}
            help="1 is the game's own size"><${Slider} label="its size" value=${b.scale} fallback=${1} min=${0.25}
              max=${4} step=${0.05} onChange=${(n) => set("scale", n, "change its size")} /><//>
          <${Row} ptr=${join(ptr, "health")} label="Its health" problems=${useProblems(join(ptr, "health"))}
            help="Blows of any sword, each one (1 to 200)"><div class="num-row">
            <${Slider} label="its health, in blows" value=${b.health} fallback=${8} min=${1} max=${200}
              onChange=${(n) => set("health", n, "change its health")} /><span class="num-words">${plural(
              typeof b.health === "number" ? b.health : 8, "blow")}</span></div><//></div><//>
        <${Section} title="Its entrance"><${TitleCard} ptr=${ptr} title=${b.title} project=${project} />
          <div class="form"><${Field} sref=${schemaAt(join(ptr, "music"), project)} ptr=${join(ptr, "music")}
            label="Its music" /></div>
          <p class="bk-note">${b.music === undefined ? "The game's mini-boss theme, unless another is chosen." :
            b.music === null ? "No theme of its own: the scene's music goes on." : ""}</p><//>
      </div>
      <div class="boss-fight">
        <${Section} title="Its phases" note=${`${plural(phases.length, "phase")}, ${most} at most: each from a share of
          its health on, dealing its own cards`} actions=${phases.length < most ? html`<${Button} small icon="plus"
          onClick=${addPhase} id="add-phase">Add a phase<//>` : null}>
          ${phases.map((ph, k) => html`<${Phase} key=${k} ptr=${ptr} k=${k} phase=${obj(ph)} phases=${phases}
            cards=${cards} t=${t} health=${b.health} />`)}<//>
        <${Section} title="What Link can't use in its fight" note="Greyed on his buttons while it fights; everything
          works again once it's over">
          <div class="refusals" data-ptr=${join(ptr, "refuse")}>${Object.entries(REFUSALS).map(([r, w]) => html`<button
            type="button" key=${r} class=${"refusal" + (refuse.includes(r) ? " on" : "")} aria-pressed=${refuse
            .includes(r)} data-refuse=${r} onClick=${() => toggle(r)}><b>${w.label}</b><span>${w.what}</span>
            </button>`)}</div><//>
        <${Section} title="When it's beaten">
          <div class="form">
            <${Field} sref=${schemaAt(join(ptr, "reward", "flag"), project)} ptr=${join(ptr, "reward", "flag")}
              label="It sets" />
            <${Row} ptr=${join(ptr, "reward", "heart")} label="A heart container"
              help="Out until its flag is set, as Link takes it" problems=${useProblems(join(ptr, "reward", "heart"))}>
              <label class="check"><input type="checkbox" checked=${reward.heart !== undefined}
                aria-label="a heart container" onChange=${(e) => (e.currentTarget.checked ?
                  store.set(join(ptr, "reward", "heart"), firstFlag(project), "give a heart container") :
                  store.remove(join(ptr, "reward", "heart"), "no heart container"))} />
                <span>${reward.heart !== undefined ? "yes, until" : "no"}</span></label>
              ${reward.heart !== undefined ? html`<${Field} sref=${schemaAt(join(ptr, "reward", "heart"), project)}
                ptr=${join(ptr, "reward", "heart")} label="this flag is set" />` : null}<//>
            <${Row} ptr=${join(ptr, "reward", "warp")} label="A blue warp"
              help="Out of the arena once it's beaten" problems=${useProblems(join(ptr, "reward", "warp"))}>
              <${WarpPick} ptr=${join(ptr, "reward", "warp")} value=${reward.warp} /><//>
          </div><//>
      </div>
    </div>
    <${FormFallback} ptr=${ptr} />
  </div>`;
}

export function BossInspector({ ptr }) {
  return html`<${BossEditor} ptr=${ptr} wide=${false} />`;
}

export function BossView({ ptr }) {
  return html`<${BossEditor} ptr=${ptr} wide=${true} />`;
}
