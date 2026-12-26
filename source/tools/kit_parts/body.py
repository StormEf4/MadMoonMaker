"""
new-body, and list bodies: the body kit's lines (src/mod_bodies.def, src/mod_body.h, src/code/z_mod_body.c), and the
kit's template of a line checked (body_templates, for templates).

Part of tools/kit.py, not a module of its own: kit.py runs its parts in order (its _PARTS) in its own namespace, so the
names here are its globals, and the parts before this one's are seen here.
"""

BODIES = MOD / "src/mod_bodies.def"
BODY_C = MOD / "src/code/z_mod_body.c"
BODY_H = MOD / "src/mod_body.h"
WEARS = MOD / "src/mod_wears.def"
# The forms a body's skeleton can be limb for limb (--skeleton-form), and none for one of its own draw
BODY_SKELETON_FORMS = {"fierce_deity": "PLAYER_FORM_FIERCE_DEITY", "goron": "PLAYER_FORM_GORON",
                       "zora": "PLAYER_FORM_ZORA", "deku": "PLAYER_FORM_DEKU", "human": "PLAYER_FORM_HUMAN", "none": "-1"}
BODY_KINDS = {"limbs": "MODBODY_KIND_LIMBS", "own": "MODBODY_KIND_OWN"}
# The kit's own template line (templates, for check.sh): a stand-in on the adult's piece, placed on a wear body of its
# own (each is one body's), added before MODWEAR_BODY_MAX to its copy of src/mod_wear.h only
KIT_BODY_LINE = ("KIT_TEMPLATE", "oot_link_boy", "MODWEAR_BODY_KIT_TEMPLATE")


def body_tools():
    """tools/check_bodies.py, the body kit's check (its check() reads a line before it's written)"""
    sys.path.insert(0, str(MOD / "tools"))
    import check_bodies  # noqa: E402,PLC0415

    return check_bodies


def bodyline_values(name, piece, kind, skeleton_form, size, taller, tunic, home, wear_body, rules, about,
                    actor="none", voice="0"):
    """The templates' values for a body's line and places, every argument checked (a die names the one that isn't);
    `piece` a line's name of src/mod_foreign.def; `actor` an OWN body's drawing actor (ACTOR_X), none for a LIMBS one;
    `voice` the first NA_SE_* of its 32-line voice block, or 0"""
    check_bodies = body_tools()
    foreign = {n: (ident, k, target) for ident, (n, k, target) in check_bodies.foreign_lines(MOD).items()}
    if piece not in foreign:
        die(f"--piece {piece}: not a line of src/mod_foreign.def (tools/kit.py new-foreign makes one)")
    ident, piece_kind, target = foreign[piece]
    if piece_kind != "MOD_FOREIGN_OBJECT":
        die(f"--piece {piece}: a {piece_kind}, not an object (a body's piece is streamed as an object)")
    if kind not in BODY_KINDS:
        die(f"--kind {kind}: one of {', '.join(BODY_KINDS)}")
    if skeleton_form not in BODY_SKELETON_FORMS:
        die(f"--skeleton-form {skeleton_form}: one of {', '.join(BODY_SKELETON_FORMS)}")
    if (kind == "limbs") == (skeleton_form == "none"):
        die("--skeleton-form: a limbs body's skeleton is a form's limb for limb (its legs and age row); an own body's "
            "is none")
    m = re.fullmatch(r"(\d+)/(\d+)", size)
    if not m or not int(m.group(1)) or not int(m.group(2)) or int(m.group(1)) > 255 or int(m.group(2)) > 255:
        die(f"--size {size}: N/D, two whole numbers 1 to 255 (2/3: two thirds of its skeleton form's)")
    if not 0 <= taller <= 200:
        die(f"--taller {taller}: 0 to 200 (how much taller than the human's 44 he's seen: the camera's)")
    rgb = tunic.split(",")
    if len(rgb) != 3 or not all(c.strip().isdigit() and int(c) <= 255 for c in rgb):
        die(f"--tunic {tunic}: R,G,B, each 0 to 255 (OoT's Kokiri green: 30,105,27)")
    home = "MODBODY_ANYWHERE" if home.lower() == "anywhere" else home.upper()
    if home != "MODBODY_ANYWHERE" and not home.startswith("SCENE_"):
        home = "SCENE_" + home
    wear_body = wear_body.upper()
    if not wear_body.startswith("MODWEAR_BODY_"):
        wear_body = "MODWEAR_BODY_" + wear_body
    if rules.upper() == "NULL" or rules.lower() == "none":
        rules = "NULL"
    elif not re.fullmatch(r"gModBodyRules\w+", rules):
        die(f"--rules {rules}: none, or a const ModBossBodyRules of src/code/z_mod_boss_rules.c (gModBodyRules<Name>)")
    else:
        rules = "&" + rules
    actor = "MODBODY_NO_ACTOR" if actor.lower() in ("none", "modbody_no_actor") else actor.upper()
    if actor != "MODBODY_NO_ACTOR" and not actor.startswith("ACTOR_"):
        actor = "ACTOR_" + actor
    if (kind == "own") != (actor != "MODBODY_NO_ACTOR"):
        die(f"--actor {actor}: an own body's draw is its actor's (ACTOR_X, tools/kit.py new-actor), a limbs body has "
            "none (Player's own draw)")
    voice = voice.strip()
    if voice != "0" and not re.fullmatch(r"NA_SE_\w+", voice):
        die(f"--voice {voice}: 0 (the form's own voice), or the first NA_SE_* of a 32-line voice block "
            "(src/mod_sfx.def)")
    header = MOD / "src/foreign" / f"{piece}.h"
    prefix = f"FOREIGN_{piece.upper()}_"
    eye_stride = mouth_stride = "0"
    if kind == "limbs":
        if not header.exists():
            die(f"--piece {piece}: no src/foreign/{piece}.h (tools/foreign.py header {piece})")
        defines = dict(re.findall(r"^#define (FOREIGN_\w+) (0x[0-9A-Fa-f]+|\d+)", header.read_text(), re.M))
        for root in ("SKEL", "EYES", "MOUTHS"):
            if prefix + root not in defines:
                die(f"--piece {piece}: its description (tools/fills/{piece}.py) has no root {root} (a limbs body's "
                    "skeleton, its eight eyes and its four mouths)")
        eye_stride = f"0x{int(defines[prefix + 'EYES_SIZE'], 0) // 8:X}"
        mouth_stride = f"0x{int(defines[prefix + 'MOUTHS_SIZE'], 0) // 4:X}"
    skeleton = BODY_SKELETON_FORMS[skeleton_form]
    num, den = m.group(1), m.group(2)
    return {"ABOUT": about, "BODY": f"MODBODY_{name}", "KIND": BODY_KINDS[kind], "PIECE": ident, "PIECE_NAME": piece,
            "LOOK": f"MOD_WEAR_BODY_{name}", "OBJECT": target, "SKELETON_FORM": skeleton, "SIZE_NUM": num,
            "SIZE_DEN": den, "TALLER": str(taller), "TUNIC_R": rgb[0].strip(), "TUNIC_G": rgb[1].strip(),
            "TUNIC_B": rgb[2].strip(), "HOME": home, "WEAR_BODY": wear_body, "PLACES": f"ModBody_{pascal(name)}Places",
            "RULES": rules, "PREFIX": prefix, "EYE_STRIDE": eye_stride, "MOUTH_STRIDE": mouth_stride,
            "ACTOR": actor, "VOICE": voice,
            "SIZE_WORDS": (f"{num}/{den} of its skeleton form's" if kind == "limbs" else
                           f"{num}/{den} (its drawn height in world units over its own game's height)"),
            "SKELETON_WORDS": ("human's, unscaled (its own draw: no form's skeleton)" if skeleton == "-1" else
                               f"{skeleton}'s"),
            "HOME_WORDS": ("his anywhere" if home == "MODBODY_ANYWHERE" else f"his only in {home}")}


def body_texts(values, kind, def_text, wears_text, body_c, body_h):
    """(mod_bodies.def, mod_wears.def, z_mod_body.c, mod_body.h) with a body's line, its look's wear line, its places
    function and its declaration added (tools/templates/body_line.def.in and body_places.c.in)"""
    if "\n// clang-format on" not in def_text or "\n// clang-format on" not in wears_text:
        die("found no end of the lines in src/mod_bodies.def or src/mod_wears.def (their `// clang-format on`)")
    at = def_text.rindex("\n// clang-format on")
    def_text = def_text[:at].rstrip("\n") + "\n\n" + render("body_line.def.in", values, kind) + def_text[at:]
    look = (f"// {values['ABOUT']} (mod_bodies.def's {values['BODY']}): the piece {values['PIECE_NAME']},\n// streamed "
            "while he's drawn as it (the body kit asks its buffer, ModWear_LookBuf, in the last look slot, kept for a\n"
            f"// body's). No places: the body itself\nMOD_WEAR({values['LOOK']}, {values['OBJECT']}, MODWEAR_STORY | "
            "MODWEAR_BODY, NULL, NULL)\n")
    at = wears_text.rindex("\n// clang-format on")
    wears_text = wears_text[:at].rstrip("\n") + "\n\n" + look + wears_text[at:]
    include = f'#include "foreign/{values["PIECE_NAME"]}.h"\n'
    if include not in body_c:
        body_c = insert_after_last(body_c, r'^#include "foreign/\w+\.h"', include, "its piece's header's include")
    anchor = "\ns32 ModBody_Can(s32 body) {"
    if anchor not in body_c:
        die("can't find where a body's places function goes in src/code/z_mod_body.c (before ModBody_Can)")
    at = body_c.index(anchor)
    body_c = body_c[:at].rstrip("\n") + "\n" + render("body_places.c.in", values, kind) + body_c[at:]
    proto = (f"// {values['ABOUT']}'s places in {values['PIECE_NAME']} (its line's `places`): NULL when the piece\n"
             f"// isn't in this ROM\nconst ModBodyPlaces* {values['PLACES']}(void);\n")
    body_h = insert_after_last(body_h, r"^const ModBodyPlaces\* \w+\(void\);", proto, "its places' declaration")
    return def_text, wears_text, body_c, body_h


def body_check(texts, what, wear_h=None):
    """tools/check_bodies.py's check of the four files' texts (body_texts'), from scratch copies (and src/mod_wear.h's
    text, `wear_h`, if given): dies with its errors"""
    check_bodies = body_tools()
    with tempfile.TemporaryDirectory() as tmp:
        paths = [Path(tmp) / n for n in ("mod_bodies.def", "mod_wears.def", "z_mod_body.c", "mod_body.h")]
        for path, text in zip(paths, texts):
            path.write_text(text)
        wear_h_path = None
        if wear_h is not None:
            wear_h_path = Path(tmp) / "mod_wear.h"
            wear_h_path.write_text(wear_h)
        errors, _ = check_bodies.check(MOD, paths[0], paths[2], paths[3], paths[1], wear_h_path)
    if errors:
        die(f"{what} doesn't pass tools/check_bodies.py:\n  " + "\n  ".join(errors))


def new_body(args):
    name = args.name.upper()
    if name.startswith("MODBODY_"):
        name = name[len("MODBODY_"):]
    if not re.fullmatch(r"[A-Z][A-Z0-9_]*", name) or name in ("LINK", "COUNT"):
        die(f"{args.name}: a body's name is upper case (ADULT, MARIO), never LINK or COUNT")
    if re.search(rf"\bMODBODY_{name}\b", BODIES.read_text()):
        die(f"MODBODY_{name} already has a line in src/mod_bodies.def")
    about = args.about or f"{name.replace('_', ' ').capitalize()} on Link"
    values = bodyline_values(name, args.piece, args.kind, args.skeleton_form, args.size, args.taller, args.tunic,
                         args.home, args.wear_body, args.rules, about, args.actor, args.voice)
    changes = Changes()
    texts = body_texts(values, args.kind, changes.read(BODIES), changes.read(WEARS), changes.read(BODY_C),
                       changes.read(BODY_H))
    body_check(texts, f"MODBODY_{name}'s line")
    for path, text in zip((BODIES, WEARS, BODY_C, BODY_H), texts):
        changes.write(path, text)
    print(f"new-body: MODBODY_{name}, {args.piece} on Link's human form at {args.size}, its look {values['LOOK']}, "
          f"{values['HOME_WORDS']}")
    changes.apply()
    next_steps([
        f"Make him it: ModBody_Become(play, MODBODY_{name}) where the story does (any update time; it refuses, "
        "gModBody.refused saying why, for an absent piece, away from its home, in a flashback, giant or in another "
        "form), and a developer tool to try it before the story (tools/kit.py new-devtool, its row asking "
        "ModBody_Become once a scene, as MOD_DEV_ADULT's). Ask it with ModBody_Is; a cutscene waits on ModBody_Drawn "
        "at most MODBODY_LOOK_WAIT frames.",
        f"What his hands hold in place of the human's lists: lines of src/mod_body_items.def for {values['WEAR_BODY']}"
        " (its roots added to the piece's description, tools/fills/" + args.piece + ".py, then tools/foreign.py "
        "write and header); every wear placed on the human gets a place on " + values["WEAR_BODY"] + " or a 'not on "
        "it' (tools/check_body_items.py).",
        "What he refuses wherever he is: his standing rules, a const ModBossBodyRules of src/code/z_mod_boss_rules.c "
        "(--rules; never the time stop or the Song of Time).",
        f"The play test: its LAYOUT names (MODBODY_{name}, {values['LOOK']}), its trial steps (needs=(\"oot\",) and "
        "the absent case's without=(\"oot\",): route_parts/body.py's are the pattern), a MEMORY scenario where he's "
        "heaviest, and the eye check: tools/kit.py oot render " + args.piece + " SKEL <scratch>/body.png --yaw 30, "
        "and local frames (scripts/trial.sh --keep, then --frames).",
        "Run scripts/check.sh (tools/check_bodies.py). Each line costs about 32 bytes of the code segment, its places "
        "function about 50."])


def body_templates(out, decomp):
    """The body kit with the kit's template line in it (tools/templates/body_line.def.in and body_places.c.in, as
    new-body writes them: a stand-in on the adult's piece and the wear body no line takes yet), its four files in
    out/bodies/ (a file's own folder is searched first for what it includes), checked as tools/check_bodies.py checks
    the real ones. The C file to compile"""
    name, piece, wear_body = KIT_BODY_LINE
    # (A body's line draws a piece of another game's: a mod with no such piece has no body template to check)
    if piece not in {n for n, _k, _t in body_tools().foreign_lines(MOD).values()}:
        return []
    folder = out / "bodies"
    folder.mkdir(parents=True, exist_ok=True)
    values = bodyline_values(name, piece, "limbs", "fierce_deity", "2/3", 24, "30,105,27", "anywhere", wear_body, "none",
                         "A stand-in body")
    texts = body_texts(values, "limbs", BODIES.read_text(), WEARS.read_text(), BODY_C.read_text(), BODY_H.read_text())
    # (The wear kit's header beside them, so its ids are read from the stand-in's wear lines, with the stand-in's wear
    # body in it)
    wear_h = (MOD / "src/mod_wear.h").read_text()
    if wear_h.count("MODWEAR_BODY_MAX") != 1:
        die("can't find MODWEAR_BODY_MAX once in src/mod_wear.h (the stand-in's wear body goes before it)")
    wear_h = wear_h.replace("MODWEAR_BODY_MAX", f"{wear_body}, MODWEAR_BODY_MAX")
    body_check(texts, "tools/templates/body_line.def.in's line", wear_h)
    for n, text in zip(("mod_bodies.def", "mod_wears.def", "z_mod_body.c", "mod_body.h"), texts):
        (folder / n).write_text(text)
    (folder / "mod_wear.h").write_text(wear_h)
    return [folder / "z_mod_body.c"]


def list_bodies(args):
    check_bodies = body_tools()
    lines = check_bodies.def_lines(BODIES.read_text(), "MOD_BODY")
    print(f"The bodies drawn on Link, src/mod_bodies.def ({len(lines)}; a line's place after MODBODY_LINK is its id, "
          "append only):")
    rows = []
    for i, cols in enumerate(lines, 1):
        c = dict(zip(check_bodies.COLUMNS, cols))
        home = "anywhere" if c["home"] == "MODBODY_ANYWHERE" else c["home"]
        rows.append((str(i), c["body"], c["kind"].replace("MODBODY_KIND_", "").lower(), c["piece"],
                     f"size {c['sizeNum']}/{c['sizeDen']}", home, c["wearBody"],
                     f"rules {c['rules'].lstrip('&')}", f"actor {c['actor']}", f"voice {c['voice']}"))
    table(rows)
    print("tools/kit.py new-body adds one")


LISTS["bodies"] = list_bodies
