"""
The kit's paths and numbers, the decomp and the patch, the templates, and slots.

Part of tools/kit.py, not a module of its own: kit.py runs its parts in order (its _PARTS) in its own namespace, so the
names here are its globals, and the parts before this one's are seen here.
"""
PATCH = MOD / "patches/0001-mod-hooks.patch"
TEMPLATES = MOD / "tools/templates"
ACTOR_TABLE = "include/tables/actor_table.h"
SEQUENCE_TABLE = "include/tables/sequence_table.h"
# The mod's own songs' lines, which the game's sequence table includes at its end (patch-tools-seq-table-include)
MOD_SEQUENCE_TABLE = MOD / "src/mod_sequence_table.h"
KINDS = ("prop", "itemaction", "npc", "enemy", "boss", "room_boss", "event", "solid", "minigame", "blade_fx")
CATEGORY = {"prop": "ACTORCAT_PROP", "itemaction": "ACTORCAT_ITEMACTION", "npc": "ACTORCAT_NPC",
            "enemy": "ACTORCAT_ENEMY", "boss": "ACTORCAT_BOSS", "room_boss": "ACTORCAT_BOSS", "event": "ACTORCAT_PROP",
            "solid": "ACTORCAT_BG", "minigame": "ACTORCAT_NPC", "blade_fx": "ACTORCAT_SWITCH"}
# The kinds that are bosses: a boss fought in the open (boss.c.in), and one fought in a room of a dungeon or a building
# (boss_room.c.in: its doors sealed, its clear held, its rewards)
BOSSES = ("boss", "room_boss")
BOSS_TEMPLATES = {"boss": ("boss.c.in", "boss.h.in"), "room_boss": ("boss_room.c.in", "boss_room.h.in")}
# The kinds that start on the skeleton kit (stand-psi-stand-skeleton-object): a character of each is a stand-in rig of
# its own, tools/models/<name>_body.py from tools/templates/rig.py.in (a wooden puppet, its Idle and Wave), imported into
# its overlay, unless --skeleton or --body names one or --plain asks for none (the template's stand-in flame, or a
# --model or --object); the rig's scale for each (the puppet is 41 units tall at 1: a boss's stands about 100)
RIG_KINDS = {"prop": 1, "itemaction": 1, "npc": 1.6, "enemy": 1, "boss": 2.5, "room_boss": 2}
# A puzzle or an event (event.c.in), on the kit's general names (src/mod_event.h): its saved state a place flag
EVENT_TEMPLATES = {"event": ("event.c.in", "event.h.in")}
# A solid piece with a behaviour of its own (solid.c.in), on the kit's helpers (src/mod_solid.h): its shape is a
# function of tools/gen_solid_pieces.py, written to its own file (<file>_piece.inc.c)
SOLID_TEMPLATES = {"solid": ("solid.c.in", "solid.h.in")}
# An enemy (enemy.c.in), on the kit's general names for fighting (src/mod_enemy.h) and its overlay kit
# (src/kit/mod_enemy.inc.c): its params MODENEMY_PARAMS (what it drops, the flag that keeps it dead)
ENEMY_TEMPLATES = {"enemy": ("enemy.c.in", "enemy.h.in")}
# A person (npc.c.in), on the kit's conversations (src/mod_talk.h, the overlay kit src/kit/mod_talk.inc.c): its texts
# written by new-text (NPC_TEXTS), its gift's place flag, and its model a generator of its own (person.py.in)
NPC_TEMPLATES = {"npc": ("npc.c.in", "npc.h.in")}
# A person who starts a minigame when Link talks to it (minigame.c.in), on the kit's ModGame (src/mod_game.h, its overlay
# kit src/kit/mod_game.inc.c): its line in src/mod_games.def (its best score's slot), its texts, its quest if it has one
MINIGAME_TEMPLATES = {"minigame": ("minigame.c.in", "minigame.h.in")}
# A blade's effects' actor (blade_fx.c.in): a line of the blade registry's fx or fxFlat (src/mod_blades.def, new-actor
# --blade LINE [--flat]), kept alive by the registry while the line's in Link's hand, ending itself when it isn't
# wanted (its going test), reading his swings through the swing kit (src/kit/mod_blade_swing.inc.c); ACTORCAT_SWITCH,
# so it updates after the frame's collision pass and before Player (tools/check_blades.py wants all of it)
BLADE_FX_TEMPLATES = {"blade_fx": ("blade_fx.c.in", "blade_fx.h.in")}
# The quest log's quests and the minigames (src/mod_quests.def, src/mod_games.def): what the save has room for
# (mod_quest.h's MOD_QUEST_MAX and MODQUEST_STEPS_MAX, mod_game.h's MOD_GAME_MAX)
QUESTS = MOD / "src/mod_quests.def"
GAMES = MOD / "src/mod_games.def"
QUEST_MAX, QUEST_STEPS_MAX, GAME_MAX = 16, 14, 4
# The last of each kept for the trial build's (tools/kit.py trial adds a quest and a minigame to the mod's own lines,
# so a mod with every slot taken would fail check.sh and the trial build): the mod's own have one fewer
QUEST_MOD_MAX, GAME_MOD_MAX = QUEST_MAX - 1, GAME_MAX - 1
# A new overlay's size budget until it's been built (tools/check_sizes.py: then set it about 10% above its size). The
# templates come to about 1 KB (an actor) and 14 KB (a boss: its title card and its name in the ROM only, none in it);
# a person's to 16.3 KB (10.7 KB of it its model, 3.6 KB the conversation kit), so 18: raised on purpose from 16
# (2026-11-27) when its hair and eyes were painted into its head (modelkit.paint), its three faces of eyes each a piece
# of the head's own surface, never laid over it (docs/adding-things.md, "A model")
START_BUDGET = {"boss": 24, "npc": 18, "other": 8}
# And a person's for each variant it has (--schedule, --shop: their overlay kits)
START_BUDGET_NPC_MORE = 4
# And a character's that starts on a rig of its own (RIG_KINDS: its stand-in puppet's about 4 KB of skeleton and
# animations, the skeleton kit's code about 1 KB; the enemy template's 9.3 KB with it), raised on purpose with the
# skeleton default (stand-psi-stand-skeleton-object)
START_BUDGET_RIG_MORE = 8
# A new object of the mod's own's (new-model --object), in KB, until it's been built: then set it about 10% above the
# size check.sh prints (an imported prop is a few KB, a skeleton's look tens of KB)
START_OBJECT_BUDGET = 64
ITEM_ID_FIRST, ITEM_ID_LAST = 0xD0, 0xEF
TEXT_IDS = range(0x3E00, 0x3F00)
VANILLA_SEQUENCES = 0x80
SEQUENCE_SLOTS = 0x100  # seqLoadStatus, enlarged through the patch (z64audio.h)
FORMS = {"fd": "PLAYER_FORM_FIERCE_DEITY", "goron": "PLAYER_FORM_GORON", "zora": "PLAYER_FORM_ZORA",
         "deku": "PLAYER_FORM_DEKU", "human": "PLAYER_FORM_HUMAN"}


def add_message(text, block):
    """assets/text/mod_message_data.h's `text` with a message of the mod's added, at the end of its messages"""
    return text.rstrip("\n") + "\n" + block


def die(message):
    sys.exit(f"error: {message}")


def rel(path):
    try:
        return Path(path).resolve().relative_to(MOD).as_posix()
    except ValueError:
        return str(path)


def pascal(name):
    """foo_bar or FOO_BAR -> FooBar"""
    return "".join(part[:1].upper() + part[1:].lower() for part in name.split("_") if part)


# ---------------------------------------------------------------------------------------------------------------------
# The decomp and the patch


def vanilla_diff(decomp):
    return subprocess.run(["git", "-C", str(decomp), "--no-pager", "diff", "--no-color", "--no-ext-diff"],
                          check=True, capture_output=True).stdout


def write_patch(decomp):
    """Saves the decomp's vanilla edits into the patch: what it did, as a line"""
    others = [p.name for p in sorted((MOD / "patches").glob("*.patch")) if p != PATCH]
    if others:
        die(f"patches/ has other patches too ({', '.join(others)}): the decomp's diff is all of them")
    diff = vanilla_diff(decomp)
    if not diff:
        die(f"{decomp} has no edits to vanilla files (is it set up?): the patch is left as it is")
    old = PATCH.read_bytes() if PATCH.exists() else b""
    if diff == old:
        return f"{rel(PATCH)} already has every edit"
    PATCH.write_bytes(diff)
    files = sum(1 for line in diff.splitlines() if line.startswith(b"+++ "))
    return f"saved {rel(PATCH)} ({files} files)"


def require_saved(decomp):
    """Refuses unless the decomp's vanilla files are exactly the patch's: nothing unsaved (a command that saves the
    patch would take it in unseen), and nothing older (a command that saves would put the old patch back)"""
    if not (decomp / ".git").is_dir():
        die(f"{decomp} isn't a decomp set up by scripts/setup.sh: run it first")
    diff = vanilla_diff(decomp)
    if diff == PATCH.read_bytes():
        return
    if not diff:
        die(f"{decomp} has no patch applied: run scripts/setup.sh first")
    # What setup.sh applied last (the patches' hash, as it keeps it): a patch changed since (a pull, a checkout) has
    # to be applied before anything is added to it
    marker = decomp / ".mod_patches_applied"
    patch_hash = subprocess.run(["git", "hash-object", "--stdin"], input=PATCH.read_bytes(), check=True,
                                capture_output=True).stdout.decode().strip()
    if marker.exists() and marker.read_text().strip() != patch_hash:
        die(f"the patch changed since {decomp} was set up: run scripts/setup.sh first (it refuses, and says so, if "
            "the decomp has edits of its own that aren't saved)")
    die(f"{decomp} has edits to vanilla files that aren't saved into the patch: save them (tools/kit.py save-patch) "
        "or throw them away (scripts/setup.sh --discard), then run this again")


class Changes:
    """Every file a command writes, held until all of them are worked out, then written together (so a command that
    fails part way writes nothing)"""

    def __init__(self):
        self.files = {}
        self.created = set()

    def read(self, path):
        return self.files[path] if path in self.files else path.read_text()

    def write(self, path, text):
        self.files[path] = text

    def new(self, path, text):
        if path.exists() or path in self.files:
            die(f"{rel(path)} already exists")
        self.created.add(path)
        self.files[path] = text

    def apply(self):
        for path, text in self.files.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
            print(f"  {'created' if path in self.created else 'edited '} {rel(path)}")


def insert_after_last(text, pattern, new, what):
    """`new` (lines) after the last line matching `pattern`"""
    matches = list(re.finditer(pattern, text, re.M))
    if not matches:
        die(f"can't find where {what} goes")
    end = text.index("\n", matches[-1].end()) + 1
    return text[:end] + new + text[end:]


def call_end(text, start):
    """The end of the parenthesised (or braced) thing starting at text[start:], past its closing ',' and newline"""
    depth, i, quote = 0, start, False
    while i < len(text):
        c = text[i]
        if quote:
            if c == "\\":
                i += 1
            elif c == '"':
                quote = False
        elif c == '"':
            quote = True
        elif c in "({":
            depth += 1
        elif c in ")}":
            depth -= 1
            if depth == 0:
                return text.index("\n", i) + 1
        i += 1
    die("unbalanced brackets")


def run_tool(*args):
    """A script of the mod's, run from the mod's directory with paths relative to it: what it printed"""
    args = [rel(a) if isinstance(a, Path) else a for a in args]
    out = subprocess.run([sys.executable] + args, capture_output=True, text=True, cwd=MOD)
    if out.returncode != 0:
        die(f"{' '.join(args)} failed:\n{out.stdout}{out.stderr}")
    return out.stdout.strip() or f"ran {args[0]}"


def next_steps(steps):
    print("Left to do by hand:")
    for i, step in enumerate(steps, 1):
        print(textwrap.fill(step, 116, initial_indent=f"  {i}. ", subsequent_indent="     "))


# ---------------------------------------------------------------------------------------------------------------------
# Templates


def render(name, values, kind=None, tags=()):
    """tools/templates/<name> with each @KEY@ filled in, and only the lines of `@if <kinds>` ... `@endif` blocks that
    are for `kind` (or one of `tags`: model, object), and of `@unless <kinds>` ... `@endif` blocks that are for none
    of them"""
    out, keep = [], True
    have = {kind, *tags}
    for line in (TEMPLATES / name).read_text().splitlines(keepends=True):
        if line.startswith("@if "):
            keep = bool(have & set(line.split()[1:]))
            continue
        if line.startswith("@unless "):
            keep = not (have & set(line.split()[1:]))
            continue
        if line.startswith("@endif"):
            keep = True
            continue
        if keep:
            out.append(line)
    text = "".join(out)
    for key, value in values.items():
        text = text.replace(f"@{key}@", value)
    left = re.findall(r"@[A-Z_]+@", text)
    if left:
        die(f"tools/templates/{name}: nothing fills in {', '.join(sorted(set(left)))}")
    return text


def actor_values(name, actor_id, kind, about, owner, shape=None, model=None, obj=None, skel=None):
    upper = name.upper()
    values = {"NAME": name, "STRUCT": name.replace("_", ""), "ACTOR_ID": actor_id, "FILE": "z_" + name.lower(),
              "UPPER": upper, "GUARD": f"Z_{upper}_H", "CATEGORY": CATEGORY[kind], "KIND": kind, "ABOUT": about,
              "INPUT_OWNER": owner, "SHAPE": shape or name.replace("_", ""),
              "LOWER": name.lower(), "SELF": "actor"}
    if model:
        values.update({"MODEL": model, "MPASCAL": pascal(model), "MUPPER": model.upper()})
    if obj:
        values.update({"OBJECT": obj, "OPASCAL": pascal(obj), "OUPPER": obj.upper()})
    if skel:
        values.update(skel)
        if skel["SKEL_OUTPUT"] == "object":
            obj = skel["SKEL_MODEL"]
            values.update({"OBJECT": obj, "OPASCAL": pascal(obj), "OUPPER": obj.upper()})
    return values


# An actor that streams its object in while it's drawn (new-actor --stream) instead of naming it in its profile: a prop or
# an item action drawing an object of the mod's own, or animating a skeleton in one (stream.c.in, on the look kit's
# ModLook, src/mod_look.h)
STREAM_TEMPLATES = ("stream.c.in", "stream.h.in")
STREAM_KINDS = ("prop", "itemaction")


def actor_templates(kind, stream=False):
    """(the .c's template, the .h's) of an actor of `kind` (`stream`: one streaming its object, STREAM_TEMPLATES)"""
    if stream:
        return STREAM_TEMPLATES
    return {**BOSS_TEMPLATES, **EVENT_TEMPLATES, **SOLID_TEMPLATES, **ENEMY_TEMPLATES,
            **NPC_TEMPLATES, **MINIGAME_TEMPLATES, **BLADE_FX_TEMPLATES}.get(kind, ("actor.c.in", "actor.h.in"))


def template_draws(kind, tag):
    """Whether `kind`'s template draws an imported model (tag "model"), an object of the mod's own ("object") or a
    piece of another game's ("foreign"): it
    has the `@if <tag>` blocks that include, scale and draw it. Read from the template itself, so a kind given a
    template of its own without them is refused rather than its --model or --object ignored"""
    return any(line.startswith("@if ") and tag in line.split()[1:]
               for line in (TEMPLATES / actor_templates(kind)[0]).read_text().splitlines())


def skeleton_kinds():
    """The kinds whose template animates a skeleton (has @if skeleton blocks): new-actor --skeleton is for them"""
    return [kind for kind in KINDS if template_draws(kind, "skeleton")]


def skeleton_tags(kind, skel):
    """The template's tags for an actor animating a skeleton (`skel`, skeleton_values' or body_values'; none: ())"""
    if not skel:
        return ()
    return (("skeleton",) + ("skelprop",) * (kind in ("prop", "itemaction")) +
            ("skel_object",) * (skel["SKEL_OUTPUT"] == "object") +
            (("body",) if skel["SKEL_OUTPUT"] == "body" else ("skel_own",)))


def actor_files(name, actor_id, kind, about, owner, shape=None, model=None, obj=None, skel=None, extra=None,
                stream=False, tags=(), foreign=None):
    """{file name: text} of an actor's overlay (drawing an imported model of its own, or an object of the mod's, or
    animating a skeleton: skel, skeleton_values'; `extra`: values of its kind's own, a minigame's or a remake's;
    `stream`: its object streamed in while it's drawn, stream.c.in's; `tags`: more of the template's blocks, a
    remake's; `foreign`: a piece of another game's it draws, foreign_draw_values')"""
    values = {**actor_values(name, actor_id, kind, about, owner, shape, model, obj, skel), **(extra or {}),
              **(foreign or {})}
    tags = ("model",) * bool(model) + ("object",) * bool(obj) + ("foreign",) * bool(foreign) + \
        skeleton_tags(kind, skel) + tuple(tags)
    c, h = actor_templates(kind, stream)
    return {values["FILE"] + ".c": render(c, values, kind, tags), values["FILE"] + ".h": render(h, values, kind, tags)}


def event_variant(solid, keep, obj, foreign):
    """An event's template tags and values (new-actor --kind event --solid, --keep, --object, --foreign: event.c.in's
    @if blocks, which don't nest, so each pairing it needs is a tag of its own) and its traits' kind (a solid's
    defaults: NO_LIFT)"""
    drawn = solid or obj or foreign
    tags = (("solid",) * solid + ("keep",) * keep + ("drawn",) * bool(drawn) +
            ("solid_bare",) * (solid and not (obj or foreign)) + ("solid_object",) * bool(solid and obj) +
            ("object_plain",) * bool(obj and not solid) + ("foreign_plain",) * bool(foreign and not solid))
    values = {"CATEGORY": CATEGORY["solid"], "SELF": "dyna.actor"} if solid else {}
    return tags, values, "solid" if solid else "event"


def module_values(name, about):
    return {"MODULE": name, "MSTRUCT": "Mod" + pascal(name), "MPREFIX": "Mod" + pascal(name),
            "GLOBAL": "gMod" + pascal(name), "MGUARD": f"MOD_{name.upper()}_H", "ABOUT": about}


# ---------------------------------------------------------------------------------------------------------------------
# slots


ACTOR_LINE = re.compile(r"^/\* 0x([0-9A-F]+) \*/ (DEFINE_ACTOR\w*)\(([^)]*)\)(.*)$")


def actor_lines(text):
    """slot: (macro, args, rest of the line, the line)"""
    lines = {}
    for line in text.splitlines():
        m = ACTOR_LINE.match(line.strip())
        if m:
            lines[int(m.group(1), 16)] = (m.group(2), [a.strip() for a in m.group(3).split(",")], m.group(4), line)
    return lines


def free_slots(decomp):
    """The slots the game leaves unset (DEFINE_ACTOR_UNSET(ACTOR_UNSET_xx) in the committed decomp: not the
    version-dependent ones, whose ids the game's own actors name) that no actor of the mod's has taken"""
    vanilla = actor_lines(subprocess.run(["git", "-C", str(decomp), "show", f"HEAD:{ACTOR_TABLE}"], check=True,
                                         capture_output=True, text=True).stdout)
    table = actor_lines((decomp / ACTOR_TABLE).read_text())
    return [slot for slot, (macro, args, _, _) in sorted(vanilla.items())
            if macro == "DEFINE_ACTOR_UNSET" and args[0].startswith("ACTOR_UNSET_")
            and table.get(slot, ("",))[0] == "DEFINE_ACTOR_UNSET"]


def slots(args):
    require_saved(args.decomp)
    free = free_slots(args.decomp)
    table = actor_lines((args.decomp / ACTOR_TABLE).read_text())
    mod = [(slot, entry[1][0]) for slot, entry in sorted(table.items()) if "// Mod" in entry[2]]
    print(f"The mod's actors ({len(mod)}): " + ", ".join(f"0x{s:03X} {n}" for s, n in mod))
    print(f"Free slots ({len(free)}; tools/kit.py new-actor takes the first):")
    print(textwrap.fill(", ".join(f"0x{s:03X}" for s in free), 116, initial_indent="  ", subsequent_indent="  "))
