// Simple mode's screen (EASY.md, "The screen"): the top bar, the view of the route in the middle (a simple view where a
// lane has registered one, at priority 20, else today's view as it is), the room strip at the bottom, Help's panel
// beside the middle, the dialogs (the welcome, the project's settings, the copy of the game, Build) and the tour's
// spotlight and card over them all (tour.js). No tree, no inspector and no Problems: the hints' light says what's
// wrong, on the part it's about. The project opens on its first dungeon's first room, never on its form.
import { html, useEffect, useLayoutEffect, useRef } from "../lib/html.js";
import { get } from "../lib/pointer.js";
import { Datalists, FormContext } from "../forms/index.js";
import { navigate, useRouteState } from "../nav.js";
import { store, useProject } from "../store.js";
import { Toasts } from "../ui/index.js";
import { viewFor } from "../views.js";
import { openPicked, save } from "../app/files.js";
import { formContext, useMarkFocus } from "../app/formview.js";
import "./art.js";
import { BuildDialog } from "./build.js";
import { HelpPanel } from "./help.js";
import { SettingsDialog } from "./settings.js";
import { easy, openDialog, roomOf, useEasy } from "./state.js";
import { RoomStrip, newDungeon } from "./strip.js";
import { redo, undo } from "./topbar.js";
import { EasyTopBar } from "./topbar.js";
import { CopyDialog, Pickers, Welcome, replaceWith } from "./welcome.js";
import { TourLayer } from "./tour.js";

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

// Where simple mode shows a project: its first dungeon's first room (the project itself is the menu's settings); a
// room taken away (an undo) leaves the maker in the room they were in before, or the dungeon's first
export function landing(p, ptr) {
  const scenes = arr(p && p.scenes);
  const first = () => {
    const i = scenes.findIndex((s) => s && arr(s.rooms).length);
    return i >= 0 ? `/scenes/${i}/rooms/0` : null;
  };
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
  if (value === undefined && route.ptr !== "") {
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
    ${e.dialog === "welcome" ? html`<${Welcome} key=${"w" + (e.opts.step || 0) + (e.opts.title || "")} />` : null}
    ${e.dialog === "settings" ? html`<${SettingsDialog} />` : null}
    ${e.dialog === "rom" ? html`<${CopyDialog} />` : null}
    ${e.dialog === "build" ? html`<${BuildDialog} />` : null}
    <${Pickers} onOpen=${(file) => replaceWith(() => openPicked(file))} />
    <${Toasts} />
    <${Datalists} />
    <${TourLayer} />
  </div>`;
}
