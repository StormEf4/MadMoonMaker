// The worker's client (DESIGN.md, "The contract": kit.js): makerkit in Pyodide, in src/kit/worker.js.
//
//   kit.ready                 resolves once makerkit is loaded: {runtime, parts, version, times}
//   kit.check(project)        makerkit.api.check: {ok, error, diagnostics, measures, ...}
//   kit.build(project, {test})
//                             makerkit.api.build (needs the ROM): {ok, error, rom, patch, sizes, times, ...}; with test
//                             ({scene, room} or {start: true}) a test build, its start there (FINISH.md, part 1): never
//                             shared
//   kit.place(project, ptr)   makerkit.api.place: where a pointer is, in words
//   kit.setRom(bytes)         the maker's ROM checked and kept in the worker: {ok, sha1, error}
//   kit.setOot(bytes)         the same of their ROM of Ocarina of Time (null: forgotten), for its models (oot.py)
//   kit.call("module.function", ...args)
//                             an app call of makerkit's: makerkit/<module>.py lists it in its APP_CALLS, and it's
//                             called as function(S, *args). Arguments and answers are JSON-able; bytes (Uint8Array)
//                             go both ways.
//
// ?pyodide=/path/ (a path on this page's own server, as the build page takes it) loads a local copy of Pyodide.
import { useLayoutEffect, useReducer } from "./lib/html.js";

const worker = new Worker(new URL("./kit/worker.js", import.meta.url), { type: "module" });
const pending = new Map();
let seq = 0;
const listeners = new Set();

worker.onmessage = (e) => {
  const { id, ok, value, error, ms } = e.data;
  const p = pending.get(id);
  if (!p) return;
  pending.delete(id);
  status.busy = pending.size;
  if (ok) p.resolve(value);
  else p.reject(Object.assign(new Error(error), { ms }));
  emit();
};
worker.onerror = (e) => {
  status.error = status.error || "the worker failed: " + (e.message || e);
  emit();
};

function send(op, args = [], transfer = []) {
  return new Promise((resolve, reject) => {
    const id = ++seq;
    pending.set(id, { resolve, reject });
    status.busy = pending.size;
    worker.postMessage({ id, op, args }, transfer);
    emit();
  });
}

function emit() {
  for (const fn of [...listeners]) fn(status);
}

// What the kit is doing, for the top bar: loading, ready, failed; how many calls are waiting
export const status = { state: "loading", error: null, info: null, busy: 0 };

const local = new URLSearchParams(location.search).get("pyodide");
const pyodide = local && /^\/[\w\-./]*\/$/.test(local) && !local.startsWith("//") ? location.origin + local : null;
const here = (file) => new URL(file, document.baseURI).href;

const text = (project) => (typeof project === "string" ? project : JSON.stringify(project));

export const kit = {
  ready: send("init", [{ pyodide, zip: here("../makerkit.zip"), bps: here("../runtime.bps"),
                         manifest: here("../runtime.json") }]).then((info) => {
    status.state = "ready";
    status.info = info;
    emit();
    return info;
  }, (e) => {
    status.state = "failed";
    status.error = e.message;
    emit();
    throw e;
  }),
  check: (project) => send("check", [text(project)]),
  build: (project, { test = null } = {}) => send("build", [text(project), test ? JSON.stringify(test) : null]),
  place: (project, ptr) => send("place", [text(project), ptr]),
  setRom: (bytes) => send("rom", [bytes]),
  setOot: (bytes) => send("oot", [bytes]),
  call(name, ...args) {
    const blobs = [];
    const json = JSON.stringify(args, (k, v) => {
      if (v instanceof Uint8Array || v instanceof ArrayBuffer) {
        blobs.push(v instanceof ArrayBuffer ? new Uint8Array(v) : v);
        return { $bytes: blobs.length - 1 };
      }
      return v;
    });
    return send("call", [name, json, blobs]);
  },
  subscribe(fn) {
    listeners.add(fn);
    return () => listeners.delete(fn);
  },
};

export function useKit() {
  const [, force] = useReducer((n) => n + 1, 0);
  useLayoutEffect(() => kit.subscribe(force), []);
  return status;
}
