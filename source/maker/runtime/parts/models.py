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
  limbs    how many limbs its skeleton has
  anims    [[words, address, frames], ...], the first the one it plays unasked; from: the object they're in, if another
           (Ocarina of Time's have them of several files: each from another has its file as a fourth value)
  faces    [[segment, [[words, address], ...]], ...]: the eyes and mouths it can wear, each segment's first the usual
  empty, still     segments that must hold an empty list, or a matrix that moves nothing (bits)
  paints   [[segment, bits, [red, green, blue]], ...]: its colours to choose, each with the game's own first: a list
           at the segment sets the primitive's (bit 1) or the environment's (bit 2), or (segment 0) they're set before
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
LISTS_MAX = 12  # EN_MAKER_THING_LISTS
NOTHING = re.compile(r"^(object|gameplay)_\w*?_?(Skel|DL|Anim|Tex|KFSkel)_([0-9A-F]{6})$")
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
    words, [symbols], group, id)], .scales, .tilts, .tones {(object, symbol or None): n or [three]}, .anims {object:
    [(an object, its symbols or none for all)]}, .idles {(object, symbol)}, .moves {(object, an animation's symbol): words}, .rests {objects}"""

    def __init__(self, path):
        self.objects, self.named, self.sets, self.scales, self.anims, self.idles = {}, {}, [], {}, {}, set()
        self.tilts, self.tones, self.moves, self.rests = {}, {}, {}, set()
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
            elif text.startswith(("tilt ", "tone ")):
                bits = text.split()
                (self.tilts if bits[0] == "tilt" else self.tones)[obj, bits[5] if len(bits) > 5 else None] = \
                    [int(n) for n in bits[1:4]]
            elif text.startswith("anims "):
                other, *symbols = text.split()[1:]
                self.anims.setdefault(obj, []).append((other, symbols))
            elif text == "rest":
                self.rests.add(obj)
            elif text.startswith("move "):
                symbol, _, said = text[5:].partition(" = ")
                self.moves[obj, symbol.strip()] = said.strip()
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
        self.faces_of = {}

    def sizes(self, obj):
        out = []
        for text in self.of.get(obj, []):
            out += [float(n) for n in re.findall(r"Actor_SetScale\([^,]+,\s*(\d*\.\d+|\d+)f?\)", text)]
            out += [float(n) for n in re.findall(r"ICHAIN_VEC3F\(scale,\s*(\d+),", text)]
            out += [float(n) / 1000 for n in re.findall(r"ICHAIN_VEC3F_DIV1000\(scale,\s*(\d+),", text)]
        return [n for n in out if n > 0]

    def paint(self, obj, segment):
        """The colour an actor of the object's gives a segment, or (0) all of it: the first said in numbers, or white"""
        call = rf"0x0?{segment:X},\s*Gfx_(?:Env|Prim)Color\([^,]+,(?:\s*(?:0x)?\w+,(?=(?:\s*\d+,){{3}}\s*\d))?" if segment \
            else r"gDPSetEnvColor\([^,]+,"
        for text in self.of.get(obj, []):
            for m in re.finditer(call + r"\s*(\d+),\s*(\d+),\s*(\d+),", text):
                if any(int(m[k]) for k in (1, 2, 3)):
                    return [int(m[k]) for k in (1, 2, 3)]
        return [255, 255, 255]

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


# The order GetItem_DrawX draws its lists in, where it isn't the table's
ITEM_ORDER = {"Potion": (1, 0, 2, 3, 4, 5), "Rupee": (1, 0, 3, 2), "SmallRupee": (1, 0, 3, 2), "Upgrades": (1, 0, 2, 3),
              "Wallet": (1, 0, 2, 3, 4, 5, 6, 7), "Poes": (0, 1, 3, 2)}


def item_sets(decomp):
    """[(GID, object, [symbols])] of the "you got" screen's things (z_draw.c)"""
    text = (decomp / "src/code/z_draw.c").read_text()
    text = text[text.index("sDrawItemTable[] = {"):]
    text = text[:text.index("\n};")]
    out = []
    for m in re.finditer(r"// GID_(\w+), OBJECT_(\w+)[^\n]*\n\s*\{ GetItem_Draw(\w+),\s*\{([^}]*)\}", text):
        lists = [s.strip() for s in m[4].split(",") if not s.strip().startswith("&")]
        out.append((m[1], "object_" + m[2].lower(), [lists[k] for k in ITEM_ORDER.get(m[3], range(len(lists)))]))
    return out


class Writer:
    """The list of a game's models. Ocarina of Time's (maker/oot/make_models.py) is one of these too, its files and
    its tables read its own way (load, said_item)"""

    def __init__(self, decomp):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
        from makerkit import gfxread
        self.gfxread = gfxread
        self.actors = Actors(decomp)
        self.used = set()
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

    def needs(self, obj, model, asks, paints):
        """What its segments need: faces, empty lists and still matrices"""
        for segment, what in sorted(asks.items()):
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
            elif "tex" in kinds:
                want = sorted(w[1:5] for w in what if w[0] == "tex")[0]
                asked = [s for s, other in asks.items() if 7 < s < 14 and any(w[1:5] == want for w in other)]
                faces = self.faces(obj, segment, want, asked)
                if faces:
                    model.setdefault("faces", []).append([segment, faces])
                else:
                    model["empty"] = model.get("empty", 0) | 1 << segment
            elif segment not in paints:
                model["empty"] = model.get("empty", 0) | 1 << segment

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
        out, used = [], set()
        for k, n in enumerate(named, 1):
            said = f"Look {k}" if NOTHING.match(n) else words(n, self.stems(obj))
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
        if reader.paints:
            tone = self.names.tones.get((obj.short, symbol)) or self.names.tones.get((obj.short, None))
            out["paints"] = [[k, bits, tone if tone and k == min(reader.paints) else self.actors.paint(obj.name, k)]
                             for k, bits in sorted(reader.paints.items())]
        tilt = self.names.tilts.get((obj.short, symbol)) or self.names.tilts.get((obj.short, None))
        if tilt:
            out["tilt"] = tilt
            size = tilted(size, tilt)
        out.update(scale=scale, box=[round(v * scale, 1) for v in size], tris=reader.triangles)
        self.out.append(out)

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
        reader.skeleton(address, {"player": "lodflex"}.get(kind, kind), joints)
        self.loaded = reader.loaded
        self.needs(obj, model, reader.asks, reader.paints)
        if reader.triangles:
            self.add(obj, symbol, name, group, not named and obj.short in self.names.rests, model, reader)
        return reader

    @staticmethod
    def at(address):
        return f"@{address & 0xFFFFFF:X}"

    def lists(self, obj, addresses, symbol=""):
        """Lists drawn together, one after another: their model's part and what they need"""
        moves = self.moves(obj, symbol, addresses[-1])
        reader = self.reader(obj, moves=moves)
        see = 0
        for k, a in enumerate(addresses):
            clear, solid = reader.xlu, reader.opa
            reader.walk(a)
            if reader.xlu - clear > reader.opa - solid:
                see |= 1 << k
        self.loaded = reader.loaded
        # A list that only sets a colour goes with the next that draws
        model = {"kind": "list", "at": list(addresses)}
        if moves:
            model["moves"] = moves
        if see:
            model["see"] = see
        self.needs(obj, model, reader.asks, reader.paints)
        return model, reader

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
        for o, name, symbols, to, id in self.names.sets:
            if o != obj.short:
                continue
            missing = [s for s in symbols if s not in table]
            if missing:
                sys.exit(f"manifest: maker/runtime/model_names.txt: {o} has no {', '.join(missing)}")
            assert len(symbols) <= LISTS_MAX, f"{o}: a model has {LISTS_MAX} lists at most (ModMakerThingRec)"
            model, reader = self.lists(obj, [table[s] for s in symbols])
            self.add(obj, id, name, to, False, model, reader)
        members = {s for o, _, symbols, *_ in self.names.sets if o == obj.short for s in symbols}
        led = any(o == obj.short for o, _ in self.names.named) or bool(members)  # (named: the rest are its bits)
        drawn = {}
        called = set()
        for symbol, address in obj.lists:
            before = [table[s] for s in {symbol.replace("ModelDL", "MaterialDL"), re.sub(r"Wings.*|Body.*", "SetupDL",
                                                                                         symbol)} - {symbol} if s in table]
            model, reader = self.lists(obj, before + [address], symbol)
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
        for symbol, address in obj.lists:
            if symbol in done:
                continue
            model, reader = self.lists(obj, [address])
            if reader.triangles:
                self.add(obj, symbol, words(symbol, ("Gi",)), "items", bool(mine), model, reader)

    def write(self, link):
        self.link_idle = next(a["addr"] for a in link if a["symbol"] == "gPlayerAnim_link_normal_wait_free")
        for name, obj in self.objects.items():
            self.object(obj)
        unknown = [f"{o} {s}" for o, s in self.names.named if (o, s) not in self.used] + \
            [f"{o} {s}" for o, s in self.names.scales if s and (o, s) not in self.used] + \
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
