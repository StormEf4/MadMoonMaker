// The page of one of the game's own boss fights (fights.js): a boss of the maker's own is its look, its attacks and its
// health to choose (easy.js, boss.js), and here is what one of the game's needs instead. In simple mode a page of its
// own (FightSimple), in advanced mode the boss's inspector and view (FightEditor), of the same pieces: what its room
// hasn't got for it, and the room of its own brought in; which of its kinds it is; its stands; what Link needs and what
// helps, each a switch for whether he begins with it; where he's sent if he loses; what the fight refuses and leaves
// (ends.js); and a fight of the maker's own made with its body. WhoseFight chooses between the two in advanced mode.
import { html, useState } from "../lib/html.js";
import { get, join } from "../lib/pointer.js";
import { useProblems } from "../checks.js";
import { navigate, select } from "../nav.js";
import { store, useProject } from "../store.js";
import { beginOf } from "../app/begins.js";
import { dropped, letHave, letMagic, openLink } from "../app/link.js";
import { plainHint } from "../easy/hints.js";
import { startPoints } from "../easy/settings.js";
import { Row, Select } from "../forms/index.js";
import { svg } from "../people/art.js";
import { EzButton, EzHead, EzSection, Tiles, Toggle, WordSlider, arr, backToRoom, obj, roomOf, undoToast }
  from "../people/easy-ui.js";
import { Art, registerArt } from "../ui/art.js";
import { Button } from "../ui/index.js";
import { sfx } from "../ui/sfx.js";
import { lookArt } from "./body.js";
import { FormFallback, Section, plural } from "./common.js";
import { BossEnds, EndSections, ToPick } from "./ends.js";
import { gameFight, gameFights } from "./fighters.js";
import { bringRoom, inItsRoom, makeGame, makeOwn, thingsFor } from "./fights.js";
import { LEAST, MOST, standsOf, standsTo } from "./stands.js";

// Which kind: the arrows that beat each Wizrobe's opposite, and a pirate leader's scimitar in her colour
const scimitar = (colour) => svg(`<path d="M13 35C27 31 36 21 40 7c2 19-8 31-23 33z" fill="#dfe6ee"/>
  <path d="M7 42l9-9" fill="none" stroke-width="7"/>
  <path d="M7 42l9-9" fill="none" stroke="${colour}" stroke-width="3.5"/>
  <circle cx="16" cy="34" r="4.5" fill="${colour}"/>`);
for (const [id, colour] of [["orange", "#e88a3a"], ["lavender", "#a98be0"], ["green", "#4fb36a"]]) {
  registerArt("fight:" + id, scimitar(colour));
}
const KIND_ART = { ice: "has:ice_arrow", fire: "has:fire_arrow", fire_quiet: "music:room" };

// ------------------------------------------------------------------------------------------------- its room
// What the check says of its room, in plain words, what matters most first (`brief`: that alone). What its Link hasn't
// got is Things' to say
const OF_ROOM = /^(fight-(?!needs$)|runtime-old)/;
const LAST = ["fight-shape", "fight-sky", "fight-narrow", "fight-low"];
const rank = (d) => (d.level === "error" ? -2 : LAST.indexOf(d.code));
export const useRoomSays = (ptr) => useProblems(ptr).filter((d) => OF_ROOM.test(d.code || ""))
  .sort((a, b) => rank(a) - rank(b));

export function RoomSays({ ptr, brief = false }) {
  const project = useProject((p) => p), said = useRoomSays(ptr);
  const hints = (brief ? said.slice(0, 1) : said).map((d) => plainHint(d, project));
  if (!hints.length) return html`<p class="ch-help" data-room-fine>This room has what its fight needs.</p>`;
  return html`<ul class="fi-says">${hints.map((h) => html`<li key=${h.code} data-code=${h.code}><${Art}
    name=${h.level === "error" ? "ui:hint-error" : "ui:hint-warn"} size=${18} /><span>${h.text}</span></li>`)}</ul>`;
}

// Its own room brought in: only for one that has one, and not where it stands in it already
export function OwnRoom({ ptr, children = "Bring in its own room" }) {
  const [busy, setBusy] = useState(false);
  const bring = async () => {
    setBusy(true);
    await bringRoom(ptr);
    setBusy(false);
  };
  return html`<${EzButton} name="own-room" art="ui:kind-dungeon" disabled=${busy} onClick=${bring}
    title="The room it's fought in in the game, at its full size: Link goes in where the boss stands now">${busy ?
    "Building it from your copy of the game..." : children}<//>`;
}
export const hasOwnRoom = (f, ptr, project) => f.group === "boss" && !inItsRoom(ptr, project);

// ------------------------------------------------------------------------------------------------- the choices it has
const write = (ptr, key, value, label) => {
  if (value === undefined) store.remove(join(ptr, key), label);
  else store.set(join(ptr, key), value, label);
};
// (the first is the one it is with none said)
export const setKind = (ptr, f, id) => write(ptr, "variant", id === f.variants[0][0] ? undefined : id,
  "change its kind");

function Kinds({ ptr, f, boss }) {
  return html`<${Tiles} label="Which one" cls="wide" value=${boss.variant || f.variants[0][0]} size=${44}
    options=${f.variants.map(([id, label]) => ({ id, label, art: KIND_ART[id] || "fight:" + id }))}
    onPick=${(id) => setKind(ptr, f, id)} />`;
}

function Stands({ ptr, boss }) {
  const project = useProject((p) => p), room = get(project, roomOf(ptr)), now = standsOf(room, boss) || [];
  const change = (n) => {
    const next = standsTo(room, boss, n);
    if (next) store.set(join(ptr, "stands"), next, "change how many stands it has");
  };
  const show = () => {
    navigate(roomOf(ptr));
    select(ptr);
    sfx("open");
  };
  return html`<div class="ch-row"><${WordSlider} name="stands" label="Its stands" value=${now.length || LEAST}
      min=${LEAST} max=${MOST} ends=${[String(LEAST), String(MOST)]} words=${(n) => plural(n, "place")}
      onChange=${change} />
    <${EzButton} name="show-stands" art="ui:show-me" onClick=${show}>Show them in the room<//></div>`;
}

// Where a pirate leader sends Link if he loses: a start point of the project's, or out of it
function Lost({ ptr, boss }) {
  const project = useProject((p) => p), si = +ptr.split("/")[2], points = startPoints(project), { lost } = boss;
  const first = points.findIndex((pt) => pt.si === si && pt.spawn === 0);
  const at = lost === undefined ? first : lost === "back" || lost === true ? "back" :
    points.findIndex((pt) => obj(lost).scene === pt.scene && (lost.spawn || 0) === pt.spawn);
  const pick = (v) => {
    const pt = points[+v];
    if (v !== "back" && !pt) return;
    write(ptr, "lost", v === "back" ? "back" : +v === first ? undefined : { scene: pt.scene, spawn: pt.spawn },
          "change where Link is sent");
    sfx("pick");
  };
  return html`<select class="ez-input fi-lost" aria-label="Where Link is sent" data-lost value=${String(at)}
    onChange=${(e) => pick(e.currentTarget.value)}>
    ${at === -1 ? html`<option value="-1">${obj(lost).game ? "A door of the game's" : "Choose where"}</option>` : null}
    ${points.map((pt, i) => html`<option key=${i} value=${String(i)}>${pt.words}</option>`)}
    <option value="back">Out of the dungeon, back where he came in</option>
  </select>`;
}

// ------------------------------------------------------------------------------------------------- its Link
const HOW = { begins: "Link begins with it", found: "It's in your project for Link to find",
              item: "An item of your own does it" };

function Things({ things }) {
  const choose = (t, on) => (t.name === "magic" ? letMagic(on) : on ? letHave([t.name]) : dropped([t.name]));
  return html`<div class="ch-row">${things.map((t) => html`<${Toggle} key=${t.name} name=${"has-" + t.name} art=${t.art}
    on=${t.how === "begins"} tip=${`Whether Link begins with it: ${t.label}`} onChange=${(on) => choose(t, on)}
    label=${html`<b>${t.label}</b><small class=${"fi-how" + (t.need && !t.how ? " none" : "")}
      data-how=${t.how || "none"}>${HOW[t.how] || "Nothing here gives Link this"}</small>`} />`)}</div>`;
}

const linkHelp = (project) => (beginOf(project) === "game" ? "Your game begins as Majora's Mask does, so Link comes in " +
  "with what he has found by then. Your test plays have what's switched on here." : "Switch on what Link begins with, " +
  "or put it in a chest for him to find.");
const LinkButton = () => html`<${EzButton} name="open-link" art="item:chest" onClick=${openLink}>All that Link begins
  with<//>`;

// ------------------------------------------------------------------------------------------------- whose fight it is
const ownWords = (f) => `This is ${f.name} as the game has it: its own body, cutscenes, title, music, health and ` +
  "attacks. To choose those yourself, make a fight of your own with the same body.";
// (its page is another one then, shown from its top)
const became = (ptr, words) => {
  navigate(ptr, { replace: true });
  sfx("place");
  undoToast(words);
};
const toOwn = (ptr, f) => {
  makeOwn(ptr);
  became(ptr, `${f.name} has attacks of your own now.`);
};
export const toGame = (ptr, f) => {
  makeGame(ptr, f.fight);
  became(ptr, `${f.name} fights as in the game now.`);
};

// Advanced mode's choice between them
export function WhoseFight({ ptr }) {
  const f = gameFight(useProject((p) => get(p, ptr))), fights = gameFights(), problems = useProblems(join(ptr, "fight"));
  if (!fights.length) return null;
  // (what's wrong with one of them is said under it, in plain words)
  return html`<div class="form"><${Row} ptr=${join(ptr, "fight")} label="Its fight" problems=${f ? [] : problems}>
    <${Select} label="its fight" options=${["", ...fights.map((x) => x.fight)]} value=${f ? f.fight : ""}
      labels=${["Of your own", ...fights.map((x) => `The game's own: ${x.name}`)]}
      onChange=${(key) => (key ? makeGame(ptr, key) : makeOwn(ptr))} /><//></div>`;
}

// ------------------------------------------------------------------------------------------------- the pages
// The sections both have between its room and what it leaves: [{name, title, help, body, actions}]
function sections(ptr, f, boss, project, simple) {
  const things = thingsFor(boss, project), needs = things.filter((t) => t.need), helps = things.filter((t) => !t.need);
  const button = html`<${LinkButton} />`;
  return [
    f.variants.length && { name: "kind", title: "Which one", body: html`<${Kinds} ptr=${ptr} f=${f} boss=${boss} />` },
    f.stands && { name: "stands", title: "Where it comes up", help: "It comes up at one of these places after another. " +
      "In the room, drag each where you like.", body: html`<${Stands} ptr=${ptr} boss=${boss} />` },
    needs.length && { name: "needs", title: "What Link needs to win", help: linkHelp(project), actions: button,
      body: html`<${Things} things=${needs} />` },
    helps.length && { name: "helps", title: "What helps", help: needs.length ? null : linkHelp(project),
      actions: needs.length ? null : button, body: html`<${Things} things=${helps} />` },
    f.loses && { name: "lost", title: "If Link loses", help: "It isn't a game over: he's thrown out, and may come back.",
      body: simple ? html`<${Lost} ptr=${ptr} boss=${boss} />` : html`<${ToPick} ptr=${join(ptr, "lost")}
        value=${boss.lost} label="where Link is sent" none="To the scene's own first spawn" />` },
  ].filter(Boolean);
}

export function FightSimple({ ptr }) {
  const project = useProject((p) => p), boss = obj(get(project, ptr)), f = gameFight(boss);
  return html`<div class="ch ch-boss" data-easy="fight" data-fight=${f.fight}>
    <${EzHead} art=${lookArt(f.look)} name=${f.name} say=${f.about} back=${backToRoom(project, ptr)} />
    <${EzSection} title="Its room" name="room"><${RoomSays} ptr=${ptr} />
      ${hasOwnRoom(f, ptr, project) ? html`<div class="ch-row"><${OwnRoom} ptr=${ptr} /></div>` : null}<//>
    ${sections(ptr, f, boss, project, true).map((s) => html`<${EzSection} key=${s.name} name=${s.name} title=${s.title}
      help=${s.help} actions=${s.actions}>${s.body}<//>`)}
    <${BossEnds} ptr=${ptr} boss=${boss} />
    <${EzSection} title="Its attacks" name="own" help=${ownWords(f)}>
      <div class="ch-row"><${EzButton} name="make-own" art="boss:flame" onClick=${() => toOwn(ptr, f)}>Make a fight of
        your own with it<//></div><//>
  </div>`;
}

export function FightEditor({ ptr, wide = true }) {
  const project = useProject((p) => p), boss = obj(get(project, ptr)), f = gameFight(boss);
  return html`<div class=${"bk boss fi" + (wide ? " wide" : " narrow")} data-boss=${ptr} data-fight=${f.fight}>
    <div class="fi-head"><${Art} name=${lookArt(f.look)} size=${wide ? 64 : 44} /><h2>${f.name}</h2>
      ${wide ? null : html`<${Button} small icon="panel" title="Show it in the middle, with room for all it has"
        onClick=${() => navigate(ptr)}>Open<//>`}</div>
    <${WhoseFight} ptr=${ptr} />
    <p class="bk-note">${f.about}</p>
    <${Section} title="Its room"><${RoomSays} ptr=${ptr} />
      ${hasOwnRoom(f, ptr, project) ? html`<div class="ch-row"><${OwnRoom} ptr=${ptr} /></div>` : null}<//>
    ${sections(ptr, f, boss, project, false).map((s) => html`<${Section} key=${s.name} title=${s.title}
      actions=${s.actions}>${s.help ? html`<p class="bk-note">${s.help}</p>` : null}${s.body}<//>`)}
    <${EndSections} ptr=${ptr} boss=${boss} />
    <${FormFallback} ptr=${ptr} />
  </div>`;
}
