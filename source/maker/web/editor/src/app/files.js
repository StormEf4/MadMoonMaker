// Open and Save: project files on the maker's machine (the File System Access API where the browser has it; a file
// picker and a download where not, or with ?pickers=0), New (blank or a sample), and the autosave to IndexedDB.
import { idbGet, idbSet } from "../lib/idb.js";
import { currentRoute, navigate } from "../nav.js";
import { store } from "../store.js";
import { toast } from "../ui/index.js";
import { blankProject } from "./outline.js";

const PICKERS = typeof window.showOpenFilePicker === "function" &&
  new URLSearchParams(location.search).get("pickers") !== "0";
const TYPES = [{ description: "MadMoonMaker project", accept: { "application/json": [".json"] } }];
let handle = null;   // the file Save writes to again
let savedVersion = 0;

export const markClean = () => {
  savedVersion = store.version;
};

export const files = { saves: [], autosaved: 0, get dirty() {
  return store.version !== savedVersion;
} };

// A value on one line where it fits and is plain (numbers, words, lists of them, and groups of those), otherwise a
// line a field: the way the samples are written
function inline(v) {
  if (Array.isArray(v)) return "[" + v.map(inline).join(", ") + "]";
  if (v && typeof v === "object") {
    return "{" + Object.entries(v).map(([k, x]) => JSON.stringify(k) + ": " + inline(x)).join(", ") + "}";
  }
  return JSON.stringify(v);
}
const scalar = (v) => v === null || typeof v !== "object";
const simple = (v) => scalar(v) || (Array.isArray(v) && v.every(scalar));
const flat = (v) => simple(v) || (!Array.isArray(v) && typeof v === "object" && Object.values(v).every(simple));
const plain = (v) => flat(v) || (Array.isArray(v) && v.every(flat));

export function format(project, width = 118) {
  const out = (v, pad, lead) => {
    if (scalar(v)) return JSON.stringify(v);
    const one = inline(v);
    if (pad.length > 0 && plain(v) && pad.length + lead + one.length <= width) return one;
    const inner = pad + "  ";
    if (Array.isArray(v)) {
      if (!v.length) return "[]";
      return "[\n" + v.map((x) => inner + out(x, inner, 0)).join(",\n") + "\n" + pad + "]";
    }
    const keys = Object.keys(v);
    if (!keys.length) return "{}";
    return "{\n" + keys.map((k) => {
      const key = JSON.stringify(k) + ": ";
      return inner + key + out(v[k], inner, key.length);
    }).join(",\n") + "\n" + pad + "}";
  };
  return out(project, "", 0) + "\n";
}

// The project as its file: as it was read while it's unchanged, byte for byte, else written out
export function projectText() {
  const o = store.opened;
  return o && o.text && o.project === store.project ? o.text : format(store.project);
}

export function baseName() {
  const n = store.name.replace(/\.json$/i, "");
  if (n) return n;
  const p = store.project && typeof store.project.name === "string" ? store.project.name : "";
  return p.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 40) || "project";
}

export function download(data, name, type = "application/octet-stream") {
  const url = URL.createObjectURL(new Blob([data], { type }));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 60000);
}

// Whether the project in the editor may be put away: unchanged since it was saved, or the maker says so
export const mayLeave = () => !files.dirty ||
  window.confirm("This project has changes that aren't saved to a file. Put it away anyway?");

export function openText(text, name) {
  let project;
  try {
    project = JSON.parse(text);
  } catch (e) {
    toast(`${name} isn't a project: it isn't JSON (${e.message}).`, { kind: "bad" });
    return false;
  }
  if (!project || typeof project !== "object" || Array.isArray(project)) {
    toast(`${name} isn't a project: it isn't a group of fields.`, { kind: "bad" });
    return false;
  }
  store.load(project, { name, text });
  savedVersion = store.version;
  handle = null;
  navigate("", { replace: true });
  return true;
}

// Open: the browser's picker, or the hidden file input (#open-file) the top bar keeps. {ask: false}: the project in the
// editor is put away without asking (simple mode offers to undo that instead: snapshot and restore)
export async function openFile({ ask = true } = {}) {
  if (ask && !mayLeave()) return false;
  if (!PICKERS) {
    document.getElementById("open-file").click();
    return "picker";  // (the input's change opens it: openPicked)
  }
  let h;
  try {
    [h] = await window.showOpenFilePicker({ types: TYPES });
  } catch (e) {
    return false;  // (closed)
  }
  const f = await h.getFile();
  if (!openText(await f.text(), f.name)) return false;
  handle = h;
  return true;
}

export async function openPicked(file) {
  return file ? openText(await file.text(), file.name) : false;
}

export async function save({ as = false } = {}) {
  const text = projectText();
  let name = baseName() + ".json";
  if (PICKERS) {
    try {
      if (!handle || as) handle = await window.showSaveFilePicker({ suggestedName: name, types: TYPES });
      const w = await handle.createWritable();
      await w.write(text);
      await w.close();
      name = handle.name;
    } catch (e) {
      if (e.name !== "AbortError") toast("It couldn't be saved: " + e.message, { kind: "bad" });
      return;
    }
  } else {
    download(text, name, "application/json");
  }
  store.name = name;
  savedVersion = store.version;
  files.saves.push({ name, size: text.length });
  toast("Saved " + name + ".");
}

// A template (a sample the welcome offers as a dungeon's shape, maker/README.md, "The templates"): its project opened
// as a new one of the maker's own, with no file name, so Save asks for one and never writes over the template
export async function newFromTemplate(file, { ask = true } = {}) {
  if (ask && !mayLeave()) return false;
  let project;
  try {
    const r = await fetch(new URL("../samples/" + file, document.baseURI));
    project = await r.json();
  } catch (e) {
    toast(`The template ${file} couldn't be read (${e.message}).`, { kind: "bad" });
    return false;
  }
  return openAsNew(project);
}

// A project opened as a new one of the maker's own: no file name yet
export function openAsNew(project) {
  store.load(project, { name: "" });
  savedVersion = store.version;
  handle = null;
  navigate("", { replace: true });
  return true;
}

export async function newProject(sample, { ask = true } = {}) {
  if (ask && !mayLeave()) return;
  if (!sample) {
    store.load(blankProject(), { name: "" });
    savedVersion = store.version;
  } else {
    const r = await fetch(new URL("../samples/" + sample, document.baseURI));
    openText(await r.text(), sample);
  }
  handle = null;
  navigate("", { replace: true });
}

// The project in the editor as it is (to put back, for simple mode's Undo of a New or an Open), and where it was shown;
// put back, it's shown there again
export function snapshot() {
  const o = store.opened;
  return { project: store.project, name: store.name, text: o && o.project === store.project ? o.text : null,
           at: currentRoute().ptr || "" };
}

export function restore(snap) {
  if (!snap || !snap.project) return;
  store.load(snap.project, { name: snap.name, text: snap.text });
  savedVersion = -1;  // (not saved to a file since)
  handle = null;
  navigate(snap.at || "", { replace: true });
}

export async function samples() {
  try {
    const r = await fetch(new URL("../samples.json", document.baseURI));
    return r.ok ? await r.json() : [];
  } catch (e) {
    return [];
  }
}

// The autosave: the project, its name and the file it came from, after each change has settled
let timer = null;
export function startAutosave() {
  store.subscribe(() => {
    clearTimeout(timer);
    timer = setTimeout(async () => {
      const o = store.opened;
      await idbSet("autosave", { project: store.project, name: store.name, time: Date.now(),
                                 text: o && o.project === store.project ? o.text : null });
      files.autosaved = Date.now();
    }, 500);
  });
}

export async function restoreAutosave() {
  const a = await idbGet("autosave").catch(() => null);
  if (!a || !a.project || typeof a.project !== "object") return false;
  store.load(a.project, { name: a.name || "", text: a.text || null });
  savedVersion = -1;  // (not saved to a file since)
  return true;
}
