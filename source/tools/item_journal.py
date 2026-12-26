"""
The journal's pouch item textures: its C button and pause menu icon (32x32 RGBA32) and its pause menu name (128x16
IA4), for tools/gen_item_textures.py, which writes them with every other item's into src/code/mod_item_textures.inc.c.

Made by tools/kit.py new-item from tools/templates/item.py.in, with a stand-in icon: draw the real one here. It stays
here when the item gets a model generator (its model is the generator's, its icon this module's: gen_item_textures.py
imports no generator).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from texkit import emit_icon, item_name_tex  # noqa: E402


def icon_pixels():
    """A stand-in: a closed book, a brown cover over cream pages, a gold band down its spine"""
    px = []
    for y in range(32):
        for x in range(32):
            c = (0, 0, 0, 0)
            if 5 <= x <= 26 and 3 <= y <= 28:
                # The cover, a little lighter to the upper left
                shade = 1.0 - 0.3 * ((x - 5) + (y - 3)) / 46
                c = (int(150 * shade), int(85 * shade), int(45 * shade), 255)
                if x <= 8:
                    c = (205, 165, 60, 255)  # The spine's band
                if y >= 25 and x >= 10:
                    c = (235, 225, 195, 255) if y <= 27 else (90, 60, 35, 255)  # The pages' edge, the cover under
                if x in (5, 26) or y in (3, 28):
                    c = (45, 28, 18, 255)  # Its outline
                if 13 <= x <= 22 and y in (9, 13):
                    c = (205, 165, 60, 255)  # The title's lines on the cover
            px.append(c)
    return px


def item_textures():
    """Its icon and pause menu name, for tools/gen_item_textures.py (they go in the ROM file mod_item_static, where
    the item registry reads them from when the game loads or draws them)."""
    return f"""{emit_icon("gModJournalIconTex", icon_pixels())}
{item_name_tex("gModJournalNameTex", "JOURNAL")}"""
