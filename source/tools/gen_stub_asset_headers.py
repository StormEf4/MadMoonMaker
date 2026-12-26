#!/usr/bin/env python3
"""
Generate *stub* asset headers from the decomp's asset XMLs.

The real asset headers are produced by `make assets`, which needs a copy of the
game ROM. These stubs only declare the symbols (with plausible types) so the
host-compiler syntax check in tools/syntax_check.sh can run without a ROM.
They are never used to build the actual ROM. A texture of the game's a mod object includes (a lifted look) gets a
zero-filled .inc.c of its size (lifted_textures).

With --compare, the stand-ins are compared with the real headers extracted from the ROM, where both are there (see
compare() below): scripts/check.sh runs it when decomp/extracted/n64-us/assets exists.

Usage: gen_stub_asset_headers.py <decomp_dir> <out_dir>
       gen_stub_asset_headers.py --compare <decomp_dir> <stub_dir>
"""

import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

SIMPLE_TYPES = {
    "DList": ("Gfx", True),
    "Texture": ("u64", True),
    "Animation": ("AnimationHeader", False),
    "PlayerAnimation": ("PlayerAnimationHeader", False),
    "TextureAnimation": ("AnimatedMaterial", True),
    "Collision": ("CollisionHeader", False),
    "Blob": ("u8", True),
    "Mtx": ("Mtx", False),
    "LimbTable": ("void*", True),
    "KeyFrameSkel": ("KeyFrameSkeleton", False),
    "KeyFrameAnimation": ("KeyFrameAnimation", False),
    "CurveAnimation": ("u8", True),
}

LIMB_TYPES = {
    "Standard": "StandardLimb",
    "LOD": "LodLimb",
    "Skin": "SkinLimb",
    "Curve": "u8",
}

ARRAY_TYPES = {
    "Vtx": "Vtx",
    "CollisionPoly": "CollisionPoly",
    "Vector": "Vec3s",
    "Scalar": "s16",
    "Pointer": "void*",
}


def stub_for_file(file_elem):
    decls = []
    limbs = []
    skeletons = []
    # The limbs listed since the last skeleton: the next skeleton's, in order (as the real header's enum has them,
    # whatever their names: object_osn's two right-arm limbs have no LIMB_ in theirs)
    pending = []

    for elem in file_elem:
        tag = elem.tag
        name = elem.get("Name")
        if name is None:
            continue

        if tag == "KeyFrameSkel" and elem.get("LimbType") == "Flex":
            decls.append(f"extern KeyFrameFlexSkeleton {name};")
        elif tag in SIMPLE_TYPES:
            ctype, is_array = SIMPLE_TYPES[tag]
            decls.append(f"extern {ctype} {name}{'[]' if is_array else ''};")
        elif tag == "Limb":
            decls.append(f"extern {LIMB_TYPES.get(elem.get('Type'), 'u8')} {name};")
            if elem.get("EnumName"):
                limbs.append(elem.get("EnumName"))
                pending.append(elem.get("EnumName"))
        elif tag == "Skeleton":
            ctype = "FlexSkeletonHeader" if elem.get("Type") == "Flex" else "SkeletonHeader"
            decls.append(f"extern {ctype} {name};")
            if elem.get("EnumName"):
                skeletons.append((elem, pending))
            pending = []
        elif tag == "Array":
            child = next(iter(elem), None)
            ctype = ARRAY_TYPES.get(child.tag if child is not None else "", "u8")
            decls.append(f"extern {ctype} {name}[];")
        else:
            decls.append(f"extern u8 {name}[];")

    enums = []
    for skel, own in skeletons:
        none_name = skel.get("LimbNone")
        max_name = skel.get("LimbMax")
        prefix = none_name[: -len("NONE")] if none_name.endswith("NONE") else none_name
        # Its own limbs (listed before it) when they're its by name, else every limb of the file named as its are
        mine = own if own and all(l.startswith(prefix.split("_LIMB_")[0]) for l in own) else \
            [l for l in limbs if l.startswith(prefix)]
        members = [none_name] + [l for l in mine if l not in (none_name, max_name)]
        members.append(max_name)
        body = ",\n".join(f"    {m}" for m in dict.fromkeys(members))
        enums.append(f"typedef enum {skel.get('EnumName')} {{\n{body}\n}} {skel.get('EnumName')};")

    return enums, decls


# --compare: the stand-ins against the real headers (extracted from the ROM), in the lax direction only. With a ROM
# extracted the real headers come first in every include path (-Iextracted/n64-us before -I.mod_stub_assets), so a
# stand-in is used only without one (CI's Check): one that has a name the real header lacks, an enum member of another
# value, or a declaration of another type would pass there and fail only in the ROM's build. (A stricter one fails CI's
# Check at once.) Only the names the mod's files and the kit's templates use are compared.
DECL = re.compile(r"^\s*extern\s+([\w\s\*]+?)\s*\b(\w+)\s*((?:\[[^\]]*\])*)\s*;", re.M)
DEFINE = re.compile(r"^\s*#\s*define\s+(\w+)", re.M)
ENUM = re.compile(r"typedef\s+enum\s+\w*\s*\{(.*?)\}\s*\w+\s*;", re.S)
INCLUDE = re.compile(r'#\s*include\s+"(assets/[^"]+\.h)"')
TYPEDEF = re.compile(r"^\s*typedef\s+(\w+)\s+(\w+)\s*;", re.M)


def header_names(text):
    """name: ("decl", type) / ("define", None) / ("enum", value)"""
    text = re.sub(r"/\*.*?\*/|//[^\n]*", " ", text, flags=re.S)
    names = {}
    for m in DECL.finditer(text):
        names[m.group(2)] = ("decl", " ".join(m.group(1).split()) + ("[]" if m.group(3) else ""))
    for m in DEFINE.finditer(text):
        names[m.group(1)] = ("define", None)
    for m in ENUM.finditer(text):
        value = -1
        for member in m.group(1).split(","):
            member = member.strip()
            if not member:
                continue
            name, _, expr = member.partition("=")
            value = int(expr.strip(), 0) if expr.strip() else value + 1
            names[name.strip()] = ("enum", value)
    return names


def compare(decomp, stubs, mod):
    typedefs = {}
    for h in (decomp / "include").rglob("*.h"):
        for m in TYPEDEF.finditer(h.read_text(errors="replace")):
            typedefs[m.group(2)] = m.group(1)

    def resolve(ctype):
        base, seen = ctype.split("[")[0].replace("*", " * ").split(), set()
        out = []
        for word in base:
            while word in typedefs and word not in seen:
                seen.add(word)
                word = typedefs[word]
            out.append(word)
        return " ".join(out).replace(" *", "*") + ("[]" if "[" in ctype else "")

    sources = [f for f in list((mod / "src").rglob("*.[ch]")) + list((mod / "tools/templates").glob("*.in"))]
    used, headers = set(), set()
    for f in sources:
        text = f.read_text(errors="replace")
        headers |= set(INCLUDE.findall(text))
        used |= set(re.findall(r"\b[A-Za-z_]\w*\b", text))
    errors, compared = [], 0
    for h in sorted(headers):
        real, stub = decomp / "extracted/n64-us" / h, stubs / h
        if not real.exists() or not stub.exists():
            continue  # one the mod makes itself, or the build's: not an extracted asset's
        r, s = header_names(real.read_text(errors="replace")), header_names(stub.read_text(errors="replace"))
        for name in sorted(used & set(s)):
            kind, value = s[name]
            if kind == "define" and name.endswith("_H"):
                continue  # the include guard
            compared += 1
            if name not in r:
                errors.append(f"{h}: {name} is in the stand-in but not the real header")
            elif r[name][0] != kind:
                errors.append(f"{h}: {name} is a {kind} in the stand-in, a {r[name][0]} in the real header")
            elif kind == "enum" and r[name][1] != value:
                errors.append(f"{h}: {name} is {value} in the stand-in, {r[name][1]} in the real header")
            elif kind == "decl" and resolve(r[name][1]) != resolve(value):
                errors.append(f"{h}: {name} is {value} in the stand-in, {r[name][1]} in the real header")
    for e in errors:
        print(f"error: {e} (tools/gen_stub_asset_headers.py writes the stand-ins)", file=sys.stderr)
    if errors:
        sys.exit(1)
    print(f"== {compared} names in {sum(1 for h in headers if (decomp / 'extracted/n64-us' / h).exists())} headers, "
          "the same in the stand-ins as in the real headers")


def main():
    if sys.argv[1] == "--compare":
        compare(Path(sys.argv[2]), Path(sys.argv[3]), Path(__file__).resolve().parent.parent)
        return
    decomp = Path(sys.argv[1])
    out = Path(sys.argv[2])
    xml_root = decomp / "assets" / "xml"
    write_empty_extracted_headers(out)
    textures = {}

    for xml_path in xml_root.rglob("*.xml"):
        rel = xml_path.relative_to(xml_root)
        if rel.parts[0] in ("audio", "scenes"):
            continue
        try:
            root = ET.fromstring(xml_path.read_text(encoding="utf-8-sig"))
        except ET.ParseError:
            continue

        for file_elem in root.iter("File"):
            file_name = file_elem.get("OutName") or file_elem.get("Name")
            if rel.parts[0] == "archives":
                # assets/archives/<xml name>/<file name without .unarchive>.h
                file_name = file_name.replace(".unarchive", "")
                header = out / "assets" / "archives" / xml_path.stem / f"{file_name}.h"
            else:
                header = out / "assets" / rel.parent / file_name / f"{file_name}.h"
            header.parent.mkdir(parents=True, exist_ok=True)
            guard = re.sub(r"[^A-Z0-9]", "_", f"STUB_{rel.parent}_{file_name}_H".upper())
            if rel.parts[0] == "objects":
                for tex in file_elem.iter("Texture"):
                    out_name = tex.get("OutName") or tex.get("Name")
                    textures[f"assets/objects/{file_name}/{out_name}.{tex.get('Format', '').lower()}.inc.c"] = tex
            enums, decls = stub_for_file(file_elem)
            header.write_text(
                f"#ifndef {guard}\n#define {guard}\n\n"
                '#include "ultra64.h"\n#include "z64.h"\n\n'
                + "\n\n".join(enums)
                + "\n\n"
                + "\n".join(decls)
                + "\n\n#endif\n"
            )
            if rel.parts[0] == "overlays":
                # Some actors #include their overlay's extracted data as a .c file (it defines what the .h declares);
                # for a compile check the declarations are enough
                header.with_suffix(".c").write_text(f'#include "{header.name}"\n')
    lifted_textures(textures, out, Path(__file__).resolve().parent.parent)


# A texture's bits a texel, by its XML format (an object's texture included by a lifted look: lifted_textures below)
TEXEL_BITS = {"rgba32": 32, "rgba16": 16, "ia16": 16, "ci8": 8, "i8": 8, "ia8": 8, "ci4": 4, "i4": 4, "ia4": 4}
LIFTED = re.compile(r'^\s*#\s*include\s+"(assets/objects/[^"]+\.inc\.c)"', re.M)


def lifted_textures(textures, out, mod):
    """A zero-filled stand-in for each of the game's object textures a file of the mod's includes (a look lifted from
    the game's own at build time, never its bytes in the repo: tools/check_objects.py), its size the XML's, so the
    ROM-less check compiles it. With a ROM built, the build's own (build/n64-us, first in the include path) is used"""
    for f in (mod / "src").rglob("*.c"):
        for inc in LIFTED.findall(f.read_text(errors="replace")):
            tex = textures.get(inc)
            if tex is None:
                sys.exit(f"error: {f.relative_to(mod)} includes {inc}, which no object's XML names as a texture "
                         "(assets/xml/objects/: its OutName and Format)")
            fmt = tex.get("Format", "").lower()
            if fmt not in TEXEL_BITS:
                sys.exit(f"error: {inc}: no texel size for the format {fmt!r}")
            size = int(tex.get("Width")) * int(tex.get("Height")) * TEXEL_BITS[fmt] // 8
            words = (size + 7) // 8
            path = out / inc
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("".join("0x0000000000000000,\n" for _ in range(words)))


def write_empty_extracted_headers(out):
    # Headers normally produced by `make setup`/`make assets` from the ROM that
    # only contain data tables; empty files are enough for a syntax check.
    for rel in ("text/message_data.h", "text/message_data_staff.h"):
        path = out / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("")


if __name__ == "__main__":
    main()
