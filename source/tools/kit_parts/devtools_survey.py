"""
The developer kit's tools (new-devtool, list devtools), and the map survey (survey, list spots).

Part of tools/kit.py, not a module of its own: kit.py runs its parts in order (its _PARTS) in its own namespace, so the
names here are its globals, and the parts before this one's are seen here.
"""


# ---------------------------------------------------------------------------------------------------------------------
# The developer kit's tools: new-devtool, list devtools (src/mod_dev.def, src/mod_dev.h, src/code/z_mod_dev.c)

DEV_DEFS = MOD / "src/mod_dev.def"
DEV_HEADER = MOD / "src/mod_dev.h"
DEV_CODE = MOD / "src/code/z_mod_dev.c"
# What a tool's name on the title screen's Options page can be made of: the file select's font, as
# Font_LoadOrderedFont loads it (z_kanfont.c's sFontOrdering: digits, capitals, small letters, then space, - . :)
DEV_NAME_CHARS = set("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz -.:")
# A line, column by column: what new-devtool writes, and all the C takes from it that the kit can check
DEV_LINE = re.compile(r'MOD_DEV\(\s*(MOD_DEV_\w+)\s*,\s*"([^"\\]*)"\s*,\s*([01])\s*,\s*(MOD_DEV_TEXT_\w+)\s*,'
                      r'\s*(MOD_DEV_TEXT_\w+)\s*\)')


def dev_limit(name):
    """A number src/mod_dev.h #defines: MOD_DEV_NAME_MAX (a name's length on the title screen's row) or MOD_DEV_MAX (a
    bit each in the flash). Read from the header, never copied"""
    m = re.search(rf"^#define {name} (\d+)\b", DEV_HEADER.read_text(), re.M)
    if not m:
        die(f"can't find src/mod_dev.h's {name} (#define {name} <n>): has its format changed?")
    return int(m.group(1))


def dev_lines():
    """[(tool, name, on, off text, on text)] of src/mod_dev.def's lines, in order (their place is their bit). Every
    MOD_DEV( there is a line the game builds, so one not in the kit's shape stops here, named, rather than going
    uncounted and unchecked"""
    text = re.sub(r"//[^\n]*|/\*.*?\*/", "", DEV_DEFS.read_text(), flags=re.S)
    lines = []
    for at in re.finditer(r"\bMOD_DEV\(", text):
        line = DEV_LINE.match(text, at.start())
        if not line:
            end = text.find("\n", at.start())
            die(f"src/mod_dev.def: {text[at.start():end if end >= 0 else None].strip()!r} isn't a line the kit can "
                "read: MOD_DEV(MOD_DEV_<NAME>, \"<title>\", 0 or 1, MOD_DEV_TEXT_<NAME>_OFF, MOD_DEV_TEXT_<NAME>_ON), "
                "as tools/kit.py new-devtool writes it")
        lines.append(line.groups())
    tools = [line[0] for line in lines]
    twice = sorted(set(t for t in tools if tools.count(t) > 1))
    if twice:
        die(f"src/mod_dev.def: {', '.join(twice)} has more than one line")
    return lines


def dev_name_problem(name):
    """What's wrong with a tool's name on the title screen (None: nothing)"""
    most = dev_limit("MOD_DEV_NAME_MAX")
    bad = sorted(set(c for c in name if c not in DEV_NAME_CHARS))
    if bad:
        return f"{''.join(bad)!r} isn't in the file select's font (letters, digits, space, - . :)"
    if not name.strip() or len(name) > most:
        return f"it's 1 to {most} characters on the title screen's row, not {len(name)}"
    return None


def new_devtool(args):
    require_saved(args.decomp)
    name = args.name.upper()
    if name.startswith("MOD_DEV_"):
        name = name[len("MOD_DEV_"):]
    if not re.fullmatch(r"[A-Z][A-Z0-9_]*", name) or name.startswith("TEXT_"):
        die(f"{args.name}: a tool's name is upper case (ONE_HIT_KILL)")
    tool = f"MOD_DEV_{name}"
    title = args.title or name.replace("_", " ").capitalize()
    problem = dev_name_problem(title)
    if problem and args.title:
        die(f"--title {title!r}: {problem}")
    if problem:
        die(f"{tool}'s default title, {title!r} (from NAME), won't do on the title screen's row: {problem}. Give one "
            "with --title")
    lines = dev_lines()
    if any(line[0] == tool for line in lines):
        die(f"{tool} already has a line in src/mod_dev.def")
    # The kit's own names (MOD_DEV_COUNT, MOD_DEV_MAX, MOD_DEV_H...): a tool's would be declared twice
    for where in (DEV_HEADER, DEV_CODE):
        if re.search(rf"\b{tool}\b", re.sub(r"//[^\n]*|/\*.*?\*/", "", where.read_text(), flags=re.S)):
            die(f"{tool} is already a name in {rel(where)} (the developer kit's own): give the tool another NAME")
    most = dev_limit("MOD_DEV_MAX")
    if len(lines) >= most:
        die(f"the flash keeps {most} tools (a bit each): src/mod_dev.def has no place left")
    about = args.about or title
    changes = Changes()
    # Its two boxes in the pouch item's menu: its state, then what to do (its line's offText and onText)
    texts = {}
    for state, verb in (("OFF", "on"), ("ON", "off")):
        texts[state] = f"MOD_DEV_TEXT_{name}_{state}"
        text_changes(changes, args.decomp, texts[state], [f"Dev Kit - {title}: {state}"], DEV_HEADER,
                     about=f"The Developer Kit's menu, {title} {state.lower()}",
                     choices=[f"Turn it {verb}", "Next tool", "Close"],
                     band=text_band(args.text_from, args.text_to))
    text = changes.read(DEV_DEFS)
    if "\n// clang-format on" not in text:
        die("can't find the end of src/mod_dev.def's lines")
    line = (f"// {about}\n"
            f"MOD_DEV({tool}, \"{title}\", {1 if args.on else 0}, {texts['OFF']}, {texts['ON']})\n")
    at = text.rindex("\n// clang-format on")
    head = text[:at].rstrip("\n")
    changes.write(DEV_DEFS, head + ("\n\n" if head.endswith("// clang-format off") else "\n") + line + text[at:])
    print(f"new-devtool: {tool}, bit {len(lines)} (its place), \"{title}\" on the title screen, "
          f"{'on' if args.on else 'off'} in a new flash")
    changes.apply()
    next_steps([
        f"Make it do what it does where it acts: `if (ModDev_On({tool}))` (src/mod_dev.h), asked every time (the title "
        "screen's Options page and the Developer Kit's menu turn it on and off whenever), never a flag of its own.",
        "Its boxes' lines are as given, each inside its box's width (tools/textkit.py): a box is four lines, the "
        "question one of them.",
        "A step in the play test that turns it on (mm.Game.set_dev_tool), sees what it does, and turns it off "
        "(docs/adding-things.md, \"A developer tool\").",
        "Run scripts/check.sh, and add it to the README's developer kit and docs/how-it-works.md.",
    ])


def list_devtools(args):
    lines = found("developer tools", dev_lines(), "src/mod_dev.def")
    most = dev_limit("MOD_DEV_MAX")
    if len(lines) > most:
        die(f"src/mod_dev.def has {len(lines)} tools, and the flash keeps {most} (MOD_DEV_MAX, a bit each)")
    print(f"The developer kit's tools, src/mod_dev.def ({len(lines)}; a line's place is its bit in what the flash "
          f"keeps for every file, append only):")
    for i, (tool, name, on, off_text, on_text) in enumerate(lines):
        problem = dev_name_problem(name)
        if problem:
            die(f"src/mod_dev.def: {tool}'s name {name!r}: {problem}")
        print(f"  {i:2}  {tool}  \"{name}\"  {'on' if on == '1' else 'off'} in a new flash  ({off_text}, {on_text})")
    print(f"{most - len(lines)} left; asked with ModDev_On(MOD_DEV_X) (src/mod_dev.h); tools/kit.py "
          "new-devtool adds one")


LISTS["devtools"] = list_devtools


# ---------------------------------------------------------------------------------------------------------------------
# The map survey of any scene: survey, list spots (tools/survey_scenes.py, the boss kit's sArenaSpots)

def survey_tools():
    sys.path.insert(0, str(MOD / "tools"))
    import survey_scenes  # noqa: E402

    return survey_scenes


def spot_c(value):
    """A spot's coordinate as mod_boss_terrain.h writes it: 820.0f, (-90.0f)"""
    return f"{float(value):.1f}f" if value >= 0 else f"({float(value):.1f}f)"


def survey(args):
    _, scenekit = place_tools()
    survey_scenes = survey_tools()
    if scenekit.baserom(args.decomp) is None:
        die(f"no extracted ROM ({rel(args.decomp / scenekit.BASEROM)}): build the decomp once with your ROM "
            "(scripts/build.sh), which extracts it")
    scenes = scenekit.scenes(args.decomp)
    if args.scene not in scenes:
        die(f"{args.scene} isn't a scene of the game's (SCENE_*, include/tables/scene_table.h)")
    file = scenes[args.scene][1]
    radii = args.radius or list(survey_scenes.RADII)
    spots = [(n, s) for n, s in survey_scenes.kit_spots(MOD).items() if s["scene"] == args.scene]
    entry = survey_scenes.survey(args.decomp, file, radii, args.least, spots, args.room, args.near_spawn, args.top)
    col = entry.pop("col", None)
    if col is None:
        die(f"{args.scene} has no collision header")
    rooms = sum(1 for k in entry["layers"].get(0, {}) if k.startswith("actors_"))
    print(f"{args.scene} ({file}): {len(col.polys)} polygons, {len(col.water)} water boxes, {rooms} rooms; the ground "
          "as the boss kit reads it (scenekit ground_at: no void, burning, sinking, steep or exit floor, no water)")
    if rooms > 1:
        print("  The collision has no room per polygon: each centre's room is its nearest spawn's, a hint to confirm"
              + ("" if args.room is None else f"; the actors counted are room {args.room}'s"))

    def spawn(c):
        if not c.get("nearest_spawn"):
            return "no spawn"
        d, i = c["nearest_spawn"]
        return f"spawn {i} {d} away (rise {c['spawn_rise']}, room {c.get('spawn_room')})"

    for r in radii:
        found = entry["arena_spots"][r]
        print(f"Radius {r}: {len(found)} best centres" + (" (none: no ring that wide fits)" if not found else ""))
        for c in found:
            print(f"  ({c['x']}, {c['y']}, {c['z']}) spread {c['spread']} rough {c['rough']} walls {c['walls']} "
                  f"floor types {c['floor_types']}, {spawn(c)}, inside {c['actors_inside'] or 'nothing'}")
    print(f"The roomiest points (at least {args.least:g} clear; flatness over {survey_scenes.OPEN_ARENA:g}):")
    for c in entry["open_spots"]:
        print(f"  ({c['x']}, {c['y']}, {c['z']}) clear {c['clear']} spread {c['arena_spread']} rough "
              f"{c['arena_rough']}, {spawn(c)}, inside {c['actors_inside'] or 'nothing'}")
    for name, c in entry["clear_at"].items():
        print(f"The kit's spot {name}: ({c['x']:g}, {c['y']}, {c['z']:g}) clear {c['clear']}, spread "
              f"{c['arena_spread']}")
    best = next((entry["arena_spots"][r][0], r) for r in radii if entry["arena_spots"][r]) \
        if any(entry["arena_spots"][r] for r in radii) else None
    if best:
        c, r = best
        room = -1 if args.room is None else args.room
        print(f"A row for the best centre at radius {r} (src/mod_boss_terrain.h and sArenaSpots, "
              "src/kit/mod_boss_steer.inc.c; name it, and its room is yours to confirm: -1 is any room):")
        for k in "xyz":
            print(f"  #define MODBOSS_SPOT_NEW_{k.upper()} {spot_c(c[k])}")
        print(f"  {{ {args.scene}, {room},\n    {{ MODBOSS_SPOT_NEW_X, MODBOSS_SPOT_NEW_Y, MODBOSS_SPOT_NEW_Z }}, "
              f"{float(r):.1f}f }},")
    if args.map:
        out = MOD / "out"
        out.mkdir(exist_ok=True)
        path = out / f"survey_{args.scene.lower()}.png"
        circles = [(c, r) for r in radii for c in entry["arena_spots"][r][:3]]
        survey_scenes.draw_map(col, path, circles, [(c, c["clear"]) for c in entry["open_spots"][:4]])
        print(f"The map: {rel(path)} (out/ is git-ignored: it's for you to look at)")


def list_spots(args):
    """The boss kit's arena spots (sArenaSpots, read from the kit)"""
    spots = survey_tools().kit_spots(MOD)
    print(f"The boss kit's arena spots (sArenaSpots, src/kit/mod_boss_steer.inc.c): {len(spots)}")
    for name, s in spots.items():
        print(f"  {name}: {s['scene']}, room {s['room']}{' (any)' if s['room'] < 0 else ''}, "
              f"({s['x']:g}, {s['y']:g}, {s['z']:g}), radius {s['radius']:g}")


LISTS["spots"] = list_spots
