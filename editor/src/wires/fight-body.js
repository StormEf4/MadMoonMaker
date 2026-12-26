// What the bubble has of one of the game's own boss fights (bubble.js; boss/fights.js): what it is and what beats it, or
// which of its kinds and one more of its stands (they're dragged in the room, path.js, so the bubble is kept small);
// what its room hasn't got for it, and the room of its own brought in. The rest is its page's, behind Open. The bubble
// gives it its own Row.
import { html } from "../lib/html.js";
import { join } from "../lib/pointer.js";
import { store } from "../store.js";
import { sfx } from "../ui/sfx.js";
import { OwnRoom, RoomSays, hasOwnRoom, setKind, useRoomSays } from "../boss/fight-page.js";
import { gameFight } from "../boss/fighters.js";
import { MOST, standsOf, withStand } from "../boss/stands.js";
import { Words } from "./mover-body.js";

export function FightBody({ si, ri, ptr, t, Row }) {
  const f = gameFight(t), room = store.get(`/scenes/${si}/rooms/${ri}`), stands = standsOf(room, t);
  const more = stands && withStand(room, t);
  const kind = (id) => {
    setKind(ptr, f, id);
    sfx("pick");
  };
  const add = () => {
    store.set(join(ptr, "stands"), more, "one more stand");
    sfx("place");
  };
  const said = useRoomSays(ptr).length > 0, own = hasOwnRoom(f, ptr);
  return html`${stands || f.variants.length ? null : html`<p class="wb-say" data-say>${f.about}</p>`}
    ${f.variants.length ? html`<${Row} label="Which one"><${Words} label="which one" options=${f.variants}
      value=${t.variant || f.variants[0][0]} onPick=${kind} /><//>` : null}
    ${stands ? html`<${Row} label="Where it comes up"><div class="wb-holds"><span class="wb-quiet">${stands.length ?
      `Drag its ${stands.length} numbered stands where you like.` : "It has no stands yet."}</span><button type="button"
      class="wb-more" data-stand-more disabled=${!more} title=${stands.length < MOST ? "One more place for it to come up " +
      "at" : `${MOST} are the most it can have`} onClick=${add}>Add a stand</button></div><//>` : null}
    ${said || own ? html`<${Row} label="Its room"><${RoomSays} ptr=${ptr} brief />
      ${own ? html`<div class="fi-own"><${OwnRoom} ptr=${ptr} /></div>` : null}<//>` : null}`;
}
