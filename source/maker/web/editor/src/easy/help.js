// Help (EASY.md, "The screen"): the top bar's Help opens a drawer over the right side of the room: the tour on top
// (take it, go on with it where it stopped, or take it again), then short how-tos, each a few steps with a picture, in
// the tools' own names (the palette's categories and tools, Connect, + Room, the map, Build), and a Show me that puts
// the tour's spotlight on the thing it names (tour.js, showMe). The drawer lies over the room and never resizes it, so
// the room stays where it is while a maker follows the steps; its × or Escape puts it away (Escape once nothing else
// takes it: a held part, a chosen part, a menu, a dialog, Show me's spotlight). Its footer: the maker's manual (the
// site's, in a tab of its own) and the app's name and version (about.js).
import { html, useEffect, useState } from "../lib/html.js";
import { Art } from "../ui/art.js";
import { MANUAL, useAbout } from "./about.js";
import { easy, setHelp } from "./state.js";
import { STEPS, resumeTour, showMe, startTour, tour, tourKept, useTour } from "./tour.js";

export const HOWTOS = [
  { id: "put", art: "help:put", title: "Put a part in a room", show: "Show me the palette", steps: [
    "In the palette on the left, choose a kind of part: Things, Enemies, Traps, Platforms, Puzzles, Doors...",
    "Choose a part, such as Chest, Pot or Switch. Or type its name in Find a part (the / key goes there).",
    "Click the floor where it goes. Hold Shift to put more; Escape puts it down.",
    "Click a part you've put: its bubble has its settings, Turn and Delete. Drag it to move it.",
  ] },
  { id: "raise", art: "help:raise", title: "Raise the floor", show: "Show me Raise", steps: [
    "Choose Ground in the palette, then Raise.",
    "Click or drag over the floor: it goes up a step. Lower takes it down.",
    "Stairs and Slope join two heights so Link can walk up. Pit and Water dig in; Wall fills a square.",
  ] },
  { id: "connect", art: "help:connect", title: "Connect a switch to a door", show: "Show me Connect", steps: [
    "Put a Switch (in Puzzles) in the room, and Bars (in Doors) on a door in its wall.",
    "Click the switch: its bubble opens. Press Connect.",
    "Click the bars. A line joins them: stepping on the switch opens the bars.",
    "Chests, torches and a room's enemies beaten connect the same way.",
  ] },
  { id: "room", art: "help:room", title: "Add a room", show: "Show me + Room", steps: [
    "Press + Room at the bottom right: a new room appears beside this one, with a door between them.",
    "Click a room in the strip at the bottom to go there.",
    "Press Map at the top to see your whole dungeon: drag rooms about, and draw doors between them.",
  ] },
  { id: "lock", art: "tour:lock", title: "Lock a door with a key", show: "Show me the doors", steps: [
    "Put a Chest (in Things) and choose the small key in its bubble.",
    "Press Map, click the door, and choose Small key: that's what opens it.",
    "The map says when the keys add up: one small key for each locked door.",
  ] },
  { id: "build", art: "help:build", title: "Build and play", show: "Show me Build", steps: [
    "Press Build at the top right. The first time, it asks for your copy of the game.",
    "Choose how your game begins: in your dungeon, in Clock Town, or as the game does.",
    "Save as a ROM to play it in an N64 emulator. Keep the ROM to yourself: it's the whole game.",
    "Save a file to share, and friends put it on their own copy of the game.",
    "Or press Play at the top: your dungeon runs right here, in the editor.",
  ] },
];

// The tour's offer: take it, go on where it stopped, or take it again
function TourOffer() {
  useTour();
  const kept = tourKept();
  const stopped = kept.status === "stopped";
  const step = STEPS[kept.step];
  return html`<section class="ez-help-tour" data-help-tour=${kept.status}>
    <div class="ez-help-tour-row"><${Art} name="ui:tour" size=${36} />
      <p><b>${stopped ? "Your tour" : "The tour"}</b>${stopped ? `It stopped at step ${kept.step + 1} of ${
        STEPS.length}: ${step.title.toLowerCase()}.` : "Make a little dungeon in seven short steps, about 5 minutes. " +
        "It starts from a blank dungeon."}</p></div>
    <div class="ez-actions">
      ${stopped ? html`<button type="button" class="ez-btn ez-primary" id="ez-tour-go" onClick=${() => resumeTour()}>
        Go on with the tour</button>
        <button type="button" class="ez-link" id="ez-tour-again" onClick=${() => startTour()}>Start it again</button>` :
        html`<button type="button" class="ez-btn ez-primary" id="ez-tour-again" onClick=${() => startTour()}>${
          kept.status === "finished" ? "Take the tour again" : "Take the tour"}</button>`}
    </div>
  </section>`;
}

// Escape puts Help away, unless something else takes it: a dialog, a menu, a field or Show me's spotlight (seen as the
// key comes), or the room's own keys (a held part put down, a chosen part let go: they mark the key as theirs, which is
// looked at once every listener has had it). The tour, running beside Help, waits for the next Escape (tour.js)
function escape(e) {
  if (e.key !== "Escape" || !easy.help) return;
  const t = e.target;
  if (easy.dialog || tour.showMe || document.querySelector(".ez-pop, .menu-list, .rc-pop")) return;
  if (t && (/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName) || t.isContentEditable)) return;
  setTimeout(() => {
    if (!e.defaultPrevented && easy.help) setHelp(false);
  }, 0);
}

export function HelpPanel() {
  const [open, setOpen] = useState("put");
  useEffect(() => {
    window.addEventListener("keydown", escape);
    return () => window.removeEventListener("keydown", escape);
  }, []);
  return html`<aside class="ez-help ez-drawer" id="ez-help" aria-label="help" data-open="1">
    <header class="ez-help-head"><h2>How to...</h2>
      <button type="button" class="ez-x" aria-label="Close help" onClick=${() => setHelp(false)}>
        <${Art} name="ui:close" size=${20} /></button></header>
    <div class="ez-help-body">
      <${TourOffer} />
      ${HOWTOS.map((h) => html`<section key=${h.id} class=${"ez-howto" + (open === h.id ? " open" : "")}
        data-howto=${h.id}>
        <button type="button" class="ez-howto-head" aria-expanded=${open === h.id}
          onClick=${() => setOpen(open === h.id ? null : h.id)}>
          <${Art} name=${h.art} size=${40} /><span class="ez-howto-title">${h.title}</span><${Art} name="ui:chevron"
            size=${16} class="ez-chev" /></button>
        ${open === h.id ? html`<ol class="ez-howto-steps">${h.steps.map((s, i) => html`<li key=${i}>${s}</li>`)}</ol>
          <button type="button" class="ez-show" data-show=${h.id} onClick=${() => showMe(h.id)}><${Art} name="ui:show-me" size=${18} />${h.show}</button>` : null}
      </section>`)}
      <p class="ez-help-more">Every setting of every part is in advanced mode (the menu, top left): your project is the
        same in both.</p>
      <${About} />
    </div>
  </aside>`;
}

// The footer: the manual, every part of the maker step by step, and the app's name and version
function About() {
  const about = useAbout();
  return html`<footer class="ez-help-foot" data-about=${about ? about.version : ""}>
    <a class="ez-help-manual" id="ez-manual" href=${MANUAL} target="_blank" rel="noopener"><${Art} name="gi:book"
      size=${36} /><span><b>The manual</b>Every part of the maker, step by step, and your first dungeon</span></a>
    <p class="ez-help-app">${about ? `${about.name} ${about.version}` : "MadMoonMaker"}</p>
  </footer>`;
}
