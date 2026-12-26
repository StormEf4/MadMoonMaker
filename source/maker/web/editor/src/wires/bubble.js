// A part's bubble (EASY.md, "A part's bubble"): beside the part chosen on the room's plan, kept on screen as the plan
// pans and zooms, its picture and name and the few settings that matter, as pictures and plain choices; then Turn,
// Connect (where it can cause something), Delete (Undo in its toast) and More (advanced's inspector, every field, in a
// drawer). What it's connected to is listed in words with Cut; nothing shows a flag or a number.
import { lookArt } from "../boss/body.js";
import { bossLook, creatureOf, gameFight, isFoe } from "../boss/fighters.js";
import { standsOf } from "../boss/stands.js";
import { linkWords as beginsWith, openLink } from "../app/link.js";
import { html, useLayoutEffect, useRef, useState } from "../lib/html.js";
import { useLeave } from "../ui/motion.js";
import { get, join } from "../lib/pointer.js";
import { store } from "../store.js";
import { copyable, takeCopy } from "../rooms/copies.js";
import { hold } from "../rooms/palette.js";
import { navigate } from "../nav.js";
import { sfx } from "../ui/sfx.js";
import { Art } from "../ui/art.js";
import { toast } from "../ui/index.js";
import { inspectorFor } from "../views.js";
import { FormContext } from "../forms/index.js";
import { formContext } from "../app/formview.js";
import { ENEMIES, ENEMY_GAMES, goesAlong, ofOcarina } from "../people/enemies.js";
import { enemyAs } from "../people/foes.js";
import { DROPS, PICKUPS, gameItems, giWords, textOf, wordsOf } from "../people/words.js";
import * as act from "../map/actions.js";
import { COMMON_CHEST, FEW_CHEST, itemArt } from "./art.js";
import { modelArt } from "../models/catalog.js";
import { ModelBody } from "../models/settings.js";
import { ItemPic, itemLabel, itemRef, projectItem } from "../items/pics.js";
import { PropBody } from "../props/bubble.js";
import { propArt } from "../props/looks.js";
import { homeOf } from "../props/parts.js";
import { isProp, setsFlag } from "../props/table.js";
import { isGate, isPlatform, turnedTo } from "../rooms/movers.js";
import { hasPath, isGrid, nearestWall, pathOf, pointAt } from "../rooms/spots.js";
import { arr, causeWords, causesFor, doorName, keyOf, linkWords, obj, partName, ruleWords, whereWords } from "./model.js";
import { connect, cut, cutWait, deletePart, freeSwitch, spotIn } from "./connect.js";
import { FightBody } from "./fight-body.js";
import { GateBody, HappensRow, MotionRow, PathRow, PlatformBody, Words } from "./mover-body.js";
import { wires } from "./state.js";
import { clearSpot, roomBox } from "./overlay.js";

// The plan's line of words at its foot, which the bubble keeps above (in simple mode the room view's foot, with the
// zoom and the toasts: plan.footTop)
const STATUS_H = 38;
const cap = (s) => (s ? s.charAt(0).toUpperCase() + s.slice(1) : s);
const undoToast = (text) => toast(text, { action: { label: "Undo", fn: () => { store.undo(); sfx("undo"); } } });

// A field of the thing changed (undefined: taken out), one step of the undo
function setter(ptr) {
  return (changes, label) => {
    const v = { ...obj(store.get(ptr)) };
    for (const [k, x] of Object.entries(changes)) {
      if (x === undefined) delete v[k];
      else v[k] = x;
    }
    store.set(ptr, v, label);
    sfx("pick");
  };
}

// A row of picture choices
function Choice({ options, value, onPick, size = 30, label, cols }) {
  return html`<div class=${"wb-choice" + (cols ? " grid" : "")} role="radiogroup" aria-label=${label}
    style=${cols ? `grid-template-columns:repeat(${cols}, 1fr)` : ""}>${options.map((o) => html`<button type="button"
    key=${o.id} role="radio" aria-checked=${o.id === value} class=${"wb-pick" + (o.id === value ? " on" : "") +
    (o.label && !cols ? " labelled" : "")} title=${o.tip || o.label} data-pick=${o.id}
    onClick=${() => o.id !== value && onPick(o.id)}><${Art} name=${o.art} size=${size} />${o.label && !cols ?
    html`<span>${o.label}</span>` : null}</button>`)}</div>`;
}

const Row = ({ label, children }) => html`<div class="wb-row"><div class="wb-label">${label}</div>${children}</div>`;

// What a part is connected to, each in words with Cut; and the causes it can be connected from, as pictures. A rule's
// connections are said once: from a cause, the rule's whole sentence (Cut takes this cause out of the rule); to an
// effect, what the rule does to it (Cut: it waits on the rule no more)
function Links({ m, si, ri, end, from = false, to = false, offer = false }) {
  const list = [];
  for (const l of m.links) {
    const mine = from && l.from.id === end.id;
    if (!mine && !(to && l.to.id === end.id)) continue;
    if (l.rule && list.some((x) => x.l.rule === l.rule && x.mine === mine)) continue;
    list.push({ l, mine });
  }
  const causes = offer ? causesFor(m, end, ri).filter((c) => !m.links.some((l) => l.to.id === end.id &&
    l.from.id === c.id)) : [];
  // (two of a kind in the room: told apart by where they stand)
  const named = causes.map((c) => causeWords(m, c, ri));
  const twice = (k) => named.filter((n) => n === named[k]).length > 1;
  return html`<div class="wb-links">
    ${list.map(({ l, mine }) => html`<div class="wb-link" key=${l.id} data-linked=${mine ? l.to.id : l.from.id}>
      <${Art} name=${mine ? "wire:effect" : "wire:cause"} size=${18} title=${mine ? "What it makes happen" :
        "What makes it happen"} />
      <span>${l.rule ? ruleWords(m, m.rules.find((r) => r.ptr === l.rule), ri, mine ? null : l.to) :
        linkWords(m, l, ri)}</span>
      <button type="button" class="wb-x" title="Cut this connection" data-cut-link=${l.id} onClick=${() => {
        const res = l.rule && !mine ? cutWait(si, l) : cut(si, l);
        if (res.ok) {
          sfx("erase");
          undoToast("Cut.");
        } else toast(res.why, { kind: "bad" });
      }}>Cut</button></div>`)}
    ${causes.length ? html`<div class="wb-offer"><span class="wb-quiet">${list.length ? "Also when:" : "When:"}</span>
      ${causes.map((c, k) => {
        const o = obj(c.value), torch = o.kind === "torch";
        const what = c.type === "room" ? "all beaten" : torch ? "torch lit" : partName(o).replace(/^the (floor )?/, "");
        const where = twice(k) ? whereWords(m, c).replace(/^(at|in) the /, "") : "";
        return html`<button type="button" class="wb-cause" key=${c.id} data-cause=${c.id}
          title=${cap(named[k]) + (where ? ` (the one ${whereWords(m, c)})` : "")} onClick=${() => {
            const res = connect(si, c, end);
            if (res.ok) {
              sfx("connect");
              if (!res.already) undoToast(res.words);
            } else toast(res.why, { kind: "bad" });
          }}><${Art} name=${c.type === "room" ? "lock:cleared" : torch ? "torch:lit" : partArt(o)} size=${22} />
          <span>${what}${where ? ", " + where : ""}</span></button>`;
      })}</div>` : null}
  </div>`;
}

// ------------------------------------------------------------------------------------------------- each kind's settings

function ChestBody({ m, si, ri, ptr, t, end }) {
  const set = setter(ptr);
  // The project's own items first, each its icon (the runtime's chest of one: En_Maker_Item's), then the game's
  const project = store.project;
  const own = arr(project.items).filter((it) => it && itemRef(it));
  const mine = projectItem(project, t.item);
  const few = !t.item || !!mine || FEW_CHEST.includes(t.item);
  const [more, setMore] = useState(!few);
  const linked = m.links.some((l) => l.to.id === end.id);
  const appears = t.appear !== undefined || linked;
  const tile = (gi) => html`<button type="button" key=${gi} role="radio" aria-checked=${t.item === gi}
    class=${"wb-item" + (t.item === gi ? " on" : "")} data-item=${gi} title=${giWords(gi)}
    onClick=${() => set({ item: gi }, "put " + giWords(gi) + " in the chest")}><${Art} name=${itemArt(gi)} size=${24} />
    </button>`;
  const ownTile = (it) => {
    const ref = itemRef(it);
    const on = mine === it;
    const name = it.name || it.id;
    return html`<button type="button" key=${ref} role="radio" aria-checked=${on} class=${"wb-item" + (on ? " on" : "")}
      data-item=${ref} data-own-item title=${name} onClick=${() => set({ item: ref }, "put the " + name +
      " in the chest")}><${ItemPic} project=${project} item=${ref} size=${24} title=${name} /></button>`;
  };
  return html`
    <${Row} label="Holds">
      ${own.length ? html`<div class="wb-items" role="radiogroup" aria-label="your items" data-own-items>
        ${own.map(ownTile)}</div>` : null}
      <div class="wb-items" role="radiogroup" aria-label="what it holds">${FEW_CHEST.map(tile)}</div>
      <div class="wb-holds"><b>${mine ? itemLabel(project, t.item) : giWords(t.item) || "Nothing yet"}</b>
        <button type="button" class="wb-more" data-more-items aria-expanded=${more} title=${more ? "Only the usual " +
          "treasures" : "Every treasure a chest can hold"} onClick=${() => setMore(!more)}>${more ? "Fewer" :
          "More items"}</button></div>
      ${more ? html`<div class="wb-items" role="radiogroup" aria-label="more treasures">${COMMON_CHEST.filter((gi) =>
        !FEW_CHEST.includes(gi)).map(tile)}</div>
        <select class="in wb-select" aria-label="every treasure a chest holds" title="Every treasure a chest can hold"
          value=${mine ? itemRef(mine) : t.item} onChange=${(e) => set({ item: e.currentTarget.value },
            "change what the chest holds")}>
          ${own.length ? html`<optgroup label="Your items">${own.map((it) => html`<option value=${itemRef(it)}>
            ${it.name || it.id}</option>`)}</optgroup>` : null}
          ${gameItems({ chest: true }).map((grp) => html`<optgroup label=${grp.group}>${grp.items.map((it) =>
            html`<option value=${it.id}>${it.label}</option>`)}</optgroup>`)}</select>` : null}
    <//>
    <${Row} label="Size">
      <${Choice} label="size" value=${t.size || "small"} options=${[
        { id: "small", art: "chest:small", label: "Small" }, { id: "big", art: "chest:big", label: "Big" },
        { id: "ornate", art: "chest:ornate", label: "Ornate", tip: "The boss key's chest: there from the start" }]}
        onPick=${(v) => set(v === "ornate" ? { size: v, appear: undefined, falls: undefined } :
          { size: v === "small" ? undefined : v }, "make the chest " + v)} />
    <//>
    ${t.size === "ornate" ? null : html`<${Row} label="It's there">
      <${Choice} label="when it's there" value=${appears ? "when" : "start"} options=${[
        { id: "start", art: "start", label: "From the start" }, { id: "when", art: "wire:effect", label: "Appears when..." }]}
        onPick=${(v) => {
          if (v === "start") {
            store.batch("make the chest there from the start", () => {
              for (const l of m.links.filter((x) => x.to.id === end.id)) cut(si, l);
              set({ appear: undefined, falls: undefined });
            });
          } else set({ appear: "cleared" }, "make the chest appear as the room is cleared");
        }} />
      ${appears ? html`<${Links} m=${m} si=${si} ri=${ri} end=${end} to offer />` : null}
    <//>`}`;
}

const DropRow = ({ ptr, t }) => html`<${Row} label="What's inside">
  <${Choice} label="what's inside" cols=${6} size=${24} value=${t.drop || "nothing"} options=${DROPS.map(([id, w]) =>
    ({ id, art: itemArt(id), label: w }))} onPick=${(v) => setter(ptr)({ drop: v === "nothing" ? undefined : v },
    "put " + wordsOf(DROPS, v).toLowerCase() + " in it")} />
  <div class="wb-holds"><b>${wordsOf(DROPS, t.drop || "nothing")}</b></div><//>`;

function DropBody({ ptr, t }) {
  const set = setter(ptr);
  return html`<${DropRow} ptr=${ptr} t=${t} />
    ${t.kind === "crate" ? html`<${Row} label="Size">
      <${Choice} label="size" value=${t.big ? "big" : "small"} options=${[
        { id: "small", art: "block:small", label: "Small" },
        { id: "big", art: "block:large", label: "Big", tip: "Only a bomb, a powder keg or a Goron's punch breaks it" }]}
        onPick=${(v) => set({ big: v === "big" ? true : undefined }, "make the crate " + v)} /><//>` : null}`;
}

function TorchBody({ m, si, ri, ptr, t, end }) {
  const set = setter(ptr);
  const lit = t.lit === "lit" || t.lit === undefined;
  return html`
    <${Row} label="At the start">
      <${Choice} label="lit or not" value=${t.lit === "by_switch" ? "unlit" : lit ? "lit" : "unlit"} options=${[
        { id: "lit", art: "torch:lit", label: "Lit" }, { id: "unlit", art: "torch:unlit", label: "Unlit",
          tip: "Link can light it with a burning Deku Stick" }]}
        onPick=${(v) => {
          if (t.lit === "sets_switch" || t.lit === "by_switch") {
            store.batch("make the torch " + v, () => {
              for (const l of m.links.filter((x) => x.to.id === end.id || x.from.id === end.id)) cut(si, l);
              set({ lit: v, flag: undefined });
            });
          } else set({ lit: v }, "make the torch " + v);
        }} />
    <//>
    <${Row} label=${t.lit === "sets_switch" ? "When Link lights it" : "Lit by"}>
      <${Links} m=${m} si=${si} ri=${ri} end=${end} from to />
      ${t.lit !== "sets_switch" && !m.links.some((l) => l.to.id === end.id) ? html`<p class="wb-quiet">
        Connect a switch to light it, or Connect this torch to what lighting it opens.</p>` : null}
    <//>`;
}

function BlockBody({ m, si, ri, ptr, t, end }) {
  const set = setter(ptr);
  return html`
    <${Row} label="Size and weight">
      <${Choice} label="size" value=${t.size || "medium"} options=${[
        { id: "small", art: "block:small", label: "Light", tip: "Link pushes it in any form" },
        { id: "medium", art: "block:medium", label: "Heavy", tip: "It takes a Zora's strength" },
        { id: "large", art: "block:large", label: "Huge", tip: "It takes a Goron's strength" }]}
        onPick=${(v) => set({ size: v === "medium" ? undefined : v }, "make the block " + v)} />
    <//>
    ${m.links.some((l) => l.to.id === end.id) ? html`<${Row} label=${t.appears_on !== undefined ? "Appears when" :
      "Disappears when"}><${Links} m=${m} si=${si} ri=${ri} end=${end} to />
      <${Choice} label="what the connection does" value=${t.appears_on !== undefined ? "appears" : "gone"} options=${[
        { id: "gone", art: "item:nothing", label: "Goes away" }, { id: "appears", art: "block:medium", label: "Appears" }]}
        onPick=${(v) => {
          const n = t.appears_on !== undefined ? t.appears_on : t.gone_on;
          set(v === "appears" ? { appears_on: n, gone_on: undefined } : { gone_on: n, appears_on: undefined },
              v === "appears" ? "make the block appear" : "make the block go away");
        }} /><//>` : null}`;
}

const SWITCH_TYPES = [
  { id: "floor", art: "switch:once", label: "Floor", tip: "Link steps on it" },
  { id: "crystal", art: "switch:crystal", label: "Crystal", tip: "Link strikes it with anything he has" },
  { id: "eye", art: "switch:eye", label: "Eye", tip: "On the wall: an arrow shuts it" }];
const SWITCH_MODES = {
  floor: [{ id: "once", art: "switch:once", label: "Stays down", tip: "Pressed once, it stays pressed" },
          { id: "hold", art: "switch:hold", label: "Pops back", tip: "It's pressed only while something stands on it" },
          { id: "toggle", art: "switch:toggle", label: "On and off", tip: "Each press turns it on or off" }],
  crystal: [{ id: "once", art: "switch:crystal", label: "Once", tip: "Struck once, it stays so" },
            { id: "toggle", art: "switch:crystal:toggle", label: "On and off", tip: "Each blow turns it on or off" }],
  eye: [{ id: "once", art: "switch:eye", label: "Once", tip: "Shot once, it stays shut" },
        { id: "toggle", art: "switch:eye:toggle", label: "On and off", tip: "Each arrow turns it on or off" }],
};

// A switch made another kind: an eye goes on the wall nearest it, the others stand on the floor (null: no wall for one)
function switchAs(room, t, type) {
  const v = { ...t, type };
  for (const k of ["big", "on", "raise"]) delete v[k];
  if (type === "floor") delete v.type;
  else if (v.mode === "hold") delete v.mode;
  if (type !== "eye") return v;
  if (!isGrid(room) || !Array.isArray(v.cell)) return { ...v, raise: 60 };
  const wall = nearestWall(room, v.cell, null);
  return wall ? { ...v, on: "wall", yaw: wall[2] } : null;
}

function SwitchBody({ m, si, ri, ptr, t, end }) {
  const set = setter(ptr);
  const type = t.type || "floor";
  const change = (id) => {
    const next = switchAs(store.get(`/scenes/${si}/rooms/${ri}`), t, id);
    if (!next) return toast("An eye hangs on a wall: move the switch beside one first.", { kind: "bad" });
    store.set(ptr, next, "change the switch's kind");
    return sfx("pick");
  };
  return html`
    <${Row} label="Kind">
      <${Choice} label="what kind of switch" value=${type} options=${SWITCH_TYPES} onPick=${change} />
    <//>
    <${Row} label="How it works">
      <${Choice} label="how it works" value=${t.mode || "once"} options=${SWITCH_MODES[type]}
        onPick=${(v) => set({ mode: v === "once" ? undefined : v }, "change how the switch works")} />
      ${type === "floor" ? html`<label class="wb-check"><input type="checkbox" checked=${t.big === true}
        onChange=${(e) => set({ big: e.currentTarget.checked ? true : undefined }, "change the switch's size")} />
        <${Art} name="switch:big" size=${22} title="A big switch" /><span>Big: only a Goron's pound presses it</span>
        </label>` : null}
    <//>
    <${Row} label="It opens or changes"><${Links} m=${m} si=${si} ri=${ri} end=${end} from />
      ${!m.links.some((l) => l.from.id === end.id) ? html`<p class="wb-quiet">Nothing yet: Connect it to bars, a gate, a
        chest, a torch, a platform or a block.</p>` : null}<//>`;
}

function EnemyBody({ m, si, ri, ptr, t }) {
  const e = ENEMIES[t.enemy] || null, own = ofOcarina(t.enemy) ? "oot" : "mm";
  const [game, setGame] = useState(own);  // (whose are shown to choose from)
  useLayoutEffect(() => setGame(own), [ptr, own]);
  const change = (enemy, variant, label) => {
    const next = enemyAs(store.get(`/scenes/${si}/rooms/${ri}`), store.get(ptr), enemy, variant);
    if (typeof next === "string") return toast(next, { kind: "bad" });
    store.set(ptr, next, label);
    return sfx("pick");
  };
  const list = arr(obj(arr(m.scene.rooms)[ri]).put).map((x, k) => ({ x, k })).filter(({ x }) => x && x.kind ===
    "enemy" && x.enemy === t.enemy);
  const roomPtr = `/scenes/${si}/rooms/${ri}`;
  const more = () => {
    const at = spotIn(si, ri, (m.ends.get(ptr) || {}).spot);
    const v = { ...t };
    delete v.cell;
    delete v.pos;
    delete v.path;
    const near = m.ends.get(ptr) && m.ends.get(ptr).spot;
    const p = m.plans[ri];
    if (p && p.boxed && near) {
      const x = Math.max(p.x0 + 40, Math.min(p.x1 - 40, near[0] + 80));
      Object.assign(v, { pos: [Math.round(x / 10) * 10, Array.isArray(t.pos) ? t.pos[1] : p.base, near[1]] });
    } else Object.assign(v, at);
    store.insert(join(roomPtr, "put", "-"), v, "add another " + (e ? e.name : "enemy"));
    sfx("place");
  };
  const fewer = () => {
    const other = list.filter(({ k }) => join(roomPtr, "put", k) !== ptr).pop();
    if (!other) return;
    deletePart(si, join(roomPtr, "put", other.k), "take one " + (e ? e.name : "enemy") + " away");
    sfx("erase");
  };
  return html`
    <${Row} label="Which">
      <${Words} label="whose enemies" options=${ENEMY_GAMES} value=${game} onPick=${setGame} />
      <div class="wb-many"><${Choice} label="which enemy" cols=${4} size=${40} value=${t.enemy} options=${
        Object.entries(ENEMIES).filter(([id]) => ofOcarina(id) === (game === "oot")).map(
        ([id, x]) => ({ id, art: "enemy:" + id, label: x.name, tip: `${x.name}: ${x.about}` }))}
        onPick=${(v) => change(v, undefined, "make it a " + ENEMIES[v].name)} /></div>
      <div class="wb-holds"><b>${e ? e.name : "An enemy"}</b></div>
      ${e && e.variants.length > 1 ? html`<div class="wb-words">${e.variants.map(([id, w, about]) => html`<button
        type="button" key=${id} class=${"wb-word" + ((t.variant || e.variants[0][0]) === id ? " on" : "")}
        title=${about} onClick=${() => change(t.enemy, id, "make it " + w.toLowerCase())}>${w}</button>`)}</div>` : null}
    <//>
    ${goesAlong(t) && hasPath(t) ? html`<${PathRow} si=${si} ri=${ri} ptr=${ptr} t=${t} set=${setter(ptr)} Row=${Row}
      Choice=${Choice} flies />` : null}
    <${Row} label="How many here">
      <div class="wb-count"><button type="button" class="wb-btn" disabled=${list.length <= 1} onClick=${fewer}
        title="Take one away" aria-label="one fewer">−</button><b data-count>${list.length}</b><button type="button"
        class="wb-btn" onClick=${more} title="Add one more beside it" aria-label="one more">+</button></div>
    <//>`;
}

function PickupBody({ ptr, t }) {
  const set = setter(ptr);
  return html`<${Row} label="What it is">
    <${Choice} label="what it is" cols=${6} size=${24} value=${t.item || "rupee_green"} options=${PICKUPS.map(([id, w]) =>
      ({ id, art: itemArt(id), label: w }))} onPick=${(v) => set({ item: v }, "make it " + wordsOf(PICKUPS, v)
      .toLowerCase())} />
    <div class="wb-holds"><b>${wordsOf(PICKUPS, t.item || "rupee_green")}</b></div>
  <//>`;
}

const TOUCHES = [
  { id: "none", art: "item:nothing", label: "Nothing", tip: "Touching it does nothing: it's there to look at" },
  { id: "heal", art: "item:heart", label: "Heals", tip: "Touching it gives Link hearts back" },
  { id: "hurt", art: "touch:hurt", label: "Hurts", tip: "Touching it takes hearts from Link" },
  { id: "rupees", art: "item:rupee_green", label: "Rupees", tip: "Touching it gives Link Rupees" }];
// How much, by what it does: [amount, words, picture or null] (a heart is 16)
const AMOUNTS = {
  heal: [[16, "A heart"], [48, "Three hearts"], [320, "Every heart"]],
  hurt: [[8, "Half a heart"], [16, "A heart"], [32, "Two hearts"]],
  rupees: [[1, "A green Rupee (1)", "item:rupee_green"], [5, "A blue Rupee (5)", "item:rupee_blue"],
           [20, "A red Rupee (20)", "item:rupee_red"], [50, "A purple Rupee (50)", "item:rupee_purple"]],
};
function ThingBody({ m, si, ri, ptr, t, end }) {
  const set = setter(ptr);
  const touch = t.touch || "none";
  const amounts = AMOUNTS[touch];
  const amount = amounts ? (amounts.find(([n]) => n === t.amount) || [null])[0] : null;
  const touching = html`
    <${Row} label="Touching it">
      <${Choice} label="what touching it does" value=${touch} options=${TOUCHES} onPick=${(v) => set({ touch:
        v === "none" ? undefined : v, amount: AMOUNTS[v] ? AMOUNTS[v][0][0] : undefined }, v === "none" ?
        "make touching it do nothing" : "make touching it " + (v === "rupees" ? "give Rupees" : v === "heal" ?
        "heal Link" : "hurt Link"))} />
      ${amounts ? touch === "rupees" ? html`<${Choice} label="how many Rupees" value=${amount} options=${amounts.map(
        ([n, w, art]) => ({ id: n, art, tip: w }))} onPick=${(v) => set({ amount: v }, "change how many Rupees")} />` :
        html`<div class="wb-words" role="radiogroup" aria-label="how much">${amounts.map(([n, w]) => html`<button
          type="button" key=${n} role="radio" aria-checked=${amount === n} class=${"wb-word" + (amount === n ? " on" :
          "")} onClick=${() => amount !== n && set({ amount: n }, "change how much")}>${w}</button>`)}</div>` : null}
      ${touch === "flag" ? html`<${Links} m=${m} si=${si} ri=${ri} end=${end} from />` : null}
    <//>`;
  const rows = { m, si, ri, ptr, t, end, set, Row, Choice, Links };
  const moves = html`<${MotionRow} ...${rows} />`, happens = html`<${HappensRow} ...${rows} />`;
  if (isGate(t)) return html`<${GateBody} ...${rows} />`;
  if (isPlatform(t)) {
    return html`<${PlatformBody} ...${rows} more=${html`<details class="md-fold" data-fold="more"><summary>More it can
      do</summary>${moves}${touching}</details>`} />`;
  }
  if (t.model) {
    return html`<${ModelBody} ptr=${ptr} t=${t} Row=${Row} Choice=${Choice} set=${set} moves=${moves} touch=${touching}
      happens=${happens} />`;
  }
  return html`${touching}${moves}${happens}`;
}

function SignBody({ t }) {
  const name = typeof t.text === "string" ? t.text : null;
  const words = name ? textOf(get(store.project, join("/text", name))) : "";
  return html`<${Row} label="Its words">
    <div class="wb-sign">${words ? words.replace(/\{[^{}]*\}/g, " ").trim() : "(no words yet)"}</div>
    ${name ? html`<button type="button" class="wb-btn primary" data-write onClick=${() => {
      sfx("open");
      navigate(join("/text", name));
    }}>Write</button>` : html`<p class="wb-quiet">It talks instead: open More.</p>`}
  <//>`;
}

function OpenBody({ si, ri, ptr, t }) {
  let to = ptr;
  if (t.kind === "item") {
    const items = arr(store.project.items);
    const i = items.findIndex((it) => it && (it.id === t.item || it.name === t.item));
    to = i >= 0 ? `/items/${i}` : "/items";
  }
  const fight = t.kind === "boss" && gameFight(t);
  const what = t.kind === "person" ? "their looks, words and hours" : fight ? "what it needs and leaves" :
    t.kind === "boss" ? "its looks and attacks" :
    t.kind === "creature" ? "its body, its attacks and how tough it is" :
    "what it does";
  const beat = t.kind === "creature" && t.idle === "patrol";
  return html`${beat ? html`<${PathRow} si=${si} ri=${ri} ptr=${ptr} t=${t} set=${setter(ptr)} Row=${Row}
    Choice=${Choice} walks />` : null}
  ${fight ? html`<${FightBody} si=${si} ri=${ri} ptr=${ptr} t=${t} Row=${Row} />` : null}
  <${Row} label=${"Open " + what}><button type="button" class="wb-btn primary" data-open
    onClick=${() => {
      sfx("open");
      navigate(to);
    }}>Open</button><//>`;
}

// How many squares a rule's areas are: where Link stands, and where the foes to beat are
const SPOTS = [["small", 1], ["medium", 2], ["big", 3]], FOES = [["small", 3], ["medium", 5], ["big", 9]];
const AREAS = [{ id: "small", art: "block:small", label: "Small" }, { id: "medium", art: "block:medium", label: "Medium" },
               { id: "big", art: "block:large", label: "Big" }];

function RuleBody({ m, si, ri, ptr, t, rule }) {
  const set = setter(ptr);
  const w = obj(t.when);
  const area = Array.isArray(w.inside), foes = Array.isArray(w.beaten);
  const p = m.plans[ri];
  const cell = p && !p.boxed ? p.cell : 100;
  // (an area's size: the first of `sizes` it's no bigger than, in squares)
  const sizeOf = (b, sizes) => {
    const wide = Math.abs(b[b.length === 6 ? 3 : 2] - b[0]) / cell;
    return (sizes.find(([, n]) => wide < n + 0.5) || sizes[sizes.length - 1])[0];
  };
  const centre = (m.ends.get(ptr) || {}).spot || [0, 0];
  const box = (n) => {
    const h = (n * cell) / 2;
    return [Math.round(centre[0] - h), Math.round(centre[1] - h), Math.round(centre[0] + h), Math.round(centre[1] + h)];
  };
  const whenSet = (changes, label) => {
    const v = { ...w, ...changes };
    for (const k of Object.keys(v)) if (v[k] === undefined) delete v[k];
    set({ when: v }, label);
  };
  return html`
    <p class="wb-say" data-say>${rule ? ruleWords(m, rule, ri) : ""}</p>
    <${Row} label="When">
      <label class="wb-check"><input type="checkbox" checked=${area} onChange=${(e) => whenSet({ inside:
        e.currentTarget.checked ? box(1) : undefined }, "change where Link stands")} /><${Art} name="area"
        size=${22} title="The spot" /><span>Link stands on the spot</span></label>
      ${area ? html`<${Choice} label="how big the spot is" value=${sizeOf(w.inside, SPOTS)} options=${AREAS}
        onPick=${(v) => whenSet({ inside: box(SPOTS.find(([k]) => k === v)[1]) }, "size the spot")} />` : null}
      <label class="wb-check"><input type="checkbox" checked=${w.cleared === true} onChange=${(e) => whenSet({
        cleared: e.currentTarget.checked ? true : undefined }, "change whether the room is cleared")} /><${Art}
        name="lock:cleared" size=${22} title="Every enemy beaten" /><span>Every enemy here is beaten</span></label>
      <label class="wb-check"><input type="checkbox" data-foes checked=${foes} onChange=${(e) => whenSet({ beaten:
        e.currentTarget.checked ? box(FOES[0][1]) : undefined }, "change whose foes are beaten")} /><${Art}
        name="area:foes" size=${22} title="The foes round it beaten" /><span>The foes round it are beaten</span></label>
      ${foes ? html`<${Choice} label="how far round it" value=${sizeOf(w.beaten, FOES)} options=${AREAS}
        onPick=${(v) => whenSet({ beaten: box(FOES.find(([k]) => k === v)[1]) }, "size where the foes are")} />` : null}
      <${Choice} label="for how long" value=${!w.after ? "now" : w.after >= 3 ? "long" : "short"} options=${[
        { id: "now", art: "wire:cause", label: "Right away" }, { id: "short", art: "wait:short", label: "A second",
          tip: "Link stands there a second first" }, { id: "long", art: "wait:long", label: "Three seconds",
          tip: "Link stands there three seconds first" }]}
        onPick=${(v) => whenSet({ after: v === "now" ? undefined : v === "short" ? 1 : 3 }, "change how long")} />
    <//>
    <${Row} label="Then"><${Links} m=${m} si=${si} ri=${ri} end=${(rule && rule.areas[0]) || m.ends.get(ptr)} from />
      <label class="wb-check"><input type="checkbox" checked=${t.chime !== false} onChange=${(e) => set({ chime:
        e.currentTarget.checked ? undefined : false }, "change the chime")} /><${Art} name="music" size=${22} title="A chime" />
        <span>A chime plays</span></label>
      <${Choice} label="how often" value=${t.every ? "every" : "once"} options=${[
        { id: "once", art: "switch:once", label: "Once" }, { id: "every", art: "switch:toggle", label: "Every time" }]}
        onPick=${(v) => set({ every: v === "every" ? true : undefined }, "change how often")} />
    <//>`;
}

const DOOR_KINDS = [
  { id: "door", art: "door:door", label: "Door" }, { id: "shutter", art: "door:bars", label: "Bars" },
  { id: "boss", art: "door:boss", label: "Boss door", tip: "Locked: the boss key opens it" },
  { id: "opening", art: "door:opening", label: "Opening" },
  { id: "hall", art: "door:passage", label: "Passage", tip: "A dark passage the next room loads behind" }];

export function DoorBody({ m, si, ri, ptr, d, end }) {
  const kind = d.kind || "door";
  const setKind = (k) => {
    const v = { ...d, kind: k };
    const keyed = d.lock && typeof d.lock === "object" && "key" in d.lock;
    if (k === "boss") v.lock = keyed ? d.lock : { key: freeSwitch(si) };
    else if (kind === "boss") delete v.lock;
    if (k !== "shutter" && (d.lock === "clear" || (d.lock && typeof d.lock === "object" && "switch" in d.lock))) {
      delete v.lock;
    }
    if (k === "hall" || k === "opening") delete v.lock;
    else {
      delete v.wide;
      delete v.tall;
    }
    store.set(ptr, v, "make it " + doorName(k));
    sfx("pick");
  };
  return html`
    <${Row} label="Kind">
      <${Choice} label="what kind of door" cols=${5} size=${30} value=${kind} options=${DOOR_KINDS}
        onPick=${setKind} />
      <div class="wb-holds"><b>${cap(doorName(kind))}</b></div>
    <//>
    <${Row} label="Opens"><${LockPick} m=${m} si=${si} ri=${ri} ptr=${ptr} d=${d} end=${end} /><//>`;
}

// A door's lock, by what opens it: freely, a small key, the room cleared, a switch, the boss key
export function LockPick({ m, si, ri, ptr, d, end }) {
  const kind = d.kind || "door";
  const lock = d.lock;
  const now = kind === "boss" ? "boss" : lock === "clear" ? "cleared" : lock && typeof lock === "object" &&
    "switch" in lock ? "switch" : lock && typeof lock === "object" && "key" in lock ? "key" : "none";
  const rooms = end ? end.rooms : [];
  const switches = [];
  for (const j of rooms) {
    if (j < 0) continue;
    for (const e of m.ends.values()) {
      if (e.type === "thing" && e.ri === j && (obj(e.value).kind === "switch" || setsFlag(e.value))) switches.push(e);
    }
  }
  const withEnemies = rooms.filter((j) => j >= 0 && arr(obj(arr(m.scene.rooms)[j]).put).some(isFoe));
  const pick = (v) => {
    if (v === now) return;
    if (v === "none") {
      if (kind === "boss") return toast("The boss door always needs the boss key.", { kind: "bad" });
      store.set(ptr, without(d, "lock"), "unlock it");
    } else if (v === "key") {
      store.set(ptr, { ...without(d, "wide", "tall"), kind: kind === "shutter" ? "shutter" : "door",
                       lock: { key: freeSwitch(si) } }, "lock it with a key");
    } else if (v === "boss") {
      store.set(ptr, { ...without(d, "wide", "tall"), kind: "boss", lock: { key: freeSwitch(si) } },
                "make it the boss door");
    } else if (v === "cleared") {
      const j = withEnemies.includes(rooms[1]) ? rooms[1] : withEnemies[0] !== undefined ? withEnemies[0] :
        ri !== null && rooms.includes(ri) ? ri : rooms[1];
      const res = connect(si, m.roomEnd(j), end);
      if (!res.ok) return toast(res.why, { kind: "bad" });
    } else if (v === "switch") {
      if (!switches.length) {
        return toast("Put a switch in a room beside it first, then Connect the switch to it.", { kind: "bad" });
      }
      const res = connect(si, switches[0], end);
      if (!res.ok) return toast(res.why, { kind: "bad" });
    }
    sfx(v === "none" ? "erase" : "connect");
  };
  const opts = [{ id: "none", art: "lock:none", label: "Freely" }, { id: "key", art: "lock:key", label: "Small key" },
                { id: "cleared", art: "lock:cleared", label: "Room beaten", tip: "Bars that open when every enemy in " +
                  "the room is beaten" },
                { id: "switch", art: "lock:switch", label: "A switch" },
                { id: "boss", art: "lock:boss-key", label: "Boss key" }];
  const links = m.links.filter((l) => end && l.to.id === end.id);
  return html`<${Choice} label="what opens it" cols=${5} size=${30} value=${now} options=${opts} onPick=${pick} />
    <div class="wb-holds"><b>${{ none: "Open to Link", key: "A small key opens it", cleared: "Opens when the room is " +
      "beaten", switch: "Opens with a switch", boss: "The boss key opens it" }[now]}</b></div>
    ${links.length ? html`<${Links} m=${m} si=${si} ri=${ri} end=${end} to />` : null}`;
}

const without = (v, ...keys) => {
  const out = { ...obj(v) };
  for (const k of keys) delete out[k];
  return out;
};

// ------------------------------------------------------------------------------------------------- the bubble

const KIND_ART = { chest: "chest:small", torch: "torch:lit", block: "block:medium", switch: "switch:once",
                   event: "rule", thing: "thing" };
export const partArt = (t) => {
  const o = obj(t);
  if (o.model && (o.kind === "thing" || o.kind === "person")) return modelArt(o.model, o.model_look);
  if (isProp(o)) return propArt(o);
  if (o.kind === "enemy") return "enemy:" + o.enemy;
  if (o.kind === "boss") return lookArt(bossLook(o));
  if (o.kind === "creature") return lookArt(creatureOf(o).look);
  if (o.kind === "chest") return "chest:" + (o.size || "small");
  if (o.kind === "pickup") return itemArt(o.item || "rupee_green");
  if (o.kind === "torch") return o.lit === "unlit" || o.lit === "sets_switch" ? "torch:unlit" : "torch:lit";
  if (o.kind === "switch") {
    return o.type === "crystal" || o.type === "eye" ? `switch:${o.type}${o.mode === "toggle" ? ":toggle" : ""}` :
      o.big ? "switch:big" : "switch:" + (o.mode || "once");
  }
  if (o.kind === "block") return "block:" + (o.size || "medium");
  return KIND_ART[o.kind] || o.kind || "item:item";
};

// Turn's picture: an arrow round
const TURN = html`<svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor"
  stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M19.5 13A7.5 7.5 0 1 1 17 6.6" />
  <path d="M18 2.5V7.5H13" /></svg>`;

// Copy's picture: one sheet over another
const COPY = html`<svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor"
  stroke-width="2.4" stroke-linejoin="round"><rect x="8.5" y="8.5" width="12" height="12" rx="2" />
  <path d="M15.5 5.5v-2h-12v12h2" stroke-linecap="round" /></svg>`;

const TURNS = new Set(["chest", "torch", "block", "switch", "enemy", "person", "sign", "thing", "pot", "crate",
                       "pickup", "boss", "item", "actor", "creature", "prop"]);

// Whether a start point is the one the project's game begins at
function beginsAt(si, k) {
  const { start, scenes } = obj(store.project), scene = obj(arr(scenes)[si]);
  return obj(start).scene === scene.name && (obj(start).spawn || 0) === k;
}

export function Bubble({ m, si, ri, roomPtr, plan, view, selected, select, st }) {
  const card = useRef(null);
  const away = useLeave("wb-leaving", "wb", "wb-gone", card);  // (put away: its afterimage fades, ui/motion.js)
  const [drawer, setDrawer] = useState(null);
  const [, again] = useState(0);  // (a fold opened: placed again, at its new height)
  const thingRe = new RegExp(`^${roomPtr}/put/(\\d+)$`);
  const doorRe = new RegExp(`^/scenes/${si}/doors/(\\d+)$`);
  const spawnRe = new RegExp(`^/scenes/${si}/spawns/(\\d+)$`);
  let kind = null, end = null, value = null, anchor = null;
  if (st.focus && st.focus.type === "room" && st.focus.ri === ri) {
    kind = "room";
    end = m.roomEnd(ri);
    anchor = clearSpot(m, ri, plan);
  } else if (selected && thingRe.test(selected)) {
    end = m.ends.get(selected);
    value = obj(get(store.project, selected));
    kind = "thing";
    anchor = end && end.spot;
  } else if (selected && doorRe.test(selected)) {
    end = m.ends.get(selected);
    if (end && end.rooms.includes(ri)) {
      kind = "door";
      value = obj(end.value);
      anchor = end.spot;
    }
  } else if (selected && spawnRe.test(selected)) {
    value = obj(get(store.project, selected));
    const p = m.plans[ri];
    const g2 = value && p ? (Array.isArray(value.cell) && !p.boxed ? [p.xs[0] + (value.cell[0] + 0.5) * p.cell,
      p.zs[0] + (value.cell[1] + 0.5) * p.cell] : Array.isArray(value.pos) ? [value.pos[0], value.pos[2]] : null) : null;
    if (g2) {
      kind = "spawn";
      anchor = g2;
    }
  }

  useLayoutEffect(() => {
    const el = card.current;
    if (!el || !plan) return;
    const [sx, sy] = plan.toScreen(anchor[0], anchor[1]);
    const w = plan.w, h = plan.h;
    const W = el.offsetWidth;  // (.wb's in wires.css, less on a phone)
    // (never under the plan's foot: its zoom, its line of words, the toasts)
    const foot = () => (plan.chrome ? plan.footTop - 8 : h - STATUS_H);
    el.style.maxHeight = foot(w) - 8 + "px";
    let ch = el.offsetHeight;
    const clear = (l, t) => {  // (out of simple mode's 3D peek)
      const [l1, t1] = plan.clearOf ? plan.clearOf(l, Math.max(8, Math.min(t, foot(l) - ch)), W, ch) : [l, t];
      return [l1, Math.max(8, Math.min(t1, foot(l1) - ch))];
    };
    const top = Math.max(8, Math.min(h - ch - 8, sy - 40));
    // Beside the room where there's room for it, on the side nearer the part, so the room stays free to build in
    const p = m.plans[ri];
    let at = null;
    if (p) {
      const [rl, rt, rr, rb] = roomBox(plan, p);
      const sides = [[rr + 16, top], [rl - 16 - W, top]];
      if (sx < (rl + rr) / 2) sides.reverse();
      for (const [l0, t0] of sides) {
        if (l0 < 8 || l0 + W > w - 8) continue;
        const [l, t] = clear(l0, t0);
        if (l + W <= rl || l >= rr || t + ch <= rt || t >= rb) {
          at = [l, t];
          break;
        }
      }
    }
    if (!at) {  // (a room as big as the view: beside the part, off it and its path's stops, its stands, or its way home)
      const beside = [sx + 30, sx - 30 - W].filter((l) => l >= 8 && l + W <= w - 8);
      const tries = [...(beside.length ? beside : [Math.max(8, Math.min(w - W - 8, sx - W / 2))]), w - W - 8, 8];
      const room = arr(m.scene.rooms)[ri], home = kind === "thing" && homeOf(room, value);
      const places = kind !== "thing" ? [] : home ? [0.35, 0.7, 1].map((k) => home.from.map((n, i) => n + (home.to[i] - n) *
        k)) : hasPath(value) ? pathOf(room, value) : arr(standsOf(room, value)).map((p) => pointAt(room, p));
      const stops = [[sx, sy], ...places.filter(Boolean).map(([x, y, z]) => plan.toScreen(x, z, y))];
      const over = ([l, t]) => stops.filter(([x, y]) => x > l - 18 && x < l + W + 18 && y > t - 18 && y < t + ch + 18).length;
      at = tries.map((l) => clear(l, top)).reduce((a, b) => (over(b) < over(a) ? b : a));
    }
    if (at[1] + ch > foot(at[0])) {
      el.style.maxHeight = foot(at[0]) - at[1] + "px";
      ch = el.offsetHeight;
    }
    el.style.left = at[0] + "px";
    el.style.top = at[1] + "px";
  });

  if (!kind || !anchor || !plan) return drawer ? html`<${Drawer} d=${drawer} onClose=${() => setDrawer(null)} />` : null;
  const ptr = kind === "room" ? null : selected;
  const t = value || {};
  const close = () => {
    select(null);
    wires.set({ focus: null, connecting: null });
  };
  const connecting = st.connecting && st.connecting.ri === ri && end && st.connecting.cause.id === end.id;
  const canCause = kind === "room" || (kind === "thing" && (["switch", "torch", "event"].includes(t.kind) ||
    keyOf(t) || isFoe(t) || setsFlag(t)));
  const startConnect = () => {
    const cause = isFoe(t) ? m.roomEnd(ri) : end;
    sfx("pick");
    wires.set({ connecting: connecting ? null : { si, ri, cause } });
  };
  const del = () => {
    if (kind === "spawn") {
      const k = +spawnRe.exec(selected)[1];
      if (arr(get(store.project, `/scenes/${si}/spawns`)).length <= 1) {
        return toast("A dungeon needs a start point: move it instead.", { kind: "bad" });
      }
      act.deleteSpawn(si, k);
      sfx("erase");
      return;
    }
    const name = kind === "door" ? "the " + doorName(value.kind || "door") : partName(t);
    deletePart(si, selected, "delete " + name);
    select(null);
    sfx("erase");
    undoToast(`Deleted ${name}.`);
  };
  const turn = () => {
    store.set(selected, turnedTo(arr(m.scene.rooms)[ri], obj(get(store.project, selected)), 90), "turn it");
    sfx("pick");
  };
  const name = kind === "room" ? "All beaten" : kind === "door" ? cap(doorName(value.kind || "door")) :
    kind === "spawn" ? "Start point" : t.kind === "enemy" && ENEMIES[t.enemy] ? ENEMIES[t.enemy].name :
      cap(partName(t).replace(/^the /, ""));
  const art = kind === "room" ? "lock:cleared" : kind === "door" ? "door:" + (value.kind || "door") :
    kind === "spawn" ? "start" : partArt(t);
  const rule = kind === "thing" && t.kind === "event" ? m.rules.find((r) => r.ptr === ptr) : null;

  let body = null;
  const props = { m, si, ri, ptr, t, end };
  if (kind === "room") {
    body = html`<p class="wb-say">When every enemy in this room is beaten...</p>
      <${Row} label="It opens or makes appear"><${Links} m=${m} si=${si} ri=${ri} end=${end} from />
      ${!m.links.some((l) => l.from.id === end.id) ? html`<p class="wb-quiet">Nothing yet: Connect it to bars or a
        chest.</p>` : null}<//>`;
  } else if (kind === "door") body = html`<${DoorBody} m=${m} si=${si} ri=${ri} ptr=${ptr} d=${value} end=${end} />`;
  else if (kind === "spawn") {
    body = html`<p class="wb-say">Where Link comes in. Turn it to face the way he walks in.</p>
      ${beginsAt(si, +spawnRe.exec(selected)[1]) ? html`<${Row} label="What he begins with"><p class="wb-quiet">${beginsWith(
        store.project)}</p><button type="button" class="wb-btn" data-link-open onClick=${openLink}>Choose</button><//>` : null}`;
  }
  else if (t.kind === "chest") body = html`<${ChestBody} key=${ptr} ...${props} />`;
  else if (t.kind === "pot" || t.kind === "crate") body = html`<${DropBody} ...${props} />`;
  else if (t.kind === "torch") body = html`<${TorchBody} ...${props} />`;
  else if (t.kind === "block") body = html`<${BlockBody} ...${props} />`;
  else if (t.kind === "switch") body = html`<${SwitchBody} ...${props} />`;
  else if (t.kind === "enemy") body = html`<${EnemyBody} ...${props} />`;
  else if (t.kind === "pickup") body = html`<${PickupBody} ...${props} />`;
  else if (t.kind === "sign") body = html`<${SignBody} ...${props} />`;
  else if (t.kind === "person" || t.kind === "boss" || t.kind === "creature" || t.kind === "item") body = html`<${OpenBody} ...${props} />`;
  else if (t.kind === "event") body = html`<${RuleBody} ...${props} rule=${rule} />`;
  else if (t.kind === "thing") body = html`<${ThingBody} key=${ptr} ...${props} />`;
  else if (isProp(t)) {
    body = html`<${PropBody} key=${ptr} ...${props} set=${setter(ptr)} Row=${Row} Choice=${Choice} Links=${Links}
      DropRow=${DropRow} />`;
  }
  if (keyOf(t)) {
    body = html`${body}<${Row} label="It opens"><${Links} m=${m} si=${si} ri=${ri} end=${end} from />
      ${!m.links.some((l) => l.from.id === end.id) ? html`<p class="wb-quiet">No door yet: Connect it to the door it
        opens.</p>` : null}<//>`;
  }

  return html`
    <div class=${"wb" + (connecting ? " small" : "")} ref=${away} data-bubble=${kind === "thing" ? t.kind : kind} data-ptr=${ptr || ""}
      onPointerDown=${(e) => e.stopPropagation()} onWheel=${(e) => e.stopPropagation()}>
      <header class="wb-head"><${Art} name=${art} size=${36} title=${name} /><h3 class=${name.length > 13 ? "long" : ""}>${name}</h3>
        ${kind === "thing" && !connecting && copyable(ptr) ? html`<button type="button" class="wb-copy" data-act="copy"
          title="Copy it as it's set up, to put again (Ctrl+D)" aria-label="Copy it" onClick=${() => {
            if (takeCopy(ptr)) hold({ type: "part", id: "copy" });
          }}>${COPY}</button>` : null}
        <button type="button" class="wb-close" title="Close" aria-label="close" onClick=${close}>×</button></header>
      ${connecting ? html`<div class="wb-connecting" data-connecting><${Art} name="wire:cause" size=${22} title="Connecting" />
        <span>Click what it opens or changes: it's lit on the plan.</span>
        <button type="button" class="wb-btn" onClick=${() => wires.set({ connecting: null })}>Stop</button></div>` : null}
      ${connecting ? null : html`<div class="wb-body" onToggleCapture=${() => again((n) => n + 1)}>${body}</div>`}
      ${connecting ? null : html`<footer class="wb-foot">
        ${kind === "spawn" || (kind === "thing" && TURNS.has(t.kind)) ? html`<button type="button" class="wb-btn"
          data-act="turn" title="Turn it a quarter (Q and E turn it too)" aria-label="Turn" onClick=${turn}>${TURN}
          </button>` : null}
        ${canCause ? html`<button type="button" class=${"wb-btn" + (connecting ? " on" : " primary")} data-act="connect"
          title="Connect it to what it opens or changes" onClick=${startConnect}><${Art} name="wire:link" size=${18} />
          Connect</button>` : null}
        ${kind !== "room" ? html`<button type="button" class="wb-btn danger" data-act="delete" title="Delete it (Undo
          brings it back)" onClick=${del}>Delete</button>` : null}
        ${kind !== "room" ? html`<button type="button" class="wb-btn" data-act="more" title="Every setting it has"
          onClick=${() => setDrawer(drawer && drawer.ptr === ptr ? null : { ptr })}>More</button>` : null}
      </footer>`}
    </div>
    ${drawer ? html`<${Drawer} d=${drawer} onClose=${() => setDrawer(null)} />` : null}`;
}

// Advanced's inspector for it, every field, in a drawer at the plan's side
function Drawer({ d, onClose }) {
  const value = get(store.project, d.ptr);
  if (value === undefined) return null;
  const found = inspectorFor(d.ptr, value);
  const View = found && found.entry.component;
  return html`<aside class="wb-drawer" data-drawer onPointerDown=${(e) => e.stopPropagation()}
    onWheel=${(e) => e.stopPropagation()}>
    <header><h3>Every setting</h3><button type="button" class="wb-close" aria-label="close" onClick=${onClose}>×</button>
    </header>
    <div class="wb-drawer-body"><${FormContext.Provider} value=${formContext}>${View ? html`<${View} ptr=${d.ptr}
      value=${value} params=${found.params} />` : null}<//></div>
  </aside>`;
}
