"""
Shared texture pieces for the generators in tools/: the mod's pixel font, the boss-style title cards (with the check
that the game can draw them), the one-line on-screen hints, and the item icons and pause menu names that the game's
interface code reads. Everything is drawn procedurally, so no font files or imaging libraries are needed.

Pixels are lists, row by row from the top: IA8 pixels as bytes (intensity in the high nibble, alpha in the low one),
RGBA32 pixels as (r, g, b, a). The emit_* functions turn them into C arrays.
"""

# 5x7 capitals
FONT = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "10101", "01010"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "J": ["00111", "00010", "00010", "00010", "00010", "10010", "01100"],
    "Q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    ":": ["00000", "00100", "00100", "00000", "00100", "00100", "00000"],
    "'": ["00100", "00100", "01000", "00000", "00000", "00000", "00000"],
    " ": ["00000"] * 7,
}


def draw_text(canvas, text, cx, top, scale, spacing=1, gap=None):
    """Draws `text` centred on cx. Returns nothing; canvas[y][x] = 1 where ink is. `gap` (pixels between letters)
    overrides `spacing`, which is scaled: a long title can keep its size with its letters closer together."""
    char_w = 5 * scale
    if gap is None:
        gap = spacing * scale
    total = len(text) * char_w + (len(text) - 1) * gap
    x0 = cx - total // 2
    for i, ch in enumerate(text):
        glyph = FONT[ch]
        gx = x0 + i * (char_w + gap)
        for row in range(7):
            for col in range(5):
                if glyph[row][col] == "1":
                    for dy in range(scale):
                        for dx in range(scale):
                            x, y = gx + col * scale + dx, top + row * scale + dy
                            if 0 <= y < len(canvas) and 0 <= x < len(canvas[y]):
                                canvas[y][x] = 1


# ---------------------------------------------------------------------------------------------------------------------
# Title cards and hints (IA8)

# The game's own boss title cards are 128x40
CARD_W, CARD_H = 128, 40


def check_card_size(width, height):
    """Raises unless the game can draw a `width`x`height` IA8 title card. TitleCard_InitBossName takes the sizes as
    bytes, and TitleCard_Draw (z_actor.c) loads the texture into TMEM (4 KB) at most twice: rows of 4096 / width
    pixels from the start, then the rest from 4 KB in. So the width must be a multiple of 8 (an IA8 row is a whole
    number of TMEM words), the height at most twice 4096 / width, and when there is a second load the first must end
    exactly at 4 KB (the width divides 4096): in practice 128 wide and up to 64 tall."""
    rows = 4096 // width if width else 0  # in the first load
    if (width % 8 or not 0 < width < 256 or not 0 < height < 256 or height > 2 * rows
            or (height > rows and 4096 % width)):
        raise ValueError(f"a {width}x{height} title card can't be drawn by the game")


def outline(ink, w, h):
    """IA8 pixels for an ink grid: bright strokes, a dark outline and a soft shadow."""
    def at(x, y):
        return ink[y][x] if 0 <= x < w and 0 <= y < h else 0

    pixels = []
    for y in range(h):
        for x in range(w):
            if ink[y][x]:
                # Bright, slightly darker at the bottom of each stroke
                intensity, alpha = (15 if at(x, y + 1) else 12), 15
            elif any(at(x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
                intensity, alpha = 1, 15  # outline
            elif at(x - 2, y - 2) or at(x - 1, y - 2) or at(x - 2, y - 1):
                intensity, alpha = 0, 7  # shadow
            else:
                intensity, alpha = 0, 0
            pixels.append((intensity << 4) | alpha)
    return pixels


CARD_WORD_SPACE = 5  # Pixels between the words of a title line drawn tightened (card_line)


def text_width(text, scale, gap=None):
    """Pixels `text` takes as draw_text draws it at `scale`, `gap` pixels between its letters (None: the scale's)"""
    gap = scale if gap is None else gap
    return len(text) * 5 * scale + (len(text) - 1) * gap


def card_line(ink, line, width, top, scale, gap=None):
    """One of a card's title lines, centred: as draw_text has it while it fits the card's width; past it, word by word,
    its letters a pixel apart and its words CARD_WORD_SPACE apart (the game showed "SSUARY KIN" and "ROST WARDE" where
    a line ran past both edges); still past the card's edges, less the outline's pixel each side, a ValueError"""
    if text_width(line, scale, gap) <= width:
        draw_text(ink, line, width // 2, top, scale, spacing=1, gap=gap)
        return
    words = line.split()
    widths = [text_width(word, scale, 1) for word in words]
    total = sum(widths) + CARD_WORD_SPACE * (len(words) - 1)
    if total > width - 4:
        raise ValueError(f"{line!r} is wider than the card at its size ({total} of {width - 4} pixels): shorten it")
    x = width // 2 - total // 2
    for word, w in zip(words, widths):
        draw_text(ink, word, x + w // 2 + (w % 2), top, scale, gap=1)
        x += w + CARD_WORD_SPACE


def card(subtitle, title, title_scale, width=CARD_W, height=CARD_H, title_top=None, title_gap=None):
    """IA8 `width`x`height` pixels: `subtitle` small on top, `title` below at `title_scale` (1 to 3). `title` can be a
    list of lines; a line too wide for the card is drawn tightened (card_line). The size must be one the game can draw
    (check_card_size), and the subtitle must fit its width (a ValueError: shorten it)."""
    check_card_size(width, height)
    if text_width(subtitle, 1) > width:
        raise ValueError(f"subtitle {subtitle!r} is wider than the card ({text_width(subtitle, 1)} of {width} pixels: "
                         f"{(width + 1) // 6} letters at most): shorten it")
    ink = [[0] * width for _ in range(height)]
    draw_text(ink, subtitle, width // 2, 3, 1)
    if title_top is None:
        title_top = 13 + (3 - title_scale) * 4
    lines = title if isinstance(title, list) else [title]
    for i, line in enumerate(lines):
        card_line(ink, line, width, title_top + i * (7 * title_scale + 3), title_scale, title_gap)
    return outline(ink, width, height)


HINT_W, HINT_H = 128, 16


def hint(text):
    """IA8 128x16 pixels: one line of small text, left-aligned, for on-screen control hints."""
    ink = [[0] * HINT_W for _ in range(HINT_H)]
    width = len(text) * 6 - 1
    draw_text(ink, text, 2 + width // 2, 4, 1)
    return outline(ink, HINT_W, HINT_H)


def emit_ia8(name, pixels, w=CARD_W, h=CARD_H, storage="static "):
    """A static IA8 texture (a title card or a hint), or with `storage` "" a global one (an I8 texture's bytes are
    written the same way)."""
    # As u64 words so the texture is 8-byte aligned for the RDP
    words = []
    for i in range(0, len(pixels), 8):
        v = 0
        for b in pixels[i:i + 8]:
            v = (v << 8) | b
        words.append(f"0x{v:016X}")
    lines = [", ".join(words[i:i + 4]) for i in range(0, len(words), 4)]
    return "{}u64 {}[{} * {} / 8] = {{\n    {},\n}};\n".format(storage, name, w, h, ",\n    ".join(lines))


# A hint in the ROM only is read into the HUD's cache a band of its rows at a time (z_mod_hud.c; mod_hud.h's
# MODHUD_HINT_BAND_TOP and MODHUD_HINT_BAND_ROWS, which rom_textures() checks are these): every row outside the band is
# empty, and so are the band's own first and last, so it's drawn exactly as the whole strip whatever the filtering.
# hint()'s text (rows 3 to 12) is always inside it. In the ROM the band is CI4 (half the bytes of IA8, so half the
# cache), after a palette of HINT_COLOURS IA16 colours, each one of the strip's IA8 values as the RDP widens it (a
# nibble repeated: IA8 0xCF is IA16 0xCCFF), so it's drawn exactly as the IA8 strip would be
HINT_BAND_TOP, HINT_BAND_ROWS = 2, 12
HINT_COLOURS = 16
# A hint's bytes in the ROM (mod_hud.h's MODHUD_HINT_ROM_SIZE): its palette, then its band
HINT_ROM_SIZE = HINT_COLOURS * 2 + HINT_W * HINT_BAND_ROWS // 2


def check_rom_hint(name, pixels, w=HINT_W, h=HINT_H):
    """Raises unless `pixels` is a hint (`w`x`h`) the HUD can read from the ROM: its ink inside the band's inner rows,
    and no more than HINT_COLOURS values in it"""
    if (w, h) != (HINT_W, HINT_H):
        raise ValueError(f"{name} is {w}x{h}: a hint is {HINT_W}x{HINT_H}")
    for y in range(h):
        if not HINT_BAND_TOP < y < HINT_BAND_TOP + HINT_BAND_ROWS - 1 and any(pixels[y * w:(y + 1) * w]):
            raise ValueError(f"{name} has ink in row {y}: a hint in the ROM keeps to rows {HINT_BAND_TOP + 1} to "
                             f"{HINT_BAND_TOP + HINT_BAND_ROWS - 2} (the HUD reads rows {HINT_BAND_TOP} to "
                             f"{HINT_BAND_TOP + HINT_BAND_ROWS - 1})")
    if len(set(pixels)) > HINT_COLOURS:
        raise ValueError(f"{name} has {len(set(pixels))} IA8 values: a hint in the ROM is CI4, {HINT_COLOURS} at most")


def rom_hint_bytes(pixels):
    """A hint as the HUD reads it from the ROM (HINT_ROM_SIZE bytes): its palette (IA16, the empty pixel first, unused
    entries 0), then its band of rows, CI4 (a byte two pixels, the left one in the high nibble)"""
    colours = [0] + sorted(set(pixels) - {0})
    index = {v: i for i, v in enumerate(colours)}
    out = []
    for i in range(HINT_COLOURS):
        v = colours[i] if i < len(colours) else 0
        intensity, alpha = v >> 4, v & 0xF
        out += [intensity * 0x11, alpha * 0x11]
    band = pixels[HINT_BAND_TOP * HINT_W:(HINT_BAND_TOP + HINT_BAND_ROWS) * HINT_W]
    for i in range(0, len(band), 2):
        out.append((index[band[i]] << 4) | index[band[i + 1]])
    assert len(out) == HINT_ROM_SIZE
    return out


def rom_textures(cards=(), hints=()):
    """The C of title cards and hints in the ROM only, never in an overlay or the code segment: `cards` (name, pixels,
    width, height: a size the game can draw, or a bar's name, 128 by up to 16) go in the title cards' ROM file
    (src/static/mod_title_static.c, which defines MOD_TITLE_STATIC before it includes the file), `hints` (name, pixels:
    hint()'s, written as rom_hint_bytes() has it: a palette and a band of rows, CI4) in the hints'
    (src/static/mod_hint_static.c, MOD_HINT_STATIC). Each is global there and an extern
    declaration everywhere else, where only its address is taken: the boss kit reads a card from the ROM as it's shown
    (ModBoss_ShowTitleEx, a bar's name), the HUD a hint into its cache as it's first asked for (ModHud_Hint)."""
    for name, pixels, w, h in cards:
        check_card_size(w, h)  # (a bar's name, 128 by up to 16, is a size a card can be too)
    for name, pixels in hints:
        check_rom_hint(name, pixels)
    text = ("// In the ROM only: the title cards' ROM file (src/static/mod_title_static.c) defines MOD_TITLE_STATIC, "
            "the hints'\n// (src/static/mod_hint_static.c) MOD_HINT_STATIC. Elsewhere only their addresses are taken, "
            "for the kits to read\n// them from the ROM (the boss kit a card as it's shown, the HUD a hint into its "
            "cache)\n")
    text += "#if defined(MOD_TITLE_STATIC)\n\n"
    text += "\n".join(emit_ia8(name, pixels, w, h, storage="") for name, pixels, w, h in cards)
    text += "\n#elif defined(MOD_HINT_STATIC)\n\n" if cards else "#elif defined(MOD_HINT_STATIC)\n\n"
    if hints:
        text += (f"#if (MODHUD_HINT_BAND_TOP != {HINT_BAND_TOP}) || (MODHUD_HINT_BAND_ROWS != {HINT_BAND_ROWS}) || "
                 f"(MODHUD_HINT_COLOURS != {HINT_COLOURS}) || (MODHUD_HINT_ROM_SIZE != {HINT_ROM_SIZE})\n"
                 "#error \"texkit's HINT_BAND_TOP, _ROWS, HINT_COLOURS and HINT_ROM_SIZE are mod_hud.h's "
                 "MODHUD_HINT_BAND_TOP, _ROWS, _COLOURS and _ROM_SIZE\"\n"
                 "#endif\n"
                 f"// Each hint's palette ({HINT_COLOURS} IA16 colours) and its rows {HINT_BAND_TOP} to "
                 f"{HINT_BAND_TOP + HINT_BAND_ROWS - 1}, CI4 (the rest of its {HINT_W}x{HINT_H} IA8 strip is empty)\n")
        text += "\n".join(emit_ia8(name, rom_hint_bytes(pixels), HINT_ROM_SIZE, 1, storage="")
                           for name, pixels in hints)
        text += "\n"
    text += "#else\n\n"
    text += "".join(f"extern u64 {name}[{w} * {h} / 8];\n" for name, _, w, h in cards)
    text += "".join(f"extern u64 {name}[{HINT_ROM_SIZE} / 8];\n" for name, _ in hints)
    text += "\n#endif\n"
    return text


# ---------------------------------------------------------------------------------------------------------------------
# Item icons (RGBA32) and pause menu names (IA4), read by the game's interface code


def emit_rgba32(name, px, w=32, h=32):
    """An RGBA32 texture, `w`x`h` (32x32 by default, the game's item icon size)."""
    words = [f"0x{r:02X}{g:02X}{b:02X}{a:02X}" for r, g, b, a in px]
    lines = [", ".join(words[i:i + 8]) for i in range(0, len(words), 8)]
    return "u32 {}[{} * {}] = {{\n    {},\n}};\n".format(name, w, h, ",\n    ".join(lines))


def emit_icon(name, px):
    """An item icon: 32x32 RGBA32, like the game's."""
    return emit_rgba32(name, px)


def emit_icon_stages(name, stages):
    """An item icon with stages (the item registry's sIconStages, z_mod_item.c): its 32x32 RGBA32 icons one after
    another in one array, stage 0 first, the one shown the stage its item says."""
    return emit_rgba32(name, [p for px in stages for p in px], 32, 32 * len(stages))


def item_name_tex(name, text):
    """The pause menu's item name: 128x16 IA4 (4 bits per pixel: 3 of intensity, 1 of alpha), like the game's."""
    W, H = 128, 16
    ink = [[0] * W for _ in range(H)]
    draw_text(ink, text, W // 2, 4, 1)
    nibbles = []
    for y in range(H):
        for x in range(W):
            if ink[y][x]:
                nibbles.append(0xF)  # bright, opaque
            elif any(0 <= y + dy < H and 0 <= x + dx < W and ink[y + dy][x + dx]
                     for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
                nibbles.append(0x1)  # dark outline, opaque
            else:
                nibbles.append(0x0)
    data = bytes((nibbles[i] << 4) | nibbles[i + 1] for i in range(0, len(nibbles), 2))
    words = [int.from_bytes(data[i:i + 8], "big") for i in range(0, len(data), 8)]
    lines = [", ".join(f"0x{w:016X}" for w in words[i:i + 4]) for i in range(0, len(words), 4)]
    return "u64 {}[128 * 16 / 2 / 8] = {{\n    {},\n}};\n".format(name, ",\n    ".join(lines))


def blade_icon(blade, edge, guard, hilt, wrap, haze=None, curve=0.0):
    """A blade's icon (32x32 RGBA32, a stand-in until its own is painted: tools/blade_<name>.py, which
    tools/kit.py new-blade starts on it): a sword from the bottom left (its pommel) to the top right (its tip),
    `blade` and its `edge`, a `guard` across it, a `hilt` wrapped in `wrap`, a `haze` of light round the blade (None:
    none), the blade bowed by `curve` (0 straight, 1 a katana's)"""
    import math  # noqa: E402

    px = []
    for y in range(32):
        for x in range(32):
            # Along the sword (t, 0 at the pommel, 1 at the tip) and across it (d, its side)
            u, v = (x - 4.0), (27.0 - y)
            t = (u + v) / 46.0
            d = (u - v) / math.sqrt(2.0) - curve * 2.5 * math.sin(math.pi * max(0.0, min(1.0, t)))
            c = (0, 0, 0, 0)
            if haze is not None and 0.3 < t < 1.05 and abs(d) < 4.5:
                c = haze + (int(110 * (1 - abs(d) / 4.5)),)
            if 0.0 <= t < 0.28 and abs(d) < 1.6:
                # The hilt, wrapped in diamonds
                c = (wrap if (int(t * 46) + int(d * 2)) % 3 == 0 else hilt) + (255,)
            elif 0.28 <= t < 0.33 and abs(d) < 4.0:
                c = guard + (255,)
            elif 0.33 <= t <= 1.0:
                width = 1.8 * (1.0 - max(0.0, t - 0.88) / 0.12)
                if abs(d) < width:
                    c = (edge if d > width - 0.9 else blade) + (255,)
            px.append(c)
    return px


# ---------------------------------------------------------------------------------------------------------------------
# Surface textures for the mod's own scenes (tools/scenekit.py's Scroll): 32 x 32 intensity (I8), tiling every way,
# drawn from waves whose periods divide the texture, so a scrolling one never shows a seam


def _tiling_wave(x, y, size, waves):
    import math  # noqa: E402

    v = 0.0
    for fx, fy, phase, weight in waves:
        v += weight * math.sin(2 * math.pi * (fx * x + fy * y) / size + phase)
    return v


def surface_texture(kind, size=32):
    """An I8 texture, its pixels row by row (bytes): "water" (light ripples on a mid tone), "lava" (bright veins on
    dark crust) or "mist" (soft, even clouds)"""
    import math  # noqa: E402

    waves = {
        "water": [(1, 2, 0.3, 1.0), (3, -1, 1.7, 0.6), (-2, 3, 2.9, 0.4), (4, 4, 0.8, 0.25)],
        "lava": [(2, 1, 0.1, 1.0), (-1, 3, 2.2, 0.8), (3, 2, 4.0, 0.5)],
        "mist": [(1, 1, 0.5, 1.0), (-1, 2, 1.9, 0.7), (2, -1, 3.3, 0.5)],
    }[kind]
    out = []
    for y in range(size):
        for x in range(size):
            v = _tiling_wave(x, y, size, waves) / sum(w for *_, w in waves)  # -1 to 1
            if kind == "water":
                level = 150 + 105 * max(0.0, v) ** 1.5 - 30 * max(0.0, -v)
            elif kind == "lava":
                level = 60 + 195 * (1.0 - min(1.0, abs(v) * 2.2)) ** 2
            else:
                level = 170 + 60 * math.tanh(v * 1.5)
            out.append(max(0, min(255, int(round(level)))))
    return out


# ---------------------------------------------------------------------------------------------------------------------
# Still textures for the mod's own scenes (tools/scenekit.py's Tiled): 64 x 64 intensity (I4: 2 KB, one load, half of
# TMEM), tiling every way, drawn from noise and cells on a lattice that wraps at the
# texture's edge, so it repeats without a seam. Laid flat from the side a face faces most (modelkit.planar_uv), a wall's
# rows run across it and its columns down: "strata" bands run along a wall, "roots" hang down it. Each is light where
# the surface is (its mean TILED_MEAN or so) and dark only in its marks, so the part's colour stays its look

TILED_SIZE = 64
TILED_TEXTURES = ("rock", "strata", "roots", "sinew", "bone", "mire", "masonry", "glyphs", "tiles", "planks", "grass",
                  "bricks", "cobbles", "hexes", "mosaic", "knots", "plates", "scales", "crystal", "bark", "ivy", "weave",
                  "sand", "snow")


def _hash01(*v):
    """A repeatable value in 0..1 for integers v (no random module: the same texture on every machine)"""
    h = 0x9E3779B1
    for x in v:
        h = ((h ^ (x & 0xFFFFFFFF)) * 0x85EBCA6B) & 0xFFFFFFFF
        h ^= h >> 13
        h = (h * 0xC2B2AE35) & 0xFFFFFFFF
        h ^= h >> 16
    return h / 0xFFFFFFFF


_LATTICES = {}


def _lattice(cells, cells_y, seed):
    """A lattice's values, _hash01(i, j, seed) at each of its points ([i][j]): worked out once a run, as a texture asks
    for each of them thousands of times"""
    key = (cells, cells_y, seed)
    if key not in _LATTICES:
        _LATTICES[key] = [[_hash01(i, j, seed) for j in range(cells_y)] for i in range(cells)]
    return _LATTICES[key]


def _value_noise(x, y, cells, seed, size, cells_y=None):
    """Smooth noise (0..1) at pixel (x, y), on a lattice of `cells` x `cells` (`cells_y` down, if given: stretched)
    that wraps at `size` pixels"""
    import math  # noqa: E402

    cy = cells if cells_y is None else cells_y
    fx, fy = x * cells / size, y * cy / size
    x0, y0 = math.floor(fx), math.floor(fy)
    tx, ty = fx - x0, fy - y0
    tx, ty = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
    lattice = _LATTICES.get((cells, cy, seed)) or _lattice(cells, cy, seed)
    left, right, j0, j1 = lattice[x0 % cells], lattice[(x0 + 1) % cells], y0 % cy, (y0 + 1) % cy
    top = left[j0] + (right[j0] - left[j0]) * tx
    bottom = left[j1] + (right[j1] - left[j1]) * tx
    return top + (bottom - top) * ty


def _fbm(x, y, seed, size, octaves=((4, 1.0), (8, 0.5), (16, 0.25))):
    """Noise of several sizes, 0..1"""
    total, out = sum(w for _, w in octaves), 0
    for k, (c, w) in enumerate(octaves):
        out += w * _value_noise(x, y, c, seed + k * 101, size)
    return out / total


def _cells(x, y, cells, seed, size):
    """(nearest, second nearest) distance in pixels from (x, y) to the points of a wrapping grid of `cells` x `cells`
    cells, one point in each (Worley's): their difference is small along the cells' edges (cracks), the nearest small
    at the points (pits)"""
    import math  # noqa: E402

    step = size / cells
    ci, cj = int(x // step), int(y // step)
    across, down = _lattice(cells, cells, seed), _lattice(cells, cells, seed + 7)
    d1 = d2 = 1e9
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            i, j = ci + di, cj + dj
            px = (i + across[i % cells][j % cells]) * step
            py = (j + down[i % cells][j % cells]) * step
            d = math.hypot(x - px, y - py)
            if d < d1:
                d1, d2 = d, d1
            elif d < d2:
                d2 = d
    return d1, d2


def _ridge(v, width):
    """1 on a line where v is 0, falling to 0 at `width` either side"""
    return max(0.0, 1.0 - abs(v) / width)


_TILED = {}
_GROUNDS = {}  # size: every pixel's _fbm(x, y, 11, size), row by row (the noise most still textures start from)


def tiled_texture(kind, size=TILED_SIZE):
    """A still texture's pixels (its list made once a run: tiled_pixels)"""
    if (kind, size) not in _TILED:
        _TILED[(kind, size)] = tiled_pixels(kind, size)
    return list(_TILED[(kind, size)])


def tiled_pixels(kind, size=TILED_SIZE):
    """A still texture's pixels (0-255 intensity, row by row from the top), one of TILED_TEXTURES:
    - "rock": cracked stone, a net of deep cracks over a mottled face, a few pits;
    - "strata": layered rock, uneven bands along it, split by cracks running down;
    - "roots": damp stone with roots hanging down it, raised (light along their middles, dark at their edges);
    - "sinew": fibres running down it, knotted, a dark vein or two between them (living, or once living);
    - "bone": pale, porous: small dark pits, fine cracks;
    - "mire": wet blotches and dark puddles, a few bubbles' rings;
    - "masonry": old dressed stone, blocks laid in uneven courses, their joints deep, their edges worn away, cracks
      through some and dark stains run down from the joints;
    - "glyphs": worn stone carved with rows of strange signs (eyes, spirals, a hand, crossed and jagged runes), each cut
      dark with its lit lip above, between two carved bands;
    - "tiles": a floor of square flagstones, two by two, each its own shade, their grout lines dark, a crack in some;
    - "planks": boards along it, four deep, each its own shade, their ends staggered, the gaps between them dark, the
      grain running along each and a knot here and there;
    - "grass": a lawn seen from above: clumps light and dark, blades in short streaks, a few bright tips;
    - "bricks": small, neat, eight courses of them; "cobbles": round stones set close; "hexes": six-sided flagstones;
    - "mosaic": little stones with a sun of eight rays laid in them; "knots": two ribbons plaited in carved bands;
    - "plates": iron, riveted at the corners; "scales": a dragon's, row over row; "crystal": faces cut at every angle;
    - "bark": a trunk's furrows, down it; "ivy": leaves over stone; "weave": matting, over and under;
    - "sand": ripples the wind left; "snow": soft drifts with a glint in them"""
    import math  # noqa: E402

    out = []
    # (the noise n most kinds start from, worked out once a run for all of them; the rest go without it)
    if kind not in ("sinew", "mire", "planks", "grass", "snow") and size not in _GROUNDS:
        _GROUNDS[size] = [_fbm(x, y, 11, size) for y in range(size) for x in range(size)]
    ground = _GROUNDS.get(size)
    for y in range(size):
        for x in range(size):
            n = ground[y * size + x] if ground else None
            if kind == "rock":
                wx = x + 8 * (_fbm(x, y, 31, size) - 0.5) * 2
                wy = y + 8 * (_fbm(x, y, 37, size) - 0.5) * 2
                d1, d2 = _cells(wx % size, wy % size, 4, 3, size)
                there = min(1.0, max(0.0, (_value_noise(x, y, 4, 7, size) - 0.28) * 5))  # Some edges sealed over
                crack = _ridge(d2 - d1, 1.2 + 1.4 * _value_noise(x, y, 8, 5, size)) * there
                fine = _ridge(_value_noise(x, y, 16, 9, size) - 0.5, 0.035)
                pit = 1.0 if d1 < 1.4 and _hash01(int(wx // 13), int(wy // 13), 4) > 0.6 else 0.0
                v = 0.80 + 0.34 * (n - 0.5) - 0.62 * crack - 0.16 * fine - 0.35 * pit
            elif kind == "strata":
                warp = 9 * (_fbm(x, y, 41, size) - 0.5)
                streak = _value_noise(x, y + warp, 2, 42, size, 16)  # Thin layers of their own shades, along it
                layer = (y + warp) * 4 / size + 0.6 * _value_noise(x, y, 1, 44, size, 4)  # Four seams, uneven
                b = int(math.floor(layer)) % 4
                seam = _ridge(layer - math.floor(layer) - 0.5, 0.045)
                crack = 0.0
                if _hash01(b, 43) > 0.6:  # A layer split here and there, the split fading along it
                    cx = _hash01(b, 45) * size + 6.0 * (_value_noise(x, y, 4, 47, size, 8) - 0.5)
                    dx = (x - cx + size / 2) % size - size / 2
                    crack = _ridge(dx, 0.9) * min(1.0, max(0.0, (_value_noise(x, y, 2, 49, size, 8) - 0.3) * 4))
                v = 0.74 + 0.26 * (streak - 0.5) + 0.16 * (n - 0.5) - 0.50 * seam - 0.45 * crack
            elif kind == "roots":
                v = 0.80 + 0.22 * (n - 0.5)
                for k, (x0, amp, waves, width) in enumerate(((8, 4.0, 1, 3.0), (25, 5.0, 2, 2.2), (43, 3.5, 1, 3.4),
                                                            (55, 2.0, 3, 1.2), (34, 2.5, 2, 1.0))):
                    w = width * (0.7 + 0.6 * _value_noise(x, y, 2, 56 + k, size, 4))
                    cx = x0 + amp * math.sin(2 * math.pi * waves * y / size + k * 1.9) + \
                        3.0 * (_value_noise(x, y, 2, 50 + k, size, 8) - 0.5)
                    dx = (x - cx + size / 2) % size - size / 2
                    t = dx / w
                    if abs(t) < 1.0:
                        # A root, round: dark, lit along its left, a bark's knots down it
                        v = 0.38 + 0.26 * max(0.0, 1.0 - abs(t + 0.35) / 0.6) \
                            - 0.10 * _value_noise(x, y, 4, 60 + k, size, 32)
                    elif abs(t) < 1.6:
                        v = min(v, 0.55 + 0.4 * (abs(t) - 1.0))  # Its shadow on the stone
            elif kind == "sinew":
                fibre = 0.6 * _value_noise(x, y, 32, 71, size, 4) + 0.4 * _value_noise(x, y, 16, 73, size, 2)
                knot = max(0.0, 1.0 - _cells(x, y, 3, 89, size)[0] / 6.0)
                v = 0.72 + 0.42 * (fibre - 0.5) + 0.20 * knot
                for k, (x0, amp, waves) in enumerate(((12, 9.0, 1), (40, 7.0, 2), (52, 4.0, 1))):
                    cx = x0 + amp * math.sin(2 * math.pi * waves * y / size + k * 2.3) + \
                        4.0 * (_value_noise(x, y, 2, 85 + k, size, 8) - 0.5)
                    dx = (x - cx + size / 2) % size - size / 2
                    v -= 0.45 * _ridge(dx, 1.3 + 0.5 * _value_noise(x, y, 1, 91 + k, size, 4))  # A dark vein
            elif kind == "bone":
                d1, d2 = _cells(x, y, 8, 97, size)
                pore = max(0.0, 1.0 - d1 / (1.3 + 1.3 * _hash01(int(x // 8), int(y // 8), 98)))
                crack = _ridge(_value_noise(x, y, 8, 101, size) - 0.5, 0.025)
                v = 0.90 + 0.14 * (n - 0.5) - 0.50 * pore - 0.30 * crack
            elif kind == "mire":
                blot = _fbm(x, y, 107, size, ((4, 1.0), (8, 0.6), (16, 0.3)))
                d1, _ = _cells(x, y, 4, 109, size)
                ring = _ridge(d1 - 3.0, 0.8) if _hash01(int(x // 16), int(y // 16), 110) > 0.5 else 0.0
                puddle = 1.0 if blot < 0.40 else 0.0
                v = 0.70 + 0.40 * (blot - 0.5) - 0.30 * puddle + 0.25 * ring
            elif kind == "masonry":
                v = _masonry(x, y, n, size)
            elif kind == "glyphs":
                v = _glyphs(x, y, n, size)
            elif kind == "tiles":
                half = size // 2
                tx, ty, gx, gy = x // half, y // half, x % half, y % half
                edge = min(gx, gy, half - 1 - gx, half - 1 - gy)
                grout = 1.0 if edge < 1 else (0.4 if edge < 2 else 0.0)
                cracked = 1.0 if _hash01(tx, ty, 139) > 0.55 else 0.0
                crack = _ridge(_value_noise(x, y, 4, 137 + tx + 2 * ty, size) - 0.5, 0.035) * cracked
                v = 0.84 + 0.10 * (_hash01(tx, ty, 131) - 0.5) + 0.16 * (n - 0.5) - 0.55 * grout - 0.35 * crack
            elif kind == "planks":
                board = size // 4
                row, gy = y // board, y % board
                gx = (x - int(_hash01(row, 151) * size)) % size
                grain = _value_noise(x, y, 2, 153 + row, size, 32)
                gap = 1.0 if gy == 0 else (0.35 if gy == board - 1 else 0.0)
                knot = max(0.0, 1.0 - _cells(x, y, 2, 157 + row, size)[0] / 2.5) if _hash01(row, 159) > 0.5 else 0.0
                v = 0.80 + 0.24 * (grain - 0.5) + 0.10 * (_hash01(row, 161) - 0.5) - 0.55 * gap - \
                    0.50 * (1.0 if gx < 1 else 0.0) - 0.30 * knot
            elif kind == "grass":
                clump = _fbm(x, y, 167, size, ((8, 1.0), (16, 0.6), (32, 0.4)))
                blade = _value_noise(x, y, 32, 171, size, 8)
                tip = 1.0 if _hash01(x, y, 173) > 0.93 else 0.0
                v = 0.74 + 0.40 * (clump - 0.5) + 0.20 * (blade - 0.5) + 0.18 * tip
            elif kind in _MORE:
                v = _MORE[kind](x, y, n, size)
            else:
                raise ValueError(f"no still texture {kind!r}: one of {', '.join(TILED_TEXTURES)}")
            out.append(max(0, min(255, int(round(255 * v)))))
    return out


# The rest of the still textures, each a function of a pixel (x, y), the ground's noise there and the size, all of them
# wrapping at it: neat or natural, plain enough to be a whole room's


def _bevel(edge, deep, wide):
    """A raised face's shade `edge` pixels in from its rim: the gap round it dark, its rim rounding up over `wide`"""
    return -deep if edge < 0.8 else -deep * 0.5 * max(0.0, 1.0 - (edge - 0.8) / wide)


def _bricks(x, y, n, size):
    row = y // 8
    bx = (x + 8 * (row % 2)) % size
    brick, gx, gy = bx // 16, bx % 16, y % 8
    v = 0.82 + 0.20 * (_hash01(brick, row, 211) - 0.5) + 0.22 * (n - 0.5) + _bevel(min(gx, 15 - gx, gy, 7 - gy), 0.42, 1.4)
    if gy == 1 and 1 <= gx <= 14:
        v += 0.10  # Its top edge, lit
    return v - 0.12 * (_hash01(x, y, 213) > 0.94)


def _cobbles(x, y, n, size):
    d1, d2 = _cells(x, y, 6, 217, size)
    gap = max(0.0, 1.0 - (d2 - d1) / 2.4)
    dome = max(0.0, 1.0 - d1 / 8.0)  # Each stone round, highest in its middle
    return 0.62 + 0.36 * dome + 0.20 * (n - 0.5) - 0.44 * gap


def _weave(x, y, n, size):
    # Matting: strips over and under each other, two pixels of shadow where one goes under
    across = ((x // 8) + (y // 8)) % 2
    along, over = (x % 8, y % 8) if across else (y % 8, x % 8)
    round_ = 1.0 - abs(over - 3.5) / 4.0
    dip = 1.0 if along in (0, 7) else (0.4 if along in (1, 6) else 0.0)
    fibre = _hash01(x if across else x // 3, y // 3 if across else y, 223)
    return 0.62 + 0.30 * round_ - 0.30 * dip + 0.10 * (fibre - 0.5) + 0.10 * (n - 0.5)


def _scales(x, y, n, size):
    import math  # noqa: E402

    # A dragon's: rows of round-ended scales, each row laid over the next one down
    v = 0.40
    for k in (0, 1):  # (the row that begins here, then the end of the one over it)
        row = y // 8 - k
        cx = 8 * (row % 2)
        dx, dy = (x + cx) % 16 - 7.5, y - 8 * row
        rim = 8.2 - math.hypot(dx, max(0.0, dy - 6.5))
        if rim > 0:
            v = 0.52 + 0.030 * dy + 0.12 * (_hash01((x + cx) % size // 16, row % (size // 8), 227) - 0.5)
            v += -0.30 if rim < 1.0 else 0.14 if rim < 2.2 and dy > 7 else 0.0
            v += 0.10 * _ridge(dx + 0.5, 1.4)  # A keel down it
    return v + 0.10 * (n - 0.5)


def _crystal(x, y, n, size):
    # Faces cut at every angle: each its own shade, a bright line where two meet
    step, near_ = size / 5, []
    ci, cj = int(x // step), int(y // step)
    ways = [_lattice(5, 5, seed) for seed in (229, 231, 233, 235, 237)]
    for i in range(ci - 2, ci + 3):
        for j in range(cj - 2, cj + 3):
            dx = x - (i + 0.15 + 0.7 * ways[0][i % 5][j % 5]) * step
            dy = y - (j + 0.15 + 0.7 * ways[1][i % 5][j % 5]) * step
            near_.append((abs(dx) * 0.9 + abs(dy), i % 5, j % 5, dx, dy))
    near_.sort()
    (d1, i, j, dx, dy), d2 = near_[0], near_[1][0]
    slope = (ways[2][i][j] - 0.5) * dx + (ways[3][i][j] - 0.5) * dy
    return 0.56 + 0.34 * ways[4][i][j] + 0.018 * slope + 0.30 * max(0.0, 1.0 - (d2 - d1) / 1.6) + 0.06 * (n - 0.5)


def _mosaic(x, y, n, size):
    import math  # noqa: E402

    # Little stones, a sun of eight rays laid in them, darker between
    tx, ty = x // 4, y // 4
    cx, cy = 4 * tx + 1.5 - size / 2 + 0.5, 4 * ty + 1.5 - size / 2 + 0.5
    r, a = math.hypot(cx, cy), math.atan2(cy, cx)
    ray = 22 + 7 * math.cos(8 * a)
    light = r < 6 or 9 < r < ray
    edge = r > 28 and max(abs(cx), abs(cy)) > 27
    v = (0.90 if light else 0.46 if edge else 0.66) + 0.16 * (_hash01(tx, ty, 239) - 0.5) + 0.08 * (n - 0.5)
    return v - (0.26 if x % 4 == 3 or y % 4 == 3 else 0.0)


def _sand(x, y, n, size):
    import math  # noqa: E402

    # Ripples the wind left, lit on one side
    warp = 7.0 * (_value_noise(x, y, 2, 241, size) - 0.5) + 3.0 * (_value_noise(x, y, 4, 243, size) - 0.5)
    t = ((y + warp) * 6 / size) % 1.0
    ripple = math.sin(2 * math.pi * t) + 0.35 * math.sin(4 * math.pi * t)
    return 0.80 + 0.10 * ripple + 0.12 * (n - 0.5) + 0.08 * (_hash01(x, y, 247) - 0.5)


def _plates(x, y, n, size):
    import math  # noqa: E402

    # Iron: plates riveted at their corners, scratched and stained
    half = size // 2
    gx, gy, k = x % half, y % half, x // half + 2 * (y // half)
    edge = min(gx, gy, half - 1 - gx, half - 1 - gy)
    v = 0.74 + 0.08 * (_hash01(k, 251) - 0.5) + 0.18 * (n - 0.5) + _bevel(edge, 0.45, 1.8)
    v += 0.10 * (_value_noise(x, y, 2, 253 + k, size, 32) - 0.5)
    rx, ry = min(gx, half - 1 - gx) - 5, min(gy, half - 1 - gy) - 5
    d = math.hypot(rx, ry)
    if d < 2.6:
        v = 0.94 if gx % half < half / 2 and rx + ry < 0 else 0.80 if rx + ry < 1 else 0.58
    elif d < 3.6:
        v -= 0.22
    return v


def _bark(x, y, n, size):
    import math  # noqa: E402

    # A trunk's: long plates between deep furrows that wander down it, split across here and there
    wx = x + 9 * (_value_noise(x, y, 2, 257, size, 4) - 0.5) + 3 * (_value_noise(x, y, 8, 259, size, 8) - 0.5)
    t = (wx % size) * 7 / size
    plate, off = int(t) % 7, abs(t - math.floor(t) - 0.5) * 2  # (0 in the middle of a plate, 1 in the furrow)
    furrow = max(0.0, (off - 0.62) / 0.38)
    fine = _value_noise(wx, y, 32, 263, size, 6)
    across = (y + 23 * plate + 5 * (_value_noise(x, y, 8, 265, size) - 0.5)) % (size / 2)
    split = _ridge(across - 9, 1.3) * (1.0 - furrow) * (_hash01(plate, 267) > 0.3)
    return 0.84 - 0.56 * furrow + 0.30 * (fine - 0.5) - 0.34 * split + 0.12 * (n - 0.5) + \
        0.10 * (_hash01(plate, 269) - 0.5)


def _hexes(x, y, n, size):
    import math  # noqa: E402

    # Six-sided flagstones: the nearest two of their middles, on a staggered grid (4 across, 4 down)
    dx, dy, near_ = size / 4, size / 4, []
    for j in range(-1, 5):
        for i in range(-1, 5):
            px, py = (i + 0.5 * (j % 2) + 0.25) * dx, (j + 0.5) * dy
            near_.append((math.hypot(x - px, (y - py) * 1.02), i % 4, j % 4))
    near_.sort()
    edge = near_[1][0] - near_[0][0]
    v = 0.82 + 0.18 * (_hash01(near_[0][1], near_[0][2], 269) - 0.5) + 0.20 * (n - 0.5)
    return v + _bevel(edge / 1.6, 0.48, 1.2)


_LEAVES = []  # [(its middle x, y, half its length, the way it points: cos, sin, its shade)], in the order they're laid


def _ivy(x, y, n, size):
    import math  # noqa: E402

    # Leaves over stone: each a heart, a pale vein down it, the ones laid last over the rest
    if not _LEAVES:
        for k in range(60):
            turn = math.pi * (0.5 + 0.9 * (_hash01(k, 277) - 0.5))
            _LEAVES.append((_hash01(k, 271), _hash01(k, 273), 4.0 + 2.8 * _hash01(k, 275), math.cos(turn), math.sin(turn),
                            0.24 * _hash01(k, 279)))
    for lx, ly, r, c, s, shade in reversed(_LEAVES):
        dx, dy = (x - lx * size + size / 2) % size - size / 2, (y - ly * size + size / 2) % size - size / 2
        if abs(dx) > 7 or abs(dy) > 7:
            continue
        t, off = (dx * c + dy * s) / r, abs(dy * c - dx * s)
        wide = 0.86 * r * max(0.0, 1.0 - t * t) ** 0.5 * (1.0 - 0.45 * t)
        if off < wide:
            return 0.66 + shade - 0.014 * dy - (0.30 if wide - off < 0.9 else 0.0) + (0.12 if off < 0.6 else 0.0)
    return 0.44 + 0.24 * (n - 0.5)


def _knots(x, y, n, size):
    import math  # noqa: E402

    # Two ribbons plaited along it, carved, between plain borders
    band = y % 32 - 15.5
    v = 0.86 + 0.16 * (n - 0.5)
    if abs(band) > 13.5:
        return v - (0.40 if abs(band) < 14.6 else 0.0)
    a = 2 * math.pi * x / 32
    ways = [(9.0 * math.sin(a), math.cos(a)), (-9.0 * math.sin(a), -math.cos(a))]
    # (which goes over the other changes at each crossing)
    order = ways if (x % 32) // 8 in (0, 3) else ways[::-1]
    v -= 0.26
    for cy, slope in order:
        d = abs(band - cy) / math.sqrt(1.0 + (9.0 * slope * 2 * math.pi / 32) ** 2)
        if d < 4.4:
            v = 0.34 if d > 3.4 else 0.90 - 0.05 * d + 0.14 * (n - 0.5) - (0.18 if d < 0.7 else 0.0)
    return v


def _snow(x, y, n, size):
    # Drifts, soft, and a glint here and there
    drift = _fbm(x, y, 281, size, ((2, 1.0), (4, 0.6), (8, 0.25)))
    return 0.86 + 0.22 * (drift - 0.5) + 0.05 * (_hash01(x, y, 283) - 0.5) + (0.12 if _hash01(x, y, 285) > 0.985 else 0.0)


_MORE = {"bricks": _bricks, "cobbles": _cobbles, "hexes": _hexes, "mosaic": _mosaic, "knots": _knots, "plates": _plates,
         "scales": _scales, "crystal": _crystal, "bark": _bark, "ivy": _ivy, "weave": _weave, "sand": _sand, "snow": _snow}


# Masonry's courses (their tops, in pixels down the texture, and each course's blocks' widths along it): uneven, as
# old walls are, every course ending where the texture wraps
_COURSES = ((0, (22, 18, 24)), (17, (14, 26, 24)), (30, (30, 20, 14)), (46, (18, 24, 22)))


def _masonry(x, y, n, size):
    import math  # noqa: E402

    # The courses' joints wander a little, as old stone settles
    yw = y + 1.6 * (_value_noise(x, y, 4, 119, size, 2) - 0.5) * 2
    tops = [top for top, _ in _COURSES] + [size]
    course = max(k for k in range(len(_COURSES)) if tops[k] <= yw % size) if yw >= 0 else len(_COURSES) - 1
    yy = yw % size
    top, bottom = tops[course], tops[course + 1]
    widths = _COURSES[course][1]
    shift = (course * 11) % size  # The joints staggered from course to course
    xs = (x - shift + 1.2 * (_value_noise(x, y, 8, 120, size) - 0.5) * 2) % size
    left, block = 0, len(widths) - 1
    for k, w in enumerate(widths):
        if left <= xs < left + w:
            block = k
            break
        left += w
    right = left + widths[block]
    seed = course * 7 + block
    wear = 0.7 + 1.6 * _value_noise(x, y, 8, 121, size) ** 2  # The joint, worn wider in places
    edge = min(xs - left, right - xs, yy - top, bottom - yy)
    face = _fbm(x, y, 125 + seed, size, ((8, 1.0), (16, 0.6), (32, 0.3)))
    v = 0.86 + 0.14 * (_hash01(seed, 123) - 0.5) + 0.30 * (face - 0.5) + 0.12 * (n - 0.5)  # Each its own shade
    if _hash01(seed, 141) > 0.85:
        v -= 0.16  # A block gone dark with age
    if edge < wear:
        v = 0.26 + 0.40 * (edge / wear) ** 0.7  # The joint, deep, its edges rounded off
    else:
        if _hash01(seed, 127) > 0.55:  # A crack through this block, wandering
            cx = left + widths[block] * (0.25 + 0.5 * _hash01(seed, 129))
            dx = xs - cx - (yy - top) * (_hash01(seed, 131) - 0.5) * 1.6 \
                - 2.2 * (_value_noise(x, y, 8, 133, size) - 0.5)
            v -= 0.40 * _ridge(dx, 0.8)
        pit = _cells(x, y, 8, 143, size)[0]
        if pit < 1.1 and _hash01(int(x // 8), int(y // 8), 145) > 0.55:
            v -= 0.25  # A pit worn into its face
        # A chip out of a corner here and there
        corner = math.hypot(min(xs - left, right - xs), min(yy - top, bottom - yy))
        if corner < 4.5 and _hash01(seed, 139) > 0.45:
            v = min(v, 0.40 + 0.08 * corner)
    # A stain run down from a joint here and there, wide and soft, fading as it goes
    stain = _value_noise(x, 0, 6, 137, size, 1)
    if stain > 0.6:
        v -= 0.30 * (stain - 0.6) / 0.4 * max(0.0, 1.0 - (yy - top) / max(1, bottom - top))
    return v


# The glyphs: each a few strokes on a 6 x 6 grid in its cell (24 pixels across), ((x0, y0), (x1, y1)) each, or a
# ring ("o", x, y, r), or the eye ("eye",), or the crescent ("moon",)
_SIGNS = (
    ("eye",),
    (((0.5, 6), (0.5, 2)), ((2, 6), (2, 0.5)), ((3.5, 6), (3.5, 0)), ((5, 6), (5, 1)), ((0.5, 6), (5.5, 6)),
     ((5.5, 6), (6, 4))),  # A hand, raised
    (("o", 3, 3, 2.6), ("o", 3, 3, 1.0), ((3, 0), (3, 0.6)), ((3, 5.4), (3, 6)), ((0, 3), (0.6, 3)),
     ((5.4, 3), (6, 3))),  # A ringed sun
    ("moon",),
)


def _seg_dist(px, py, ax, ay, bx, by):
    import math  # noqa: E402

    dx, dy = bx - ax, by - ay
    t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def _sign_dist(sign, gx, gy):
    """How far (in grid units) the point (gx, gy) of a glyph's cell is from its strokes"""
    import math  # noqa: E402

    if sign == ("eye",):
        # An almond, its round pupil, and lashes under it
        lid = abs(gy - 3) - 1.9 * max(0.0, 1.0 - ((gx - 3) / 3.0) ** 2) ** 0.5
        pupil = abs(math.hypot(gx - 3, gy - 3) - 0.85)
        tears = min(_seg_dist(gx, gy, lx, 4.9, lx + 0.1 * (lx - 3), 6) for lx in (1.8, 3.0, 4.2))
        return min(abs(lid), pupil, tears)
    if sign == ("moon",):
        # A crescent: one ring's edge, cut by another's, and a grim mouth in it
        outer = math.hypot(gx - 3, gy - 3) - 2.8
        inner = math.hypot(gx - 4.3, gy - 2.4) - 2.4
        shape = max(outer, -inner)
        return min(abs(shape), _seg_dist(gx, gy, 0.9, 3.6, 2.0, 4.3) if inner > 0 else 9.0)
    best = 9.0
    for stroke in sign:
        if stroke[0] == "o":
            _, cx, cy, r = stroke
            best = min(best, abs(math.hypot(gx - cx, gy - cy) - r))
        else:
            (ax, ay), (bx, by) = stroke
            best = min(best, _seg_dist(gx, gy, ax, ay, bx, by))
    return best


def _glyphs(x, y, n, size):
    # Two bands carved across it (rows 0-3 and 32-35, a groove each side) and between them a row of signs, two to a
    # row, the four all different; worn: the cuts shallower and broken where the stone has weathered
    weather = _value_noise(x, y, 8, 159, size)
    v = 0.80 + 0.26 * (n - 0.5) + 0.12 * (_value_noise(x, y, 16, 151, size) - 0.5)
    crack = _ridge(_value_noise(x, y, 4, 161, size) - 0.5, 0.03)
    band = y % 32
    if band < 4:
        groove = min(abs(band - 0.5), abs(band - 3.5))
        v = 0.70 + 0.14 * (n - 0.5) - (0.30 if groove < 0.7 and weather < 0.8 else 0.0)
        return v - 0.3 * crack
    row, col = y // 32, x // 32
    sign = _SIGNS[(row * 2 + col) % len(_SIGNS)]
    gx = (x % 32 - 4 + 1.0 * (_value_noise(x, y, 8, 163, size) - 0.5)) * 6 / 24.0
    gy = (band - 6 + 1.0 * (_value_noise(x, y, 8, 165, size) - 0.5)) * 6 / 24.0
    if -0.6 <= gx <= 6.6 and -0.6 <= gy <= 6.6:
        d = _sign_dist(sign, gx, gy)
        worn = 0.26 + 0.16 * weather  # Its cut, wider where it's worn
        deep = 0.24 if weather < 0.72 else 0.50  # And all but gone where it's weathered most
        if d < worn:
            v = deep + 0.22 * d / worn
        elif d < worn + 0.35 and _sign_dist(sign, gx, gy + 0.3) < d:
            v += 0.14  # Its lip catching the light, above the cut
    return v - 0.35 * crack


def tiled_mean(kind):
    """A still texture's mean brightness (0-1): its faces' colours are brightened by its inverse, so a part keeps its
    colour on average once textured"""
    pixels = tiled_texture(kind)
    return sum(p >> 4 for p in pixels) / (15.0 * len(pixels))  # (as I4 has them)


# ---------------------------------------------------------------------------------------------------------------------
# The N64's texture formats, for imported models (tools/modelkit.py's imported materials): pixels, row by row from the
# top, each (r, g, b, a) of 0-255, encoded as the RDP reads them, with the checks the game's texture loads need

# name: (the gbi's format, its size, bits a texel)
FORMATS = {
    "RGBA16": ("G_IM_FMT_RGBA", "G_IM_SIZ_16b", 16),  # 5 bits a colour, 1 of alpha (on or off)
    "RGBA32": ("G_IM_FMT_RGBA", "G_IM_SIZ_32b", 32),  # 8 bits each: the most colour, a quarter the texels
    "CI4": ("G_IM_FMT_CI", "G_IM_SIZ_4b", 4),  # 16 colours of a palette (RGBA16)
    "CI8": ("G_IM_FMT_CI", "G_IM_SIZ_8b", 8),  # 256 colours of a palette (RGBA16)
    "I4": ("G_IM_FMT_I", "G_IM_SIZ_4b", 4),  # grey, 16 levels
    "I8": ("G_IM_FMT_I", "G_IM_SIZ_8b", 8),  # grey, 256 levels
    "IA4": ("G_IM_FMT_IA", "G_IM_SIZ_4b", 4),  # grey in 3 bits and alpha in 1
    "IA8": ("G_IM_FMT_IA", "G_IM_SIZ_8b", 8),  # grey in 4 bits and alpha in 4
    "IA16": ("G_IM_FMT_IA", "G_IM_SIZ_16b", 16),  # grey in 8 bits and alpha in 8
}
TMEM = 4096  # Bytes of texture memory: one load at most, half of it with a palette (the palette takes the other half)
TMEM_PALETTED = 2048
PALETTE_SIZE = {"CI4": 16, "CI8": 256}


def texture_bytes(fmt, width, height):
    return width * height * FORMATS[fmt][2] // 8


def check_texture(fmt, width, height, what):
    """Raises ValueError (naming `what`) unless the game can load a `width`x`height` texture of `fmt` in one load and
    wrap or mirror it: each side a power of two from 4 to 1024, a row at least 8 bytes (a TMEM word), and the whole
    within TMEM (4 KB; 2 KB with a palette)"""
    if fmt not in FORMATS:
        raise ValueError(f"{what}: no texture format {fmt!r}: one of {', '.join(FORMATS)}")
    bits = FORMATS[fmt][2]
    for side, size in (("width", width), ("height", height)):
        if size < 1 or size & (size - 1) or size > 1024:
            raise ValueError(f"{what}: its {side} is {size}: a texture's sides are powers of two (4 to 1024), which "
                             "the game wraps and loads exactly (resize it)")
    if width * bits < 64:
        raise ValueError(f"{what}: {width} texels across in {fmt} is less than a row of TMEM (8 bytes): make it "
                         f"{64 // bits} wide at least")
    room = TMEM_PALETTED if fmt in PALETTE_SIZE else TMEM
    size = texture_bytes(fmt, width, height)
    if size > room:
        raise ValueError(f"{what}: {width}x{height} in {fmt} is {size} bytes, past the {room} one load of texture "
                         f"memory holds{' with its palette' if fmt in PALETTE_SIZE else ''}: make it smaller, or give "
                         "it a smaller format (CI4 and I4 are 4 bits a texel), or split the faces it covers into "
                         "materials of their own")


def _grey(p):
    return (p[0] * 299 + p[1] * 587 + p[2] * 114 + 500) // 1000


def _rgba5551(p):
    return ((p[0] >> 3) << 11) | ((p[1] >> 3) << 6) | ((p[2] >> 3) << 1) | (1 if p[3] >= 128 else 0)


def is_grey(pixels, tolerance=6):
    return all(max(p[:3]) - min(p[:3]) <= tolerance for p in pixels)


def quantize(pixels, count):
    """At most `count` colours for `pixels` (median cut over their RGBA16 colours, weighted by how many texels have
    each): (palette [(r, g, b, a)], index of each pixel)"""
    weights = {}
    for p in pixels:
        c = _rgba5551(p)
        weights[c] = weights.get(c, 0) + 1

    def unpack(c):
        return ((c >> 11) & 31, (c >> 6) & 31, (c >> 1) & 31, c & 1)

    boxes = [list(weights)]
    while len(boxes) < count:
        # Split the box with the widest spread (of those with more than one colour) at its weighted median
        best, best_spread, axis = None, -1, 0
        for i, box in enumerate(boxes):
            if len(box) < 2:
                continue
            cols = [unpack(c) for c in box]
            for k in range(4):
                spread = (max(c[k] for c in cols) - min(c[k] for c in cols)) * (16 if k == 3 else 1)
                if spread > best_spread:
                    best, best_spread, axis = i, spread, k
        if best is None or best_spread <= 0:
            break
        box = sorted(boxes.pop(best), key=lambda c: unpack(c)[axis])
        total = sum(weights[c] for c in box)
        run, cut = 0, 1
        for j, c in enumerate(box[:-1]):
            run += weights[c]
            cut = j + 1
            if run * 2 >= total:
                break
        boxes += [box[:cut], box[cut:]]
    palette, lookup = [], {}
    for box in boxes:
        total = sum(weights[c] for c in box)
        avg = [sum(unpack(c)[k] * weights[c] for c in box) / total for k in range(4)]
        entry = (int(round(avg[0])) << 3 | int(round(avg[0])) >> 2, int(round(avg[1])) << 3 | int(round(avg[1])) >> 2,
                 int(round(avg[2])) << 3 | int(round(avg[2])) >> 2, 255 if avg[3] >= 0.5 else 0)
        for c in box:
            lookup[c] = len(palette)
        palette.append(entry)
    return palette, [lookup[_rgba5551(p)] for p in pixels]


def choose_format(pixels, width, height, alpha_used=False):
    """The format an imported texture gets when its description names none: the most faithful that fits in one load.
    Grey ones are I8 or I4 (IA8, IA4, or IA16 with soft alpha, when they have any); coloured ones CI4 when they have
    16 colours or fewer, else RGBA16 when it fits (2048 texels: CI8's limit too, and RGBA16 is as faithful), else CI4
    (quantized to 16); RGBA32 first for a small one with soft alpha. An I format's alpha is its brightness (the RDP
    reads an I texel as I, I, I, I), so a grey one on a cut-out or see-through material (`alpha_used`) is IA16, IA8
    or IA4 even when it's opaque: their alpha is the file's"""
    alphas = {p[3] for p in pixels}
    soft = any(0 < a < 255 for a in alphas)
    if is_grey(pixels):
        if alphas == {255} and not alpha_used:
            order = ["I8", "I4"]
        elif soft or alphas == {255}:
            order = ["IA16", "IA8", "IA4"]
        else:
            order = ["IA8", "IA4"]
    else:
        colours = len({_rgba5551(p) for p in pixels})
        order = []
        if soft:
            order.append("RGBA32")
        if colours <= 16:
            order.append("CI4")
        order += ["RGBA16", "CI4"]
    for fmt in order:
        try:
            check_texture(fmt, width, height, "")
            return fmt
        except ValueError:
            continue
    return order[-1]


def encode_texture(fmt, pixels, width, height):
    """(texel bytes, palette bytes or None) of `pixels` in `fmt`. A CI format's palette is RGBA16, its full 16 or
    256 entries (what the game's palette load reads), the image quantized to them if it has more colours"""
    bits = FORMATS[fmt][2]
    palette = None
    if fmt in PALETTE_SIZE:
        entries, values = quantize(pixels, PALETTE_SIZE[fmt])
        entries += [(0, 0, 0, 0)] * (PALETTE_SIZE[fmt] - len(entries))
        palette = b"".join(struct_pack16(_rgba5551(e)) for e in entries)
    elif fmt == "RGBA16":
        values = [_rgba5551(p) for p in pixels]
    elif fmt == "RGBA32":
        values = [(p[0] << 24) | (p[1] << 16) | (p[2] << 8) | p[3] for p in pixels]
    elif fmt == "I4":
        values = [_grey(p) >> 4 for p in pixels]
    elif fmt == "I8":
        values = [_grey(p) for p in pixels]
    elif fmt == "IA4":
        values = [((_grey(p) >> 5) << 1) | (1 if p[3] >= 128 else 0) for p in pixels]
    elif fmt == "IA8":
        values = [((_grey(p) >> 4) << 4) | (p[3] >> 4) for p in pixels]
    else:  # IA16
        values = [(_grey(p) << 8) | p[3] for p in pixels]
    out = bytearray()
    if bits == 4:
        for i in range(0, len(values), 2):
            out.append(((values[i] & 0xF) << 4) | (values[i + 1] & 0xF if i + 1 < len(values) else 0))
    else:
        for v in values:
            out += v.to_bytes(bits // 8, "big")
    return bytes(out), palette


def struct_pack16(v):
    return bytes(((v >> 8) & 0xFF, v & 0xFF))


def emit_bytes(name, data, storage="static ", comment=None):
    """Bytes as a u64 array (8-byte aligned, as the RDP loads textures and palettes), padded to a whole word"""
    data = bytes(data) + bytes((-len(data)) % 8)
    words = [f"0x{int.from_bytes(data[i:i + 8], 'big'):016X}" for i in range(0, len(data), 8)]
    lines = [", ".join(words[i:i + 4]) for i in range(0, len(words), 4)]
    head = f"// {comment}\n" if comment else ""
    return head + "{}u64 {}[] = {{\n    {},\n}};\n".format(storage, name, ",\n    ".join(lines))
