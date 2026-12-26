"""
The runtime's places for a project's own songs (maker/README.md, "Ocarina of Time's music"): SONGS lines at the end of
the game's sequence table (NA_BGM_MAKER_SONG_0 on, each started by the kit's new-seq, its stand-in tune never heard:
z_mod_maker.c's ModMaker_ReadSongs gives a line its song, or the game's own its record says), and empty rows at the end
of the soundfont and sample bank tables (src/mod_font_slots.h) for the songs' own instruments.
"""

import re


def _number(kit, name):
    return int(re.search(rf"^#define {name} (\d+)", (kit.runtime / "src/mod_maker.h").read_text(), re.M).group(1))


def commands(kit):
    for n in range(_number(kit, "MOD_MAKER_SONGS")):
        kit.kit("new-seq", f"maker_song_{n}", "--no-restore", "--title", f"Maker Song {n + 1}")


def edits(kit):
    fonts = _number(kit, "MOD_MAKER_FONTS")
    row = "{ 0, 0, MEDIUM_CART, CACHE_LOAD_TEMPORARY, 0xFF, 0, 0 },"
    kit.edit("src/mod_font_slots.h", "#define MOD_FONT_SLOTS 0\n#define MOD_FONT_SLOT_LINES\n",
             f"#define MOD_FONT_SLOTS {fonts}\n#define MOD_FONT_SLOT_LINES \\\n" +
             " \\\n".join(["    " + row] * fonts) + "\n")
    kit.edit("src/mod_font_slots.h", "#define MOD_BANK_SLOTS 0\n#define MOD_BANK_SLOT_LINES\n",
             "#define MOD_BANK_SLOTS 1\n#define MOD_BANK_SLOT_LINES { 0, 0, MEDIUM_CART, CACHE_LOAD_EITHER_NOSYNC, 0, 0, 0 },\n")


MANIFEST = [(e, e) for e in ("MOD_MAKER_TABLE_SONGS", "sizeof(ModMakerSongRec)", "MOD_MAKER_SONGS", "MOD_MAKER_FONTS",
                             "NA_BGM_MAKER_SONG_0")]
