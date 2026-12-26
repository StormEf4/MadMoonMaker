"""
Ocarina of Time's creatures by their own code in a built game (maker/README.md, "Ocarina of Time's creatures"): an actor
of that game's, its overlay a file of the maker's own Ocarina ROM, that Majora's Mask runs as one of its own. What has to
be another number in it (where a structure's field is, the function a call goes to, an actor's or an object's number) is
oot_actors.json's to say (maker/oot/make_actors.py writes it: places, numbers and names, nothing of the ROM's).

As with Ocarina's models none of it is ever in what's shared: the project's creatures are one file of zeros, a hole, and
the kit's fill table says how whoever has both games makes it from their own copy (ootpack.py). The runtime
(z_mod_maker_ocarina.c) gives each its row of the actor table once the hole's marked filled.

  catalog()            the list, read once
  needed(actor)        the actors an actor's code brings in besides itself, and the objects of theirs
  numbers(rt, ...)     the numbers its actors and objects have in a project
  numbers_checked(rt)  that the list is this runtime's
  Made                 a project's: the file of them, its program, each one's record
  Whole                an object of Ocarina's as it is, for a creature
"""

import json
import struct
from pathlib import Path

from . import gameroom, oot, ootroom
from .base import need

# The ones a room can have as an enemy (parts/puzzles.py's "enemy" kind): {what a project calls it: (its actor in
# Ocarina's code, {variant: its params}, the first the default)}
ENEMIES = {
    "oot_anubis": ("En_Anubice_Tag", {"normal": 0x0005}),
    "oot_armos": ("En_Am", {"normal": 0xFFFF, "statue": 0x0000}),
    "oot_baby_dodongo": ("En_Dodojr", {"normal": 0x0000}),
    "oot_bari": ("En_Vali", {"normal": 0xFFFF}),
    "oot_beamos": ("En_Vm", {"small": 0x0501, "large": 0x0500}),
    "oot_biri": ("En_Bili", {"normal": 0xFFFF}),
    "oot_bubble": ("En_Bb", {"blue": 0xFFFF, "red": 0xFFFE, "white": 0x00FD, "green": 0x01FC, "big_green": 0x04FB}),
    "oot_dead_hand": ("En_Dh", {"normal": 0xFFFF}),
    "oot_dead_hands_hand": ("En_Dha", {"normal": 0xFFFF}),
    "oot_deku_baba": ("En_Dekubaba", {"normal": 0x0000, "big": 0x0001}),
    "oot_dinolfos": ("En_Zf", {"normal": 0xFFFE}),
    "oot_dodongo": ("En_Dodongo", {"normal": 0xFFFF}),
    "oot_electric_tentacle": ("En_Bx", {"normal": 0xFF80}),
    "oot_flare_dancer": ("En_Fd", {"normal": 0xFFFF}),
    "oot_flobbery": ("En_Brob", {"normal": 0x00FF}),
    "oot_floormaster": ("En_Floormas", {"normal": 0x0000, "unseen": 0x8000}),
    "oot_freezard": ("En_Fz", {"still": 0x0000, "rises": 0xFFFF}),
    "oot_gerudo_thief": ("En_GeldB", {"normal": 0x0000}),
    "oot_gibdo": ("En_Rd", {"normal": 0x7FFE}),
    "oot_gohma_larva": ("En_Goma", {"egg": 0x0006, "ceiling": 0x0008}),
    "oot_guay": ("En_Crow", {"normal": 0x0000}),
    "oot_iron_knuckle": ("En_Ik", {"silver": 0xFF01, "black": 0xFF02, "white": 0xFF03}),
    "oot_keese": ("En_Firefly", {"normal": 0x0002, "perched": 0x0003, "fire": 0x0000, "ice": 0x0004, "unseen": 0x8003}),
    "oot_leever": ("En_Reeba", {"small": 0x0000, "big": 0x0001}),
    "oot_like_like": ("En_Rr", {"normal": 0xFFFF}),
    "oot_lizalfos": ("En_Zf", {"normal": 0xFFFF}),
    "oot_mad_scrub": ("En_Dekunuts", {"one": 0xFF00, "three": 0x0300}),
    "oot_moblin": ("En_Mb", {"club": 0x0000, "spear": 0xFFFF}),
    "oot_octorok": ("En_Okuta", {"one": 0xFF00, "three": 0x0300}),
    "oot_peahat": ("En_Peehat", {"ground": 0xFFFF, "flying": 0x0000}),
    "oot_poe": ("En_Poh", {"normal": 0x0000, "sharp": 0x0002, "flat": 0x0003}),
    "oot_poe_sister": ("En_Po_Sisters", {"purple": 0x0000, "red": 0x0100, "blue": 0x0200, "green": 0x0300}),
    "oot_redead": ("En_Rd", {"normal": 0x7F01, "walking": 0x7F00, "crying": 0x7F02, "unseen": 0x7F03}),
    "oot_shell_blade": ("En_Sb", {"normal": 0xFFFF}),
    "oot_skull_kid": ("En_Skj", {"normal": 0xFFFF}),
    "oot_skulltula": ("En_St", {"normal": 0x0000, "big": 0x0001, "unseen": 0x0002}),
    "oot_skullwalltula": ("En_Sw", {"normal": 0x0000}),
    "oot_spike": ("En_Ny", {"normal": 0x0000}),
    "oot_stalchild": ("En_Skb", {"small": 0x0000, "big": 0x0005}),
    "oot_stalfos": ("En_Test", {"normal": 0xFFFF, "ceiling": 0x0003, "unseen": 0x0000}),
    "oot_stinger": ("En_Eiyer", {"normal": 0x000A, "four": 0x0000}),
    "oot_tailpasaran": ("En_Tp", {"normal": 0xFFFF}),
    "oot_tektite": ("En_Tite", {"red": 0xFFFF, "blue": 0xFFFE}),
    "oot_tentacle": ("En_Ba", {"red": 0xFF00, "green": 0xFF01, "blue": 0xFF02}),
    "oot_torch_slug": ("En_Bw", {"normal": 0xFFFF}),
    "oot_wallmaster": ("En_Wallmas", {"normal": 0x0001, "again": 0x0000}),
    "oot_water_stinger": ("En_Weiyer", {"normal": 0x0000}),
    "oot_withered_deku_baba": ("En_Karebaba", {"normal": 0x0001}),
    "oot_wolfos": ("En_Wf", {"normal": 0xFF00, "white": 0xFF01}),
}

# Those that go along a path, round and round it: {(an enemy, its variant): (where its number goes in the params, the most
# it can be, how high over it it goes)}. One given no path goes to and fro, the way it looks (parts/puzzles.py)
PATHS = {("oot_bubble", "white"): (8, 254, 45), ("oot_bubble", "big_green"): (12, 15, 110)}
# Those that begin over the floor, as that game's rooms have them: {an enemy, or it and its variant: how high}, and under
# the ceiling: {...: how far} (a room's with none: under UNDER_THE_SKY). One put at a height of its own begins there
UP = {"oot_biri": 60, ("oot_bubble", "green"): 45, "oot_gerudo_thief": 300, "oot_guay": 200, "oot_keese": 100,
      "oot_skulltula": 150}
HANGS = {"oot_bari": 40, ("oot_gohma_larva", "ceiling"): 40, "oot_tentacle": 40}
UNDER_THE_SKY = 400
# Those that live in water, and are gone at once out of it
SWIMS = ("oot_octorok", "oot_water_stinger")
# An entry's plain z rotation, a switch flag one waits for before it comes: the host's that's always on
# (EN_MAKER_OCARINA_SWITCH_ON), so that it comes to Link when he's near
WAITS = {"oot_gerudo_thief": 0x40}
# One that comes up only once another has hold of Link
WAITS_FOR = {"oot_dead_hand": "oot_dead_hands_hand"}
# Ocarina's actor of a piece of a body come apart, and the host's functions that make one (ovl_En_Maker_Ocarina)
PART = "En_Part"
PARTED = ("host:BodyBreak_SpawnParts", "host:func_800358DC")

LOW, JUMP, HIGH, SKIP = 0, 1, 2, 3  # The kit's edit_words' kinds (tools/fillkit.py)
MOST = 249          # The most edits one op has: its arguments are 255 at most, six of them its own
FAR = {LOW: 0x3FFF, HIGH: 0x3FFF, JUMP: 0xF}  # How many words past the last one an edit's own skip goes
ALIGN = 16
LIGHT = 22  # A scene's light, in its file
KEPT = 4            # Files kept made, the last used: the project is checked on every change
_LIST = {}
_MADE = {"rom": None, "kept": {}}


# What they say: the maker's own words, for that game's where Majora's Mask hasn't the same (maker/oot/actor_names.py)
SAYS = "OCARINA_TEXT_"
TEXTS = {
    "COMPOSER_BEATEN": {"text": "{shift:20}Oh, no... you've beaten me!\n{shift:12}And my song isn't even finished..."},
    "GERUDO_CAUGHT": {"text": "Got you!\nAnd out you go!"},
    "POE_BEATEN": {"text": "{shift:20}You've beaten a {red}Poe{/}!{break}Will you catch it in a bottle?\n"
                           "{two-choice}{green}Yes\nNo", "box": "tatl"},
    "POE_CAUGHT": {"text": "{shift:20}You caught the {red}Poe{/}!", "box": "tatl"},
    "POE_LET_GO": {"text": "{shift:20}You let it be, for today.", "box": "tatl"},
    "POE_NO_BOTTLE": {"text": "{shift:20}You've no empty bottle\n{shift:20}to catch it in.", "box": "tatl"},
    # The bosses', whose cutscenes wait for them, or go on while they stand (those close by themselves)
    "PHANTOM_END": {"text": "{shift:30}So you've bested him...{break-delayed:60}{shift:12}He was only my shadow.\n"
                            "{shift:12}You'll find me taller.{break-delayed:60}{shift:12}Let the dark have him back!{fade:60}"},
    "MORPHA_WATER": {"text": "{shift:20}{name}, the water...\n{shift:20}It moves by itself!", "box": "tatl"},
    "TWINROVA_COMES": {"text": "{shift:20}Do you hear that, sister?\n{shift:20}Somebody's come to play!{fade:90}"},
    "TWINROVA_FIRE": {"text": "{shift:20}I'll see this one burn!{fade:60}"},
    "TWINROVA_ICE": {"text": "{shift:20}And I, this one freeze!{fade:60}"},
    "TWINROVA_TOGETHER": {"text": "{shift:20}{quick}Sister! Both of us, now!{/quick}{fade:30}"},
    "TWINROVA_ONE": {"text": "{shift:40}{quick}Two witches...{/quick}{break-delayed:40}{shift:40}{quick}one Twinrova!{/quick}"
                             "{fade:40}"},
    "TWINROVA_END_1": {"text": "{shift:30}Why, sister...\n{shift:30}I'm as light as a feather.{fade:90}"},
    "TWINROVA_END_2": {"text": "{shift:30}Sister!{break-delayed:60}{shift:30}There's a light over us!{fade:60}"},
    "TWINROVA_END_3": {"text": "{shift:30}And it's pulling!\n{shift:30}Is this the end of us?{fade:60}"},
    "TWINROVA_END_4": {"text": "{shift:30}It's your doing!\n{shift:30}You and your fire!{fade:40}"},
    "TWINROVA_END_5": {"text": "{shift:30}Mine? Your ice, you mean!{fade:40}"},
    "TWINROVA_END_6": {"text": "{shift:30}You never could aim!{fade:40}"},
    "TWINROVA_END_7": {"text": "{shift:30}{quick}I was aiming at you!{/quick}{fade:20}"},
    "TWINROVA_END_8": {"text": "{shift:30}{quick}At me? You old bat!{/quick}{fade:30}"},
    "TWINROVA_END_9": {"text": "{shift:30}{quick}You're the older bat!{/quick}{fade:30}"},
    "TWINROVA_END_10": {"text": "{shift:30}{quick}Take that back!{/quick}{fade:20}"},
    "TWINROVA_END_11": {"text": "{shift:30}{quick}Never!{/quick}{fade:10}"},
    "TWINROVA_END_12": {"text": "{shift:30}{quick}Ooh, you!{/quick}{fade:4}"},
    "TWINROVA_END_13": {"text": "{shift:30}{quick}No, you!{/quick}{fade:4}"},
    "TWINROVA_END_14": {"text": "{shift:30}{quick}You'll hear from us!{/quick}{fade:40}"},
    "GANONDORF_1": {"text": "{shift:20}So. Somebody climbs all\n{shift:20}the way up here, after all."},
    "GANONDORF_2": {"text": "{shift:20}Do you hear how quiet it\n{shift:20}has grown out there?{break}"
                            "{shift:20}They all know whom you've\n{shift:20}come to see."},
    "GANONDORF_3": {"text": "{shift:20}They'll wait a long time\n{shift:20}for you to come back down."},
    "GANONDORF_4": {"text": "{shift:20}Come, then!"},
    "GANONDORF_5": {"text": "{shift:20}Show me what you have!"},
    "GANONDORF_DARK": {"text": "{shift:20}{name}! The dark\n{shift:20}round him won't let me\n{shift:20}near!"
                               "{break}{shift:20}This one you'll have\n{shift:20}to do without me!", "box": "tatl"},
    "GANONDORF_END_1": {"text": "{shift:20}No... This can't be...\n{shift:20}Beaten... by you?"},
    "GANONDORF_END_2": {"text": "{shift:20}{name}...!"},
    "GANONDORF_END_3": {"text": "{shift:20}He wanted everything there\n{shift:20}is, and now it's gone.{break}"
                                "{shift:20}It's done, {name}.\n{shift:20}You've done it."},
    "GANONDORF_END_4": {"text": "{shift:20}{name}, listen!\n{shift:20}The walls are giving way!{break}"
                                "{shift:20}This tower won't stand\n{shift:20}much longer."},
    "GANONDORF_END_5": {"text": "{shift:20}Out of here, quickly!"},
    "GANON_NOISE": {"text": "{shift:20}What was that?\n{shift:20}Something moved in there."},
    "GANON_TATL": {"text": "{shift:20}I'm staying by you\n{shift:20}this time, {name}!", "box": "tatl"},
    "GANON_SWORD": {"text": "{shift:20}Your sword! It's over there,\n{shift:20}{quick}past the fire!{/quick}"},
    "GANON_NOW": {"text": "{shift:20}{name}, now!\n{shift:20}He can't move! The last\n{shift:20}{quick}blow is yours!{/quick}"},
    "GANON_LIGHT": {"text": "{shift:20}Let the light take him,\n{shift:20}and never let him go."},
    "GANON_END": {"text": "{shift:20}This light... won't hold me\n{shift:20}{quick}forever!{/quick}{fade:30}"},
}


def catalog():
    if not _LIST:
        _LIST.update(json.loads(Path(__file__).with_name("oot_actors.json").read_text()))
    return _LIST


def _named(actor, what):
    """The actors', the objects' or the messages' names ("actor", "object", "ocarina_text") an actor's code has for
    numbers only a project knows"""
    return [key[1:].split(":")[1] for key in catalog()["actors"][actor]["edits"] if key[1:].startswith(what + ":")]


def _calls(actor, names):
    """Whether an actor's code calls one of these"""
    said = catalog()["names"]
    return any(key[0] == "c" and said[int(key[1:].partition("+")[0])] in names
               for key in catalog()["actors"][actor]["edits"])


def by_number():
    """{an actor's name as its number has it (ACTOR_EN_DODOJR): as its code has it (En_Dodojr)}"""
    return {f"ACTOR_{actor.upper()}": actor for actor in catalog()["actors"]}


def needed(actor):
    """([the actor and every one its code can bring in], [their objects of Ocarina's, its own first])"""
    actors, objects, names = [actor], [], by_number()
    for a in actors:
        for name in _named(a, "actor"):  # (one the list hasn't is Majora's Mask's own)
            if name in names and names[name] not in actors:
                actors.append(names[name])
        if PART not in actors and _calls(a, PARTED):
            actors.append(PART)
        objects += [o for o in _named(a, "object") if o not in objects]
    return actors, objects


def texts(actor):
    """{a message its code says: the maker's words for it} (TEXTS), by the name the project's texts have it by"""
    return {said_as(name): TEXTS[name.removeprefix(SAYS)] for name in _named(actor, "ocarina_text")}


def said_as(name):
    """The name a project's texts have one of TEXTS by, from its name in the list (OCARINA_TEXT_...)"""
    return "ocarina." + name.removeprefix(SAYS).lower()


def numbers(rt, actors, objects, text):
    """{("actor", "object" or "ocarina_text", a name of Ocarina's): its number in a project}: `actors`, its creatures of
    Ocarina's in their slots' order; `objects`, {an object of Ocarina's: the project's object it is}; `text`, its
    messages' ids by their names (its text bank's `id`)"""
    slots = {f"ACTOR_{a.upper()}": f"ACTOR_MAKER_OCARINA_{k}" for k, a in enumerate(actors)}
    out = {("object", name): rt.object(obj) for name, obj in objects.items()}
    out.update((("actor", name), rt.actor(slots.get(name, name))) for a in actors for name in _named(a, "actor"))
    out.update((("ocarina_text", name), text(said_as(name))) for a in actors
               for name in _named(a, "ocarina_text"))
    return out


def numbers_checked(rt, where):
    """The runtime's own names for what they call, when it's one that can run them"""
    said = rt.m.get("ocarina")
    need(said is not None and rt.has("MOD_MAKER_TABLE_OCARINA") and
         all(name in said for name in catalog()["names"]) and
         all(rt.values.get(k) == v for k, v in catalog()["layout"].items()),
         f"{where}: this runtime can't run Ocarina of Time's creatures (build it again)", code="runtime-old")
    return said


def _edits(entry, addresses, numbers):
    """[(a word's place, its edit's kind, its value)] of an actor's code or of an object, in their order. `addresses`:
    each name's; `numbers`: {(what it is, its name): its number in this project (numbers)}"""
    names, out = catalog()["names"], []

    def number(said):
        what, _, name = said.partition(":")
        return numbers[what, name] if name else int(what)
    for key, places in entry["edits"].items():
        kind, said, where = key[0], key[1:], 0
        if kind in "nd":
            value = number(said)
        else:
            name, _, add = said.partition("+")
            value = addresses[names[int(name)]] + int(add or 0) & 0xFFFFFFFF
        for step in places:
            where += step
            if kind == "n":
                out.append((where, LOW, value & 0xFFFF))
            elif kind == "d":
                out.append((where // 2, LOW if where % 2 else HIGH, value & 0xFFFF))
            elif kind == "c":
                out.append((where, JUMP, value >> 2 & 0x03FFFFFF))
            elif kind == "h":  # (its low half is added as a signed number)
                out.append((where, LOW, value + 0x8000 >> 16 & 0xFFFF))
            elif kind == "l":
                out.append((where, LOW, value & 0xFFFF))
            else:
                out += [(where, HIGH, value >> 16), (where, LOW, value & 0xFFFF)]
    return sorted(out)


def _runs(edits, words):
    """The edits as edit_words takes them, MOST at most to a run: [(its first word, the word it ends at, [edits])], the
    runs one after another over all the words"""
    runs, start, at, params = [], 0, 0, []
    for where, kind, value in edits:
        if len(params) + 2 > MOST and where > at:
            runs.append((start, at + 1, params))
            start, at, params = at + 1, at + 1, []
        skip = where - at
        if skip > FAR[kind]:
            params.append(SKIP << 30 | skip)
            skip = 0
        params.append(kind << 30 | (skip << 26 if kind == JUMP else skip << 16) | value)
        at = where
    return runs + [(start, words, params)]


def _changed(source, size, edits, to):
    """The fill's ops for a whole file of Ocarina's put at `to` with its edits"""
    return [("xform", "edit_words", source, 4 * first, 4 * (end - first), to + 4 * first, 4 * (end - first), *params)
            if params else ("copy", source, 4 * first, to + 4 * first, 4 * (end - first))
            for first, end, params in _runs(edits, size // 4)]


class Made:
    """A project's creatures of Ocarina's in one file: Ocarina's tables their code asks for by number, the lights of the
    scenes its bosses are fought in (`lit`, ootroom.py's names), then each one's code. A hole's `size`, `ops`, `image` as
    the kit's fill makes it, and `rows`, the files it's from. `actors`: their names in the slots' order; `places`: {an
    actor: (where in the file it starts, where it ends)}"""

    def __init__(self, rom, rt, actors, numbers, lit, fillkit):
        read = oot.files({"oot": rom})
        said, addresses = catalog(), numbers_checked(rt, "a creature")
        self.rows, self.ops, self.places = {}, [], {}
        table, v = said["tables"], rt.value
        self._row(read, table["row"])
        at, code = v("sizeof(ModMakerOcarinaData)"), f"file_{table['row']}"
        tables = [(v(f"offsetof(ModMakerOcarinaData, {field})"), *table[name]) for field, name in (
            ("damage", "damage"), ("dropIds", "drop_ids"), ("dropCounts", "drop_counts"))]
        need(sum(size for _to, _at, size in tables) == at, "internal: Ocarina of Time's tables aren't the runtime's size")
        self.ops += [("copy", code, where, to, size) for to, where, size in tables]
        block, most = (v("sizeof(ModMakerOcarinaLights)"), v("MOD_MAKER_OCARINA_LIGHTS")) if lit else (0, 0)
        for scene in lit:
            row = ootroom.DUNGEONS[scene][0]
            where, count = lights_of(self._row(read, row), most)
            self.ops += [("put32", at, count), ("copy", f"file_{row}", where, at + 4, LIGHT * count),
                         ("zero", at + 4 + LIGHT * count, block - 4 - LIGHT * count)]
            at += block
        for actor in actors:
            entry = said["actors"][actor]
            size, row = entry["size"], entry["row"]
            need(len(self._row(read, row)) == size, f"internal: {actor}'s file of Ocarina of Time isn't its size")
            self.places[actor] = (at, at + size)
            self.ops += _changed(f"file_{row}", size, _edits(entry, addresses, numbers), at)
            at += size
            if at % ALIGN:
                self.ops.append(("zero", at, -at % ALIGN))
                at += -at % ALIGN
        self.size = at
        self.image = _filled(self, fillkit)

    def _row(self, read, row):
        return self.rows.setdefault(row, read(row))

    def record(self, actor, start, mark_at, mark):
        """An actor's record (ModMakerOcarinaRec), the file at vromStart `start`, its mark in the pool"""
        entry, (first, end) = catalog()["actors"][actor], self.places[actor]
        vram = entry["vram"]
        return struct.pack(">8I", start + first, start + end, mark_at, mark, vram,
                           vram + entry["size"] + entry["bss"], vram + entry["profile"], actor == PART)


def lights_of(scene, most):
    """(where in one of Ocarina's scene files its lights are, how many: `most` at most)"""
    count, at = gameroom._header(scene, gameroom.SCENE_SEGMENT)[gameroom.CMD_LIGHTS]
    return at, min(count, most)


def made(rom, rt, actors, numbers, lit, fillkit):
    """The project's creatures' file (Made), kept while they're the same"""
    if _MADE["rom"] is not rom:
        _MADE.update(rom=rom, kept={})
    kept, key = _MADE["kept"], (rt.id, tuple(actors), tuple(sorted(numbers.items())), tuple(lit))
    if key not in kept:
        while len(kept) >= KEPT:
            del kept[next(iter(kept))]
        kept[key] = Made(rom, rt, actors, numbers, lit, fillkit)
    kept[key] = kept.pop(key)
    return kept[key]


class Whole:
    """An object file of Ocarina's as it is, for the creatures whose code has places of it: an object of the project's
    (as ootpack.Piece is one, a model's). Its addresses are its own segment's, the same in either game; the few of what it
    borrows from the files every scene has are changed"""

    def __init__(self, rom, rt, name, fillkit):
        entry = catalog()["objects"][name]
        row = entry["row"]
        self.name, data = f"object_{row}", oot.files({"oot": rom})(row)
        self.size, self.rows = len(data), {row: data}
        self.ops = _changed(f"file_{row}", self.size, _edits(entry, numbers_checked(rt, "a creature"), {}), 0)
        self.image = _filled(self, fillkit)


def _filled(made, fillkit):
    """What the kit's fill makes of a program (a Made's, a Whole's)"""
    sources = {f"file_{row}": fillkit.Source(f"file_{row}", "oot", "file", 0, size=len(data), sha1="")
               for row, data in made.rows.items()}
    return fillkit.build_piece(fillkit.Piece("creatures", made.size, "", made.ops), sources,
                               {f"file_{row}": data for row, data in made.rows.items()})
