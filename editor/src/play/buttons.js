// Play, beside Build (README.md, "Test-play"): in simple mode's top bar a button whose two choices are "Play this room"
// (the room on screen) and "Play from the start" (the project's start); in advanced mode's a menu of the same two.
import { html, useEffect, useRef, useState } from "../lib/html.js";
import { useRouteState } from "../nav.js";
import { useProject } from "../store.js";
import { Art } from "../ui/art.js";
import { tipProps } from "../ui/tip.js";
import { Menu } from "../ui/index.js";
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
  const [open, setOpen] = useState(false);
  const box = useRef(null);
  const shown = useRoomShown();
  const p = usePlay();
  useEffect(() => {
    if (!open) return undefined;
    const away = (e) => box.current && !box.current.contains(e.target) && setOpen(false);
    const esc = (e) => e.key === "Escape" && setOpen(false);
    document.addEventListener("pointerdown", away);
    document.addEventListener("keydown", esc);
    return () => {
      document.removeEventListener("pointerdown", away);
      document.removeEventListener("keydown", esc);
    };
  }, [open]);
  const choose = (from) => {
    setOpen(false);
    openPlay(from);
  };
  const name = shown ? roomName(shown.room, shown.ri) : null;
  return html`<div class="pv-menu" ref=${box}>
    <button type="button" id="pv-play-btn" class="ez-tb pv-play-tb" aria-haspopup="menu" aria-expanded=${open}
      disabled=${p.open} onClick=${() => setOpen(!open)} ...${tipProps("Play your dungeon here, in the editor")}>
      <${Art} name="play:play" size=${24} /><span>Play</span></button>
    ${open ? html`<div class="pv-pop" role="menu">
      <button type="button" role="menuitem" class="pv-mi" data-play="room" disabled=${!shown}
        onClick=${() => choose("room")}><${Art} name="play:room" size=${30} /><span class="pv-mi-words">
        <span>Play this room</span><small>${shown ? `Link starts in ${name}` : "Open a room first, then play it"}
        </small></span></button>
      <button type="button" role="menuitem" class="pv-mi" data-play="start" onClick=${() => choose("start")}>
        <${Art} name="play:start" size=${30} /><span class="pv-mi-words"><span>Play from the start</span>
        <small>Where your dungeon begins</small></span></button>
    </div>` : null}
  </div>`;
}

export function PlayMenu() {
  const shown = useRoomShown();
  return html`<${Menu} label="Play" icon="right" id="play-menu" align="right" title="Play the project in the editor"
    items=${[{ id: "play-room", label: "Play this room", hint: shown ? `Link starts in ${shown.room.name || "room " +
               (shown.ri + 1)}` : "Show a room first", disabled: !shown, onClick: () => openPlay("room") },
             { id: "play-start", label: "Play from the start", hint: "The project's start", onClick: () =>
               openPlay("start") }]} />`;
}
