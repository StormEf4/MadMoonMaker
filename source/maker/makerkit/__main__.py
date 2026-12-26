"""
makerkit's command line.

  python3 -m makerkit build PLAIN.z64 PROJECT.json [--runtime runtime.json] [--runtime-bps runtime.bps] -o OUT.bps
          [--rom OUT.z64] [--test SCENE[/ROOM] | --test start] [--oot OOT.z64]
      the one patch a player applies: from their own ROM (Majora's Mask US 1.0) to the project's, made from
      runtime.bps (beside runtime.json unless named) and the project (api.build, what the app's build page calls);
      with --test, a test build for your own play that boots straight into that room (a scene's and a room's name,
      or their places from 0; the scene's first room without one) or the project's start: never share it
  python3 -m makerkit fill RUNTIME.z64 PROJECT.json [--runtime runtime.json] -o OUT.z64 [--bps OUT.bps]
          [--test SCENE[/ROOM] | --test start]
      the project into a copy of the runtime's ROM (and the patch from the runtime's ROM to it)
  python3 -m makerkit smoke RUNTIME.z64 PROJECT.json [--runtime runtime.json] --out DIR
      the smoke test's builds (maker/smoke.sh's: testplay.smoke_plan): every room of every scene with a spawn, in as
      few test builds as the scenes' spawns allow, each written into DIR as build-N.json (the project with the spawns
      it adds) and build-N.z64 (its test build: never share it), and DIR/plan.json (each build's rooms, and the rooms
      it can't check and why)
  python3 -m makerkit check PROJECT.json --runtime runtime.json [--json] [--meter]
      the project checked and written in memory, nothing saved (what the app does on every change): every error and
      warning it has; with --json, {"ok": bool, "diagnostics": [...], "measures": {...}} (makerkit/meter.py), and
      exits 1 when it has an error; with --meter, the meter's table too
  python3 -m makerkit schema --write DIR | --check DIR
      the project file's JSON Schema (makerkit/schema.py) written into DIR (maker/schema/), or checked against it
  python3 -m makerkit info RUNTIME.z64 [--runtime runtime.json]
      which runtime a ROM is, and where its pool is
  python3 -m makerkit rooms PROJECT.json
      the project's scenes translated into the kit's own scenes (makerkit/rooms.py: rooms on a grid, box rooms) and
      checked by the kit's checks, each room's numbers printed; nothing is written

build, fill, smoke and check take --oot, your own ROM of Ocarina of Time (US 1.0), for a project with models of it: a
.bps never has anything of it, and a .z64 they write does (never share one).

runtime.json is the runtime's manifest, beside its ROM in maker/out/ (maker/build-runtime.sh writes both).
"""

import argparse
import json
import sys
from pathlib import Path

from . import MakerError, Runtime, check, fill, filled, patch
from . import api
from . import meter as meterkit
from . import oot as ootkit
from . import rom as romkit


def main():
    p = argparse.ArgumentParser(prog="makerkit", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    f = sub.add_parser("fill")
    f.add_argument("rom")
    f.add_argument("project")
    f.add_argument("--runtime")
    f.add_argument("-o", "--out", required=True)
    f.add_argument("--bps")
    f.add_argument("--test", type=test_arg)
    b = sub.add_parser("build")
    b.add_argument("plain")
    b.add_argument("project")
    b.add_argument("--runtime", required=True)
    b.add_argument("--runtime-bps")
    b.add_argument("-o", "--out", required=True)
    b.add_argument("--rom")
    b.add_argument("--test", type=test_arg)
    sm = sub.add_parser("smoke")
    sm.add_argument("rom")
    sm.add_argument("project")
    sm.add_argument("--runtime")
    sm.add_argument("--out", required=True)
    c = sub.add_parser("check")
    c.add_argument("project")
    c.add_argument("--runtime", required=True)
    c.add_argument("--json", action="store_true")
    c.add_argument("--meter", action="store_true")
    sc = sub.add_parser("schema")
    sc.add_argument("--write")
    sc.add_argument("--check")
    i = sub.add_parser("info")
    i.add_argument("rom")
    i.add_argument("--runtime")
    r = sub.add_parser("rooms")
    r.add_argument("project")
    for command in (f, b, sm, c):
        command.add_argument("--oot")
        command.add_argument("--mm")
    a = p.parse_args()
    if a.command == "schema":
        from . import schema
        docs = schema.documents()
        if a.write:
            Path(a.write).mkdir(parents=True, exist_ok=True)
            for name, text in docs.items():
                (Path(a.write) / name).write_text(text)
            print(f"makerkit: the schema's {len(docs)} files written into {a.write}")
        if a.check:
            stale = [n for n, t in docs.items() if not (Path(a.check) / n).exists() or
                     (Path(a.check) / n).read_text() != t]
            if stale:
                sys.exit(f"makerkit: {a.check} isn't makerkit's schema ({', '.join(stale)}): write it again")
            print(f"makerkit: {a.check} is makerkit's schema")
        return
    try:
        ocarina = ootkit.plain_rom(open(a.oot, "rb").read()) if getattr(a, "oot", None) else None
        plain = open(a.mm, "rb").read() if getattr(a, "mm", None) else None
        if a.command == "rooms":
            rooms_command(json.load(open(a.project)), a.project)
            return
        if a.command == "check":
            rt = Runtime(json.load(open(a.runtime)))
            try:
                project = json.load(open(a.project))
            except ValueError as e:
                project = None
                result = {"ok": False, "measures": {}, "diagnostics": [
                    {"level": "error", "code": "json", "path": "", "message": f"the project isn't JSON ({e})"}]}
            if project is not None:
                result = check(project, rt, oot=ocarina)
            if a.json:
                print(json.dumps({k: result[k] for k in ("ok", "diagnostics", "measures")}, indent=1))
                sys.exit(0 if result["ok"] else 1)
            show(result["diagnostics"])
            if a.meter:
                print(meterkit.table(result["measures"]))
            if not result["ok"]:
                sys.exit(f"makerkit: {a.project}: {len([d for d in result['diagnostics'] if d['level'] == 'error'])} "
                         "errors")
            ctx = result["context"]
            print(f"makerkit: {a.project} is fine: a pool of {len(ctx.pool_bytes)} bytes, {len(ctx.text.names)} "
                  f"messages, {sum(len(r) for _, r in ctx.tables.values())} records")
            return
        if a.command == "build":
            bps = a.runtime_bps or str(Path(a.runtime).with_name("runtime.bps"))
            res = api.build(open(a.plain, "rb").read(), open(bps, "rb").read(), json.load(open(a.project)),
                            json.load(open(a.runtime)), test=a.test, oot=ocarina)
            if not res["ok"]:
                e = MakerError(res["error"])
                e.diagnostics = res["diagnostics"]
                raise e
            open(a.out, "wb").write(res["patch"])
            if a.rom:
                open(a.rom, "wb").write(res["rom"])
            n, t = res["sizes"], res["times"]
            print(f"makerkit: {a.project}: the patch from the plain ROM, {n['patch']} bytes (runtime.bps "
                  f"{n['runtime_patch']}); the project {n['project']} bytes in the ROM (a pool of {n['pool']}, "
                  f"{n['files']} scene and room files, {n['files_size']} bytes, {n['files_packed']} compressed); "
                  + ", ".join(f"{k} {v:.0f} ms" for k, v in t.items()))
            said_test(res["test"])
            return
        rom = open(a.rom, "rb").read()
        manifest = a.runtime or str(Path(a.rom).with_name("runtime.json"))
        rt = Runtime(json.load(open(manifest)))
        if a.command == "info":
            t = romkit.find_table(rom)
            print(f"runtime 0x{t['runtime']:08X} (format {t['format']}), its pool's file at VROM 0x{t['pool_vrom']:X}; "
                  f"manifest {manifest}: runtime 0x{rt.id:08X}, parts {', '.join(rt.parts)}")
            return
        if a.command == "smoke":
            smoke_command(rom, a.rom, json.load(open(a.project)), a.project, rt, Path(a.out), ocarina, plain)
            return
        out, info = fill(rom, json.load(open(a.project)), rt, test=a.test, oot=ocarina, plain=plain)
        open(a.out, "wb").write(filled(out, info))
        ctx = info["context"]
        print(f"makerkit: {a.project}: a pool of {info['pool']} bytes at 0x{info['pool_at']:X}, "
              f"{len(info['files'])} files ({info['files_size']} bytes, {info['files_packed']} in the ROM), "
              f"{len(ctx.scenes)} scenes, {len(ctx.text.names)} messages, "
              f"{sum(len(r) for _, r in ctx.tables.values())} records, in {info['ms']:.0f} ms")
        said_test(info["test"])
        if a.bps:
            data = patch(rom, out, info["ranges"])
            open(a.bps, "wb").write(data)
            print(f"makerkit: the patch from the runtime: {len(data)} bytes")
    except MakerError as e:
        show(e.diagnostics)
        sys.exit(f"makerkit: {e}" if not e.diagnostics else f"makerkit: {a.project}: "
                 f"{len([d for d in e.diagnostics if d['level'] == 'error'])} errors")


def smoke_command(rom, rom_path, project, path, rt, out, ocarina=None, plain=None):
    """The smoke test's builds written (testplay.smoke_plan), and its plan"""
    from . import testplay
    plan = testplay.smoke_plan(project, rt)
    out.mkdir(parents=True, exist_ok=True)
    for old in list(out.glob("build-*.json")) + list(out.glob("build-*.z64")):
        old.unlink()
    builds = []
    for k, b in enumerate(plan["builds"]):
        written = out / f"build-{k}.json"
        written.write_text(json.dumps(b["project"], indent=1) + "\n")
        data, info = fill(rom, b["project"], rt, test=b["test"], oot=ocarina, plain=plain)
        (out / f"build-{k}.z64").write_bytes(filled(data, info))
        builds.append({"project": str(written), "rom": str(out / f"build-{k}.z64"), "test": b["test"],
                       "entrance": info["test"]["entrance"], "rooms": b["rooms"]})
        print(f"makerkit: smoke build {k}: {len(b['rooms'])} rooms "
              f"({sum(1 for r in b['rooms'] if r['added'])} with a spawn added), it boots into "
              f"{b['test']['scene']}/{b['test']['room']}: {out / f'build-{k}.z64'} (a TEST build: never share it)")
    for u in plan["unchecked"]:
        print(f"makerkit: {u['scene']}/{u['room']} can't be checked: {u['why']}")
    (out / "plan.json").write_text(json.dumps({"project": str(path), "name": project.get("name"), "runtime": rom_path,
                                               "builds": builds, "unchecked": plan["unchecked"]}, indent=1) + "\n")


def test_arg(text):
    """--test's: "start" ({"start": true}), or SCENE[/ROOM] (each a name, or a number: its place from 0)"""
    if text == "start":
        return {"start": True}
    scene, _, room = text.partition("/")
    if not scene:
        raise argparse.ArgumentTypeError("--test is SCENE[/ROOM] or start")

    def ref(v):
        return int(v) if v.isdigit() else v
    out = {"scene": ref(scene)}
    if room:
        out["room"] = ref(room)
    return out


def said_test(test):
    """A test build's start, said"""
    if test is None:
        return
    added = f", a spawn added for the test at {test['added'].get('cell') or test['added'].get('pos')}" \
        if test["added"] else ""
    print(f"makerkit: a TEST build (never share it): it boots into scene {test['scene']!r}, room {test['room']!r}, at "
          f"spawn {test['spawn']}{added} (entrance 0x{test['entrance']:04X})")


def show(diagnostics):
    """Every problem, as makerkit has always said them: its warnings, then its errors"""
    for d in diagnostics:
        if d["level"] == "warning":
            print(f"makerkit: warning: {d['message']}", file=sys.stderr)
    for d in diagnostics:
        if d["level"] == "error":
            print(f"makerkit: {d['message']}", file=sys.stderr)


def rooms_command(project, path):
    """makerkit rooms: each scene of the project translated and checked (rooms.translate), and its rooms' numbers. The
    scenes alone: a thing of a part's is left out (the whole project, written, is makerkit check's)"""
    from . import rooms

    def put(tr, room, item, where):
        return rooms.put_actor(tr, room, item, where) if item.get("kind") == "actor" else []

    for desc in project.get("scenes") or []:
        t = rooms.translate(desc, put=put)
        print(f"makerkit: {path}: scene {t.name!r}, {len(t.rooms)} rooms, {len(t.ways)} ways, {len(t.spawns)} spawns: "
              "the kit's checks pass")
        for m in t.measure():
            print(f"  {m['room']}: its model {m['model_vertices']} vertices, {m['model_triangles']} triangles; its "
                  f"collision {m['collision_polys']} polygons, {m['collision_vertices']} vertices; {m['places']} "
                  f"actor{'s' * (m['places'] != 1)}, {m['objects']} object{'s' * (m['objects'] != 1)} of its own")


if __name__ == "__main__":
    main()
