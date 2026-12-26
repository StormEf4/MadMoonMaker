// What Link begins with (maker/README.md, "What Link begins with"; the project's "link", makerkit's parts/link.py): his
// hearts, magic, money, sword and shield, what's in his menu, his bottles, his songs and his C buttons. Simple mode has
// it as a dialog (Your project, the start point's bubble, a boss's needs) and advanced mode in its Project view.
//
//   linkOf(project)      it whole: a new file's own for what it doesn't say
//   linkWords(project)   it in a few words
//   gives(project)       the names of all Link may come to have in the project, as makerkit's gives: {name: how
//                        ("begins", "found", "item": one of the project's own of fire, ice or light)}
//   letHave(names)       he begins with these too, and with what they're no use without (the arrows' bow, magic);
//                        dropped(names): no longer; letMagic(on): a magic meter, or none
//   thingOf(name)        {name, label, art} of one of the game's things, or of the Mirror Shield ("mirror_shield")
//   html`<${LinkPick} />`, openLink()
import { html } from "../lib/html.js";
import { useProblems } from "../checks.js";
import { book, onManifest } from "../manifest.js";
import { isSimple } from "../mode.js";
import { navigate } from "../nav.js";
import { store, useProject } from "../store.js";
import { Dialog } from "../easy/dialog.js";
import { plainHint } from "../easy/hints.js";
import { closeDialog, openDialog } from "../easy/state.js";
import { giArt } from "../items/art.js";
import { ItemPic, itemRef } from "../items/pics.js";
import { EzButton, Toggle, WordSlider, arr, obj, undoToast } from "../people/easy-ui.js";
import { svg } from "../people/art.js";
import { Art, artSvg, registerArt } from "../ui/art.js";
import { sfx } from "../ui/sfx.js";
import { beginOf } from "./begins.js";

const css = document.createElement("link");
css.rel = "stylesheet";
css.href = new URL("./link.css", import.meta.url).href;
document.head.appendChild(css);

const menus = () => book.link;
// (their pictures are the game's own menu's, look/icons.js; the editor's drawings until there's a ROM)
registerArt("has:none", svg(`<circle cx="24" cy="24" r="16" fill="none" stroke="#8a97ab" stroke-dasharray="6 5"/>
  <path d="M14 34 34 14" fill="none" stroke="#8a97ab"/>`));
onManifest(() => {
  const { things, swords, shields, bottles } = menus();
  for (const [name, , gi] of [...things, ...swords, ...shields, ...bottles]) {
    if (name !== "none") registerArt("has:" + name, artSvg(gi ? giArt(Array.isArray(gi) ? gi[0] : gi) : "gi:bottle"));
  }
});
const row = (list, name) => arr(menus()[list]).find(([n]) => n === name);
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
// A new file's Link
const plain = () => ({ hearts: menus().hearts[0], magic: 0, defense: false, rupees: 0, wallet: menus().wallets[0],
  sword: "kokiri", shield: "hero", has: [], arrows: menus().quivers[0], bombs: menus().bags[0], bottles: [], songs: [],
  buttons: null });
const said = (project) => obj(project && project.link);
export const linkOf = (project) => ({ ...plain(), ...said(project) });

export function thingOf(name) {
  if (name === "mirror_shield") return { name, label: row("shields", "mirror")[1], art: "has:mirror" };
  const t = row("things", name);
  return t ? { name, label: t[1], art: "has:" + name } : { name, label: name, art: "item:item" };
}

// ------------------------------------------------------------------------------------------------- what he has
const ownItems = (project) => arr(project && project.items).filter((it) => it && (it.id || it.name));
const ELEMENTS = ["fire", "ice", "light"];

export function gives(project) {
  const link = linkOf(project), out = {}, seen = new Set();
  const look = (v) => {
    if (typeof v === "string") {
      if (v.startsWith("GI_")) seen.add(v);
    } else if (v && typeof v === "object") Object.values(v).forEach(look);
  };
  look({ ...obj(project), link: null });
  for (const it of ownItems(project)) if (ELEMENTS.includes(it.element)) out[it.element] = "item";
  for (const [name, , gis] of arr(menus().things)) if (gis.some((gi) => seen.has(gi))) out[name] = "found";
  if (seen.has("GI_SHIELD_MIRROR")) out.mirror_shield = "found";
  for (const name of arr(link.has)) out[name] = "begins";
  if (link.shield === "mirror") out.mirror_shield = "begins";
  if (arr(link.songs).length) out.ocarina = "begins";
  return out;
}

// What he'd have on his C buttons with none said: the first three of what he has, the bow by its arrows
export function onButtons(link) {
  if (Array.isArray(link.buttons)) return Array.from({ length: menus().buttons }, (_, k) => link.buttons[k] || null);
  const all = [...new Set([...(arr(link.songs).length ? ["ocarina"] : []), ...arr(link.has)])];
  const armed = arr(menus().bow).some((a) => all.includes(a));
  const some = all.filter((n) => !(n === "bow" && armed));
  return Array.from({ length: menus().buttons }, (_, k) => some[k] || null);
}

// Written as the format has it: only what isn't a new file's, and nothing that can't be (a button of what he no longer
// has, more rupees than his wallet holds, how many arrows his quiver holds with no bow)
function write(next, label) {
  const base = plain(), link = { ...base, ...next }, out = {};
  const has = [...new Set(arr(link.has))];
  link.has = has.length ? has : base.has;
  if (!has.includes("bow")) link.arrows = base.arrows;
  if (!has.includes("bombs") && !has.includes("bombchus")) link.bombs = base.bombs;
  link.rupees = Math.min(link.rupees, link.wallet);
  if (Array.isArray(link.buttons)) {
    const can = [...has, ...(arr(link.songs).length ? ["ocarina"] : [])];
    link.buttons = link.buttons.map((n) => (can.includes(n) ? n : null));
    if (same(link.buttons, onButtons({ ...link, buttons: null }))) link.buttons = null;
  }
  for (const k of Object.keys(link)) if (link[k] !== undefined && !same(link[k], base[k])) out[k] = link[k];
  if (Object.keys(out).length) store.set("/link", out, label);
  else if (store.get("/link") !== undefined) store.remove("/link", label);
}
const change = (changes, label) => write({ ...linkOf(store.project), ...changes }, label);

export function letHave(names, label = "let Link begin with it") {
  const link = linkOf(store.project), some = (list) => names.some((n) => arr(menus()[list]).includes(n));
  const more = names.filter((n) => n !== "mirror_shield");
  change({ has: [...arr(link.has), ...(some("bow") ? ["bow"] : []), ...more],
           ...(some("magic") && !link.magic ? { magic: 1 } : {}),
           ...(names.includes("mirror_shield") ? { shield: "mirror" } : {}) }, label);
}
export function dropped(names, label = "take it away from Link") {
  const link = linkOf(store.project), away = new Set(names.includes("bow") ? [...names, ...arr(menus().bow)] : names);
  change({ has: arr(link.has).filter((n) => !away.has(n)),
           ...(names.includes("mirror_shield") ? { shield: "hero" } : {}) }, label);
}

export const letMagic = (on) => change({ magic: on ? 1 : 0 }, on ? "let Link begin with magic" :
  "no magic to begin with");

// ------------------------------------------------------------------------------------------------- it in words
const count = (n, one, many = one + "s") => `${n} ${n === 1 ? one : many}`;
const heartsWords = (n) => count(n, "heart");
const labelOf = (project, name) => {
  const it = ownItems(project).find((x) => itemRef(x) === name || x.name === name);
  return it ? it.name || it.id : thingOf(name).label;
};

export function linkWords(project) {
  if (!Object.keys(said(project)).length) return "What a new file has: 3 hearts, a sword and a shield.";
  const link = linkOf(project), sword = row("swords", link.sword), shield = row("shields", link.shield);
  const some = [heartsWords(link.hearts), ...(link.magic ? ["magic"] : []),
    ...(sword && link.sword !== "none" ? [`the ${sword[1]}`] : []),
    ...(shield && link.shield !== "none" ? [`the ${shield[1]}`] : [])];
  const has = arr(link.has), more = [];
  if (has.length && has.length <= 3) more.push(...has.map((n) => labelOf(project, n)));
  else if (has.length) more.push(count(has.length, "thing") + " in his menu");
  if (arr(link.bottles).length) more.push(count(link.bottles.length, "bottle"));
  if (arr(link.songs).length) more.push(count(link.songs.length, "song"));
  const all = [...some, ...more];
  return all.length > 1 ? `${all.slice(0, -1).join(", ")} and ${all[all.length - 1]}.` : `${all[0]}.`;
}

// ------------------------------------------------------------------------------------------------- choosing it
function Pics({ label, options, isOn, onPick, name, radio = false }) {
  return html`<div class="lk-pics" role=${radio ? "radiogroup" : "group"} aria-label=${label} data-lk=${name}>
    ${options.map((o) => {
      const on = isOn(o.id);
      return html`<button type="button" key=${o.id} class=${"lk-pic" + (on ? " on" : "")} data-pick=${o.id}
        title=${o.tip || o.label} role=${radio ? "radio" : null} aria-checked=${radio ? on : null}
        aria-pressed=${radio ? null : on}
        onClick=${() => {
          if (radio && on) return;
          onPick(o.id, !on);
          sfx(on ? "erase" : "pick");
        }}>${o.pic || html`<${Art} name=${o.art} size=${36} />`}<span>${o.label}</span></button>`;
    })}</div>`;
}
const Part = ({ title, children, help, name }) => html`<section class="lk-part" data-lk-part=${name}>
  <h4>${title}</h4>${help ? html`<p class="lk-help">${help}</p>` : null}${children}</section>`;
const Word = ({ id, on, radio = false, onClick, children }) => html`<button type="button" data-pick=${id}
  class=${"wb-word" + (on ? " on" : "")} role=${radio ? "radio" : null} aria-checked=${radio ? on : null}
  aria-pressed=${radio ? null : on} onClick=${onClick}>${children}</button>`;
const NONE_ART = "has:none";
const menuOf = (list) => arr(menus()[list]).map(([id, label]) => ({ id, label, art: "has:" + id }));

// Presets: a new file's Link, and one with all there is (to try a dungeon with)
export function begin(which) {
  if (which === "new") return write({}, "begin as a new file does");
  const m = menus(), most = (sizes) => sizes[sizes.length - 1];
  write({ hearts: m.hearts[2], magic: 2, rupees: most(m.wallets), wallet: most(m.wallets), sword: "gilded",
          shield: "mirror", has: arr(m.things).map(([n]) => n), arrows: most(m.quivers), bombs: most(m.bags),
          bottles: ["fairy", "red_potion", "blue_potion", "milk", "empty", "empty"], songs: arr(m.songs).map(([n]) => n),
          buttons: ["fire_arrow", "bombs", "hookshot"] }, "begin with everything");
}

export function LinkPick() {
  const project = useProject((p) => p);
  const link = linkOf(project), m = menus(), isPlain = !Object.keys(said(project)).length;
  const has = arr(link.has), bottles = arr(link.bottles), songs = arr(link.songs);
  const rows = (r) => arr(m.things).filter((t) => t[3] === r).map(([id, label, , , n]) => ({ id, art: "has:" + id, label,
    tip: n && id !== "bow" && id !== "bombs" ? `${label}: ${n} of them` : label }));
  const own = ownItems(project).map((it) => ({ id: itemRef(it), label: it.name || it.id,
    pic: html`<${ItemPic} project=${project} item=${itemRef(it)} size=${36} />` }));
  const pickThing = (id, on) => (on ? letHave([id]) : dropped([id]));
  const pickSong = (id, on) => {
    change({ songs: arr(m.songs).map(([n]) => n).filter((n) => (n === id ? on : songs.includes(n))) },
      on ? "teach him a song" : "take a song away");
    sfx(on ? "pick" : "erase");
  };
  // One of a few sizes: [what it is, its words]
  const Sizes = ({ field, label, sizes }) => html`<div class="lk-sizes" role="radiogroup" aria-label=${label}
    data-lk=${field}><span>${label}</span>${sizes.map(([n, words]) => html`<${Word} key=${n} id=${n} radio
      on=${n === link[field]} onClick=${() => {
        change({ [field]: n }, `change ${label[0].toLowerCase()}${label.slice(1)}`);
        sfx("pick");
      }}>${words}<//>`)}</div>`;
  const numbers = (list) => arr(m[list]).map((n) => [n, String(n)]);
  const bow = has.includes("bow"), bag = has.includes("bombs") || has.includes("bombchus");
  const buttons = onButtons(link);
  const can = [...new Set([...(songs.length ? ["ocarina"] : []), ...has])];
  const byGame = beginOf(project) === "game";
  return html`<div class="lk" data-link>
    <div class="lk-row lk-presets">
      <${EzButton} name="link-new" art="start" disabled=${isPlain} title="Three hearts, a sword and a shield"
        onClick=${() => {
          begin("new");
          undoToast("Link begins as in a new file.");
        }}>As in a new file<//>
      <${EzButton} name="link-all" art="item:chest" title="Every item, mask and song: handy for trying a dungeon out"
        onClick=${() => {
          begin("all");
          undoToast("Link begins with everything there is.");
        }}>With everything<//>
    </div>
    ${byGame ? html`<p class="lk-help" data-link-note>Your game begins as Majora's Mask does, so players come in with what
      they have found by then. Your test plays have what you choose here.</p>` : null}
    <${Part} title="Hearts, magic and money" name="body">
      <div class="lk-hearts" aria-hidden="true">${Array.from({ length: link.hearts }, (_, i) => html`<${Art} key=${i}
        name="item:heart" size=${18} />`)}</div>
      <div class="lk-row">
        <${WordSlider} name="link-hearts" label="Hearts" value=${link.hearts} min=${m.hearts[1]} max=${m.hearts[2]}
          ends=${["1", String(m.hearts[2])]} words=${heartsWords}
          onChange=${(n) => change({ hearts: n }, "change his hearts")} />
        <${WordSlider} name="link-rupees" label="Rupees" value=${link.rupees} min=${0} max=${link.wallet}
          ends=${["None", String(link.wallet)]} words=${(n) => (n ? count(n, "Rupee") : "None")}
          onChange=${(n) => change({ rupees: n }, "change his rupees")} />
      </div>
      <div class="lk-row">
        <${Sizes} field="wallet" label="His wallet holds" sizes=${numbers("wallets")} />
        <${Sizes} field="magic" label="His magic" sizes=${[[0, "None"], [1, "A meter"], [2, "Twice as long"]]} />
        <${Toggle} name="link-defense" art="item:heart_container" label="Every blow hurts half as much"
          on=${link.defense} tip="The white-edged hearts a Great Fairy gives"
          onChange=${(on) => change({ defense: on }, "change his defense")} />
      </div>
    <//>
    <${Part} title="His sword and shield" name="arms">
      <div class="lk-row">
        <${Pics} name="sword" radio label="His sword" options=${menuOf("swords")} isOn=${(id) => id === link.sword}
          onPick=${(id) => change({ sword: id }, "change his sword")} />
        <${Pics} name="shield" radio label="His shield" options=${menuOf("shields")} isOn=${(id) => id === link.shield}
          onPick=${(id) => change({ shield: id }, "change his shield")} />
      </div>
    <//>
    <${Part} title="His items" name="items" help="Click each one he has as he begins. The rest can be in your chests.">
      <${Pics} name="things" label="His items" options=${rows("items")} onPick=${pickThing}
        isOn=${(id) => has.includes(id) || (id === "ocarina" && songs.length > 0)} />
      ${bow || bag ? html`<div class="lk-row">
        ${bow ? html`<${Sizes} field="arrows" label="His quiver holds" sizes=${numbers("quivers")} />` : null}
        ${bag ? html`<${Sizes} field="bombs" label="His bomb bag holds" sizes=${numbers("bags")} />` : null}</div>` : null}
      ${own.length ? html`<h5>Your own items</h5><${Pics} name="own" label="Your own items" options=${own}
        isOn=${(id) => has.includes(id)} onPick=${pickThing} />` : null}
    <//>
    <${Part} title="His masks" name="masks">
      <${Pics} name="masks" label="His masks" options=${rows("masks")} isOn=${(id) => has.includes(id)}
        onPick=${pickThing} />
    <//>
    <${Part} title="His bottles" name="bottles" help=${bottles.length ? "Click a bottle to take it away." :
      `None yet. He can have up to ${m.bottles_max}.`}>
      ${bottles.length ? html`<div class="lk-pics" data-lk="bottles-has">${bottles.map((b, k) => {
        const o = menuOf("bottles").find((x) => x.id === b) || { label: b, art: NONE_ART };
        return html`<button type="button" key=${k} class="lk-pic on" data-bottle=${k} title=${`Take it away: ${o.label}`}
          onClick=${() => {
            change({ bottles: bottles.filter((_, i) => i !== k) }, "take a bottle away");
            sfx("erase");
          }}><${Art} name=${o.art} size=${36} /><span>${o.label}</span></button>`;
      })}</div>` : null}
      ${bottles.length < m.bottles_max ? html`<details class="md-fold" data-fold="bottles">
        <summary>Give him ${bottles.length ? "another" : "a"} bottle</summary>
        <${Pics} name="bottles" label="What's in it" options=${menuOf("bottles")} isOn=${() => false}
          onPick=${(id) => change({ bottles: [...bottles, id] }, "give him a bottle")} /></details>` : null}
    <//>
    <${Part} title="The songs he knows" name="songs" help="The ocarina comes with them.">
      <div class="lk-sizes" data-lk="songs">${arr(m.songs).map(([id, label]) => html`<${Word} key=${id} id=${id}
        on=${songs.includes(id)} onClick=${() => pickSong(id, !songs.includes(id))}>${label}<//>`)}</div>
    <//>
    ${can.length ? html`<${Part} title="On his C buttons" name="buttons">
      <div class="lk-row">${["Left", "Down", "Right"].map((side, k) => html`<label class="lk-c" key=${side}>
        <${Art} name=${!buttons[k] ? NONE_ART : own.some((o) => o.id === buttons[k]) ? "cat:items" :
          thingOf(buttons[k]).art} size=${30} /><span>${side}</span>
        <select class="in" data-c=${k} value=${buttons[k] || ""} onChange=${(e) => {
          const id = e.currentTarget.value || null, next = buttons.map((b, i) => (i === k ? id : b === id ? null : b));
          change({ buttons: next }, "change his buttons");
          sfx("pick");
        }}><option value="">Nothing</option>${can.map((id) => html`<option key=${id} value=${id}>${labelOf(project,
          id)}</option>`)}</select></label>`)}</div>
    <//>` : null}
  </div>`;
}

export const openLink = () => {
  sfx("open");
  if (isSimple()) openDialog("link");
  else navigate("", { focus: "/link" });
};

export function LinkDialog() {
  const project = useProject((p) => p), problems = useProblems("/link");
  return html`<${Dialog} id="ez-link" title="What Link begins with" onClose=${closeDialog} wide class="lk-dialog">
    ${problems.length ? html`<ul class="ez-field-hints" data-link-hints>${problems.map((d, i) => html`<li key=${i}>
      <${Art} name=${d.level === "error" ? "ui:hint-error" : "ui:hint-warn"} size=${18} />
      ${plainHint(d, project).text}</li>`)}</ul>` : null}
    <${LinkPick} />
    <div class="ez-dialog-foot"><button type="button" class="ez-btn ez-primary" onClick=${closeDialog}>Done</button></div>
  <//>`;
}
