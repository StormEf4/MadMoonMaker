// Simple mode's boss (EASY.md; README.md, "Simple mode: characters"): a boss put in a room opens as its look in
// pictures, how hard it is (Easy, Normal or Hard: its health and its pause between attacks, in makerkit's ranges), its
// attacks as picture cards (added and taken away), "Gets angrier at half health" (a second phase), its title card, its
// music, what its fight refuses as switches, and what's left when it's beaten. An attack (/cards/NAME) opens as its
// picture and three sliders in plain words. The palette's Boss part puts one. Advanced mode's views stay as they are.
import { html, useState } from "../lib/html.js";
import { get, join } from "../lib/pointer.js";
import { isSimple } from "../mode.js";
import { manifest } from "../manifest.js";
import { navigate } from "../nav.js";
import { store, useProject } from "../store.js";
import { freshName } from "../refs.js";
import { registerView } from "../views.js";
import { registerPart } from "../rooms/palette.js";
import { fitsThing } from "../rooms/easy-parts.js";
import { Art } from "../ui/art.js";
import { sfx } from "../ui/sfx.js";
import { MessagePreview } from "../text/preview.js";
import { EzHead, EzSection, Tiles, Toggle, WordSlider, arr, backToRoom, capital, obj, undoToast } from "../people/easy-ui.js";
import { putInRoom, spotOf } from "../people/easy.js";
import { ATTACK_WORDS, BOSS_LOOK_WORDS } from "./art.js";
import { asKind, numberOf } from "./cards.js";
import { readEntry } from "./boss.js";
import { hearts, plural, useTables } from "./common.js";

const PUT = /^\/scenes\/\d+\/rooms\/\d+\/put\/\d+$/;
const KINDS = ["charge", "slam", "volley", "summon", "grab"];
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
const words3 = (v, lo, hi, list) => list[hi <= lo ? 0 : Math.min(list.length - 1, Math.floor(((v - lo) / (hi - lo)) *
  list.length))];

// A card in a few words ("Strong and quick", "Calls 2 enemies")
export function attackWords(card, t) {
  const kind = card && KINDS.includes(card.kind) ? card.kind : "charge";
  const d = numberOf(card, "damage", t);
  const strong = d === 0 ? "harmless" : d <= 8 ? "light" : d <= 16 ? "strong" : d <= 40 ? "fierce" : "deadly";
  const lim = t && t.limits[kind] && t.limits[kind].speed;
  const fast = lim && lim[2] > lim[1] ? words3(numberOf(card, "speed", t), lim[1], lim[2], ["slow", "steady", "fast"]) :
    "";
  if (kind === "summon") return `Calls ${plural(numberOf(card, "count", t) || 1, "enemy", "enemies")}`;
  if (kind === "volley") return capital(`${plural(numberOf(card, "count", t) || 1, strong + " shot")}, ${fast}`);
  return capital(fast ? `${strong} and ${fast}` : strong);
}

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

export function BossSimple({ ptr }) {
  const project = useProject((p) => p);
  const t = useTables("boss");
  const b = obj(get(project, ptr));
  const cards = obj(project.cards);
  const phases = arr(b.phases);
  const look = BOSS_LOOK_WORDS.find(([k]) => k === (b.look || "flame")) || BOSS_LOOK_WORDS[0];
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
      store.set("/cards", { ...obj(store.get("/cards")), [name]: asKind({}, kind, t) });
      for (const i of roomy) store.set(join(ptr, "phases", String(i), "cards"), [...arr(obj(phases[i]).cards), name]);
    });
    sfx("place");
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
    sfx("erase");
    undoToast(`${ATTACK_WORDS[obj(a.card).kind] ? ATTACK_WORDS[a.card.kind][0] : "The attack"} taken away.`);
  };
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
  const say = `A ${look[1].toLowerCase()} that takes ${plural(health, "sword blow")} to beat and waits ${waitWords(pause)} between ` +
    `attacks${angry ? ". It gets angrier at half health." : "."}`;
  return html`<div class="ch ch-boss" data-easy="boss">
    <${EzHead} art=${`boss:${look[0]}`} name=${b.name || ""} placeholder="The boss's name"
      onName=${(v) => set("name", v, "name the boss")} say=${say} back=${backToRoom(project, ptr)} />
    <${EzSection} title="Its look" name="look">
      <${Tiles} label="Its look" value=${look[0]} options=${BOSS_LOOK_WORDS.map(([k, w, tip]) => ({ id: k,
        art: `boss:${k}`, label: w, tip }))} onPick=${(k) => set("look", k, "change its look")} />
    <//>
    <${EzSection} title="How hard it is" name="level" help=${levelHelp}>
      <${Tiles} label="How hard it is" value=${level || "custom"} cls="wide" options=${[...LEVEL_WORDS.map(([k, w,
        tip]) => ({ id: k, art: `boss:${k}`, label: w, tip })), ...(level ? [] : [{ id: "custom", art: "boss:custom",
        label: "Custom", tip: "Its own numbers: they match none of the three. Pick one to use its numbers instead." }])]}
        onPick=${(k) => k !== "custom" && setLevel(k)} />
    <//>
    <${EzSection} title="Its attacks" name="attacks" help="It uses these one after another. Click one to change it.">
      <div class="ch-attacks">
        ${attacks.map((a) => {
          const kind = obj(a.card).kind;
          const word = ATTACK_WORDS[kind] ? ATTACK_WORDS[kind][0] : "Attack";
          const only = angry && a.phases.length === 1 ? (a.phases[0] === 0 ? "Until it's angry" : "Once it's angry") :
            "";
          return html`<div class="ch-card" role="button" tabindex="0" data-card=${a.name || ""} data-kind=${kind}
            title=${a.name ? `Change this ${word.toLowerCase()}` : word}
            onClick=${() => a.name && (navigate(join("/cards", a.name)), sfx("open"))}
            onKeyDown=${(e) => e.key === "Enter" && a.name && navigate(join("/cards", a.name))}>
            <span class="ch-card-pic"><${Art} name=${`attack:${kind}`} size=${88} title=${word} /></span>
            <span class="ch-card-words"><b>${word}</b><span>${attackWords(a.card, t)}</span>
              ${only ? html`<span class="ch-note">${only}</span>` : null}</span>
            ${attacks.length > 1 ? html`<button type="button" class="ch-x" data-act="take-away" title="Take it away"
              aria-label="Take it away" onClick=${(e) => {
                e.stopPropagation();
                takeAway(a);
              }}>×</button>` : null}
          </div>`;
        })}
        <${AddAttack} disabled=${!roomy.length} onAdd=${addAttack} />
      </div>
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
          ...(music ? [] : [{ id: "other", art: "music:other", label: "Another song", tip: "A song chosen in advanced mode",
            disabled: true }])]}
        onPick=${(k) => {
          const m = MUSIC.find(([id]) => id === k);
          if (m[1] === undefined) {
            const { music: _, ...rest } = b;
            store.set(ptr, rest, "fight music");
          } else set("music", m[1], "change its music");
        }} />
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

// Whether any boss deals a card by its name
function dealtAnywhere(project, name) {
  let found = false;
  const walk = (v) => {
    if (found || !v || typeof v !== "object") return;
    if (Array.isArray(v)) return v.forEach(walk);
    if (v.kind === "boss") {
      for (const ph of arr(v.phases)) for (const c of arr(obj(ph).cards)) {
        if (c === name || (c && c.card === name)) found = true;
      }
    }
    for (const k of ["scenes", "rooms", "put", "places", "add"]) if (v[k] !== undefined) walk(v[k]);
  };
  walk(project);
  return found;
}

// The bosses that deal a card: their pointers
function dealers(project, name) {
  const out = [];
  const walk = (v, p) => {
    if (!v || typeof v !== "object") return;
    if (Array.isArray(v)) return v.forEach((x, i) => walk(x, `${p}/${i}`));
    if (v.kind === "boss" && arr(v.phases).some((ph) => arr(obj(ph).cards).some((c) => c === name ||
      (c && c.card === name)))) out.push(p);
    for (const k of ["scenes", "rooms", "put", "places", "add"]) if (v[k] !== undefined) walk(v[k], `${p}/${k}`);
  };
  walk(project, "");
  return out;
}

const SPEED_WORDS = ["Slow", "Steady", "Fast", "Very fast"];
const WARN_WORDS = ["A flash", "Short", "Fair", "Long", "Very long"];
const STRONG = (d) => (d === 0 ? "Harmless" : `Takes ${hearts(d)}`);

export function AttackSimple({ ptr }) {
  const project = useProject((p) => p);
  const t = useTables("boss");
  const card = obj(get(project, ptr));
  const name = ptr.split("/").pop();
  const kind = KINDS.includes(card.kind) ? card.kind : "charge";
  const lim = (t && t.limits[kind]) || {};
  const boss = dealers(project, name)[0];
  const back = boss ? { label: "Back to the boss", go: () => {
    navigate(boss);
    sfx("open");
  } } : null;
  const slider = (key, label, ends, wordsOf) => {
    const l = lim[key];
    if (!l || l[2] <= l[1]) return null;
    return html`<${WordSlider} name=${key} label=${label} value=${numberOf(card, key, t)} min=${l[1]} max=${l[2]}
      ends=${ends} words=${wordsOf} onChange=${(n) => store.set(join(ptr, key), n, `change ${label.toLowerCase()}`)} />`;
  };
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
          ${t ? html`
            ${slider("damage", "How strong", ["Harmless", "Fierce"], (n) => STRONG(n))}
            ${slider("speed", "How fast", ["Slow", "Fast"], (n) => words3(n, lim.speed[1], lim.speed[2], SPEED_WORDS))}
            ${slider("windup", "How long its warning lasts", ["Short", "Long"],
              (n) => words3(n, lim.windup[1], lim.windup[2], WARN_WORDS))}
            ${slider("count", kind === "summon" ? "How many it calls" : "How many shots", ["Few", "Many"],
              (n) => (kind === "summon" ? plural(n, "enemy", "enemies") : plural(n, "shot")))}` :
            html`<p class="ch-help">Getting ready...</p>`}
        </div></div>
    <//>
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
  label: "Boss",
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
