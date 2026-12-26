// The editor's start: the manifest and the format read, the autosave (or a blank project) put in the store, the
// screen drawn, and the ROM kept from before given to makerkit once it's loaded. window.editor is what the tests read.
// The screen is the mode's (src/mode.js): simple mode's (src/easy/app.js) or advanced mode's (src/app/shell.js), and
// it follows a change of mode at once, on the same route.
import { html, render } from "./lib/html.js";
import { loadManifest } from "./manifest.js";
import { loadSchemas } from "./forms/index.js";
import { navigate, select } from "./nav.js";
import { store } from "./store.js";
import { kit, status } from "./kit.js";
import { checks } from "./checks.js";
import { files, markClean, restoreAutosave, startAutosave } from "./app/files.js";
import { blankProject } from "./app/outline.js";
import { restoreRom, rom } from "./app/rom.js";
import { look, restoreLook, setLook } from "./look/look.js";
import "./app/formview.js";
import "./parts.js";
import "./ui/marks.js";
import { App } from "./app/shell.js";
import { registered } from "./views.js";
import { getMode, setMode, useMode } from "./mode.js";
import { EasyApp } from "./easy/app.js";
import { easy } from "./easy/state.js";

window.editor = { store, kit, status, checks, files, rom, navigate, select, registered, ready: false, error: null,
                  marked: null, mode: { get: getMode, set: setMode }, easy,
                  look: { state: look, set: setLook } };

function Root() {
  return useMode() === "simple" ? html`<${EasyApp} />` : html`<${App} />`;
}

async function boot() {
  try {
    await Promise.all([loadManifest(), loadSchemas(), restoreLook()]);
  } catch (e) {
    window.editor.error = String(e.message || e);
    document.getElementById("app").innerHTML = "";
    const p = document.createElement("p");
    p.className = "fatal";
    p.textContent = "The editor couldn't start: " + window.editor.error;
    document.getElementById("app").appendChild(p);
    return;
  }
  if (!(await restoreAutosave())) {
    store.load(blankProject(), { name: "" });
    markClean();
    easy.firstVisit = true;  // (simple mode's welcome)
  } else {
    easy.cameBack = getMode() === "simple";  // (simple mode opens on the room left, and says so)
  }
  startAutosave();
  const root = document.getElementById("app");
  root.textContent = "";  // ("Starting the editor..." goes: the screen is the editor's now)
  render(html`<${Root} />`, root);
  window.editor.ready = true;
  kit.ready.then(() => restoreRom(), () => {});
}

boot();
