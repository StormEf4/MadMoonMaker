"""
Every model of the game's a maker can place (maker/README.md, "The game's models"): no code of the runtime's own (a
model is a thing, parts/things.py), only the manifest's "models" (section(), below), read from the decomp as the
runtime is built: each object's skeletons and display lists (its assets' XML), each walked by makerkit/gfxread.py for
what it needs to be drawn, and its names, model_names.txt's beside the parts. The one home of the models' names, groups
and ids: makerkit and the editor read them there. Names, addresses, counts and sizes only: nothing of the ROM's.

"models": {"groups": [[key, words], ...], "files": {object: its file's row in the plain ROM's file table}, "keep": the
row of gameplay_keep's, "link": the row of Link's animations', "list": [model, ...]}. A model (the keys it doesn't need
left out):
  id       a project's word for it: object/symbol, or object/@offset, never changed once it's been in a runtime
  name, group, piece     what the picker shows, and whether it's a loose piece of something (shown when asked for)
  object   the object it's in (its OBJECT_ name, or a keep's)
  kind     "list" (display lists drawn together), "skel", "flex", "lod" (the arrow's), "player" (Link's), "skin"
           (Epona's)
  at       its lists' or its skeleton's segmented addresses
  see      which of its lists are drawn see-through (bits)
  setup    the game's drawing setup its lists begin from (gfxread.SETUPS), where it isn't the usual one
  limbs    how many limbs its skeleton has
  anims    [[words, address, frames], ...], the first the one it plays unasked; from: the object they're in, if another
           (Ocarina of Time's have them of several files: each from another has its file as a fourth value)
  faces    [[segment, [[words, address], ...]], ...]: the eyes and mouths it can wear, each segment's first the usual
           (one of Ocarina of Time's in another file has its row as a third value)
  limb     the limb (1 the first) whose faces they are, where the others' lists take a colour from the same segments
  with     {segment: a file's row}: a file of Ocarina of Time's its lists read pictures of, at that segment
  empty, still     segments that must hold an empty list, or a matrix that moves nothing (bits)
  paints   [[segment, bits, [red, green, blue]], ...]: its colours to choose, each with the game's own first: a list
           at the segment sets the primitive's (bit 1) or the environment's (bit 2), or (segment 0) they're set before.
           One of both that the game gives two colours has the second, its shade, as a fourth value (one for a model)
  alpha    how solid it is at first (0 to 255), one that the game draws a little see-through: left out, all solid
  tilt     [x, y, z], degrees: how it's turned to stand as it should (a mask kept as a head wears it)
  scale    the size the game draws it at
  box      its size at that size: [x0, y0, z0, x1, y1, z1]
  tris     its triangles
"""

import importlib.util
import math
import re
import struct
import sys
import xml.etree.ElementTree as ElementTree
from collections import Counter
from pathlib import Path

GROUPS = [("people", "People"), ("link", "Link and his forms"), ("enemies", "Enemies"), ("bosses", "Bosses"),
          ("animals", "Animals"), ("items", "Items"), ("masks", "Masks"), ("props", "Furniture and props"),
          ("plants", "Trees, rocks and ice"), ("doors", "Doors"), ("machines", "Switches and platforms"),
          ("buildings", "Buildings and landmarks"), ("effects", "Lights and effects")]

# A list that's a bit of something: what its symbol says
PIECE = re.compile(r"Fragment|Debris|Shard|Particle|Shadow|Dust|Splash|Ripple|Spark|Explosion|Effect|Feather|Bubble"
                   r"Model|Steam|Smoke|Droplet|RainDrop|Empty|Blure|Reticle|Hitmark|Texturel|Chunk|Limb|Pattern|Eyes?DL"
                   r"|Color|KanbanTop|KanbanBottom|WingsFrame")
# What a symbol says that a person wouldn't
SILENT = {"unused", "object", "scenery"}

# The things of the "you got" screen, each of several lists drawn together: GID_X -> words, from the game's own table
# (z_draw.c's sDrawItemTable). None: one that's another's twin, or nothing
ITEMS = {
    "04": "Blue song note", "05": "Purple song note", "06": "Violet song note", "07": "Yellow song note",
    "BOTTLE": "Empty bottle", "KEY_SMALL": "Small key", "KEY_BOSS": "Boss key", "DEKU_NUTS": "Deku nut",
    "QUIVER_30": "Quiver", "QUIVER_40": "Big quiver", "QUIVER_50": "Biggest quiver", "BOMB_BAG_20": "Bomb bag",
    "BOMB_BAG_30": "Big bomb bag", "BOMB_BAG_40": "Biggest bomb bag", "MAGIC_JAR_SMALL": "Small magic jar",
    "MAGIC_JAR_BIG": "Large magic jar", "WALLET_ADULT": "Adult's wallet", "WALLET_GIANT": "Giant's wallet",
    "ARROWS_SMALL": "Arrow", "ARROWS_MEDIUM": "Two arrows", "ARROWS_LARGE": "Three arrows",
    "SHIELD_HERO": "Hero's Shield", "SHIELD_MIRROR": "Mirror Shield", "29": None, "OCARINA": "Ocarina of Time",
    "MILK": "Bottle of milk", "TINGLE_MAP": "Tingle's map", "LENS": "Lens of Truth", "POTION_GREEN": "Green potion",
    "POTION_RED": "Red potion", "POTION_BLUE": "Blue potion", "MAGIC_BEANS": "Magic bean", "FISH": "Bottled water",
    "LETTER_MAMA": "Letter to Mama", "SWORD_BGS": "Great sword of the Gorons", "FAIRY": "Fairy in a bottle",
    "DEED_LAND": "Land title deed", "DEED_SWAMP": "Swamp title deed", "DEED_MOUNTAIN": "Mountain title deed",
    "DEED_OCEAN": "Ocean title deed", "ARROW_FIRE": "Fire Arrow", "ARROW_ICE": "Ice Arrow",
    "ARROW_LIGHT": "Light Arrow", "SKULL_TOKEN": "Skulltula token, shown", "SKULL_TOKEN_2": None,
    "BUG": "Bottled bugs", "POE": "Bottled Poe", "BIG_POE": "Bottled Big Poe", "FAIRY_2": "Fairy lantern",
    "RUPEE_GREEN": "Green Rupee", "RUPEE_BLUE": "Blue Rupee", "RUPEE_RED": "Red Rupee",
    "RUPEE_PURPLE": "Purple Rupee", "RUPEE_SILVER": "Silver Rupee", "RUPEE_HUGE": "Gold Rupee",
    "SWORD_KOKIRI": "Kokiri Sword, shown", "SWORD_RAZOR": "Razor Sword, shown", "SWORD_GILDED": "Gilded Sword",
    "SWORD_GREAT_FAIRY": "Great Fairy's Sword", "57": "Red potion in a bottle", "ZORA_EGG": "Bottled Zora egg",
    "MOONS_TEAR": "Moon's Tear", "POWDER_KEG": "Powder keg", "GOLD_DUST": "Gold dust",
    "SEAHORSE": "Seahorse's bottle", "SEAHORSE_CAUGHT": "Glowing seahorse", "60": "Bottled Hylian loach",
    "HYLIAN_LOACH": "Hylian loach, shown", "REMAINS_ODOLWA": None, "REMAINS_GOHT": None, "REMAINS_GYORG": None,
    "REMAINS_TWINMOLD": None, "LETTER_TO_KAFEI": "Letter to Kafei", "PENDANT_OF_MEMORIES": "Pendant of Memories",
    "CHATEAU": "Chateau Romani", "PICTOGRAPH_BOX": "Pictograph Box", "MUSHROOM": "Magic Mushroom",
    "BOMBERS_NOTEBOOK": "Bombers' Notebook", "HEART_PIECE": "Piece of Heart", "BOW": "Hero's Bow",
    "MASK_KAMARO": "Kamaro's Mask", "MASK_COUPLE": "Couple's Mask", "MASK_KAFEIS_MASK": "Kafei's Mask",
    "MASK_CIRCUS_LEADER": "Circus Leader's Mask", "MASK_ALL_NIGHT": "All-Night Mask", "MASK_DON_GERO": "Don Gero's Mask",
    "MASK_SCENTS": "Mask of Scents", "MASK_CAPTAIN": "Captain's Hat", "MASK_BUNNY": "Bunny Hood",
    "MASK_TRUTH": "Mask of Truth", "MASK_SUN": "Sun's Mask", "MASK_GARO": "Garo's Mask",
    "MASK_GREAT_FAIRY": "Great Fairy's Mask", "MASK_ROMANI": "Romani's Mask", "MASK_POSTMAN": "Postman's Hat",
    "MASK_GIANT": "Giant's Mask", "MASK_FIERCE_DEITY": "Fierce Deity's Mask",
}

# The matrices an actor gives its model's lists as it draws it, where they aren't all the model's own: the object and
# the symbol (or @address) -> [their segment, the limb whose list reads them (0: the model's own list), whether each is
# laid over the last (1) or stands where the list began (0), [[x, y, z, and about x, y, z], ...]], as the actor makes
# them when nothing moves
BUNNY_EARS = [11, 0, 1, [[97, -1203, -240, 0x3E2, 0xDBE, -0x348A], [97, -1203, 240, -0x3E2, -0xDBE, -0x348A]]]
MOVES = {
    ("zl2", "gZelda2Skel"): [12, 14, 0, [[174, -317, 0], [-236, -501, 0], [-1255, -527, 0], [40, 264, 386],
                                         [-406, 212, 470], [40, 264, -386], [-406, 212, -470]]],  # Her hair's
    ("rr", "gLikeLikeDL"): [12, 0, 0, [[0, 1000 * n, 0] for n in (1, 2, 3, 4)]],
    ("bxa", "@890"): [12, 0, 0, [[0, 0, -2300 * n] for n in range(1, 15)]],  # A tentacle hanging (its lengths all fit),
    ("bxa", "@22F0"): [12, 0, 0, [[0, 7000 * n, 0] for n in (1, 2, 3, 4)]],  # and one standing
    ("link_child", "gLinkChildBunnyHoodDL"): BUNNY_EARS,
    ("mask_rabit", "@610"): BUNNY_EARS,
    ("mask_bigelf", "@16F0"): [11, 0, 0, [[x - down, y, z, 0, 0, -0x8000] for x, y, z in (
        (174, -1269, -1), (401, -729, -701), (401, -729, 699)) for down in (0, 1680)]],  # Its three strands'
}

KINDS = {("Normal", "Standard"): "skel", ("Flex", "Standard"): "flex", ("Normal", "LOD"): "lod",
         ("Flex", "LOD"): "player", ("Normal", "Skin"): "skin"}
FORMATS = {"rgba16": (0, 2), "rgba32": (0, 3), "ci4": (2, 0), "ci8": (2, 1), "ia4": (3, 0), "ia8": (3, 1),
           "ia16": (3, 2), "i4": (4, 0), "i8": (4, 1)}
# The most a model of a group is likely to be across, in the world's units, where nothing says its size (Link is 44)
LIKELY = {"people": 130, "link": 90, "enemies": 200, "bosses": 400, "animals": 200, "items": 60, "masks": 40,
          "props": 300, "plants": 500, "doors": 220, "machines": 700, "buildings": 3000, "effects": 400}
# How high each of Link's bodies stands of the grown one his animations are made for (z_player.c's sPlayerAgeProperties:
# each form's unk_08)
ROOTS = {"link_boy": 1.5, "link_goron": 0.74, "link_zora": 1.0, "link_nuts": 0.3, "link_child": 11 / 17}
# The lists an actor chooses among for a segment, each a material of its own (En_Ik's armours: its plates, their trim, its axe)
ARMOURS = {("ik", 8 + k): [[said, f"gIronKnuckle{said}ArmorMaterialDL"] for said in choices] for k, choices in enumerate([
    ("Tan", "Black", "White"), ("Bronze", "Brown", "Gold"), ("Silver", "Brown", "Gold")])}
# A body whose actor gives one limb its pictures at segments the others' lists take a colour from (a Gorman brother's
# eyes; his clothes' colours, the first of object_in_Matanimheader_001C30's): the limb, and each segment's colour (what
# of the drawing's it sets, and the colour). What it's given is its names' lines' alone
LIMBS = {("in", "object_in_Skel_014EA8"): (16, [[8, 3, [250, 190, 50]], [9, 1, [150, 120, 185]]])}
# The ones whose actor sets how they're mixed by itself, after the usual setup: their number in gfxread.SETUPS
MIXED = {"gFreezardBodyIntactDL": 128, "gFreezardBodyHornBrokenDL": 128, "gFreezardBodyHeadBrokenDL": 128,
         "gFreezardIntactDL": 128, "gFreezardTopRightHornChippedDL": 128, "gFreezardHeadChippedDL": 128,  # (Ocarina's)
         "gBiriSkel": 129}
LISTS_MAX = 12  # EN_MAKER_THING_LISTS
NOTHING = re.compile(r"^(object|gameplay)_\w*?_?(Skel|DL|Anim|Tex|KFSkel)_([0-9A-F]{6})$")
# What the game's sources say of drawing: a setup put on a buffer (by the function's name, by its row, or as a list), the
# colour set there, a list drawn into one, and a function's end
DRAWS = re.compile(r"(?:\b(?P<to>\w+) = )?Gfx_SetupDL_?(?P<n>\d*)(?P<said>\w*)\((?:[^;]*?SETUPDL_(?P<row>\d+))?[^;]*;|"
                   r"gDPSetPrimColor\((?P<on>\w+)\+\+,[^,]*,[^,]*,\s*(?:(?P<r>\d+),\s*(?P<g>\d+),\s*(?P<b>\d+),)?|"
                   r"gDPSetEnvColor\((?P<under>\w+)\+\+,(?P<shade>[^;]*)\);|"
                   r"gSPDisplayList\((?P<into>\w+)\+\+,\s*(?:\w+\[SETUPDL_(?P<own>\d+)\]|(?P<list>\w+))\)|^(?P<end>\})",
                   re.M)
# ... and one drawn out of a table of them, its place worked out there, and what the game reads a list's address through
TABLED = re.compile(r"gSPDisplayList\((\w+)\+\+,\s*(\w+)(?:\[[^][;]*(?:\[[^][;]*\][^][;]*)*\])+\)")
THROUGH = re.compile(r"\b(?:SEGMENTED_TO_\w+|Lib_SegmentedToVirtual)\(([\w\[\]>.+\- ]+)\)")
IDLE = ("idle", "wait", "stand", "rest", "float", "hover", "fly", "sleep", "sit")


def words(symbol, drop=()):
    """A symbol of the decomp's in words: gGoronElderDrumDL -> "Goron elder drum" """
    s = re.sub(r"^g(?=[A-Z0-9])", "", symbol)
    s = re.sub(r"(Anim|DL|Skel|Tex|Model)+\d*$", "", s)
    for d in drop:
        if d and s.startswith(d) and len(s) > len(d):
            s = s[len(d):]
            break
    parts = [p for p in re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+", s) if p.lower() not in SILENT]
    out = " ".join(p.lower() if len(p) == 1 or not p.isupper() else p for p in parts)
    return (out[:1].upper() + out[1:]) if out else symbol


def tilted(box, tilt):
    """A box turned (degrees about y, x, then z, as the game turns an actor): the box round it"""
    corners = []
    for n in range(8):
        x, y, z = (box[k + 3 * ((n >> k) & 1)] for k in range(3))
        for axis in (2, 0, 1):
            s, c = math.sin(math.radians(tilt[axis])), math.cos(math.radians(tilt[axis]))
            if axis == 2:
                x, y = x * c - y * s, x * s + y * c
            elif axis == 0:
                y, z = y * c - z * s, y * s + z * c
            else:
                x, z = x * c + z * s, z * c - x * s
        corners.append((x, y, z))
    return [f(p[k] for p in corners) for f in (min, max) for k in range(3)]


class Names:
    """model_names.txt: .objects {object: (group, words)}, .named {(object, symbol): (words, group)}, .sets [(object,
    words, [symbols], group, id)], .scales, .tilts {(object, symbol or None): n or [three]}, .tones {(object, symbol or
    None): {a segment, or None for the first of its: [a colour, a shade if it's said]}}, .anims {object: [(an object, its
    symbols or none for all)]}, .idles {(object, symbol)}, .moves {(object, an animation's symbol): words}, .rests
    {objects}, .faces {(object, symbol or None): {segment: [(a texture, words or None)]}}, .withs {object: {segment: an
    object}}"""

    def __init__(self, path):
        self.objects, self.named, self.sets, self.scales, self.anims, self.idles = {}, {}, [], {}, {}, set()
        self.tilts, self.tones, self.moves, self.rests = {}, {}, {}, set()
        self.faces, self.withs = {}, {}
        obj = None
        for n, line in enumerate(path.read_text().splitlines(), 1):
            text = line.strip()
            if not text or text.startswith("#"):
                continue
            if not line.startswith(" "):
                obj, group, said = (p.strip() for p in text.split("|"))
                assert group in dict(GROUPS), f"{path.name}:{n}: no group {group}"
                assert obj not in self.objects, f"{path.name}:{n}: {obj} twice"
                self.objects[obj] = (group, said)
                continue
            text, _, group = (p.strip() for p in text.partition("|"))
            group = group or self.objects[obj][0]
            assert group in dict(GROUPS), f"{path.name}:{n}: no group {group}"
            if text.startswith("scale "):
                bits = text.split()
                self.scales[obj, bits[3] if len(bits) > 3 else None] = float(bits[1])
            elif text.startswith("tilt "):
                bits = text.split()
                self.tilts[obj, bits[5] if len(bits) > 5 else None] = [int(n) for n in bits[1:4]]
            elif text.startswith("tone "):
                said, _, symbol = text[5:].partition(" of ")
                said, _, places = said.partition(" at ")
                its = [[int(n) for n in c.split()] for c in said.split(" / ")]
                assert len(its) < 3 and [len(c) for c in its] in ([3], [4], [3, 3], [3, 4]), \
                    f"{path.name}:{n}: a colour is three numbers, and the shade's fourth its alpha"
                self.tones.setdefault((obj, symbol.strip() or None), {}).update(
                    (int(p) if p else None, its) for p in places.split() or [None])
            elif text.startswith("anims "):
                other, *symbols = text.split()[1:]
                self.anims.setdefault(obj, []).append((other, symbols))
            elif text == "rest":
                self.rests.add(obj)
            elif text.startswith("move "):
                symbol, _, said = text[5:].partition(" = ")
                self.moves[obj, symbol.strip()] = said.strip()
            elif text.startswith("face "):
                where, _, given = text[5:].partition(" : ")
                segment, _, symbol = where.partition(" of ")
                self.faces.setdefault((obj, symbol.strip() or None), {})[int(segment)] = [
                    (name.strip(), said.strip() or None) for name, _, said in (g.partition(" = ") for g in given.split(" + "))]
            elif text.startswith("with "):
                self.withs.setdefault(obj, {})[int(text.split()[1])] = text.split()[2]
            elif text.startswith("idle "):
                self.idles.add((obj, text.split()[1]))
            elif " : " in text:
                said, _, lists = text.partition(" : ")
                said, _, id = (p.strip() for p in said.partition(" as "))
                self.sets.append((obj, said, [s.strip() for s in lists.split("+")], group,
                                  id or re.sub(r"[^a-z0-9]+", "_", said.lower()).strip("_")))
            else:
                symbol, _, said = text.partition(" = ")
                self.named[obj, symbol.strip()] = (said.strip(), group)


class Object:
    """An object's file: its bytes, its skeletons, lists, animations and textures by the decomp's names"""

    def __init__(self, data, element):
        self.name = element.get("Name")
        self.short = self.name.replace("object_", "", 1)
        self.data = data
        self.segment = int(element.get("Segment", "6"))
        base = self.segment << 24

        def each(tag):
            return [(e.get("Name"), base | int(e.get("Offset"), 16), e) for e in element.findall(tag)]
        self.lists = [(n, a) for n, a, _ in each("DList")]
        self.skeletons = [(n, KINDS[e.get("Type"), e.get("LimbType")], a) for n, a, e in each("Skeleton")
                          if (e.get("Type"), e.get("LimbType")) in KINDS]
        self.textures = [(n, a, FORMATS.get(e.get("Format")), int(e.get("Width")), int(e.get("Height")))
                         for n, a, e in each("Texture")]
        self.animations = []
        for n, a, _ in each("Animation"):
            o = a & 0xFFFFFF
            frames, _, index = struct.unpack_from(">hxxII", self.data, o)
            # (its limbs: as many as the index list just before its header holds)
            self.animations.append((n, a, frames, round((o - (index & 0xFFFFFF)) / 6) - 1))


class Actors:
    """What the game's actors say of the models they draw: the size, the animation each skeleton starts with, and the
    textures each segment is given"""

    def __init__(self, decomp):
        self.of = {}
        self.gives = {}  # (whoever draws an object, for its faces: its header may be what names it)
        self.first = {}
        self.arrays = {}
        for f in sorted((decomp / "src/overlays/actors").glob("*/z_*.c")):
            text = f.read_text(errors="replace")
            for obj in set(re.findall(r"assets/objects/(\w+)/", text)):
                self.of.setdefault(obj, []).append(text)
                self.gives.setdefault(obj, []).append(text)
            header = f.with_suffix(".h")
            for obj in set(re.findall(r"assets/objects/(\w+)/", header.read_text(errors="replace")
                                      if header.is_file() else "")):
                self.gives.setdefault(obj, []).append(text)
            for skel, anim in re.findall(r"SkelAnime_Init\w*\([^;]*?&(\w*Skel\w*),\s*\(?[^;]*?&(\w*Anim\w*)", text):
                self.first.setdefault(skel, anim)
        self.setups, self.colours, self.before = self.drawn(decomp)

    @staticmethod
    def drawn(decomp):
        """{a list's symbol: the number of the setup the game draws it after, most often}, {its symbol: [its colour, its
        shade, that one's alpha] as they're said in numbers just before the first time it is, None where they aren't},
        and {its symbol: the lists drawn before it there, the last first}"""
        setups, colours, before = {}, {}, {}
        shared = (decomp / "src/code/z_effect_soft_sprite_old_init.c").read_text(errors="replace")
        shared = re.search(r"\nvoid EffectSs_DrawGEffect\(.*?\n\}\n", shared, re.S)[0]
        for f in sorted((decomp / "src").glob("**/*.c")):
            text = f.read_text(errors="replace")
            # (a spark, a splash, a flash: what an effect's own file has as its list, drawn there or by what they share)
            own = re.findall(r"\bthis->gfx = (?:SEGMENTED_TO_\w+\()?(\w+DL\w*)\)?;", text)
            if own and "EffectSs_DrawGEffect(" in text:
                text += shared
            text = re.sub(r"gSPDisplayList\((\w+)\+\+, this->gfx\)",
                          lambda m: "; ".join(f"gSPDisplayList({m[1]}++, {o})" for o in own) or m[0], text)
            tables = {t[1]: re.findall(r"\b\w*DL\w*\b", t[2]) for t in re.finditer(
                r"\b(?:Gfx|void)\* (\w+)(?:\[\w*\])+ = \{([^;]*)\};", text)}
            text = TABLED.sub(lambda m: "; ".join(f"gSPDisplayList({m[1]}++, {o})" for o in tables.get(m[2], [])) or m[0],
                              THROUGH.sub(r"\1", text))
            now, colour, lists = {}, {}, {}  # (by the buffer, or the variable that's in one)
            for m in DRAWS.finditer(text):
                if m["end"]:
                    now, colour, lists = {}, {}, {}
                elif m["on"]:
                    colour[m["on"], 0] = [int(m[k]) for k in "rgb"] if m["r"] else None
                elif m["under"]:
                    its = [int(n) if n.strip().isdigit() else None for n in m["shade"].split(",")]
                    colour[m["under"], 1] = its[:3] if None not in its[:3] else None
                    colour[m["under"], 2] = its[-1]
                elif m["list"]:
                    if m["into"] in now:
                        setups.setdefault(m["list"], Counter())[now[m["into"]]] += 1
                    its = colours.setdefault(m["list"], [None, None, None])
                    for k in (0, 1, 2):
                        its[k] = colour.get((m["into"], k)) if its[k] is None else its[k]
                    there, seen = lists.setdefault(m["into"], []), before.setdefault(m["list"], [])
                    seen += [o for o in reversed(there) if o not in seen]
                    there.append(m["list"])
                elif m["own"] or m["n"] or m["row"]:
                    to = m["into"] or m["to"] or ("POLY_XLU_DISP" if "Xlu" in m["said"] else
                                                  "POLY_OPA_DISP" if "Opa" in m["said"] else "")
                    now[to] = int(m["own"] or m["n"] or m["row"])
                    lists[to] = []  # (it sets all of it again)
        return {**{symbol: n.most_common(1)[0][0] for symbol, n in setups.items()}, **MIXED}, colours, before

    def sizes(self, obj):
        out = []
        for text in self.of.get(obj, []):
            out += [float(n) for n in re.findall(r"Actor_SetScale\([^,]+,\s*(\d*\.\d+|\d+)f?\)", text)]
            out += [float(n) for n in re.findall(r"ICHAIN_VEC3F\(scale,\s*(\d+),", text)]
            out += [float(n) / 1000 for n in re.findall(r"ICHAIN_VEC3F_DIV1000\(scale,\s*(\d+),", text)]
        return [n for n in out if n > 0]

    def paint(self, obj, segment):
        """The colour an actor of the object's gives a segment, or (0) all of it: the first said in numbers, or None"""
        call = rf"0x0?{segment:X},\s*\w*Color\w*\([^,]+,(?:\s*(?:0x)?\w+,(?=(?:\s*\d+,){{3}}\s*\d+\)))?" if segment \
            else r"gDPSetEnvColor\([^,]+,"
        for text in (self.gives if segment else self.of).get(obj, []):
            for m in re.finditer(call + r"\s*(\d+),\s*(\d+),\s*(\d+),", text):
                if any(int(m[k]) for k in (1, 2, 3)):
                    return [int(m[k]) for k in (1, 2, 3)]
        return None

    def faces(self, obj, segment):
        """The textures an actor of the object's gives a segment, in the order of its own table"""
        for text in self.gives.get(obj, []):
            tables = re.findall(rf"gSPSegment\([^,]+,\s*0x0?{segment:X},[^;]*?\b(s\w+)\[", text)
            held = re.findall(rf"gSPSegment\([^,]+,\s*0x0?{segment:X},[^;]*?\((\w+)\)\);", text)
            for name in reversed(held):  # (kept in a variable first; what's given last is what's drawn)
                tables += re.findall(rf"\b{name}\s*=\s*(s\w+)\[", text)
            for table in tables:
                m = re.search(rf"\b{table}(?:\[\w*\])+\s*=\s*\{{(.*?)\}};", text, re.S)
                if m:
                    names = re.findall(r"\b\w*Tex\w*\b", m[1])
                    if names:
                        return list(dict.fromkeys(names))
        return []

    def given(self, obj, segment):
        """Every texture there's a word of in what an actor of the object's gives a segment: said there, or in whatever
        it's read from there"""
        out = []
        for text in self.gives.get(obj, []):
            todo, seen = re.findall(rf"gSPSegment\([^,]+,\s*0x0?{segment:X},([^;]*);", text), set()
            while todo:
                for name in re.findall(r"\b[A-Za-z_]\w*", todo.pop(0)):
                    if name not in seen:
                        seen.add(name)
                        todo += re.findall(rf"\b{name}(?:\[\w*\])*\s*=\s*([^;=][^;]*);", text)
                        if "Tex" in name:
                            out.append(name)
        return out

    def part(self, obj, segment, last):
        """What a segment's texture is of, by what the object's actor calls it as it gives it: a word of the textures'
        symbols, or None. Where the actor doesn't say, the last of several is the mouth, the others the eyes"""
        said = None
        for text in self.gives.get(obj, []):
            for given in re.findall(rf"gSPSegment\([^,]+,\s*0x0?{segment:X},([^;]*);", text):
                for word in ("Eye", "Mouth", "Belt"):
                    if word in given or word.lower() in given:
                        said = word
        return said or ("Mouth" if last else "Eye")


def draw_orders(text):
    """{X: [which of its row's lists, in the order they're drawn]} of z_draw.c's GetItem_DrawX functions: a list a part
    out of its place takes the colours of the one before it"""
    return {m[1]: [int(k) for k in re.findall(r"gSPDisplayList\([^;]*?(?:\.|->)\w+\[(\d+)\]\)", m[2])]
            for m in re.finditer(r"^void GetItem_Draw(\w+)\([^)]*\) \{(.*?)^\}", text, re.S | re.M)}


def item_sets(decomp):
    """[(GID, object, [symbols])] of the "you got" screen's things (z_draw.c)"""
    text = (decomp / "src/code/z_draw.c").read_text()
    orders = draw_orders(text)
    text = text[text.index("sDrawItemTable[] = {"):]
    text = text[:text.index("\n};")]
    out = []
    for m in re.finditer(r"// GID_(\w+), OBJECT_(\w+)[^\n]*\n\s*\{ GetItem_Draw(\w+),\s*\{([^}]*)\}", text):
        lists = [s.strip() for s in m[4].split(",") if not s.strip().startswith("&")]
        out.append((m[1], "object_" + m[2].lower(), [lists[k] for k in orders[m[3]]]))
    return out


class Writer:
    """The list of a game's models. Ocarina of Time's (maker/oot/make_models.py) is one of these too, its files and
    its tables read its own way (load, said_item)"""

    def __init__(self, decomp):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
        from makerkit import gfxread
        self.gfxread = gfxread
        self.actors = Actors(decomp)
        self.used, self.toned = set(), set()  # The models that names' lines have been asked of, and their colours
        self.out = []
        self.load(decomp)

    def load(self, decomp):
        self.names = Names(Path(__file__).resolve().parent.parent / "model_names.txt")
        self.items = item_sets(decomp)
        folder = decomp / "extracted/n64-us/baserom"
        self.objects = {}
        for x in sorted((decomp / "assets/xml/objects").glob("*.xml")):
            for element in ElementTree.parse(x).getroot().findall("File"):
                if element.get("Name") == x.stem:
                    self.objects[x.stem] = Object((folder / x.stem).read_bytes(), element)
        self.link_moves = (folder / "link_animetion").read_bytes()
        rows = [line.split(",")[0].strip() for line in
                (decomp / "baseroms/n64-us/segments.csv").read_text().splitlines()[1:] if line.strip()]
        self.rows = {name: i for i, name in enumerate(rows)}
        self.enum = {name.lower(): name for name in re.findall(
            r"DEFINE_OBJECT\w*\(\w+,\s*(\w+)\)", (decomp / "include/tables/object_table.h").read_text())}

    def said_item(self, gid):
        """What a thing of the "you got" screen's is called, or None: another's twin, or nothing"""
        return ITEMS.get(gid, gid.replace("MASK_", "").replace("_", " ").capitalize() +
                         (" Mask" if gid.startswith("MASK_") else ""))

    def reader(self, obj, bind=None, moves=None):
        keep = self.objects
        segments = {4: keep["gameplay_keep"].data, 5: keep["gameplay_dangeon_keep"].data, obj.segment: obj.data}
        segments.update((n, keep["object_" + other].data) for n, other in self.names.withs.get(obj.short, {}).items())
        reader = self.gfxread.Reader(segments, bind=bind, pictures=False)
        if moves:
            reader.moves[moves[0]] = [self.gfxread.moved(*v) for v in moves[3]]
        return reader

    def moves(self, obj, symbol, address):
        """What's in MOVES for a list or a skeleton, or None"""
        return MOVES.get((obj.short, symbol)) or MOVES.get((obj.short, self.at(address)))

    def object_name(self, obj):
        name = self.enum.get(obj.name.lower()) or self.enum.get(obj.name.replace("object_", "").lower())
        if name is None:
            sys.exit(f"manifest: the game's object table has no {obj.name} (parts/models.py)")
        return name

    # ------------------------------------------------------------------------------------------------- one model

    def needs(self, obj, symbol, model, reader):
        """What its segments need: faces, empty lists and still matrices"""
        asks, paints = reader.asks, reader.paints
        for segment, other in self.names.withs.get(obj.short, {}).items():
            if any(a >> 24 == segment for a in reader.loaded):
                model.setdefault("with", {})[str(segment)] = self.move_file(self.objects["object_" + other])
        own = self.names.faces.get((obj.short, symbol), {})
        given = {**self.names.faces.get((obj.short, None), {}), **own}
        for segment, what in sorted({**{s: set() for s in own}, **asks}.items()):
            if not 7 < segment < 14:
                continue
            table = dict(obj.lists)
            if all(n in table for _, n in ARMOURS.get((obj.short, segment), [("", None)])):
                # (a list that colours it, one of several, as a face is chosen)
                model.setdefault("faces", []).append([segment, [[said, table[n]] for said, n in
                                                                ARMOURS[obj.short, segment]]])
                paints.pop(segment, None)
                continue
            kinds = {w[0] for w in what}
            if "mtx" in kinds or "vtx" in kinds:
                model["still"] = model.get("still", 0) | 1 << segment
                last = max((w[1] if len(w) > 1 else 0) for w in what if w[0] in ("mtx", "vtx"))
                model["matrices"] = max(model.get("matrices", 1), last // 0x40 + 1)
            elif "tex" in kinds or segment in own:
                faces = []
                if "tex" in kinds and (obj.short, symbol) not in LIMBS:
                    want = sorted(w[1:5] for w in what if w[0] == "tex")[0]
                    asked = [s for s, other in asks.items() if 7 < s < 14 and any(w[1:5] == want for w in other)]
                    faces = self.faces(obj, segment, want, asked)
                faces = self.usual(obj, given.get(segment, []), faces)
                if faces:
                    model.setdefault("faces", []).append([segment, faces])
                else:
                    model["empty"] = model.get("empty", 0) | 1 << segment
            elif segment not in paints:
                model["empty"] = model.get("empty", 0) | 1 << segment
        if (obj.short, symbol) in LIMBS:
            model["limb"], model["paints"] = LIMBS[obj.short, symbol]

    def usual(self, obj, given, found):
        """A place's faces: the ones its names' line gives, the usual first, then the rest found for it (one found keeps
        its words, which projects have)"""
        said = {tuple(at): words for words, *at in found}
        out = []
        for name, its in given:
            other, _, symbol = name.rpartition("/")
            home = self.objects["object_" + other] if other else obj
            at = {n: a for o in (self.objects["gameplay_keep"], home) for n, a, *_ in o.textures}.get(symbol)
            if at is None:
                sys.exit(f"manifest: model_names.txt: {home.name} has no picture {symbol}")
            at = (at, self.move_file(home)) if other else (at,)
            its = said.get(at) or its or words(symbol, self.stems(obj))
            while its in [w for w, *_ in out] or its in said.values() and at not in said:
                its += "'"
            out.append([its, *at])
        return out + [f for f in found if tuple(f[1:]) not in {tuple(o[1:]) for o in out}]

    def faces(self, obj, segment, want, asked):
        """[[words, address]] of the textures a segment can be given, the first the one it has unasked (`asked`: every
        segment the model reads one of this size from)"""
        fmt, siz, w, h = want
        table = {n: a for n, a, *_ in obj.textures}
        known = [n for n in self.actors.faces(obj.name, segment) if n in table]
        named = [n for n, a, f, tw, th in obj.textures if f == (fmt, siz) and (tw, th) == (w, h) and
                 a not in self.loaded]
        named = [n for n in named if re.search(r"Eye|Mouth|Face|Brow", n)] or named
        part = self.actors.part(obj.name, segment, segment == max(asked) and len(asked) > 1)
        parts = [n for n in named if re.search(part, n)]
        named = sorted(parts or named, key=lambda n: not re.search(r"Open", n))
        if known and not (parts and all(NOTHING.match(n) for n in known)):
            # (its actor's own first, then the others of the same part: another person's of the same object)
            named = known + [n for n in parts if n not in known and not NOTHING.match(n)]
        drop = self.stems(obj)
        if not named:  # (one by itself, or some of the game's own that every scene has)
            like = {n: a for o in (obj, self.objects["gameplay_keep"]) for n, a, f, tw, th in o.textures
                    if f[0] == fmt and tw * th << f[1] == w * h << siz}
            named = [n for n in dict.fromkeys(self.actors.given(obj.name, segment)) if n in like]
            table.update(like)
            drop = [*drop, "Eff", "Drop"]
        out, used = [], set()
        for k, n in enumerate(named, 1):
            said = f"Look {k}" if NOTHING.match(n) else words(n, drop)
            while said in used:
                said += "'"
            used.add(said)
            out.append([said, table[n]])
        return out

    def stems(self, obj):
        """What the object's symbols begin with, for leaving it out of an animation's or a face's words"""
        stems = {re.sub(r"(Skel|Flex)\w*$", "", n)[1:] for n, *_ in obj.skeletons if not NOTHING.match(n)}
        return sorted(stems, key=len, reverse=True)

    ALL_MOVES = False  # A body has the animations of every object that has some of its own, or the first's alone (what
    #                    the runtime's record of one of Majora's Mask's can say)

    def moves_of(self, source, limbs, symbols=()):
        """An object's animations that a body of so many limbs plays"""
        counts = {source.data[(a & 0xFFFFFF) + 4] for _n, _k, a in source.skeletons}
        # (one whose index list runs on past its limbs: of the object's one body, no other's)
        more = self.ALL_MOVES and counts == {limbs}
        return [a for a in source.animations if (a[3] == limbs or more and a[3] > limbs) and
                (not symbols or a[0] in symbols)]

    def animations(self, obj, skel, limbs):
        """[[words, address, frames]] it plays, the first the one it plays unasked, and the object they're in"""
        sources = [(obj, self.moves_of(obj, limbs))]
        for other, symbols in self.names.anims.get(obj.short, []):
            source = self.objects[f"object_{other}"]
            sources.append((source, self.moves_of(source, limbs, symbols)))
        sources = [(source, own) for source, own in sources if own]
        if not self.ALL_MOVES:
            sources = sources[:1]
        if not sources:
            return [], None
        every = [a for _source, own in sources for a in own]
        first = [a for a in every if (obj.short, a[0]) in self.names.idles] or \
            [a for a in every if re.search(r"Idle(Anim)?$", a[0])] or \
            [a for a in every if a[0] == self.actors.first.get(skel)] or \
            [a for k in IDLE for a in every if k in a[0].lower()] or every
        out, used, count = [], {}, 0
        for source, own in sources:
            own = [a for a in own if a is first[0]] + [a for a in own if a is not first[0]]
            count = self.said_moves(source, own, out, used, count, [self.move_file(source)] if source is not obj else [])
        out.sort(key=lambda a: a[1] != first[0][1] or a[2] != first[0][2])
        source = sources[0][0]
        return out, source if source is not obj and not self.ALL_MOVES else None

    def move_file(self, source):
        return self.object_name(source)

    def said_moves(self, source, own, out, used, count, where):
        """One object's animations put in `out` with their words (`where`: what's said of the object they're in)"""
        names = [None if NOTHING.match(n) else words(n, self.stems(source)) for n, *_ in own]
        names = [None if n is None or re.search(r"\bAnim [0-9]", n, re.I) else n for n in names]
        named = [n.split() for n in names if n]
        while len(named) > 2 and all(len(n) > 1 for n in named) and len({n[0].lower() for n in named}) == 1:
            named = [n[1:] for n in named]  # (whose they are, said before each)
        named = iter(named)
        for (n, a, frames, _), name in zip(own, names):
            given = self.names.moves.get((source.short, n))
            if given:
                said = given
                if name is not None:
                    next(named)
            elif name is None:
                count += 1
                said = f"Move {count}"
            else:
                said = " ".join(next(named))
                said = said[:1].upper() + said[1:]
            used[said] = used.get(said, 0) + 1
            out.append([said if used[said] == 1 else f"{said} ({used[said]})", a, frames] +
                       (where if self.ALL_MOVES else []))
        return count

    def scale(self, obj, symbol, size, group):
        """The size the game draws it at: the names file's, an actor's own, or the one that makes it a likely size"""
        for key in ((obj.short, symbol), (obj.short, None)):
            if key in self.names.scales:
                return self.names.scales[key]
        if obj.name.startswith("object_gi_"):
            return 0.2
        most = max(size[k + 3] - size[k] for k in range(3)) or 1
        for n in self.body_scale[-1:]:  # (a body's own bits, and a second body: its size)
            if most * n >= 6:
                return n
        limit = LIKELY[group]
        for n in self.actors.sizes(obj.name):
            if 12 <= most * n <= 1.5 * limit and n <= 1:
                return n
        for n in (1.0, 0.1, 0.01):
            if most * n <= limit:
                return n
        return 0.01

    def add(self, obj, symbol, name, group, piece, model, reader):
        size = reader.size()
        scale = self.scale(obj, symbol, size, group)
        if model["kind"] != "list" and not obj.name.startswith("gameplay_"):
            self.body_scale.append(scale)
        out = {"id": f"{obj.short}/{symbol}", "name": name, "group": group, "object": self.object_name(obj)}
        if piece:
            out["piece"] = True
        out.update(model)
        if reader.paints and "paints" not in model:
            out["paints"], alpha = self.paints(obj, symbol, reader.paints)
            if alpha is not None and alpha < 255 and reader.faint & set(reader.paints):
                out["alpha"] = alpha
        tilt = self.names.tilts.get((obj.short, symbol)) or self.names.tilts.get((obj.short, None))
        if tilt:
            out["tilt"] = tilt
            size = tilted(size, tilt)
        out.update(scale=scale, box=[round(v * scale, 1) for v in size], tris=reader.triangles)
        self.out.append(out)

    def paints(self, obj, symbol, asked):
        """A model's colours to choose, each the game's own at first: what its names' line says, what its actor gives the
        segment, what's said just before the game draws it, or white; the shade that goes with one of both; and that
        shade's alpha, None where the game doesn't say it in numbers"""
        own, wide = (self.names.tones.get((obj.short, s), {}) for s in (symbol, None))
        self.toned.add((obj.short, symbol))
        light, shade, alpha = self.actors.colours.get(symbol, (None, None, None))
        keep = obj.name.startswith("gameplay_")  # (its things have no actor of their own to ask)
        out = []
        for k, bits in sorted(asked.items()):
            its = next((t[s] for t in (own, wide) for s in (k, *([None] if k == min(asked) else [])) if s in t), None)
            given = None if its or keep or not k else self.actors.paint(obj.name, k)
            if given:
                its = [given]
            elif not its and bits == 3 and (light or shade):
                its = [light or [255] * 3, shade] if shade else [light]
            elif not its:
                its = [{1: light, 2: shade}.get(bits) or
                       (self.actors.paint(obj.name, 0) if not k and bits & 2 and not keep else None)]
            if len(its[-1] or ()) > 3:
                *its, (*last, alpha) = its
                its.append(last)
            out.append([k, bits, its[0] or [255] * 3, *(its[1:] if bits == 3 else [])])
        shades = {tuple(p[3]) for p in out if len(p) > 3}
        assert len(shades) < 2, f"{obj.short}/{symbol}: a model has one shade (ModMakerModelRec)"
        return out, alpha

    # ------------------------------------------------------------------------------------------------- an object

    def skeleton(self, obj, symbol, kind, address, alone):
        group, said = self.names.objects[obj.short]
        limbs = obj.data[(address & 0xFFFFFF) + 4]
        named = self.names.named.get((obj.short, symbol)) or self.names.named.get((obj.short, self.at(address)))
        name, group = named or (said if alone or NOTHING.match(symbol) else words(symbol), group)
        self.used.update({(obj.short, symbol), (obj.short, self.at(address))})
        model = {"kind": kind, "at": [address], "limbs": limbs}
        moves = self.moves(obj, symbol, address)
        if moves:
            model["moves"] = moves
        reader = self.reader(obj, moves=moves)
        joints = None
        if kind == "player":
            model["anims"] = "link"
            model["root"] = ROOTS.get(obj.short, ROOTS["link_child"])
            joints = self.gfxread.link_joints(self.objects["gameplay_keep"].data, self.link_moves, self.link_idle,
                                              root=model["root"])
        else:
            anims, other = self.animations(obj, symbol, limbs)
            if anims:
                model["anims"] = anims
                source = other or obj
                if other:
                    model["from"] = self.object_name(other)
                elif len(anims[0]) > 3:
                    source = next(o for o in self.objects.values() if self.move_file(o) == anims[0][3])
                moves = self.gfxread.Reader({4: self.objects["gameplay_keep"].data, source.segment: source.data})
                joints = moves.frame(anims[0][1], 0, limbs)
        if symbol in MIXED:
            model["setup"] = MIXED[symbol]
            reader.begins(MIXED[symbol])
        reader.skeleton(address, {"player": "lodflex"}.get(kind, kind), joints)
        self.loaded = reader.loaded
        self.needs(obj, symbol, model, reader)
        if reader.triangles:
            self.add(obj, symbol, name, group, not named and obj.short in self.names.rests, model, reader)
        return reader

    @staticmethod
    def at(address):
        return f"@{address & 0xFFFFFF:X}"

    def walked(self, obj, addresses, moves, setup, see=0):
        """Lists walked after a setup, those of `see` in the game's other buffer: the reader, and which of them are seen
        through. One that only sets a colour goes with the next that draws"""
        reader = self.reader(obj, moves=moves)
        reader.begins(setup)
        drew = []
        for k, a in enumerate(addresses):
            clear, solid = reader.xlu, reader.opa
            reader.into(see >> k & 1)
            reader.walk(a)
            clear, solid = reader.xlu - clear, reader.opa - solid
            drew.append(clear > solid if clear or solid else None)
        found, last = 0, False
        for k in reversed(range(len(addresses))):
            last = last if drew[k] is None else drew[k]
            found |= last << k
        return reader, found

    def lists(self, obj, addresses, symbol="", symbols=()):
        """Lists drawn together, one after another: their model's part and what they need (`symbols`: theirs)"""
        moves = self.moves(obj, symbol, addresses[-1])
        said = {self.actors.setups.get(s) for s in symbols or [symbol]} - {None}
        setup = said.pop() if len(said) == 1 else self.gfxread.USUAL
        reader, see = self.walked(obj, addresses, moves, setup)
        if see:
            reader, see = self.walked(obj, addresses, moves, setup, see)
        if setup in self.gfxread.SETUPS and set(self.walked(obj, addresses, moves, self.gfxread.USUAL, see)[0].groups) == \
                set(reader.groups):
            setup = self.gfxread.USUAL  # (its lists set all of it themselves)
        self.loaded = reader.loaded
        model = {"kind": "list", "at": list(addresses)}
        if moves:
            model["moves"] = moves
        if see:
            model["see"] = see
        if setup in self.gfxread.SETUPS:
            model["setup"] = setup
        self.needs(obj, symbol, model, reader)
        return model, reader

    def sets(self, obj, table):
        """The models its names' lines make of several of its lists: which lists those are"""
        members = set()
        for o, name, symbols, to, id in self.names.sets:
            if o != obj.short:
                continue
            missing = [s for s in symbols if s not in table]
            if missing:
                sys.exit(f"manifest: maker/runtime/model_names.txt: {o} has no {', '.join(missing)}")
            assert len(symbols) <= LISTS_MAX, f"{o}: a model has {LISTS_MAX} lists at most (ModMakerThingRec)"
            model, reader = self.lists(obj, [table[s] for s in symbols], symbols=symbols)
            self.add(obj, id, name, to, False, model, reader)
            members.update(symbols)
        return members

    def object(self, obj):
        """Every model of an object's"""
        if obj.short.startswith("gi_"):
            self.item(obj)
            return
        if obj.short not in self.names.objects:
            if not obj.skeletons and not any(self.lists(obj, [a])[1].triangles for _, a in obj.lists):
                return  # (animations or pictures only)
            sys.exit(f"manifest: maker/runtime/model_names.txt has no line for {obj.name}")
        group, said = self.names.objects[obj.short]
        keep = obj.name.startswith("gameplay_")
        table = dict(obj.lists)
        table.update({self.at(a): a for _, a in obj.lists})
        reached = set()
        bodies = 0
        self.body_scale = []
        for symbol, kind, address in obj.skeletons:
            if obj.name == "object_box":
                continue  # (its lid and base are lists its actor swaps)
            reached |= self.skeleton(obj, symbol, kind, address, len(obj.skeletons) == 1).reached
            bodies += 1
        members = self.sets(obj, table)
        led = any(o == obj.short for o, _ in self.names.named) or bool(members)  # (named: the rest are its bits)
        drawn = {}
        called = set()
        for symbol, address in obj.lists:
            before = [table[s] for s in {symbol.replace("ModelDL", "MaterialDL"), re.sub(r"Wings.*|Body.*", "SetupDL",
                                                                                         symbol)} - {symbol} if s in table]
            model, reader = self.lists(obj, before + [address], symbol)
            for other in self.actors.before.get(symbol, ()) if reader.unset and not before else ():
                if other in table and not self.lists(obj, [table[other]])[1].triangles:
                    # (it draws with what another's set: the last the game has before it that only sets something)
                    with_, read = self.lists(obj, [table[other], address], symbol)
                    if read.unset < reader.unset:
                        model, reader = with_, read
                    break
            drawn[symbol] = (model, reader)
            called |= reader.reached - {address, *before}
        alone = [s for s, a in obj.lists if a not in reached and a not in called and drawn[s][1].triangles]
        single = not bodies and not members and len(alone) == 1
        led = led or sum(1 for s in alone if NOTHING.match(s)) > 4
        n = 0
        for symbol, address in obj.lists:
            model, reader = drawn[symbol]
            named = self.names.named.get((obj.short, symbol)) or self.names.named.get((obj.short, self.at(address)))
            self.used.update({(obj.short, symbol), (obj.short, self.at(address))})
            if not reader.triangles or (symbol not in alone and not named):
                continue
            n += 1
            code = self.at(address) if NOTHING.match(symbol) else symbol
            if named:
                self.add(obj, code, named[0], named[1], False, model, reader)
            else:
                piece = bool(obj.short in self.names.rests or bodies or keep or led and NOTHING.match(symbol) or {symbol, self.at(address)} & members or
                             PIECE.search(symbol) or model.get("still") or reader.triangles < 4) and (not single or obj.short in self.names.rests)
                name = said if single else f"{said}, part {n}" if NOTHING.match(symbol) else words(symbol)
                self.add(obj, code, name, group, piece, model, reader)

    def item(self, obj):
        """A "you got" thing's object: each thing of the game's own table that's in it"""
        self.body_scale = []
        table = dict(obj.lists)
        mine = [(gid, [s for s in symbols if s in table]) for gid, o, symbols in self.items if o == obj.name or
                (o, obj.name) == ("object_gi_key_boss", "object_gi_bosskey")]
        done = set()
        for gid, symbols in mine:
            said = self.said_item(gid)
            done.update(symbols)
            if said is None or not symbols:
                continue
            model, reader = self.lists(obj, [table[s] for s in symbols])
            if reader.triangles:
                self.add(obj, gid.lower(), said, "masks" if "MASK_" in gid else "items", False, model, reader)
        members = self.sets(obj, table)
        for symbol, address in obj.lists:
            if symbol in done:
                continue
            model, reader = self.lists(obj, [address])
            if reader.triangles:
                self.add(obj, symbol, words(symbol, ("Gi",)), "items", bool(mine) or symbol in members, model, reader)

    def write(self, link):
        self.link_idle = next(a["addr"] for a in link if a["symbol"] == "gPlayerAnim_link_normal_wait_free")
        for name, obj in self.objects.items():
            self.object(obj)
        unknown = [f"{o} {s}" for o, s in self.names.named if (o, s) not in self.used] + \
            [f"{o} {s}" for o, s in self.names.scales if s and (o, s) not in self.used] + \
            [f"{o} {s}'s tone" for o, s in self.names.tones if s and (o, s) not in self.toned] + \
            [o for o in self.names.objects if f"object_{o}" not in self.objects and o not in self.objects]
        if unknown:
            sys.exit("manifest: maker/runtime/model_names.txt names what the game hasn't: " + ", ".join(unknown))
        order = {k: i for i, (k, _) in enumerate(GROUPS)}
        seen = {}
        for m in self.out:
            seen.setdefault((m["name"], m["group"]), []).append(m)
        for (name, _), same in seen.items():
            same.sort(key=lambda m: bool(m.get("piece")))  # (a whole one keeps the name)
            for k, m in enumerate(same[1:], 2):
                m["name"] = f"{name} ({k})"
        self.out.sort(key=lambda m: (order[m["group"]], bool(m.get("piece")), m["name"].lower()))
        assert len({m["id"] for m in self.out}) == len(self.out), "two models of one id"
        used = {m["object"] for m in self.out} | {m["from"] for m in self.out if "from" in m}
        files = {self.object_name(o): self.rows[o.name] for o in self.objects.values()}
        return {"groups": [list(g) for g in GROUPS], "files": {k: v for k, v in files.items() if k in used},
                "keep": self.rows["gameplay_keep"], "link": self.rows["link_animetion"], "list": self.out}


def section(decomp, link):
    """The manifest's "models" (this module's notes); `link`: the animation library's Link animations"""
    return Writer(Path(decomp)).write(link)


def manifest_sections(decomp, elf):
    """The manifest's "models". Link's bodies move by the cutscenes' animation library, his part of it"""
    path = Path(__file__).with_name("cutscene_anims.py")
    spec = importlib.util.spec_from_file_location("maker_cutscene_anims", path)
    anims = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(anims)
    return {"models": section(decomp, anims.section(decomp, elf)["link"])}


def commands(kit):
    pass


def edits(kit):
    pass


MANIFEST_INCLUDES = []
MANIFEST = []
