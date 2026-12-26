// Simple mode's screen (EASY.md, "The screen"): the top bar, the view of the route in the middle (a simple view where a
// lane has registered one, at priority 20, else today's view as it is), the room strip at the bottom, Help's drawer
// over the middle's right side (it never resizes the room), the dialogs (the welcome, the project's settings, the copy of the game, Build) and the tour's
// spotlight and card over them all (tour.js). No tree, no inspector and no Problems: the hints' light says what's
// wrong, on the part it's about. The project opens on its first dungeon's first room, never on its form.
import { html, useEffect, useLayoutEffect, useRef } from "../lib/html.js";
import { get } from "../lib/pointer.js";
import { Datalists, FormContext } from "../forms/index.js";
import { currentRoute, navigate, useRouteState } from "../nav.js";
import { store, useProject } from "../store.js";
import { Toasts, dismissToast, toast } from "../ui/index.js";
import { viewFor } from "../views.js";
import { openPicked, save } from "../app/files.js";
import { formContext, useMarkFocus } from "../app/formview.js";
import { LinkDialog } from "../app/link.js";
import "./art.js";
import { ControlsDialog } from "../play/index.js";
import { BuildDialog } from "./build.js";
import { HelpPanel } from "./help.js";
import { SettingsDialog } from "./settings.js";
import { closeDialog, easy, keptRoom, openDialog, roomOf, useEasy } from "./state.js";
import { RoomStrip, newDungeon } from "./strip.js";
import { redo, undo } from "./topbar.js";
import { EasyTopBar } from "./topbar.js";
import { CopyDialog, Pickers, Welcome, projectWords, replaceWith } from "./welcome.js";
import { TourLayer, resumeTour, tourKept } from "./tour.js";
import { roomName, sceneTitle } from "./words.js";

const arr = (v) => (Array.isArray(v) ? v : []);

function keys(e) {
  if (!(e.ctrlKey || e.metaKey) || e.altKey) return;
  const k = e.key.toLowerCase();
  if (k === "z" && !e.shiftKey) {
    e.preventDefault();
    undo();
  } else if ((k === "z" && e.shiftKey) || k === "y") {
    e.preventDefault();
    redo();
  } else if (k === "s") {
    e.preventDefault();
    save({ as: e.shiftKey });
  }
}

// Where simple mode shows a project: its first dungeon's first room (the project itself is the menu's settings), or,
// coming back to the autosave, the room the maker was last in; a room taken away (an undo) leaves the maker in the
// room they were in before, or the dungeon's first
export function landing(p, ptr) {
  const scenes = arr(p && p.scenes);
  const first = () => {
    const i = scenes.findIndex((s) => s && arr(s.rooms).length);
    return i >= 0 ? `/scenes/${i}/rooms/0` : null;
  };
  if (ptr === "" && easy.cameBack) {
    const k = keptRoom();
    if (k && roomOf(k) && get(p, k) !== undefined) return k;
  }
  if (ptr === "") return first();
  const r = roomOf(ptr);
  if (r && get(p, ptr) === undefined) {
    const before = easy.lastRoom && easy.lastRoom !== ptr && get(p, easy.lastRoom) !== undefined ? easy.lastRoom : null;
    if (before) return before;
    const rooms = arr(scenes[r.si] && scenes[r.si].rooms);
    if (rooms.length) return `/scenes/${r.si}/rooms/${Math.min(r.ri, rooms.length - 1)}`;
    return first();
  }
  return null;
}

// What's next, said on coming back: the tour stopped part way (its button goes on with it), a dungeon of one room
// (the next room), or Play and Build
function nextWords(p, r, tourStopped) {
  if (tourStopped) return "The tour stopped part way: go on with it when you like.";
  if (r && arr(get(p, `/scenes/${r.si}/rooms`)).length === 1) return "Next: + Room adds a room beside it.";
  return "Next: Play tries it, and Build saves it as a ROM or a file to share.";
}

// Back at the autosave: where the maker is, in a toast over the room (the project's name, the room they were in), and
// what's next (nextWords). It goes once another project opens
function welcomeBack() {
  const p = store.project;
  const r = roomOf(currentRoute().ptr);
  const room = r && get(p, `/scenes/${r.si}/rooms/${r.ri}`);
  const where = room ? ` You're in ${roomName(room, r.ri)}${arr(p.scenes).length > 1 ? `, ${sceneTitle(p, r.si)}` : ""
    }, where you left off.` : "";
  const stopped = tourKept().status === "stopped";
  const id = toast(`Welcome back to ${projectWords(p, store.name)}.${where} ${nextWords(p, r, stopped)}`, { ms: 9000,
    action: stopped ? { label: "Go on with the tour", fn: () => resumeTour() } : null });
  const off = store.subscribe((e) => {
    if (e && e.kind === "load") {
      dismissToast(id);
      off();
    }
  });
  setTimeout(off, 10000);
}

function Middle() {
  const route = useRouteState();
  const value = useProject((p) => get(p, route.ptr));
  const body = useRef(null);
  useMarkFocus(body, route);
  const scenes = useProject((p) => p && p.scenes);
  if (route.ptr === "" && !arr(scenes).some((s) => s && arr(s.rooms).length)) {
    return html`<main class="easy-middle"><div class="ez-empty">
      <h2>Your project has no dungeon yet</h2>
      <p>A dungeon is where you make rooms, put parts and connect them.</p>
      <button type="button" class="ez-btn ez-primary" onClick=${newDungeon}>Make a dungeon</button>
    </div></main>`;
  }
  if (value === undefined && route.ptr !== "" && route.ptr !== "/cutscenes") {  // (a project with none yet has the list)
    return html`<main class="easy-middle"><div class="ez-empty"><p>That isn't here any more.</p>
      <button type="button" class="ez-btn" onClick=${() => navigate("", { replace: true })}>Back to your dungeon
      </button></div></main>`;
  }
  const found = viewFor(route.ptr);
  const View = found.entry.component;
  return html`<main class="easy-middle">
    <div class="view-body easy-view" ref=${body} data-view=${found.entry.id}>
      <${FormContext.Provider} value=${formContext}><${View} ptr=${route.ptr} params=${found.params} /><//>
    </div>
  </main>`;
}

export function EasyApp() {
  const e = useEasy();
  const route = useRouteState();
  const project = useProject();
  useEffect(() => {
    window.addEventListener("keydown", keys);
    if (easy.firstVisit) {
      easy.firstVisit = false;
      openDialog("welcome");
    } else if (easy.cameBack) {
      easy.cameBack = false;
      welcomeBack();
    }
    return () => window.removeEventListener("keydown", keys);
  }, []);
  useLayoutEffect(() => {
    const to = landing(store.project, route.ptr);
    if (to && to !== route.ptr) navigate(to, { replace: true });
  }, [route.ptr, project]);
  return html`<div class=${"easy" + (e.help ? " with-help" : "")} data-mode="simple">
    <${EasyTopBar} />
    <${Middle} />
    ${e.help ? html`<${HelpPanel} />` : null}
    <${RoomStrip} />
    ${e.dialog === "welcome" ? html`<${Welcome} key=${"w" + (e.opts.title || "")} />` : null}
    ${e.dialog === "settings" ? html`<${SettingsDialog} />` : null}
    ${e.dialog === "rom" ? html`<${CopyDialog} />` : null}
    ${e.dialog === "build" ? html`<${BuildDialog} />` : null}
    ${e.dialog === "controls" ? html`<${ControlsDialog} onClose=${closeDialog} />` : null}
    ${e.dialog === "link" ? html`<${LinkDialog} />` : null}
    <${Pickers} onOpen=${(file) => replaceWith(() => openPicked(file))} />
    <${Toasts} />
    <${Datalists} />
    <${TourLayer} />
  </div>`;
}
