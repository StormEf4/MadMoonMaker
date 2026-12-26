// Simple mode's boss (EASY.md; README.md, "Simple mode: characters"): a boss put in a room opens as its look in
// pictures, how hard it is (Easy, Normal or Hard: its health and its pause between attacks, in makerkit's ranges), its
// attacks as picture cards (added and taken away), "Gets angrier at half health" (a second phase), its title card, its
// music, what its fight refuses as switches, and what's left when it's beaten. An attack (/cards/NAME) opens as its
// picture and three sliders in plain words. The palette's Boss part puts one. Advanced mode's views stay as they are.
import { html } from "../lib/html.js";
import { get, join } from "../lib/pointer.js";
import { isSimple } from "../mode.js";
import { book, manifest, onManifest } from "../manifest.js";
import { navigate } from "../nav.js";
import { store, useProject } from "../store.js";
import { freshName } from "../refs.js";
import { registerView } from "../views.js";
import { SongSelect } from "../forms/songs.js";
import { registerPart } from "../rooms/palette.js";
import { fitsThing } from "../rooms/easy-parts.js";
import { Art } from "../ui/art.js";
import { sfx } from "../ui/sfx.js";
import { MessagePreview } from "../text/preview.js";
import { EzButton, EzHead, EzSection, Tiles, Toggle, WordSlider, arr, backToRoom, capital, obj, undoToast }
  from "../people/easy-ui.js";
import { putInRoom, spotOf } from "../people/easy.js";
import { modelOf, movesOf } from "../models/catalog.js";
import { Looks } from "../models/settings.js";
import { ATTACK_WORDS } from "./art.js";
import { AttackRow, KINDS, attackWords, kindOf, words3 } from "./attacks.js";
import { BodyPick, PosesPick, ToughPick, lookArt, lookAs, lookWords, setPose } from "./body.js";
import { MOVES } from "./creature.js";
import { FLAME, bodyOf, bosses, creatureOf, creatures, dealers, dealersBody, fightOf, fighter, isOot, likeOf, nameCards }
  from "./fighters.js";
import { asKind, numberOf } from "./cards.js";
import { readEntry } from "./boss.js";
import { hearts, plural, seconds, useTables } from "./common.js";

const PUT = /^\/scenes\/\d+\/rooms\/\d+\/put\/\d+$/;
const steps = (n) => Math.max(1, Math.round(n / 40));
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
// makerkit's ranges (parts.boss.tables), the same numbers while its worker loads
const HEALTH = (t) => (t && t.health) || [8, 1, 200];
const PAUSE = (t) => (t && t.pause) || [40, 10, 200];
const PHASE_CARDS = (t) => (t && t.phase_cards) || 6;
const DECK_MAX = (t) => (t && t.deck_max) || 12;

// How hard it is: its health and its pause between attacks (an angrier phase's pause a quarter shorter)
export function levels(t) {
  const [h, hlo, hhi] = HEALTH(t);
  const [p, plo, phi] = PAUSE(t);
  return {
    easy: { health: clamp(Math.round(h / 2), hlo, hhi), pause: clamp(Math.round(p * 1.5), plo, phi) },
    normal: { health: h, pause: p },
    hard: { health: clamp(h * 2, hlo, hhi), pause: clamp(Math.round(p / 2), plo, phi) },
  };
}
export const angrierPause = (pause, t) => clamp(Math.round(pause * 0.75), PAUSE(t)[1], PAUSE(t)[2]);
const LEVEL_WORDS = [["easy", "Easy", "Few blows to beat, and slow between attacks"],
  ["normal", "Normal", "A fair fight"], ["hard", "Hard", "Many blows to beat, and quick between attacks"]];

function levelOf(b, t) {
  const p0 = obj(arr(b.phases)[0]);
  const pause = typeof p0.pause === "number" ? p0.pause : PAUSE(t)[0];
  const health = typeof b.health === "number" ? b.health : HEALTH(t)[0];
  for (const [k, l] of Object.entries(levels(t))) if (l.health === health && l.pause === pause) return k;
  return null;
}

// The level whose numbers are nearest the boss's own (as a share of each, so health and pause weigh the same)
function nearestLevel(health, pause, t) {
  let best = "normal", bd = Infinity;
  for (const [k, l] of Object.entries(levels(t))) {
    const d = Math.abs(Math.log(Math.max(1, health) / Math.max(1, l.health))) +
      Math.abs(Math.log(Math.max(1, pause) / Math.max(1, l.pause)));
    if (d < bd) { bd = d; best = k; }
  }
  return best;
}

const waitWords = (frames) => {
  const s = frames / 20;
  return s < 1 ? "hardly a moment" : s < 1.6 ? "a moment" : s < 2.6 ? "a couple of seconds" : "a long while";
};
// The cards a boss deals: [{name, card, phases: [k...], entries}], by name (each card once), inline ones by place
function dealt(b, cards) {
  const out = [];
  arr(b.phases).forEach((ph, k) => arr(obj(ph).cards).forEach((c, j) => {
    const e = readEntry(c, cards);
    const known = e.name ? out.find((x) => x.name === e.name) : null;
    if (known) known.phases.push(k);
    else out.push({ name: e.name, card: e.card, phases: [k], at: [k, j] });
  }));
  return out;
}

const MUSIC = [["fight", undefined, "music:fight", "Fight", "The game's fight music"],
  ["big", "NA_BGM_BOSS", "music:big", "Big fight", "The game's big boss music"],
  ["room", null, "music:room", "The room's own", "No music of its own: the room's music goes on"]];
const REFUSE = [["heal", "refuse:heal", "No healing", "Potions, fairies and healing items don't work in this fight"],
  ["magic", "refuse:magic", "No magic refills", "Nothing refills Link's magic in this fight"],
  ["masks", "refuse:masks", "No masks", "Link can't wear masks or change form in this fight"],
  ["explosives", "refuse:explosives", "No bombs", "Bombs, bombchus and powder kegs don't work in this fight"]];

export function BossSimple({ ptr }) {
  const project = useProject((p) => p);
  const t = useTables("boss");
  const b = obj(get(project, ptr));
  const cards = obj(project.cards);
  const phases = arr(b.phases);
  const look = b.look || FLAME;
  const like = fighter(likeOf(look));
  const m = bodyOf(look) && modelOf(bodyOf(look).model);
  const health = typeof b.health === "number" ? b.health : HEALTH(t)[0];
  const p0 = obj(phases[0]);
  const pause = typeof p0.pause === "number" ? p0.pause : PAUSE(t)[0];
  const level = levelOf(b, t);
  const angry = phases.length >= 2;
  const attacks = dealt(b, cards);
  const reward = obj(b.reward);
  const set = (key, value, label) => store.set(join(ptr, key), value, label);

  const setLevel = (k) => {
    const l = levels(t)[k];
    store.batch(`make it ${k}`, () => {
      set("health", l.health);
      phases.forEach((ph, i) => store.set(join(ptr, "phases", String(i), "pause"), i === 0 ? l.pause :
        angrierPause(l.pause, t)));
    });
  };
  // The phases with room for one more card (a shuffled deck within its most)
  const roomy = phases.map((ph, i) => i).filter((i) => {
    const list = arr(obj(phases[i]).cards);
    const deck = list.reduce((n, c) => n + readEntry(c, cards).weight, 0);
    return list.length < PHASE_CARDS(t) && !(phases[i].order === "random" && deck + 1 > DECK_MAX(t));
  });
  const addAttack = (kind) => {
    const name = freshName("card", kind);
    store.batch("add an attack", () => {
      store.set("/cards", { ...obj(store.get("/cards")), [name]: asKind({}, kind, t || book) });
      for (const i of roomy) store.set(join(ptr, "phases", String(i), "cards"), [...arr(obj(phases[i]).cards), name]);
    });
  };
  const takeAway = (a) => {
    const left = phases.map((ph) => arr(obj(ph).cards).filter((c, j) => (a.name ? readEntry(c, cards).name !== a.name :
      !(a.at[1] === j && ph === phases[a.at[0]]))));
    store.batch("take an attack away", () => {
      left.forEach((list, i) => store.set(join(ptr, "phases", String(i), "cards"), list));
      if (a.name && !dealtAnywhere(store.project, a.name)) {
        const rest = { ...obj(store.get("/cards")) };
        delete rest[a.name];
        store.set("/cards", rest);
      }
    });
  };
  // An attack written in place opens once it's a card of the project's
  const nameIt = (a) => {
    let name = null;
    store.batch("make its attacks its own", () => phases.forEach((ph, i) => {
      const list = nameCards(arr(obj(ph).cards), likeOf(look) || "boss");
      if (i === a.at[0]) name = typeof list[a.at[1]] === "string" ? list[a.at[1]] : list[a.at[1]].card;
      store.set(join(ptr, "phases", String(i), "cards"), list);
    }));
    return name;
  };
  // Its own fight, as the ready-made one has it: its health, its phases, its attacks
  const fightLike = (key) => {
    const f = fightOf(key);
    if (!f) return;
    set("health", f.health);
    set("phases", f.phases);
  };
  // (a boss as it was just put, with nothing of its own yet, takes the whole of the one it's made)
  const fresh = phases.length === 1 && arr(p0.cards).length === 1 && Object.keys(obj(attacks[0] && attacks[0].card)).length === 1;
  const pickLike = (key) => store.batch("change its look", () => {
    set("look", key);
    if (fresh && fighter(key)) fightLike(key);
  });
  const move = p0.move || "chase";
  const setAngry = (on) => {
    if (on) {
      const p1 = { from: 0.5, order: "random", pause: angrierPause(pause, t),
                   cards: arr(p0.cards).map((c) => (typeof c === "string" ? c : c && c.card ? c.card : c)) };
      set("phases", [phases[0] || { cards: [] }, p1], "make it angrier at half health");
    } else {
      set("phases", [phases[0]], "keep it calm");
      undoToast("It stays the same all fight.");
    }
  };

  // Its title: a message of the title card's box
  const title = typeof b.title === "string" ? b.title : null;
  const msg = title ? obj(project.text)[title] : undefined;
  const titleWords = typeof msg === "string" ? msg : msg && typeof msg.text === "string" ? msg.text : "";
  const writeTitle = (words) => {
    if (title && msg !== undefined) {
      store.set(typeof msg === "string" ? join("/text", title) : join("/text", title, "text"), words, "write its title");
      return;
    }
    const name = freshName("message", "boss_title");
    store.batch("write its title", () => {
      store.set("/text", { ...obj(store.get("/text")), [name]: { text: words, box: "title" } });
      set("title", name);
    });
  };
  const music = MUSIC.find(([, v]) => v === b.music);
  const refuse = arr(b.refuse);
  const toggleRefuse = (k, on) => set("refuse", on ? [...refuse, k] : refuse.filter((r) => r !== k),
    on ? "refuse it in this fight" : "allow it in this fight");
  const setHeart = (on) => {
    if (on) {
      const flag = freshName("flag", `${reward.flag || "boss"}_heart`);
      store.batch("leave a heart container", () => {
        store.set("/flags", [...arr(store.get("/flags")), flag]);
        set("reward", { ...reward, heart: flag });
      });
    } else {
      const { heart, ...rest } = reward;
      store.batch("no heart container", () => {
        set("reward", rest);
        if (typeof heart === "string") store.set("/flags", arr(store.get("/flags")).filter((f) => f !== heart));
      });
    }
  };
  const setWarp = (on) => {
    const { warp, ...rest } = reward;
    set("reward", on ? { ...rest, warp: "back" } : rest, on ? "leave a blue warp" : "no blue warp");
  };

  // (numbers of its own: a lit Custom, and the level they're nearest)
  const levelHelp = (level ? "It" : `Its own numbers, nearest to ${LEVEL_WORDS.find(([k]) => k ===
    nearestLevel(health, pause, t))[1]}: it`) + ` takes ${plural(health, "sword blow")} to beat, and waits ` +
    `${waitWords(pause)} between attacks.`;
  const say = `${lookWords(look)}: it takes ${plural(health, "sword blow")} to beat and waits ${waitWords(pause)} between ` +
    `attacks${angry ? ". It gets angrier at half health." : "."}`;
  return html`<div class="ch ch-boss" data-easy="boss">
    <${EzHead} art=${lookArt(look)} name=${b.name || ""} placeholder="The boss's name"
      onName=${(v) => set("name", v, "name the boss")} say=${say} back=${backToRoom(project, ptr)} />
    <${EzSection} title="Its look" name="look">
      <${BodyPick} look=${look} as="boss" onLike=${pickLike} onModel=${(id) => lookAs(ptr, id, "change its look")} />
      <${WordSlider} name="scale" label="Its size" value=${typeof b.scale === "number" ? b.scale : 1} min=${0.25} max=${4}
        step=${0.05} ends=${["Small", "Huge"]} words=${(n) => (n === 1 ? "Its own size" : `${Math.round(n * 100)}%`)}
        onChange=${(n) => set("scale", n, "change its size")} />
      ${m ? html`<details class="md-fold" data-fold="poses"><summary>How it moves in each thing it does</summary>
        <${PosesPick} look=${look} onChange=${(p, a) => setPose(ptr, look, p, a)} /></details>` : null}
      ${m && obj(look).model ? html`<details class="md-fold" data-fold="looks"><summary>Its face and colours</summary>
        <${Looks} ptr=${join(ptr, "look")} t=${look} m=${{ ...m, anims: null }} /></details>` : null}
    <//>
    <${EzSection} title="How hard it is" name="level" help=${levelHelp}>
      <${Tiles} label="How hard it is" value=${level || "custom"} cls="wide" options=${[...LEVEL_WORDS.map(([k, w,
        tip]) => ({ id: k, art: `boss:${k}`, label: w, tip })), ...(level ? [] : [{ id: "custom", art: "boss:custom",
        label: "Custom", tip: "Its own numbers: they match none of the three. Pick one to use its numbers instead." }])]}
        onPick=${(k) => k !== "custom" && setLevel(k)} />
    <//>
    <${EzSection} title="When it can be hurt" name="tough">
      <${ToughPick} tough=${b.tough !== undefined ? b.tough : like && like.tough} onChange=${(x, label) => set("tough", x,
        label)} />
    <//>
    <${EzSection} title="Between its attacks" name="move">
      <${Tiles} label="Between its attacks" value=${move} options=${MOVES.map(([id, label, tip]) => ({ id, label, tip,
        art: "move:" + id }))} onPick=${(id) => store.batch("change how it goes", () => phases.forEach((_, i) =>
        store.set(join(ptr, "phases", String(i), "move"), id)))} />
    <//>
    <${EzSection} title="Its attacks" name="attacks" help="It uses these one after another. Click one to change it."
      actions=${like && like.boss ? html`<${EzButton} name="fight-like" art=${lookArt(likeOf(look))} title="Its health, its stages and its attacks, as the maker has them"
        onClick=${() => {
          store.batch("fight like " + like.name, () => fightLike(likeOf(look)));
          sfx("place");
          undoToast(`It fights like ${like.name}.`);
        }}>Fight like ${like.name}<//>` : null}>
      <${AttackRow} t=${t} full=${!roomy.length} open=${nameIt} takeAway=${takeAway} onAdd=${addAttack}
        attacks=${attacks.map((a) => ({ ...a, note: angry && a.phases.length === 1 ? (a.phases[0] === 0 ? (phases.length === 2 ?
          "Until it's angry" : "At first") : phases.length === 2 ? "Once it's angry" : "Later on") : null }))} />
      <${Toggle} art="boss:angry" name="angrier" label="Gets angrier at half health" on=${angry}
        tip="At half its health it attacks quicker, in any order" onChange=${setAngry} />
    <//>
    <${EzSection} title="Its title" name="title" help="Shown as the fight begins.">
      <input class="ch-title-input" value=${titleWords} placeholder="Its title, like The Great Frog"
        aria-label="Its title" onInput=${(e) => writeTitle(e.currentTarget.value)} />
      ${titleWords ? html`<div class="ch-title-preview"><${MessagePreview} text=${titleWords} box="title"
        manifest=${manifest} name=${title || "title"} scale=${1.4} /></div>` : null}
    <//>
    <${EzSection} title="Its music" name="music">
      <${Tiles} label="Its music" value=${music ? music[0] : "other"} cls="small"
        options=${[...MUSIC.map(([k, , art, w, tip]) => ({ id: k, art, label: w, tip })),
          { id: "other", art: "music:other", label: "Another song", tip: "Any song of either game's" }]}
        onPick=${(k) => {
          if (k === "other") {
            if (music) set("music", "NA_BGM_MAJORAS_WRATH", "change its music");
            return;
          }
          const m = MUSIC.find(([id]) => id === k);
          if (m[1] === undefined) {
            const { music: _, ...rest } = b;
            store.set(ptr, rest, "fight music");
          } else set("music", m[1], "change its music");
        }} />
      ${music ? null : html`<${SongSelect} class="ch-song" none=${null} label="Its song" value=${b.music}
        onChange=${(song) => set("music", song, "change its music")} />`}
    <//>
    <${EzSection} title="What Link can't use in this fight" name="refuse">
      <div class="ch-row">${REFUSE.map(([k, art, w, tip]) => html`<${Toggle} key=${k} name=${`refuse-${k}`} art=${art}
        label=${w} tip=${tip} on=${refuse.includes(k)} onChange=${(on) => toggleRefuse(k, on)} />`)}</div>
    <//>
    <${EzSection} title="When it's beaten" name="reward">
      <div class="ch-row">
        <${Toggle} name="heart" art="reward:heart" label="It leaves a heart container" on=${reward.heart != null}
          tip="Link gets one more heart" onChange=${setHeart} />
        <${Toggle} name="warp" art="reward:warp" label="A blue warp takes Link out" on=${!!reward.warp}
          tip="A blue light appears: stepping in takes Link back to where he came in" onChange=${setWarp} />
      </div>
    <//>
  </div>`;
}

const dealtAnywhere = (project, name) => dealers(project, name).length > 0;

const SPEED_WORDS = ["Slow", "Steady", "Fast", "Very fast"];
const WARN_WORDS = ["A flash", "Short", "Fair", "Long", "Very long"];
const STRONG = (d) => (d === 0 ? "Harmless" : `Takes ${hearts(d)}`);

const ELEMENT_WORDS = { plain: "Plain", fire: "Fire", ice: "Ice", shock: "Lightning", light: "Light", dark: "Shadow",
                        poison: "Poison", water: "Water" };
const ELEMENT_KINDS = ["volley", "beam", "breath", "rain", "orbs", "spin", "charge", "swipe", "slam", "burrow"];
const SPREAD_WORDS = [["stream", "One after another"], ["fan", "Side by side"], ["ring", "All round it"]];
const HOLD = { grab: "How long it holds him", rest: "How long it rests", vanish: "How long it's gone" };
const COUNT = { summon: ["How many it calls", "enemy", "enemies"], volley: ["How many shots", "shot"], rain: ["How many fall", "rock"],
                orbs: ["How many balls", "ball"], vanish: ["How many times", "time"] };
const RANGE = { summon: "How far round it", swipe: "How far it reaches", spin: "How wide it is", beam: "How thick it is",
                breath: "How far it reaches", rain: "How far round Link", burrow: "How far it's felt", vanish: "How far off it comes back" };
const Words = ({ list, value, onPick, name }) => html`<div class="wb-words" role="radiogroup" data-words=${name}>${list.map(
  ([id, w]) => html`<button type="button" key=${id} role="radio" aria-checked=${value === id} data-word=${id}
  class=${"wb-word" + (value === id ? " on" : "")} onClick=${() => {
    onPick(id);
    sfx("pick");
  }}>${w}</button>`)}</div>`;

export function AttackSimple({ ptr }) {
  const project = useProject((p) => p);
  const t = useTables("boss") || book;
  const card = obj(get(project, ptr));
  const name = ptr.split("/").pop();
  const kind = kindOf(card);
  const lim = (t.limits && t.limits[kind]) || {};
  const who = dealers(project, name)[0];
  const isBoss = who && obj(get(project, who)).kind === "boss";
  const back = who ? { label: isBoss ? "Back to the boss" : "Back to the creature", go: () => {
    navigate(who);
    sfx("open");
  } } : null;
  const put = (key, v, label) => (v === undefined ? store.remove(join(ptr, key), label) : store.set(join(ptr, key), v, label));
  const slider = (key, label, ends, wordsOf) => {
    const l = lim[key];
    if (!l || l[2] <= l[1]) return null;
    return html`<${WordSlider} name=${key} label=${label} value=${numberOf(card, key, t)} min=${l[1]} max=${l[2]}
      ends=${ends} words=${wordsOf} onChange=${(n) => put(key, n, `change ${label.toLowerCase()}`)} />`;
  };
  const body = dealersBody(project, name);
  const m = body && modelOf(body.model);
  const moves = m ? movesOf(m) : [];
  const anim = (key, label) => html`<label class="md-field"><span>${label}</span><select class="in" data-anim=${key}
    value=${card[key] || ""} onChange=${(e) => put(key, e.currentTarget.value || undefined, "change how it moves")}>
    <option value="">As it always does</option>${moves.map(([v, w]) => html`<option key=${v} value=${v}>${w}</option>`)}
    </select></label>`;
  const distance = card.far ? "near" : card.near ? "far" : "any";
  const called = card.creature !== undefined ? card.creature : null;
  const callable = [...Object.keys(obj(project.creatures)).map((k) => ({ id: k, art: lookArt(creatureOf(k, project).look),
    label: capital(k.replace(/_/g, " ")) })), ...creatures().map(([k, f]) => ({ id: k, art: "fighter:" + k, label: f.name }))];
  return html`<div class="ch ch-attack" data-easy="attack">
    <${EzHead} art=${`attack:${kind}`} name=${ATTACK_WORDS[kind][0]} say=${ATTACK_WORDS[kind][1] + "."} back=${back} />
    <${EzSection} title="What it does" name="kind">
      <${Tiles} label="What it does" value=${kind} options=${KINDS.map((k) => ({ id: k, art: `attack:${k}`,
        label: ATTACK_WORDS[k][0], tip: ATTACK_WORDS[k][1] }))}
        onPick=${(k) => store.set(ptr, asKind(card, k, t), "make it a " + ATTACK_WORDS[k][0].toLowerCase())} />
    <//>
    <${EzSection} title="How it hits" name="numbers">
      <div class="ch-big-card"><span class="ch-card-pic"><${Art} name=${`attack:${kind}`} size=${130}
        title=${ATTACK_WORDS[kind][0]} /></span>
        <div class="ch-sliders">
          ${slider("damage", "How strong", ["Harmless", "Fierce"], (n) => STRONG(n))}
          ${slider("speed", "How fast", ["Slow", "Fast"], (n) => words3(n, lim.speed[1], lim.speed[2], SPEED_WORDS))}
          ${slider("windup", "How long its warning lasts", ["Short", "Long"],
            (n) => words3(n, lim.windup[1], lim.windup[2], WARN_WORDS))}
          ${COUNT[kind] ? slider("count", COUNT[kind][0], ["Few", "Many"], (n) => plural(n, ...COUNT[kind].slice(1))) : null}
        </div></div>
      ${kind === "volley" ? html`<b class="bk-sub">How they fly</b><${Words} name="spread" list=${SPREAD_WORDS}
        value=${card.spread || "stream"} onPick=${(v) => put("spread", v, "change how they fly")} />` : null}
      ${kind === "grab" ? html`<b class="bk-sub">How it ends</b><${Words} name="finish" list=${[["throw", "It throws him"],
        ["crush", "It crushes him"]]} value=${card.finish || "throw"} onPick=${(v) => put("finish", v, "change how it ends")}
        />` : null}
      ${ELEMENT_KINDS.includes(kind) ? html`<b class="bk-sub">What it's made of</b><${Words} name="element"
        list=${arr(book.elements).map((e) => [e, ELEMENT_WORDS[e] || e])} value=${card.element || "plain"}
        onPick=${(v) => put("element", v === "plain" ? undefined : v, "change what it's made of")} />` : null}
    <//>
    ${kind === "summon" ? html`<${EzSection} title="Whom it calls" name="calls">
      <div class="bk-body-tiles"><${Tiles} label="Whom it calls" value=${called} options=${callable} onPick=${(k) => {
        const { actor, params, object, ...rest } = obj(store.get(ptr));
        store.set(ptr, { ...rest, creature: k }, "change whom it calls");
      }} /></div>
      ${called === null ? html`<p class="ch-help">It calls one of the game's own creatures now (${card.actor}).</p>` : null}
    <//>` : null}
    <${EzSection} title="When it uses it" name="when">
      <${Words} name="distance" list=${[["any", "Any time"], ["near", "Only when Link is close"], ["far",
        "Only when he's far off"]]} value=${distance} onPick=${(v) => store.batch("change when it uses it", () => {
          store.remove(join(ptr, "near"));
          store.remove(join(ptr, "far"));
          if (v === "near") put("far", 160);
          if (v === "far") put("near", 220);
        })} />
    <//>
    <details class="md-fold" data-fold="more"><summary>More about it</summary><div class="ch-sliders">
      ${RANGE[kind] || lim.range ? slider("range", RANGE[kind] || "How far it goes", ["Near", "Far"], (n) => plural(steps(n),
        "step")) : null}
      ${slider("hold", HOLD[kind] || "How long it goes on", ["Short", "Long"], (n) => seconds(n))}
      ${slider("recovery", "How long it rests after", ["Short", "Long"], (n) => seconds(n))}
      ${slider("grip", "How hard to wriggle free", ["Easy", "Hard"], (n) => ["", "Easy", "Firm", "Hard", "Hardly ever"][n])}
      ${slider("rally", "How often it strikes a ball back", ["Never", "Many"], (n) => (n ? plural(n, "time") : "Never"))}
      ${moves.length ? html`<div class="bk-poses">${anim("windup_anim", "Its warning")}${anim("attack_anim",
        "The attack")}</div>` : null}</div></details>
  </div>`;
}

registerView({
  id: "easy.boss",
  priority: 20,
  match: (ptr) => {
    if (!isSimple() || !PUT.test(ptr)) return null;
    const v = store.get(ptr);
    return v && typeof v === "object" && v.kind === "boss" ? {} : null;
  },
  component: BossSimple,
});
registerView({
  id: "easy.attack",
  priority: 20,
  match: (ptr) => {
    if (!isSimple() || !/^\/cards\/[^/]+$/.test(ptr)) return null;
    const v = store.get(ptr);
    return v && typeof v === "object" && !Array.isArray(v) ? {} : null;
  },
  component: AttackSimple,
});

// The palette's Boss: one boss to a room, with an attack of its own
registerPart({
  id: "boss",
  category: "boss",
  label: "Boss of your own",
  art: "boss:flame",
  tip: "A boss to beat. Choose its look and its attacks.",
  order: 0,
  fits: (ctx) => (arr(obj(ctx.room).put).some((x) => x && x.kind === "boss") ? "This room has its boss already." :
    fitsThing(ctx)),
  place: (ctx) => {
    const flag = freshName("flag", "boss_beaten");
    const card = freshName("card", "charge");
    return store.batch("put a boss", () => {
      store.set("/cards", { ...obj(store.get("/cards")), [card]: { kind: "charge" } });
      store.set("/flags", [...arr(store.get("/flags")), flag]);
      return putInRoom(ctx.ptr, { kind: "boss", ...spotOf(ctx), look: "flame", health: 8, phases: [{ cards: [card] }],
                                  reward: { flag } });
    });
  },
});

// The ready-made bosses, each with its own fight, its name on its title card
onManifest(() => bosses().forEach(([key, f], i) => registerPart({
  id: "boss:" + key, category: "boss", label: f.name, art: "fighter:" + key, order: (isOot(f) ? 100 : 300) + i,
  tip: `${f.name}, with its own attacks: open it to change anything`,
  fits: (ctx) => (arr(obj(ctx.room).put).some((x) => x && x.kind === "boss") ? "This room has its boss already." :
    fitsThing(ctx)),
  place: (ctx) => store.batch("put " + f.name, () => {
    const flag = freshName("flag", key + "_beaten");
    const title = freshName("message", key + "_title");
    store.set("/flags", [...arr(store.get("/flags")), flag]);
    store.set("/text", { ...obj(store.get("/text")), [title]: { text: f.name, box: "title" } });
    return putInRoom(ctx.ptr, { kind: "boss", ...spotOf(ctx), name: f.name, look: key, ...(f.boss_size ? { scale:
      f.boss_size } : {}), ...fightOf(key), title, reward: { flag } });
  }),
})));
export { attackWords };
