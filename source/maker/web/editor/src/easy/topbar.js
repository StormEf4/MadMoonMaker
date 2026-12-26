// Simple mode's top bar (EASY.md, "The screen"): the menu (New, Open, Save, Save as, Examples, the project's settings,
// the copy of the game, advanced mode, light or dark, the menus' look, sound), the project's name (typed in place), big Undo and Redo,
// Map (and back to the room from it), the hints' light, the speaker, Help, Play (src/play/) and Build.
import { html, useEffect, useState } from "../lib/html.js";
import { navigate, useRouteState } from "../nav.js";
import { setMode } from "../mode.js";
import { useProject, useStore } from "../store.js";
import { Art } from "../ui/art.js";
import { onSound, setSound, sfx, soundOn } from "../ui/sfx.js";
import { tipProps } from "../ui/tip.js";
import { menuKeys, useMenu } from "../ui/index.js";
import { LOOKS, setLook, useLook } from "../look/look.js";
import { files, save } from "../app/files.js";
import { useOot, useRom } from "../app/rom.js";
import { HintsLight } from "./hints.js";
import { easy, openDialog, roomOf, sceneOf, setHelp, useEasy } from "./state.js";
import { openAFile, replaceWith } from "./welcome.js";
import { STEPS, resumeTour, startTour, tourKept, useTour } from "./tour.js";
import { roomName } from "./words.js";
import { EasyPlayButton } from "../play/index.js";

const MAC = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);
const KEY = MAC ? "⌘" : "Ctrl+";

export function useSound() {
  const [on, set] = useState(soundOn());
  useEffect(() => onSound(set), []);
  return on;
}

const THEME_KEY = "maker-theme";
function useTheme() {
  const [theme, set] = useState(() => localStorage.getItem(THEME_KEY) || "auto");
  const choose = (t) => {
    localStorage.setItem(THEME_KEY, t);
    document.documentElement.dataset.theme = t;
    set(t);
  };
  return [theme, choose];
}

export function undo() {
  if (window.editor.store.undo()) sfx("undo");
}
export function redo() {
  if (window.editor.store.redo()) sfx("undo");
}

// The menu: what to make or open, the project and the copy of the game, then the editor's own settings. Each item a
// line picture on a small tile, its name and a line under it, and its keys on the right where it has them
function MainMenu() {
  const [open, toggle, shut, box, list] = useMenu();
  const rom = useRom(), oot = useOot();
  const sound = useSound();
  const [theme, setTheme] = useTheme();
  const worn = useLook();
  useTour();
  const kept = tourKept();
  const item = (id, art, label, note, fn, keys = null, end = null) => html`<button type="button" role="menuitem"
    class="ez-mi" data-item=${id} onClick=${() => {
      shut();
      fn();
    }}><span class="ez-mi-ic"><${Art} name=${art} size=${22} /></span><span class="ez-mi-words"><span>${label}</span>${
      note ? html`<small>${note}</small>` : null}</span>${keys ? html`<kbd class="ez-mi-keys">${keys}</kbd>` : null}${
      end}</button>`;
  const copy = rom.state === "ok" ? "ok" : rom.state === "checking" ? "wait" : "none";
  return html`<div class="ez-menu" ref=${box}>
    <button type="button" id="ez-menu" class="ez-tb ez-icon" aria-expanded=${open} aria-haspopup="menu"
      aria-label="Menu" onClick=${toggle} ...${tipProps("Menu: new, open, save, examples, settings")}>
      <${Art} name="ui:menu" size=${26} /></button>
    ${open ? html`<div class="ez-pop ez-menu-list" role="menu" aria-label="the menu" ref=${list} onKeyDown=${menuKeys}>
      ${item("new", "ui:new", "New", "A blank dungeon, the tour or an example", () => openDialog("welcome",
        { title: "Make something new" }))}
      ${item("open", "ui:open", "Open...", "A project you saved", () => replaceWith(() => openAFile()))}
      ${item("save", "ui:save", "Save", "Your project, to a file", () => save(), `${KEY}S`)}
      ${item("save-as", "ui:save-as", "Save as...", "Under another name", () => save({ as: true }),
        MAC ? "⇧⌘S" : "Ctrl+Shift+S")}
      ${item("rom", "ui:play-copy", "Save as a ROM", "The whole game with your dungeon in it, for an N64 emulator",
        () => openDialog("build"))}
      <hr />
      ${item("examples", "ui:examples", "Examples", "Start from a ready-made dungeon", () => openDialog("welcome",
        { title: "Start from an example", lead: "examples" }))}
      ${item("dungeons", "temple:dekutree", "The games' dungeons", "Every one, to play and to change", () =>
        openDialog("welcome", { title: "The games' dungeons", lead: "dungeons" }))}
      ${kept.status === "stopped" ? item("tour", "ui:tour", "Go on with the tour", `It stopped at step ${kept.step + 1} ` +
        `of ${STEPS.length}`, () => resumeTour()) : item("tour", "ui:tour", kept.status === "finished" ?
        "Take the tour again" : "Take the tour", "Make a little dungeon in seven steps", () => startTour())}
      <hr />
      ${item("settings", "ui:settings", "Your project", "Its name, where Link starts, how it begins",
        () => openDialog("settings"))}
      ${item("copy", "ui:disc", "Your copies of the games", rom.state === "ok" ? "Majora's Mask" + (oot.state === "ok" ?
        " and Ocarina of Time, ready" : ", ready") : rom.state === "checking" ? "Checking it..." : "Not chosen yet",
        () => openDialog("rom"), null,
        html`<span class=${"ez-mi-dot " + copy} aria-hidden="true" />`)}
      ${item("controls", "play:pad", "Controls", "The keys and the game pad for Play", () => openDialog("controls"))}
      <hr />
      ${item("advanced", "ui:advanced", "Advanced mode", "Every field, for experts", () => {
        sfx("open");
        setMode("advanced");
      })}
      <div class="ez-mi ez-mi-row" role="group" aria-label="light or dark">
        <span class="ez-mi-ic"><${Art} name="ui:theme" size=${22} /></span><span class="ez-mi-words"><span>Light or
          dark</span></span>
        <span class="ez-seg">${[["light", "Light"], ["dark", "Dark"], ["auto", "Auto"]].map(([t, label]) => html`<button
          type="button" key=${t} data-item=${"theme-" + t} data-menu-stop class=${theme === t ? "on" : ""}
          aria-pressed=${theme === t} onClick=${() => setTheme(t)} ...${tipProps(t === "auto" ?
          "As this computer is set" : label)}>${label}</button>`)}</span>
      </div>
      ${worn.have.length ? html`<div class="ez-mi ez-mi-row ez-mi-tall" role="group" aria-label="the menus' look">
        <span class="ez-mi-ic"><${Art} name="ui:look" size=${22} /></span><span class="ez-mi-words"><span>The menus'
          look</span><small>From your own copies of the games</small></span>
        <span class="ez-seg">${LOOKS.filter(([l]) => l === "own" || worn.have.includes(l)).map(([l, label, tip]) => html`<button
          type="button" key=${l} data-item=${"look-" + l} data-menu-stop class=${(worn.on || "own") === l ? "on" : ""}
          aria-pressed=${(worn.on || "own") === l} onClick=${() => setLook(l).then(() => sfx("open"))}
          ...${tipProps(tip)}>${label}</button>`)}</span>
      </div>` : null}
      <div class="ez-mi ez-mi-row" role="group" aria-label="sound">
        <span class="ez-mi-ic"><${Art} name=${sound ? "ui:sound-on" : "ui:sound-off"} size=${22} /></span><span
          class="ez-mi-words"><span>Sound</span><small>${sound ? "Little sounds as you make" : "Quiet"}</small></span>
        <button type="button" class=${"ez-switch" + (sound ? " on" : "")} data-item="sound" data-menu-stop role="switch"
          aria-checked=${sound} aria-label="sound" onClick=${() => {
            setSound(!sound);
            if (!sound) sfx("pick");
          }}><span></span></button>
      </div>
    </div>` : null}
  </div>`;
}

function Name() {
  const name = useProject((p) => (p && typeof p.name === "string" ? p.name : ""));
  useEffect(() => {
    document.title = (name || "My dungeon") + " - MadMoonMaker";
  }, [name]);
  return html`<label class="ez-name-box" ...${tipProps("Your project's name: click to change it")}>
    <input id="ez-name" class="ez-name" value=${name} placeholder="Name your dungeon" spellcheck="false"
      aria-label="your project's name" maxlength="80" size=${Math.max(10, Math.min(28, (name || "").length + 2))}
      onInput=${(e) => window.editor.store.set("/name", e.currentTarget.value, "rename the project")}
      onKeyDown=${(e) => (e.key === "Enter" || e.key === "Escape") && e.currentTarget.blur()} />
    <${Art} name="ui:pencil" size=${16} class="ez-name-pen" />
    ${files.dirty ? html`<span class="ez-unsaved" ...${tipProps("Changed since you last saved it to a file. " +
      "It's kept in this browser meanwhile.")}></span>` : null}
  </label>`;
}

// Map, and on the map the way back to the room you were in. Every other view (a person, the boss, an item, the words)
// has its own way back, so there it stays Map: one way back, never two
function MapButton() {
  const route = useRouteState();
  useEasy();
  const project = useProject();
  const si = sceneOf(route.ptr);
  const onMap = route.ptr === `/scenes/${si}`;
  const back = easy.lastRoom && roomOf(easy.lastRoom);
  const backRoom = back && project && project.scenes && project.scenes[back.si] &&
    project.scenes[back.si].rooms && project.scenes[back.si].rooms[back.ri];
  if (!onMap || !backRoom) {
    return html`<button type="button" id="ez-map" class=${"ez-tb" + (route.ptr === `/scenes/${si}` ? " on" : "")}
      onClick=${() => {
        sfx("open");
        navigate(`/scenes/${si}`);
      }} ...${tipProps("Your dungeon from above: move rooms, draw doors between them")}>
      <${Art} name="ui:map" size=${26} /><span>Map</span></button>`;
  }
  const words = roomName(backRoom, back.ri);
  return html`<button type="button" id="ez-map" class="ez-tb back" data-back=${easy.lastRoom} onClick=${() => {
      sfx("open");
      navigate(easy.lastRoom);
    }} ...${tipProps(`Back to the room you were in, ${words}`)}>
    <${Art} name="ui:back" size=${26} /><span class="ez-back-words">Back to ${words}</span></button>`;
}

// The cutscenes: the list of them (src/cutscenes/), lit while one is open
function CutscenesButton() {
  const route = useRouteState();
  const on = route.ptr === "/cutscenes" || route.ptr.startsWith("/cutscenes/");
  return html`<button type="button" id="ez-cutscenes" class=${"ez-tb" + (on ? " on" : "")} onClick=${() => {
      sfx("open");
      navigate("/cutscenes");
    }} ...${tipProps("Make little films: the camera, people walking and talking, fades and music")}>
    <${Art} name="ct:film" size=${26} /><span>Cutscenes</span></button>`;
}

export function EasyTopBar() {
  const store = useStore();
  const sound = useSound();
  const e = useEasy();
  const rom = useRom();
  return html`<header class="easy-top">
    <div class="ez-left">
      <${MainMenu} />
      <${Art} name="moon" size=${34} class="ez-moon" />
      <${Name} />
    </div>
    <div class="ez-mid">
      <button type="button" id="ez-undo" class="ez-tb" disabled=${!store.canUndo} onClick=${undo}
        ...${tipProps(store.canUndo ? `Undo the last change (${KEY}Z)` : "Nothing to undo yet")}>
        <${Art} name="ui:undo" size=${26} /><span>Undo</span></button>
      <button type="button" id="ez-redo" class="ez-tb" disabled=${!store.canRedo} onClick=${redo}
        ...${tipProps(store.canRedo ? `Redo what you undid (${KEY}${MAC ? "⇧Z" : "Y"})` : "Nothing to redo")}>
        <${Art} name="ui:redo" size=${26} /><span>Redo</span></button>
      <span class="ez-gap" />
      <${MapButton} />
      <${CutscenesButton} />
    </div>
    <div class="ez-right">
      <${HintsLight} />
      <button type="button" id="ez-sound" class="ez-tb ez-icon" aria-pressed=${sound}
        aria-label=${sound ? "Sound on" : "Sound off"} onClick=${() => {
          setSound(!sound);
          if (!sound) sfx("pick");
        }} ...${tipProps(sound ? "Sound is on: click for quiet" : "Sound is off: click to hear it")}>
        <${Art} name=${sound ? "ui:sound-on" : "ui:sound-off"} size=${26} /></button>
      <button type="button" id="ez-help-btn" class=${"ez-tb" + (e.help ? " on" : "")} aria-pressed=${e.help}
        onClick=${() => setHelp(!e.help)} ...${tipProps("How-tos for every tool, each with Show me, and the tour")}>
        <${Art} name="ui:help" size=${26} /><span>Help</span></button>
      <${EasyPlayButton} />
      <button type="button" id="ez-build-btn" class="ez-tb ez-build" disabled=${rom.building}
        onClick=${() => openDialog("build")} ...${tipProps("Make your game: a ROM to play, or a file to share")}>
        <${Art} name="ui:build" size=${26} /><span>${rom.building ? "Building..." : "Build"}</span></button>
    </div>
  </header>`;
}
