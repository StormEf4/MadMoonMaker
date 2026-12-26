// The top bar: the project's name; New (blank, or a sample), Open, Save; Undo and Redo; the check's state; the ROM;
// Play (src/play/) and Build. And the way back to simple mode (src/mode.js), and the theme.
import { html, useEffect, useState } from "../lib/html.js";
import { useCheck } from "../checks.js";
import { useKit } from "../kit.js";
import { navigate } from "../nav.js";
import { useProject, useStore } from "../store.js";
import { setMode } from "../mode.js";
import { Button, Icon, Menu } from "../ui/index.js";
import { Art } from "../ui/art.js";
import { files, newProject, openFile, openPicked, samples, save } from "./files.js";
import { askForCopy } from "./copies.js";
import { build, chooseRom, forgetRom, saveBuiltRom, skippedKept, useOot, useRom } from "./rom.js";
import { ControlsDialog, PlayMenu } from "../play/index.js";
import { LOOKS, setLook, useLook } from "../look/look.js";

const LOOK_NAMES = { mm: "Majora's Mask", oot: "Ocarina of Time", own: "MadMoonMaker's own" };

const MAC = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);
const KEY = MAC ? "⌘" : "Ctrl+";
const plural = (n, w) => n + " " + w + (n === 1 ? "" : "s");

// A sample in New's menu: its name to the colon ("The boss sample"), the rest and its file under it
function sampleItem(s) {
  const at = s.name.indexOf(": ");
  const label = at > 0 ? s.name.slice(0, at) : s.name;
  const rest = at > 0 ? s.name.slice(at + 2) : "";
  return { label, hint: rest ? `${rest} (${s.file})` : s.file, id: s.file, onClick: () => newProject(s.file) };
}

function CheckState() {
  const kit = useKit();
  const c = useCheck();
  if (kit.state === "loading") return html`<span class="state wait" data-state="loading">Loading makerkit...</span>`;
  if (kit.state === "failed") {
    return html`<span class="state bad" data-state="failed" title=${kit.error}>makerkit didn't load</span>`;
  }
  const r = c.result;
  if (!r) return html`<span class="state wait" data-state="checking">Checking...</span>`;
  const all = r.diagnostics || [];
  const errors = all.filter((d) => d.level === "error").length;
  const warnings = all.length - errors;
  const busy = c.running || c.waiting;
  const go = () => document.querySelector('[data-tab="problems"]')?.click();
  if (r.internal) return html`<button type="button" class="state bad" data-state="internal" onClick=${go}
    title=${r.error}><${Icon} name="error" />makerkit stopped</button>`;
  if (errors) return html`<button type="button" class=${"state bad" + (busy ? " busy" : "")} data-state="errors"
    onClick=${go}><${Icon} name="error" />${plural(errors, "error")}${warnings ? ", " + plural(warnings, "warning") :
    ""}</button>`;
  if (warnings) return html`<button type="button" class=${"state warn" + (busy ? " busy" : "")} data-state="warnings"
    onClick=${go}><${Icon} name="warn" />${plural(warnings, "warning")}</button>`;
  return html`<span class=${"state good" + (busy ? " busy" : "")} data-state="good"><${Icon} name="ok" />All good</span>`;
}

function Rom() {
  const rom = useRom(), oot = useOot();
  const look = useLook();
  const pick = () => document.getElementById("rom-file").click();
  const input = html`<input type="file" id="rom-file" hidden accept=".z64,.n64,.v64,.rom,.bin"
    onChange=${(e) => {
      chooseRom(e.currentTarget.files[0]);
      e.currentTarget.value = "";
    }} />`;
  if (rom.state === "ok") {
    return html`<div class="rom ok" data-rom="ok">${input}<${Menu} icon="chip" label="ROM ready" title=${rom.name}
      align="right" items=${[{ label: "Choose another ROM", onClick: pick },
                             { label: "Forget it in this browser", onClick: () => forgetRom() },
                             ...(oot.state === "ok" ? [{ label: "Forget Ocarina of Time", onClick: () => forgetRom("oot") }] :
                               [{ label: "Choose Ocarina of Time too", onClick: pick }]),
                             ...LOOKS.filter(([l]) => l !== (look.on || "own") && (l === "own" || look.have.includes(l)))
                               .map(([l, , tip]) => ({ label: "Menus: " + LOOK_NAMES[l], hint: tip,
                                                       onClick: () => setLook(l) }))]} /></div>`;
  }
  return html`<div class=${"rom " + rom.state} data-rom=${rom.state}>${input}<${Button} icon="chip" onClick=${askForCopy}
    disabled=${rom.state === "checking"} title=${rom.error || "Your own Majora's Mask US 1.0 ROM: it stays in this browser"}>
    ${rom.state === "checking" ? "Checking the ROM..." : rom.state === "bad" ? "Not that ROM: choose again" :
      skippedKept() ? "Use the ROM kept here" : "Choose your ROM"}<//></div>`;
}

function Theme() {
  const [theme, setTheme] = useState(() => localStorage.getItem("maker-theme") || "auto");
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("maker-theme", theme);
  }, [theme]);
  const next = { auto: "light", light: "dark", dark: "auto" }[theme];
  return html`<${Button} icon=${theme === "dark" ? "moon" : theme === "light" ? "sun" : "panel"}
    title=${"Theme: " + theme + " (click for " + next + ")"} onClick=${() => setTheme(next)} />`;
}

export function TopBar() {
  const store = useStore();
  const name = useProject((p) => (p && typeof p.name === "string" ? p.name : ""));
  const rom = useRom();
  const c = useCheck();
  const [list, setList] = useState([]);
  const [controls, setControls] = useState(false);
  useEffect(() => {
    samples().then(setList);
  }, []);
  useEffect(() => {
    document.title = (name || "Untitled project") + " - MadMoonMaker";
  }, [name]);
  const errors = ((c.result && c.result.diagnostics) || []).some((d) => d.level === "error");
  const canBuild = rom.state === "ok" && c.result && c.result.ok && !rom.building;
  const why = rom.state !== "ok" ? "Choose your ROM first" : errors || (c.result && !c.result.ok) ?
    "Fix the errors first" : !c.result ?
    "Wait for the check" : "Build the patch, and the ROM for an emulator";
  return html`<header class="top">
    <button type="button" class="brand" onClick=${() => navigate("")} title="The project">
      <${Art} name="moon" size=${28} class="moon" />
      <span class="p-name">${name || "Untitled project"}</span>
      ${files.dirty ? html`<span class="dirty" title="Changed since it was saved to a file">edited</span>` : null}
    </button>
    <div class="group">
      <${Menu} label="New" id="new-menu" caret items=${[{ label: "Blank project", hint: "One dungeon of one room",
        id: "blank", onClick: () => newProject(null) }, null, ...list.map((s) => sampleItem(s))]} />
      <${Button} icon="open" onClick=${openFile} title=${"Open a project file"}>Open<//>
      <input type="file" id="open-file" hidden accept=".json,application/json" onChange=${(e) => {
        openPicked(e.currentTarget.files[0]);
        e.currentTarget.value = "";
      }} />
      <${Button} icon="save" onClick=${() => save()} title=${"Save the project (" + KEY + "S)"} id="save">Save<//>
    </div>
    <div class="group">
      <${Button} icon="undo" id="undo" disabled=${!store.canUndo} onClick=${() => store.undo()}
        title=${store.canUndo ? `Undo ${store.undoLabel} (${KEY}Z)` : "Nothing to undo"} />
      <${Button} icon="redo" id="redo" disabled=${!store.canRedo} onClick=${() => store.redo()}
        title=${store.canRedo ? `Redo ${store.redoLabel} (${KEY}${MAC ? "⇧Z" : "Shift+Z"})` : "Nothing to redo"} />
    </div>
    <div class="spacer" />
    <${CheckState} />
    <${Rom} />
    <${PlayMenu} onControls=${() => setControls(true)} />
    <${Button} kind="primary" icon="build" id="build" disabled=${!canBuild} title=${why} onClick=${build}>
      ${rom.building ? "Building..." : "Build"}<//>
    ${rom.last && rom.last.ok ? html`<${Button} icon="chip" id="save-rom" onClick=${saveBuiltRom}
      title=${"Save the ROM it built, " + rom.last.rom + ", for an emulator (keep it to yourself)"} />` : null}
    <${Button} id="to-simple" title="Simple mode: the room as big as the window, parts as pictures, plain words"
      onClick=${() => setMode("simple")}>Simple mode<//>
    <${Theme} />
    ${controls ? html`<${ControlsDialog} onClose=${() => setControls(false)} />` : null}
  </header>`;
}
