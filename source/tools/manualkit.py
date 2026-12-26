"""
The player's manual (docs/guide/): what tools/kit.py's manual flag and tools/check_manual.py share. Its chapters and
the slots new entries go in, its markers, the lists of the mod's whose every line has an entry, and the README's
feature sections each entry follows. (docs/adding-things.md, "The player's manual")

A marker is an HTML comment on a line of its own, which GitHub doesn't show:

  <!-- manual: KIND KEY side=pre|post|both -->  the entry under it (its next heading) is KEY's, a thing of the mod's
                                               (KIND: item, blade, quest, song, devtool, boss, actor, scene,
                                               feature); side says which part of the adventure
  <!-- manual: readme "Heading" sum=XXXXXXXX -->  the entry tells the player what the README's section "Heading" tells,
                                               as it read when its sum was stamped (tools/kit.py manual --stamp)
  <!-- manual: walk KIND KEY -->               the walkthrough's step for KEY
  <!-- manual: slot PLACE [SIDE] -->           where the kit puts a new entry of that place, before the slot
  <!-- manual: todo -->                        a stub the kit wrote, not yet written in the booklet's voice
  <!-- manual: art NAME -->, picture NAME      the booklet page's pictures (tools/booklet.py)
"""

import hashlib
import re
import textwrap
from pathlib import Path

MOD = Path(__file__).resolve().parent.parent
GUIDE = MOD / "docs" / "guide"
README = MOD / "README.md"

CHAPTER_FILES = ["01-getting-started.md", "02-story.md", "03-items-and-powers.md", "04-pre-blessed.md",
                 "05-post-blessed.md", "06-walkthrough.md", "07-secrets.md", "08-appendix.md"]

SIDES = ("pre", "post", "both")

# Where a new entry goes: a place's file and slot for each side (both: Part One's, as it's found there first)
PLACES = {
    "items": {"*": ("03-items-and-powers.md", "items")},
    "blades": {"*": ("03-items-and-powers.md", "blades")},
    "songs": {"*": ("03-items-and-powers.md", "songs")},
    "masks": {"*": ("03-items-and-powers.md", "masks")},
    "main": {"pre": ("04-pre-blessed.md", "missions-main pre"), "post": ("05-post-blessed.md", "missions post")},
    "missions": {"pre": ("04-pre-blessed.md", "missions pre"), "post": ("05-post-blessed.md", "missions post")},
    "bosses": {"pre": ("04-pre-blessed.md", "bosses pre"), "post": ("05-post-blessed.md", "bosses post")},
    "secrets": {"*": ("07-secrets.md", "secrets")},
    "appendix": {"*": ("08-appendix.md", "devtools")},
}
WALKTHROUGH = {"pre": ("06-walkthrough.md", "walkthrough pre"), "post": ("06-walkthrough.md", "walkthrough post")}

# Places whose entries get a walkthrough step too, unless the command says --walkthrough no
WALKED = ("main", "missions", "bosses")

# The kinds of thing an entry can be, and the heading level an entry of each starts with
ENTRY_KINDS = ("item", "blade", "quest", "song", "devtool", "boss", "actor", "scene", "feature")

# README.md's sections that are about the mod itself, not the game: never an entry of the manual's
README_SKIP = {"Status", "Development", "Credits"}

# What a commit changes that the player can meet (the game's code and data, the mod's lists, its models, textures and
# sounds, the README): a commit touching any of it touches the manual too, or says in a "Manual:" line of its message
# why the player meets nothing new (tools/check_manual.py --commits)
PLAYER_PATHS = ("src/", "assets/", "patches/", "spec/", "tools/models/", "tools/sfx/", "tools/gen_", "tools/item_",
                "tools/blade_", "README.md")
MANUAL_PATHS = ("docs/guide/",)
MANUAL_LINE = re.compile(r"^Manual: \S.*$", re.M)

MARKER = re.compile(r"^<!--\s*manual:\s*(.*?)\s*-->\s*$")


def place_of(place, side):
    """(file, slot) where a new entry of `place` goes for `side`"""
    spots = PLACES[place]
    return spots.get("*") or spots["post" if side == "post" else "pre"]


def slot_line(slot):
    return f"<!-- manual: slot {slot} -->"


def words(spec):
    """A marker's words, a quoted one kept whole: 'readme "the march" sum=1f..' -> ['readme', 'the march',
    'sum=1f..']"""
    return [a or b for a, b in re.findall(r'"([^"]*)"|(\S+)', spec)]


def attrs(ws):
    return dict(w.split("=", 1) for w in ws if "=" in w)


def markers(files=None):
    """Every marker of the manual: (file name, line number, kind, the rest of its words)"""
    out = []
    for name in files or ["README.md"] + CHAPTER_FILES:
        for n, line in enumerate((GUIDE / name).read_text(encoding="utf-8").splitlines(), 1):
            m = MARKER.match(line.strip())
            if m:
                ws = words(m.group(1))
                out.append((name, n, ws[0], ws[1:]))
    return out


def section_sum(text):
    """A README section's sum: its words, however they're wrapped"""
    return hashlib.sha1(" ".join(text.split()).encode()).hexdigest()[:8]


OPENING = "the opening"  # README.md's text before its first section: the features in a line each


def readme_sections():
    """README.md's `## ` sections, by heading: their text (to the next `## `), and its opening (OPENING)"""
    out, head, body = {}, OPENING, []
    for line in README.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            if head:
                out[head] = "\n".join(body)
            head, body = line[3:].strip(), []
        elif head:
            body.append(line)
    if head:
        out[head] = "\n".join(body)
    return {h: t for h, t in out.items() if h not in README_SKIP}


def _def_names(path, macro):
    text = (MOD / path).read_text()
    return re.findall(rf"^{macro}\(\s*(\w+)", text, re.M)


def covered():
    """What must have an entry: (kind, key, where it's listed) for every line of the mod's lists of things the player
    meets, and every boss of the mod's"""
    out = []
    for kind, path, macro in (("item", "src/mod_items.def", "MOD_ITEM"), ("quest", "src/mod_quests.def", "MOD_QUEST"),
                              ("song", "src/mod_songs.def", "MOD_SONG"), ("blade", "src/mod_blades.def", "MOD_BLADE"),
                              ("devtool", "src/mod_dev.def", "MOD_DEV"),
                              ("scene", "src/mod_scenes.def", "DEFINE_MOD_SCENE")):
        out += [(kind, name, path) for name in _def_names(path, macro)]
    for d in sorted((MOD / "src/overlays/actors").glob("ovl_Boss_*")):
        out.append(("boss", d.name[4:], f"src/overlays/actors/{d.name}"))
    return out


def actor_exists(name):
    return (MOD / "src/overlays/actors" / f"ovl_{name}").is_dir()


def heading_title(kind, key):
    """A new entry's heading, from its thing's name (the writer makes it the booklet's own)"""
    name = key
    for prefix in ("ITEM_MOD_", "MOD_QUEST_", "MOD_SONG_", "MOD_BLADE_", "MOD_DEV_", "ACTOR_", "mod_"):
        if name.startswith(prefix):
            name = name[len(prefix):]
    if kind in ("boss", "actor"):
        name = name.split("_", 1)[-1]
    name = name.replace("_", " ").upper()
    if kind == "boss":
        return f"BOSS: {name}"
    return name if kind in ("actor", "devtool") else f"THE {name}"


def marker_key(key):
    """A key as a marker writes it: quoted when it has spaces (a feature's)"""
    return f'"{key}"' if " " in key else key


def _wrap(text):
    return textwrap.fill(text, 120)


def entry_stub(kind, key, side, title, extra=()):
    """A new entry, for the writer to write in the booklet's voice: its marker, the todo, its heading and side, and
    what goes in it"""
    if kind == "devtool":
        # A tool of the Developer Kit is a row of its table, under the kit's entry
        return "\n".join([f"<!-- manual: {kind} {marker_key(key)} side={side} -->", "<!-- manual: todo -->",
                          _wrap(f"**{title}:** give it its row in the table below, in the booklet's words (what "
                                "changes while it's ON), then take this line and the todo marker out."), ""]) + "\n"
    side_mark = {"pre": "`PRE CHANGED`", "post": "`POST CHANGED`", "both": "`PRE CHANGED` · `POST CHANGED`"}[side]
    level = "###"
    lines = [f"<!-- manual: {kind} {marker_key(key)} side={side} -->", *extra, "<!-- manual: todo -->",
             f"{level} {title}", "", f"{side_mark} · where it's found", "",
             _wrap("Write this entry as the booklet talks (docs/adding-things.md, \"The player's manual\"): what it "
                   "is, where it's found, and how to use it, with the buttons named the booklet's way (the A Button, "
                   "C▲, +Control Pad ▲). Add a TATL'S TIP if there's a trick to it. Then take out the todo marker "
                   "above."), ""]
    return "\n".join(lines) + "\n"


def walk_stub(kind, key, title):
    return "\n".join([f"<!-- manual: walk {kind} {marker_key(key)} -->", "<!-- manual: todo -->",
                      _wrap(f"**{title}.** Where this falls on the road, as a step of LINK'S OBJECTIVES in the "
                            "walkthrough's voice. Then take out the todo marker above."), ""]) + "\n"


def insert_at_slot(text, slot, stub):
    """`stub` put in just before the slot's marker"""
    line = slot_line(slot)
    if text.count(line) != 1:
        raise ValueError(f"the slot {line} isn't there exactly once")
    i = text.index(line)
    return text[:i] + stub + "\n" + text[i:]


def insert_after(text, heading, stub):
    """`stub` put in after the entry whose heading is `heading` (any level, case ignored): before the next heading of
    that level or above, the marker lines just over it, a slot or a rule"""
    lines = text.split("\n")
    want = heading.strip().lower()
    at = [i for i, l in enumerate(lines) if re.match(r"^#{1,3} ", l) and l.split(" ", 1)[1].strip().lower() == want]
    if len(at) != 1:
        raise ValueError(f"no single heading {heading!r} to put it after ({len(at)} found)")
    level = len(lines[at[0]].split(" ")[0])
    end = len(lines)
    for j in range(at[0] + 1, len(lines)):
        here = lines[j].strip()
        m = re.match(r"^(#{1,6}) ", lines[j])
        if (m and len(m.group(1)) <= level) or here == "---" or here.startswith("<!-- manual: slot "):
            end = j
            break
    while end > at[0] + 1 and (MARKER.match(lines[end - 1].strip()) or not lines[end - 1].strip()):
        end -= 1
    return "\n".join(lines[:end]) + "\n\n" + stub.rstrip("\n") + "\n" + "\n".join(lines[end:])


# The notes of a song, as the manual could write them: C▲ or C-Up (or Up), each arrow its staff note
NOTE_WORDS = {"▲": "^", "▼": "v", "◀": "<", "▶": ">", "up": "^", "down": "v", "left": "<", "right": ">", "a": "A"}
NOTE_TOKEN = re.compile(r"C\s*[-]?\s*([▲▼◀▶]|Up|Down|Left|Right)\b|\b(A)\b|([▲▼◀▶])", re.I)


def note_runs(text):
    """Every run of notes written in `text` (tokens with nothing but spaces, commas and dashes between them), as
    "^v<>A" strings"""
    runs, cur, last = [], [], None
    for m in NOTE_TOKEN.finditer(text):
        tok = (m.group(1) or m.group(2) or m.group(3)).lower()
        gap = text[last:m.start()] if last is not None else ""
        if cur and re.fullmatch(r"[\s,\-·]*", gap):
            cur.append(NOTE_WORDS[tok])
        else:
            if cur:
                runs.append("".join(cur))
            cur = [NOTE_WORDS[tok]]
        last = m.end()
    if cur:
        runs.append("".join(cur))
    return runs
