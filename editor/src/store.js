// The project and its history (DESIGN.md, "The contract": store.js). The project is one JSON value, the same as its
// file; every change is immutable (it copies the objects on its path), so a part compares by identity. Each change is
// one step of the undo, but a run of the same edit at the same place (typing in one field) is one step, and a batch's
// changes are one step.
import { useLayoutEffect, useReducer, useRef } from "./lib/html.js";
import { get, insertIn, parent, last, parse, removeIn, renameIn, setIn } from "./lib/pointer.js";

const HISTORY = 400;   // steps kept
const COALESCE = 1200; // ms: the same label at the same place within it joins the step before

const listeners = new Set();
const past = [];       // [{project, label}]: what each step undoes to
const future = [];
let batching = null;   // {label, before, changed}
let lastStep = null;   // {ptr, label, time}: the step a typed run joins

function emit(info) {
  for (const fn of [...listeners]) fn(info);
}

function commit(next, label, ptr) {
  if (next === store.project) return;
  if (batching) {
    store.project = next;
    batching.changed = true;
    return;
  }
  const now = Date.now();
  const joins = lastStep && lastStep.ptr === ptr && lastStep.label === label && now - lastStep.time < COALESCE &&
    past.length;
  if (!joins) {
    past.push({ project: store.project, label });
    if (past.length > HISTORY) past.shift();
  }
  lastStep = { ptr, label, time: now };
  future.length = 0;
  store.project = next;
  store.version++;
  emit({ kind: "change", label, ptr });
}

export const store = {
  project: null,
  name: "",       // the file's name it was opened from or saved as ("" before either)
  version: 0,     // counts every change, undo, redo and load
  opened: null,   // {project, text}: the project as its file was read (saved as that text while it's unchanged)

  get(ptr) {
    return get(this.project, ptr);
  },
  set(ptr, value, label = "edit") {
    commit(setIn(this.project, ptr, value), label, ptr);
  },
  update(ptr, fn, label = "edit") {
    this.set(ptr, fn(this.get(ptr)), label);
  },
  // Into an array at the pointer's index ("-" its end); into an object, a new key
  insert(ptr, value, label = "add") {
    commit(insertIn(this.project, ptr, value), label, null);
  },
  remove(ptr, label = "delete") {
    commit(removeIn(this.project, ptr), label, null);
  },
  // Within one list: from its index to `to`'s (the index in the list as it ends). Within one object: the key renamed
  // in its place. Anywhere else: taken out and put in, one step.
  move(from, to, label = "move") {
    if (from === to) return;
    const p = parent(from);
    const box = this.get(p);
    if (parent(to) === p && Array.isArray(box)) {
      const i = +last(from), j = last(to) === "-" ? box.length - 1 : +last(to);
      const list = box.slice();
      const [it] = list.splice(i, 1);
      list.splice(j, 0, it);
      commit(setIn(this.project, p, list), label, null);
    } else if (parent(to) === p && box && typeof box === "object") {
      commit(renameIn(this.project, from, last(to)), label, null);
    } else {
      const value = this.get(from);
      this.batch(label, () => {
        this.remove(from);
        this.insert(to, value);
      });
    }
  },
  // The changes fn makes, as one step of the undo
  batch(label, fn) {
    if (batching) return fn();
    batching = { label, before: this.project, changed: false };
    let out;
    try {
      out = fn();
    } finally {
      const b = batching;
      batching = null;
      if (b.changed && b.before !== this.project) {
        past.push({ project: b.before, label });
        if (past.length > HISTORY) past.shift();
        future.length = 0;
        lastStep = null;
        this.version++;
        emit({ kind: "change", label, ptr: null });
      }
    }
    return out;
  },
  undo() {
    if (!past.length) return false;
    const step = past.pop();
    future.push({ project: this.project, label: step.label });
    this.project = step.project;
    lastStep = null;
    this.version++;
    emit({ kind: "undo", label: step.label });
    return true;
  },
  redo() {
    if (!future.length) return false;
    const step = future.pop();
    past.push({ project: this.project, label: step.label });
    this.project = step.project;
    lastStep = null;
    this.version++;
    emit({ kind: "redo", label: step.label });
    return true;
  },
  get canUndo() {
    return past.length > 0;
  },
  get canRedo() {
    return future.length > 0;
  },
  get undoLabel() {
    return past.length ? past[past.length - 1].label : null;
  },
  get redoLabel() {
    return future.length ? future[future.length - 1].label : null;
  },
  // A project put in whole (opened, new, or the autosave): its history starts again. `text`: the file it was read
  // from, kept so the project saves as that file while it's unchanged
  load(project, { name = "", text = null } = {}) {
    this.project = project;
    this.name = name;
    this.opened = { project, text };
    past.length = future.length = 0;
    lastStep = null;
    this.version++;
    emit({ kind: "load", label: "open" });
  },
  subscribe(fn) {
    listeners.add(fn);
    return () => listeners.delete(fn);
  },
  // A pointer's keys, for a part that walks them
  keys: parse,
};

// A hook that renders again only when what it selects from the project changes (compared by identity)
export function useProject(selector = (p) => p) {
  const [, force] = useReducer((n) => n + 1, 0);
  const sel = useRef(selector);
  sel.current = selector;
  const value = selector(store.project);
  const seen = useRef(value);
  seen.current = value;
  useLayoutEffect(() => store.subscribe(() => {
    let next;
    try {
      next = sel.current(store.project);
    } catch (e) {
      next = e;
    }
    if (!Object.is(next, seen.current)) force();
  }), []);
  return value;
}

// The store itself, rendering again on every change (the top bar's undo and redo)
export function useStore() {
  const [, force] = useReducer((n) => n + 1, 0);
  useLayoutEffect(() => store.subscribe(force), []);
  return store;
}
