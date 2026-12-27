// The inspectors of the game's own pieces put in a room (makerkit/parts/puzzles.py: chest, pot, crate, torch, push
// block, switch, enemy, pickup), the general thing (parts/things.py), an actor of the game's by name, and a
// sign (parts/people.py): each says what it is and does in a sentence, and its fields in plain words.
import { html, useEffect, useState } from "../lib/html.js";
import { join } from "../lib/pointer.js";
import { store, useProject } from "../store.js";
import { FlagPick, NumberFlag, flagWords, freeSwitch } from "./flags.js";
import { HalfDays, Insp, ItemPick, Line, MessageField, OwnItems, PICKERS, Seg, Where, itemWords, setter,
         useThing } from "./common.js";
import { ENEMIES, ENEMY_GAMES, enemyWords, ofOcarina } from "./enemies.js";
import { enemyAs } from "./foes.js";
import { DROPS, PICKUPS, textOf, wordsOf } from "./words.js";
import { modelName, modelOf } from "../models/catalog.js";
import { chooseModel } from "../models/picker.js";
import { LEAVES, Looks, ModelPick, setModel } from "../models/settings.js";
import { NumberInput } from "../forms/index.js";
import { navigate, select } from "../nav.js";
import { pathFor } from "../rooms/paths.js";
import { Button, toast } from "../ui/index.js";

const arr = (v) => (Array.isArray(v) ? v : []);
const roomName = (room, ri) => (room && room.name ? room.name : `room ${ri + 1}`);

// A note when a piece needs the dungeon keep and its scene isn't a dungeon
function DungeonNote({ scene, si, what }) {
  if (scene.kind === "dungeon") return null;
  return html`<div class="pp-note warn">${what} needs the dungeon's own pieces: this scene's kind is
    ${scene.kind ? ` "${scene.kind}"` : " not set"}. <button type="button" class="linkish"
    onClick=${() => store.set(`/scenes/${si}/kind`, "dungeon", "make the scene a dungeon")}>Make it a dungeon</button>
  </div>`;
}

const flagValue = (v) => (v && typeof v === "object" ? Object.values(v)[0] : v);

// ---------------------------------------------------------------------------------------------------------- a chest

export function ChestInsp({ ptr }) {
  const { value: t, room, si } = useThing(ptr);
  const project = useProject((p) => p);
  const set = setter(ptr);
  const size = t.size || "small";
  const appear = t.appear === undefined ? "start" : t.appear === "cleared" ? "cleared" : "switch";
  const sizeWords = { small: "A small chest", big: "A big chest", ornate: "The ornate chest" }[size] || "A chest";
  const appears = appear === "start" ? "It's there from the start" : appear === "cleared" ?
    "It appears as the room is cleared" : `It appears when ${flagWords(t.appear, "s")} is set${t.falls ?
      ", falling in from where it's put" : ""}`;
  const say = `${sizeWords} holding ${t.item ? itemWords(project, t.item) : "nothing yet"}. ${appears}; opened, chest ` +
    `flag ${flagValue(t.flag) ?? "(none)"} remembers it for the cycle.`;
  return html`<${Insp} ptr=${ptr} kind="chest" say=${say}>
    <${Line} label="Holds" ptr=${join(ptr, "item")}
      help="One of the game's items or one of yours, given as Link opens it">
      <${ItemPick} value=${t.item} chest own onChange=${(v) => set("item", v, "change what the chest holds")} />
      <${OwnItems} value=${t.item} label="your items in the chest" onChange=${(v) => set("item", v,
        "put " + itemWords(project, v) + " in the chest")} /><//>
    <${Line} label="Size" ptr=${join(ptr, "size")}>
      <${Seg} label="size" value=${size} onChange=${(v) => store.batch("change the chest's size", () => {
        set("size", v === "small" ? undefined : v);
        if (v === "ornate") set("appear", undefined);
      })} options=${[["small", "Small"], ["big", "Big"], ["ornate", "Ornate", "The boss key's chest: there from the start"]]} />
    <//>
    <${Line} label="Opened" ptr=${join(ptr, "flag")} help="Its chest flag: once opened it stays open for the cycle">
      <${NumberFlag} value=${t.flag} si=${si} kind="c" self=${join(ptr, "flag")} label="chest flag"
        onChange=${(v) => set("flag", v, "change the chest's flag")} /><//>
    ${size === "ornate" ? null : html`<${Line} label="Appears" ptr=${join(ptr, "appear")}>
      <${Seg} label="when it appears" value=${appear} onChange=${(v) => store.batch("change when the chest appears",
        () => {
          if (v === "start") {
            set("appear", undefined);
            set("falls", undefined);
          } else if (v === "cleared") {
            set("appear", "cleared");
            set("falls", undefined);
          } else set("appear", { switch: freeSwitch(si) });
        })} options=${[["start", "From the start"], ["switch", "On a switch flag"], ["cleared", "When the room's cleared",
          "When its last enemy is beaten"]]} />
      ${appear === "switch" ? html`<${FlagPick} si=${si} allow=${["s"]} value=${t.appear} self=${join(ptr, "appear")}
        label="the switch flag it appears on" onChange=${(v) => set("appear", v, "change what the chest appears on")} />
        <label class="check"><input type="checkbox" checked=${t.falls === true}
          onChange=${(e) => set("falls", e.currentTarget.checked ? true : undefined, "change whether the chest falls")} />
          <span>Falls in from up high (put it 60 or more over the floor)</span></label>` : null}
    <//>`}
    <${Where} ptr=${ptr} value=${t} room=${room} />
    <${HalfDays} ptr=${ptr} value=${t} />
  <//>`;
}

// --------------------------------------------------------------------------------------------------- a pot, a crate

export function Remembers({ ptr, t, si, what }) {
  const set = setter(ptr);
  return html`<${Line} label="Taken" ptr=${join(ptr, "flag")} help=${t.flag === undefined ?
    `Its drop is there again each time Link comes in` : `Once ${what} is taken, a collectible flag keeps it gone for the cycle`}>
    <${NumberFlag} value=${t.flag} si=${si} kind="o" self=${join(ptr, "flag")} optional="There again each visit"
      label="collectible flag" onChange=${(v) => set("flag", v, "change what remembers it's taken")} /><//>`;
}

export function PotInsp({ ptr }) {
  const { value: t, room, si } = useThing(ptr);
  const set = setter(ptr);
  const drop = t.drop || "nothing";
  const say = `A pot. Broken, it drops ${drop === "nothing" ? "nothing" : wordsOf(DROPS, drop).toLowerCase()}` +
    `${drop !== "nothing" ? (t.flag === undefined ? ", there again each visit" : `, gone for the cycle once taken`) : ""}.`;
  return html`<${Insp} ptr=${ptr} kind="pot" say=${say}>
    <${Line} label="Drops" ptr=${join(ptr, "drop")}><select class="in" aria-label="what it drops" value=${drop}
      onChange=${(e) => set("drop", e.currentTarget.value === "nothing" ? undefined : e.currentTarget.value,
        "change what the pot drops")}>${DROPS.map(([k, w]) => html`<option value=${k}>${w}</option>`)}</select><//>
    <${Remembers} ptr=${ptr} t=${t} si=${si} what="its drop" />
    <${Where} ptr=${ptr} value=${t} room=${room} yaw=${false} />
    <${HalfDays} ptr=${ptr} value=${t} />
  <//>`;
}

export function CrateInsp({ ptr }) {
  const { value: t, room, si } = useThing(ptr);
  const set = setter(ptr);
  const drop = t.drop || "nothing";
  const say = `${t.big ? "A big crate: only a bomb, a powder keg or a Goron's punch breaks it" :
    "A small crate: Link's sword breaks it"}. It drops ${drop === "nothing" ? "nothing" :
    wordsOf(DROPS, drop).toLowerCase()}.`;
  return html`<${Insp} ptr=${ptr} kind="crate" say=${say}>
    <${Line} label="Size" ptr=${join(ptr, "big")}><${Seg} label="size" value=${!!t.big}
      onChange=${(v) => set("big", v ? true : undefined, "change the crate's size")}
      options=${[[false, "Small", "The sword breaks it"], [true, "Big", "Only a bomb, a powder keg or a Goron's punch"]]} />
    <//>
    <${Line} label="Drops" ptr=${join(ptr, "drop")}><select class="in" aria-label="what it drops" value=${drop}
      onChange=${(e) => set("drop", e.currentTarget.value === "nothing" ? undefined : e.currentTarget.value,
        "change what the crate drops")}>${DROPS.map(([k, w]) => html`<option value=${k}>${w}</option>`)}</select><//>
    <${Remembers} ptr=${ptr} t=${t} si=${si} what="its drop" />
    <${Where} ptr=${ptr} value=${t} room=${room} />
    <${HalfDays} ptr=${ptr} value=${t} />
  <//>`;
}

// ---------------------------------------------------------------------------------------------------------- a torch

const TORCH = [["lit", "Lit", "Burning from the start"], ["unlit", "Unlit", "Link can light it"],
               ["by_switch", "Lit by a flag", "Burning while a switch flag is set"],
               ["sets_switch", "Sets a flag", "Unlit; lit, it sets a switch flag"]];

export function TorchInsp({ ptr }) {
  const { value: t, room, si } = useThing(ptr);
  const set = setter(ptr);
  const lit = t.lit || "lit";
  const f = flagWords(t.flag, "s");
  const say = { lit: "A torch, burning from the start.",
                unlit: "An unlit torch: Link lights it with a burning Deku Stick or a fire arrow.",
                by_switch: `A torch that burns while ${f} is set.`,
                sets_switch: `An unlit torch: once Link lights it (a burning Deku Stick, a fire arrow), it sets ${f}.` }[lit];
  return html`<${Insp} ptr=${ptr} kind="torch" say=${say}>
    <${Line} label="Fire" ptr=${join(ptr, "lit")}><${Seg} label="its fire" value=${lit} options=${TORCH}
      onChange=${(v) => store.batch("change the torch", () => {
        set("lit", v === "lit" ? undefined : v);
        if (v === "lit" || v === "unlit") set("flag", undefined);
        else if (t.flag === undefined) set("flag", freeSwitch(si));
      })} /><//>
    ${lit === "by_switch" || lit === "sets_switch" ? html`<${Line} label="Switch flag" ptr=${join(ptr, "flag")}
      help=${lit === "by_switch" ? "It burns while this is set" : "Lit, it sets this"}>
      <${FlagPick} si=${si} allow=${["s"]} plain="s" value=${t.flag} self=${join(ptr, "flag")} label="its switch flag"
        onChange=${(v) => set("flag", v, "change the torch's flag")} /><//>` : null}
    <${Where} ptr=${ptr} value=${t} room=${room} yaw=${false} />
    <${HalfDays} ptr=${ptr} value=${t} />
  <//>`;
}

// ---------------------------------------------------------------------------------------------------- a push block

export function BlockInsp({ ptr }) {
  const { value: t, room, scene, si } = useThing(ptr);
  const set = setter(ptr);
  const size = t.size || "medium";
  const on = t.gone_on !== undefined ? "gone" : t.appears_on !== undefined ? "appears" : "always";
  const strength = size === "small" ? "in any form" : "only with a Zora's or a Goron's strength";
  const flag = on === "gone" ? t.gone_on : t.appears_on;
  const say = `A ${size} push block: Link grabs it and pushes or pulls it 60 at a time, ${strength}.` +
    (on === "gone" ? ` It's gone once ${flagWords(flag, "s")} is set.` : on === "appears" ?
      ` It's there only once ${flagWords(flag, "s")} is set.` : "");
  return html`<${Insp} ptr=${ptr} kind="block" say=${say}>
    <${DungeonNote} scene=${scene} si=${si} what="A push block" />
    <${Line} label="Size" ptr=${join(ptr, "size")} help=${`Moved ${strength}`}>
      <${Seg} label="size" value=${size} onChange=${(v) => set("size", v === "medium" ? undefined : v, "change the block's size")}
        options=${[["small", "Small", "Any form moves it"], ["medium", "Medium", "A Zora's or a Goron's strength"],
                   ["large", "Large", "A Zora's or a Goron's strength"]]} /><//>
    <${Line} label="There" ptr=${join(ptr, on === "appears" ? "appears_on" : "gone_on")}>
      <${Seg} label="when it's there" value=${on} onChange=${(v) => store.batch("change when the block is there", () => {
        const f = flag !== undefined ? flag : freeSwitch(si);
        set("gone_on", v === "gone" ? f : undefined);
        set("appears_on", v === "appears" ? f : undefined);
      })} options=${[["always", "Always"], ["gone", "Gone on a flag", "Gone once a switch flag is set"],
                     ["appears", "Appears on a flag", "There only once a switch flag is set"]]} />
      ${on !== "always" ? html`<${FlagPick} si=${si} allow=${["s"]} plain=${typeof flag === "number" ? "s" : null}
        value=${flag} self=${join(ptr, on === "gone" ? "gone_on" : "appears_on")} label="its switch flag"
        onChange=${(v) => set(on === "gone" ? "gone_on" : "appears_on", v, "change the block's flag")} />` : null}
    <//>
    <${Where} ptr=${ptr} value=${t} room=${room} yaw=${false} />
    <${HalfDays} ptr=${ptr} value=${t} />
  <//>`;
}

// --------------------------------------------------------------------------------------------------------- a switch

const SWITCHES = { floor: ["A floor switch", "Stepping on it"], crystal: ["A crystal switch", "Any blow on it"],
                   eye: ["An eye switch", "An arrow in it"] };

export function SwitchInsp({ ptr }) {
  const { value: t, room, scene, si } = useThing(ptr);
  const set = setter(ptr);
  const mode = t.mode || "once", type = SWITCHES[t.type] ? t.type : "floor", floor = type === "floor";
  const f = flagWords(t.flag, "s");
  const step = t.big ? "A Goron's pound on it" : SWITCHES[type][1];
  const say = `${t.big ? "A big floor switch" : SWITCHES[type][0]}. ${mode === "once" ? `${step} sets ${f} for good.` :
    mode === "toggle" ? `${step} turns ${f} on, and again off.` : `${f.charAt(0).toUpperCase() + f.slice(1)} is set only while something holds it down.`}`;
  return html`<${Insp} ptr=${ptr} kind="switch" say=${say}>
    <${DungeonNote} scene=${scene} si=${si} what="A switch" />
    <${Line} label="Kind" ptr=${join(ptr, "type")}><${Seg} label="what kind of switch" value=${type} options=${[
      ["floor", "Floor", "Stepped on"], ["crystal", "Crystal", "Struck by anything"], ["eye", "Eye", "Shot by an arrow"]]}
      onChange=${(v) => store.batch("change the switch's kind", () => {
        set("type", v === "floor" ? undefined : v);
        if (v !== "floor") {
          set("big", undefined);
          if (mode === "hold") set("mode", undefined);
        }
      })} /><//>
    <${Line} label="Sets" ptr=${join(ptr, "flag")} help="The switch flag it sets: what it does is what reads that flag">
      <${FlagPick} si=${si} allow=${["s"]} plain="s" value=${t.flag} self=${join(ptr, "flag")} label="its switch flag"
        onChange=${(v) => set("flag", v, "change the switch's flag")} /><//>
    <${Line} label="Pressed" ptr=${join(ptr, "mode")}>
      <${Seg} label="how it's pressed" value=${mode} onChange=${(v) => set("mode", v === "once" ? undefined : v,
        "change how the switch works")} options=${[["once", floor ? "Stays down" : "Once", "Pressed once, it stays so"],
          ["toggle", "Toggles", "Each press turns its flag on or off"],
          ...(floor ? [["hold", "Held down", "Set only while something stands on it"]] : [])]} />
      ${t.big && mode === "toggle" ? html`<div class="pp-note warn">The game's big switch doesn't toggle: it stays down
        or is held down.</div>` : null}
    <//>
    ${floor ? html`<${Line} label="Size" ptr=${join(ptr, "big")}><${Seg} label="size" value=${!!t.big}
      onChange=${(v) => set("big", v ? true : undefined, "change the switch's size")}
      options=${[[false, "Normal", "Link presses it"], [true, "Big", "A Goron's pound presses it"]]} /><//>` : null}
    <${Where} ptr=${ptr} value=${t} room=${room} yaw=${!floor} />
    <${HalfDays} ptr=${ptr} value=${t} />
  <//>`;
}

// --------------------------------------------------------------------------------------------------------- an enemy

export function EnemyInsp({ ptr }) {
  const { value: t, room, ri, k } = useThing(ptr);
  const set = setter(ptr);
  const e = ENEMIES[t.enemy], own = ofOcarina(t.enemy) ? "oot" : "mm";
  const [game, setGame] = useState(own);  // (whose are shown to choose from)
  useEffect(() => setGame(own), [ptr, own]);
  const change = (enemy, variant, label) => {
    const next = enemyAs(room, t, enemy, variant);
    if (typeof next === "string") toast(next, { kind: "bad" });
    else store.set(ptr, next, label);
  };
  const variants = e ? e.variants : [];
  const variant = variants.find(([v]) => v === t.variant) || variants[0];
  const put = arr(room.put);
  const same = put.map((x, i) => [x, i]).filter(([x]) => x && x.kind === "enemy" && x.enemy === t.enemy &&
    (x.variant || (variants[0] && variants[0][0])) === (t.variant || (variants[0] && variants[0][0])));
  const all = put.filter((x) => x && x.kind === "enemy").length;
  const say = `${e ? enemyWords(t) : "An enemy"}: ${e ? e.about.charAt(0).toLowerCase() + e.about.slice(1) : ""}` +
    `${variant && variant[2] ? ` This one: ${variant[2]}.` : ""}`;
  const another = () => {
    const copy = { ...t };
    delete copy.name;
    delete copy.path;
    if (Array.isArray(t.pos)) copy.pos = [t.pos[0] + 60, t.pos[1], t.pos[2]];
    else if (Array.isArray(t.cell)) copy.cell = [t.cell[0] + 1, t.cell[1]];
    store.insert(`/scenes/${ptr.split("/")[2]}/rooms/${ri}/put/${k + 1}`, copy, "add another " + enemyWords(t));
  };
  const remove = () => {
    select(null);
    store.remove(ptr, "remove " + enemyWords(t));
  };
  return html`<${Insp} ptr=${ptr} kind="enemy" say=${say}>
    <${Line} label="Which" ptr=${join(ptr, "enemy")}>
      <${Seg} label="whose enemies" value=${game} options=${ENEMY_GAMES} onChange=${setGame} />
      <div class="pp-cards">${Object.entries(ENEMIES).filter(([key]) => ofOcarina(key) === (game === "oot")).map(([key,
        en]) => html`<button type="button" key=${key}
        class=${"pp-card" + (key === t.enemy ? " on" : "")} data-enemy=${key} aria-pressed=${key === t.enemy}
        onClick=${() => key !== t.enemy && change(key, undefined, "make it a " + en.name)}><strong>${en.name}</strong
        ><span>${en.about}</span></button>`)}</div>
    <//>
    ${variants.length > 1 ? html`<${Line} label="Kind" ptr=${join(ptr, "variant")} help=${variant ? variant[2] : ""}>
      <${Seg} label="its kind" value=${variant ? variant[0] : undefined} options=${variants.map(([v, w, about]) =>
        [v, w, about])} onChange=${(v) => change(t.enemy, v, "change its kind")} /><//>`
      : null}
    <${Line} label="How many" help=${`${same.length === 1 ? "This is the only one" : `${same.length} of these`} in
      ${roomName(room, ri)} (${all} enem${all === 1 ? "y" : "ies"} in all)`}>
      <div class="pp-inline pp-count"><strong data-count=${same.length}>${same.length}</strong>
        <${Button} small icon="plus" onClick=${another} title="Another one beside it">Add another<//>
        ${same.length > 1 ? html`<${Button} small icon="x" onClick=${remove} title="Take this one out">Remove this one<//>`
          : null}</div>
    <//>
    <${Line} label="Stays beaten"
      help="Once every enemy in the room is beaten, the room is cleared: none come back for the cycle. One beaten while others still stand is back the next time Link comes in.">
      <span class="pp-plain">When the room's cleared</span>
    <//>
    <${Where} ptr=${ptr} value=${t} room=${room} />
    <${HalfDays} ptr=${ptr} value=${t} />
  <//>`;
}

// ----------------------------------------------------------------------------------------------------- a pickup

export function PickupInsp({ ptr }) {
  const { value: t, room, si } = useThing(ptr);
  const set = setter(ptr);
  const item = t.item || "rupee_green";
  const say = `${wordsOf(PICKUPS, item)} lying on the floor for Link to take${t.flag === undefined ?
    ", there again each visit" : ", gone for the cycle once taken"}.${item === "small_key" ?
    " A small key opens one door of this scene locked by a key." : ""}`;
  return html`<${Insp} ptr=${ptr} kind="pickup" say=${say}>
    <${Line} label="What" ptr=${join(ptr, "item")}><select class="in" aria-label="what it is" value=${item}
      onChange=${(e) => set("item", e.currentTarget.value === "rupee_green" ? undefined : e.currentTarget.value,
        "change the pickup")}>${PICKUPS.map(([k, w]) => html`<option value=${k}>${w}</option>`)}</select><//>
    <${Remembers} ptr=${ptr} t=${t} si=${si} what="it" />
    <${Where} ptr=${ptr} value=${t} room=${room} yaw=${false} />
    <${HalfDays} ptr=${ptr} value=${t} />
  <//>`;
}

// -------------------------------------------------------------------------------------------- a thing of the maker's

const MOTION = [["still", "Still"], ["spin", "Spins"], ["bob", "Bobs"], ["circle", "Circles"],
                ["float", "Floats"], ["slide", "Slides"], ["lift", "Lifts"], ["rock", "Rocks"], ["face", "Faces Link"],
                ["path", "Along a path"]];
const MOVES = { still: "stands still", spin: "spins", bob: "bobs up and down", circle: "circles", float: "floats", slide:
  "slides back and forth", lift: "rises and sinks", rock: "rocks", face: "turns to face Link", path:
  "goes along its path" };
// What it does as its "moves_on" flag is set
const AS_SET = [["up", "Goes up"], ["down", "Goes down"], ["aside", "Aside", "To its left"], ["ahead", "Ahead"],
                ["away", "Goes away"], ["starts", "Starts", "Its motion: still until then"]];
const REACH = { bob: "height", float: "height", circle: "radius", slide: "how far", lift: "how high", rock: "degrees" };
const SOLID = [["none", "Nothing"], ["round", "A post", "Link's kept off it"], ["box", "Its box", "Link stands on it"]];
const HIT = [["none", "Nothing"], ["break", "It breaks"], ["flag", "Sets its flag"]];
const TOUCH = [["none", "Nothing"], ["heal", "Heals"], ["hurt", "Hurts"], ["rupees", "Gives Rupees"],
               ["flag", "Sets a flag"]];

export function ThingInsp({ ptr }) {
  const { value: t, room, si } = useThing(ptr);
  const set = setter(ptr);
  const motion = t.motion || "still";
  const touch = t.touch || "none";
  const amount = typeof t.amount === "number" ? t.amount : 0;
  const hearts = (n) => `${+(n / 16).toFixed(2)} heart${n === 16 ? "" : "s"}`;
  const does = { none: "touching it does nothing", heal: `touching it heals ${hearts(amount)}`,
                 hurt: `touching it hurts Link ${hearts(amount)}`, rupees: `touching it gives ${amount} Rupees`,
                 flag: `touching it sets ${flagWords(t.flag)}` }[touch];
  const m = modelOf(t.model);
  const say = `${t.model ? modelName(t.model) + ", one of the game's models. It" : "A thing of the maker's that"} ${
    MOVES[motion]}: ${does}${t.once ? ", and it's gone for good once touched" : ""}.` +
    `${t.need !== undefined ? ` It's there only while ${flagWords(t.need)} is set.` : ""}` +
    `${t.moves_on !== undefined ? ` As ${flagWords(t.moves_on)} is set, it ${{ up: "goes up", down: "goes down", aside:
      "goes aside", ahead: "goes ahead", away: "goes away", starts: "starts to move" }[t.moves || "up"]}.` : ""}`;
  const C = PICKERS.color;
  const changeMotion = (v) => {
    const path = v === "path" ? t.path || pathFor(room, { ...t, motion: v }) : undefined;
    if (v === "path" && !path) return toast("It has nowhere to go from there", { kind: "bad" });
    return store.batch("change how it moves", () => {
      set("motion", v === "still" ? undefined : v);
      set("path", path);
      if (v !== "path") set("round", undefined);
    });
  };
  const setPart = (key, k, v, usual, label) => {
    const next = usual.map((u, i) => (i === k ? v ?? u : (t[key] || usual)[i]));
    set(key, next.every((x, i) => x === usual[i]) ? undefined : next, label);
  };
  return html`<${Insp} ptr=${ptr} kind="thing" say=${say}>
    ${t.model ? html`<${Line} label="It is" ptr=${join(ptr, "model")}><${ModelPick} ptr=${ptr} t=${t} /><//>
      ${m ? html`<${Line} label="Looks" ptr=${join(ptr, "model_look")}><${Looks} ptr=${ptr} t=${t} m=${m} full /><//>` :
        null}` : html`<${Line} label="It is"><${Button} small onClick=${() => chooseModel({}).then((id) => id &&
      setModel(ptr, id))}>Any of the game's models<//><div class="pp-help">A crystal until one's chosen</div><//>
    <${Line} label="Colour" ptr=${join(ptr, "color")}><${C} value=${t.color || [255, 255, 255]}
      onChange=${(v) => set("color", v, "change its colour")} /><//>`}
    <${Line} label="Size" ptr=${join(ptr, "scale")} help="1 is the usual size (0.02 to 10)">
      <${NumberInput} small value=${t.scale} s=${{ type: "number", minimum: 0.02, maximum: 10 }} label="size"
        placeholder="1" onChange=${(v) => set("scale", v, "change its size")} /><//>
    ${t.model ? html`<${Line} label="Stretched" ptr=${join(ptr, "stretch")} help="Wide, tall and deep, times its size">
      <div class="pp-inline">${["wide", "tall", "deep"].map((w, k) => html`<${NumberInput} small key=${w} label=${w}
        value=${(t.stretch || [])[k]} s=${{ type: "number", minimum: 0.1, maximum: 10 }} placeholder="1"
        onChange=${(v) => setPart("stretch", k, v, [1, 1, 1], "stretch it")} />`)}</div><//>
    <${Line} label="Leaning" ptr=${join(ptr, "lean")} help="Forward and sideways, in degrees">
      <div class="pp-inline">${["forward", "sideways"].map((w, k) => html`<${NumberInput} small key=${w} label=${w}
        value=${(t.lean || [])[k]} s=${{ type: "number", minimum: -180, maximum: 180 }} placeholder="0"
        onChange=${(v) => setPart("lean", k, v, [0, 0], "lean it")} />`)}</div><//>` : null}
    <${Line} label="Raised" ptr=${join(ptr, "raise")} help="How far over the floor">
      <${NumberInput} small value=${t.raise} s=${{ type: "number" }} label="raised" placeholder="0"
        onChange=${(v) => set("raise", v || undefined, "raise it")} /><//>
    <${Line} label="Moves" ptr=${join(ptr, "motion")}>
      <${Seg} label="how it moves" value=${motion} options=${MOTION} onChange=${changeMotion} />
      ${motion === "path" ? html`<label class="check"><input type="checkbox" checked=${!!t.round} onChange=${(e) =>
        set("round", e.currentTarget.checked ? true : undefined, "change how it goes")} /><span>Round and round, not
        there and back</span></label><div class="pp-help">${arr(t.path).length === 1 ? "One stop" :
        `${arr(t.path).length} stops`}: drag them on the plan. Its speed is in tenths of a unit a frame (40).</div>` :
        null}
      ${motion !== "still" ? html`<div class="pp-inline"><span class="pp-sub">speed</span><${NumberInput} small
        value=${t.speed} s=${{ type: "integer" }} label="speed" placeholder="usual"
        onChange=${(v) => set("speed", v, "change its speed")} />
        ${REACH[motion] ? html`<span class="pp-sub">${REACH[motion]}</span><${NumberInput} small value=${t.radius}
          s=${{ type: "integer" }} label="radius" placeholder="usual"
          onChange=${(v) => set("radius", v, "change how far it goes")} />` : null}
        <span class="pp-sub">starts at</span><${NumberInput} small value=${t.start} s=${{ type: "number", minimum: 0,
          maximum: 1 }} label="where in its motion it starts" placeholder="0"
          onChange=${(v) => set("start", v || undefined, "change where it starts")} /></div>` : null}
    <//>
    <${Line} label="Touched" ptr=${join(ptr, "touch")}>
      <${Seg} label="what touching it does" value=${touch} options=${TOUCH}
        onChange=${(v) => store.batch("change what touching it does", () => {
          set("touch", v === "none" ? undefined : v);
          if (v === "flag" && t.flag === undefined) set("flag", undefined);
        })} />
      ${["heal", "hurt", "rupees"].includes(touch) ? html`<div class="pp-inline"><${NumberInput} small value=${t.amount}
        s=${{ type: "integer" }} label="how much" placeholder="0" onChange=${(v) => set("amount", v, "change how much")} />
        <span class="pp-sub">${touch === "rupees" ? "Rupees" : `health (16 a heart): ${hearts(amount)}`}</span></div>`
        : null}
    <//>
    ${t.model ? html`<${Line} label="Solid" ptr=${join(ptr, "solid")}><${Seg} label="what of it is solid" value=${t.solid || "none"}
      options=${SOLID} onChange=${(v) => set("solid", v === "none" ? undefined : v, "change whether it's solid")} /><//>
    <${Line} label="Struck" ptr=${join(ptr, "hit")}><${Seg} label="what striking it does" value=${t.hit || "none"}
        options=${HIT} onChange=${(v) => set("hit", v === "none" ? undefined : v, "change what striking it does")} />
      ${(t.hit || "none") !== "none" ? html`<div class="pp-inline"><span class="pp-sub">hits</span><${NumberInput} small
        value=${t.hits} s=${{ type: "integer", minimum: 1, maximum: 100 }} label="how many hits" placeholder="1"
        onChange=${(v) => set("hits", v, "change how many hits")} />${t.hit === "break" ? html`<span class="pp-sub">it
        leaves</span><select class="in" aria-label="what it leaves" value=${t.drop || "nothing"} onChange=${(e) =>
        set("drop", e.currentTarget.value === "nothing" ? undefined : e.currentTarget.value, "change what it leaves")}>
        ${LEAVES.map(([k, w]) => html`<option key=${k} value=${k}>${w}</option>`)}</select>` : null}</div>` : null}<//>` : null}
    <${Line} label="Shadow" ptr=${join(ptr, "shadow")}><label class="check"><input type="checkbox"
      checked=${t.shadow !== false} onChange=${(e) => set("shadow", e.currentTarget.checked ? undefined : false,
      "change its shadow")} /><span>A shadow on the floor</span></label><//>
    ${touch === "flag" || t.hit === "flag" || t.once ? html`<${Line} label="Its flag" ptr=${join(ptr, "flag")}
      help=${t.hit === "flag" ? "Set when it's struck" : touch === "flag" ? "Set when Link touches it" :
        "Set as it's taken: while it's set, it's gone"}>
      <${FlagPick} si=${si} allow=${["p", "s", "c", "o", "r"]} value=${t.flag} self=${join(ptr, "flag")}
        onChange=${(v) => set("flag", v, "change its flag")} /><//>` : null}
    <${Line} label="Once" ptr=${join(ptr, "once")}><label class="check"><input type="checkbox" checked=${!!t.once}
      onChange=${(e) => set("once", e.currentTarget.checked ? true : undefined, "change whether it's taken")} />
      <span>Gone for good once touched (its flag set)</span></label><//>
    <${Line} label="Shown" ptr=${join(ptr, "need")}>
      <${FlagPick} si=${si} allow=${["p", "s", "c", "o", "r"]} value=${t.need} self=${join(ptr, "need")}
        blank="Always" label="the flag it's shown by" onChange=${(v) => set("need", v, "change when it's shown")} /><//>
    ${t.model ? html`<${Line} label="Set off" ptr=${join(ptr, "moves_on")} help=${t.moves_on === undefined ? "" :
      "How far: its own size that way, unless it says"}>
      <${FlagPick} si=${si} allow=${["p", "s", "c", "o", "r"]} value=${t.moves_on} self=${join(ptr, "moves_on")}
        blank="Never" label="the flag it moves on" onChange=${(v) => store.batch("change what sets it off", () => {
          set("moves_on", v);
          for (const k of v === undefined ? ["moves", "moves_by"] : []) set(k, undefined);
        })} />
      ${t.moves_on === undefined ? null : html`<${Seg} label="what it does as it's set" value=${t.moves || "up"}
          options=${AS_SET.filter(([v]) => (v === "starts" ? motion !== "still" : motion !== "path" || v === "away"))}
          onChange=${(v) => set("moves", v, "change what it does as it's set off")} />
        <div class="pp-inline"><span class="pp-sub">how far</span><${NumberInput} small value=${t.moves_by}
          s=${{ type: "number", minimum: -4000, maximum: 4000 }} label="how far it goes" placeholder="its size"
          onChange=${(v) => set("moves_by", v, "change how far it goes")} /></div>`}<//>` : null}
    <${Where} ptr=${ptr} value=${t} room=${room} />
    <${HalfDays} ptr=${ptr} value=${t} />
  <//>`;
}

// -------------------------------------------------------------------------------------------- an actor of the game's

export function ActorInsp({ ptr }) {
  const { value: t, room } = useThing(ptr);
  const set = setter(ptr);
  const A = PICKERS.actor, O = PICKERS.object;
  const params = typeof t.params === "number" ? t.params : 0;
  const say = `One of the game's actors as it is, ${t.actor || "(none chosen)"}: for what the maker's own kinds ` +
    "don't have. Its params are the game's own number, read by its code.";
  return html`<${Insp} ptr=${ptr} kind="actor" say=${say}>
    <${Line} label="Actor" ptr=${join(ptr, "actor")}><${A} value=${t.actor}
      onChange=${(v) => set("actor", v, "change the actor")} /><//>
    <${Line} label="Params" ptr=${join(ptr, "params")} help=${`0x${(params & 0xffff).toString(16).toUpperCase()
      .padStart(4, "0")}, as the game's headers write it`}>
      <${NumberInput} value=${t.params} s=${{ type: "integer" }} label="params" placeholder="0"
        onChange=${(v) => set("params", v, "change its params")} /><//>
    <${Line} label="Object" ptr=${join(ptr, "object")} help="Its object (none: its own, as the game has it)">
      <${O} value=${t.object} onChange=${(v) => set("object", v || undefined, "change its object")} /><//>
    <${Where} ptr=${ptr} value=${t} room=${room} />
    <${HalfDays} ptr=${ptr} value=${t} />
  <//>`;
}

// ----------------------------------------------------------------------------------------------------------- a sign

export function SignInsp({ ptr }) {
  const { value: t, room } = useThing(ptr);
  const set = setter(ptr);
  const own = Array.isArray(t.talk), shared = typeof t.talk === "string";
  const words = useProject((p) => (typeof t.text === "string" && p && p.text ? textOf(p.text[t.text]) : ""));
  const quote = words.replace(/\{name\}/g, "Link").replace(/\{[^{}]*\}/g, "").replace(/\s*\n\s*/g, " / ").trim();
  const say = "A signpost: Link reads it with A." + (own ? " It says a talk of its own." : shared ?
    ` It says the talk ${t.talk}.` : quote ? ` It reads: "${quote}"` : "");
  return html`<${Insp} ptr=${ptr} kind="sign" say=${say}>
    ${own || shared ? html`<${Line} label="Talk"><${Button} small icon="right"
        onClick=${() => navigate(shared ? join("/talks", t.talk) : join(ptr, "talk"))}>Show its talk<//><//>` :
      html`<div class="pp-full" data-ptr=${join(ptr, "text")}><span class="pp-label">It says (best in a sign's box)</span>
        <${MessageField} name=${t.text} base=${t.name ? t.name + "_sign" : "sign"} words="A sign's words."
          label="its message" open onPick=${(n) => set("text", n, "change the sign's message")} /></div>`}
    <${Where} ptr=${ptr} value=${t} room=${room} />
    <${HalfDays} ptr=${ptr} value=${t} />
  <//>`;
}
