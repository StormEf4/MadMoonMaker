// Play, beside Build (README.md, "Test-play"): in simple mode's top bar a button whose two choices are "Play this room"
// (the room on screen) and "Play from the start" (the project's start); in advanced mode's a menu of the same two, and of
// the controls.
import { html } from "../lib/html.js";
import { useRouteState } from "../nav.js";
import { useProject } from "../store.js";
import { Art } from "../ui/art.js";
import { tipProps } from "../ui/tip.js";
import { Menu, menuKeys, useMenu } from "../ui/index.js";
import { roomName } from "../easy/words.js";
import { openPlay, roomAt, usePlay } from "./state.js";

const arr = (v) => (Array.isArray(v) ? v : []);

// The room on screen: {si, ri, room} or null
function useRoomShown() {
  const route = useRouteState();
  const project = useProject();
  const at = roomAt(route.ptr);
  const room = at && arr(arr(project && project.scenes)[at.si] && project.scenes[at.si].rooms)[at.ri];
  return at && room ? { ...at, room } : null;
}

export function EasyPlayButton() {
  const [open, toggle, shut, box, list] = useMenu();
  const shown = useRoomShown();
  const p = usePlay();
  const choose = (from) => {
    shut();
    openPlay(from);
  };
  const name = shown ? roomName(shown.room, shown.ri) : null;
  return html`<div class="pv-menu" ref=${box}>
    <button type="button" id="pv-play-btn" class="ez-tb pv-play-tb" aria-haspopup="menu" aria-expanded=${open}
      disabled=${p.open} onClick=${toggle} ...${tipProps("Play your dungeon here, in the editor")}>
      <${Art} name="play:play" size=${22} /><span>Play</span><${Art} name="ui:chevron" size=${14} class="pv-chev" />
      </button>
    ${open ? html`<div class="ez-pop pv-pop" role="menu" aria-label="play" ref=${list} onKeyDown=${menuKeys}>
      <button type="button" role="menuitem" class="ez-mi pv-mi" data-play="room" disabled=${!shown}
        onClick=${() => choose("room")}><span class="ez-mi-ic pv-mi-ic"><${Art} name="play:room" size=${24} /></span>
        <span class="ez-mi-words"><span>Play this room</span><small>${shown ? `Link starts in ${name}` :
        "Open a room first, then play it"}</small></span></button>
      <button type="button" role="menuitem" class="ez-mi pv-mi" data-play="start" onClick=${() => choose("start")}>
        <span class="ez-mi-ic pv-mi-ic"><${Art} name="play:start" size=${24} /></span><span class="ez-mi-words">
        <span>Play from the start</span><small>Where your dungeon begins</small></span></button>
    </div>` : null}
  </div>`;
}

export function PlayMenu({ onControls }) {
  const shown = useRoomShown();
  return html`<${Menu} label="Play" icon="play" kind="play" caret id="play-menu" align="right"
    title="Play the project here, in the editor's emulator"
    items=${[{ id: "play-room", icon: "play", label: "Play this room", hint: shown ? `Link starts in ${shown.room.name ||
               "room " + (shown.ri + 1)}` : "Show a room first", disabled: !shown, onClick: () => openPlay("room") },
             { id: "play-start", icon: "flag", label: "Play from the start", hint: "The project's start",
               onClick: () => openPlay("start") },
             { id: "play-controls", icon: "chip", label: "Controls...", hint: "The keys and the game pad for Play",
               onClick: onControls }]} />`;
}
