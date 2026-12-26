// The settings of what moves, in a part's bubble (bubble.js): a gate's (which one, how wide, how it opens and what opens
// it), a moving platform's (which one, how big, how it goes along its path and what starts it), and the rows any other
// thing drawn as one of the games' models takes from them: its way along a path, and what it does as what it's connected
// to happens. The bubble gives each its own Row, Choice and Links, and `set` (its fields changed, one step of the undo).
import { html } from "../lib/html.js";
import { store } from "../store.js";
import { sfx } from "../ui/sfx.js";
import { toast } from "../ui/index.js";
import { modelArt, modelOf } from "../models/catalog.js";
import { chooseModel } from "../models/picker.js";
import { Looks } from "../models/settings.js";
import { GATES, PLATFORMS, dressedAs, fitted, opening, sized, wayOf, wideOf, widthIn } from "../rooms/movers.js";
import { longer, pathFor } from "../rooms/paths.js";
import { isHung } from "../rooms/spots.js";
import { cut, setMoves } from "./connect.js";
import { causesFor } from "./model.js";

const roomOf = ({ si, ri }) => store.get(`/scenes/${si}/rooms/${ri}`);
const put = (ptr, value, label) => {
  store.set(ptr, value, label);
  sfx("pick");
};

// Words to choose one of
export const Words = ({ label, options, value, onPick }) => html`<div class="wb-words" role="radiogroup" aria-label=${label}>
  ${options.map(([id, w, tip]) => html`<button type="button" key=${id} role="radio" aria-checked=${id === value}
    class=${"wb-word" + (id === value ? " on" : "")} data-pick=${id} title=${tip} onClick=${() => id !== value &&
    onPick(id)}>${w}</button>`)}</div>`;

// Which of a few models it is, as pictures (the one it has first, where it's none of them), or any other
function Dressed({ ptr, t, list, Choice, title }) {
  const m = modelOf(t.model), known = list.some(([id]) => id === t.model);
  const options = [...(known ? [] : [[t.model, m ? m.name : "This one"]]), ...list];
  const dress = (id) => put(ptr, dressedAs(store.get(ptr), id), "change what it looks like");
  const other = () => chooseModel({ title, value: t.model }).then((id) => id && dress(id));
  return html`<${Choice} label="which one" cols=${options.length < 5 ? 4 : options.length} size=${options.length < 5 ?
      44 : 28} value=${t.model} options=${options.map(([id, w]) => ({ id, art: modelArt(id), label: w }))} onPick=${dress} />
    <div class="wb-holds"><b>${(options.find(([id]) => id === t.model) || [])[1]}</b><button type="button"
      class="wb-more" data-md-change title="Any of the games' models" onClick=${other}>Any other</button></div>`;
}
const LooksFold = ({ ptr, t }) => (modelOf(t.model) ? html`<details class="md-fold" data-fold="looks"><summary>How it
  looks</summary><${Looks} ptr=${ptr} t=${t} m=${modelOf(t.model)} /></details>` : null);

const OPENS = [
  { id: "up", art: "gate:up", label: "Rises", tip: "It goes up out of the way" },
  { id: "down", art: "gate:down", label: "Sinks", tip: "It goes down into the floor" },
  { id: "aside", art: "gate:aside", label: "Slides", tip: "It slides aside, into the wall" },
  { id: "away", art: "gate:away", label: "Goes", tip: "It's gone at once" }];

export function GateBody({ m, si, ri, ptr, t, end, Row, Choice, Links }) {
  const room = roomOf({ si, ri }), way = wayOf(room, t), wide = wideOf(room, t), fits = way === wide;
  const squares = [1, 2, 3, 4].map((n) => [n, n === 1 ? "1 square" : String(n)]);
  const linked = m.links.some((l) => l.to.id === end.id);
  return html`
    <${Row} label="Which gate"><${Dressed} ptr=${ptr} t=${t} list=${GATES} Choice=${Choice}
      title="What should shut the way?" /><//>
    <${Row} label="How wide"><${Words} label="how wide it is" value=${fits ? "fit" : wide} options=${[
      ...(way ? [["fit", "Wall to wall", "As wide as the way it's in"]] : []), ...squares]} onPick=${(v) => put(ptr,
      fitted(room, store.get(ptr), v === "fit" ? null : v), "change how wide the gate is")} /><//>
    <${Row} label="How it opens"><${Choice} label="how it opens" value=${t.moves || "up"} options=${OPENS}
      onPick=${(v) => put(ptr, opening(store.get(ptr), v), "change how the gate opens")} /><//>
    <${Row} label="It opens when"><${Links} m=${m} si=${si} ri=${ri} end=${end} to offer />
      ${linked || causesFor(m, end, ri).length ? null : html`<p class="wb-quiet">Nothing opens it yet: put a switch, a
        torch or a creature in this room, then Connect it to the gate.</p>`}<//>
    <${LooksFold} ptr=${ptr} t=${t} />`;
}

// How it goes along its path: back and forth or round, how fast, and one more stop. (One that walks has its own speed; one
// that flies along it has too, and goes round and round it)
const SPEEDS = [[20, "Slow"], [40, "Normal"], [80, "Fast"]];
export function PathRow({ si, ri, ptr, t, set, Row, Choice, walks = false, flies = false }) {
  const more = () => {
    const path = longer(roomOf({ si, ri }), store.get(ptr));
    if (path) set({ path }, "add a stop to its path");
    else toast("There's no room for another stop past its last one", { kind: "bad" });
  };
  const speed = t.speed ?? 40;
  return html`<${Row} label=${walks ? "Its beat" : "Its path"}>
    ${flies ? null : html`<${Choice} label="how it goes along it" value=${t.round ? "round" : "back"} options=${[
      { id: "back", art: "path:back", label: "There and back" },
      { id: "round", art: "path:round", label: "Round", tip: "From its last stop on to where it began, round and round" }]}
      onPick=${(v) => set({ round: v === "round" ? true : undefined }, "change how it goes")} />`}
    ${walks || flies ? null : html`<${Words} label="how fast it goes" value=${speed} options=${SPEEDS} onPick=${(v) => set({
      speed: v === 40 ? undefined : v }, "change how fast it goes")} />`}
    <div class="wb-holds"><span class="wb-quiet">Drag its numbered stops where it should go.</span>
      <button type="button" class="wb-more" data-stop-more title="One more stop after its last" onClick=${more}>Add a
        stop</button></div><//>`;
}

const SIZES = [[1, "1 square"], [1.5, "1½"], [2, "2"], [3, "3"]];
export function PlatformBody({ m, si, ri, ptr, t, end, set, Row, Choice, Links, more }) {
  const wide = widthIn(roomOf({ si, ri }), t), waits = t.moves_on !== undefined;
  return html`
    <${Row} label="Which one"><${Dressed} ptr=${ptr} t=${t} list=${PLATFORMS} Choice=${Choice}
      title="What should carry Link?" /><//>
    <${Row} label="How wide"><${Words} label="how wide it is" value=${(SIZES.find(([n]) => Math.abs(n - wide) < 0.05) ||
      [])[0]} options=${SIZES} onPick=${(v) => put(ptr, sized(store.get(ptr), v / wide), "change the platform's size")}
      /><//>
    <${PathRow} si=${si} ri=${ri} ptr=${ptr} t=${t} set=${set} Row=${Row} Choice=${Choice} />
    <${Row} label="It moves"><${WhenPick} m=${m} si=${si} ri=${ri} ptr=${ptr} t=${t} end=${end} Choice=${Choice}
      Links=${Links} options=${[{ id: "start", art: "start", label: "From the start" },
        { id: "starts", art: "wire:effect", label: "Once it's set off...", tip: "It waits until a switch is pressed, a " +
          "torch is lit or the room is beaten" }]} value=${waits ? t.moves === "away" ? null : "starts" : "start"} /><//>
    <${LooksFold} ptr=${ptr} t=${t} />
    ${more}`;
}

// What it's set to do as what it's connected to happens (or nothing: "start"), and its connections under it
function WhenPick({ m, si, ri, ptr, t, end, Choice, Links, options, value, cols, size }) {
  const linked = m.links.some((l) => l.to.id === end.id);
  const pick = (v) => {
    if (v !== "start") {
      setMoves(si, ptr, v);
      return sfx("pick");
    }
    store.batch("have it so from the start", () => {
      for (const l of m.links.filter((x) => x.to.id === end.id)) cut(si, l);
      setMoves(si, ptr, null);
    });
    return sfx("pick");
  };
  return html`<${Choice} label="what happens" cols=${cols} size=${size} value=${value} options=${options} onPick=${pick} />
    ${cols && value ? html`<div class="wb-holds"><b>${(options.find((o) => o.id === value) || {}).label}</b></div>` : null}
    ${value === "start" ? null : html`<${Links} m=${m} si=${si} ri=${ri} end=${end} to offer />
      ${linked || causesFor(m, end, ri).length ? null : html`<p class="wb-quiet">Put a switch in this room, then Connect
        it to this.</p>`}`}`;
}

// A thing's: it's there from the start, or as what it's connected to happens it shows up or, drawn as one of the games'
// models, goes one of the ways a gate does or starts to move
const HAPPENS = [
  { id: "start", art: "start", label: "Nothing: it's there from the start" },
  { id: "shown", art: "wire:effect", label: "It shows up", tip: "It isn't there until then" },
  { id: "away", art: "gate:away", label: "It goes away" }, { id: "up", art: "gate:up", label: "It rises" },
  { id: "down", art: "gate:down", label: "It sinks" }, { id: "aside", art: "gate:aside", label: "It slides aside" },
  { id: "starts", art: "motion:path", label: "It starts to move", tip: "It's still until then" }];
export function HappensRow({ t, Row, ...rest }) {
  const moving = (t.motion || "still") !== "still";
  const can = HAPPENS.filter(({ id }) => (id === "start" || id === "shown" ? true : !t.model ? false :
    id === "starts" ? moving : id === "away" || t.motion !== "path"));
  const value = t.moves_on !== undefined ? t.moves || "up" : t.need !== undefined ? "shown" : "start";
  return html`<${Row} label=${t.model ? "When it's set off" : "It's there"}><${WhenPick} t=${t} ...${rest}
    options=${can} value=${value} cols=${Math.min(7, Math.max(4, can.length))} size=${26} /><//>`;
}

// How a thing moves by itself: in one of the ways, each with how fast and how far it usually goes, or along a path
const still = { speed: undefined, radius: undefined };
const MOTIONS = [
  { id: "still", art: "motion:still", label: "Still", tip: "It stays where it is" },
  { id: "spin", art: "motion:spin", label: "Spins", tip: "It turns round and round", set: { speed: 600 } },
  { id: "bob", art: "motion:bob", label: "Bobs", tip: "It floats up and down", set: { speed: 800, radius: 10 } },
  { id: "circle", art: "motion:circle", label: "Circles", tip: "It flies round in a ring", set: { speed: 400,
    radius: 60 } },
  { id: "float", art: "motion:float", label: "Floats", tip: "It drifts up and down as it turns" },
  { id: "slide", art: "motion:slide", label: "Slides", tip: "It goes back and forth the way it faces" },
  { id: "lift", art: "motion:lift", label: "Lifts", tip: "It rises and comes down again: Link can ride it" },
  { id: "rock", art: "motion:rock", label: "Rocks", tip: "It rocks from side to side" },
  { id: "face", art: "motion:face", label: "Watches", tip: "It turns to face Link" },
  { id: "path", art: "motion:path", label: "Goes along a path", tip: "It goes from stop to stop along a path you draw" }];

export function MotionRow({ si, ri, ptr, t, set, Row, Choice }) {
  const now = t.motion || "still";
  const pick = (id) => {
    const next = { ...still, path: undefined, round: undefined, ...(MOTIONS.find((x) => x.id === id).set || {}),
                   motion: id === "still" ? undefined : id };
    if (id === "path") {
      next.path = pathFor(roomOf({ si, ri }), { ...t, motion: "path" });
      if (!next.path) return toast("It has nowhere to go from there: put it where there's more room", { kind: "bad" });
    }
    // (set off by a switch: what goes along a path starts to, what's still has nothing to start)
    if (t.moves_on !== undefined && id === "path" && t.moves !== "away") Object.assign(next, { moves: "starts", moves_by:
      undefined });
    if (t.moves === "starts" && id === "still") Object.assign(next, { moves: undefined, moves_on: undefined });
    return set(next, "change how it moves");
  };
  return html`<${Row} label="How it moves">
      <${Choice} label="how it moves" cols=${5} value=${now} options=${MOTIONS.filter((o) => o.id !== "path" || !isHung(t))}
        onPick=${pick} /><//>
    ${now === "path" ? html`<${PathRow} si=${si} ri=${ri} ptr=${ptr} t=${t} set=${set} Row=${Row} Choice=${Choice} />` :
      null}`;
}
