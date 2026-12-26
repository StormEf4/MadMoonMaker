// The game's temples among the welcome's templates (maker/README.md, "The game's temples"): each a card, its temple
// read from the maker's own copy of the game when it's picked and built again of the editor's own parts, in the worker
// (makerkit's temple.py), then opened as a new project with no file name, like any template. Nothing of a temple is in
// the editor: with no copy of its game chosen, picking one asks for it first and goes on once it's there (Ocarina of
// Time's need both games' copies: theirs is read from the one and built into the other). The cards'
// pictures are the editor's own emblems (temple-art.js), and the temple itself from above once it's been made.
import { html, useEffect, useRef, useState } from "../lib/html.js";
import { openAsNew } from "../app/files.js";
import { oot, rom, useOot, useRom } from "../app/rom.js";
import { kit } from "../kit.js";
import { Art } from "../ui/art.js";
import { toast } from "../ui/index.js";
import { DungeonPic } from "./dungeonpic.js";
import { openDialog } from "./state.js";
import "./temple-art.js";

// The temples in the editor's words: temple.py's ids, in each game's order
export const TEMPLES = [
  { id: "woodfall", title: "Woodfall Temple", line: "Pools, wooden walkways and a masked dancer." },
  { id: "snowhead", title: "Snowhead Temple", line: "A frozen tower climbed floor by floor." },
  { id: "greatbay", title: "Great Bay Temple", line: "Wet halls and winding pipes, joined every way." },
  { id: "stonetower", title: "Stone Tower Temple", line: "Two dungeons in one: the right way up, then upside down." },
  { id: "dekutree", game: "oot", title: "Inside the Deku Tree", line: "A hollow tree, down to its roots." },
  { id: "dodongos", game: "oot", title: "Dodongo's Cavern", line: "Bridges and ledges round a great stone skull." },
  { id: "jabujabu", game: "oot", title: "Inside Jabu-Jabu's Belly", line: "Soft walls, deep holes, shocking company." },
  { id: "forest", game: "oot", title: "Forest Temple", line: "A lost mansion: courtyards and long corridors." },
  { id: "fire", game: "oot", title: "Fire Temple", line: "Cells, ledges and rings of stone, with keys everywhere." },
  { id: "water", game: "oot", title: "Water Temple", line: "One great hall, and a way off it at every height." },
  { id: "shadow", game: "oot", title: "Shadow Temple", line: "Crypts, a long river and things that clap." },
  { id: "spirit", game: "oot", title: "Spirit Temple", line: "Two halves of a desert shrine that meet in the middle." },
  { id: "ganons", game: "oot", title: "Inside Ganon's Castle", line: "Six trials round a hall, then the tower." },
];

// Whether a temple can be made now: the copy its rooms are read from, and the one it's built into
export const templeReady = (id) => {
  const t = TEMPLES.find((x) => x.id === id);
  return rom.state === "ok" && (!t || t.game !== "oot" || oot.state === "ok");
};
export const fromOcarina = (id) => TEMPLES.some((x) => x.id === id && x.game === "oot");

const made = new Map();  // id -> its first scene, for its card's picture (this visit only: it's from the maker's copy)

// `replace`: the welcome's replaceWith; `start`: a temple picked before the copy of the game was there
export function Temples({ onDone, replace, start = null }) {
  useRom();
  useOot();
  const [busy, setBusy] = useState(null);
  const live = useRef(true);
  useEffect(() => () => {
    live.current = false;  // (the dialog closed while one was being made: it isn't opened over what's there)
  }, []);
  const pick = async (t) => {
    if (busy) return;
    if (!templeReady(t.id)) {
      openDialog("rom", { then: "temple", temple: t.id });
      return;
    }
    setBusy(t.id);
    let got = null;
    try {
      got = await kit.call("temple.temple", t.id);
    } catch (e) {
      if (live.current) {
        setBusy(null);
        toast(`${t.title} couldn't be made (${e.message}).`, { kind: "bad" });
      }
      return;
    }
    made.set(t.id, got.project.scenes[0]);
    if (!live.current) return;
    onDone();
    await replace(() => openAsNew(got.project), () => `Started from ${t.title}`);
  };
  useEffect(() => {
    const t = start && TEMPLES.find((x) => x.id === start);
    if (t) pick(t);
  }, []);
  const cards = (game) => html`<div class="ez-cards temples" data-game=${game}
    aria-busy=${busy ? "true" : undefined}>${TEMPLES.filter((t) => (t.game || "mm") === game).map((t) => html`<button
      type="button" key=${t.id} class="ez-card template" data-temple=${t.id} disabled=${!!busy} onClick=${() => pick(t)}>
      <span class="ez-card-pic">${made.has(t.id) ? html`<${DungeonPic} scene=${made.get(t.id)} width=${200}
        height=${112} />` : html`<${Art} name=${"temple:" + t.id} size=${72} />`}</span>
      <span class="ez-card-words"><b>${t.title}</b><span class="ez-card-line">${busy === t.id ?
        "Building it from your copy of the game..." : t.line}</span></span>
    </button>`)}</div>`;
  return html`<p class="ez-or">Or take a whole temple, built again from your own copy of the game, and change anything:</p>
    ${cards("mm")}
    <p class="ez-or">Or a dungeon of Ocarina of Time's, if you have your own copy of that too:</p>
    ${cards("oot")}`;
}
