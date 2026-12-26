"""
Ocarina of Time's music (maker/README.md, "Ocarina of Time's music"): SONGS, a project's names for its songs
("oot:forest_temple"), wherever a song of the game's can be named, and where each one's sequence, its instruments (its
soundfont) and their samples are in the maker's own ROM of it (US 1.0). Both games play the same kind of sequence on the
same kind of instruments, so a song plays as it is once its files are somewhere Majora's Mask's tables say: made() lays a
project's songs out in one file, their sequences, then their fonts, then each sample once, with the program that fills it
from the player's own Ocarina ROM (ootpack.py makes it a hole; the runtime's ModMaker_ReadSongs gives each its place).
Nothing of the game's is here but the numbers of its tables' places.

  songs()    [{id, name, group}] for the editor's list (no ROM needed)

Not here: the field's day-long medley (a sequence that loads the others by number), the organ of Ganon's Tower (its
loudness is the game's own code's, by how near he is) and the jingles.
"""

import struct

from . import oot
from .base import need

CODE, CODE_AT = 27, 0x800110A0     # Its code file's row of its file table, and where it is in memory
BANK, SEQS, SAMPLES = 3, 4, 5      # Its fonts', its sequences' and its samples' files' rows
FONT_TABLE, FONTS_OF, SEQ_TABLE, BANK_TABLE = 0x80113740, 0x801139B0, 0x80113B70, 0x80114260

# id: (its number in Ocarina, its name, its group, the song of Majora's Mask's a game not filled in yet plays instead)
_D, _P, _B, _S = "Dungeons", "Places", "Battles", "Story"
SONGS = {
    "deku_tree": (28, "Inside the Deku Tree", _D, "WOODFALL_TEMPLE"),
    "dodongos_cavern": (24, "Dodongo's Cavern", _D, "CAVERN"),
    "jabu_jabu": (38, "Inside Jabu-Jabu's Belly", _D, "GREAT_BAY_TEMPLE"),
    "forest_temple": (44, "Forest Temple", _D, "WOODFALL_TEMPLE"),
    "fire_temple": (42, "Fire Temple", _D, "SNOWHEAD_TEMPLE"),
    "water_temple": (92, "Water Temple", _D, "GREAT_BAY_TEMPLE"),
    "shadow_temple": (91, "Shadow Temple", _D, "STONE_TOWER_TEMPLE"),
    "spirit_temple": (63, "Spirit Temple", _D, "STONE_TOWER_TEMPLE"),
    "ice_cavern": (88, "Ice Cavern", _D, "CAVERN"),
    "ganons_castle": (99, "Inside Ganon's Castle", _D, "IKANA_CASTLE"),
    "kokiri_forest": (60, "Kokiri Forest", _P, "SWAMP_REGION"),
    "lost_woods": (62, "Lost Woods", _P, "SARIAS_SONG"),
    "kakariko": (39, "Kakariko Village", _P, "CLOCK_TOWN_DAY_1"),
    "kakariko_adult": (25, "Kakariko Village, grown up", _P, "CLOCK_TOWN_DAY_3"),
    "market": (29, "Hyrule Castle Market", _P, "CLOCK_TOWN_DAY_1"),
    "castle_courtyard": (45, "Castle Courtyard", _P, "MAYORS_OFFICE"),
    "lon_lon_ranch": (47, "Lon Lon Ranch", _P, "ROMANI_RANCH"),
    "goron_city": (48, "Goron City", _P, "GORON_VILLAGE"),
    "zoras_domain": (80, "Zora's Domain", _P, "ZORA_HALL"),
    "gerudo_valley": (95, "Gerudo Valley", _P, "IKANA_REGION"),
    "temple_of_time": (58, "Temple of Time", _P, "OCARINA_TIME"),
    "chamber_of_sages": (86, "Chamber of the Sages", _P, "GIANTS_THEME"),
    "fairy_fountain": (40, "Great Fairy's Fountain", _P, "FAIRY_FOUNTAIN"),
    "windmill": (76, "Windmill Hut", _P, "MUSIC_BOX_HOUSE"),
    "links_house": (31, "House", _P, "INSIDE_A_HOUSE"),
    "shop": (85, "Shop", _P, "SHOP"),
    "potion_shop": (96, "Potion Shop", _P, "KOTAKE_POTION_SHOP"),
    "battle": (26, "Battle", _B, "ENEMY"),
    "mini_boss": (56, "Middle Boss Battle", _B, "MINI_BOSS"),
    "boss": (27, "Boss Battle", _B, "BOSS"),
    "dinosaur_boss": (107, "Dinosaur Boss Battle", _B, "BOSS"),
    "ganondorf": (100, "Ganondorf Battle", _B, "MAJORAS_INCARNATION"),
    "ganon": (101, "Last Battle", _B, "MAJORAS_WRATH"),
    "escape": (98, "Escape from Ganon's Castle", _B, "CHASE"),
    "horse_race": (64, "Horse Race", _B, "HORSE"),
    "mini_game": (78, "Shooting Gallery", _B, "SHOOTING_GALLERY"),
    "timed_game": (108, "Mini-game", _B, "TIMED_MINI_GAME"),
    "title": (30, "Title Theme", _S, "TITLE_THEME"),
    "zeldas_theme": (41, "Princess Zelda's Theme", _S, "ZELDA_APPEAR"),
    "deku_tree_speaks": (75, "The Deku Tree Speaks", _S, "GIANTS_THEME"),
    "legend_of_hyrule": (77, "Legend of Hyrule", _S, "MAJORAS_THEME"),
    "sheik": (79, "Sheik's Theme", _S, "SONG_OF_HEALING"),
    "kotake_koume": (97, "Kotake and Koume's Theme", _S, "SHARPS_CURSE"),
    "ingo": (66, "Ingo's Theme", _S, "INGO"),
    "navis_call": (74, "Fairy Flying", _S, "TATL_AND_TAEL"),
    "grown_up": (82, "Awakened, Grown Up", _S, "MOONS_DESTRUCTION"),
    "ocarina_of_time": (102, "Ocarina of Time", _S, "ZELDAS_LULLABY"),
}
PREFIX = "oot:"


def is_one(name):
    return isinstance(name, str) and name.startswith(PREFIX)


def songs(_S=None):
    """The editor's list"""
    return {"songs": [{"id": PREFIX + id, "name": name, "group": group} for id, (_, name, group, _) in SONGS.items()]}


def song_of(name):
    """The song a project's name says, or a refusal: (its number, its name, its group, the game's instead)"""
    got = SONGS.get(name[len(PREFIX):])
    need(got is not None, f"{name} isn't a song of Ocarina of Time's here ({PREFIX}forest_temple...)", code="song-unknown")
    return got


# ---------------------------------------------------------------------------------------------------- the ROM's tables

def _rows(code, at):
    """A table's rows: [(where it starts in its file, its size, its three numbers)]"""
    at -= CODE_AT
    count = struct.unpack_from(">h", code, at)[0]
    return [struct.unpack_from(">II2x3H", code, at + 16 + 16 * i) for i in range(count)]


def _samples(font, instruments, drums, effects):
    """Where each of a font's samples' headers is in it, in order"""
    tuned = []
    drum_list, effect_list = struct.unpack_from(">II", font)
    for i in range(drums if drum_list else 0):
        drum = struct.unpack_from(">I", font, drum_list + 4 * i)[0]
        tuned += [drum + 4] if drum else []
    tuned += [effect_list + 8 * i for i in range(effects if effect_list else 0)]
    for i in range(instruments):
        instrument = struct.unpack_from(">I", font, 8 + 4 * i)[0]
        tuned += [instrument + 8, instrument + 16, instrument + 24] if instrument else []
    return sorted({s for s in (struct.unpack_from(">I", font, t)[0] for t in tuned) if s})


def _font_of(code, number):
    """The font one of the game's sequences plays on"""
    table = FONTS_OF - CODE_AT
    return code[table + struct.unpack_from(">H", code, table + 2 * number)[0] + 1]


def room_for(rom, names, more, songs_max, fonts_max):
    """`names`, and as many of the songs `more` as a project has room for with them (a boss's own code asks for them:
    Majora's Mask's of the same kind play instead of the rest)"""
    code, out = oot.files({"oot": rom})(CODE), list(names)
    for name in more:
        with_it = out + [name]
        if name not in out and len(with_it) <= songs_max and \
                len({_font_of(code, song_of(n)[0]) for n in with_it}) <= fonts_max:
            out = with_it
    return out


def _up(n):
    return n + (-n % 16)


class Made:
    """A project's songs in one file: `size`, its `image` once it's filled, the fill program's `ops` (copies from files
    {a row: its bytes}, and the words that are its own: where each sample is now), and for each song (its sequence's
    place and size, its font's, its font's number here and its counts)"""

    def __init__(self, rom, names):
        read = oot.files({"oot": rom})
        code = read(CODE)
        seqs, fonts, banks = (_rows(code, t) for t in (SEQ_TABLE, FONT_TABLE, BANK_TABLE))
        self.files = {row: read(row) for row in (BANK, SEQS, SAMPLES)}
        self.sources = {row: f"file_{row}" for row in self.files}
        self.ops, self.songs, at = [], [], 0
        used, placed = [], []

        def copy(row, start, size):
            nonlocal at
            here = at
            self.ops.append(("copy", self.sources[row], start, here, size))
            at = _up(here + size)
            if at != here + size:
                self.ops.append(("zero", here + size, at - here - size))
            return here

        for name in names:
            number = song_of(name)[0]
            place, size, *_ = seqs[number]
            font = _font_of(code, number)
            if font not in used:
                used.append(font)
            placed.append((copy(SEQS, place, size), size, font))
        font_at, words, samples = {}, [], {}
        for font in used:
            place, size, bank, counts, effects = fonts[font]
            data = self.files[BANK][place:place + size]
            font_at[font] = (copy(BANK, place, size), size, counts, effects)
            base = banks[bank >> 8]
            if not base[1]:
                base = banks[base[0]]  # (a bank that's another's has its number)
            for head in _samples(data, counts >> 8, counts & 0xFF, effects):
                kind, where = struct.unpack_from(">II", data, head)
                sample = (base[0] + where, kind & 0xFFFFFF)
                samples.setdefault(sample, None)
                words.append((font_at[font][0] + head + 4, sample))
        self.bank = at
        for sample in samples:
            samples[sample] = copy(SAMPLES, *sample) - self.bank
        self.ops += [("put32", to, samples[sample]) for to, sample in words]
        self.size = at
        self.bank_size = at - self.bank
        self.songs = [(seq, size, *font_at[font], used.index(font)) for seq, size, font in placed]
        self.fonts = len(used)
        image = bytearray(self.size)
        for op in self.ops:
            if op[0] == "copy":
                _, source, start, to, size = op
                row = next(r for r, s in self.sources.items() if s == source)
                image[to:to + size] = self.files[row][start:start + size]
            elif op[0] == "put32":
                struct.pack_into(">I", image, op[1], op[2])
        self.image = bytes(image)
