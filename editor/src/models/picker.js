// Choosing one of the games' models by its look: the palette's Models panel (which game, its kinds as pictures, a search
// over all of them, the tiles of one kind), and the same shelf in a dialog, for changing what a thing is or who a person
// looks like. Ocarina of Time's are shown the same way as Majora's Mask's, once the maker's own copy of it is here. The
// loose pieces (a lid, a chain's link, a shard) stay out of the way until they're asked for.
import { html, render, useEffect, useMemo, useReducer, useRef, useState } from "../lib/html.js";
import { Art } from "../ui/art.js";
import { sfx } from "../ui/sfx.js";
import { chooseRom, useOot, useRom } from "../app/rom.js";
import { Dialog } from "../easy/dialog.js";
import { GAMES, findModels, gameOfModel, modelArt, modelGroups, modelList, modelOf } from "./catalog.js";

const PAGE = 90;  // Tiles shown at first, and more at each "Show more"
const prefs = { game: "mm", words: "", group: null, loose: false };  // (the palette's shelf, kept as it was left)

const NOTES = {
  mm: "Choose your copy of Majora's Mask to see each one as it looks in the game.",
  oot: "Have Ocarina of Time too? Choose your copy (the US version, 1.0) to use its people, creatures and things here.",
};
// No ROM of that game yet: what would be here, and the way to it
function RomNote({ game }) {
  const { state, error } = [useRom(), useOot()][game === "oot" ? 1 : 0];
  const input = useRef(null);
  if (state === "ok") return null;
  return html`<div class="md-note" data-md-rom=${game}><p>${NOTES[game]} It stays on this computer.</p>
    ${state === "bad" ? html`<p role="alert">That file won't do: ${error}.</p>` : null}<button type="button"
    class="md-btn" disabled=${state === "checking"} onClick=${() => input.current.click()}>${state === "checking" ?
    "Checking it..." : "Choose my copy"}</button><input ref=${input} type="file" hidden
    accept=".z64,.n64,.v64,.rom,.bin" onChange=${(e) => {
      const file = e.currentTarget.files[0];
      e.currentTarget.value = "";
      chooseRom(file, { say: false, asked: game });
    }} /></div>`;
}

// The shelf: `value` the one chosen, onPick(id) (null: the same one again), `only` which models it offers
export function Shelf({ value, onPick, only = null, keep = null, cols = 3 }) {
  const [state, set0] = useState(() => ({ game: "mm", words: "", group: null, loose: false, ...keep }));
  const [shown, more] = useReducer((n, to) => (to === undefined ? n + PAGE : to), PAGE);
  const set = (o) => {
    const next = { ...state, ...o };
    if (keep) Object.assign(keep, next);
    set0(next);
    more(PAGE);
  };
  const { game, words, group, loose } = state;
  const typed = !!words.trim(), open = typed || !!group;
  const found = useMemo(() => (open ? findModels({ game, words, group: typed ? null : group, loose, only }) : []),
                        [game, words, group, loose, only]);
  const pieces = useMemo(() => (open && !loose ? findModels({ game, words, group: typed ? null : group, loose: true,
    only }).length - found.length : 0), [found]);
  // (what the words find in the other game, a click away)
  const [other, otherName] = GAMES.find(([k]) => k !== game);
  const there = useMemo(() => (typed ? findModels({ game: other, words, loose, only }).length : 0), [found]);
  const groups = useMemo(() => {
    const n = {};
    for (const m of modelList(game)) if (!m.piece && (!only || only(m))) n[m.group] = (n[m.group] || 0) + 1;
    return modelGroups(game).filter(([k]) => n[k]).map(([k, w]) => [k, w, n[k]]);
  }, [game, only]);
  const name = group && (groups.find(([k]) => k === group) || [])[1];
  return html`<div class="md-shelf" data-shelf=${game}>
    <div class="md-games" role="radiogroup" aria-label="which game">${GAMES.map(([k, w]) => html`<button type="button"
      key=${k} role="radio" aria-checked=${k === game} class=${"wb-word" + (k === game ? " on" : "")} data-md-game=${k}
      onClick=${() => {
        sfx("pick");
        set({ game: k, group: null });
      }}>${w}</button>`)}</div>
    <input type="search" class="in md-search" placeholder="Search: cow, lamp, moon..." aria-label="search the models"
      value=${words} onInput=${(e) => set({ words: e.currentTarget.value })} />
    <${RomNote} game=${game} />
    ${!open ? html`<div class="rc-tiles md-groups">${groups.map(([k, w, n]) => html`<button type="button" key=${k}
      class="rc-tile" data-group=${k} title=${`${w}: ${n}`} onClick=${() => {
        sfx("pick");
        set({ group: k });
      }}><${Art} name=${"group:" + k + (game === "oot" ? "/oot" : "")} size=${34} /><span class="rc-tile-name">${w}</span></button>`)}</div>` : html`
      <div class="md-where"><button type="button" class="md-btn" data-md-back onClick=${() => set({ words: "",
        group: null })}>All kinds</button><span>${typed ? `${found.length} found` : name}</span></div>
      <div class="rc-tiles" style=${`grid-template-columns:repeat(${cols}, minmax(0, 1fr))`}>${found.slice(0, shown)
        .map((m) => html`<button type="button" key=${m.id} class=${"rc-tile" + (m.id === value ? " on" : "")}
        data-part=${"model:" + m.id} data-kind="part" aria-pressed=${m.id === value} title=${m.name}
        onClick=${() => onPick(m.id === value ? null : m.id)}><${Art} name=${modelArt(m.id)} size=${cols > 4 ? 72 : 52} />
        <span class="rc-tile-name">${m.name}</span></button>`)}</div>
      ${!found.length ? html`<p class="rc-note">Nothing here has that name${pieces ? ", but a loose piece does" : ""}.
        Try another word.</p>` : null}
      ${there ? html`<button type="button" class="md-btn wide" data-md-other onClick=${() => set({ game: other,
        group: null })}>${there} more in ${otherName}</button>` : null}
      ${found.length > shown ? html`<button type="button" class="md-btn wide" onClick=${() => more()}>Show more
        (${found.length - shown})</button>` : null}
      ${loose || pieces ? html`<label class="md-check"><input type="checkbox" checked=${loose} data-md-loose
        onChange=${(e) => set({ loose: e.currentTarget.checked })} /><span>Loose pieces too${pieces ? ` (${pieces})` :
        ""}</span></label>` : null}`}
  </div>`;
}

// The palette's own search, gone on with among the models: how many it finds, and the shelf left searching for them
export const modelsFound = (words) => findModels({ game: prefs.game, words }).length;
export const searchModels = (words) => Object.assign(prefs, { words, group: null });

// The palette's Models: a tile is what the maker holds, as any part's
export function ModelsPanel({ armed, onArm }) {
  const held = armed && armed.type === "part" && String(armed.id).startsWith("model:") ? armed.id.slice(6) : null;
  return html`<${Shelf} keep=${prefs} value=${held} onPick=${(id) => onArm(id ? { type: "part", id: "model:" + id } :
    null)} />`;
}

function ModelDialog({ title, value, only, group, onDone }) {
  const m = modelOf(value);
  const keep = useRef({ game: gameOfModel(value), words: "", group: m ? m.group : group, loose: !!(m && m.piece) });
  useEffect(() => {
    const on = document.querySelector(".md-dialog .rc-tile.on");
    if (on) on.scrollIntoView({ block: "center" });
  }, []);
  return html`<${Dialog} id="md-dialog" class="md-dialog" title=${title} wide onClose=${() => onDone(null)}>
    <${Shelf} keep=${keep.current} value=${value} only=${only} cols=${6} onPick=${(id) => {
      sfx("pick");
      onDone(id);
    }} /><//>`;
}

// The shelf over the screen: the model picked, or null (closed, or the same one)
export function chooseModel({ title = "What should it be?", value = null, only = null, group = null } = {}) {
  return new Promise((done) => {
    const at = document.createElement("div");
    document.body.appendChild(at);
    render(html`<${ModelDialog} title=${title} value=${value} only=${only} group=${group}
      onDone=${(id) => {
      render(null, at);
      at.remove();
      done(id && id !== value ? id : null);
    }} />`, at);
  });
}
