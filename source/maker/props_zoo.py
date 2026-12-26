#!/usr/bin/env python3
"""
A room for each of the game's own things (makerkit/parts/props.py) in each kind, size and colour it comes in, as
projects for the smoke test, which puts Link in every room and lets it run (maker/README.md, "The game's own things"):

    python3 maker/props_zoo.py DIR [PROP ...]      DIR/zoo0.json, zoo1.json...: every prop, or those named
    maker/smoke.sh DIR/*.json                      played (alone: it's the emulator)

Only names and numbers are in them, nothing of a ROM.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from makerkit.parts import props  # noqa: E402

ROOMS, SCENES = 32, 2  # A scene's rooms, and a project's scenes here (each has a spawn a room: one build a project)


def kinds(row):
    """What's said of a prop in each of its rooms: each variant, then each other size, colour, way along its path"""
    out = [{"variant": v} for v in row.get("variant", [])] or [{}]
    first = dict(out[0], **({"path": [[1, 4]] if row.get("straight") else [[1, 2], [1, 3]]} if "path" in row else {}))
    out = [dict(o, **{k: v for k, v in first.items() if k == "path"}) for o in out]
    out += [dict(first, **{k: v}) for k in ("size", "colour") for v in row.get(k, [])[1:]]
    if row.get("path") == "free":
        out.append({k: v for k, v in first.items() if k != "path"})
    if row.get("flags", {}).get("appears_on") == "free":  # (there from the start)
        out.append(dict(first, appears_on=None))
    return out + [dict(first, **{k: True}) for k in ("round", "breaks") if row.get(k)]


def room(name, row, said, flag):
    """Its room, Link looking at it; the flag it waits on set by a rule as he comes in"""
    wall, water, puts = row.get("wall"), row.get("water"), []
    item = {"kind": "prop", "prop": name, "cell": [3, 0 if wall else 4], "yaw": 0, **said}
    if wall:
        item["on"] = "wall"
    for key, need in row.get("flags", {}).items():
        if key in said:
            del item[key]
            continue
        only = need[1] if isinstance(need, list) else item.get("variant")
        if only == item.get("variant") and (need != "free" or key in ("sets", "moves_on", "appears_on")):
            item[key] = flag
            if key in ("moves_on", "appears_on"):
                puts = [{"kind": "event", "cell": [0, 0], "when": {"inside": [-9000, -9000, 9000, 9000]},
                         "then": {"set": {"switch": flag}}}]
    middle = "aa" + "w" * 5 + "a" if water else "a" * 8
    return {"cell": 100, "height": 160 if "hangs" in row else 400, "put": [item] + puts,
            "cells": ["a" * 8] + [middle] * 4 + ["a" * 8] * 2, "legend": {"a": 0, "w": {"floor": -80, "water": -10}}}


def scenes(names):
    table = props.table()
    for field in (False, True):
        todo = [(name, k, said) for name in names if (table[name].get("keep") == "field") == field
                for k, said in enumerate(kinds(table[name]))]
        for n in range(0, len(todo), ROOMS):
            rooms, spawns = [], []
            for at, (name, k, said) in enumerate(todo[n:n + ROOMS]):
                row, r = table[name], f"{name}_{k}"
                rooms.append({"name": r, "at": [at % 6 * 1200, at // 6 * 1200], **room(name, row, said, at + 1)})
                spawns.append({"room": r, "cell": [4, 2 if row.get("wall") else 6], "yaw": 180, "mode": "stand"})
            yield {"name": f"{'field' if field else 'dungeon'}{n // ROOMS}", "kind": "normal" if field else "dungeon",
                   "outdoor": field, "music": "NA_BGM_CAVERN", "rooms": rooms, "doors": [], "spawns": spawns}


def main(out, *names):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    every = list(scenes(names or list(props.PROPS)))
    for n in range(0, len(every), SCENES):
        some = every[n:n + SCENES]
        path = out / f"zoo{n // SCENES}.json"
        path.write_text(json.dumps({"format": "maker-2", "name": f"Things {n // SCENES + 1}",
                                    "start": {"scene": some[0]["name"], "spawn": 0}, "scenes": some}))
        print(path, sum(len(s["rooms"]) for s in some), "rooms")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(*sys.argv[1:])
