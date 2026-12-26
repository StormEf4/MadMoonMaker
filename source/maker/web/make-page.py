#!/usr/bin/env python3
"""
The build page's folder (maker/README.md, "The build page"): the page (maker/web/build.html, as build.html: the site's
front page, index.html, is make-site.py's), makerkit as one file (makerkit.zip, its modules as they are, unpacked by
the page into Pyodide's files, with the kit's modules it imports: kit_modules), runtime.bps and runtime.json from the
runtime's out folder, oot_models.json (Ocarina of Time's models as makerkit lists them: names and numbers, for the
editor's picker), oot_lists.json (its songs, floors and walls, and item pictures, the same: names, numbers and mean
colours) and fighters.json (the ready-made bosses and creatures, the game's own boss fights and what Link can begin
with), the sample projects (samples/, samples.json), and the app's name and version (version.json, its one place).
Nothing from a ROM goes in: runtime.bps is the patch from the player's own ROM, runtime.json the runtime's numbers and
names, the kit's modules its source.

And the editor (maker/web/editor/README.md) beside it, in editor/: the editor's folder as it is (read from the folder,
never listed by hand), and the project's format (maker/schema/) as editor/schema/. The editor shares the page's
makerkit.zip, runtime files and samples (../ from it).

And the emulator in emulator/ (maker/web/emulator.py: EmulatorJS and its N64 core, fetched at their pinned versions and
checked, with the host page the editor's Play and the player's page play in: maker/web/editor/README.md,
"Test-play"), and the player's page in play/ (maker/web/play/: a dungeon's .bps put on the player's own ROM, played or
saved; maker/README.md, "The player's page").

    python3 maker/web/make-page.py [--out maker/out] [--dist maker/web/dist]

The folder is written again from nothing each time; maker/web/dist/ (the default) is git-ignored, so it's never
committed. Serve it with any static server (python3 -m http.server --directory maker/web/dist).
"""

import argparse
import ast
import json
import shutil
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import emulator  # noqa: E402 (maker/web/emulator.py: the browser emulator, fetched, checked and written)
MAKER = HERE.parent
TOOLS = MAKER.parent / "tools"
STAMP = (2026, 1, 1, 0, 0, 0)  # every file's time in the bundle: the same sources make the same bundle


def _imports(path):
    """What a module may import, anywhere in it (in a function too): a module as its path from where it's looked for
    ("scenekit", "romio/pack", with "romio/__init__"), one of its own package's under its folder in tools/"""
    names = set()
    own = path.parent.relative_to(TOOLS).as_posix() + "/" if path.parent != TOOLS and TOOLS in path.parents else ""
    for node in ast.walk(ast.parse(path.read_text(), str(path))):
        if isinstance(node, ast.Import):
            names |= {a.name.replace(".", "/") for a in node.names}
        elif isinstance(node, ast.ImportFrom) and (node.level == 0 or own and node.level == 1):
            start = (own if node.level else "") + (node.module or "").replace(".", "/")
            names |= {start} | {f"{start.rstrip('/')}/{a.name}" for a in node.names}
    return names | {f"{n.split('/')[0]}/__init__" for n in names if "/" in n}


def kit_modules():
    """The kit's modules makerkit needs (tools/<name>.py, or a package's, tools/romio/pack.py as "romio/pack"), read
    from the imports: each one a module of makerkit's imports, and each one those import, to the end. An import inside
    a function counts, so a module the page may need is never left out (rooms.py takes modelkit, scenekit and texkit;
    scenekit's scene_files binkit; ootpack.py fillkit and the packer)"""
    found, todo = set(), sorted((MAKER / "makerkit").rglob("*.py"))
    while todo:
        for name in sorted(_imports(todo.pop())):
            if name not in found and (TOOLS / f"{name}.py").is_file():
                found.add(name)
                todo.append(TOOLS / f"{name}.py")
    return sorted(found)


def bundle(dest):
    """makerkit's modules (makerkit/**/*.py, and its data: makerkit/*.json) as one zip, its paths from maker/ (makerkit/__init__.py...), and the
    kit's modules it imports at its top (scenekit.py...), where makerkit finds them first"""
    files = [(f.relative_to(MAKER).as_posix(), f) for f in sorted((MAKER / "makerkit").rglob("*.py")) +
             sorted((MAKER / "makerkit").glob("*.json"))]
    files += [(f"{name}.py", TOOLS / f"{name}.py") for name in kit_modules()]
    with zipfile.ZipFile(dest, "w") as z:
        for name, f in files:
            info = zipfile.ZipInfo(name, date_time=STAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, f.read_bytes())


def editor(dest):
    """The editor's folder as it is (but for caches and hidden files), and maker/schema/ as its schema/"""
    shutil.copytree(HERE / "editor", dest, ignore=shutil.ignore_patterns(".*", "__pycache__", "node_modules"))
    if (dest / "schema").exists():
        sys.exit(f"make-page: the editor's folder has a schema/ of its own; the format is maker/schema/")
    shutil.copytree(MAKER / "schema", dest / "schema", ignore=shutil.ignore_patterns(".*", "__pycache__"))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", default=str(MAKER / "out"), help="the runtime's out folder (runtime.bps, runtime.json)")
    p.add_argument("--dist", default=str(HERE / "dist"), help="the page's folder, written from nothing")
    a = p.parse_args()
    out, dist = Path(a.out), Path(a.dist)
    for name in ("runtime.bps", "runtime.json"):
        if not (out / name).is_file():
            sys.exit(f"make-page: no {out / name}: build the runtime first (maker/build-runtime.sh --out {out})")
    if dist.resolve() in (MAKER.resolve(), HERE.resolve(), Path.home().resolve()) or (dist / ".git").exists():
        sys.exit(f"make-page: {dist} isn't a folder of its own to write the page into")
    shutil.rmtree(dist, ignore_errors=True)
    (dist / "samples").mkdir(parents=True)
    shutil.copyfile(HERE / "build.html", dist / "build.html")
    shutil.copyfile(HERE / "version.json", dist / "version.json")
    bundle(dist / "makerkit.zip")
    for name in ("runtime.bps", "runtime.json"):
        shutil.copyfile(out / name, dist / name)
    shutil.copyfile(MAKER / "makerkit" / "oot_models.json", dist / "oot_models.json")
    sys.path.insert(0, str(MAKER))
    from makerkit import game_textures, oot_icons, oot_songs  # (what of the games' is in the editor's lists: names, numbers)
    from makerkit import fights  # (the game's own boss fights, the same)
    from makerkit.parts import fight, link  # (what fights, and what Link can begin with)
    (dist / "oot_lists.json").write_text(json.dumps({**oot_songs.songs(), "textures": game_textures.textures(None),
                                                      "icons": oot_icons.icons(None)}) + "\n")
    (dist / "fighters.json").write_text(json.dumps({**fight.book(), "fights": fights.table(),
                                                    "link": link.tables(None)}) + "\n")
    editor(dist / "editor")
    emulator.write(dist / "emulator")  # (the emulator, and the host page: editor/README.md, "Test-play")
    shutil.copytree(HERE / "play", dist / "play", ignore=shutil.ignore_patterns(".*"))  # (the player's page)
    samples = []
    for f in sorted((MAKER / "projects").glob("*.json")):
        shutil.copyfile(f, dist / "samples" / f.name)
        samples.append({"file": f.name, "name": json.loads(f.read_text()).get("name") or f.stem})
    (dist / "samples.json").write_text(json.dumps(samples, indent=1) + "\n")
    runtime = json.loads((out / "runtime.json").read_text())["id"]
    print(f"make-page: {dist}: the page (build.html), makerkit.zip ({(dist / 'makerkit.zip').stat().st_size} bytes, with the "
          f"kit's {', '.join(kit_modules())}), runtime {runtime}'s patch and manifest, {len(samples)} samples; the "
          f"editor ({sum(1 for f in (dist / 'editor').rglob('*') if f.is_file())} files, editor/index.html); the "
          f"emulator ({emulator.EMULATORJS[0]} {emulator.EMULATORJS[1]}, {emulator.CORE[0]} {emulator.CORE[1]}, "
          f"emulator/play.html); the player's page (play/index.html)")


if __name__ == "__main__":
    main()
