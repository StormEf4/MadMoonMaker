#!/usr/bin/env python3
"""
The objects a changed header leaves stale, taken away so that make compiles them again. The decomp's Makefile compiles a
C file again when the C file changes, but knows nothing of the headers it includes (IDO writes no dependency files), so
an edit to a vanilla header, or to a file of the mod's a vanilla file includes, would leave the old object in the ROM
with nothing to say so. scripts/build.sh runs this before make: what every C file includes, and what that includes in
turn, is read from the files; a header whose content isn't what it was at the last build (RECORD, in the build's folder)
takes the objects of every file that includes it with it. With no record yet (a checkout built before this was here),
a header newer than an object is taken for a changed one.

Usage: tools/stale_objects.py DECOMP [--version n64-us] [--dry]
  --dry   only names them: nothing's removed, and nothing recorded
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

RECORD = "mod_headers.json"
INCLUDE = re.compile(rb'^[ \t]*#[ \t]*include[ \t]*[<"]([^>"\n]+)[>"]', re.M)
NAMED = 12  # How many a run names at most


class Includes:
    """What the decomp's C files include, found as its compiler looks for it: beside the file, then in its -I folders"""

    def __init__(self, decomp, version):
        self.decomp = Path(decomp)
        self.folders = [self.decomp / d for d in ("include", "include/libc", "src", f"build/{version}", ".",
                                                  f"extracted/{version}")]
        self.direct = {}
        self.closed = {}
        self.there = {}

    def is_file(self, path):
        if path not in self.there:
            self.there[path] = path.is_file()
        return self.there[path]

    def of(self, path):
        """The files `path` includes itself (one that isn't there, such as a stand-in's, is left out)"""
        if path not in self.direct:
            found = []
            for name in INCLUDE.findall(path.read_bytes()):
                name = name.decode("utf-8", "replace")
                for folder in [path.parent] + self.folders:
                    if self.is_file(folder / name):
                        found.append((folder / name).resolve())
                        break
            self.direct[path] = found
        return self.direct[path]

    def all_of(self, path):
        """Every file `path` includes, and theirs"""
        if path not in self.closed:
            seen, todo = set(), [path]
            while todo:
                for one in self.of(todo.pop()):
                    if one not in seen:
                        seen.add(one)
                        todo.append(one)
            self.closed[path] = seen
        return self.closed[path]


def stale(decomp, version="n64-us"):
    """([(object, the changed files its C file includes)], {a header: its hash} as they are now)"""
    decomp = Path(decomp).resolve()
    build = decomp / "build" / version
    record = build / RECORD
    was = json.loads(record.read_text()) if record.is_file() else None
    includes, now, times, found = Includes(decomp, version), {}, {}, []
    name = lambda path: str(path.relative_to(decomp) if path.is_relative_to(decomp) else path)  # noqa: E731
    for source in sorted((decomp / "src").rglob("*.c")):
        headers = includes.all_of(source)
        for header in headers - now.keys():
            now[header] = hashlib.sha1(header.read_bytes()).hexdigest()
            times[header] = header.stat().st_mtime_ns
        obj = (build / source.relative_to(decomp)).with_suffix(".o")
        if not obj.is_file():
            continue
        if was is None:
            at = obj.stat().st_mtime_ns
            changed = [name(h) for h in headers if times[h] > at]
        else:
            changed = [name(h) for h in headers if was.get(name(h)) != now[h]]
        if changed:
            found.append((obj, sorted(changed)))
    return found, {name(h): value for h, value in now.items()}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("decomp")
    p.add_argument("--version", default="n64-us")
    p.add_argument("--dry", action="store_true")
    args = p.parse_args()
    build = Path(args.decomp).resolve() / "build" / args.version
    found, now = stale(args.decomp, args.version)
    headers = sorted({name for _, changed in found for name in changed})
    if found:
        print(f"{len(found)} object{'s' if len(found) > 1 else ''} to compile again, for "
              f"{len(headers)} changed file{'s' if len(headers) > 1 else ''} they include: "
              + ", ".join(headers[:NAMED]) + (", ..." if len(headers) > NAMED else ""))
    if args.dry:
        for obj, changed in found:
            print(f"  {obj.relative_to(build)}: {', '.join(changed[:4])}{', ...' if len(changed) > 4 else ''}")
        return 0
    for obj, _ in found:
        obj.unlink()
    build.mkdir(parents=True, exist_ok=True)
    (build / RECORD).write_text(json.dumps(now, indent=0, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
