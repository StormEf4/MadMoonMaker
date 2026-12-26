"""
templates (for check.sh): every template filled in.

Part of tools/kit.py, not a module of its own: kit.py runs its parts in order (its _PARTS) in its own namespace, so the
names here are its globals, and the parts before this one's are seen here.
"""


# ---------------------------------------------------------------------------------------------------------------------
# templates (for check.sh)


def unread_names(header, text, taken):
    """Dies naming every #define and typedef of a header of general names (but its include guard) that none of
    event_names()'s or enemy_names()'s patterns took: a name in a shape they don't know would go unchecked (never
    used, never compiled), so its shape is taught to them instead"""
    guard = re.match(r"\s*#ifndef (\w+)\s*\n#define \1\b", text)
    names = set(re.findall(r"^#\s*define\s+(\w+)", text, re.M)) | \
        set(re.findall(r"^typedef [^;{]*?(\w+);", text, re.M)) | set(re.findall(r"^\}\s*(\w+);", text, re.M))
    left = sorted(names - set(taken) - ({guard.group(1)} if guard else set()))
    if left:
        die(f"{header}: {', '.join(left)}: not a shape tools/kit.py reads general names in (a #define of the kit's "
            "name, a macro with arguments): write it as one, or teach tools/kit.py's event_names()/enemy_names() its "
            "shape")


def kit_general_names(part):
    """The kit's general names of part `part` of src/mod_boss_names.h (its `#define BOSS GENERAL` lines, a boss's
    names for them), each told by what the kit's headers and overlay kits define it as: (types, objects, consts,
    calls), objects a function's or a variable's name, calls (name, params) a macro with arguments"""
    text = (MOD / "src/mod_boss_names.h").read_text()
    guard = re.match(r"\s*#ifndef (\w+)\s*\n#define \1\b", text)
    parts = re.split(r"^// Part \d+:.*$", text, flags=re.M)
    if len(parts) < part + 1:
        die(f"src/mod_boss_names.h has no part {part} (a line `// Part {part}: ...`)")
    lines = re.findall(r"^#\s*define\s+(\w+)(.*)$", parts[part], re.M)
    odd = [b for b, rest in lines if not re.fullmatch(r"\s+\w+\s*", rest) and b != (guard and guard.group(1))]
    if odd:
        die(f"src/mod_boss_names.h: {', '.join(odd)}: not a `#define BOSS GENERAL` line (a boss's name for a general "
            "one, nothing more)")
    general = [rest.strip() for b, rest in lines]
    files = sorted((MOD / "src").glob("mod_boss*.h")) + sorted((MOD / "src/kit").glob("*.inc.c"))
    kit = "\n".join(p.read_text() for p in files if p.name != "mod_boss_names.h")
    types, objects, consts, calls = [], [], [], []
    for g in general:
        call = re.search(rf"^#\s*define {g}\(([^)]*)\)", kit, re.M)
        if re.search(rf"^\}}\s*{g};|^typedef [^;{{]*\b{g};", kit, re.M):
            types.append(g)
        elif call:
            calls.append((g, call.group(1)))
        elif re.fullmatch(r"MOD[A-Z0-9_]*", g):
            consts.append(g)
        elif re.search(rf"\b{g}\b", kit):
            objects.append(g)
        else:
            die(f"src/mod_boss_names.h: {g} isn't defined by the kit (src/mod_boss*.h, src/kit/*.inc.c): its line goes")
    return types, objects, consts, calls


def header_types(header, text):
    """The general names of the kit's types a header gives (its `typedef ModBossX ModX;` lines: the structs keep their
    boss names, mod_boss_names.h says why), each a struct the kit's headers define"""
    pairs = re.findall(r"^typedef (ModBoss\w+) (Mod\w+);", text, re.M)
    kit = "\n".join(p.read_text() for p in sorted((MOD / "src").glob("mod_boss*.h")))
    gone = [b for b, g in pairs if not re.search(rf"^\}}\s*{b};", kit, re.M)]
    if gone:
        die(f"{header}: {', '.join(gone)}: not a struct of the kit's (src/mod_boss*.h): its typedef goes")
    return [g for b, g in pairs]


def event_names():
    """A C file that uses every general name for puzzles and events once (src/mod_boss_names.h's part 1, and
    src/mod_event.h's own): each function's address, each constant's value, each type's size, and each macro with
    arguments called"""
    text = (MOD / "src/mod_event.h").read_text()
    types, objects, consts, calls = kit_general_names(1)
    own = re.findall(r"^#define (Mod\w+)\(([^)]*)\)", text, re.M)
    own_types = header_types("src/mod_event.h", text)
    if not (objects and consts and own and own_types):
        die("can't read the general names for events in src/mod_boss_names.h and src/mod_event.h")
    unread_names("src/mod_event.h", text, [n for n, _ in own] + own_types)
    types += own_types
    calls += own
    out = ["// Every general name for puzzles and events, used once (tools/kit.py templates, for scripts/check.sh)",
           '#include "global.h"', '#include "mod_event.h"',
           '#include "kit/mod_boss_room.inc.c" // the room kit: the rooms, adds and chest of the names below',
           '#include "kit/mod_boss_trigger.inc.c" // and the trigger kit: its triggers', ""]
    out.append("u32 sKitEventSizes[] = { " + ", ".join(f"sizeof({n})" for n in types) + " };")
    out.append("void* sKitEventNames[] = {")
    out += [f"    (void*){n}," for n in objects]
    out.append("};")
    out.append("s32 sKitEventConsts[] = { " + ", ".join(consts) + " };")
    args = {"trig": "&trig", "frames": "1", "cond": "&cond", "play": "play", "room": "&room", "roomNum": "0",
            "allow": "0", "flag": "&flag", "id": "ACTOR_PLAYER", "params": "-1", "self": "NULL"}
    out += ["", "s32 KitEvent_Names(PlayState* play) {", "    ModTrigger trig;", "    ModCond cond;",
            "    ModRoom room;", "    ModFlag flag;", "    s32 n = 0;", "",
            "    bzero(&cond, sizeof(cond));", "    bzero(&flag, sizeof(flag));"]
    for name, params in calls:
        given = [args.get(a.strip()) for a in params.split(",")]
        if None in given:
            die(f"{name}'s arguments ({params}) aren't ones tools/kit.py's event_names() knows")
        void = name in ("ModTrigger_ForCutscene", "ModTrigger_ForReadyLink", "ModFlag_Set", "ModFlag_Clear")
        out.append(f"    n += (s32)({name}({', '.join(given)}), 0);" if void
                   else f"    n += ({name}({', '.join(given)}) != 0);")
    out += ["    return n;", "}", ""]
    return "\n".join(out)


def enemy_names():
    """A C file that uses every general name for fighting once (src/mod_boss_names.h's part 2, and src/mod_enemy.h's
    own), as event_names() does an event's: each type's size, each function's and the damage table's address, each
    constant's value (the kit's, and ModEnemy's own), and each macro with arguments called"""
    text = (MOD / "src/mod_enemy.h").read_text()
    types, objects, consts, calls = kit_general_names(2)
    own = re.findall(r"^#define (MODENEMY_\w+) ", text, re.M)
    own_calls = re.findall(r"^#define ((?:Mod|MOD)\w+)\(([^)]*)\)", text, re.M)
    own_types = header_types("src/mod_enemy.h", text)
    if not (objects and consts and own and own_calls and own_types):
        die("can't read the general names for fighting in src/mod_boss_names.h and src/mod_enemy.h")
    unread_names("src/mod_enemy.h", text, own + [n for n, _ in own_calls] + own_types)
    types += own_types
    calls += own_calls
    # What a guard shows (MOD_GUARDFX_*): functions of the guard effects' overlay kit (or none), which the file includes
    fx = [n for n in consts if "_GUARDFX_" in n]
    consts = [n for n in consts if n not in fx]
    out = ["// Every general name for fighting, used once (tools/kit.py templates, for scripts/check.sh)",
           '#include "global.h"', '#include "mod_enemy.h"', '#include "kit/mod_guard_fx.inc.c"',
           '#include "kit/mod_boss_grab.inc.c" // the overlay kits some names below are: the grab, the effects, the '
           'parts and the death',
           '#include "kit/mod_boss_fx.inc.c"', '#include "kit/mod_boss_parts.inc.c"',
           '#include "kit/mod_boss_death.inc.c"',
           '#include "kit/mod_boss_hitbox.inc.c" // and the blows\' colliders, warnings, lobs and hazards',
           '#include "kit/mod_boss_warn.inc.c"', '#include "kit/mod_boss_lobs.inc.c"',
           '#include "kit/mod_boss_hazards.inc.c"',
           '#include "kit/mod_boss_steer.inc.c" // and the steer kit\'s charge, leap, stand and home',
           '#include "kit/mod_boss_status.inc.c" // and the status kit',
           '#include "kit/mod_boss_trail.inc.c" // and the trail kit',
           '#include "kit/mod_boss_target.inc.c" // and the target kit', ""]
    out.append("u32 sKitEnemySizes[] = { " + ", ".join(f"sizeof({n})" for n in types) + " };")
    out.append("void* sKitEnemyNames[] = {")
    out += [f"    (void*)&{n}," for n in objects]
    out.append("};")
    out.append("ModBossGuardFx sKitEnemyGuardFx[] = { " + ", ".join(fx) + " };")
    out.append("s32 sKitEnemyConsts[] = { " + ", ".join(consts) + ", " + ", ".join(own) + " };")
    args = {"hp": "&hp", "max": "4", "st": "&st", "warn": "&warn", "trail": "&trail", "drop": "0x90", "flag": "2",
            "how": "MODENEMY_STAY_SWITCH", "thisx": "actor", "n": "1", "actor": "actor", "hidden": "1"}
    out += ["", "s32 KitEnemy_Names(Actor* actor) {", "    ModHealth hp;", "    ModStatus st;", "    ModWarn warn;",
            "    ModTrail trail;", "    s32 n = 0;", ""]
    for name, params in calls:
        given = [args.get(a.strip()) for a in params.split(",")]
        if None in given:
            die(f"{name}'s arguments ({params}) aren't ones tools/kit.py's enemy_names() knows")
        out.append(f"    n += {name}({', '.join(given)});")
    out += ["    return n;", "}", ""]
    return "\n".join(out)


def person_standins(name, tags=()):
    """A person's header's defines that new-actor writes (its texts', its hint's, its place flag's), as stand-ins (a
    shopkeeper's, with --shop)"""
    upper = name.upper()
    texts = NPC_SHOP_TEXTS if "shop" in tags else NPC_TEXTS
    lines = [f"#define MOD_{upper}_TEXT_{text} 0x{0x3E00 + i:04X} // (check.sh's stand-in: new-actor writes its text)"
             for i, (text, _, _, _) in enumerate(texts)]
    lines.append(f"#define MOD_{upper}_HINT_{NPC_HINT[0]} 0x{HINT_IDS.start:02X} // (check.sh's stand-in)")
    if "shop" in tags:
        lines.append(f"#define {place_flag_name(name, 'SOLD')} 0 // (check.sh's stand-in: new-actor gives a "
                     "shopkeeper a keep row in tools/mod_flags.py)")
    else:
        lines.append(f"#define {place_flag_name(name, 'GIVEN')} 64 // (check.sh's stand-in: new-actor gives a person a "
                     "row in tools/mod_flags.py)")
    return "\n".join(lines) + "\n"


def person_model(name, about, ovl):
    """A person's model, as its generator (tools/templates/person.py.in, rendered) writes it, into `ovl`"""
    values = actor_values(name, "", "npc", about, "")
    model = ovl / (values["FILE"] + "_model.inc.c")
    script = ovl.parent / f"gen_{values['LOWER']}_model.py"
    script.write_text(render("person.py.in", {"NAME": name, "SHAPE": values["SHAPE"], "UPPER": values["UPPER"],
                                              "OUT": rel(model), "SCRIPT": script.name, "ABOUT": about}))
    out = subprocess.run([sys.executable, str(script), str(model)], capture_output=True, text=True,
                         env={**os.environ, "PYTHONPATH": str(MOD / "tools")})
    if out.returncode != 0:
        die(f"tools/templates/person.py.in, rendered for {name}, failed:\n{out.stdout}{out.stderr}")


def talk_names():
    """A C file with the conversation kit included and every name of src/mod_talk.h used once, read from the header (as
    event_names() reads the general names), so a name added there is compiled the day it's added: each type's size, a
    table with a line of each kind (ModTalkDo's), each constant's value, each macro with arguments called (a macro is
    only compiled where it's used), and the kit's functions (the header's list of them) called; and Tatl's (the general
    names of src/mod_boss_names.h's part 3)"""
    text = (MOD / "src/mod_talk.h").read_text()
    types = re.findall(r"^typedef (?:struct|enum) (\w+)", text, re.M)
    body = re.search(r"^typedef enum ModTalkDo \{(.*?)^\} ModTalkDo;", text, re.M | re.S)
    kinds = re.findall(r"^\s*/\* *\d+ *\*/ (MODTALK_\w+)", body.group(1), re.M) if body else []
    consts = re.findall(r"^#define (MODTALK_\w+) ", text, re.M)
    calls = re.findall(r"^#define ((?:ModTalk|ModTatl)_\w+)\(([^)]*)\)", text, re.M)
    # Tatl on any actor: the kit's general names of src/mod_boss_names.h's part 3
    _, tatl, _, tatl_calls = kit_general_names(3)
    calls += tatl_calls
    functions = re.findall(r"^ \* - (?:\w+\*? )+?(ModTalk_\w+)\(", text, re.M)
    if not (types and kinds and consts and calls and functions):
        die("can't read the names in src/mod_talk.h (its types, ModTalkDo's kinds, constants, macros, and the list of "
            "the kit's functions in its comment)")
    # The kit's functions, called as an actor does (each needs what comes before it)
    known = {"ModTalk_Init": "    ModTalk_Init(talk, sKitTalkLines, sKitTalkConds, sKitTalkFlags);",
             "ModTalk_Prime": "    n += ModTalk_Prime(talk, play, actor, 0);",
             "ModTalk_Update": "    n += ModTalk_Update(talk, play, actor, 80.0f, 0);",
             "ModTalk_End": "    ModTalk_End(talk, play, actor);"}
    unknown = [f for f in functions if f not in known]
    if unknown:
        die(f"src/mod_talk.h: {', '.join(unknown)} isn't a function tools/kit.py's talk_names() knows how to call")
    args = {"talk": "talk", "play": "play", "actor": "actor", "hint": "MOD_BOSS_HINT_CORE",
            "text": "MOD_BOSS_TEXT_TATL_STOMP", "textId": "MOD_BOSS_TEXT_TAUNT"}
    out = ["// The conversation kit on its own, every name of src/mod_talk.h used once (tools/kit.py templates, for",
           "// scripts/check.sh)", '#include "global.h"', '#include "mod_talk.h"', '#include "kit/mod_talk.inc.c"', "",
           "static ModCond sKitTalkConds[1];", "static ModFlag sKitTalkFlags[1];",
           "static const ModTalkLine sKitTalkLines[] = {"]
    out += [f"    {{ {k}, {{ MODTALK_DONE, MODTALK_DONE, MODTALK_DONE }}, MOD_BOSS_TEXT_TAUNT, 0, 0, 0, 0 }},"
            for k in kinds]
    out.append("};")
    out.append("u32 sKitTalkSizes[] = { " + ", ".join(f"sizeof({n})" for n in types) + " };")
    out.append("s32 sKitTalkConsts[] = { " + ", ".join(consts) + " };")
    out.append("void* sKitTalkTatl[] = { " + ", ".join(f"(void*)&{n}" for n in tatl) + " };")
    out += ["", "s32 KitTalk_Names(PlayState* play, Actor* actor, ModTalk* talk) {", "    s32 n = 0;", "",
            known["ModTalk_Init"], known["ModTalk_Prime"], known["ModTalk_Update"]]
    for name, params in calls:
        given = [args.get(a.strip()) for a in params.split(",")]
        if None in given:
            die(f"src/mod_talk.h: {name}'s arguments ({params}) aren't ones tools/kit.py's talk_names() knows")
        # Cast to void: a macro may be a value or a call that returns none
        out.append(f"    (void)({name}({', '.join(given)}));")
    out += [known["ModTalk_End"], "    return n;", "}", ""]
    return "\n".join(out)


def schedule_names():
    """A C file with the schedule kit included and every name of it used once: a table with a line of each kind, its
    paths every way (the world's, from home, the scene's), its functions called, its macros"""
    return """// The schedule kit on its own, every name used once (tools/kit.py templates, for scripts/check.sh)
#include "global.h"
#include "mod_schedule.h"
#include "kit/mod_schedule.inc.c"

static Vec3s sKitWalk[] = { { 0, 0, 0 }, { 100, 0, 0 }, { 100, 0, 100 } };
static ModPath sKitPaths[] = { MODPATH(sKitWalk), MODPATH_FROM_HOME(sKitWalk), MODPATH_SCENE(0) };
static ModCond sKitHoursConds[1];
static const ModScheduleLine sKitHours[] = {
    { MODSCHEDULE_DAY_1 | MODSCHEDULE_DAY_2 | MODSCHEDULE_DAY_3, CLOCK_TIME(6, 0), CLOCK_TIME(12, 0), SCENE_CLOCKTOWER,
      0, 0, 0, 0 },
    { MODSCHEDULE_EVERY_DAY, CLOCK_TIME(12, 0), CLOCK_TIME(6, 0), MODSCHEDULE_ANY_SCENE, MODSCHEDULE_ANY_ROOM, 1,
      MODSCHEDULE_HOME, MODSCHEDULE_ALWAYS },
    { MODSCHEDULE_EVERY_DAY, 0, 0, MODSCHEDULE_ANY_SCENE, MODSCHEDULE_ANY_ROOM, 2, 2, MODSCHEDULE_ALWAYS },
};

s32 KitSchedule_Names(PlayState* play, Actor* actor, ModSchedule* sch) {
    s32 n = 0;

    ModSchedule_Init(sch, sKitHours, ARRAY_COUNT(sKitHours), sKitHoursConds, sKitPaths, play, actor);
    ModSchedule_Place(sch, play, actor);
    n += ModSchedule_Now(sKitHours, ARRAY_COUNT(sKitHours), play, sKitHoursConds);
    n += ModSchedule_NowIn(sKitHours, ARRAY_COUNT(sKitHours), play, sKitHoursConds, 0);
    n += ModSchedule_Line(sch) + ModSchedule_Here(sch) + ModSchedule_Doing(sch) + ModSchedule_Walking(sch) +
         ModSchedule_Yaw(sch);
    n += MODSCHEDULE_AWAY + MODPATH_HOME;
    return n;
}
"""


def shop_names():
    """A C file with the shop kit included (after the give and conversation kits) and every name of it used once: a
    stock of a game item and one of the mod's, its functions called, its macros; and the give kit's (src/mod_give.h)
    with it, the conversation's hold-up of a mod item compiled in"""
    return """// The shop kit on its own, every name used once (tools/kit.py templates, for scripts/check.sh)
#include "global.h"
#include "mod_shop.h"
#include "kit/mod_give.inc.c"
#include "kit/mod_talk.inc.c"
#include "kit/mod_shop.inc.c"

static ModGive sKitGive;

static ModCond sKitShopConds[1];
static ModFlag sKitShopFlags[1];
static const ModShopItem sKitStock[] = {
    { GI_POTION_RED, 20, MOD_BOSS_TEXT_TAUNT, MODSHOP_NONE, MODSHOP_NONE, OBJECT_GI_LIQUID, GID_POTION_RED },
    { ITEM_MOD_JOURNAL, 10, MOD_BOSS_TEXT_TAUNT, 0, 0, 0, GID_NONE },
};
static const ModShopTexts sKitShopTexts = {
    MOD_BOSS_TEXT_TAUNT, MOD_BOSS_TEXT_TAUNT, MOD_BOSS_TEXT_TAUNT, MOD_BOSS_TEXT_TAUNT, MOD_BOSS_TEXT_TAUNT,
};
static ModTalkLine sKitShopLines[MODSHOP_LINES(MODSHOP_STOCK_MAX)];

s32 KitShop_Names(PlayState* play, Actor* actor, ModTalk* talk, ModShop* shop) {
    Vec3f at = actor->world.pos;
    s32 n = ModShop_Init(shop, sKitShopLines, 0, sKitStock, ARRAY_COUNT(sKitStock), &sKitShopTexts, sKitShopConds,
                         sKitShopFlags);

    ModTalk_Init(talk, sKitShopLines, sKitShopConds, sKitShopFlags);
    talk->give = &sKitGive;
    n += ModGive_Begin(&sKitGive, play, actor, ITEM_MOD_JOURNAL, MOD_BOSS_TEXT_TAUNT);
    n += ModGive_Update(&sKitGive, play, actor) + MODGIVE_STAGE_NONE + MODGIVE_STAGE_HOLD + MODGIVE_STAGE_RAISE +
         MODGIVE_STAGE_BOX;
    ModGive_Draw(&sKitGive, play);
    ModGive_DrawIcon(play, ITEM_MOD_JOURNAL, &at);
    ModGive_End(&sKitGive, play, actor);
    ModShop_Update(shop, play, talk);
    n += ModTalk_Update(talk, play, actor, 150.0f, n);
    ModShop_Draw(shop, play, actor, &at, 0);
    n += ModShop_Item(shop) + ModShop_Offered(shop, 0) + MODSHOP_CHOICE_BUY + MODSHOP_CHOICE_NEXT +
         MODSHOP_CHOICE_LEAVE + MODSHOP_LINE_WELCOME + MODSHOP_LINE_NO_ROOM + MODSHOP_LINE_NO_MONEY +
         MODSHOP_LINE_THANKS + MODSHOP_LINE_SOLD_OUT + MODSHOP_ITEM_LINES;
    ModTalk_End(talk, play, actor);
    return n;
}
"""


KIT_SCENE = "mod_kit_scene"
# A second stand-in: a dungeon's, several rooms with shutters between them (new-scene --rooms 3 --dungeon)
KIT_DUNGEON = "mod_kit_dungeon"
# A third: outdoors, in a world map region (new-scene --outdoor --region CLOCK_TOWN)
KIT_FIELD = "mod_kit_field"


def scene_templates(out, decomp):
    """The scenes of the mod's own as new-scene starts them (tools/templates/scene.py.in, written by the generator) in
    out/scenes/: one room (KIT_SCENE), a dungeon's three (KIT_DUNGEON, new-scene --rooms 3 --dungeon) and an outdoor
    one in a region (KIT_FIELD, new-scene --outdoor --region CLOCK_TOWN); and in
    out/scene_tables/ the game's scene tables with them in them: a stand-in src/mod_scenes.def with their lines (a
    title and cycle flags kept, so both paths are taken), the mod's src/mod_scene_table.h and mod_scene_titles.h (with
    a stand-in title), their entrances, regions and spec, and a copy of the decomp's z_scene_table.c, whose own folder
    has the stand-ins it includes. scripts/check.sh compiles the scenes' files with the rest (their C files, printed), and the
    tables, their objects and their link on their own (tools/check_scenes.py --objects)."""
    scenekit = scene_tools()
    tables = out / "scene_tables"
    (tables / "descriptions").mkdir(parents=True, exist_ok=True)
    (tables / "descriptions" / f"{KIT_SCENE}.py").write_text(scene_description(KIT_SCENE, "a stand-in scene"))
    (tables / "descriptions" / f"{KIT_DUNGEON}.py").write_text(
        scene_description(KIT_DUNGEON, "a stand-in dungeon", rooms=3, dungeon=True))
    (tables / "descriptions" / f"{KIT_FIELD}.py").write_text(
        scene_description(KIT_FIELD, "a stand-in outdoor scene", outdoor=True, region="REGION_CLOCK_TOWN"))
    (tables / "mod_scenes.def").write_text(
        f"// (check.sh's stand-ins, tools/kit.py templates)\n{scene_line(KIT_SCENE, 'MOD_SCENE_TEXT_KIT_SCENE_TITLE')}"
        .replace("PERSISTENT_CYCLE_FLAGS_NONE", "PERSISTENT_CYCLE_FLAGS_SET(1, 0, 0, 0)")
        + scene_line(KIT_DUNGEON, "0") + scene_line(KIT_FIELD, "0"))
    titles = (MOD / "src/mod_scene_titles.h").read_text()
    (tables / "mod_scene_titles.h").write_text(titles.replace(
        "\n#endif\n", "\n#define MOD_SCENE_TEXT_KIT_SCENE_TITLE 0x3E00 // (check.sh's stand-in)\n\n#endif\n"))
    (tables / "mod_scene_table.h").write_text((MOD / "src/mod_scene_table.h").read_text())
    (tables / "z_scene_table.c").write_text((decomp / "src/code/z_scene_table.c").read_text())
    lines = scenekit.mod_scene_lines(tables / "mod_scenes.def")
    scenes = {name: scenekit.load_description(tables / "descriptions" / f"{name}.py")
              for name in (KIT_SCENE, KIT_DUNGEON, KIT_FIELD)}
    (tables / "mod_scene_entrances.inc.c").write_text(scenekit.entrances_c(lines, scenes))
    (tables / "mod_scenes.inc").write_text(scenekit.spec_inc(lines, scenes))
    (tables / "mod_scene_regions.h").write_text(scenekit.regions_h(lines, scenes))
    files = []
    for name, scene in scenes.items():
        folder = out / "scenes" / name
        folder.mkdir(parents=True, exist_ok=True)
        files.append(folder / f"{name}.c")
        files[-1].write_text(scenekit.scene_c(name, scene))
        for i in range(len(scene.rooms)):
            files.append(folder / f"{name}_room_{i:02}.c")
            files[-1].write_text(scenekit.room_c(name, scene, i))
    return files


# The stand-in models (tools/trial/trial_models.py's files, a crate as OBJ and a statue as glTF): one an actor's own
# (new-model, then new-actor --model), one an object of the mod's own (new-model --object, then new-actor --object)
KIT_MODEL = "kit_crate"
KIT_OBJECT = "kit_statue"
KIT_MODELKIT = "kit_lump"
# The piece of another game's an event --foreign's stand-in draws: the proof piece (its program and header committed)
KIT_FOREIGN, KIT_FOREIGN_ROOT = "oot_toki_objects", "DOOR_LEFT_DL"


def foreign_object(name):
    """The object id a piece of another game's fills (its src/mod_foreign.def line's target)"""
    m = re.search(rf"^DEFINE_FOREIGN\(\s*{name}\s*,\s*\w+\s*,\s*\w+\s*,\s*(OBJECT_\w+)",
                  (MOD / "src/mod_foreign.def").read_text(), re.M)
    if not m:
        die(f"{name}: no object piece of that name in src/mod_foreign.def")
    return m.group(1)


def model_templates(out, decomp, actor_id):
    """The imported models as new-model and new-actor write them, in out/models/ (a stand-in mod: its descriptions from
    tools/templates/model.py.in, its files from tools/trial/trial_models.py): an actor drawing its own model
    (out/ovl_Kit_Model/, its .inc.c the importer's) and one drawing an object of the mod's own (out/ovl_Kit_Object/),
    and in out/object_tables/ the object's file and header (objects/object_mod_kit_statue/), a stand-in
    src/mod_objects.def naming it, and its spec. scripts/check.sh compiles them with that folder searched first, links
    the object on its own at segment 6, and compiles the game's object table with it (tools/check_objects.py)."""
    modelkit, modelio, import_model = model_tools()
    sys.path.insert(0, str(MOD / "tools/trial"))
    import trial_models  # noqa: E402

    root = out / "models"
    files = []
    stand_ins = ((KIT_MODEL, "trial_crate/trial_crate.obj", "overlay", "Kit_Model"),
                 (KIT_OBJECT, "trial_statue/trial_statue.glb", "object", None))
    trial_models.write_all(root / "assets/models")
    for name, source, output, actor in stand_ins:
        source = f"assets/models/{source}"
        asset = modelio.load(root / source)
        materials = [(m.name, "a stand-in") for m in asset.materials]
        (root / "tools/models").mkdir(parents=True, exist_ok=True)
        (root / "tools/models" / f"{name}.py").write_text(model_description(
            name, f"a stand-in {output} model", source, output, actor, materials, "collision",
            model_contents(asset, modelio)))
    model = modelkit.load_model(KIT_MODEL, root)
    # (And one streaming the object in while it's drawn, new-actor --stream: stream.c.in's)
    for kind, name, extra in (("prop", "Kit_Model", {"model": KIT_MODEL}), ("prop", "Kit_Object", {"obj": KIT_OBJECT}),
                              ("prop", "Kit_Stream_Object", {"obj": KIT_OBJECT, "stream": True})):
        ovl = out / f"ovl_{name}"
        ovl.mkdir(parents=True, exist_ok=True)
        for file, text in actor_files(name, actor_id, kind, f"a stand-in {kind} drawing an imported model",
                                      "MODINPUT_OWNER_NONE", **extra).items():
            (ovl / file).write_text(text)
            if file.endswith(".c"):
                files.append(ovl / file)
    # An event's variants (new-actor --kind event --solid, --keep, --object, --foreign): a seal Link walks into drawing
    # its own shape; one drawing an object of the mod's own, its flag a keep row; and one drawing a piece of another
    # game's (the proof piece, its header committed)
    variants = [("Kit_Event_Solid", True, False, None, None),
                ("Kit_Event_Solid_Keep_Object", True, True, KIT_OBJECT, None)]
    # (The one drawing a piece of another game's: only where the mod has that piece, its program and header committed)
    if re.search(rf"^DEFINE_FOREIGN\(\s*{KIT_FOREIGN}\s*,", (MOD / "src/mod_foreign.def").read_text(), re.M):
        variants.append(("Kit_Event_Foreign", False, False, None, KIT_FOREIGN))
    for name, solid, keep, obj, foreign in variants:
        ovl = out / f"ovl_{name}"
        ovl.mkdir(parents=True, exist_ok=True)
        tags, values, _ = event_variant(solid, keep, obj, foreign)
        if solid:
            # Its shape, which new-actor writes as a stand-in block of its own name: the kit's Block, under that name
            gen = solid_tools()
            gen.SHAPES[name.replace("_", "")] = gen.SHAPES["Block"]
            gen.write(ovl / f"z_{name.lower()}_piece.inc.c", [name.replace("_", "")], "A stand-in shape, for check.sh")
        for file, text in actor_files(name, actor_id, "event", f"a stand-in event ({', '.join(tags)})",
                                      "MODINPUT_OWNER_NONE", obj=obj, extra=values, tags=tags,
                                      foreign=foreign_draw_values(foreign, KIT_FOREIGN_ROOT) if foreign else None
                                      ).items():
            if file.endswith(".h"):
                text = text.replace("\n#endif\n", f"\n#define {place_flag_name(name)} 64 // (check.sh's stand-in: "
                                    "new-actor gives an event a row in tools/mod_flags.py)\n\n#endif\n")
                if foreign:
                    # (The piece's object isn't in the stand-in object table, which holds the templates' own objects
                    # only: its id a stand-in too)
                    text = text.replace("\n#endif\n", f"#define {foreign_object(foreign)} 0x2FF // (check.sh's "
                                        "stand-in: the piece's object, in the mod's own object table)\n\n#endif\n")
            (ovl / file).write_text(text)
            if file.endswith(".c"):
                files.append(ovl / file)
    (out / "ovl_Kit_Model" / f"{KIT_MODEL}_model.inc.c").write_text(import_model.overlay_c(model))
    tables = out / "object_tables"
    segment, oid, _ = import_model.object_name(KIT_OBJECT)
    folder = tables / "objects" / segment
    folder.mkdir(parents=True, exist_ok=True)
    obj = modelkit.load_model(KIT_OBJECT, root)
    (folder / f"{segment}.c").write_text(import_model.object_c(obj))
    (folder / f"{segment}.h").write_text(import_model.object_h(obj))
    files.append(folder / f"{segment}.c")
    (tables / "mod_objects.def").write_text(f"// (check.sh's stand-in, tools/kit.py templates)\n"
                                            f"DEFINE_MOD_OBJECT({segment}, {oid})\n")
    # (The table's include beside it, so that its "mod_objects.def" is the stand-in: a quoted include is looked for
    # beside the file that includes it first)
    (tables / "mod_object_table.h").write_text((MOD / "src/mod_object_table.h").read_text())
    (root / "src").mkdir(parents=True, exist_ok=True)
    (root / "src/mod_objects.def").write_text((tables / "mod_objects.def").read_text())
    (tables / "mod_objects.inc").write_text(import_model.spec_inc(root))
    # A solid piece's shape from a model (new-model --solid): the solid template's actor with it as its shape
    asset = modelio.load(root / "assets/models/trial_crate/trial_crate.obj")
    (root / "tools/models/kit_block.py").write_text(model_description(
        "kit_block", "a stand-in solid shape", "assets/models/trial_crate/trial_crate.obj", "solid", None,
        [(m.name, "a stand-in") for m in asset.materials], "collision", model_contents(asset, modelio)))
    gen = solid_tools()
    gen.SHAPES["KitBlock"] = modelkit.imported_shape("kit_block", root)
    ovl = out / "ovl_Kit_Solid_Model"
    ovl.mkdir(parents=True, exist_ok=True)
    gen.write(ovl / "z_kit_solid_model_piece.inc.c", ["KitBlock"], "A stand-in imported shape, for check.sh")
    for file, text in actor_files("Kit_Solid_Model", actor_id, "solid", "a stand-in solid piece of a model",
                                  "MODINPUT_OWNER_NONE", "KitBlock").items():
        (ovl / file).write_text(text)
        if file.endswith(".c"):
            files.append(ovl / file)
    # An object built in Python (new-model --object --modelkit): its generator from tools/templates/object_model.py.in,
    # run as check.sh runs it, its file compiled (and its faces checked for layers with the rest)
    segment, oid, prefix = import_model.object_name(KIT_MODELKIT)
    gen = root / "tools" / f"gen_{KIT_MODELKIT}_model.py"
    gen.parent.mkdir(parents=True, exist_ok=True)
    gen.write_text(render("object_model.py.in", {"NAME": KIT_MODELKIT, "ABOUT": "a stand-in object built in Python",
                                                 "SEGMENT": segment, "OID": oid, "PREFIX": prefix}))
    folder = out / "modelkit_object" / segment
    folder.mkdir(parents=True, exist_ok=True)
    for flag, file in (("--object", f"{segment}.c"), ("--header", f"{segment}.h")):
        ran = subprocess.run([sys.executable, str(gen), flag, KIT_MODELKIT, str(folder / file)], capture_output=True,
                             text=True, env={**os.environ, "PYTHONPATH": str(MOD / "tools")})
        if ran.returncode != 0:
            die(f"tools/templates/object_model.py.in doesn't run ({flag}):\n{ran.stdout}{ran.stderr}")
    files.append(folder / f"{segment}.c")
    # The mod's own data beside a piece's hole (new-foreign --model): its generator from
    # tools/templates/foreign_model.py.in, run the same way, its file compiled
    piece = "oot_kit_piece"
    fgen = root / "tools" / "gen_kit_piece_aura_model.py"
    fgen.write_text(render("foreign_model.py.in", {"PIECE": piece, "ABOUT": "a stand-in beside a piece's hole",
                                                   "SEGMENT": f"object_mod_{piece}", "OID": f"OBJECT_MOD_{piece.upper()}",
                                                   "PREFIX": f"gMod{pascal(piece)}", "SCRIPT": fgen.name}))
    ffolder = out / "foreign_model" / f"object_mod_{piece}"
    ffolder.mkdir(parents=True, exist_ok=True)
    for flag, file in (("--object", f"object_mod_{piece}_model.c"), ("--header", f"object_mod_{piece}_model.h")):
        ran = subprocess.run([sys.executable, str(fgen), flag, piece, str(ffolder / file)], capture_output=True,
                             text=True, env={**os.environ, "PYTHONPATH": str(MOD / "tools")})
        if ran.returncode != 0:
            die(f"tools/templates/foreign_model.py.in doesn't run ({flag}):\n{ran.stdout}{ran.stderr}")
    files.append(ffolder / f"object_mod_{piece}_model.c")
    # A room from a model (new-model --room): a scene's room file drawing it with its textures, the light baked in
    scenekit = scene_tools()
    (root / "tools/models/kit_hall.py").write_text(model_description(
        "kit_hall", "a stand-in room", "assets/models/trial_crate/trial_crate.obj", "room", None,
        [(m.name, "a stand-in") for m in asset.materials], "collision", model_contents(asset, modelio)))
    parts, collision = modelkit.imported_room("kit_hall", root)
    scene = scenekit.Scene("a stand-in scene whose room is an imported model", [scenekit.Room(parts, collision)],
                           [scenekit.Spawn((0, 40, 0))], [scenekit.WAY_BACK])
    room_file = out / "scenes" / "mod_kit_model" / "mod_kit_model_room_00.c"
    room_file.parent.mkdir(parents=True, exist_ok=True)
    room_file.write_text(scenekit.room_c("mod_kit_model", scene, 0))
    files.append(room_file)
    return files


# The stand-in skeletons (6.7): a rig from tools/templates/rig.py.in, an actor's own (new-model --rig, then new-actor
# --skeleton), and the trial's flower (tools/trial/trial_skeletons.py's glTF), an object of the mod's own
KIT_RIG = "kit_puppet"
KIT_SKIN = "kit_flower"


KIT_BODY = "OBJECT_COW:gCowSkel:gCowChewAnim:gCowMooAnim"  # check.sh's body (new-actor --body)
KIT_REMAKE = "ACTOR_EN_MS"  # check.sh's remake (new-actor --remake): the bean seller, a plain person of the game's


def skeleton_templates(out, decomp, actor_id):
    """The skeletons as new-model and new-actor --skeleton write them, in out/skeletons/ (a stand-in mod, as
    model_templates' out/models/): an actor of each kind whose template animates one (actor.c.in's) with the rig in its
    overlay (out/ovl_Kit_Skel_<Kind>/, its .inc.c and header the importer's), and a prop animating the flower, an
    object of the mod's own: its file and header go into out/object_tables/ beside model_templates' stand-in object,
    a second line of its stand-in src/mod_objects.def, and the spec written again, so check.sh compiles them, links
    the object on its own at segment 6 and compiles the game's object table with both"""
    modelkit, modelio, import_model = model_tools()
    sys.path.insert(0, str(MOD / "tools/trial"))
    import trial_skeletons  # noqa: E402

    root = out / "skeletons"
    (root / "tools/models").mkdir(parents=True, exist_ok=True)
    files = []
    (root / "tools/models" / f"{KIT_RIG}.py").write_text(rig_description(KIT_RIG, "a stand-in rig", "overlay", None))
    trial_skeletons.write_all(root / "assets/models")
    source = f"assets/models/{trial_skeletons.FLOWER}/{trial_skeletons.FLOWER}.glb"
    asset = modelio.load(root / source)
    (root / "tools/models" / f"{KIT_SKIN}.py").write_text(model_description(
        KIT_SKIN, "a stand-in skinned model", source, "object", None, [(m.name, "a stand-in") for m in asset.materials],
        None, model_contents(asset, modelio), animations=[a.name for a in asset.animations]))
    for kind in skeleton_kinds():
        name = f"Kit_Skel_{pascal(kind)}"
        ovl = out / f"ovl_{name}"
        ovl.mkdir(parents=True, exist_ok=True)
        model, skel = skeleton_values(KIT_RIG, root)
        model.actor = name
        (ovl / f"{KIT_RIG}_model.inc.c").write_text(import_model.overlay_c(model))
        (ovl / f"{KIT_RIG}_model.h").write_text(import_model.overlay_h(model))
        for file, text in actor_files(name, actor_id, kind, f"a stand-in {kind} animating a rig", "MODINPUT_OWNER_NONE",
                                      skel=skel).items():
            if kind in NPC_TEMPLATES and file.endswith(".h"):
                # A person's texts and place flag, which new-actor writes: stand-ins (person_standins), as the
                # templates' person's
                text = text.replace("\n#endif\n", "\n" + person_standins(name) + "\n#endif\n")
            (ovl / file).write_text(text)
            if file.endswith(".c"):
                files.append(ovl / file)
    # The flower, an object of the mod's own, and a prop animating it
    model, skel = skeleton_values(KIT_SKIN, root)
    tables = out / "object_tables"
    segment, oid, _ = import_model.object_name(KIT_SKIN)
    folder = tables / "objects" / segment
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{segment}.c").write_text(import_model.object_c(model))
    (folder / f"{segment}.h").write_text(import_model.object_h(model))
    files.append(folder / f"{segment}.c")
    ovl = out / "ovl_Kit_Skel_Object"
    ovl.mkdir(parents=True, exist_ok=True)
    for file, text in actor_files("Kit_Skel_Object", actor_id, "prop", "a stand-in prop animating an object's skeleton",
                                  "MODINPUT_OWNER_NONE", skel=skel).items():
        (ovl / file).write_text(text)
        if file.endswith(".c"):
            files.append(ovl / file)
    # And an item action streaming it in while it's drawn (new-actor --stream: stream.c.in's)
    ovl = out / "ovl_Kit_Stream_Skel"
    ovl.mkdir(parents=True, exist_ok=True)
    for file, text in actor_files("Kit_Stream_Skel", actor_id, "itemaction", "a stand-in item action streaming an "
                                  "object's skeleton", "MODINPUT_OWNER_NONE", skel=skel, stream=True).items():
        (ovl / file).write_text(text)
        if file.endswith(".c"):
            files.append(ovl / file)
    # A prop animating a body of the game's own (new-actor --body): the cow, a self-contained Flex skeleton, named by
    # symbol and compiled against the asset headers (the stand-ins without a ROM)
    ovl = out / "ovl_Kit_Skel_Body"
    ovl.mkdir(parents=True, exist_ok=True)
    for file, text in actor_files("Kit_Skel_Body", actor_id, "prop", "a stand-in prop animating a body of the game's",
                                  "MODINPUT_OWNER_NONE", skel=body_values("Kit_Skel_Body", KIT_BODY, 0.01, decomp,
                                                                          say=lambda _: None)).items():
        (ovl / file).write_text(text)
        if file.endswith(".c"):
            files.append(ovl / file)
    # Its line after the stand-in object's (model_templates'), in the list and the stand-in mod, and the spec again
    line = f"DEFINE_MOD_OBJECT({segment}, {oid})\n"
    for path in (tables / "mod_objects.def", out / "models/src/mod_objects.def"):
        path.write_text(path.read_text() + line)
    (tables / "mod_objects.inc").write_text(import_model.spec_inc(out / "models"))
    return files


def templates(args):
    out = args.dir
    free = free_slots(args.decomp) if (args.decomp / ".git").is_dir() else []
    vanilla = actor_lines((args.decomp / ACTOR_TABLE).read_text())
    actor_id = vanilla[free[0]][1][0] if free else "ACTOR_PLAYER"
    files = []
    for kind in KINDS:
        name = f"Kit_{pascal(kind)}"
        ovl = out / f"ovl_{name}"
        ovl.mkdir(parents=True, exist_ok=True)
        # A solid piece's shape (the generator's file, new-actor writes it): a stand-in, one of the kit's shapes
        shape = "Block" if kind in SOLID_TEMPLATES else None
        if shape:
            solid_tools().write(ovl / f"z_{name.lower()}_piece.inc.c", [shape], "A stand-in shape, for check.sh")
        # A minigame's line, quest and texts, which new-actor writes: stand-ins (its line the first, no quest)
        extra = {"GAME": "0", "QUEST": "MOD_QUEST_NONE", "TEXT": f"MOD_{name.upper()}_TEXT", "TEXT_OFFER_ID": "0x3E00",
                 "TEXT_WON_ID": "0x3E01", "TEXT_LOST_ID": "0x3E02"} if kind in MINIGAME_TEMPLATES else None
        # A blade's effects' line, which new-actor writes: a stand-in (the line's id is only in its comments)
        if kind in BLADE_FX_TEMPLATES:
            extra = {"BLADE": "MOD_BLADE_GREAT_FAIRY", "FX_COLUMN": "fxFlat", "FLAT_FLAG": " --flat"}
        for file, text in actor_files(name, actor_id, kind, f"a stand-in {kind}", "MODINPUT_OWNER_NONE",
                                      shape, extra=extra).items():
            if kind in EVENT_TEMPLATES and file.endswith(".h"):
                # Its place flag, which new-actor gives a row of the save-flag registry (mod_flags.h): a stand-in here
                text = text.replace("\n#endif\n", f"\n#define {place_flag_name(name)} 64 // (check.sh's stand-in: "
                                    "new-actor gives an event a row in tools/mod_flags.py)\n\n#endif\n")
            if kind in NPC_TEMPLATES and file.endswith(".h"):
                text = text.replace("\n#endif\n", "\n" + person_standins(name) + "\n#endif\n")
            (ovl / file).write_text(text)
            if file.endswith(".c"):
                files.append(ovl / file)
        if kind in NPC_TEMPLATES:
            person_model(name, f"a stand-in {kind}", ovl)
    # A boss's lines in the kit's tables, as new-actor writes them, compiled with the real registry
    (out / "code").mkdir(parents=True, exist_ok=True)
    (out / "code/z_mod_boss_spawn_lines.c").write_text(boss_lines(SPAWN.read_text(), actor_id, "A stand-in boss"))
    files.append(out / "code/z_mod_boss_spawn_lines.c")
    # A line of each kind in the scene additions table, as new-place writes them (with stand-ins), checked as
    # tools/check_places.py checks the table (but against the ROM) and compiled with the real module
    check_places, scenekit = place_tools()
    text = PLACE.read_text()
    for kind in PLACE_KINDS:
        values = {"ABOUT": f"A stand-in {kind}", "SCENE": "SCENE_MITURIN", "ROOM": "-1" if kind == "exit" else "0",
                  "ACTOR": {"replace": "ACTOR_OBJ_TSUBO", "transition": "ACTOR_DOOR_SHUTTER"}.get(kind,
                                                                                               "ACTOR_EN_DEKUBABA"),
                  "NEW_ACTOR": "ACTOR_EN_KUSA", "PARAMS": "0", "POS": f"{100 * PLACE_KINDS.index(kind)}, 0, -100",
                  "ROT": "0, 90, 0", "NEW_POS": "50, 0, 50", "ROT_Y": "90", "EXIT": "0x40" if kind == "door" else "0x01",
                  "ENTRANCE": "ENTRANCE(WOODFALL_TEMPLE, 0)" if kind == "door" else "ENTRANCE(WOODFALL, 0)",
                  "FLAGS": {"door": "MODPLACE_WAY_BACK", "replace": "MODPLACE_OFF_GROUND",
                            "exit": "MODPLACE_ARRIVE"}.get(kind, "0"),
                  "COND_FLAGS": "0", "HALF_DAYS": "HALFDAYBIT_DAWNS" if kind == "add" else "0",
                  "NEED": "{ MOD_FLAG_NONE, 0 }", "ITEM": "0"}
        if kind == "grotto":
            # Its holes into the mod's first scene (the place lines' way into a scene of the mod's), on every layer: a
            # mod with no scene of its own yet has no grotto line to write
            scenes = scenekit.mod_scene_lines(MOD / scenekit.MOD_SCENES)
            if not scenes:
                continue
            first = scenes[0]["entrance"][len("ENTR_SCENE_"):]
            values.update(ENTRANCE=f"ENTRANCE({first}, 0)", COND_FLAGS="MODCOND_ANY_LAYER", ROOM="-1")
        if kind == "drop":
            # A stand-in row of the pickup's (below), its item not owned
            values.update(NEW_ACTOR=check_places.DROP_ACTOR, PARAMS="EN_MOD_PICKUP_STAND_IN",
                          ITEM="ITEM_MOD_JOURNAL", COND_FLAGS="MODCOND_NOT_ITEM")
        actor = values["NEW_ACTOR"] if kind == "replace" else values["ACTOR"]
        values["OBJECT"] = scenekit.profile_object(args.decomp, actor) or "0"
        text = place_text(text, render("place_line.c.in", values, kind))
    # The drop's stand-in row, as new-place drop writes one: its name in the pickup's header (here, where the module
    # includes it), its number its place, after the rows there are, and its row at the end of the pickup's table
    source = (PICKUP_DIR / "z_en_mod_pickup.c").read_text()
    stand_in = len(re.findall(r"^\s*/\* EN_MOD_PICKUP_\w+ \*/ \{", source, re.M))
    pickup = ((PICKUP_DIR / "z_en_mod_pickup.h").read_text().replace(
                  PICKUP_NAMES_END, f"#define EN_MOD_PICKUP_STAND_IN {stand_in}\n" + PICKUP_NAMES_END),
              source.replace(PICKUP_ROWS_END, "    /* EN_MOD_PICKUP_STAND_IN */ { ITEM_MOD_JOURNAL, 0, 0, 0 },\n"
                             + PICKUP_ROWS_END))
    # (The table's own lines that place an object of the mod's own: it's compiled with the stand-in object table
    # searched first, which holds the templates' objects only, so their ids are stand-ins too)
    own = "".join(f"#define {oid} 0x2FF // (check.sh's stand-in: an object of the mod's own, in its object table)\n"
                  for oid in sorted(set(re.findall(r"\bOBJECT_MOD_\w+", text))))
    text = text.replace("static const ModPlaceLine sPlaceLines[] = {",
                        f"{own}#define EN_MOD_PICKUP_STAND_IN {stand_in}\nstatic const ModPlaceLine sPlaceLines[] = {{",
                        1)
    # A solid piece placed, as docs/adding-things.md shows it: the kit's overlay, a gate on the room's switch flag 0x10
    values = {"ABOUT": "A stand-in solid piece", "SCENE": "SCENE_MITURIN", "ROOM": "0", "ACTOR": "ACTOR_OBJ_MOD_SOLID",
              "NEW_ACTOR": "0", "PARAMS": "MODSOLID_PARAMS(MOD_SOLID_GATE, 0x10, 0)", "OBJECT": "GAMEPLAY_KEEP",
              "POS": "120, 0, -340", "ROT": "0, 90, 0", "NEW_POS": "0, 0, 0", "ROT_Y": "90", "EXIT": "0",
              "ENTRANCE": "0", "FLAGS": "0", "COND_FLAGS": "MODCOND_ANY_LAYER", "HALF_DAYS": "0",
              "NEED": "{ MOD_FLAG_NONE, 0 }", "ITEM": "0"}
    text = place_text(text, render("place_line.c.in", values, "add"))
    # An enemy placed with the kit's params for enemies (mod_enemy.h), as docs/adding-things.md shows it: a drop table
    # and the room's switch flag 0x11 that keeps it dead (a vanilla enemy stands in for one of the mod's)
    values = {**values, "ABOUT": "A stand-in enemy", "ROOM": "1", "ACTOR": "ACTOR_EN_FIREFLY",
              "PARAMS": "MODENEMY_PARAMS(0x90, 0x11, MODENEMY_STAY_SWITCH)", "POS": "-120, 0, -340",
              "OBJECT": scenekit.profile_object(args.decomp, "ACTOR_EN_FIREFLY") or "0", "COND_FLAGS": "0"}
    text = place_text(text, render("place_line.c.in", values, "add"))
    (out / "code").mkdir(parents=True, exist_ok=True)
    (out / "code/z_mod_place_lines.c").write_text(text)
    errors, _, _ = check_places.check(MOD, args.decomp, out / "code/z_mod_place_lines.c", rom=False, pickup=pickup)
    if errors:
        die("tools/templates/place_line.c.in's lines don't pass tools/check_places.py:\n  " + "\n  ".join(errors))
    files.append(out / "code/z_mod_place_lines.c")
    # Every general name of the kit's for puzzles and events (src/mod_event.h) used once, so a name that no longer
    # names the boss kit's piece fails to compile
    (out / "code/z_mod_event_names.c").write_text(event_names())
    files.append(out / "code/z_mod_event_names.c")
    # And the kit's general names for enemies (src/mod_enemy.h), the same way
    (out / "code/z_mod_enemy_names.c").write_text(enemy_names())
    files.append(out / "code/z_mod_enemy_names.c")
    # The conversation kit (src/mod_talk.h, src/kit/mod_talk.inc.c) on its own: every function and name of it used
    # once, a line of each kind in a table
    (out / "code/z_mod_talk_names.c").write_text(talk_names())
    files.append(out / "code/z_mod_talk_names.c")
    # A person's variants (6.4): with hours, and a shopkeeper, each on its own (the trial has both at once), and the
    # schedule and shop kits on their own, every name of them used once
    for tags in (("schedule",), ("shop",)):
        name = "Kit_Npc_" + "_".join(pascal(tag) for tag in tags)
        ovl = out / f"ovl_{name}"
        ovl.mkdir(parents=True, exist_ok=True)
        values = actor_values(name, actor_id, "npc", f"a stand-in npc ({', '.join(tags)})", "MODINPUT_OWNER_NONE")
        c, h = NPC_TEMPLATES["npc"]
        (ovl / (values["FILE"] + ".c")).write_text(render(c, values, "npc", tags))
        (ovl / (values["FILE"] + ".h")).write_text(render(h, values, "npc", tags).replace(
            "\n#endif\n", "\n" + person_standins(name, tags) + "\n#endif\n"))
        person_model(name, values["ABOUT"], ovl)
        files.append(ovl / (values["FILE"] + ".c"))
    # A person remaking one of the game's (new-actor --remake): its body, flags, size, scale and focus read from the
    # vanilla actor's file (KIT_REMAKE's), compiled against the asset headers as the --body prop is
    name = "Kit_Npc_Remake"
    ovl = out / f"ovl_{name}"
    ovl.mkdir(parents=True, exist_ok=True)
    spec, scale, remake, _ = remake_values(KIT_REMAKE, args.decomp)
    for file, text in actor_files(name, actor_id, "npc", f"a stand-in npc remaking {KIT_REMAKE}", "MODINPUT_OWNER_NONE",
                                  skel=body_values(name, spec, scale, args.decomp, say=lambda _: None), extra=remake,
                                  tags=("remake",)).items():
        if file.endswith(".h"):
            text = text.replace("\n#endif\n", "\n" + person_standins(name) + "\n#endif\n")
        (ovl / file).write_text(text)
        if file.endswith(".c"):
            files.append(ovl / file)
    (out / "code/z_mod_schedule_names.c").write_text(schedule_names())
    files.append(out / "code/z_mod_schedule_names.c")
    (out / "code/z_mod_shop_names.c").write_text(shop_names())
    files.append(out / "code/z_mod_shop_names.c")
    files += scene_templates(out, args.decomp)
    files += model_templates(out, args.decomp, actor_id)
    # Ocarina songs: a line of each kind in the songs' registry and the ability registry, and a song's teacher
    files += song_templates(out, args.decomp)
    # A game person's talk: the voice with a table of each kind (tools/templates/voice_table.c.in)
    files += voice_templates(out, args.decomp)
    files += skeleton_templates(out, args.decomp, actor_id)
    # A body drawn on Link: the kit's line, its look and its places as new-body writes them (tools/kit_parts/body.py)
    files += body_templates(out, args.decomp)
    values = module_values("kit_template", "a stand-in module")
    (out / "code").mkdir(parents=True, exist_ok=True)
    (out / "code/mod_kit_template.h").write_text(render("module.h.in", values))
    (out / "code/z_mod_kit_template.c").write_text(render("module.c.in", values))
    files.append(out / "code/z_mod_kit_template.c")
    for f in files:
        print(f)
