"""
new-module, new-item and new-ability.

Part of tools/kit.py, not a module of its own: kit.py runs its parts in order (its _PARTS) in its own namespace, so the
names here are its globals, and the parts before this one's are seen here.
"""


# ---------------------------------------------------------------------------------------------------------------------
# new-module


def module_changes(changes, name, about):
    """A new module's files and its lines in the ROM layout and the dispatcher"""
    if not re.fullmatch(r"[a-z][a-z0-9_]*", name):
        die(f"{name}: a module's name is lower case, like the others (joy, npc_kills)")
    values = module_values(name, about)
    changes.new(MOD / f"src/mod_{name}.h", render("module.h.in", values))
    changes.new(MOD / f"src/code/z_mod_{name}.c", render("module.c.in", values))
    spec = MOD / "spec/mod_code.inc"
    changes.write(spec, changes.read(spec) + f'    include "$(BUILD_DIR)/src/code/z_mod_{name}.o"\n')
    hooks = MOD / "src/code/z_mod_hooks.c"
    text = changes.read(hooks)
    if re.search(rf'^ *MOD_MODULE\("{name}"\)', text, re.M):
        die(f"sModules already has a row for {name}")
    text = insert_after_last(text, r'^#include "mod_\w+\.h"', f'#include "mod_{name}.h"\n', "its include")
    m = re.search(r"static const ModHook sModules\[\] = \{\n.*?\n\};\n", text, re.S)
    if not m:
        die("can't find sModules (src/code/z_mod_hooks.c)")
    # Above the music arbiter's row (and its comment), which stays last: it looks at what every row above it wanted
    music = re.search(r'^((?: *//[^\n]*\n)*) *MOD_MODULE\("music"\)', text[m.start():m.end()], re.M)
    if not music:
        die("can't find the music arbiter's row in sModules (src/code/z_mod_hooks.c)")
    at = m.start() + music.start()
    p = values["MPREFIX"]
    row = (f"    // {about}\n"
           f"    MOD_MODULE(\"{name}\")\n"
           f"        MODHOOK_AT(onSceneStart, {p}_OnSceneStart), MODHOOK_AT(onCycleReset, {p}_OnCycleReset),\n"
           f"        MODHOOK_AT(frameWorld, {p}_UpdateWorld),\n")
    changes.write(hooks, text[:at] + row + text[at:])
    return values


def new_module(args):
    require_saved(args.decomp)
    about = args.about or name_words(args.name)
    changes = Changes()
    module_changes(changes, args.name, about)
    print(f"new-module: {args.name}")
    changes.apply()
    next_steps([
        f"Write it in src/code/z_mod_{args.name}.c. Its row in sModules (z_mod_hooks.c) is the last but the music "
        "arbiter's (which stays last), so it runs after every other module at each point: move it up if something has "
        "to come first, and say why in the table's comment. Give it the points it needs (mod_hooks.h): a "
        "MODHOOK_AT(point, function) each, in the points' order, and none for the rest.",
        "Saved state: a row of tools/mod_flags.py or, by default, a field of SaveInfo.modSave (mod_save.h).",
        "Run scripts/check.sh (the code segment's size budget is tools/check_sizes.py's \"code\"), and describe it "
        "in docs/how-it-works.md.",
        "Its bytes, .bss too, come off the actors' memory in every scene (docs/how-it-works.md, \"Memory\"): until the "
        "play test's measurement leaves room (tools/mod_memory.py), only a registry, a dispatcher row or state kept "
        "between actors is a module; what an actor calls is an overlay kit (static functions in src/kit/*.inc.c, "
        "included by each actor that uses it). A CI run or scripts/measure.sh measures again (tools/mod_memory.py "
        "--measured).",
    ])


def name_words(name):
    return name.replace("_", " ")


# ---------------------------------------------------------------------------------------------------------------------
# new-item


def flag_row(changes, name, about):
    """A free bit of the save-flag registry for the pouch flag of the item `name`: (its flag's name, where it is). A
    week event bit while one is free (WEEKEVENTREG_MOD_POUCH_<name>), else one of the save area's pouch flags past them
    (MOD_POUCH_FLAG_<name>, a row of POUCHES: modSave.pouchFlags)"""
    sys.path.insert(0, str(MOD / "tools"))
    import mod_flags  # noqa: E402

    path = MOD / "tools/mod_flags.py"
    text = changes.read(path)
    flag = f"WEEKEVENTREG_MOD_POUCH_{name}"
    if f'"{flag}"' in text or f'"MOD_POUCH_FLAG_{name}"' in text:
        die(f"{name}'s pouch flag is already a row of tools/mod_flags.py")
    taken = mod_flags.taken_bits(mod_flags.ROWS)
    free = [(byte, 1 << bit) for byte in range(mod_flags.FIRST_BYTE, mod_flags.LAST_BYTE + 1) for bit in range(8)
            if (byte, bit) not in taken and not (mod_flags.GAME_USES.get(byte, 0) & (1 << bit))]
    if not free:
        return pouch_row(changes, text, f"MOD_POUCH_FLAG_{name}", about, mod_flags)
    byte, mask = free[0]
    starts = list(re.finditer(r"^    (flag|bits|field)\(", text, re.M))
    if len(starts) != len(mod_flags.ROWS):
        die("tools/mod_flags.py's rows aren't one call each as expected")
    before = [m for m, row in zip(starts, mod_flags.ROWS) if row.byte <= byte]
    at = call_end(text, before[-1].start()) if before else starts[0].start()
    row = f'    flag("{flag}", {byte}, 0x{mask:02X}, KEEP, "pouch",\n         "{about} is in the pouch"),\n'
    changes.write(path, text[:at] + row + text[at:])
    return flag, f"{byte}_{mask:02X}"


def pouch_row(changes, text, flag, about, mod_flags):
    """A row of POUCHES (tools/mod_flags.py) for the pouch flag `flag`, on the first free bit of modSave.pouchFlags:
    (flag, where it is)"""
    free = mod_flags.free_pouches(mod_flags.POUCHES)
    if not free:
        die(f"the save area's pouch flags ({mod_flags.POUCH_BITS}) are all taken: give modSave.pouchFlags (mod_save.h) "
            "more bytes from its unused ones, and POUCH_BITS (tools/mod_flags.py) with them")
    m = re.search(r"^POUCHES = \[\n(.*?)^\]\n", text, re.M | re.S)
    if not m:
        die("can't find POUCHES in tools/mod_flags.py")
    row = f'    pouch("{flag}", {free[0]}, "pouch", "{about} is in the pouch"),\n'
    changes.write(MOD / "tools/mod_flags.py", text[:m.end(1)] + row + text[m.end(1):])
    return flag, f"modSave.pouchFlags bit {free[0]}"


def ability_flags(given):
    """MOD_CAN_* and the rest, from their full or short names (damage, can_damage, MOD_CAN_DAMAGE, vehicle)"""
    names = re.findall(r"^#define (MOD_(?:(?:CAN|IS|HOLDS)_\w+|SINKS)) \(1 << \d+\)", (MOD / "src/mod_ability.h").read_text(),
                       re.M)
    out = []
    for token in [t.strip().upper() for t in (given or "").split(",") if t.strip()]:
        match = [n for n in names if token in (n, n[len("MOD_"):], n[len("MOD_CAN_"):], n[len("MOD_IS_"):])]
        if not match:
            die(f"no ability flag {token}: they are {', '.join(names)} (mod_ability.h)")
        out.append(match[0])
    return " | ".join(out) or "0"


def fight_rule(given):
    return {"allowed": "MOD_FIGHT_ALLOWED", "limited": "MOD_FIGHT_LIMITED", "refused": "MOD_FIGHT_REFUSED"}[given]


POOL_DEF = MOD / "src/mod_pool.def"
POOL_NAME_MAX = 27  # mod_item.h's MOD_POOL_NAME_MAX


def pool_lines(text=None):
    """[(name, first, second)] of src/mod_pool.def's entries, in order (a line's place is its bit in the mask)"""
    text = re.sub(r"^\s*//[^\n]*|/\*.*?\*/", "", text if text is not None else POOL_DEF.read_text(), flags=re.S | re.M)
    return [(m.group(1), m.group(2), m.group(3))
            for m in re.finditer(r'^MOD_POOL\("([^"]*)", (\w+), (\w+)\)', text, re.M)]


def pool_line(changes, item, about, with_item=None):
    """The item's tick box in the item pool, written into `changes`: an entry of its own named `about` (its title),
    or, with `with_item`, the second item of that item's entry (one thing to the player: a shard and what it
    awakens)"""
    text = changes.read(POOL_DEF)
    entries = pool_lines(text)
    if any(item in (f, s) for _n, f, s in entries):
        die(f"{item} is in the item pool already (src/mod_pool.def)")
    if with_item:
        found = [e for e in entries if with_item in (e[1], e[2])]
        if not found:
            die(f"--pool-with {with_item}: no entry of src/mod_pool.def has it")
        name, first, second = found[0]
        if second != "ITEM_NONE":
            die(f"--pool-with {with_item}: its entry {name!r} has two items already")
        old = f'MOD_POOL("{name}", {first}, ITEM_NONE)'
        changes.write(POOL_DEF, text.replace(old, f'MOD_POOL("{name}", {first}, {item})', 1))
        return
    name = about.replace(",", "")[:POOL_NAME_MAX]
    if any(n.lower() == name.lower() for n, _f, _s in entries):
        die(f"{name!r} is an entry of the item pool already: give --title another name")
    if len(entries) >= 32:
        die("the item pool has 32 entries, its mask's bits: put the item in another's entry (--pool-with)")
    if "\n// clang-format on" not in text:
        die("can't find the end of src/mod_pool.def's lines")
    at = text.rindex("\n// clang-format on")
    line = f'MOD_POOL("{name}", {item}, ITEM_NONE)\n'
    changes.write(POOL_DEF, text[:at].rstrip("\n") + "\n" + line + text[at:])


def list_pool(args):
    entries = pool_lines()
    print(f"The item pool, src/mod_pool.def ({len(entries)} entries, a tick box each on the patcher's page; "
          "tools/kit.py new-item adds one, --pool-with joins another's):")
    table([(f"{i}", f'"{n}"', f + ("" if s == "ITEM_NONE" else f", {s}")) for i, (n, f, s) in enumerate(entries)]
          or [("(none)", "")])


def new_item(args):
    require_saved(args.decomp)
    name = args.name.upper()
    if name.startswith("ITEM_MOD_"):
        name = name[len("ITEM_MOD_"):]
    if not re.fullmatch(r"[A-Z][A-Z0-9_]*", name):
        die(f"{args.name}: an item's name is upper case (GATHERING)")
    item = f"ITEM_MOD_{name}"
    module = args.module or name.lower()
    title = (args.title or name.replace("_", " ")).upper()
    about = args.about or title.title()
    sys.path.insert(0, str(MOD / "tools"))
    import texkit  # noqa: E402

    bad = sorted(set(c for c in title if c not in texkit.FONT))
    if bad or len(title) > 21:
        die(f"{title!r}: the pause menu's name is at most 21 of texkit's FONT characters (capitals, space, - : ')")
    defs = MOD / "src/mod_items.def"
    changes = Changes()
    text = changes.read(defs)
    lines = re.findall(r"^MOD_ITEM\((ITEM_MOD_\w+), (0x[0-9A-Fa-f]+),", text, re.M)
    if any(i == item for i, _ in lines):
        die(f"{item} already has a line in src/mod_items.def")
    item_id = ITEM_ID_FIRST + len(lines)
    if item_id > ITEM_ID_LAST:
        die(f"the mod's item ids end at 0x{ITEM_ID_LAST:02X}: no place left in src/mod_items.def")
    forms = "MOD_ITEM_ALL_FORMS"
    if args.forms != "all":
        try:
            forms = " | ".join(f"MOD_ITEM_FORM({FORMS[f.strip().lower()]})" for f in args.forms.split(","))
        except KeyError:
            die(f"--forms is all, or some of {', '.join(FORMS)}")

    if not (MOD / f"src/code/z_mod_{module}.c").exists():
        module_changes(changes, module, f"{about}, the item")
    prefix = "Mod" + pascal(module)
    use = f"{prefix}_Use{pascal(name)}" if pascal(module) != pascal(name) else f"{prefix}_Use"
    icon, name_tex = f"gMod{pascal(name)}IconTex", f"gMod{pascal(name)}NameTex"
    flag, where = flag_row(changes, name, about)

    # Its line, at the end (its place is its pouch slot and its id)
    line = (f"// {about} (z_mod_{module}.c)\n"
            f"MOD_ITEM({item}, 0x{item_id:02X}, {flag},\n"
            f"         {fight_rule(args.fight)}, {ability_flags(args.can)},\n"
            f"         {icon}, {name_tex},\n"
            f"         {use}, MOD_ITEM_KEEPS_HANDS, NULL, MOD_LINK_NO_CUTSCENE | MOD_LINK_NO_TEXT | MOD_LINK_ALIVE, 0,\n"
            f"         NULL, {forms}, NULL)\n")
    if "\n// clang-format on" not in text:
        die("can't find the end of src/mod_items.def's lines")
    at = text.rindex("\n// clang-format on")
    changes.write(defs, text[:at].rstrip("\n") + "\n" + line + text[at:])
    # Its tick box in the item pool (src/mod_pool.def): an entry of its own, or the second item of another's
    pool_line(changes, item, " ".join(w.capitalize() for w in title.split(" ")), getattr(args, "pool_with", None))

    # Its C button's handler, in its module
    c_path, h_path = MOD / f"src/code/z_mod_{module}.c", MOD / f"src/mod_{module}.h"
    stub = (f"\n/**\n * {about}'s C button, pressed with Link free enough (its line in mod_items.def: the fight rule, "
            f"where,\n * and what it needs of him, tested first). True when it was used; false plays the error "
            f"sound\n */\n"
            f"s32 {use}(PlayState* play, Player* player, s32 btn) {{\n    return false;\n}}\n")
    changes.write(c_path, changes.read(c_path) + stub)
    header = changes.read(h_path)
    proto = (f"// The item registry (z_mod_item.c): {about}'s C button was pressed, with Link free enough (its line\n"
             f"// in mod_items.def). True when it was used\ns32 {use}(struct PlayState* play, struct Player* player, "
             f"s32 btn);\n\n")
    if "struct Player;" not in header:
        header = header.replace("struct PlayState;\n", "struct PlayState;\nstruct Player;\n", 1)
    at = header.rindex("#endif")
    changes.write(h_path, header[:at] + proto + header[at:])
    # Its "got it" box, for its hold-up (the give kit's ModGive_Begin, src/mod_give.h: a person's GIVE line's `text`)
    got = f"MOD_{name}_TEXT_GOT"
    got_id = text_changes(changes, args.decomp, got, [f"You got the {about}!"], h_path, wrap=0,
                          about=f"{about}: held up as it's given",
                          band=text_band(getattr(args, "text_from", None), getattr(args, "text_to", None)))
    item_c = MOD / "src/code/z_mod_item.c"
    item_text = changes.read(item_c)
    if f'#include "mod_{module}.h"' not in item_text:
        changes.write(item_c, insert_after_last(item_text, r'^#include "mod_\w+\.h"', f'#include "mod_{module}.h"\n',
                                                "the item registry's include"))

    # Its icon and name: a stand-in, in a texture module of its own
    tex_module = f"item_{name.lower()}"
    colour = [(220, 180, 60), (90, 160, 230), (200, 80, 80), (110, 200, 110)][item_id % 4]
    changes.new(MOD / f"tools/{tex_module}.py",
                render("item.py.in", {"TITLE_CASE": about, "TITLE": title, "ICON": icon, "NAME_TEX": name_tex,
                                      "R": str(colour[0]), "G": str(colour[1]), "B": str(colour[2])}))
    gen = MOD / "tools/gen_item_textures.py"
    gen_text = insert_after_last(changes.read(gen), r"^import item_\w+  # noqa: E402$",
                                 f"import {tex_module}  # noqa: E402\n", "its import in gen_item_textures.py")
    m = re.search(r"^ITEMS = \[\n.*?\n\]\n", gen_text, re.M | re.S)
    if not m:
        die("can't find ITEMS in tools/gen_item_textures.py")
    at = m.end() - len("]\n")
    gen_text = gen_text[:at] + f'    ({tex_module}, "{about}\'s icon and name"),\n' + gen_text[at:]
    changes.write(gen, gen_text)

    print(f"new-item: {item}, id 0x{item_id:02X} (place {item_id - ITEM_ID_FIRST}), pouch flag {flag} ({where})")
    changes.apply()
    print("  " + run_tool(MOD / "tools/mod_flags.py", MOD / "src/mod_flags.h"))
    print("  " + run_tool(MOD / "tools/gen_item_textures.py", MOD / "src/code/mod_item_textures.inc.c"))
    next_steps([
        f"Write {use} (z_mod_{module}.c), and check its line in src/mod_items.def: what it needs of Link (start, "
        "stop: MOD_LINK_*), where it works (here), how the press is taken, whether it's ever on (isOn), what having "
        "it means (given), its ability flags and fight rule.",
        f"Draw its icon in tools/{tex_module}.py (it stays there when the item gets a model generator), then run "
        "tools/gen_item_textures.py.",
        f"Give it with ModItem_Give(play, {item}) from wherever Link gets it, or held up from an actor with the give "
        f"kit (src/mod_give.h: ModGive_Begin(&this->give, play, &this->actor, {item}, {got}), or a conversation's "
        f"GIVE line with {got} as its text): {got} = 0x{got_id:04X} is its \"got it\" box.",
        "Run scripts/check.sh (its icon and name are in the ROM only, mod_item_static: no RAM), "
        "and add it to the README and docs/how-it-works.md.",
    ])


# ---------------------------------------------------------------------------------------------------------------------
# new-ability


def new_ability(args):
    require_saved(args.decomp)
    path = MOD / "src/code/z_mod_ability.c"
    changes = Changes()
    text = changes.read(path)
    kind = {"power": "MOD_ABILITY_POWER", "item": "MOD_ABILITY_ITEM", "mask": "MOD_ABILITY_MASK"}[args.kind]
    ident = args.name.upper()
    prefix = {"power": "MOD_POWER_", "item": "ITEM_", "mask": "PLAYER_MASK_"}
    if not ident.startswith(prefix[args.kind]):
        ident = prefix[args.kind] + ident
    if re.search(rf"\{{ {kind}, {ident},", text):
        die(f"{ident} already has a line in the ability registry")
    if args.kind == "item" and ident.startswith("ITEM_MOD_"):
        die("a pouch item's line is its line in src/mod_items.def: tools/kit.py new-item")
    game_header = {"item": "include/z64item.h", "mask": "include/z64player.h"}.get(args.kind)
    if game_header and not re.search(rf"\b{ident}\b", (args.decomp / game_header).read_text()):
        die(f"{ident} isn't one of the game's ({game_header})")
    about = args.about or ""
    rows = list(re.finditer(rf"^    \{{ {kind}, ", text, re.M))
    if args.kind == "item":
        rows = [m for m in rows if text.startswith(f"    {{ {kind}, ITEM_", m.start())]
    if not rows:
        die(f"can't find the registry's {args.kind} lines")
    at = call_end(text, rows[-1].start())
    row = f"    {{ {kind}, {ident}, {fight_rule(args.fight)}, {ability_flags(args.can)} }},"
    if about:
        row += f" // {about}"
    changes.write(path, text[:at] + row + "\n" + text[at:])
    steps = []
    if args.kind == "power":
        header = MOD / "src/mod_ability.h"
        htext = changes.read(header)
        m = re.search(r"^    /\* *(\d+) \*/ MOD_POWER_COUNT\n", htext, re.M)
        if not m:
            die("can't find MOD_POWER_COUNT (src/mod_ability.h)")
        n = int(m.group(1))
        columns = [line.find("//") for line in re.findall(r"^    /\* *\d+ \*/ MOD_POWER_\w+,[^\n]*", htext, re.M)
                   if "//" in line]
        entry = f"    /* {n} */ {ident},"
        if about:
            entry = entry.ljust((max(columns) if columns else len(entry) + 1) - 1) + f" // {about}"
        count = f"    /* {n + 1} */ MOD_POWER_COUNT\n"
        changes.write(header, htext[:m.start()] + entry + "\n" + count + htext[m.end():])
        steps.append("Report it in ModAbility_Active (z_mod_ability.c) while Link is using it, so the kit sees its "
                     "flags.")
        steps.append(f"Ask its fight rule where it's used: ModBoss_TryUse(play, MOD_ABILITY_POWER, {ident}) on its "
                     "press, ModBoss_Allows as it acts, ModBoss_Spend for what a heal or refill gives "
                     "(src/mod_boss_rules.h): check.sh fails until something asks it.")
    print(f"new-ability: {ident} ({args.kind}), {fight_rule(args.fight)}")
    changes.apply()
    steps.append("Check its flags and fight rule, then run scripts/check.sh.")
    next_steps(steps)
