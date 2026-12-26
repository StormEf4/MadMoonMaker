"""
The Developer Kit's pouch item textures: its C button and pause menu icon (32x32 RGBA32) and its pause menu name (128x16
IA4), for tools/gen_item_textures.py, which writes them with every other item's into src/code/mod_item_textures.inc.c.

Its icon is a red toolbox with a steel handle and latch, a wrench across its front (the kit's tools for building and
trying the mod's things: src/mod_dev.h). Made by tools/kit.py new-item from tools/templates/item.py.in, then drawn.
"""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from texkit import emit_icon, item_name_tex  # noqa: E402


def _segment_distance(px, py, ax, ay, bx, by):
    """How far (px, py) is from the segment (ax, ay)-(bx, by)"""
    dx, dy = bx - ax, by - ay
    k = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + k * dx), py - (ay + k * dy))


def icon_pixels():
    """A red toolbox (its lid's band darker, a steel handle over it and a latch on its front), and a wrench across it,
    lit from the top left"""
    red, lid, outline = (206, 52, 40), (160, 34, 28), (58, 18, 14)
    steel, shine, edge = (176, 182, 194), (238, 242, 248), (72, 76, 88)
    px = []
    for y in range(32):
        for x in range(32):
            cx, cy = x + 0.5, y + 0.5
            c = (0, 0, 0, 0)
            # The box: its body, the lid's band, a dark outline, lighter towards the top left
            if 4 <= x <= 27 and 13 <= y <= 27:
                base = lid if y <= 16 else red
                shade = 1.15 - 0.3 * ((x - 4) / 23 + (y - 13) / 14) / 2
                c = tuple(min(255, int(v * shade)) for v in base) + (255,)
                if x in (4, 27) or y in (13, 27) or y == 17:
                    c = outline + (255,)
            # The handle: a steel arch over the lid
            if (11 <= x <= 20 and 7 <= y <= 8) or (x in (11, 12, 19, 20) and 7 <= y <= 12):
                c = (shine if y == 7 or x in (11, 19) else steel) + (255,)
            # The latch on the front, to the right of the wrench
            if 20 <= x <= 23 and 18 <= y <= 21:
                c = (edge if x in (20, 23) or y in (18, 21) else shine) + (255,)
            # The wrench across the front: its shaft, its ring end, and its open jaw at the top right
            shaft = _segment_distance(cx, cy, 7.0, 27.0, 17.0, 17.0)
            ring = math.hypot(cx - 6.5, cy - 27.5)
            head = math.hypot(cx - 18.5, cy - 15.5)
            jaw = math.hypot(cx - 20.6, cy - 13.4)
            if (shaft < 1.6 or ring < 2.8 or head < 3.6) and not (jaw < 1.9 or ring < 1.1):
                inner = shaft < 0.8 or (ring < 1.9) or head < 2.7
                light = (cx - cy) > 0
                c = ((shine if light else steel) if inner else edge) + (255,)
            px.append(c)
    return px


def item_textures():
    """Its icon and pause menu name, for tools/gen_item_textures.py (they go in the ROM file mod_item_static, where
    the item registry reads them from when the game loads or draws them)."""
    return f"""{emit_icon("gModDevKitIconTex", icon_pixels())}
{item_name_tex("gModDevKitNameTex", "DEVELOPER KIT")}"""
