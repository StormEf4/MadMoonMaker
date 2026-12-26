// makerkit in Pyodide, in a module worker, so the page never stalls (DESIGN.md, "The stack"). Its client is
// src/kit.js. Messages: {id, op, args} in; {id, ok, value} or {id, ok: false, error} out, one at a time in the order
// they came (a long build holds the checks after it).
//
// Pyodide is loaded as the build page loads it (maker/web/build.html): one pinned version, its script's hash checked
// before it runs. Here the script is pyodide.mjs (the build page's pyodide.js is a classic script, which a module
// worker can't load): it's fetched, its SHA-384 compared with PYODIDE_SHA384, and only then imported, from a blob URL
// of the very bytes checked. A new version changes PYODIDE_VERSION and both hashes together (the build page's
// PYODIDE_SRI too); maker/web/editor/test-editor.js checks this one against the local copy it's given.
const PYODIDE_VERSION = "314.0.8";
const PYODIDE_SHA384 = "VR+eYp8LZKGhhQ7Nql3TONJIMizM0VRxz87k6V7IyuQHElicjy7ULmkOuB2LFR3b";
const CDN = "https://cdn.jsdelivr.net/npm/pyodide@" + PYODIDE_VERSION + "/";

// The worker's Python: makerkit (makerkit.zip, unpacked into Pyodide's files) and the calls the client makes
const GLUE = String.raw`
import hashlib
import importlib
import json
import re
import sys

sys.path.insert(0, "/home/pyodide/maker")
from makerkit import api  # noqa: E402
from makerkit import oot  # noqa: E402
from makerkit import rom as romkit  # noqa: E402
from makerkit.base import MakerError  # noqa: E402
from makerkit.runtime import Runtime  # noqa: E402

try:  # (None reaches JavaScript as undefined; jsnull as null, as JSON has it)
    from pyodide.ffi import jsnull as _NULL
except ImportError:  # pragma: no cover
    _NULL = None


class State:
    """What an app call gets as S: the runtime's Runtime (S.manifest), the maker's ROM as .z64 bytes or None (S.plain),
    their Ocarina of Time's or None (S.oot), and runtime.bps (S.bps)"""
    manifest = None
    plain = None
    oot = None
    bps = None


S = State()
_NAME = re.compile(r"^[a-z_][a-z0-9_]*$")


def _bytes(buf):
    return bytes(buf.to_py()) if hasattr(buf, "to_py") else bytes(buf)


def _plain(v):
    """An answer as JSON-able values (None as null; bytes kept as bytes, to arrive as a Uint8Array)"""
    if v is None:
        return _NULL
    if isinstance(v, (bool, int, float, str, bytes)):
        return v
    if isinstance(v, (bytearray, memoryview)):
        return bytes(v)
    if isinstance(v, dict):
        return {str(k): _plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_plain(x) for x in v]
    raise TypeError(f"an app call answered a {type(v).__name__}, which isn't JSON-able")


def k_load(bps, manifest_text):
    S.bps = _bytes(bps)
    S.manifest = Runtime(json.loads(str(manifest_text)))
    return {"runtime": S.manifest.m["id"], "parts": list(S.manifest.parts)}


def k_rom(buf):
    S.plain = None
    try:
        plain = romkit.plain_rom(_bytes(buf))
    except MakerError as e:
        return _plain({"ok": False, "sha1": None, "error": str(e)})
    S.plain = plain
    return _plain({"ok": True, "sha1": hashlib.sha1(plain).hexdigest(), "error": None})


def k_oot(buf):
    """The maker's ROM of Ocarina of Time (None: forgotten)"""
    S.oot = None
    if buf is None:
        return _plain({"ok": True, "sha1": None, "error": None})
    try:
        S.oot = oot.plain_rom(_bytes(buf))
    except MakerError as e:
        return _plain({"ok": False, "sha1": None, "error": str(e)})
    return _plain({"ok": True, "sha1": oot.SHA1, "error": None})


def k_check(text):
    return _plain(api.check(str(text), S.manifest, oot=S.oot))


def k_build(text, test_json=None):
    """makerkit's build; test_json (JSON, or null for the shared build): a test build's start (FINISH.md, part 1:
    {"scene", "room"} or {"start": true})"""
    if S.plain is None:
        return _plain({"ok": False, "error": "choose your ROM first", "warnings": [], "diagnostics": []})
    test = json.loads(test_json) if isinstance(test_json, str) and test_json else None
    if test is None:
        return _plain(api.build(S.plain, S.bps, str(text), S.manifest, oot=S.oot))
    return _plain(api.build(S.plain, S.bps, str(text), S.manifest, test=test, oot=S.oot))


def k_place(text, ptr):
    return _plain(api.place(str(text), str(ptr)))


def k_call(name, args_json, blobs):
    """makerkit.<module>.<function>(S, *args), only for a function its module lists in APP_CALLS"""
    name = str(name)
    module, _, fn = name.rpartition(".")
    parts = module.split(".") if module else []
    if not parts or not all(_NAME.match(p) for p in parts + [fn]):
        raise ValueError(f"{name!r} isn't an app call (module.function)")
    mod = importlib.import_module("makerkit." + module)
    if fn not in getattr(mod, "APP_CALLS", ()):
        raise ValueError(f"makerkit.{module} has no app call {fn!r} (its APP_CALLS)")
    blobs = [_bytes(b) for b in blobs]

    def hook(d):
        return blobs[d["$bytes"]] if len(d) == 1 and isinstance(d.get("$bytes"), int) else d

    args = json.loads(str(args_json), object_hook=hook)
    return {"value": _plain(getattr(mod, fn)(S, *args))}
`;

let py = null;

async function fetchBytes(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(url + ": " + r.status + " " + r.statusText);
  return new Uint8Array(await r.arrayBuffer());
}

const b64 = (buf) => btoa(String.fromCharCode(...new Uint8Array(buf)));

function toJs(proxy) {
  if (!proxy || typeof proxy.toJs !== "function") return proxy;
  const out = proxy.toJs({ dict_converter: Object.fromEntries, create_pyproxies: false });
  proxy.destroy();
  return out;
}

const pyCall = (name, ...args) => toJs(py.globals.get(name)(...args));

// Every Uint8Array in an answer, to transfer rather than copy (a ROM is 32 MB or more)
function buffers(v, out = []) {
  if (v instanceof Uint8Array) out.push(v.buffer);
  else if (Array.isArray(v)) v.forEach((x) => buffers(x, out));
  else if (v && typeof v === "object") Object.values(v).forEach((x) => buffers(x, out));
  return out;
}

const ops = {
  async init({ pyodide, zip, bps, manifest }) {
    const times = {};
    let t = performance.now();
    const index = pyodide || CDN;
    const src = await fetchBytes(index + "pyodide.mjs");
    const hash = b64(await crypto.subtle.digest("SHA-384", src));
    if (hash !== PYODIDE_SHA384) {
      throw new Error(`Pyodide's script (${index}pyodide.mjs) isn't version ${PYODIDE_VERSION}'s: its SHA-384 is ` +
                      `${hash}, not ${PYODIDE_SHA384}`);
    }
    const url = URL.createObjectURL(new Blob([src], { type: "text/javascript" }));
    let loadPyodide;
    try {
      ({ loadPyodide } = await import(url));
    } finally {
      URL.revokeObjectURL(url);
    }
    py = await loadPyodide({ indexURL: index });
    times.pyodide = performance.now() - t;
    t = performance.now();
    const [zipBytes, bpsBytes, manifestText] = await Promise.all([
      fetchBytes(zip), fetchBytes(bps), fetch(manifest).then((r) => {
        if (!r.ok) throw new Error(manifest + ": " + r.status);
        return r.text();
      }),
    ]);
    py.unpackArchive(zipBytes, "zip", { extractDir: "/home/pyodide/maker" });
    py.runPython(GLUE);
    const info = pyCall("k_load", bpsBytes, manifestText);
    times.load = performance.now() - t;
    return { ...info, version: PYODIDE_VERSION, times };
  },
  check(text) {
    const t = performance.now();
    const res = pyCall("k_check", text);
    res.times = { ...(res.times || {}), check: performance.now() - t };
    return res;
  },
  build: (text, test) => pyCall("k_build", text, test || undefined),
  place: (text, ptr) => pyCall("k_place", text, ptr),
  rom: (bytes) => pyCall("k_rom", bytes),
  oot: (bytes) => pyCall("k_oot", bytes || undefined),
  call(name, argsJson, blobs) {
    return pyCall("k_call", name, argsJson, blobs).value;
  },
};

let queue = Promise.resolve();

self.onmessage = (e) => {
  const { id, op, args } = e.data;
  queue = queue.then(async () => {
    const t = performance.now();
    try {
      if (!ops[op]) throw new Error("no op " + op);
      if (op !== "init" && !py) throw new Error("makerkit isn't loaded");
      const value = await ops[op](...(args || []));
      self.postMessage({ id, ok: true, value, ms: performance.now() - t }, buffers(value));
    } catch (err) {
      const text = String((err && err.message) || err);
      self.postMessage({ id, ok: false, error: text.length > 4000 ? "..." + text.slice(-4000) : text,
                         ms: performance.now() - t });
    }
  });
};
