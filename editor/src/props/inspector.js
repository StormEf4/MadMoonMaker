// Advanced mode's inspector of one of the game's own things (people/index.js): what it is in a sentence, and every field
// its row of the format's table has (table.js), in plain words.
import { html } from "../lib/html.js";
import { join } from "../lib/pointer.js";
import { store } from "../store.js";
import { NumberInput } from "../forms/index.js";
import { HalfDays, Insp, Line, Seg, Where, setter, useThing } from "../people/common.js";
import { FlagPick, flagWords } from "../people/flags.js";
import { Remembers } from "../people/things.js";
import { DROPS } from "../people/words.js";
import { pathFor } from "../rooms/paths.js";
import { hasPath } from "../rooms/spots.js";
import { toast } from "../ui/index.js";
import { freshFlags } from "./parts.js";
import { choiceOf, fitsHere, needOf, propRows, rowOf } from "./table.js";
import { GROUPS, choiceWords, doneIt, propAbout, propLabel, propNames, propPlace } from "./words.js";

const CHOICES = [["variant", "Kind"], ["size", "Size"], ["speed", "Speed"], ["colour", "Colour"]];
const PLACED = ["kind", "name", "pos", "cell", "yaw", "on", "raise", "half_days"];
const FLAGS = { sets: "Sets", appears_on: "Appears on", gone_on: "Goes out on", moves_on: "Moves on", stops_on: "Stops on" };
const HEADS = { things: "Things", scenery: "Scenery", nature: "Nature", traps: "Traps", platforms: "Platforms", puzzles: "Puzzles" };

// It made another of them where it stands: what they both have is kept, and what that one needs to work given it (null: it
// has nowhere to go from there)
function madeInto(room, si, t, name) {
  const row = propRows()[name], keeps = (k) => PLACED.includes(k) || (CHOICES.some(([c]) => c === k) ? (row[k] || []).includes(t[k]) :
    k in FLAGS ? k in (row.flags || {}) : !!row[k]);
  const v = { ...Object.fromEntries(Object.entries(t).filter(([k]) => keeps(k))), prop: name };
  if (row.path === "needed" && !v.path) v.path = pathFor(room, v);
  return v.path === null ? null : { ...v, ...freshFlags(store.project, si, v, Object.keys(FLAGS).filter((k) => v[k] === undefined)) };
}

export function PropInsp({ ptr }) {
  const { value: t, room, scene, si } = useThing(ptr);
  const set = setter(ptr), row = rowOf(t), rows = propRows();
  const change = (name) => {
    const v = madeInto(room, si, t, name);
    if (v) store.set(ptr, v, "change which of the game's things it is");
    else toast("It has nowhere to go from there", { kind: "bad" });
  };
  const shown = propNames().filter((n) => rows[n] && (n === t.prop || fitsHere(n, scene, choiceOf({ prop: n }, "variant"))));
  const which = html`<${Line} label="It is" ptr=${join(ptr, "prop")}><select class="in" aria-label="which of the game's things"
    value=${t.prop || ""} onChange=${(e) => change(e.currentTarget.value)}>${row ? null : html`<option value=${t.prop || ""}>
    ${t.prop ? `${t.prop} (not one the format has)` : "(choose one)"}</option>`}${Object.keys(GROUPS).map((c) => html`<optgroup
    key=${c} label=${HEADS[c]}>${shown.filter((n) => propPlace(n).category === c).map((n) => html`<option key=${n} value=${n}>
    ${propLabel(n)}</option>`)}</optgroup>`)}</select><//>`;
  if (!row) return html`<${Insp} ptr=${ptr} kind="prop" say="One of the game's own things.">${which}<//>`;

  const flag = (key) => {
    const need = needOf(t, key);
    if (need === null && t[key] === undefined) return null;
    return html`<${Line} key=${key} label=${FLAGS[key]} ptr=${join(ptr, key)} help=${key === "sets" ? `Set for good once ` +
        doneIt(t) : ""}><${FlagPick} si=${si} allow=${["s"]} value=${t[key]} self=${join(ptr, key)} blank=${need ? undefined :
      "None"} label=${`the switch flag it ${FLAGS[key].toLowerCase()}`} onChange=${(v) => set(key, v, "change its flag")} /><//>`;
  };
  const say = `${propAbout(t.prop)}.${t.sets !== undefined ? ` Once ${doneIt(t)}, ${flagWords(t.sets, "s")} is set.` : ""}`;
  const going = hasPath(t), stops = going ? t.path.length : 0;
  return html`<${Insp} ptr=${ptr} kind="prop" say=${say}>
    ${which}
    ${CHOICES.filter(([k]) => row[k]).map(([k, label]) => html`<${Line} key=${k} label=${label} ptr=${join(ptr, k)}><${Seg}
      label=${label.toLowerCase()} value=${choiceOf(t, k)} options=${row[k].map((id) => [id, choiceWords(t.prop, k, id).label,
      choiceWords(t.prop, k, id).tip])} onChange=${(id) => set(k, id === row[k][0] ? undefined : id, "change its " + k)} /><//>`)}
    ${row.path ? html`<${Line} label="Path" ptr=${join(ptr, "path")} help=${going ? (row.straight ?
        "One stop, straight along the room or across it: drag it on the plan" : "Drag its stops on the plan") : ""}>
      ${row.path === "free" ? html`<${Seg} label="whether it goes along a path" value=${going} options=${[[false, "Stays"],
        [true, "Goes along one"]]} onChange=${(on) => {
          const path = on ? pathFor(room, t) : undefined;
          if (path === null) toast("It has nowhere to go from there", { kind: "bad" });
          else set("path", path, on ? "have it go along a path" : "have it stay");
        }} />` : null}
      ${going ? html`<span class="pp-sub">${stops} stop${stops === 1 ? "" : "s"}</span>` : null}
      ${going && row.round ? html`<label class="check"><input type="checkbox" checked=${!!t.round} onChange=${(e) =>
        set("round", e.currentTarget.checked ? true : undefined, "change how it goes")} /><span>Round and round, not there and
        back</span></label>` : null}
      ${going && row.breaks ? html`<label class="check"><input type="checkbox" checked=${!!t.breaks} onChange=${(e) =>
        set("breaks", e.currentTarget.checked ? true : undefined, "change how it ends")} /><span>It breaks at its last stop,
        and comes again</span></label>` : null}
      ${row.wait ? html`<div class="pp-inline"><span class="pp-sub">rests</span><${NumberInput} small value=${t.wait}
        s=${{ type: "number", minimum: 0, maximum: 3.5 }} label="how long it rests at each end" placeholder="1"
        onChange=${(v) => set("wait", v, "change how long it rests")} /><span class="pp-sub">seconds at each end</span></div>` :
        null}<//>` : null}
    ${row.cells ? html`<${Line} label="Pushed" ptr=${join(ptr, "cells")} help="How many times 60 it's pushed, the way it's turned">
      <${NumberInput} small value=${t.cells} s=${{ type: "integer", minimum: 0, maximum: 15 }} label="how far it's pushed"
        placeholder="1" onChange=${(v) => set("cells", v, "change how far it's pushed")} /><//>` : null}
    ${row.chain ? html`<${Line} label="Chain" ptr=${join(ptr, "chain")} help="How many links it's on"><${NumberInput} small
      value=${t.chain} s=${{ type: "integer", minimum: row.chain[0], maximum: row.chain[1] }} label="how long its chain is"
      placeholder=${String(row.chain[2])} onChange=${(v) => set("chain", v, "change its chain")} /><//>` : null}
    ${row.drop ? html`<${Line} label="Drops" ptr=${join(ptr, "drop")}><select class="in" aria-label="what it drops"
        value=${t.drop || "nothing"} onChange=${(e) => set("drop", e.currentTarget.value === "nothing" ? undefined :
        e.currentTarget.value, "change what it drops")}>${DROPS.map(([k, w]) => html`<option key=${k} value=${k}>${w}</option>`)}
        </select><//>
      <${Remembers} ptr=${ptr} t=${t} si=${si} what="its drop" />` : null}
    ${Object.keys(FLAGS).map(flag)}
    <${Where} ptr=${ptr} value=${t} room=${room} />
    <${HalfDays} ptr=${ptr} value=${t} />
  <//>`;
}
