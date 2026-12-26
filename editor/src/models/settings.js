// How one of the game's models looks and behaves where it's put, in plain choices: a thing's bubble in simple mode
// (ModelBody: what it is, its size, how it moves, what touching it does, whether it's solid; then two folds, its looks
// and more of what it does), and the looks alone (Looks), which a person's view and advanced mode's inspector share.
import { html } from "../lib/html.js";
import { join } from "../lib/pointer.js";
import { store } from "../store.js";
import { NumberInput } from "../forms/index.js";
import { sfx } from "../ui/sfx.js";
import { Art } from "../ui/art.js";
import { PICKUPS } from "../people/words.js";
import { wallsBy } from "../rooms/spots.js";
import { chooseModel } from "./picker.js";
import { canMove, firstMove, fittingSize, modelArt, modelOf, movesOf, usualSolid } from "./catalog.js";

const hex = (c) => "#" + c.map((v) => Math.max(0, Math.min(255, v | 0)).toString(16).padStart(2, "0")).join("");
const rgb = (s) => [1, 3, 5].map((i) => parseInt(s.slice(i, i + 2), 16));
const tidy = (o) => {
  const out = {};
  for (const [k, v] of Object.entries(o)) if (v !== undefined) out[k] = v;
  return out;
};

// The look of the model at `ptr` changed: what's its own is left out, an empty look taken away
export function setLook(ptr, changes, label) {
  const v = store.get(ptr) || {};
  const look = tidy({ ...(v.model_look || {}), ...changes });
  const next = { ...v, model_look: look };
  if (!Object.keys(look).length) delete next.model_look;
  store.set(ptr, next, label);
}

// The model of a thing or a person changed: its looks are the old one's, so they go
export function setModel(ptr, id, label = "change what it is") {
  const v = { ...store.get(ptr), model: id };
  delete v.model_look;
  const m = modelOf(id);
  if (v.kind === "thing" && m) {
    const solid = usualSolid(m), scale = fittingSize(m);
    if (solid === "none") delete v.solid;
    else v.solid = solid;
    if (scale === 1) delete v.scale;
    else v.scale = scale;
    delete v.stretch;
  }
  if (v.kind === "person") {
    delete v.look;
    delete v.act;  // (a move of the maker's bends a look's own joints: a model plays its own animations)
  }
  store.set(ptr, v, label);
}

const SIZES = [[0.5, "Small"], [1, "Normal"], [1.5, "Big"], [2.5, "Huge"]];
export function SizePick({ ptr, t, m }) {
  const now = typeof t.scale === "number" ? t.scale : 1;
  const fit = m ? fittingSize(m) : 1;
  const set = (v) => {
    const next = { ...store.get(ptr), scale: v };
    if (v === 1) delete next.scale;
    store.set(ptr, next, "change its size");
    sfx("pick");
  };
  const list = fit === 1 ? SIZES : [[fit, "Fits the room"], [fit * 2, "Twice that"], [1, "Full size"]];
  const step = (k) => set(Math.max(0.02, Math.min(10, +(now * k).toPrecision(2))));
  return html`<div class="wb-words md-size" role="radiogroup" aria-label="its size">${list.map(([v, w]) => html`<button
      type="button" key=${w} role="radio" aria-checked=${Math.abs(now - v) < 0.001} data-size=${w}
      class=${"wb-word" + (Math.abs(now - v) < 0.001 ? " on" : "")} onClick=${() => set(v)}>${w}</button>`)}
    <button type="button" class="wb-word" title="A little smaller" aria-label="smaller" data-size="-"
      onClick=${() => step(1 / 1.2)}>-</button>
    <button type="button" class="wb-word" title="A little bigger" aria-label="bigger" data-size="+"
      onClick=${() => step(1.2)}>+</button></div>`;
}

const PLAYS = [["loop", "Over and over"], ["once", "Once"], ["hold", "Held still"]];
const SPEEDS = [[0.5, "Slow"], [1, "Normal"], [2, "Fast"]];
const PLACES = ["Eyes", "Mouth", "Face", "Face", "Face", "Face"];
const Field = ({ label, children }) => html`<label class="md-field"><span>${label}</span>${children}</label>`;

// Its animation, its face, its colours
// (full: advanced mode's, with how it plays, its speed and its frame as they are)
export function Looks({ ptr, t, m, talks = false, full = false }) {
  const look = t.model_look || {};
  const moves = movesOf(m);
  const put = (changes, label) => {
    setLook(ptr, changes, label);
    sfx("pick");
  };
  const usual = firstMove(m);
  const list = (key, k, n, v) => {
    const out = Array.from({ length: n }, (_, i) => (i === k ? v : (look[key] || [])[i] ?? null));
    return out.some((x) => x !== null) ? out : undefined;
  };
  const speed = look.play === "hold" ? "still" : look.speed ?? 1;
  return html`<div class="md-looks" data-looks>
    ${moves.length ? html`<${Field} label="Doing"><select class="in" data-look="anim" value=${look.anim || usual}
        onChange=${(e) => put({ anim: e.currentTarget.value === usual ? undefined : e.currentTarget.value, frame:
          undefined }, "change what it's doing")}>${moves.map(([v, w]) => html`<option key=${v} value=${v}>${w}</option>`)}
        </select><//>
      ${full ? html`<${Field} label="Plays"><select class="in" data-look="play" value=${look.play || "loop"}
          onChange=${(e) => put({ play: e.currentTarget.value === "loop" ? undefined : e.currentTarget.value },
          "change how it plays")}>${PLAYS.map(([v, w]) => html`<option key=${v} value=${v}>${w}</option>`)}</select><//>
        <${Field} label="Speed"><${NumberInput} small value=${look.speed} s=${{ type: "number", minimum: 0, maximum: 10 }}
          label="its animation's speed" placeholder="1" onChange=${(v) => put({ speed: v }, "change how fast it goes")} /><//>
        <${Field} label="From frame"><${NumberInput} small value=${look.frame} s=${{ type: "integer", minimum: 0 }}
          label="the frame it starts at" placeholder="0" onChange=${(v) => put({ frame: v || undefined },
          "change the frame it starts at")} /><//>` : html`
      <div class="wb-words" role="radiogroup" aria-label="how fast">${[["still", "Still"], ...SPEEDS].map(([v, w]) =>
        html`<button type="button" key=${w} role="radio" aria-checked=${speed === v} data-speed=${v}
        class=${"wb-word" + (speed === v ? " on" : "")} onClick=${() => put(v === "still" ? { play: "hold", speed:
          undefined } : { play: look.play === "hold" ? undefined : look.play, speed: v === 1 ? undefined : v },
          "change how fast it goes")}>${w}</button>`)}</div>`}` : null}
    ${talks && moves.length > 1 ? html`<${Field} label="Talking"><select class="in" data-look="talk"
      value=${look.talk || ""} onChange=${(e) => put({ talk: e.currentTarget.value || undefined },
      "change what they do as they talk")}><option value="">The same</option>${moves.map(([v, w]) => html`<option
      key=${v} value=${v}>${w}</option>`)}</select><//>` : null}
    ${(m.faces || []).map(([, faces], k) => (faces.length > 1 ? html`<${Field} key=${"f" + k}
      label=${m.faces.length === 1 ? "Face" : PLACES[k]}><select class="in" data-look=${"face" + k}
      value=${(look.faces || [])[k] || faces[0][0]} onChange=${(e) => put({ faces: list("faces", k, m.faces.length,
        e.currentTarget.value === faces[0][0] ? null : e.currentTarget.value) }, "change its face")}>${faces.map(([w]) =>
        html`<option key=${w} value=${w}>${w}</option>`)}</select><//>` : null))}
    <div class="md-colours">
      ${(m.paints || []).map(([, , own], k) => html`<label key=${"p" + k} class="md-colour" title="A part's colour"><input
        type="color" data-look=${"paint" + k} value=${hex((look.paints || [])[k] || own)} onChange=${(e) => put({ paints:
        list("paints", k, m.paints.length, rgb(e.currentTarget.value)) }, "change its colour")} /><span>${
        m.paints.length === 1 ? "Colour" : `Colour ${k + 1}`}</span></label>`)}
      <label class="md-colour" title="A colour washed over all of it"><input type="color" data-look="tint"
        value=${hex(look.tint || [255, 255, 255])} onChange=${(e) => put({ tint: rgb(e.currentTarget.value) },
        "wash it with a colour")} /><span>All over</span></label>
      ${look.tint || look.paints ? html`<button type="button" class="wb-word" data-look="own" onClick=${() => put({
        tint: undefined, wash: undefined, paints: undefined }, "its own colours")}>Its own colours</button>` : null}
    </div>
    ${look.tint ? html`<${Field} label="How much"><input type="range" min="0" max="1" step="0.05" data-look="wash"
      value=${look.wash ?? 0.5} onChange=${(e) => put({ wash: +e.currentTarget.value }, "wash it more or less")} /><//>` :
      null}
  </div>`;
}

export function ModelPick({ ptr, t, title = "What should it be?", only = null, onPick = null }) {
  const m = modelOf(t.model);
  const change = async () => {
    const id = await chooseModel({ title, value: t.model, only });
    if (id) (onPick || ((x) => setModel(ptr, x)))(id);
  };
  return html`<div class="md-pick"><${Art} name=${modelArt(t.model, t.model_look)} size=${64} title=${m ? m.name :
      "a model"} /><div class="md-pick-words"><b>${m ? m.name : "A model this game hasn't got"}</b><button type="button"
      class="md-btn" data-md-change onClick=${change}>Change</button></div></div>`;
}

const SOLIDS = [
  { id: "none", art: "solid:none", label: "Nothing", tip: "Link walks through it" },
  { id: "round", art: "solid:round", label: "Blocks", tip: "Link can't walk into it" },
  { id: "box", art: "solid:box", label: "Stands on", tip: "It's solid: Link climbs on it and stands on top" }];
const HITS = [
  { id: "none", art: "item:nothing", label: "Nothing", tip: "Hitting it does nothing" },
  { id: "break", art: "hit:break", label: "It breaks", tip: "It smashes, and can leave something behind" }];
// What it can leave as it breaks: a pickup, but the two there's only one of
export const LEAVES = [["nothing", "Nothing"], ...PICKUPS.filter(([k]) => k !== "heart_piece" && k !== "small_key")];
const Fold = ({ title, name, open = false, children }) => html`<details class="md-fold" data-fold=${name} open=${open}>
  <summary>${title}</summary>${children}</details>`;

const HEIGHTS = [[0, "On the floor"], [60, "Up a little"], [140, "Up high"]];
// How high it is over the floor, or hung on the wall by its cell where it has one
function HeightPick({ ptr, t, set }) {
  const room = store.get(ptr.split("/").slice(0, 5).join("/")), walls = wallsBy(room, t.cell);
  const now = t.on === "wall" ? "wall" : t.raise || 0;
  const options = walls.length || now === "wall" ? [...HEIGHTS, ["wall", "On the wall"]] : HEIGHTS;
  return html`<div class="wb-words" role="radiogroup" aria-label="how high it is">${options.map(([n, w]) => html`<button
    type="button" key=${n} role="radio" aria-checked=${now === n} class=${"wb-word" + (now === n ? " on" : "")}
    data-high=${n} onClick=${() => now !== n && set(n === "wall" ? { on: n, raise: undefined, yaw: walls[0][2] } :
      { on: undefined, raise: n || undefined }, "raise it")}>${w}</button>`)}</div>`;
}

// A model's own rows of its bubble; the rows any thing has (how it moves, touching it, what happens to it as it's set
// off) are given
export function ModelBody({ ptr, t, Row, Choice, set, moves, touch, happens }) {
  const m = modelOf(t.model);
  return html`
    <${ModelPick} ptr=${ptr} t=${t} />
    <${Row} label="Size"><${SizePick} ptr=${ptr} t=${t} m=${m} /><//>
    ${moves}
    <${Row} label="Walking into it"><${Choice} label="walking into it" value=${t.solid || "none"} options=${SOLIDS}
      onPick=${(v) => set({ solid: v === "none" ? undefined : v }, "change whether it's solid")} /><//>
    ${touch}
    ${m ? html`<${Fold} title="How it looks" name="looks"><${Looks} ptr=${ptr} t=${t} m=${m} /><//>` : null}
    <${Fold} title="More it can do" name="more" open=${t.need !== undefined || t.moves_on !== undefined}>
      <${Row} label="Hitting it"><${Choice} label="what hitting it does" value=${t.hit === "flag" ? "none" : t.hit ||
        "none"} options=${HITS} onPick=${(v) => set({ hit: v === "none" ? undefined : v, ...(v === "none" ?
        { hits: undefined, drop: undefined } : {}) }, "change what hitting it does")} />
        ${t.hit === "break" ? html`<${Field} label="It leaves"><select class="in" data-drop value=${t.drop || "nothing"}
            onChange=${(e) => set({ drop: e.currentTarget.value === "nothing" ? undefined : e.currentTarget.value },
            "change what it leaves")}>${LEAVES.map(([k, w]) => html`<option key=${k}
            value=${k}>${w}</option>`)}</select><//>
          <div class="wb-words" role="radiogroup" aria-label="how many hits">${[1, 3, 8].map((n) => html`<button
            type="button" key=${n} role="radio" aria-checked=${(t.hits || 1) === n} class=${"wb-word" + ((t.hits || 1) ===
            n ? " on" : "")} onClick=${() => set({ hits: n === 1 ? undefined : n }, "change how tough it is")}>${n === 1 ?
            "One hit" : n + " hits"}</button>`)}</div>` : null}<//>
      <${Row} label="How high"><${HeightPick} ptr=${ptr} t=${t} set=${set} /><//>
      ${happens}
    <//>`;
}

// A person drawn as any of the game's characters: one with a body that moves, and the looks of the one chosen
export function choosePerson(ptr) {
  const now = store.get(join(ptr, "model"));
  return chooseModel({ title: "Who should it be?", value: now || null, only: canMove, group: "people" })
    .then((id) => id && setModel(ptr, id, "change who they look like"));
}
export function PersonLooks({ ptr, t, full = false }) {
  const m = modelOf(t.model);
  return html`<div class="md-person">
    <div class="md-pick"><${Art} name=${modelArt(t.model, t.model_look)} size=${64} title=${m ? m.name : "a model"} />
      <div class="md-pick-words"><b>${m ? m.name : "A character this game hasn't got"}</b><button type="button"
        class="md-btn" data-md-change onClick=${() => choosePerson(ptr)}>Change</button></div></div>
    ${full ? null : html`<${SizePick} ptr=${ptr} t=${t} />`}
    ${m ? html`<${Looks} ptr=${ptr} t=${t} m=${m} talks full=${full} />` : null}</div>`;
}
