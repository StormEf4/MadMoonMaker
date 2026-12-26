#!/usr/bin/env python3
"""
Puts the Zelda maker's runtime (maker/README.md) into a throwaway copy of the kit: each part of the runtime
(maker/runtime/parts/<part>.py, in PARTS' order) runs the kit's own commands there (tools/kit.py new-scene, new-actor,
new-module...: every list a new thing needs gets its line), then the runtime's sources (maker/runtime/src/, spec/ and
tools/, the kit's layout) are copied over what those commands started, and each part makes the few edits that are the
runtime's own (its row in the dispatcher, its place flags, the pool last in the ROM layout).

Never run in a checkout you commit from: like the trial build (docs/adding-things.md, "Trying a scene in a real
build"), the runtime is a build of the kit, not a part of it. maker/build-runtime.sh makes the copy, runs this, builds
it and writes maker/out/ (the runtime's ROM, its patch and its manifest).

Usage: apply.py SCRATCH   (SCRATCH: a copy of the kit with its decomp set up, scripts/setup.sh run)
"""

import hashlib
import importlib.util
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

sys.path.insert(0, str(HERE / "parts"))  # (what the parts share is core.py's)

# The runtime's parts, in the order they're put in: the core first (the pool, the scenes, the module every other part
# reads its records through). A part whose file isn't there yet is skipped
PARTS = ["core", "things", "puzzles", "people", "boss", "fights", "creatures", "items", "link", "cutscenes", "models",
         "music", "ocarina"]

# What the runtime's id is a hash of: everything in the copy that decides what the build is (the kit and the runtime)
ID_DIRS = ["src", "spec", "patches", "tools", "assets", "maker/runtime", "scripts"]
ID_SKIP = ("__pycache__", ".pyc")


class ApplyError(Exception):
    pass


class Kit:
    """The throwaway copy, and what a part does to it"""

    def __init__(self, root):
        self.root = Path(root).resolve()
        self.runtime = HERE

    def run(self, *args, cwd=None):
        """A command in the copy (tools/kit.py's and the generators'), stopping at its failure"""
        print("apply:", " ".join(str(a) for a in args), flush=True)
        done = subprocess.run([str(a) for a in args], cwd=cwd or self.root, text=True, capture_output=True)
        if done.returncode != 0:
            raise ApplyError(f"{' '.join(str(a) for a in args)} failed:\n{done.stdout}\n{done.stderr}")
        return done.stdout

    def kit(self, *args):
        """tools/kit.py with these arguments"""
        return self.run(sys.executable, "tools/kit.py", *args)

    def path(self, rel):
        return self.root / rel

    def read(self, rel):
        return self.path(rel).read_text()

    def write(self, rel, text):
        p = self.path(rel)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def edit(self, rel, old, new, count=1):
        """`old` replaced by `new` in a file of the copy: exactly `count` times, or it stops"""
        text = self.read(rel)
        if text.count(old) != count:
            raise ApplyError(f"{rel}: {old[:60]!r}... is there {text.count(old)} times, not {count}")
        self.write(rel, text.replace(old, new))

    def sub(self, rel, pattern, repl, count=1, flags=re.M | re.S):
        """A regular expression's matches replaced: exactly `count` of them, or it stops"""
        text = self.read(rel)
        new, n = re.subn(pattern, repl, text, flags=flags)
        if n != count:
            raise ApplyError(f"{rel}: {pattern!r} matches {n} times, not {count}")
        self.write(rel, new)

    def copy_sources(self):
        """The runtime's own files (src/, spec/, tools/ under maker/runtime/) over the copy's, the same paths"""
        for top in ("src", "spec", "tools"):
            base = self.runtime / top
            if not base.is_dir():
                continue
            for f in sorted(base.rglob("*")):
                if f.is_file() and not any(s in str(f) for s in ID_SKIP):
                    dest = self.root / f.relative_to(self.runtime)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(f, dest)


def runtime_id(root):
    """A 32-bit hash of the copy's sources before the runtime goes in (the kit and maker/runtime): a project is written
    for exactly one build of the runtime"""
    h = hashlib.sha1()
    for top in ID_DIRS:
        base = root / top
        if not base.is_dir():
            continue
        for f in sorted(base.rglob("*")):
            if f.is_file() and not any(s in str(f) for s in ID_SKIP):
                h.update(str(f.relative_to(root)).encode())
                h.update(f.read_bytes())
    return int.from_bytes(h.digest()[:4], "big") or 1


def load_part(name):
    path = HERE / "parts" / f"{name}.py"
    if not path.exists():
        return None
    spec = importlib.util.spec_from_file_location(f"maker_part_{name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    kit = Kit(sys.argv[1])
    if not (kit.root / "decomp" / "include").is_dir():
        sys.exit(f"apply: {kit.root} has no decomp set up (scripts/setup.sh first)")
    if (kit.root / "src/mod_maker.h").exists():
        sys.exit(f"apply: {kit.root} has the runtime in already: start from a fresh copy")
    ident = runtime_id(kit.root)
    parts = [(name, load_part(name)) for name in PARTS]
    parts = [(name, part) for name, part in parts if part is not None]
    try:
        # 1. Each part's kit commands, in order (the lists every new thing needs)
        for name, part in parts:
            print(f"== apply: {name}: the kit's commands", flush=True)
            part.commands(kit)
        # 2. The runtime's sources over what the commands started, and its id
        kit.copy_sources()
        kit.write("src/mod_maker_id.h",
                  "// Written by maker/runtime/apply.py: which build of the runtime this is (a hash of the kit's and the\n"
                  "// runtime's sources), checked against a project's header (mod_maker.h) and named in maker/runtime.json\n"
                  "#ifndef MOD_MAKER_ID_H\n#define MOD_MAKER_ID_H\n\n"
                  f"#define MOD_MAKER_RUNTIME_ID 0x{ident:08X}\n\n#endif\n")
        # 3. Each part's own edits, in order
        for name, part in parts:
            print(f"== apply: {name}: its edits", flush=True)
            part.edits(kit)
        # 4. The parts' play test routes (a part's ROUTE_PARTS, tools/playtest/route_parts/), after the kit's routes
        route_parts = [f for _, part in parts for f in getattr(part, "ROUTE_PARTS", [])]
        if route_parts:
            kit.edit("tools/playtest/route.py", '"routes.py", ',
                     '"routes.py", ' + "".join(f'"{f}", ' for f in route_parts))
    except ApplyError as e:
        sys.exit(f"apply: {e}")
    (kit.root / "maker-runtime-id.txt").write_text(f"0x{ident:08X}\n{' '.join(n for n, _ in parts)}\n")
    print(f"apply: the runtime 0x{ident:08X} ({', '.join(n for n, _ in parts)}) is in {kit.root}")


if __name__ == "__main__":
    main()
