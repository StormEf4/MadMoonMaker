// The games' dungeons on the welcome (maker/README.md, "The game's temples"): one game at a time, its temples and then
// its smaller dungeons, each a card. A dungeon is read from the maker's own copy of the game when it's picked and built
// again of the editor's own parts, in the worker (makerkit's temple.py), then opened as a new project with no file name,
// like any template. Nothing of one is in the editor: with no copy of its game chosen, picking it asks for that first
// and goes on once it's there (Ocarina of Time's need both games' copies: theirs is read from the one and built into the
// other). The cards' pictures are the editor's own emblems (temple-art.js), and the dungeon itself from above once it's
// been made.
import { html, useEffect, useRef, useState } from "../lib/html.js";
import { openAsNew } from "../app/files.js";
import { oot, rom, useOot, useRom } from "../app/rom.js";
import { kit } from "../kit.js";
import { Art } from "../ui/art.js";
import { toast } from "../ui/index.js";
import { DungeonPic } from "./dungeonpic.js";
import { openDialog } from "./state.js";
import "./temple-art.js";

// The dungeons in the editor's words, by temple.py's ids: each game's temples in the game's order, then its smaller
// ones (`small`: temple.py's too), in the order the game has them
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
  { id: "opening", small: true, title: "The Way to Clock Town", line: "The hollow where the story starts." },
  { id: "dekupalace", small: true, title: "Deku Palace", line: "Hedge gardens, and guards on their beats." },
  { id: "dekushrine", small: true, title: "Deku Shrine", line: "A race through halls of fire and flowers." },
  { id: "swampspiders", small: true, title: "Swamp Spider House", line: "Webs, pots and golden spiders." },
  { id: "pirates", small: true, title: "Pirates' Fortress", line: "By the sewers, and past the guards." },
  { id: "oceanspiders", small: true, title: "Oceanside Spider House", line: "A pirate's parlour, gone to the spiders." },
  { id: "graveyard", small: true, title: "Beneath the Graveyard", line: "The night tombs, and what's under the gravedigger's house." },
  { id: "well", small: true, title: "Beneath the Well", line: "A knot of doors, each wanting something." },
  { id: "ikanacastle", small: true, title: "Ancient Castle of Ikana", line: "A ruin, its roofs, and the king below." },
  { id: "secretshrine", small: true, title: "Secret Shrine", line: "Four old foes, one after another." },
  { id: "sakons", small: true, title: "Sakon's Hideout", line: "Switches and blocks, against the clock." },
  { id: "moon", small: true, title: "The Moon", line: "The field, its four trials and the last fight." },
  { id: "royaltomb", small: true, game: "oot", title: "Royal Family's Tomb", line: "Bats, green pools and the dead who wait." },
  { id: "bottomwell", small: true, game: "oot", title: "Bottom of the Well", line: "Floors and walls that aren't there." },
  { id: "dampesgrave", small: true, game: "oot", title: "Damp\u00e9's Grave", line: "A ghost's race, down and round." },
  { id: "icecavern", small: true, game: "oot", title: "Ice Cavern", line: "Blue fire, and blades of ice." },
  { id: "hideout", small: true, game: "oot", title: "Thieves' Hideout", line: "Cells and guards, joined over the roofs." },
  { id: "gerudotraining", small: true, game: "oot", title: "Gerudo Training Ground", line: "Tests round a maze of locked doors." },
  { id: "escape", small: true, game: "oot", title: "The Escape from Ganon's Castle", line: "Down and out, before it falls." },
];
export const GAMES = [["mm", "Majora's Mask"], ["oot", "Ocarina of Time"]];

// Whether a dungeon can be made now: the copy its rooms are read from, and the one it's built into
export const templeReady = (id) => {
  const t = TEMPLES.find((x) => x.id === id);
  return rom.state === "ok" && (!t || t.game !== "oot" || oot.state === "ok");
};
export const fromOcarina = (id) => TEMPLES.some((x) => x.id === id && x.game === "oot");

const made = new Map();  // id -> its first scene, for its card's picture (this visit only: it's from the maker's copy)
let shown = "mm";  // The game whose dungeons were last looked at (this visit)

// `replace`: the welcome's replaceWith; `start`: a dungeon picked before the copy of the game was there
export function Temples({ onDone, replace, start = null }) {
  useRom();
  useOot();
  const [game, setGame] = useState(start ? (fromOcarina(start) ? "oot" : "mm") : shown);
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
  const look = (g) => {
    shown = g;
    setGame(g);
  };
  const these = TEMPLES.filter((t) => (t.game || "mm") === game);
  const cards = (list, small) => html`<div class=${"ez-cards temples" + (small ? " small" : "")} data-game=${game}
    aria-busy=${busy ? "true" : undefined}>${list.map((t) => html`<button type="button" key=${t.id}
      class=${"ez-card template" + (small ? " small" : "")} data-temple=${t.id} disabled=${!!busy}
      onClick=${() => pick(t)}>
      <span class="ez-card-pic">${made.has(t.id) ? html`<${DungeonPic} scene=${made.get(t.id)} width=${small ? 84 : 200}
        height=${small ? 64 : 112} />` : html`<${Art} name=${"temple:" + t.id} size=${small ? 48 : 72} />`}</span>
      <span class="ez-card-words"><b>${t.title}</b><span class="ez-card-line">${busy === t.id ?
        "Building it from your copy of the game..." : t.line}</span></span>
    </button>`)}</div>`;
  return html`<p class="ez-or">Open a whole dungeon of the game's, built again from your own copy, and change anything in
      it:</p>
    <div class="ez-games" role="tablist" aria-label="the game">${GAMES.map(([g, label]) => html`<button type="button"
      role="tab" key=${g} data-dungeons=${g} aria-selected=${g === game} class=${g === game ? "on" : ""}
      onClick=${() => look(g)}>${label}<span class="ez-games-n">${TEMPLES.filter((t) => (t.game || "mm") === g).length}</span>
    </button>`)}</div>
    <h3 class="ez-cards-head">${game === "oot" ? "The dungeons of the story" : "The temples"}</h3>
    ${cards(these.filter((t) => !t.small), false)}
    <h3 class="ez-cards-head">Smaller dungeons</h3>
    ${cards(these.filter((t) => t.small), true)}`;
}
