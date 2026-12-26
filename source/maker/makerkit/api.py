"""
makerkit's calls for the app (maker/README.md, "The app's calls"): plain bytes and dicts in and out, the same in
CPython and in a browser (Pyodide), with no file read.

  makerkit.api.check(project, manifest, oot=None)
      the project checked, as the app does on every change: written in memory, nothing compressed or saved
  makerkit.api.build(plain_rom, runtime_bps, project, manifest, test=None, oot=None)
      from the player's own ROM to the one patch they apply: the ROM checked (Majora's Mask US 1.0, in any byte order),
      the runtime made from it (runtime.bps), the project written in, and the one patch from the plain ROM to that;
      with a `test` ({"scene": ..., "room": ...} or {"start": true}: testplay.py), a test build that boots straight
      into that room, for the maker's own play (never shared)

  makerkit.api.place(project, path)
      where a diagnostic is, in words: "scene keep, room vault, its 3rd thing"

`oot` is the maker's own ROM of Ocarina of Time (.z64 bytes, oot.plain_rom's), which a project with models of it needs:
the patch has nothing of it (ootpack.py), and whoever plays needs their own too ("needs").

`project` is the project's dict (or its JSON text), `manifest` the runtime's (runtime.json, a dict or its text). Each
returns a dict with "ok": False and the "error" (the text for the project's author: the first error's) when it can't do
it, and "diagnostics": every problem makerkit found, errors first, each with its "place" (place()); a project so
malformed that makerkit stops on it some other way (a list where a dict should be) is an "error" too, its text saying
it's makerkit's ("internal": True).
"""

import json
import time

from . import rom as romkit
from .base import MakerError, WARNINGS
from .project import check as check_project
from .runtime import Runtime

# The runtime's ROM made last, kept for the next build: (the plain ROM's SHA-1, runtime.bps's own CRC) -> its bytes
_RUNTIME_ROMS = {}
# The plain ROM checked last: (the object given, its .z64 bytes, their SHA-1), so the same ROM given again (the build
# page's, build after build) isn't read again
_PLAIN = [None, None, None]


def _runtime(manifest):
    if isinstance(manifest, Runtime):
        return manifest
    if isinstance(manifest, (str, bytes, bytearray)):
        manifest = json.loads(manifest)
    return Runtime(manifest)


def _project(project):
    return json.loads(project) if isinstance(project, (str, bytes, bytearray)) else project


# A list's thing in words, by its key (a list not named here is its key's singular: "doors", a door)
_ONE = {"put": "thing", "hours": "stretch of hours", "cells": "row", "stock": "item", "talk": "line", "legend": "letter",
        "lines": "line", "choices": "choice"}


def _ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _one(key):
    return _ONE.get(key, key[:-1] if key.endswith("s") and len(key) > 1 else key)


def place(project, path):
    """Where a diagnostic is, in words, from its JSON Pointer (`path`) and the project: "scene keep, room vault, its 3rd
    thing, its pos", "text hall_title", "the project's items". A thing in a list is named by its "name" (or "id") where
    it has one, otherwise by its place in the list; the pointer itself where a step of it is in nothing the project has"""
    if not path:
        return "the project"
    try:
        project = _project(project)
        keys = [k.replace("~1", "/").replace("~0", "~") for k in path.split("/")[1:]]
        words, value, under = [], project, None  # (under: a list's or a dict's key, its word put off to its item's)
        for n, k in enumerate(keys):
            top = n == 1  # (an item of one of the project's own lists or dicts)
            if isinstance(value, list):
                if not (k.isdigit() and int(k) < len(value)):
                    return path
                value = value[int(k)]
                name = value.get("name", value.get("id")) if isinstance(value, dict) else \
                    value if under == "flags" and isinstance(value, str) else None
                words.append(f"{_one(under)} {name}" if isinstance(name, (str, int)) and name != "" else
                             f"{'the' if top else 'its'} {_ordinal(int(k) + 1)} {_one(under)}")
                under = None
            elif isinstance(value, dict):
                if under is not None:
                    words.append(f"{_one(under)} {k}" if top else f"its {under} {k}")
                    under = None
                    value = value.get(k)
                    continue
                if k not in value and n < len(keys) - 1:
                    return path
                value = value.get(k)
                if isinstance(value, (list, dict)) and n < len(keys) - 1:
                    under = k
                else:
                    words.append(f"the project's {k}" if n == 0 else f"its {k}")
            else:
                return path
        return ", ".join(words)
    except (ValueError, TypeError, AttributeError):
        return path


def _placed(diagnostics, project):
    """The diagnostics, errors first (each level in the project's order), each with its place in words"""
    return [dict(d, place=place(project, d["path"])) for d in sorted(diagnostics, key=lambda d: d["level"] != "error")]


def _failed(e, start, project=None):
    diagnostics = _placed(getattr(e, "diagnostics", None) or [], project) if project is not None else []
    if isinstance(e, MakerError):
        return {"ok": False, "error": str(e), "internal": False, "warnings": WARNINGS[start:],
                "diagnostics": diagnostics}
    return {"ok": False, "error": f"makerkit stopped on the project ({type(e).__name__}: {e})", "internal": True,
            "warnings": WARNINGS[start:], "diagnostics": diagnostics}


def check(project, manifest, oot=None):
    """The project checked, as the app does on every change (makerkit.check: written in memory, nothing compressed or
    saved): {"ok", "error": the first error's text or None, "warnings": their texts, "diagnostics": every problem,
    errors first, each with its "place" in words (place()), "measures": the meter's (meter.py), and, when it's written
    whole, "pool": its size, "files": its scene and room files, "files_size": their size, "messages", "records", "needs":
    the other games whoever plays it needs (["oot"], or none)}"""
    start = len(WARNINGS)
    try:
        rt = _runtime(manifest)
        project = _project(project)
        result = check_project(project, rt, oot=oot)
    except Exception as e:  # noqa: BLE001 (every failure is the app's to show)
        return _failed(e, start)
    diagnostics = _placed(result["diagnostics"], project)
    errors = [d for d in diagnostics if d["level"] == "error"]
    out = {"ok": result["ok"], "error": errors[0]["message"] if errors else None, "internal": False,
           "warnings": [d["message"] for d in diagnostics if d["level"] == "warning"], "diagnostics": diagnostics,
           "measures": result["measures"]}
    ctx = result["context"]
    if result["ok"] and getattr(ctx, "pool_bytes", None) is not None:
        out.update(pool=len(ctx.pool_bytes), files=len(ctx.files.files), files_size=ctx.files.size(),
                   messages=len(ctx.text.names), records=sum(len(r) for _, r in ctx.tables.values()),
                   needs=_needs(ctx))
    return out


def _needs(ctx):
    """The games besides Majora's Mask a project's player needs"""
    return ctx.objects.needs()


def runtime_rom(plain_rom, runtime_bps):
    """The runtime's ROM made from the player's plain ROM (checked) and runtime.bps: (it, the ms each step took)"""
    t0 = time.perf_counter()
    if _PLAIN[0] is not plain_rom:
        _PLAIN[:] = [plain_rom, romkit.plain_rom(plain_rom), romkit.PLAIN_SHA1]
    plain, sha = _PLAIN[1], _PLAIN[2]
    t1 = time.perf_counter()
    key = (sha, bytes(runtime_bps[-4:]))
    rom = _RUNTIME_ROMS.get(key)
    if rom is None:
        rom = romkit.bps_apply(plain, bytes(runtime_bps))
        _RUNTIME_ROMS.clear()
        _RUNTIME_ROMS[key] = rom
    t2 = time.perf_counter()
    return rom, {"rom": (t1 - t0) * 1000, "runtime": (t2 - t1) * 1000}


def build(plain_rom, runtime_bps, project, manifest, test=None, oot=None):
    """The one patch from the player's plain ROM to the project's: {"ok", "error", "warnings", "rom": the project's ROM,
    "patch": the BPS from the plain ROM to it (to it with the games' own models and textures left as holes, when it has
    some: "rom" has them filled from `oot` and the plain ROM), "needs" (check()'s), "sizes", "times" (ms), "test"}. The ROM and the patch are made only from
    what's given: nothing of the ROM is kept but the runtime's ROM for the next build.

    `test` None is the shared build ("test" None in the answer). A test build (maker/README.md, "Test-play: start
    here"; testplay.py) boots straight into a room with a new file, for the maker's own play, never to be shared:
    {"scene": a name or its place from 0, "room": the same} (Link at the room's first spawn, else at a spawn added for
    the test build on its free floor nearest its middle) or {"start": true} (the project's start, else its first
    scene's first spawn). Its answer's "test" is what Link starts at: {"scene": its name, "room": its room's name,
    "spawn": n, "entrance": the game's entrance, "added": the spawn added for it or None}"""
    from . import fill, filled  # (the package's, which imports this module's siblings)

    start = len(WARNINGS)
    t0 = time.perf_counter()
    try:
        project = _project(project)
        rt = _runtime(manifest)
        runtime_bps = bytes(runtime_bps)
        base, times = runtime_rom(plain_rom, runtime_bps)
        out, info = fill(base, project, rt, test=test, oot=oot, plain=plain_rom)
        t1 = time.perf_counter()
        patch = romkit.bps_compose(runtime_bps, base, out, info["ranges"])
        out = filled(out, info)
        t2 = time.perf_counter()
    except Exception as e:  # noqa: BLE001 (every failure is the app's to show)
        return _failed(e, start, project if isinstance(project, dict) else None)
    times.update(info["times"])
    times["patch"] = (t2 - t1) * 1000
    times["total"] = (t2 - t0) * 1000
    return {"ok": True, "error": None, "warnings": WARNINGS[start:], "rom": out, "patch": patch,
            "sizes": {"rom": len(out), "patch": len(patch), "runtime_patch": len(runtime_bps), "pool": info["pool"],
                      "files": len(info["files"]), "files_size": info["files_size"],
                      "files_packed": info["files_packed"], "project": info["pool"] + info["files_packed"]},
            "times": times, "test": info["test"], "needs": _needs(info["context"])}
