#!/usr/bin/env python3
"""
The game's skeletons the mod draws (tools/objkit.py; docs/how-it-works.md, "Adding or changing a transformation"):
what the compiler can't see, since a skeleton's header is only an extern to it.

Without a ROM (the decomp's asset XMLs are there without one):
- every SkelAnime_Init*(..., &gXSkel, ...) in the mod's overlays names a skeleton of an asset header its file includes
  (or its own header does), of the kind its call wants (SkelAnime_InitFlex a Flex one, SkelAnime_Init a Normal one), and
  a LIMB_MAX it passes is that skeleton's.

With the user's extracted ROM (skipped with a line without it), each skeleton's limbCount read from its file:
- a call's skeleton's LIMB_MAX in the ROM-less stand-in headers (tools/gen_stub_asset_headers.py's enum, which CI's
  Check compiles with) is its limbCount + 1, so a stand-in can't hide a short joint table.

Usage: check_game_objects.py <mod dir> <decomp dir> [<stand-in headers dir>]
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import objkit  # noqa: E402
import scenekit  # noqa: E402

CALL = re.compile(r"\b(SkelAnime_Init(?:Flex)?)\s*\(([^;]*?)\)\s*;", re.S)
CALL_KINDS = {"SkelAnime_InitFlex": "Flex", "SkelAnime_Init": "Normal"}
INCLUDE = re.compile(r'#\s*include\s+"assets/objects/(\w+)/\w+\.h"')
LOCAL = re.compile(r'#\s*include\s+"(\w+\.h)"')


def strip(text):
    return re.sub(r"/\*.*?\*/|//[^\n]*", " ", text, flags=re.S)


def main():
    mod, decomp = Path(sys.argv[1]), Path(sys.argv[2])
    stubs = Path(sys.argv[3]) if len(sys.argv) > 3 else None
    errors = []

    def err(where, msg):
        errors.append(f"{where}: {msg}")

    files = objkit.xml_files(decomp)
    objects = scenekit.object_files(decomp)

    def skeleton(file, name):
        return next((s for s in objkit.skeletons(files[file]) if s["name"] == name), None) if file in files else None

    # The overlays' own SkelAnime_Init* calls on a named skeleton
    calls = []  # (where, file, skeleton name, LIMB_MAX passed or None)
    sites = 0
    for c in sorted((mod / "src/overlays").rglob("*.c")):
        text = strip(c.read_text())
        own = c.with_suffix(".h")
        headers = text + (strip(own.read_text()) if own.exists() and LOCAL.search(text) else "")
        included = set(INCLUDE.findall(headers))
        for m in CALL.finditer(text):
            args = [a.strip() for a in m.group(2).split(",")]
            if len(args) < 3 or not re.fullmatch(r"&\s*\w+", args[2]):
                continue  # a skeleton the code chooses (the skeleton kit's ModSkel)
            name = args[2].lstrip("&").strip()
            where = f"{c.relative_to(mod)}, {m.group(1)}(..., &{name}, ...)"
            sites += 1
            file = next((f for f in sorted(included) if skeleton(f, name) is not None), None)
            if file is None:
                err(where, "names no skeleton of the asset headers its file includes ("
                           + (", ".join(sorted(included)) or "none") + ")")
                continue
            s = skeleton(file, name)
            if s["type"] != CALL_KINDS[m.group(1)]:
                err(where, f"a {s['type']} skeleton in its XML: {m.group(1)} wants a {CALL_KINDS[m.group(1)]} one")
            limb_max = next((a for a in args[3:] if re.fullmatch(r"\w+_LIMB_MAX", a)), None)
            if limb_max is not None and s["limb_max"] is not None and limb_max != s["limb_max"]:
                err(where, f"passes {limb_max}, but its skeleton's is {s['limb_max']}")
            calls.append((where, file, name, s["limb_max"]))

    # With the ROM: limb counts
    base = scenekit.baserom(decomp)
    counted = 0
    if base is None:
        print(f"== the game's skeletons' limb counts: skipped (no extracted ROM, {scenekit.BASEROM}); "
              f"{sites} calls checked by name and kind")
    else:
        for where, file, name, limb_max in calls:
            d = objkit.data(decomp, file)
            limbs = next((s["limbs"] for s in objkit.skeletons(files[file], d) if s["name"] == name), None)
            if d is None or limbs is None:
                err(where, f"{file} isn't in your extracted ROM ({scenekit.BASEROM}) or too short for its header")
                continue
            stub = stubs / "assets/objects" / file / f"{file}.h" if stubs is not None else None
            if limb_max is not None and stub is not None and stub.exists():
                value = objkit.limb_enum_max(stub.read_text(), limb_max)
                if value != limbs + 1:
                    err(where, f"{limb_max} is {value} in the stand-in header ({stub.name}, "
                               f"tools/gen_stub_asset_headers.py), but the skeleton has {limbs} limbs and the root")
                    continue
            counted += 1
        print(f"== the game's skeletons the mod draws: {sites} calls by name and kind, {counted} limb counts read from "
              "your ROM fit their joint tables")
    for e in errors:
        print(f"error: {e}", file=sys.stderr)
    if errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
