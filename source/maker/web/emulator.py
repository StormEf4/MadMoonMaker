#!/usr/bin/env python3
"""
The browser emulator, vendored (maker/FINISH.md, part 2; maker/web/editor/README.md, "Test-play"): EmulatorJS and its
N64 core, mupen64plus_next, fetched from the npm registry at their pinned versions, each tarball checked against its
pinned SHA-512 (the registry's dist.integrity) and kept in a cache (maker/web/.cache/, git-ignored), then written into
the page's folder as emulator/:

    emulator/play.html, host.js        the host page (maker/web/emulator/): EmulatorJS for one ROM, given by postMessage
    emulator/data/                     EmulatorJS's own: loader.js, src/, emulator.css, compression/,
                                       localization/en-US.json; cores/ the core's mupen64plus_next-wasm.data and
                                       -legacy-wasm.data (7z archives of mupen64plus_next_libretro.{js,wasm}, as the
                                       package has them) and its report, reports/mupen64plus_next.json
    emulator/EmulatorJS-LICENSE.txt    GPL-3.0, the package's
    emulator/mupen64plus_next-LICENSE.txt
                                       GPL-2.0, the core's own license.txt, read out of its archive
    emulator/SOURCES.md                the versions, where they came from, their sources, and our one change

Our one change: no update check. EmulatorJS's constructor fetches cdn.emulatorjs.org's version.json when it runs on
localhost or in debug; the line that calls it is taken out of data/src/emulator.js (it's checked to be there once, as
it's written in 4.2.3). Nothing else of theirs is changed, and nothing of it is committed: the cache and the page's
folder are both git-ignored.

    python3 maker/web/emulator.py [--dist maker/web/dist] [--cache maker/web/.cache]

writes DIST/emulator/ from nothing (make-page.py calls write() for every page it makes). Standard library only.
"""

import argparse
import base64
import hashlib
import io
import json
import lzma
import shutil
import struct
import sys
import tarfile
import urllib.request
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE = HERE / ".cache"
REGISTRY = "https://registry.npmjs.org/"

# (npm name, version, the registry's dist.integrity, its source, its license)
EMULATORJS = ("@emulatorjs/emulatorjs", "4.2.3",
              "sha512-7z3qaA4LwyurhuGvdMUDF9xJpEbxC3SNy9+E9tSaOsRo8FCS2QXam/0k/lc9kqHWRFIlLKWahNjPAStyL0rFnw==",
              "https://github.com/EmulatorJS/EmulatorJS", "GPL-3.0")
CORE = ("@emulatorjs/core-mupen64plus_next", "4.2.3",
        "sha512-HnnEXbOEpYxD7f2wUJQLxWUpEB0bT2kC56u5s7PLyj/xNI5ckQKka5+ay1QhU2fOv2BuPRwjjhlzmVJmk5e3hw==",
        "https://github.com/EmulatorJS/mupen64plus-libretro-nx", "GPL-2.0")
CORE_NAME = "mupen64plus_next"
CORE_FILES = (f"{CORE_NAME}-wasm.data", f"{CORE_NAME}-legacy-wasm.data")  # (WebGL 2, and without it)

# What EmulatorJS's data/ the host page needs (FINISH.md): every file under these, and these files
DATA_DIRS = ("src", "compression")
DATA_FILES = ("loader.js", "emulator.css", "localization/en-US.json")

# Our one change (SOURCES.md says it): the constructor's update check, a fetch of cdn.emulatorjs.org
UPDATE_CHECK = ('        if (this.debug || (window.location && ["localhost", "127.0.0.1"].includes(location.hostname))) '
                'this.checkForUpdates();\n')
NO_UPDATE_CHECK = ("        // (MadMoonMaker: no update check, which fetched cdn.emulatorjs.org's version.json: "
                   "maker/web/emulator.py)\n")


class EmulatorError(Exception):
    pass


def need(ok, why):
    if not ok:
        raise EmulatorError(why)


def tarball_url(name, version):
    return f"{REGISTRY}{name}/-/{name.split('/')[-1]}-{version}.tgz"


def integrity(data):
    return "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode()


def fetch(pkg, cache=CACHE, say=print):
    """A package's tarball: the cache's when it's there and checks, else the registry's, checked and kept"""
    name, version, pinned = pkg[:3]
    f = Path(cache) / f"{name.replace('@', '').replace('/', '-')}-{version}.tgz"
    if f.is_file():
        data = f.read_bytes()
        if integrity(data) == pinned:
            return data
        say(f"emulator: {f} isn't {name}@{version} as pinned: fetched again")
        f.unlink()
    url = tarball_url(name, version)
    try:
        with urllib.request.urlopen(url, timeout=120) as r:
            data = r.read()
    except OSError as e:
        raise EmulatorError(f"{name}@{version} couldn't be fetched from {url} ({e}), and the cache ({cache}) hasn't "
                            "got it") from e
    got = integrity(data)
    need(got == pinned, f"{url} isn't {name}@{version} as pinned: its SHA-512 is {got}, not {pinned}")
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".part")
    tmp.write_bytes(data)
    tmp.replace(f)
    say(f"emulator: fetched {name}@{version} ({len(data)} bytes, its SHA-512 as pinned) into {f.parent}")
    return data


def members(tgz):
    """{path under package/: its bytes} of an npm tarball (regular files only, every path checked)"""
    out = {}
    with tarfile.open(fileobj=io.BytesIO(tgz), mode="r:gz") as t:
        for m in t.getmembers():
            if not m.isfile():
                continue
            parts = m.name.split("/")
            need(parts[0] == "package" and len(parts) > 1 and not any(p in ("", ".", "..") for p in parts[1:]),
                 f"the tarball has a file outside its package/: {m.name!r}")
            out["/".join(parts[1:])] = t.extractfile(m).read()
    return out


# A 7z archive read, as far as the core's need it (a header encoded or not; folders of copy, LZMA or LZMA2 coders,
# chained by their bind pairs; substreams; names): the core's license.txt is read out of its archive, and its files
# checked to be there. EmulatorJS's own compression/extract7z.js unpacks the archives in the page.

class _Reader:
    def __init__(self, data):
        self.d, self.i = data, 0

    def byte(self):
        need(self.i < len(self.d), "7z: the header ends early")
        self.i += 1
        return self.d[self.i - 1]

    def bytes(self, n):
        need(self.i + n <= len(self.d), "7z: the header ends early")
        self.i += n
        return self.d[self.i - n:self.i]

    def num(self):
        """7z's number: the first byte's leading ones say how many bytes follow (little-endian)"""
        first = self.byte()
        mask = 0x80
        value = 0
        for i in range(8):
            if not first & mask:
                return value | ((first & (mask - 1)) << (8 * i))
            value |= self.byte() << (8 * i)
            mask >>= 1
        return value

    def bits(self, n):
        out, mask, b = [], 0, 0
        for _ in range(n):
            if not mask:
                b, mask = self.byte(), 0x80
            out.append(bool(b & mask))
            mask >>= 1
        return out

    def digests(self, n):
        defined = [True] * n if self.byte() else self.bits(n)
        return [struct.unpack("<I", self.bytes(4))[0] if d else None for d in defined]


def _folder(r):
    coders, ins, outs = [], 0, 0
    for _ in range(r.num()):
        flag = r.byte()
        need(not flag & 0x80, "7z: a coder with alternative methods")
        cid = bytes(r.bytes(flag & 0x0F))
        nin, nout = (r.num(), r.num()) if flag & 0x10 else (1, 1)
        props = bytes(r.bytes(r.num())) if flag & 0x20 else b""
        coders.append({"id": cid, "in": ins, "nin": nin, "out": outs, "nout": nout, "props": props})
        ins += nin
        outs += nout
    binds = [(r.num(), r.num()) for _ in range(outs - 1)]
    npacked = ins - len(binds)
    if npacked == 1:
        packed = [next(i for i in range(ins) if i not in {b[0] for b in binds})]
    else:
        packed = [r.num() for _ in range(npacked)]
    return {"coders": coders, "binds": binds, "packed": packed, "outs": outs}


def _streams(r):
    """StreamsInfo: {"pack_pos", "pack_sizes", "folders" (each with its unpack sizes), "substreams" [(folder, size,
    crc)]}"""
    info = {"pack_pos": 0, "pack_sizes": [], "folders": [], "substreams": None}
    t = r.byte()
    if t == 0x06:  # PackInfo
        info["pack_pos"] = r.num()
        n = r.num()
        t = r.byte()
        while t:
            if t == 0x09:
                info["pack_sizes"] = [r.num() for _ in range(n)]
            elif t == 0x0A:
                r.digests(n)
            else:
                raise EmulatorError(f"7z: PackInfo's property {t}")
            t = r.byte()
        t = r.byte()
    if t == 0x07:  # UnPackInfo
        need(r.byte() == 0x0B, "7z: UnPackInfo without its folders")
        n = r.num()
        need(r.byte() == 0, "7z: folders kept elsewhere")
        info["folders"] = [_folder(r) for _ in range(n)]
        need(r.byte() == 0x0C, "7z: folders without their sizes")
        for f in info["folders"]:
            f["sizes"] = [r.num() for _ in range(f["outs"])]
            f["crc"] = None
        t = r.byte()
        if t == 0x0A:
            for f, c in zip(info["folders"], r.digests(n)):
                f["crc"] = c
            t = r.byte()
        need(t == 0, "7z: UnPackInfo's end")
        t = r.byte()
    folders = info["folders"]
    for f in folders:  # (the folder's size: its out stream that no bind pair takes)
        f["size"] = f["sizes"][next(o for o in range(f["outs"]) if o not in {b[1] for b in f["binds"]})]
    counts = [1] * len(folders)
    sizes = None
    crcs = []
    if t == 0x08:  # SubStreamsInfo
        t = r.byte()
        if t == 0x0D:
            counts = [r.num() for _ in folders]
            t = r.byte()
        if t == 0x09:
            sizes = []
            for f, n in zip(folders, counts):
                if not n:
                    continue
                part = [r.num() for _ in range(n - 1)]
                sizes.append(part + [f["size"] - sum(part)])
            t = r.byte()
        if t == 0x0A:
            unknown = sum(n for f, n in zip(folders, counts) if not (n == 1 and f["crc"] is not None))
            crcs = r.digests(unknown)
            t = r.byte()
        need(t == 0, "7z: SubStreamsInfo's end")
        t = r.byte()
    need(t == 0, "7z: StreamsInfo's end")
    if sizes is None:
        need(all(n <= 1 for n in counts), "7z: substreams without their sizes")
        sizes = [[f["size"]] for f, n in zip(folders, counts) if n]
    subs, k = [], 0
    for fi, (f, n) in enumerate(zip(folders, counts)):
        if not n:
            continue
        for s in sizes.pop(0):
            if n == 1 and f["crc"] is not None:
                crc = f["crc"]
            else:
                crc = crcs[k] if k < len(crcs) else None
                k += 1
            subs.append((fi, s, crc))
    info["substreams"] = subs
    return info


def _decode(coder, data, size):
    cid, props = coder["id"], coder["props"]
    if cid == b"\x00":
        return data[:size]
    if cid == b"\x03\x01\x01":  # LZMA
        need(len(props) == 5, "7z: LZMA's properties")
        d = props[0]
        filt = {"id": lzma.FILTER_LZMA1, "lc": d % 9, "lp": d // 9 % 5, "pb": d // 45,
                "dict_size": struct.unpack("<I", props[1:5])[0]}
    elif cid == b"\x21":  # LZMA2
        need(len(props) == 1 and props[0] <= 40, "7z: LZMA2's properties")
        p = props[0]
        filt = {"id": lzma.FILTER_LZMA2, "dict_size": 0xFFFFFFFF if p == 40 else (2 | (p & 1)) << (p // 2 + 11)}
    else:
        raise EmulatorError(f"7z: a coder this reader doesn't know ({cid.hex()})")
    out = lzma.LZMADecompressor(format=lzma.FORMAT_RAW, filters=[filt]).decompress(data, max_length=size)
    need(len(out) == size, f"7z: a stream unpacked to {len(out)} bytes, not {size}")
    return out


def _unpack(archive, info, fi):
    """A folder's output: its coders run from its packed streams, along its bind pairs"""
    f = info["folders"][fi]
    first = sum(len(x["packed"]) for x in info["folders"][:fi])
    at = 32 + info["pack_pos"] + sum(info["pack_sizes"][:first])
    packed = {}
    for k, i in enumerate(f["packed"]):
        n = info["pack_sizes"][first + k]
        packed[i] = archive[at:at + n]
        at += n

    def stream(out):
        c = next(c for c in f["coders"] if c["out"] <= out < c["out"] + c["nout"])
        need(c["nin"] == 1 and c["nout"] == 1, "7z: a coder of several streams")
        i = c["in"]
        data = packed[i] if i in packed else stream(next(b[1] for b in f["binds"] if b[0] == i))
        return _decode(c, bytes(data), f["sizes"][out])

    out = stream(next(o for o in range(f["outs"]) if o not in {b[1] for b in f["binds"]}))
    need(f["crc"] is None or zlib.crc32(out) == f["crc"], "7z: a folder's CRC doesn't match")
    return out


def seven_zip(archive):
    """{name: bytes} of a 7z archive's files"""
    need(archive[:6] == b"7z\xbc\xaf\x27\x1c", "not a 7z archive")
    start = archive[12:32]
    need(zlib.crc32(start) == struct.unpack_from("<I", archive, 8)[0], "7z: the start header's CRC doesn't match")
    off, size, crc = struct.unpack("<QQI", start)
    head = archive[32 + off:32 + off + size]
    need(len(head) == size and zlib.crc32(head) == crc, "7z: the header's CRC doesn't match")
    r = _Reader(head)
    t = r.byte()
    while t == 0x17:  # an encoded header: the header packed as a folder of its own
        info = _streams(r)
        r = _Reader(_unpack(archive, info, 0))
        t = r.byte()
    need(t == 0x01, "7z: no header")
    t = r.byte()
    if t == 0x02:  # ArchiveProperties
        while r.byte():
            r.bytes(r.num())
        t = r.byte()
    need(t != 0x03, "7z: additional streams")
    main = {"folders": [], "substreams": []}
    if t == 0x04:
        main = _streams(r)
        t = r.byte()
    names, empty = [], []
    if t == 0x05:
        n = r.num()
        empty = [False] * n
        while True:
            p = r.num()
            if not p:
                break
            data = bytes(r.bytes(r.num()))
            if p == 0x0E:
                empty = _Reader(data).bits(n)
            elif p == 0x11:
                need(data[0] == 0, "7z: names kept elsewhere")
                names = data[1:].decode("utf-16-le").split("\0")[:n]
        t = r.byte()
    need(t == 0, "7z: the header's end")
    files, outs, subs = {}, {}, iter(main["substreams"])
    offsets = {}
    for name, is_empty in zip(names, empty):
        if is_empty:
            continue
        fi, size, crc = next(subs)
        if fi not in outs:
            outs[fi] = _unpack(archive, main, fi)
            offsets[fi] = 0
        data = outs[fi][offsets[fi]:offsets[fi] + size]
        offsets[fi] += size
        need(crc is None or zlib.crc32(data) == crc, f"7z: {name}'s CRC doesn't match")
        files[name] = data
    return files


def sources_md(ejs, core, inside, report):
    def row(pkg):
        name, version, pinned, source, license_ = pkg
        return (f"- **{name}@{version}** ({license_}), from {tarball_url(name, version)}, its SHA-512 "
                f"(the registry's `dist.integrity`) `{pinned}`. Source: {source}")
    built = json.loads(inside.get("build.json", b"{}") or b"{}")
    return f"""# The emulator: where it came from

MadMoonMaker's test-play runs its game in the browser with EmulatorJS and the mupen64plus_next core, written into
this folder by `maker/web/emulator.py` from the npm registry's packages at these versions, each checked against its
pinned SHA-512 before anything of it is used:

{row(ejs)}
{row(core)}

EmulatorJS is a frontend for RetroArch in the browser; its N64 core is mupen64plus-next (libretro), built for the web
by EmulatorJS (https://github.com/EmulatorJS/build). In `data/cores/`, `{CORE_FILES[0]}` and `{CORE_FILES[1]}` are the
package's own 7z archives of the core ({', '.join(sorted(inside))}; the core's version {built.get('version', '?')},
built {report.get('buildStart', '?')}), unpacked in the page by EmulatorJS's `compression/extract7z.js`.

## Licenses

- EmulatorJS: GPL-3.0, `EmulatorJS-LICENSE.txt` (the package's LICENSE).
- mupen64plus-next: GPL-2.0, `mupen64plus_next-LICENSE.txt` (the core's own `license.txt`, from its archive).

Their sources are the repositories above, at the tags of these versions.

## Our change

One: **no update check.** EmulatorJS's constructor (`data/src/emulator.js`) calls `checkForUpdates()` when it runs on
localhost or in debug, a fetch of `https://cdn.emulatorjs.org/stable/data/version.json`; that line is taken out, so the
emulator fetches nothing outside this folder. The line taken out:

    {UPDATE_CHECK.strip()}

Nothing else of EmulatorJS or the core is changed. `play.html` and `host.js` are MadMoonMaker's own (the host page:
EmulatorJS for one ROM, given by `postMessage`).
"""


def write(dest, cache=CACHE, say=print):
    """DEST (a folder, written from nothing): the host page, EmulatorJS's data/ with its core, their licenses and
    SOURCES.md"""
    dest = Path(dest)
    ejs = members(fetch(EMULATORJS, cache, say))
    core = members(fetch(CORE, cache, say))
    shutil.rmtree(dest, ignore_errors=True)
    data = dest / "data"
    files = {}
    for path, b in ejs.items():
        if not path.startswith("data/"):
            continue
        rel = path[len("data/"):]
        if rel in DATA_FILES or rel.split("/")[0] in DATA_DIRS:
            files[rel] = b
    for want in DATA_FILES + ("src/emulator.js", "compression/extract7z.js"):
        need(want in files, f"{EMULATORJS[0]}@{EMULATORJS[1]} has no data/{want}")
    src = files["src/emulator.js"].decode("utf-8")
    need(src.count(UPDATE_CHECK) == 1, f"data/src/emulator.js's update check isn't written as in {EMULATORJS[1]}: "
                                       "emulator.py's change can't be made")
    files["src/emulator.js"] = src.replace(UPDATE_CHECK, NO_UPDATE_CHECK).encode("utf-8")
    need("this.checkForUpdates()" not in files["src/emulator.js"].decode("utf-8"), "the update check is still called")
    for name in CORE_FILES + (f"reports/{CORE_NAME}.json",):
        need(name in core, f"{CORE[0]}@{CORE[1]} has no {name}")
        files["cores/" + name] = core[name]
    inside = seven_zip(core[CORE_FILES[0]])
    for name in (f"{CORE_NAME}_libretro.js", f"{CORE_NAME}_libretro.wasm", "license.txt"):
        need(name in inside, f"{CORE_FILES[0]} has no {name}")
    need(sorted(seven_zip(core[CORE_FILES[1]])) == sorted(inside), f"{CORE_FILES[1]} hasn't the same files")
    for rel, b in sorted(files.items()):
        f = data / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b)
    need("LICENSE" in ejs, f"{EMULATORJS[0]} has no LICENSE")
    (dest / "EmulatorJS-LICENSE.txt").write_bytes(ejs["LICENSE"])
    (dest / "mupen64plus_next-LICENSE.txt").write_bytes(inside["license.txt"])
    report = json.loads(core[f"reports/{CORE_NAME}.json"])
    (dest / "SOURCES.md").write_text(sources_md(EMULATORJS, CORE, {k: v for k, v in inside.items()}, report))
    for f in sorted((HERE / "emulator").iterdir()):
        if f.is_file() and not f.name.startswith("."):
            shutil.copyfile(f, dest / f.name)
    need((dest / "play.html").is_file() and (dest / "host.js").is_file(), "maker/web/emulator/ has no host page")
    size = sum(f.stat().st_size for f in dest.rglob("*") if f.is_file())
    return {"files": sum(1 for f in dest.rglob("*") if f.is_file()), "bytes": size,
            "versions": {EMULATORJS[0]: EMULATORJS[1], CORE[0]: CORE[1]}}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--dist", default=str(HERE / "dist"), help="the page's folder: DIST/emulator/ is written")
    p.add_argument("--cache", default=str(CACHE), help="where the checked tarballs are kept")
    a = p.parse_args()
    try:
        r = write(Path(a.dist) / "emulator", Path(a.cache))
    except EmulatorError as e:
        sys.exit(f"emulator: {e}")
    print(f"emulator: {Path(a.dist) / 'emulator'}: EmulatorJS {EMULATORJS[1]} and {CORE_NAME} {CORE[1]}, "
          f"{r['files']} files, {r['bytes'] // 1024} KB")


if __name__ == "__main__":
    main()
