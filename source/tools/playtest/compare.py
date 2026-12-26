#!/usr/bin/env python3
"""
Two play-test runs compared, trace by trace (docs/adding-things.md, "Moving something onto the kit"): the numbers a
step's trace kept each game frame (route.py's Runner.tracing, --trace STEP: the camera, the screen's fill, the main
music, the distortion and quake requests, Link's cutscene action), keyed by the game's own frame count. A move of a
site onto the kit is proven by a before and an after that match. A fill that draws nothing (off, or at alpha 0) is
one off fill, whatever colour its registers kept (drawn).

For each trace in both runs, it prints the first key where any value differs by more than the tolerance, with both
values, and how many keys differ; a trace only one run has; and the steps whose frames differ. Numbers only.

The runs must be comparable: the same route and steps, the core's interrupt jitter off in both (--no-jitter) or seeded
alike, the same CPU. A different seed is not a comparison: it's refused.

Usage: tools/playtest/compare.py A/playtest.json B/playtest.json [--tol 0.5] [--trace LABEL]
Exit: 0 identical, 1 different, 2 unreadable or not comparable.
"""

import argparse
import json
import sys
from pathlib import Path


def expand(runs):
    """A trace's run-length entries ([first key, last key, values]) as {key: values}: each value held from its first
    key to its last"""
    out = {}
    for first, last, values in runs:
        for key in range(int(first), int(last) + 1):
            out[key] = values
    return out


def run_length(samples):
    """[(key, values)...] in order, stored as Runner.sample_traces stores them"""
    runs = []
    for key, values in samples:
        if runs and runs[-1][2] == values and key >= runs[-1][1]:
            runs[-1][1] = key
        elif not (runs and runs[-1][1] == key and runs[-1][2] == values):
            runs.append([key, key, values])
    return runs


def drawn(values):
    """A trace's values as what they show: a screen fill that draws nothing (off, or on at alpha 0) is the same off fill
    whatever colour its registers still hold (a fill put off by hand keeps its last colour, the kit's off has none)"""
    if isinstance(values, dict) and isinstance(values.get("fill"), list) and len(values["fill"]) == 5:
        on, alpha = values["fill"][0], values["fill"][4]
        if not on or not alpha:
            return dict(values, fill=[0, 0, 0, 0, 0])
    return values


def differs(a, b, tol):
    """Whether two traced values differ by more than `tol` (numbers; lists and dicts element by element)"""
    if isinstance(a, bool) or isinstance(b, bool):
        return a != b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) > tol
    if isinstance(a, list) and isinstance(b, list):
        return len(a) != len(b) or any(differs(x, y, tol) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a) != set(b) or any(differs(a[k], b[k], tol) for k in a)
    return a != b


def which(a, b, tol):
    """The names of a trace's values that differ"""
    if isinstance(a, dict) and isinstance(b, dict):
        return [k for k in sorted(set(a) | set(b)) if k not in a or k not in b or differs(a[k], b[k], tol)]
    return []


def comparable(a, b):
    """None, or why two reports can't be compared"""
    ea, eb = a.get("emulator") or {}, b.get("emulator") or {}
    if a.get("route") != b.get("route"):
        return f"different routes ({a.get('route')}, {b.get('route')})"
    if a.get("only") != b.get("only"):
        return f"different steps (--only {a.get('only')!r}, {b.get('only')!r})"
    if ea.get("cpu", "dynarec") != eb.get("cpu", "dynarec"):
        return f"different CPUs ({ea.get('cpu')}, {eb.get('cpu')})"
    if ea.get("jitter") is not eb.get("jitter"):
        return "the interrupt jitter on in one and off in the other"
    if ea.get("jitter") is not False and (ea.get("seed") is None or ea.get("seed") != eb.get("seed")):
        return (f"different seeds ({ea.get('seed')}, {eb.get('seed')}): run both with --no-jitter, or with one "
                f"--seed")
    return None


def compare(a, b, tol=0.5, only_label=None, out=print):
    """0 identical, 1 different (what's printed says where), 2 not comparable"""
    why = comparable(a, b)
    if why:
        out(f"compare: not comparable: {why}")
        return 2
    ta, tb = a.get("traces") or {}, b.get("traces") or {}
    labels = sorted(set(ta) | set(tb))
    if only_label is not None:
        labels = [l for l in labels if l == only_label]
        if not labels:
            out(f"compare: no trace {only_label!r} in either run")
            return 2
    if not labels and only_label is None:
        out("compare: neither run has a trace (run each with --trace STEP)")
    different = False
    for label in labels:
        if label not in ta or label not in tb:
            out(f"trace {label}: only in {'the first' if label in ta else 'the second'} run")
            different = True
            continue
        xa = {k: drawn(v) for k, v in expand(ta[label]).items()}
        xb = {k: drawn(v) for k, v in expand(tb[label]).items()}
        keys = sorted(set(xa) | set(xb))
        bad = [k for k in keys if k not in xa or k not in xb or differs(xa[k], xb[k], tol)]
        if not bad:
            out(f"trace {label}: identical, {len(keys)} game frames (keys {keys[0]} to {keys[-1]})" if keys else
                f"trace {label}: identical, empty")
            continue
        different = True
        k = bad[0]
        if k not in xa or k not in xb:
            out(f"trace {label}: first different at key {k}: only the {'first' if k in xa else 'second'} run has it "
                f"(keys {min(xa, default=None)} to {max(xa, default=None)} against {min(xb, default=None)} to "
                f"{max(xb, default=None)}); {len(bad)} of {len(keys)} keys differ")
        else:
            names = which(xa[k], xb[k], tol)
            shown = ", ".join(f"{n}: {xa[k].get(n)} against {xb[k].get(n)}" for n in names) if names else \
                f"{xa[k]} against {xb[k]}"
            out(f"trace {label}: first different at key {k}: {shown}; {len(bad)} of {len(keys)} keys differ")
    sa = {s["name"]: s for s in a.get("steps", [])}
    sb = {s["name"]: s for s in b.get("steps", [])}
    for name in [n for n in sa if n in sb]:
        if sa[name]["frames"] != sb[name]["frames"] or sa[name]["result"] != sb[name]["result"]:
            out(f"step {name}: {sa[name]['result']} in {sa[name]['frames']} frames against {sb[name]['result']} in "
                f"{sb[name]['frames']}")
            different = True
    for name in set(sa) ^ set(sb):
        out(f"step {name}: only in {'the first' if name in sa else 'the second'} run")
        different = True
    out("compare: " + ("different" if different else "identical"))
    return 1 if different else 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("a")
    p.add_argument("b")
    p.add_argument("--tol", type=float, default=0.5, help="how far two numbers may be apart and still match")
    p.add_argument("--trace", help="only this trace (its label: the step's name for --trace STEP)")
    args = p.parse_args()
    try:
        a = json.loads(Path(args.a).read_text())
        b = json.loads(Path(args.b).read_text())
    except (OSError, ValueError) as e:
        print(f"compare: a report can't be read ({e})")
        sys.exit(2)
    sys.exit(compare(a, b, args.tol, args.trace))


if __name__ == "__main__":
    main()
