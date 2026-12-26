#!/usr/bin/env python3
"""
The player's manual (docs/guide/) keeps up with the mod: every change the player meets is in it, where it belongs
(docs/adding-things.md, "The player's manual"; the markers are tools/manualkit.py's). It fails when:

- a line of the mod's lists of things the player meets (the pouch items, quests, songs, blades, developer tools, the
  gathering's gifts, what squashed people drop, the scenes of the mod's own) or a boss of the mod's has no entry;
- an entry names something that isn't there, or doesn't say its side (pre, post or both);
- a feature section of README.md has no entry that follows it, or has changed since its entry was last checked against
  it (its readme marker's sum): update the entry, then `tools/kit.py manual --stamp`;
- a stub the kit filed (a todo marker) isn't written yet;
- a slot the kit files new entries at is missing or doubled;
- a picture or art the booklet page can't draw is named (tools/booklet.py), or the page doesn't build;
- the notes of a song Link isn't taught by anyone (the Prelude of Light) are written anywhere in it. Never printed here.

With --commits FROM TO (CI, on every push: the pushed commits) it checks the commits instead: each one that changes
something the player can meet (manualkit.PLAYER_PATHS: the game's code and data, the mod's lists, models, textures and
sounds, the README) changes the manual (docs/guide/) too, or says why the player meets nothing new in a line of its
message of its own, "Manual: ..." (a refactor, a fix that changes nothing seen, a check). A commit is held to it once
its line has the rule (its parent has this file); merges, and commits of a line from before it, are left alone.

Usage: tools/check_manual.py [mod dir]
       tools/check_manual.py --commits FROM TO
"""

import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import manualkit  # noqa: E402


def untaught_notes(mod):
    """The notes of each song nobody teaches (its line not MODSONG_KNOWN, no teaching text of its own)"""
    songs = (mod / "src/mod_songs.def").read_text()
    header = (mod / "src/mod_song.h").read_text() if (mod / "src/mod_song.h").exists() else ""
    out = {}
    for song, notes, learned in re.findall(r'^MOD_SONG\(\s*(\w+),\s*"[^"]*",\s*"([^"]*)",\s*\w+,\s*(\w+)', songs,
                                           re.M):
        taught = f"MOD_SONG_TEXT_{song[len('MOD_SONG_'):]}" in header
        if learned != "MODSONG_KNOWN" and not taught:
            out[song] = notes
    return out


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, cwd=manualkit.MOD)


def check_commits(start, end):
    """Each commit of start..end (or of end alone, when start is no commit here: a new branch) that changes what the
    player meets changes the manual too, or says why not"""
    zero = not start or set(start) == {"0"} or git("cat-file", "-e", f"{start}^{{commit}}").returncode != 0
    span = [end] if zero else [f"{start}..{end}"]
    listed = git("rev-list", "--no-merges", *span)
    if listed.returncode != 0:
        sys.exit(f"check_manual: can't list the commits {' '.join(span)}: {listed.stderr.strip()}")
    shas = listed.stdout.split()
    # Whether each one's parent has the rule, asked of git at once (a new branch lists the whole history)
    asked = subprocess.run(["git", "cat-file", "--batch-check"], cwd=manualkit.MOD, capture_output=True, text=True,
                           input="".join(f"{sha}^:tools/check_manual.py\n" for sha in shas))
    ruled = [sha for sha, answer in zip(shas, asked.stdout.splitlines()) if not answer.endswith(" missing")]
    errors = []
    for sha in ruled:
        files = git("diff-tree", "--no-commit-id", "--name-only", "-r", sha).stdout.split()
        player = [f for f in files if f.startswith(manualkit.PLAYER_PATHS)]
        manual = [f for f in files if f.startswith(manualkit.MANUAL_PATHS)]
        message = git("log", "-1", "--format=%B", sha).stdout
        if player and not manual and not manualkit.MANUAL_LINE.search(message):
            subject = message.splitlines()[0] if message else ""
            errors.append(f"{sha[:7]} \"{subject[:70]}\" changes what the player meets ({', '.join(player[:3])}"
                          f"{'...' if len(player) > 3 else ''}) but not the player's manual (docs/guide/), and its "
                          "message has no \"Manual: ...\" line saying why the player meets nothing new")
    if errors:
        for e in errors:
            print("check_manual: " + e, file=sys.stderr)
        sys.exit(f"check_manual: {len(errors)} commit(s) left the player's manual behind: update its entries (and "
                 "amend, or add a commit that does), or say why with a \"Manual: ...\" line (docs/adding-things.md, "
                 "\"The player's manual\")")
    print(f"check_manual: {len(ruled)} commit(s) under the rule, each with the manual updated or a reason")


def main():
    # The manual is a mod's own choice: with no docs/guide/ there's none to keep in step (a mod starts one by writing
    # its chapters there: docs/adding-things.md, "The player's manual")
    if not manualkit.GUIDE.is_dir():
        print("== no player's manual (docs/guide/): nothing to check")
        return
    if len(sys.argv) > 1 and sys.argv[1] == "--commits":
        if len(sys.argv) != 4:
            sys.exit("usage: tools/check_manual.py --commits FROM TO")
        check_commits(sys.argv[2], sys.argv[3])
        return
    mod = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else manualkit.MOD
    errors = []
    marks = manualkit.markers()
    entries = {}
    for name, line, kind, rest in marks:
        where = f"docs/guide/{name}:{line}"
        if kind in manualkit.ENTRY_KINDS:
            if not rest:
                errors.append(f"{where}: a {kind} marker names nothing")
                continue
            side = manualkit.attrs(rest).get("side")
            if side not in manualkit.SIDES:
                errors.append(f"{where}: {kind} {rest[0]} says no side (side=pre, post or both: the part of the "
                              "adventure it belongs to)")
            entries.setdefault((kind, rest[0]), []).append(where)

    # Every thing of the lists has an entry, and every entry's thing is there
    listed = {(k, key): src for k, key, src in manualkit.covered()}
    for (kind, key), src in listed.items():
        if (kind, key) not in entries:
            errors.append(f"{key} ({src}) has no entry in the player's manual: write one where it belongs "
                          f"(<!-- manual: {kind} {key} side=... --> over its heading; tools/kit.py manual --add "
                          f"{kind} {key} --side ... --manual PLACE files a stub)")
    for (kind, key), wheres in entries.items():
        if kind in ("feature",):
            continue
        if kind == "actor":
            if not manualkit.actor_exists(key):
                errors.append(f"{wheres[0]}: actor {key} isn't one of the mod's (src/overlays/actors/ovl_{key})")
            continue
        if (kind, key) not in listed:
            errors.append(f"{wheres[0]}: {kind} {key} isn't in the mod's lists (renamed or taken out? its entry goes "
                          "with it)")

    # README.md's feature sections, each followed by an entry, and unchanged since
    sections = manualkit.readme_sections()
    stamped = {}
    for name, line, kind, rest in marks:
        if kind != "readme":
            continue
        where = f"docs/guide/{name}:{line}"
        if not rest or rest[0] not in sections:
            errors.append(f"{where}: README.md has no section {rest[0] if rest else ''!r} (renamed? follow it)")
            continue
        stamped[rest[0]] = True
        have = manualkit.attrs(rest).get("sum")
        want = manualkit.section_sum(sections[rest[0]])
        if have != want:
            errors.append(f"{where}: the README section \"{rest[0]}\" has changed since its entry here was checked "
                          "against it" + ("" if have else " (never stamped)") + ": make the entry say what the "
                          "README now says, in the booklet's voice, then run tools/kit.py manual --stamp")
    for head in sections:
        if head not in stamped:
            errors.append(f"The README section \"{head}\" has no entry in the player's manual that follows it "
                          f"(<!-- manual: readme \"{head}\" --> in the entry that tells it, then tools/kit.py manual "
                          "--stamp)")

    # Stubs written, slots in place
    for name, line, kind, rest in marks:
        if kind == "todo":
            errors.append(f"docs/guide/{name}:{line}: a stub of the kit's isn't written yet (write the entry under it "
                          "in the booklet's voice, then take out its todo marker)")
    slots = [(name, " ".join(rest)) for name, line, kind, rest in marks if kind == "slot"]
    for place, spots in manualkit.PLACES.items():
        for file, slot in set(spots.values()):
            n = slots.count((file, slot))
            if n != 1:
                errors.append(f"docs/guide/{file}: the slot \"{slot}\" (new {place} entries go before it) is there "
                              f"{n} times, not once")
    for file, slot in manualkit.WALKTHROUGH.values():
        if slots.count((file, slot)) != 1:
            errors.append(f"docs/guide/{file}: the walkthrough's slot \"{slot}\" isn't there exactly once")

    # The booklet page: its pictures known, and it builds
    import booklet
    for name, line, kind, rest in marks:
        if kind == "picture" and (not rest or rest[0] not in booklet.PICTURES):
            errors.append(f"docs/guide/{name}:{line}: no picture {rest[:1]} in tools/booklet.py's PICTURES")
        if kind == "art":
            try:
                booklet.art(rest[0], None)
            except SystemExit:
                errors.append(f"docs/guide/{name}:{line}: no art {rest[:1]} in tools/booklet.py")
    try:
        page = booklet.build(no_renders=True)
    except (SystemExit, Exception) as e:  # noqa: BLE001 (any failure of the build is the check's to report)
        errors.append(f"tools/booklet.py can't build the booklet page: {e}")
        page = ""

    # The untaught songs' notes, never written (not in this output either)
    texts = {f"docs/guide/{n}": (manualkit.GUIDE / n).read_text(encoding="utf-8")
             for n in ["README.md"] + manualkit.CHAPTER_FILES}
    texts["the booklet page"] = re.sub(r"<[^>]+>", " ", page)
    for song, notes in untaught_notes(mod).items():
        for where, text in texts.items():
            if notes in text or any(notes in run for run in manualkit.note_runs(text)):
                errors.append(f"{where}: spells the notes of {song}, which nobody teaches: the manual never tells them")

    if errors:
        for e in errors:
            print("check_manual: " + e, file=sys.stderr)
        sys.exit(f"check_manual: {len(errors)} problem(s) with the player's manual (docs/adding-things.md, "
                 "\"The player's manual\")")
    print(f"check_manual: {len(entries)} entries cover the mod's {len(listed)} listed things and README.md's "
          f"{len(sections)} feature sections; no stubs left; the booklet page builds")


if __name__ == "__main__":
    main()
