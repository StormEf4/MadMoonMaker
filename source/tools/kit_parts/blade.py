"""
new-blade, and the lists of the blades and the wears (list blades, list wears).

Part of tools/kit.py, not a module of its own: kit.py runs its parts in order (its _PARTS) in its own namespace, so the
names here are its globals, and the parts before this one's are seen here.
"""


# ---------------------------------------------------------------------------------------------------------------------
# new-blade


def blade_columns():
    """The blade registry's columns, by name in order: MOD_BLADE('s parameters as src/mod_blade.h defines it (every
    reader names the same: tools/check_blades.py)"""
    text = re.sub(r"/\*.*?\*/|//[^\n]*", "", (MOD / "src/mod_blade.h").read_text(), flags=re.S)
    m = re.search(r"#define MOD_BLADE\(([^)]*)\)", text.replace("\\\n", " "))
    if not m:
        die("can't find MOD_BLADE('s definition in src/mod_blade.h")
    return tuple(c.strip() for c in m.group(1).split(","))


def def_columns(text, macro):
    """Each `macro(...)` line of a def file's text, its columns stripped (comments left out)"""
    text = re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)
    out = []
    for m in re.finditer(r"^\s*" + macro + r"\(", text, re.M):
        depth, i = 0, m.end() - 1
        for j in range(i, len(text)):
            depth += {"(": 1, ")": -1}.get(text[j], 0)
            if depth == 0:
                break
        out.append([" ".join(c.split()) for c in text[i + 1:j].split(",")])
    return out


def blade_lines():
    """{column: value} of every line of src/mod_blades.def, in order (its place is its id)"""
    rows = [dict(zip(blade_columns(), cols)) for cols in def_columns((MOD / "src/mod_blades.def").read_text(),
                                                                     "MOD_BLADE")]
    return found("blade lines", rows, "src/mod_blades.def")


def blade_max():
    return int(re.search(r"#define MOD_BLADE_MAX (\d+)", (MOD / "src/mod_blade.h").read_text()).group(1))


def new_blade(args):
    require_saved(args.decomp)
    name = args.name.upper()
    if name.startswith("MOD_BLADE_"):
        name = name[len("MOD_BLADE_"):]
    if not re.fullmatch(r"[A-Z][A-Z0-9_]*", name):
        die(f"{args.name}: a blade's name is upper case (MASTER_AWAKENED)")
    blade = f"MOD_BLADE_{name}"
    title = (args.title or name.replace("_", " ")).upper()
    about = args.about or title.title()
    sys.path.insert(0, str(MOD / "tools"))
    import texkit  # noqa: E402

    bad = sorted(set(c for c in title if c not in texkit.FONT))
    if bad or len(title) > 21:
        die(f"{title!r}: the pause menu's name is at most 21 of texkit's FONT characters (capitals, space, - : ')")
    lines = blade_lines()
    if any(line["blade"] == blade for line in lines):
        die(f"{blade} already has a line in src/mod_blades.def")
    if len(lines) >= blade_max():
        die(f"src/mod_blades.def has {len(lines)} lines, MOD_BLADE_MAX: a bit each of modSave.bladeOwned and "
            "bladeFlat (mod_save.h) is all there is room for")
    srcs = re.search(r"#define MODBOSS_SRC_IS_BLADE\(src\)([^\n]*)",
                     (MOD / "src/mod_boss_combat.h").read_text().replace("\\\n", " "))
    srcs = re.findall(r"\bMOD_SRC_\w+", srcs.group(1)) if srcs else []
    if args.src not in srcs:
        die(f"--src {args.src}: a blade's hit source is a blade's (MODBOSS_SRC_IS_BLADE: {', '.join(srcs)}); a new "
            "one is a ModBossSource added there first (src/mod_boss_combat.h, docs/boss-kit.md)")
    flags = "MOD_BLADE_CHOOSE" + (" | MOD_BLADE_TWO_HANDED" if args.two_handed else "")
    tex = pascal(name.lower())
    icon, name_tex = f"gModBlade{tex}IconTex", f"gModBlade{tex}NameTex"

    changes = Changes()
    defs = MOD / "src/mod_blades.def"
    text = changes.read(defs)
    # Its columns by name (a column added to MOD_BLADE that this doesn't know stops it here)
    cols = {"blade": blade, "item": "ITEM_NONE", "owned": "MOD_BLADE_OWNED_BIT", "flags": flags,
            "look": "MOD_WEAR_NONE", "flat": "MOD_WEAR_NONE", "size": "1000", "reach": "0", "dmg": "0", "dmgStrong": "0",
            "dmgFlat": "0", "src": args.src, "fx": "0", "fxFlat": "0", "awakensTo": "MOD_BLADE_NONE",
            "fight": fight_rule(args.fight), "can": ability_flags(args.can or "damage"), "icon": icon, "name": name_tex}
    order = blade_columns()
    if set(order) != set(cols):
        die(f"MOD_BLADE's columns (src/mod_blade.h: {', '.join(order)}) aren't the ones new-blade writes "
            f"({', '.join(cols)}): teach tools/kit_parts/blade.py the new one")
    values = [cols[c] for c in order]
    line = (f"// {about} (tools/kit.py new-blade: its numbers 0, the game's; no look yet, the game's own blade drawn)\n"
            f"MOD_BLADE({', '.join(values[:4])},\n"
            f"          {', '.join(values[4:order.index('fight')])},\n"
            f"          {', '.join(values[order.index('fight'):])})\n")
    if "\n// clang-format on" not in text:
        die("can't find the end of src/mod_blades.def's lines")
    at = text.rindex("\n// clang-format on")
    changes.write(defs, text[:at].rstrip("\n") + "\n" + line + text[at:])

    # Its icon and name: a stand-in, in a blade module of its own
    module = f"blade_{name.lower()}"
    colour = [(200, 205, 220), (210, 190, 150), (180, 200, 190), (205, 185, 205)][len(lines) % 4]
    changes.new(MOD / f"tools/{module}.py",
                render("blade.py.in", {"TITLE_CASE": about, "TITLE": title, "ICON": icon, "NAME_TEX": name_tex,
                                       "R": str(colour[0]), "G": str(colour[1]), "B": str(colour[2])}))
    gen = MOD / "tools/gen_item_textures.py"
    gen_text = insert_after_last(changes.read(gen), r"^import blade_\w+  # noqa: E402$",
                                 f"import {module}  # noqa: E402\n", "its import in gen_item_textures.py")
    m = re.search(r"^BLADES = \[\n.*?\n\]\n", gen_text, re.M | re.S)
    if not m:
        die("can't find BLADES in tools/gen_item_textures.py")
    at = m.end() - len("]\n")
    gen_text = gen_text[:at] + f'    ({module}, "{about}\'s icon and name"),\n' + gen_text[at:]
    changes.write(gen, gen_text)

    print(f"new-blade: {blade}, line {len(lines)} (its bit of modSave.bladeOwned and bladeFlat)")
    changes.apply()
    print("  " + run_tool(MOD / "tools/gen_item_textures.py", MOD / "src/code/mod_item_textures.inc.c"))
    next_steps([
        f"Give it its numbers in src/mod_blades.def: its size, reach (the Gilded Sword's 4000), damage (a blow's, a "
        f"jump attack's or a spin's, a flat one's) and what a stomp does to it (FLATTENS, REFUSES or AWAKENS with its "
        f"awakensTo), NO_DULL if the Razor Sword under it never dulls; its fight rule and MOD_CAN_* flags are its "
        f"ability line's (MOD_ABILITY_BLADE).",
        "Its look: a wear, a line of src/mod_wears.def (its object, or MODWEAR_HOLDER_OBJECT for Link's own, and its "
        "places by body: MOD_WEAR_AT with MODWEAR_ON_SWORD_HAND on PLAYER_LIMB_LEFT_HAND), named in its look column; "
        "a line that FLATTENS names its flat look in its flat column: an object of the mod's own from a generator "
        "(tools/kit.py new-model <name> --object --modelkit) with its own MODWEAR_STORY wear line on his sword hand, "
        "never the whole look squashed (docs/adding-things.md, \"A blade\": the gold leaf, the bubble wand and the "
        "god's paddle are the examples). Its effects, if any, "
        "are an actor of their own, started with tools/kit.py new-actor <Name> --kind blade_fx --blade "
        f"{blade} [--flat], which writes its fx column (fxFlat: while it's flat), kept alive while it's in his hand.",
        f"Draw its icon in tools/{module}.py, then run tools/gen_item_textures.py.",
        f"Give it with ModBlade_Give({blade}) from wherever Link gets it (and ModBlade_Choose to put it in his hand).",
        "Run scripts/check.sh (tools/check_blades.py checks its line), and add it to the README and "
        "docs/how-it-works.md, \"The blade registry, and the blade slot\".",
    ])


def list_blades(args):
    lines = blade_lines()
    most = blade_max()
    print(f"The blade registry, src/mod_blades.def ({len(lines)} of {most}; a line's place is its id and its bit of "
          "modSave.bladeOwned and bladeFlat, append only):")
    rows = []
    for i, b in enumerate(lines):
        flags = " ".join(f.replace("MOD_BLADE_", "").lower() for f in re.findall(r"MOD_BLADE_[A-Z_]+", b["flags"]))
        look = b["look"].replace("MOD_WEAR_", "").lower()
        rows.append((str(i), b["blade"], b["item"], b["owned"].replace("MOD_BLADE_OWNED_", "").lower(),
                     f"look {look}", f"dmg {b['dmg']}/{b['dmgStrong']}/{b['dmgFlat']}", f"reach {b['reach']}",
                     b["src"], flags))
    table(rows)
    print(f"{most - len(lines)} left; tools/kit.py new-blade adds one")


def list_wears(args):
    wears = def_columns((MOD / "src/mod_wears.def").read_text(), "MOD_WEAR")
    places = def_columns((MOD / "src/mod_wears.def").read_text(), "MOD_WEAR_AT")
    found("wears", wears, "src/mod_wears.def")
    print(f"The wear kit's wears, src/mod_wears.def ({len(wears)}; a line's place is its id):")
    rows = []
    for i, w in enumerate(wears):
        at = [f"{p[1].replace('MODWEAR_BODY_', '').lower()}:{p[2].replace('PLAYER_LIMB_', '').lower()}"
              for p in places if p[0] == w[0]]
        rows.append((str(i), w[0], w[1], w[3] if w[3] != "NULL" else w[4], ", ".join(at) or "no place"))
    table(rows)


def list_body_items(args):
    """The body-items kit's lines (src/mod_body_items.def), body by body"""
    text = (MOD / "src/mod_body_items.def").read_text()
    lines = {m: def_columns(text, m) for m in ("MOD_BODY_ROOT", "MOD_BODY_LIST", "MOD_BODY_SHEATH", "MOD_BODY_FRAME",
                                              "MOD_BODY_VEC", "MOD_BODY_BLADE")}
    bodies = []
    for cols in (c for m in lines.values() for c in m):
        if cols[0] not in bodies:
            bodies.append(cols[0])
    print("The body-items kit's lines, src/mod_body_items.def (what a body holds in place of the human's lists; "
          "En_Mod_Body_Items answers them):")
    if not bodies:
        print("  none")
    short = lambda v, pre: v.replace(pre, "").lower()
    for body in bodies:
        mine = {m: [c for c in rows if c[0] == body] for m, rows in lines.items()}
        roots = [c[1] for c in mine["MOD_BODY_ROOT"]]
        print(f"  {short(body, 'MODWEAR_BODY_')}: {len(roots)} roots ({', '.join(f'{i} {r}' for i, r in enumerate(roots))})")
        table([("list", c[1], c[2].replace("MODBODY_KEY_", "key ").lower() if c[2].startswith("MODBODY") else c[2],
                short(c[3], "MODBODY_IF_"), c[4]) for c in mine["MOD_BODY_LIST"]], "    ")
        table([("sheath", "back " + short(c[1], "MODBODY_BACK_"), short(c[2], "MODBODY_SHEATHED_"), c[3])
               for c in mine["MOD_BODY_SHEATH"]], "    ")
        table([("frame", short(c[1], "MODBODY_SITE_"), "rsp" if c[2] != "0" else "-", f"size {c[3]},{c[4]},{c[5]}",
                f"at {c[6]},{c[7]},{c[8]}") for c in mine["MOD_BODY_FRAME"]], "    ")
        table([("vec", short(c[1], "MODBODY_SITE_"), short(c[2], "MODBODY_VEC_"), f"{c[3]},{c[4]},{c[5]}")
               for c in mine["MOD_BODY_VEC"]], "    ")
        table([("blade", c[1], c[2]) for c in mine["MOD_BODY_BLADE"]], "    ")


LISTS["blades"] = list_blades
LISTS["wears"] = list_wears
LISTS["body-items"] = list_body_items
