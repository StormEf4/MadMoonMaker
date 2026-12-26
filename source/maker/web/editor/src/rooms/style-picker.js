// The picker of a room's style (styles.js), in its settings: a game's styles at a time, each its walls over its floor as
// the maker's own ROM has them; and the button that spreads a room's look over its dungeon.
import { html, useEffect, useState } from "../lib/html.js";
import { join } from "../lib/pointer.js";
import { ootLists } from "../manifest.js";
import { oot, rom, useOot, useRom } from "../app/rom.js";
import { store } from "../store.js";
import { toast } from "../ui/index.js";
import { sfx } from "../ui/sfx.js";
import { entryOf, gamesPicture, hex, isGames, lookParts, swatchUrl, useTextures } from "./look.js";
import { LOOK_DEFAULTS } from "./model.js";
import { STYLES, copy, styleOf } from "./styles.js";

const GROUPS = [["mm", "Majora's Mask"], ["oot", "Ocarina"], ["own", "Our own"]];

// A style put on a room; its song too, where that's its dungeon's only room or the dungeon has none
function wear(si, ri, style) {
  store.batch("the room's style", () => {
    store.set(`/scenes/${si}/rooms/${ri}/look`, copy(style.look));
    if (!store.get(`/scenes/${si}/music`) || store.get(`/scenes/${si}/rooms`).length === 1) {
      store.set(`/scenes/${si}/music`, style.music);
    }
  });
  sfx("place");
}

// The room's look on every room of its dungeon, and its style's song
function wearAll(si, ri) {
  const rooms = store.get(`/scenes/${si}/rooms`) || [];
  const from = rooms[ri], style = styleOf(from);
  store.batch("the dungeon's style", () => {
    rooms.forEach((r, i) => {
      if (i === ri || !r || !Array.isArray(r.cells)) return;
      if (from.look) store.set(join("/scenes", si, "rooms", i, "look"), copy(from.look));
      else if (r.look) store.remove(join("/scenes", si, "rooms", i, "look"));
    });
    if (style) store.set(`/scenes/${si}/music`, style.music);
  });
  sfx("done");
  toast(`Every room looks like this one now${style ? ", and has its music" : ""}.`, { action: { label: "Undo",
    fn: () => store.undo() && sfx("undo") } });
}

// A surface as a picture's background: its texture from the ROM (its mean colour till it's read), or the maker's own
function surface(look, textures, fallback, redraw) {
  const p = lookParts(look, fallback);
  if (isGames(p.texture)) {
    const tex = gamesPicture(p.texture, redraw), entry = entryOf(p.texture);
    return tex ? `url(${swatchUrl(tex, p.colour)})` : `linear-gradient(${[0, 1].map(() => hex(entry ? entry.mean :
      p.colour)).join()})`;
  }
  const tex = p.texture && (textures || []).find((t) => t.name === p.texture);
  return tex ? `url(${swatchUrl(tex, p.colour)})` : `linear-gradient(${[0, 1].map(() => hex(p.colour)).join()})`;
}

function Tile({ style, on, textures, onPick }) {
  const [, draw] = useState(0);
  const [alive] = useState({ yes: true });
  useEffect(() => () => { alive.yes = false; }, []);
  const redraw = () => alive.yes && draw((n) => n + 1);
  return html`<button type="button" class=${"rc-style" + (on ? " on" : "")} data-style=${style.id} aria-pressed=${on}
    title=${`${style.name}: its walls, floor and ceiling`} onClick=${onPick}>
    <span class="rc-style-pic"><span style=${`background-image:${surface(style.look.wall, textures, LOOK_DEFAULTS.wall,
      redraw)}`}></span><span style=${`background-image:${surface(style.look.floor, textures, LOOK_DEFAULTS.floor,
      redraw)}`}></span></span>
    <span class="rc-style-name">${style.name}</span></button>`;
}

// The room's settings' first choice: a style, a game's at a time, and the button that spreads it over the dungeon
export function StylePicker({ si, ri, room, rooms }) {
  const textures = useTextures();
  useRom();
  useOot();
  const now = styleOf(room);
  const [game, setGame] = useState(now ? now.game : "mm");
  const there = { mm: rom.state === "ok", oot: oot.state === "ok", own: true }[game];
  const title = (ootLists.textures.games.find((g) => g.id === game) || {}).name;
  return html`<div class="rc-styles">
    <div class="rc-seg" role="radiogroup" aria-label="whose styles">${GROUPS.map(([id, words]) => html`<button
      type="button" key=${id} role="radio" aria-checked=${id === game} class=${id === game ? "on" : ""} data-styles=${id}
      onClick=${() => {
        sfx("pick");
        setGame(id);
      }}>${words}</button>`)}</div>
    <div class="rc-style-tiles" role="group" aria-label="the room's style">${STYLES.filter((s) => s.game === game)
      .map((s) => html`<${Tile} key=${s.id} style=${s} on=${now === s} textures=${textures}
        onPick=${() => wear(si, ri, s)} />`)}</div>
    ${there ? null : html`<p class="rv-quiet">Choose your copy of ${title} to see them: until then these are their
      colours.</p>`}
    ${rooms > 1 ? html`<button type="button" class="rc-btn rc-style-all" data-style-all
      onClick=${() => wearAll(si, ri)}>Make every room look like this</button>` : null}
  </div>`;
}
