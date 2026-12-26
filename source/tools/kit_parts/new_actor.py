"""
new-actor: an actor's lines, its traits, its boss lines, budgets and input owner, its place flags, a person's files.

Part of tools/kit.py, not a module of its own: kit.py runs its parts in order (its _PARTS) in its own namespace, so the
names here are its globals, and the parts before this one's are seen here.
"""


# ---------------------------------------------------------------------------------------------------------------------
# new-actor


def parse_traits(given, kind):
    """The traits row's value: the table's own short names where it has one (JOY for MOD_ACTOR_GATHER_IMMUNE)"""
    names = re.findall(r"^#define (MOD_ACTOR_\w+) \(1 << \d+\)", (MOD / "src/mod_actor.h").read_text(), re.M)
    aliases = dict((full, short) for short, full in
                   re.findall(r"^#define (\w+) (MOD_ACTOR_\w+)$", (MOD / "src/code/z_mod_actor.c").read_text(), re.M))
    if given is None:
        # A boss: the gathering leaves it alone, and Link's stomps never count on it (check_actor_traits.py wants
        # NO_STOMP on every boss's row); a solid piece: telekinesis won't carry its collision away; a minigame's host:
        # the revolver and the truck's fire can't kill it mid-game (a person killed is only frozen, never destroyed,
        # so its game would never end: its rules, song locks and timer on for the rest of the scene)
        # A blade's effects' actor: the hookshot passes it, the gathering and telekinesis leave it alone (it's Link's)
        given = "GATHER_IMMUNE, NO_STOMP" if kind in BOSSES else "NO_LIFT" if kind in SOLID_TEMPLATES else \
            "NOT_PERSON" if kind in MINIGAME_TEMPLATES else \
            "HOOK_PASSES, GATHER_IMMUNE, NO_LIFT" if kind in BLADE_FX_TEMPLATES else ""
    out = []
    for token in [t.strip().upper() for t in given.split(",") if t.strip()]:
        if token in ("0", "NONE"):
            continue
        match = [n for n in names if token in (n, n[len("MOD_ACTOR_"):], aliases.get(n))]
        if not match:
            die(f"no trait {token}: the traits are {', '.join(n[len('MOD_ACTOR_'):] for n in names)} (mod_actor.h)")
        out.append(aliases.get(match[0], match[0]))
    return " | ".join(out) or "0"


def traits_row(text, slot, actor_id, traits, about):
    rows = list(re.finditer(r"^    /\* 0x([0-9A-F]+) \*/ \{ (ACTOR_\w+),[^\n]*\n", text, re.M))
    if not rows:
        die("can't find the actor traits table's rows (src/code/z_mod_actor.c)")
    columns = [m.group(0).find("//") for m in rows if m.group(0).find("//") > 0]
    column = max(set(columns), key=columns.count)
    row = f"    /* 0x{slot:03X} */ {{ {actor_id}, 0, 0, {traits} }},"
    row = row.ljust(column - 1) + f" // {about}\n"
    after = [m for m in rows if int(m.group(1), 16) < slot]
    at = after[-1].end() if after else rows[0].start()
    return text[:at] + row + text[at:]


SPAWN = MOD / "src/code/z_mod_boss_spawn.c"
TABLE_END = "    // (The end of the table: new lines go above this one)\n"
SAVE_MAX = 13  # MODBOSS_SAVE_MAX (mod_boss_spawn.h): the bosses modSave has room for


def boss_lines(text, actor_id, about):
    """The kit's tables (src/code/z_mod_boss_spawn.c) with a new boss's lines: its encounter, off until it's given its
    place, and its save line, at the end (a save line's place is its bytes in every file's modSave)"""
    encounters = text.find("static const ModBossEncounter sEncounters[] = {")
    saves = text.find("static const ModBossSaveLine sBossSaves[] = {")
    if encounters < 0 or saves < 0:
        die("can't find the boss kit's encounter and save tables (src/code/z_mod_boss_spawn.c)")
    enc_end = text.find(TABLE_END, encounters)
    save_end = text.find(TABLE_END, saves)
    if enc_end < 0 or save_end < 0 or not encounters < enc_end < saves < save_end:
        die("can't find the ends of the boss kit's encounter and save tables (src/code/z_mod_boss_spawn.c)")
    place = len(re.findall(r"^    /\* (\d+) \*/ \{", text[saves:save_end], re.M))
    if place >= SAVE_MAX:
        die(f"the boss kit's save table is full ({SAVE_MAX} lines): modSave needs room for more first")
    encounter = (f"    // {about}: off until it's given its place (mod_boss_spawn.h, \"Encounters\"): when it comes\n"
                 f"    // (MODBOSS_ENC_*), where (MODBOSS_AT_*, its pos and yaw), and its condition (its scene first)\n"
                 f"    // (Its condition: scene, flags, half-days, time from and to, forms, mask, a flag needed and one\n"
                 f"    // not, room, spawn, item, stage from and to), and whose story (0: its own)\n"
                 f"    {{ {actor_id}, 0, MODBOSS_ENC_OFF, MODBOSS_AT_GROUND, 0, 0, {{ 0.0f, 0.0f, 0.0f }}, 0, 0.0f,\n"
                 f"      {{ SCENE_00KEIKOKU, MODBOSSCOND_NOT_BEATEN, 0, 0, 0, 0, 0, {{ MOD_FLAG_NONE, 0 }},\n"
                 f"        {{ MOD_FLAG_NONE, 0 }}, 0, 0, 0, 0, 0 }}, 0 }},\n")
    save = (f"    // {about}: its stage lasts the cycle (a checkpoint through owl saves)\n"
            f"    /* {place} */ {{ {actor_id}, MODBOSS_KEEP_CYCLE }},\n")
    return text[:enc_end] + encounter + text[enc_end:save_end] + save + text[save_end:]


def budget_line(text, ovl, kb):
    # (An entry's comment may go on over lines of its own: a new line goes after the whole entry)
    lines = list(re.finditer(r'^    "(ovl_\w+)": [^\n]*\n(?:[ ]+#[^\n]*\n)*', text, re.M))
    if not lines:
        die("can't find the overlays' budgets (tools/check_sizes.py)")
    if any(m.group(1) == ovl for m in lines):
        die(f"{ovl} already has a size budget")
    column = lines[0].group(0).index("#")
    line = f'    "{ovl}": {kb} * 1024,'.ljust(column) + \
        "# new: a starting budget; once it's built, set it about 10% above its size\n"
    after = [m for m in lines if m.group(1).lower() < ovl.lower()]
    at = after[-1].end() if after else lines[0].start()
    return text[:at] + line + text[at:]


def object_budget_line(text, segment, kb):
    """A size budget line in tools/check_sizes.py for the mod's own object `segment` (object_mod_<name>), among the
    objects' lines (after the overlays' when it's the first)"""
    entry = r'^    "({}\w+)": [^\n]*\n(?:[ ]+#[^\n]*\n)*'
    lines = list(re.finditer(entry.format("object_mod_"), text, re.M))
    anchor = lines or list(re.finditer(entry.format("ovl_"), text, re.M))
    if not anchor:
        die("can't find the size budgets (tools/check_sizes.py)")
    if any(m.group(1) == segment for m in lines):
        die(f"{segment} already has a size budget")
    column = anchor[0].group(0).index("#")
    line = f'    "{segment}": {kb} * 1024,'.ljust(column) + \
        "# new: a starting budget; once it's built, set it about 10% above its size\n"
    after = [m for m in lines if m.group(1).lower() < segment.lower()]
    at = after[-1].end() if after else (lines[0].start() if lines else anchor[-1].end())
    return text[:at] + line + text[at:]


def input_owner(changes, owner, about):
    header = MOD / "src/mod_input.h"
    text = changes.read(header)
    if re.search(rf"\b{owner}\b", text):
        die(f"{owner} is already an input owner")
    text = text.replace("    MODINPUT_OWNER_MAX\n", f"    {owner},\n    MODINPUT_OWNER_MAX\n", 1)
    changes.write(header, text)
    table = MOD / "src/code/z_mod_input.c"
    text = changes.read(table)
    m = re.search(r"static const u8 sOwners\[\] = \{\n.*?\n\};\n", text, re.S)
    if not m:
        die("can't find sOwners (src/code/z_mod_input.c)")
    at = m.end() - len("};\n")
    row = f"    // A to challenge it (its Wait), only while no one else has A, like the first boss's statue\n" \
          f"    /* {owner} */ MODINPUT_OWNER_LINE(1, 0, \"{about}\"),\n"
    changes.write(table, text[:at] + row + text[at:])


def place_flag_name(name, suffix="DONE"):
    """An event's place flag: MOD_PLACE_FLAG_<NAME>_DONE (a person's: _GIVEN)"""
    return f"MOD_PLACE_FLAG_{name.upper()}_{suffix}"


def place_row(changes, name, about, suffix="DONE", what="solved this cycle (its chest is out)", keep=False):
    """An event's place flag (a person's), a cycle row of the save-flag registry's PLACES (the first free cycle bit;
    `keep`: a keep row, the first free keep bit, for what outlives the Song of Time): its name"""
    sys.path.insert(0, str(MOD / "tools"))
    import mod_flags  # noqa: E402

    path = MOD / "tools/mod_flags.py"
    text = changes.read(path)
    flag = place_flag_name(name, suffix)
    if f'"{flag}"' in text:
        die(f"{flag} is already a row of tools/mod_flags.py")
    lifetime = "KEEP" if keep else "CYCLE"
    # The rows already written in this command's changes count too (an actor may take two)
    taken = {int(bit) for bit in re.findall(r'^\s*place\("\w+", (\d+),', text, re.M)}
    free = [bit for bit in mod_flags.free_places(mod_flags.PLACES, getattr(mod_flags, lifetime)) if bit not in taken]
    if not free:
        die(f"the save-flag registry has no {lifetime.lower()} place flag left (mod_save.h's placeFlags): a new field "
            "in modSave first")
    m = re.search(r"^PLACES = \[\n(.*?)^\]\n", text, re.S | re.M)
    if not m:
        die("can't find the place flags (PLACES = [ ... ]) in tools/mod_flags.py")
    row = (f'    place("{flag}", {free[0]}, {lifetime}, "{name.lower()}",\n'
           f'          "{about}: {what}"),\n')
    at = m.end() - len("]\n")
    changes.write(path, text[:at] + row + text[at:])
    return flag


# A person's texts as new-actor --kind npc writes them (new-text's, their defines in its header: stand-in words, to make
# its own): (name, boxes, what it is, options). Its conversation (npc.c.in's sTalk) names each
NPC_TEXTS = [
    ("HELLO", ["Hello! What brings you here?"], "its greeting, a question",
     {"choices": ["Just saying hi", "Got a gift for me?", "Look at this!"]}),
    ("GIFT", ["Here, take this. It isn't much,\\nbut it's yours!"], "its gift", {}),
    ("ALREADY", ["That was all I had to give,\\nI'm afraid. Come back some other\\ntime!"], "its gift given", {}),
    ("SHOW", ["Oh? What have you got there?\\nLet me see it!"], "asking to see an item", {}),
    ("SHOWN", ["My, my! Isn't that something.\\nThank you for showing me!"], "an item shown", {}),
    ("NOTHING", ["Nothing? Well, never mind, then."], "nothing shown", {}),
]
NPC_HINT = ("ABOUT", ["One of the people of these parts.\\nWhy not have a word?"], "Tatl's hint on it")
# A person's variants (6.4), new-actor --kind npc's options and npc.c.in's `@if` blocks: hours (src/mod_schedule.h), and
# a shop (src/mod_shop.h)
NPC_TAGS = ("schedule", "shop")
# A shopkeeper's texts instead of a person's (new-actor --kind npc --shop): its own boxes, and each item's box with the
# shop's three choices in the order the kit reads them (MODSHOP_CHOICE_BUY, _NEXT, _LEAVE: mod_shop.h)
SHOP_CHOICES = ["I'll buy it", "Something else", "No thanks"]
NPC_SHOP_TEXTS = [
    ("WELCOME", ["Welcome, welcome! Have a look at\\nwhat I've got for sale."], "its welcome", {}),
    ("POTION", ["Red Potion: 20 Rupees."], "its red potion's box", {"choices": SHOP_CHOICES}),
    ("ARROWS", ["Ten arrows: 10 Rupees."], "its arrows' box", {"choices": SHOP_CHOICES}),
    ("HEART", ["A Piece of Heart: 50 Rupees!"], "its piece of heart's box", {"choices": SHOP_CHOICES}),
    ("NO_ROOM", ["Oh, you can't carry any more of\\nthat, I'm afraid."], "Link can't carry it", {}),
    ("NO_MONEY", ["You haven't got enough Rupees\\nfor that, I'm afraid."], "not enough rupees", {}),
    ("THANKS", ["Thank you! Come again!"], "its thanks", {}),
    ("SOLD_OUT", ["I'm all sold out! Come back some\\nother time."], "nothing left", {}),
    ("CLOSED", ["I'm closed now. Come back in the\\nmorning!"], "away from its counter", {}),
]
NPC_SHOP_HINT = ("ABOUT", ["A shopkeeper. See what there is\\nfor sale!"], "Tatl's hint on it")


# The flag a remake never keeps of the vanilla actor's (remake_values)
LOCK_ON_DISABLED = "ACTOR_FLAG_LOCK_ON_DISABLED"


def remake_values(original, decomp):
    """new-actor --remake ACTOR_X: what a remake of a person of the game's takes from the vanilla actor's file, as
    (its --body, its scale, the template's REMAKE_* values, its traits row's traits or None). Its profile's category
    (a person's, ACTORCAT_NPC), flags (never ACTOR_FLAG_LOCK_ON_DISABLED: Tatl's hint on it) and object; the skeleton and first animation of its SkelAnime_Init* call; its
    ColliderCylinderInit's radius and height; its Actor_SetScale and its focus (Actor_SetFocus, or its focus.pos.y
    raised by hand); the mass of its CollisionCheckInfoInit (or Init2), so Link can't shove a person the game made
    immovable; its traits row, if it has one"""
    table = (decomp / ACTOR_TABLE).read_text()
    m = re.search(rf"DEFINE_ACTOR\(\s*(\w+)\s*,\s*{re.escape(original)}\s*,[^\n]*", table)
    if not m or "// Mod" in m.group(0):
        die(f"--remake {original}: an actor of the game's own (DEFINE_ACTOR in the actor table, not a // Mod line)")
    source = decomp / "src/overlays/actors" / f"ovl_{m.group(1)}" / f"z_{m.group(1).lower()}.c"
    if not source.exists():
        die(f"--remake {original}: no {rel(source)}")
    text = source.read_text(errors="replace")
    profile = re.search(r"ActorProfile \w+_Profile = \{(.*?)\};", text, re.S)
    fields = [f.strip() for f in re.sub(r"/\*.*?\*/", "", profile.group(1), flags=re.S).split(",")] if profile else []
    if len(fields) < 4:
        die(f"--remake {original}: can't read its profile in {rel(source)}")
    category, flags, obj = fields[1], fields[2], fields[3]
    if category != "ACTORCAT_NPC":
        die(f"--remake {original}: its profile's category is {category}: --kind npc remakes a person (ACTORCAT_NPC)")
    if flags == "FLAGS":
        d = re.search(r"^#define FLAGS\s+(.*?)(?<!\\)$", text, re.M | re.S)
        flags = re.sub(r"\s*\\\n\s*", " ", d.group(1)).strip() if d else "0"
    # Never ACTOR_FLAG_LOCK_ON_DISABLED: the remake has Tatl's hint on it (its Init's ModTatl_SetHint), which Player
    # reads only off the actor Link's locked on to (z_player.c's Player_ActionHandler_Talk), and a lock-on is refused
    # on an actor with it (check_places.py refuses a remake that keeps it)
    kept = [f for f in re.sub(r"[()]", " ", flags).replace("|", " ").split() if f != LOCK_ON_DISABLED]
    flags = " | ".join(kept) if kept else "0"
    skel = re.search(r"SkelAnime_Init\w*\(\s*play\s*,\s*&this->skelAnime\s*,\s*&(\w+)\s*,\s*&?(\w+)", text)
    if not skel or skel.group(2) == "NULL":
        die(f"--remake {original}: no SkelAnime_Init* call with a skeleton and a first animation in {rel(source)}: a "
            "body drawn otherwise is remade by hand (new-actor --kind npc --body)")
    cyl = re.search(r"ColliderCylinderInit\w*\s+\w+\s*=\s*\{.*?\{\s*(\d+)\s*,\s*(\d+)\s*,\s*-?\d+\s*,\s*\{[^}]*\}\s*\}"
                    r"\s*,?\s*\};", text, re.S)
    scale = re.search(r"Actor_SetScale\(\s*(?:&this->actor|thisx)\s*,\s*([0-9.]+)f?\s*\)", text)
    focus = re.search(r"Actor_SetFocus\(\s*(?:&this->actor|thisx)\s*,\s*([0-9.]+)f?\s*\)", text) or \
        re.search(r"(?:this->actor\.|thisx->)focus\.pos\.y\s*\+=\s*([0-9.]+)f?\s*;", text)
    # Its mass: CollisionCheckInfoInit2's fifth field, or CollisionCheckInfoInit's fourth (none: 0, as Actor_Init
    # leaves it)
    mass = re.search(r"CollisionCheckInfoInit2\s+\w+\s*=\s*\{(?:\s*-?\w+\s*,){4}\s*(\w+)\s*\}", text) or \
        re.search(r"CollisionCheckInfoInit\s+\w+\s*=\s*\{(?:\s*-?\w+\s*,){3}\s*(\w+)\s*\}", text)
    traits = re.search(rf"\{{\s*{re.escape(original)},\s*0,\s*\w+,\s*([^}}]+)\}}",
                       (MOD / "src/code/z_mod_actor.c").read_text())
    values = {"REMAKE": original, "REMAKE_FLAGS": flags, "REMAKE_RADIUS": cyl.group(1) if cyl else "18",
              "REMAKE_HEIGHT": cyl.group(2) if cyl else "64",
              "REMAKE_EYES": f"{float(focus.group(1)):.1f}" if focus else "58.0",
              "REMAKE_MASS": mass.group(1) if mass else "0"}
    return (f"{obj}:{skel.group(1)}:{skel.group(2)}", float(scale.group(1)) if scale else 0.01, values,
            ",".join(p.strip() for p in traits.group(1).split("|")) if traits else None)


def npc_tags(args):
    """A person's variants new-actor was asked for (--schedule, --shop)"""
    return tuple(tag for tag in NPC_TAGS if getattr(args, tag, False))


def person_files(changes, decomp, name, about, ovl_dir, tags=(), skel=None, remake=None):
    """A person's texts, its gift's place flag (a shopkeeper's: what it sells once ever) and, drawn without a skeleton
    (--plain), its model's generator (tools/gen_<name>_model.py, from tools/templates/person.py.in, with its
    check_generated line): (flag, script, model), the last two None for a skeleton. With variants (`tags`: hours, a
    shop), its overlay's files written again with their blocks (and its skeleton's, `skel`; a remake's, `remake`)"""
    values = actor_values(name, "", "npc", about, "")
    header = ovl_dir / (values["FILE"] + ".h")
    texts, hint = NPC_TEXTS, NPC_HINT
    if tags:
        values = {**actor_values(name, f"ACTOR_{name.upper()}", "npc", about, f"MODINPUT_OWNER_{name.upper()}",
                                 skel=skel), **(remake or {})}
        c, h = NPC_TEMPLATES["npc"]
        both = tags + skeleton_tags("npc", skel) + ("remake",) * bool(remake)
        changes.write(ovl_dir / (values["FILE"] + ".c"), render(c, values, "npc", both))
        changes.write(header, render(h, values, "npc", both))
    if "shop" in tags:
        texts, hint = NPC_SHOP_TEXTS, NPC_SHOP_HINT
        flag = place_row(changes, name, about, "SOLD", "its piece of heart sold (once ever)", keep=True)
    else:
        flag = place_row(changes, name, about, "GIVEN", "its gift given this cycle")
    for text, boxes, what, options in texts:
        text_changes(changes, decomp, f"MOD_{name.upper()}_TEXT_{text}", boxes, header, about=f"{about}: {what}",
                     **options)
    text, boxes, what = hint
    text_changes(changes, decomp, f"MOD_{name.upper()}_HINT_{text}", boxes, header, about=f"{about}: {what}",
                 hint=True)
    if skel:
        return flag, None, None
    script = MOD / "tools" / f"gen_{values['LOWER']}_model.py"
    model = ovl_dir / (values["FILE"] + "_model.inc.c")
    changes.new(script, render("person.py.in", {"NAME": name, "SHAPE": values["SHAPE"], "UPPER": values["UPPER"],
                                                "OUT": rel(model), "SCRIPT": script.name, "ABOUT": about}))
    check_line(changes, script.name, model)
    return flag, script, model


def blade_fx_line(changes, blade, flat, actor_id):
    """A blade's effects' actor's line (new-actor --kind blade_fx --blade LINE [--flat]): (its MOD_BLADE_ id, the column
    written), its column (fx, or fxFlat with --flat) set to `actor_id` in src/mod_blades.def. Refused: a line that
    isn't there, a column already set (a line's effects are one actor), --flat on a line that never flattens"""
    ident = blade.upper()
    ident = ident if ident.startswith("MOD_BLADE_") else "MOD_BLADE_" + ident
    lines = blade_lines()
    line = next((c for c in lines if c["blade"] == ident), None)
    if line is None:
        die(f"--blade {blade}: no line {ident} in src/mod_blades.def (tools/kit.py list blades)")
    column = "fxFlat" if flat else "fx"
    if flat and "MOD_BLADE_FLATTENS" not in line["flags"]:
        die(f"--flat: {ident} never flattens (no MOD_BLADE_FLATTENS): its effects are its fx (no --flat)")
    if line[column] != "0":
        die(f"{ident}'s {column} is {line[column]} already: a line's effects are one actor (make that one do more)")
    path = MOD / "src/mod_blades.def"
    text = changes.read(path)
    columns = blade_columns()
    at = column_offsets(text, ident, columns)
    start, end = at[columns.index(column)]
    changes.write(path, text[:start] + actor_id + text[end:])
    return ident, column


def column_offsets(text, ident, columns):
    """[(start, end)] of each column's value of the MOD_BLADE( line `ident` in a def file's text (its comments
    blanked for the search, the text itself kept), each stripped"""
    plain = re.sub(r"/\*.*?\*/|//[^\n]*", lambda m: " " * len(m.group(0)), text, flags=re.S)
    m = re.search(r"^MOD_BLADE\(\s*" + ident + r"\s*,", plain, re.M)
    if not m:
        die(f"can't find {ident}'s line in src/mod_blades.def")
    out, depth, begin = [], 0, plain.index("(", m.start()) + 1
    for i in range(begin, len(plain)):
        ch = plain[i]
        if ch == "(":
            depth += 1
        elif ch == ")" and depth:
            depth -= 1
        elif ch in ",)" and depth == 0:
            value = plain[begin:i]
            lead = len(value) - len(value.lstrip())
            out.append((begin + lead, begin + len(value.rstrip())))
            begin = i + 1
            if ch == ")":
                break
    if len(out) != len(columns):
        die(f"{ident}'s line in src/mod_blades.def has {len(out)} columns, MOD_BLADE has {len(columns)}")
    return out


def new_actor(args):
    decomp = args.decomp
    require_saved(decomp)
    name, kind = args.name, args.kind
    if not re.fullmatch(r"[A-Z][a-z0-9]*(_[A-Z][A-Za-z0-9]*)+", name):
        die(f"{name}: an actor's name is like the game's, Prefix_Name (En_Foo, Boss_Foo, Obj_Foo_Bar)")
    if kind in BOSSES and not name.startswith("Boss_"):
        print(f"note: the game's and the mod's bosses are Boss_*; {name} is a boss all the same")
    actor_id = "ACTOR_" + name.upper()
    ovl_dir = MOD / "src/overlays/actors" / f"ovl_{name}"
    table_path = decomp / ACTOR_TABLE
    table_text = table_path.read_text()
    if re.search(rf"\b{actor_id}\b", table_text) or ovl_dir.exists():
        die(f"{name} already exists ({actor_id} in the actor table, or src/overlays/actors/ovl_{name}/)")
    free = free_slots(decomp)
    if args.slot is not None:
        slot = int(args.slot, 16)
        if slot not in free:
            die(f"slot 0x{slot:03X} isn't free (tools/kit.py slots lists the free ones)")
    elif free:
        slot = free[0]
    else:
        die("the actor table has no free slot left")
    about = args.about or name.replace("_", " ")
    owner = f"MODINPUT_OWNER_{name.upper()}"
    for flag, tag in (("--model", "model"), ("--object", "object"), ("--foreign", "foreign")):
        if getattr(args, tag) and not template_draws(kind, tag):
            drawn = [k for k in KINDS if template_draws(k, tag)]
            die(f"{flag} is for an actor whose template draws one ({', '.join(drawn)}: tools/templates/"
                f"{actor_templates(kind)[0]} has no @if {tag} blocks): a {kind} draws its model itself (tools/kit.py "
                f"new-model ... --actor {name}, then its Draw)")
    if args.quest and kind not in MINIGAME_TEMPLATES:
        die("--quest is for a minigame (--kind minigame): the quest it belongs to")
    blade = getattr(args, "blade", None)
    flat = getattr(args, "flat", False)
    if (blade or flat) and kind not in BLADE_FX_TEMPLATES:
        die(f"--blade and --flat are a blade's effects' actor's (--kind blade_fx): a {kind} is no blade's")
    if kind in BLADE_FX_TEMPLATES and not blade:
        die("--kind blade_fx is a blade's effects' actor: --blade LINE names its line (tools/kit.py list blades), "
            "--flat for its effects while it's flat")
    remake = None
    if args.remake:
        if kind not in NPC_TEMPLATES:
            die(f"--remake is a person's (--kind npc): a {kind} remakes nothing")
        if args.model or args.object or args.skeleton or args.body or args.plain:
            die("--remake: its body is the vanilla actor's (an implied --body): no --model, --object, --skeleton, "
                "--body or --plain")
        original = args.remake.upper()
        original = original if original.startswith("ACTOR_") else "ACTOR_" + original
        args.body, scale, remake, traits_of = remake_values(original, decomp)
        args.scale = scale if args.scale is None else args.scale
        if args.traits is None and traits_of is not None:
            args.traits = traits_of
        print(f"new-actor --remake: {original}'s body --body {args.body} at --scale {args.scale:g}, its cylinder "
              f"{remake['REMAKE_RADIUS']} x {remake['REMAKE_HEIGHT']}, its mass {remake['REMAKE_MASS']}, its focus "
              f"{remake['REMAKE_EYES']} up"
              + (f", its traits row's {traits_of}" if traits_of is not None else ""))
    solid, keep = getattr(args, "solid", False), getattr(args, "keep", False)
    if (solid or keep) and kind not in EVENT_TEMPLATES:
        die(f"--solid and --keep are an event's (--kind event): a {kind} has {'no seal' if solid else 'no place flag'} "
            "of the template's")
    if solid and args.foreign:
        die("--solid with --foreign: a seal draws its own shape or an object of the mod's own (--object); a piece of "
            "another game's is drawn by an actor of its own")
    event_tags, event_values, traits_kind = event_variant(solid, keep, args.object, args.foreign) \
        if kind in EVENT_TEMPLATES else ((), {}, kind)
    traits = parse_traits(args.traits, traits_kind)
    if args.plain and (args.model or args.object or args.skeleton or args.body):
        die("--plain is a character without a skeleton: no --skeleton or --body (a --model or --object is plain "
            "already)")
    if args.plain and kind not in RIG_KINDS:
        die(f"--plain is for a kind that starts on a skeleton ({', '.join(RIG_KINDS)}): a {kind} has none")
    # A character starts on the skeleton kit: a rig of its own unless it's told otherwise
    fresh = None
    if kind in RIG_KINDS and not (args.model or args.object or args.skeleton or args.body or args.plain or
                                  args.foreign):
        args.skeleton = f"{name.lower()}_body"
        if (MODELS / f"{args.skeleton}.py").exists():
            die(f"tools/models/{args.skeleton}.py is there already: --skeleton {args.skeleton} animates it, or "
                f"--plain starts {name} without a skeleton")
        fresh = rig_description(args.skeleton, f"{about}'s body (a stand-in)", "overlay", name, RIG_KINDS[kind])
    skel = None
    if args.skeleton or args.body:
        if kind not in skeleton_kinds():
            die(f"--{'skeleton' if args.skeleton else 'body'} is for a kind whose template animates a skeleton "
                f"({', '.join(skeleton_kinds())}): the {kind} template has no @if skeleton blocks yet "
                "(tools/templates/actor.c.in's are the model)")
    if args.scale is not None and not args.body:
        die("--scale is --body's: an imported model's scale is its description's")
    if fresh:
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "tools/models").mkdir(parents=True)
            (Path(d) / "tools/models" / f"{args.skeleton}.py").write_text(fresh)
            _, skel = skeleton_values(args.skeleton, d)
    elif args.skeleton:
        _, skel = skeleton_values(args.skeleton)
    elif args.body:
        skel = body_values(name, args.body, args.scale if args.scale is not None else 0.01, decomp)
    stream = getattr(args, "stream", False)
    if stream:
        if kind not in STREAM_KINDS:
            die(f"--stream is for a {' or '.join(STREAM_KINDS)} (tools/templates/{STREAM_TEMPLATES[0]}): a {kind}'s "
                "template names its object in its profile; stream one by hand on the look kit (src/mod_look.h), as "
                "the first boss's looks and the colossus are")
        if not (args.object or (skel and skel["SKEL_OUTPUT"] == "object")):
            die("--stream streams an object of the mod's own: --object NAME, or --skeleton NAME of a model whose output "
                "is an object (new-model --object); a model in the overlay (--model, a --skeleton of its own, a rig) "
                "is in its memory already, and a --body of the game's is named in its profile")
    if getattr(args, "root", None) and not args.foreign:
        die("--root is --foreign's: the display list of the piece it draws")
    if args.foreign and stream:
        die("--stream streams an object of the mod's own: a piece of another game's is named in its profile")
    foreign_values = foreign_draw_values(args.foreign, getattr(args, "root", None)) if args.foreign else None
    tags = npc_tags(args)
    if tags and kind not in NPC_TEMPLATES:
        die(f"--{' --'.join(tags)}: a person's (--kind npc), not a {kind}'s")

    changes = Changes()
    if args.model:
        model_actor(changes, args.model, name)
    if args.object:
        model_object_line(args.object, drawn=True)
    if fresh:
        changes.new(MODELS / f"{args.skeleton}.py", fresh)
        for flag in ((), ("--header",)):
            check_line(changes, " ".join(("import_model.py",) + flag + (args.skeleton,)),
                       ovl_dir / f"{args.skeleton}_model.{'h' if flag else 'inc.c'}")
    elif skel and skel["SKEL_OUTPUT"] == "object":
        model_object_line(args.skeleton)
    elif skel and skel["SKEL_OUTPUT"] != "body":
        model_actor(changes, args.skeleton, name, skeleton=True)
    old = actor_lines(table_text)[slot][3]
    line = f"/* 0x{slot:03X} */ DEFINE_ACTOR({name}, {actor_id}, ALLOCTYPE_NORMAL, \"{name}\") // Mod"
    changes.write(table_path, table_text.replace(old + "\n", line + "\n", 1))
    extra = minigame_changes(changes, name, about, args.quest, decomp, args.trial_slot) \
        if kind in MINIGAME_TEMPLATES else None
    if kind in BLADE_FX_TEMPLATES:
        ident, column = blade_fx_line(changes, blade, flat, actor_id)
        extra = {"BLADE": ident, "FX_COLUMN": column, "FLAT_FLAG": " --flat" * flat}
    for file, text in actor_files(name, actor_id, kind, about, owner, model=args.model, obj=args.object, skel=skel,
                                  extra={**(extra or {}), **(remake or {}), **event_values}, stream=stream,
                                  tags=("remake",) * bool(remake) + event_tags, foreign=foreign_values).items():
        changes.new(ovl_dir / file, text)
    traits_path = MOD / "src/code/z_mod_actor.c"
    changes.write(traits_path, traits_row(changes.read(traits_path), slot, actor_id, traits, about))
    sizes = MOD / "tools/check_sizes.py"
    changes.write(sizes, budget_line(changes.read(sizes), f"ovl_{name}",
                                     START_BUDGET["boss" if kind in BOSSES else "npc" if kind in NPC_TEMPLATES
                                                  else "other"] + START_BUDGET_NPC_MORE * len(tags) +
                                     START_BUDGET_RIG_MORE * bool(fresh)))
    if kind == "boss":
        input_owner(changes, owner, about)
    if kind in BOSSES:
        changes.write(SPAWN, boss_lines(changes.read(SPAWN), actor_id, about))
    if kind in EVENT_TEMPLATES:
        flag = place_row(changes, name, about, what=("given way" if solid else "solved (its chest is out)") +
                         (", for good" if keep else " this cycle"), keep=keep)
    if kind in SOLID_TEMPLATES or solid:
        shape = name.replace("_", "")
        piece = ovl_dir / f"z_{name.lower()}_piece.inc.c"
        shape_row(changes, shape, about)
        check_line(changes, f"gen_solid_pieces.py --shape {shape}", piece)
    if kind in NPC_TEMPLATES:
        flag, model_script, model = person_files(changes, decomp, name, about, ovl_dir, tags, skel, remake)

    shown = tags + ("stream",) * stream + ("solid",) * solid + ("keep",) * keep
    print(f"new-actor: {name} ({kind}{''.join(' --' + tag for tag in shown)}) in slot 0x{slot:03X}, traits {traits}")
    changes.apply()
    print("  " + write_patch(decomp))
    print("  " + run_tool(MOD / "tools/gen_spec_overlays.py", "--decomp", decomp, MOD / "spec/mod_overlays.inc"))
    if kind in EVENT_TEMPLATES or kind in NPC_TEMPLATES:
        print("  " + run_tool(MOD / "tools/mod_flags.py", MOD / "src/mod_flags.h"))
    if kind in NPC_TEMPLATES and model_script:
        model_script.chmod(0o755)
        print("  " + run_tool(model_script, model))
    if kind in SOLID_TEMPLATES or solid:
        print("  " + run_tool(SOLID_GEN, "--shape", shape, piece))
    if args.model:
        print("  " + run_tool(IMPORTER, args.model, ovl_dir / f"{args.model}_model.inc.c"))
    if skel and skel["SKEL_OUTPUT"] not in ("object", "body"):
        print("  " + run_tool(IMPORTER, args.skeleton, ovl_dir / f"{args.skeleton}_model.inc.c"))
        print("  " + run_tool(IMPORTER, "--header", args.skeleton, ovl_dir / f"{args.skeleton}_model.h"))
    steps = [
        f"Make it what it is in src/overlays/actors/ovl_{name}/: the template's rules are commented with their "
        "commits; keep them.",
        "Its model and title card from a generator in tools/ on modelkit and texkit (and a check_generated line in "
        "scripts/check.sh); its text with tools/kit.py new-text.",
        f"Check its traits row (src/code/z_mod_actor.c): {traits}.",
        "Run scripts/check.sh, then set its size budget (tools/check_sizes.py) about 10% above the size it prints.",
        "Spawn it from its story (a module's onSceneStart or its summoner), and add it to the README and "
        "docs/how-it-works.md.",
    ]
    if kind == "room_boss":
        steps[-1] = ("Give its encounter line (src/code/z_mod_boss_spawn.c, sEncounters) its place: its scene and "
                     "room (MODBOSS_ENC_ON_ENTER with MODCOND_ROOM, at its spot in the room), or put it in the "
                     "room's actor list: a room whose ways out tools/kit.py room SCENE_X prints as more than "
                     "MODBOSS_ROOM_WAYS can't be sealed. Pick its chest flag from the scene's free ones (tools/kit.py room SCENE_X --flags). Add it to "
                     "the README and docs/how-it-works.md.")
        steps[2:2] = ["Its fight: docs/boss-kit.md's \"A fight in a room\" (its seal, its adds, its rewards; a theme "
                      "with tools/kit.py new-seq)."]
    if kind == "boss":
        steps[-1] = ("Give its encounter line (src/code/z_mod_boss_spawn.c, sEncounters) its place: when it comes, "
                     "where, and its condition (scene, time, stage...); or summon it from its story. Its save line "
                     "(sBossSaves) keeps its stage for the cycle. Add it to the README and docs/how-it-works.md.")
    if kind in EVENT_TEMPLATES:
        steps[1] = "Its text with tools/kit.py new-text; a model (a generator in tools/ on modelkit) only if it shows."
        steps[-1] = (f"Place it with a line of the scene additions table, once scripts/check.sh (or scripts/setup.sh) "
                     f"has copied it into the decomp: tools/kit.py new-place add SCENE_X --room N --actor {actor_id} "
                     f"--params 0xNNNN --pos x,y,z --rot 0,y,0, its params a number, "
                     f"{'its switch' if solid else '(chest << 7) | switch'}, as "
                     f"{name.upper()}_PARAMS in its header makes them (the table can't name the macro). tools/kit.py "
                     f"room SCENE_X --flags prints the switch and chest flags the scene's actors name, and the free "
                     f"ones by range: pick free ones. Its saved state is {flag} (tools/mod_flags.py, "
                     + ("a keep row: the Song of Time leaves it set). " if keep else
                        "a cycle row: a keep row instead, from its free keep bits, if it should outlive the Song of "
                        "Time; --keep writes one). ") + "Add it to the README and docs/how-it-works.md.")
        steps[2:2] = ["Its puzzle: docs/adding-things.md's \"A puzzle or event\" (what it waits for, its cutscene on "
                      "the side gate, its flag, its reward)."]
        if solid:
            steps[1] = (f"Its collision: the shape {shape} in tools/gen_solid_pieces.py (a stand-in stone block; the "
                        "collision-only Screen shape for one seen through, drawn as its object), then "
                        f"tools/gen_solid_pieces.py --shape {shape} {rel(piece)}; its text with tools/kit.py new-text.")
    if kind in MINIGAME_TEMPLATES:
        steps[1] = (f"Its texts ({extra['TEXT']}_OFFER, _WON, _LOST in its header, written in "
                    "assets/text/mod_message_data.h: make them what it says); a model (a generator in tools/ on "
                    "modelkit) for the person and its mark.")
        steps[-1] = (f"Place it where its game is played: in a room of a scene of the mod's own, a Place in its "
                     f"description (tools/scenes/); in a vanilla room, tools/kit.py new-place add SCENE_X --room N "
                     f"--actor {actor_id} --pos x,y,z --rot 0,y,0 once scripts/check.sh has copied it into the "
                     f"decomp. Its mark is {name.upper()}_MARK_DIST ahead of where it faces. Add it to the README "
                     "and docs/how-it-works.md.")
        steps[2:2] = [f"Its game: docs/adding-things.md's \"A minigame\" (its rules, its timer, its score, how it "
                      f"ends, its rewards; its best is kept in {extra['GAME']}'s slot of src/mod_games.def, "
                      f"{'MODGAME_BEST_HIGH: change it there if a lower score is better' }"
                      + (f"; its quest is {extra['QUEST']}, begun when its game begins and done when it's won)."
                         if extra["QUEST"] != "MOD_QUEST_NONE" else
                         "; it belongs to no quest: tools/kit.py new-quest, then its header's _QUEST).")]
    if kind in SOLID_TEMPLATES:
        steps[1] = (f"Its model and collision: the shape {shape} in tools/gen_solid_pieces.py (a stand-in stone "
                    "block): make it what it is (its model's parts in colours, its collision's with surface presets, at most "
                    f"{MAX_SOLID_POLYS} polygons), then run tools/gen_solid_pieces.py --shape {shape} {rel(piece)}.")
        steps[-1] = (f"Place it with a line of the scene additions table, once scripts/check.sh (or scripts/setup.sh) "
                     f"has copied it into the decomp: tools/kit.py new-place add SCENE_X --room N --actor {actor_id} "
                     "--pos x,y,z --rot 0,y,0. Add it to the README and docs/how-it-works.md.")
        steps[2:2] = ["Its behaviour: docs/adding-things.md's \"A solid piece\" (attached from its update, refused "
                      "in a full room, frozen by a time stop with Link on it)."]
    if kind in ENEMY_TEMPLATES:
        steps[1] = ("Its model from a generator in tools/ on modelkit (and a check_generated line in scripts/check.sh), "
                    "drawn in place of the template's flame; a Tatl hint's text with tools/kit.py new-text.")
        steps[-1] = (f"Place it with a line of the scene additions table, once scripts/check.sh (or scripts/setup.sh) "
                     f"has copied it into the decomp: tools/kit.py new-place add SCENE_X --room N --actor {actor_id} "
                     "--params \"MODENEMY_PARAMS(0x00, 0x05, MODENEMY_STAY_SWITCH)\" --pos x,y,z --rot 0,y,0: what it "
                     "drops (one of the game's tables, 0x00 to 0x100 by 0x10, or MODENEMY_NO_DROP), the flag that keeps "
                     "it dead (the room's switch flag: tools/kit.py room SCENE_X --flags prints the free ones; or a place flag's "
                     "row name with MODENEMY_STAY_PLACE) and how (0: it comes back whenever its room loads, as the "
                     "game's enemies do). In a room of a scene of the mod's own, its Place's params are the same "
                     "MODENEMY_PARAMS(...). Add it to the README and docs/how-it-works.md.")
        steps[2:2] = ["Its fight: docs/adding-things.md's \"An enemy\" (what it notices, its attacks' table and their "
                      "tells, its damage table's lines, its drop and its flag; in a boss's fight, claimed)."]
    if kind in NPC_TEMPLATES:
        upper = name.upper()
        steps[0] = (f"Make it who it is in src/overlays/actors/ovl_{name}/: its conversation (sTalk, a line each of "
                    "src/mod_talk.h's: what it says, asks, gives, takes, tests and sets), its gift "
                    f"({upper}_GIFT). The template's rules are commented with their commits; keep them.")
        steps[1] = (f"Its words: its messages in assets/text/mod_message_data.h (MOD_{upper}_TEXT_*, stand-ins: say "
                    "them its way; new-text adds more, --choices for a question, --event for a box its actor goes on "
                    f"from), and Tatl's hint on it (MOD_{upper}_HINT_ABOUT). " +
                    (f"Its model: tools/{model_script.name} (a stand-in villager), made who it is, then run again."
                     if model_script else "Its body: its skeleton (below)."))
        steps[-1] = (f"Place it with a line of the scene additions table, once scripts/check.sh (or scripts/setup.sh) "
                     f"has copied it into the decomp: tools/kit.py new-place add SCENE_X --room N --actor {actor_id} "
                     "--pos x,y,z --rot 0,y,0 (tools/kit.py room SCENE_X shows the room: its spawns, actors and "
                     f"doors). Its saved state is {flag} (tools/mod_flags.py, a cycle row: a keep row instead, from "
                     "its free keep bits, for a gift given once ever). Add it to the README and "
                     "docs/how-it-works.md.")
        steps[2:2] = ["A person: docs/adding-things.md's \"A person\" (its conversation, its texts, Tatl, what the "
                      "mod does to people: the revolver kills one that isn't MOD_ACTOR_NOT_PERSON)."]
        if "shop" in tags:
            steps[0] = (f"Make it who it is in src/overlays/actors/ovl_{name}/: its stock (sStock, a line each of "
                        "src/mod_shop.h's: the item, its price, its box, sold once or not, on offer when, its model on "
                        "the counter), and its counter (its distance and height). The template's rules are commented "
                        "with their commits; keep them.")
            steps[1] = (f"Its words: its messages in assets/text/mod_message_data.h (MOD_{upper}_TEXT_*, stand-ins: "
                        "say them its way). An item's box is new-text --choices "
                        f"\"{SHOP_CHOICES[0]}\" \"{SHOP_CHOICES[1]}\" \"{SHOP_CHOICES[2]}\" (those three, in that "
                        f"order); Tatl's hint on it is MOD_{upper}_HINT_ABOUT. " +
                        (f"Its model: tools/{model_script.name} (a stand-in villager), made who it is, then run again."
                         if model_script else "Its body: its skeleton (below)."))
            steps[-1] = steps[-1].replace(
                "(tools/mod_flags.py, a cycle row: a keep row instead, from its free keep bits, for a gift given once "
                "ever)", "(tools/mod_flags.py, a keep row: what it sells once ever; a cycle row instead, from its free "
                "cycle bits, for once a cycle)")
            steps[3:3] = ["A shopkeeper: docs/adding-things.md's \"A shopkeeper\" (its stock, the game's items and "
                          f"the mod's, its counter: a solid piece placed {name.upper()}_COUNTER_AHEAD in front of it, "
                          f"its top {name.upper()}_COUNTER_TOP up, e.g. two MOD_SOLID_BLOCKs sunk 20 into the floor). "
                          f"What it sells once ever is {flag} (a keep row of tools/mod_flags.py)."]
        if "schedule" in tags:
            steps[3:3] = ["Its hours: docs/adding-things.md's \"A person with hours\" (sHours, a line each of "
                          "src/mod_schedule.h's: the days and hours, its scene and room, what it's doing, its path or "
                          "spot, a test; its paths, sPaths: its own points, from its home or in the world, or the "
                          "scene's own, MODPATH_SCENE(n), which tools/kit.py room prints). A person in two scenes is "
                          "placed in each, with the same table."]
    if args.model:
        steps[1] = (f"It draws the imported model {args.model} (tools/models/{args.model}.py, its file "
                    f"{args.model}_model.inc.c written by tools/import_model.py): change the model or its description, "
                    f"then tools/import_model.py {args.model} writes it again. Its text with tools/kit.py new-text.")
    if args.foreign:
        steps[1] = (f"It draws {foreign_values['FROOT']} of the piece {args.foreign} of another game's (its profile's "
                    f"object, OBJECT_MOD_{args.foreign.upper()}): it comes only once the object's asked for, by a place "
                    "line (its object is the profile's) or ModObject_Request before it's spawned, and never where the "
                    "player's ROMs didn't fill the piece (the object is refused). Every use of a FOREIGN_ define sits "
                    "in a function that asks ModForeign_Has first (docs/adding-things.md, \"A piece from another "
                    "game\").")
    if args.object:
        steps[1] = (f"It draws the object OBJECT_MOD_{args.object.upper()} (its profile's object): it comes only "
                    "once the object's asked for, by a room's object list, a place line (its object is the "
                    f"profile's) or ModObject_Request(play, OBJECT_MOD_{args.object.upper()}) before it's spawned. "
                    "Its text with tools/kit.py new-text.")
    if skel and skel["SKEL_OUTPUT"] == "body":
        obj = skel["BODY_OBJECT"]
        steps[1] = (f"It animates the game's own {skel['SKEL']} of {obj} (its profile's object), named by symbol "
                    f"(nothing of it in the repo), on the skeleton kit, drawn after {skel['BODY_SETUP']} "
                    f"({skel['BODY_SETUP_FROM']}). Its Idle plays {skel['SKEL_ANIM']} looping and {skel['SKEL_ANIM2']} "
                    "once every few seconds: make it what it does. It comes only once its object's in the room: a "
                    f"place line (its object is the profile's), a room of the mod's own naming it (Room(objects="
                    f"[\"{obj}\"])) or ModObject_Request(play, {obj}) before it's spawned; tools/kit.py object {obj} "
                    "--scene SCENE_X says what it costs of that scene's object space. Look at it in a real build "
                    "before anything is said of how it looks (its colours, a limb its vanilla actor hides). Its text "
                    "with tools/kit.py new-text.")
    elif fresh:
        steps[1] = (f"Its body is a stand-in rig of its own, tools/models/{args.skeleton}.py (tools/templates/rig.py.in's "
                    f"wooden puppet, at {RIG_KINDS[kind]:g} times its size), imported into its overlay "
                    f"({args.skeleton}_model.inc.c, {args.skeleton}_model.h its limbs' numbers) and animated on the "
                    f"skeleton kit (src/kit/mod_anim.inc.c): {skel['SKEL']} and its animations {skel['SKEL_ANIMS']}. "
                    "Make it what it is: its limbs' parts (rig.part, each in its own frame; rig.limb at rest), its "
                    "animations (rig.animation's keys, rig.pose for one held), its head; then tools/import_model.py "
                    f"{args.skeleton} (and --header) writes its files again. A model made in Blender instead is "
                    "tools/kit.py new-model of a file with an armature, animated with --skeleton (docs/adding-things.md, "
                    "\"A skeleton and its animations\"); --plain starts an actor without a skeleton. Its text with "
                    "tools/kit.py new-text.")
    elif skel:
        where = (f"the object OBJECT_MOD_{args.skeleton.upper()} (its profile's object: it comes only once the "
                 "object's asked for, by a room's object list, a place line or ModObject_Request before it's spawned)"
                 if skel["SKEL_OUTPUT"] == "object" else
                 f"its overlay ({args.skeleton}_model.inc.c, and {args.skeleton}_model.h its limbs' numbers)")
        steps[1] = (f"It animates the skeleton {args.skeleton} (tools/models/{args.skeleton}.py), in {where}, on the "
                    f"skeleton kit (src/kit/mod_anim.inc.c): {skel['SKEL']} and its animations {skel['SKEL_ANIMS']}. "
                    "Its Idle plays its first looping and its second once every few seconds: make it what it does "
                    "(ModAnim_Play, ModAnim_Done; docs/adding-things.md, \"A skeleton and its animations\"). Its text "
                    "with tools/kit.py new-text.")
    if remake:
        steps[-1] = (f"Put it in {remake['REMAKE']}'s place with a REPLACE line of the scene additions table, once "
                     "scripts/check.sh (or scripts/setup.sh) has copied it into the decomp: tools/kit.py new-place "
                     f"replace SCENE_X --entry ROOM:INDEX --new-actor {actor_id} (tools/kit.py room SCENE_X lists the "
                     f"room's entries; tools/check_places.py wants the line). There it stands in for the game's person: "
                     f"what the mod says to {remake['REMAKE']} (a reaction, a voice) it says to the remake. Its saved "
                     f"state is {flag} (tools/mod_flags.py, a cycle row). Add it to the README and docs/how-it-works.md.")
        steps[2:2] = ["A person remade: docs/adding-things.md's \"A game person remade\" (what it keeps of the game's "
                      "person, and what it says and does on the kit)."]
    if kind in BLADE_FX_TEMPLATES:
        steps[1] = ("What it shows (sparkles, a bubble) drawn in its Draw: a generator in tools/ on modelkit, or the "
                    "kit's effects (ModFx_*); the blade itself is the game's or its look, a wear. Its sounds with "
                    "tools/kit.py new-sfx.")
        steps[-1] = (f"Nothing spawns it but the blade registry: it's {ident}'s {column} now (src/mod_blades.def), so "
                     f"it comes while that line is in Link's hand{' and flat' if flat else ''} and goes by itself "
                     "(its going test, first in its Update: keep it). What it does to an actor: the swing kit's "
                     "ModBladeSwing_Reaches, a trait of the actor's (ModActor_Has), the actor taken with ModActor_Take "
                     "under a holder of its own (mod_actor.h) and let go in its Destroy; its fight rule a power's "
                     "line (tools/kit.py new-ability power), asked with ModBoss_Allows where it's used. A step in the "
                     "play test's trial route. Add it to the README and docs/how-it-works.md (\"The blade registry, "
                     "and the blade slot\").")
        steps[2:2] = ["A blade's effects: docs/adding-things.md's \"A blade\" (its effects' actor, the swing kit)."]
    if kind == "boss":
        steps[2:2] = [f"Its challenge is {owner}, priority 1 (src/code/z_mod_input.c): check it against the other "
                      "owners there.",
                      "Its fight: docs/boss-kit.md's steps (arena spot from tools/kit.py survey SCENE_X, its tells and "
                      "openings, a theme with tools/kit.py new-seq)."]
    next_steps(steps)
