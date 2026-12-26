// An item of the project's (/items/N): its name, its icon (painted in IconPainter, or one of the game's), its box as
// it's held up, what it does (its use, each with its numbers in words), whether a fight allows it (its own rule, and
// the bosses whose fights refuse what it does), and where Link gets it (its pickups, a shop, a talk), each a link.
import { html, useMemo } from "../lib/html.js";
import { get, join } from "../lib/pointer.js";
import { manifest } from "../manifest.js";
import { navigate } from "../nav.js";
import { store, useProject } from "../store.js";
import { useProblems } from "../checks.js";
import { usesOf } from "../refs.js";
import { Combo, Field, NumberInput, Row, Select, TextInput, fresh, schemaAt } from "../forms/index.js";
import { Button } from "../ui/index.js";
import { IconPainter } from "../items/icon.js";
import { MessagePreview } from "../text/preview.js";
import { messageBox } from "../text/layout.js";
import { REFUSALS } from "./boss.js";
import { Choice, Glyph, Section, Slider, UseList, hearts, plural, useTables, whereOf, FormFallback } from "./common.js";

export const USES = {
  none: { label: "Nothing", what: "A key item: to have, and to show" },
  heal: { label: "Heals", what: "Gives Link health back" },
  magic: { label: "Magic", what: "Refills his magic" },
  rupees: { label: "Rupees", what: "Gives him rupees" },
  flag: { label: "A flag", what: "Sets a flag of the project's: what shows on it appears" },
  shot: { label: "A shot", what: "A shot along the way he faces" },
  fire: { label: "Fire", what: "A fire shot: it lights torches and burns what fire burns" },
  swing: { label: "A swing", what: "A blow all round him, as a spin's" },
  mask: { label: "A mask", what: "Worn on his face until its button's pressed again" },
  throw: { label: "A throw", what: "Out and back to his hand, bringing the drops it touches" },
  smash: { label: "A smash", what: "A heavy blow before him: it breaks what a bomb does" },
  guard: { label: "A guard", what: "Nothing hurts him for a while" },
  return: { label: "A way back", what: "Marks a spot, then takes him back to it" },
};
const POWERS = { run: "He runs half again as fast", jump: "A held jumps one and a half of his heights",
                 safe_fall: "He falls any height unhurt", hover: "Off a ledge he stays up two seconds",
                 glide: "He falls slowly, unhurt" };
export const AMOUNTS = { heal: 16, magic: 24, rupees: 20 };
// What a boss's fight refuses, by what an item does
const REFUSED_BY = { heal: "heal", magic: "magic", mask: "masks" };

const arr = (v) => (Array.isArray(v) ? v : []);
const obj = (v) => (v && typeof v === "object" && !Array.isArray(v) ? v : {});
const steps = (n) => Math.max(1, Math.round(n / 40));
const textOf = (m) => (typeof m === "string" ? m : m && typeof m.text === "string" ? m.text : "");
const flagName = (f) => (typeof f === "string" ? f : f && typeof f.name === "string" ? f.name : "");

// The amount's words, by the use
function amountWords(use, n) {
  if (use === "heal") return `gives back ${hearts(n)}`;
  if (use === "magic") return `${n} of magic (a small meter holds 48)`;
  return plural(n, "rupee");
}

// Every boss in the project (a room's things, a place's), with its pointer
function bosses(project) {
  const out = [];
  const walk = (v, ptr) => {
    if (Array.isArray(v)) v.forEach((x, i) => walk(x, ptr + "/" + i));
    else if (v && typeof v === "object") {
      if (v.kind === "boss") out.push({ ptr, boss: v });
      for (const k of ["scenes", "rooms", "put", "places", "add"]) if (v[k] !== undefined) walk(v[k], ptr + "/" + k);
    }
  };
  walk(project, "");
  return out;
}

// The item changed to another use: what the new use doesn't take left out, what it needs given
export function asUse(item, use, t, project) {
  const next = { ...item, use };
  if (!t.shot_uses.includes(use)) for (const k of ["speed", "reach", "color", "damage"]) delete next[k];
  if (next.reach !== undefined && use !== item.use) delete next.reach;
  if (!t.element_uses.includes(use)) delete next.element;
  if (!t.model_uses.includes(use)) for (const k of ["model", "model_look", "model_size"]) delete next[k];
  if (use !== "guard") delete next.seconds;
  if (use === "none" || use === "mask") delete next.cost;
  if (use === "mask") next.power = next.power || "run";
  else delete next.power;
  if (t.amount_uses.includes(use) && !(typeof next.amount === "number" && next.amount > 0)) next.amount = AMOUNTS[use];
  if (!t.amount_uses.includes(use) && next.amount !== undefined) delete next.amount;
  if (next.fight === "limited" && use !== "heal" && use !== "magic") delete next.fight;
  if (use === "flag" && next.flag === undefined && flagName(arr(project.flags)[0])) {
    next.flag = flagName(project.flags[0]);
  }
  if (use !== "flag") delete next.flag;
  if (use === "none") delete next.consumed;
  return next;
}

// What a use takes and lasts, whatever it does
function UseCost({ ptr, item, t }) {
  const use = item.use || "none";
  const field = (key, label) => html`<${Field} key=${key} sref=${schemaAt(join(ptr, key), store.project)} ptr=${join(ptr,
    key)} label=${label} />`;
  return html`${use === "guard" ? field("seconds", "Seconds") : null}
    ${t.element_uses.includes(use) ? field("element", "Made of") : null}
    ${t.model_uses.includes(use) ? field("model", "Drawn as") : null}
    ${item.model && t.model_uses.includes(use) ? field("model_size", "Its size") : null}
    ${use !== "none" && use !== "mask" ? field("cost", "Magic each use") : null}`;
}

function UseNumbers({ ptr, item, t }) {
  const use = item.use || "none";
  const num = (key, label, lim, fallback, words, step = 1, soft = false) => html`<${Row} ptr=${join(ptr, key)}
    label=${label} problems=${useProblems(join(ptr, key))} help=${soft ? `More than 0` : `${lim[0]} to ${lim[1]}`}>
    <div class="num-row"><${Slider} soft=${soft} label=${label} value=${item[key]} fallback=${fallback} min=${lim[0]}
    max=${lim[1]} step=${step}
    onChange=${(n) => store.set(join(ptr, key), n, "edit its " + label.toLowerCase())} /><span class="num-words">
    ${words(typeof item[key] === "number" ? item[key] : fallback)}</span></div><//>`;
  if (t.amount_uses.includes(use)) {
    return num("amount", "Amount", use === "rupees" ? [1, 500] : use === "magic" ? [1, 96] : [1, 320],
               AMOUNTS[use], (n) => amountWords(use, n), 1, true);
  }
  if (use === "flag") {
    return html`<${Field} sref=${schemaAt(join(ptr, "flag"), store.project)} ptr=${join(ptr, "flag")}
      label="The flag it sets" />`;
  }
  if (t.shot_uses.includes(use)) {
    const reach = t.reaches[use];
    return html`${num("damage", "Damage", [t.damage[1], t.damage[2]], t.damage[0], (n) => `${n} a blow`)}
      ${num("speed", "Speed", [t.speed[1], t.speed[2]], t.speed[0], (n) => `${n} units a frame`)}
      ${num("reach", "Reach", [t.reach[1], t.reach[2]], reach, (n) => `${n} units${use === "swing" ? " from Link" :
        ""}, about ${plural(steps(n), "step")}`, 10)}
      <${Field} sref=${schemaAt(join(ptr, "color"), store.project)} ptr=${join(ptr, "color")}
        label="Its streak's colour" />`;
  }
  if (use === "mask") {
    return html`<${Row} ptr=${join(ptr, "power")} label="Its power" problems=${useProblems(join(ptr, "power"))}>
      <${Choice} label="its power" value=${item.power} onChange=${(v) => store.set(join(ptr, "power"), v,
        "change its power")} options=${t.powers.map((p) => ({ id: p, label: POWERS[p] || p }))} /><//>`;
  }
  if (use === "guard" || use === "return") return null;
  return html`<p class="bk-note">Link keeps it, and shows it: a key, a letter, a proof of something.</p>`;
}

function About({ ptr, item, project }) {
  const text = obj(project.text);
  const names = Object.keys(text);
  const about = item.about;
  const mode = about === undefined ? "none" : typeof about === "string" && Object.hasOwn(text, about) ? "message" :
    "words";
  const words = mode === "message" ? textOf(text[about]) : mode === "words" ? textOf(about) : "";
  const box = mode === "message" ? messageBox(project, about) : about && typeof about === "object" && about.box ?
    about.box : "plain";
  const set = (v, label = "change its box") => (v === undefined ? store.remove(join(ptr, "about"), label) :
    store.set(join(ptr, "about"), v, label));
  return html`<${Row} ptr=${join(ptr, "about")} label="Held up, it says" problems=${useProblems(join(ptr, "about"))}
    help="Its box as Link holds it up: a message of the project's, or its own words">
    <div class="pick">
      <${Select} label="its box" options=${["none", "words", ...names.map((n) => "message:" + n)]}
        labels=${["Nothing", "Its own words", ...names.map((n) => "The message " + n)]}
        value=${mode === "message" ? "message:" + about : mode}
        onChange=${(m) => set(m === "none" ? undefined : m === "words" ? words || "You got it!" : m.slice(8))} />
      ${mode === "message" ? html`<${Button} small icon="link" title="The message's own view"
        onClick=${() => navigate(join("/text", about))}>The message<//>` : null}
    </div>
    ${mode === "words" ? html`<${TextInput} multiline label="its words" value=${words}
      onChange=${(v) => set(about && typeof about === "object" ? { ...about, text: v } : v, "write its words")} />` :
      null}
    ${mode !== "none" ? html`<div class="item-about"><${MessagePreview} text=${words} box=${box} manifest=${manifest}
      scale=${1} /></div>` : null}<//>`;
}

export function ItemView({ ptr }) {
  const item = useProject((p) => get(p, ptr));
  const project = useProject();
  const t = useTables("items");
  const it = obj(item);
  const use = it.use || "none";
  const found = useMemo(() => {
    const seen = new Set();
    return [...usesOf("item", it.id, project), ...(it.name !== it.id ? usesOf("item", it.name, project) : [])]
      .filter((u) => !seen.has(u.ptr) && seen.add(u.ptr));
  }, [project, it.id, it.name]);
  const refusing = useMemo(() => (REFUSED_BY[use] ? bosses(project).filter((b) =>
    arr(b.boss.refuse).includes(REFUSED_BY[use])) : []), [project, use]);
  if (!item || typeof item !== "object") return html`<div class="empty"><p>This isn't an item.</p></div>`;
  const gameIcon = typeof it.icon === "string" ? it.icon : "";
  // (a flag item in a project with no flag: a flag made for it, the same step)
  const setUse = (u) => store.batch("make it " + (USES[u] ? USES[u].label.toLowerCase() : u), () => {
    let next = asUse(it, u, t, store.project);
    if (u === "flag" && !next.flag) {
      const name = fresh(arr(store.project.flags).map(flagName), (it.id || "item") + "_flag");
      if (!Array.isArray(store.project.flags)) store.set("/flags", []);
      store.insert("/flags/-", name);
      next = { ...next, flag: name };
    }
    store.set(ptr, next);
  });
  return html`<div class="bk item-view">
    <div class="form">
      <${Field} sref=${schemaAt(join(ptr, "name"), project)} ptr=${join(ptr, "name")} label="Its name" />
      <${Field} sref=${schemaAt(join(ptr, "id"), project)} ptr=${join(ptr, "id")} label="The project calls it" />
    </div>
    <${Section} title="Its icon" note="32 by 32, as the pause menu and its C button show it">
      <div class="item-icon" data-ptr=${join(ptr, "icon")}>
        <${IconPainter} key=${ptr} value=${it.icon} onChange=${(icon) => store.set(join(ptr, "icon"), icon,
          "paint its icon")} />
        <div class="pick game-icon"><span>Or one of the game's:</span>
          <${Combo} value=${gameIcon} list=${t ? t.icons : null} listId="dl-item-icons" label="one of the game's icons"
            placeholder="ITEM_ROOM_KEY" onChange=${(v) => (v ? store.set(join(ptr, "icon"), v, "use a game icon") :
              store.remove(join(ptr, "icon"), "no icon"))} />
          ${t ? html`<datalist id="dl-item-icons">${t.icons.map((n) => html`<option value=${n} />`)}</datalist>` : null}
        </div>
      </div><//>
    <${Section} title="What it does" note="On a C button">
      ${t ? html`<div class="use-tiles" role="radiogroup" aria-label="what it does">${t.uses.map((u) => html`<button
        key=${u} type="button" role="radio" aria-checked=${u === use} data-use-kind=${u}
        class=${"use-tile" + (u === use ? " on" : "")} onClick=${() => u !== use && setUse(u)}>
        <${Glyph} name=${u} size=${20} /><b>${USES[u] ? USES[u].label : u}</b><span>${USES[u] ? USES[u].what : ""}
        </span></button>`)}</div>
      <div class="form">
        <${UseNumbers} ptr=${ptr} item=${it} t=${t} />
        <${UseCost} ptr=${ptr} item=${it} t=${t} />
        ${use !== "none" ? html`<${Row} ptr=${join(ptr, "consumed")} label="Used up" help="Taken back once it's used">
          <label class="check"><input type="checkbox" checked=${it.consumed === true} aria-label="used up"
            onChange=${(e) => (e.currentTarget.checked ? store.set(join(ptr, "consumed"), true, "use it up") :
              store.remove(join(ptr, "consumed"), "keep it"))} /><span>${it.consumed ? "yes: once used, it's gone" :
              "no: it can be used again"}</span></label><//>` : null}
      </div>` : html`<p class="bk-wait">What items can do comes from makerkit, which is still loading.</p>`}<//>
    <${Section} title="In a boss's fight">
      <div class="form"><${Row} ptr=${join(ptr, "fight")} label="Its rule" problems=${useProblems(join(ptr, "fight"))}
        help="Whether Link can use it while a boss fights">
        <${Choice} label="its rule in a fight" value=${it.fight || "allowed"} onChange=${(v) => (v === "allowed" ?
          store.remove(join(ptr, "fight"), "allow it in fights") : store.set(join(ptr, "fight"), v,
          "change its fight rule"))} options=${[
          { id: "allowed", label: "Allowed" },
          { id: "limited", label: "Limited", help: "Within the fight's budget (a heal or magic)",
            disabled: use !== "heal" && use !== "magic" },
          { id: "refused", label: "Refused" }]} /><//></div>
      ${refusing.length ? html`<ul class="uses">${refusing.map((b) => html`<li key=${b.ptr}><button type="button"
        class="use-link" onClick=${() => navigate(b.ptr)}><span class="use-where">${whereOf(b.ptr, project)}</span>
        <span class="use-what">its fight refuses ${REFUSALS[REFUSED_BY[use]].label.toLowerCase()}, so this too
        </span></button></li>`)}</ul>` : null}<//>
    <${Section} title="Where Link gets it">
      <${UseList} list=${found} roles empty="Nowhere yet: put it in a room (a room's things), a shop or a talk." /><//>
    <${Section} title="Held up"><div class="form"><${About} ptr=${ptr} item=${it} project=${project} /></div><//>
    <${FormFallback} ptr=${ptr} />
  </div>`;
}
