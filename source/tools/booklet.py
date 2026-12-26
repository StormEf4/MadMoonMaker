#!/usr/bin/env python3
"""
The player's manual as a booklet page: docs/guide/*.md (the source, read on GitHub as they are) turned into one
self-contained HTML page in the look of an N64 instruction booklet and a game magazine's strategy pages, shipped
beside the patcher (scripts/build.sh writes it into out/patcher/).

Everything on the page is the mod's own: the chapters' text, the pouch items' and blades' icons (each item module's
`icon_pixels()`, drawn by code), renders of the mod's own models (tools/preview_model.py's renderer, on the generated
display lists of src/), and drawings made here (the Controller, the buttons, Tatl, the day screens). Nothing is read
from a ROM, so the page can be published as freely as the patch: a model whose texture is lifted from the game is
never drawn (`PICTURES` names only the mod's own).

The Markdown says where the pictures go, with markers that GitHub doesn't show:
  <!-- manual: art NAME -->       the next block (a text picture) is drawn as the art NAME in the booklet
  <!-- manual: picture NAME -->   the entry it's in (or the heading after it) carries the render PICTURES[NAME]
  <!-- manual: item ITEM_MOD_X --> / <!-- manual: blade MOD_BLADE_X -->: the heading after it carries that icon
The other markers (docs/guide/README.md's list, tools/manualkit.py) are the manual check's and the kit's, and draw
nothing.

Usage: tools/booklet.py [out.html] [--no-renders]
"""

import argparse
import base64
import html
import importlib
import math
import re
import struct
import sys
import zlib
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
MOD = TOOLS.parent
GUIDE = MOD / "docs" / "guide"
sys.path.insert(0, str(TOOLS))
import preview_model as pm  # noqa: E402

CHAPTERS = ["README.md", "01-getting-started.md", "02-story.md", "03-items-and-powers.md", "04-pre-blessed.md",
            "05-post-blessed.md", "06-walkthrough.md", "07-secrets.md", "08-appendix.md"]

ACTORS = "src/overlays/actors/"
OBJECTS = "src/objects/"

# The renders a `picture` marker can name: a model file of the mod's own and its display lists (each "DL" or
# "DL@x,y,z,rx,ry,rz,s"), or a skeleton drawn in its rest pose ("skel": its file, and the look's row or None), and the
# camera. Only models whose textures are the mod's own. A part the game draws on a skeleton (the Moon's body is the
# game's own moon) is never drawn: a "ball" stands in for it, a plain sphere of the booklet's own (its middle, its
# radius in the model's units, its colour), seen as a dark silhouette.
PICTURES = {

}

KEY = (255, 0, 255)  # The renders' ground, made see-through


# ---------------------------------------------------------------------------------------------------------- Pictures

def png_data_uri(rows):
    """RGBA rows ([[(r, g, b, a), ...], ...]) as a PNG data URI"""
    h, w = len(rows), len(rows[0])
    raw = b"".join(b"\x00" + bytes(c for px in row for c in px) for row in rows)

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    return "data:image/png;base64," + base64.b64encode(png).decode()


def icon_uri(pixels):
    """A 32x32 icon's pixels (a flat list of RGBA) as a PNG"""
    return png_data_uri([[tuple(pixels[y * 32 + x]) for x in range(32)] for y in range(32)])


def module_icon(kind, key):
    """The icon a marker's item or blade has: its module's icon_pixels() (tools/item_<name>.py, tools/blade_<name>.py),
    or None when it has none of its own"""
    if kind == "item":
        mod = "item_" + key.removeprefix("ITEM_MOD_").lower()
    elif kind == "blade":
        mod = "blade_" + key.removeprefix("MOD_BLADE_").lower()
    else:
        return None
    if not (TOOLS / (mod + ".py")).exists():
        return None
    module = importlib.import_module(mod)
    return module.icon_pixels() if hasattr(module, "icon_pixels") else None


def expand(dls, text, depth=0):
    """A display list's text with the lists it calls (gsSPDisplayList) put in their place"""
    out = []
    for line in text.splitlines():
        m = re.match(r"\s*gsSPDisplayList\((\w+)\)", line)
        if m and m.group(1) in dls and depth < 6:
            out.append(expand(dls, dls[m.group(1)], depth + 1))
        else:
            out.append(line)
    return "\n".join(out)


def skeleton_items(spec):
    """A skeleton in its rest pose: each limb's display list where its joint is (its parents' places added up)"""
    text = (MOD / spec["skel"]).read_text()
    limbs = []
    for m in re.finditer(r"StandardLimb \w+ = \{ \{ (-?\d+), (-?\d+), (-?\d+) \}, (\w+), (\w+), (\w+) \};", text):
        x, y, z = (int(v) for v in m.groups()[:3])
        child, sibling = (None if v == "LIMB_DONE" else int(v) for v in m.groups()[3:5])
        limbs.append(((x, y, z), child, sibling, m.group(6)))
    sources = [MOD / spec["skel"]] + [MOD / p for p in spec.get("looks", [])]
    vtx, dls = {}, {}
    for src in sources:
        v, d = pm.parse(src)
        vtx.update(v)
        dls.update(d)
    look = None
    if spec.get("look") is not None:
        rows = re.search(r"LookDLs\[\d+\]\[\d+\] = \{(.*?)\n\};", text, re.S).group(1)
        rows = [r for r in re.findall(r"\{([^{}]*)\}", rows)]
        look = [n.strip() for n in rows[spec["look"]].split(",")][1:]
    items = []

    def walk(i, base):
        joint, child, sibling, dl = limbs[i]
        here = tuple(b + j for b, j in zip(base, joint))
        name = look[i] if look else dl
        if name in dls:
            tris = list(pm.tris_of(vtx, expand(dls, dls[name])))
            if tris:
                items.append((pm.place(*here), tris))
        if child is not None:
            walk(child, here)
        if sibling is not None:
            walk(sibling, base)

    walk(0, (0, 0, 0))
    return items


def ball_items(at, radius, colour, n=24):
    """A plain sphere of the booklet's own, lit (its vertices' colours its normals, as the mod's lit models' are)"""
    def vert(el, az):
        x, y, z = math.cos(el) * math.sin(az), math.sin(el), math.cos(el) * math.cos(az)
        return (int(x * radius), int(y * radius), int(z * radius), int(round(x * 120)) & 0xFF,
                int(round(y * 120)) & 0xFF, int(round(z * 120)) & 0xFF, 255, 0, 0)
    tris, prim = [], tuple(colour) + (255,)
    for i in range(n):
        e0, e1 = -math.pi / 2 + math.pi * i / n, -math.pi / 2 + math.pi * (i + 1) / n
        for j in range(2 * n):
            a0, a1 = math.pi * j / n, math.pi * (j + 1) / n
            q = [vert(e0, a0), vert(e0, a1), vert(e1, a1), vert(e1, a0)]
            tris += [(prim, [q[0], q[2], q[1]]), (prim, [q[0], q[3], q[2]])]
    return [(pm.place(*at), tris)]


def model_items(spec):
    vtx, dls = pm.parse(MOD / spec["model"])
    items = []
    for d in spec["dls"]:
        name, _, params = d.partition("@")
        vals = [float(x) for x in params.split(",")] if params else []
        items.append((pm.place(*vals), list(pm.tris_of(vtx, expand(dls, dls[name])))))
    return items


def render_picture(name):
    """PICTURES[name], drawn twice the size and halved (smooth edges), its ground see-through"""
    spec = PICTURES[name]
    size = 320 if "skel" in spec else 240  # A standing figure is thin: more pixels to stand tall in
    pm._LIT["mode"] = True
    items = skeleton_items(spec) if "skel" in spec else model_items(spec)
    if spec.get("ball"):
        items += ball_items(*spec["ball"])
    if spec.get("roll"):
        r = pm.rot("z", spec["roll"])
        items = [(pm.mat_mul(r, m), t) for m, t in items]
    big = pm.render(items, size * 2, spec.get("yaw", 30), spec.get("pitch", 15), spec.get("zoom", 1.0), bg=KEY)
    rows = []
    for y in range(size):
        row = []
        for x in range(size):
            px = [big[2 * y + dy][2 * x + dx] for dy in (0, 1) for dx in (0, 1)]
            solid = [p for p in px if tuple(int(c) for c in p[:3]) != KEY]
            if not solid:
                row.append((0, 0, 0, 0))
                continue
            row.append(tuple(max(0, min(255, int(sum(p[c] for p in solid) / len(solid)))) for c in range(3))
                       + (int(255 * len(solid) / 4),))
        rows.append(row)
    # Cut to what's drawn, so a tall figure stands tall
    ys = [y for y in range(size) if any(p[3] for p in rows[y])]
    xs = [x for x in range(size) if any(rows[y][x][3] for y in ys)]
    y0, y1, x0, x1 = max(ys[0] - 3, 0), min(ys[-1] + 4, size), max(xs[0] - 3, 0), min(xs[-1] + 4, size)
    return png_data_uri([r[x0:x1] for r in rows[y0:y1]])


# ------------------------------------------------------------------------------------------------------- Drawn art

BTN = {"A": ("#2f5fd0", "#fff"), "B": ("#2b9a48", "#fff"), "START": ("#d3262e", "#fff"), "Z": ("#55565c", "#fff"),
       "L": ("#55565c", "#fff"), "R": ("#55565c", "#fff"), "C": ("#f2c41a", "#3a2a00")}
ARROW = {"▲": "▲", "▼": "▼", "◀": "◀", "▶": "▶"}


def key(label, kind=None):
    kind = kind or label
    return f'<b class="k k-{kind.lower()}">{label}</b>'


def cbtn(arrow):
    return f'<b class="k k-c" title="C">{arrow}</b>'


def pad(arrow):
    return f'<b class="k k-pad" title="+Control Pad">{arrow}</b>'


CONTROLLER = """<figure class="art controller"><svg viewBox="0 0 640 430" role="img"
aria-label="The N64 Controller, with each button labelled">
<defs><linearGradient id="shell" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#d9d9de"/>
<stop offset="1" stop-color="#a9a9b0"/></linearGradient>
<radialGradient id="stick" cx=".4" cy=".35" r=".7"><stop offset="0" stop-color="#8d8d94"/>
<stop offset="1" stop-color="#4a4a50"/></radialGradient></defs>
<path d="M120 110 C200 80 440 80 520 110 C565 125 575 180 560 230 C545 290 535 345 515 385 C502 410 452 410 445 382
C435 330 420 280 395 255 C375 242 362 248 358 270 C355 320 352 360 342 395 C330 422 290 422 278 395 C268 360 265 320
262 270 C258 248 245 242 225 255 C200 280 185 330 175 382 C168 410 118 410 105 385 C85 345 75 290 60 230 C45 180 55 125
120 110 Z" fill="url(#shell)" stroke="#3b3b40" stroke-width="3"/>
<rect x="92" y="88" width="80" height="16" rx="8" fill="#6d6d74"/><rect x="468" y="88" width="80" height="16" rx="8"
fill="#6d6d74"/>
<g transform="translate(140 175)"><path d="M-12 -38h24v26h26v24h-26v26h-24v-26h-26v-24h26z" fill="#2c2c31"/>
<circle r="6" fill="#45454b"/></g>
<circle cx="310" cy="150" r="11" fill="#d3262e" stroke="#7a1015" stroke-width="2"/>
<circle cx="310" cy="228" r="34" fill="#5b5b62"/><circle cx="310" cy="228" r="22" fill="url(#stick)"/>
<ellipse cx="310" cy="345" rx="26" ry="12" fill="none" stroke="#3b3b40" stroke-width="2" stroke-dasharray="5 4"/>
<g fill="#f2c41a" stroke="#9a7a00" stroke-width="2"><circle cx="490" cy="138" r="12"/><circle cx="490" cy="194" r="12"/>
<circle cx="462" cy="166" r="12"/><circle cx="518" cy="166" r="12"/></g>
<g fill="#3a2a00" font-size="12" text-anchor="middle" font-family="sans-serif"><text x="490" y="142">▲</text>
<text x="490" y="198">▼</text><text x="462" y="170">◀</text><text x="518" y="170">▶</text></g>
<circle cx="425" cy="190" r="17" fill="#2b9a48" stroke="#155a28" stroke-width="2"/>
<circle cx="455" cy="232" r="20" fill="#2f5fd0" stroke="#173a8a" stroke-width="2"/>
<g fill="#fff" font-weight="800" font-size="16" text-anchor="middle" font-family="sans-serif">
<text x="425" y="196">B</text><text x="455" y="238">A</text></g>
<g class="lbl" font-size="15" font-weight="700" fill="#2a1a10" font-family="sans-serif">
<path d="M132 88 L132 52 L80 52" class="ld"/><text x="20" y="48">L Button</text>
<path d="M508 88 L508 52 L560 52" class="ld"/><text x="560" y="48">R Button</text>
<path d="M310 139 L310 30" class="ld"/><text x="285" y="24">START</text>
<path d="M118 175 L40 175 L40 260" class="ld"/><text x="6" y="280">+Control Pad</text>
<path d="M276 228 L230 228 L230 300" class="ld"/><text x="180" y="320">Control Stick</text>
<path d="M310 357 L310 425" class="ld"/><text x="320" y="422">Z Button (underneath)</text>
<path d="M531 166 L572 186" class="ld"/><text x="560" y="204">C Buttons</text>
<path d="M409 190 L380 190 L380 150" class="ld"/><text x="350" y="140">B Button</text>
<path d="M475 232 L600 260" class="ld"/><text x="560" y="280">A Button</text></g>
</svg><figcaption>The N64 Controller.</figcaption></figure>"""

TATL = """<svg class="tatl" viewBox="0 0 40 40" aria-hidden="true"><defs><radialGradient id="tg"><stop offset="0"
stop-color="#fffbe0"/><stop offset=".45" stop-color="#ffe45c"/><stop offset="1" stop-color="#ffe45c" stop-opacity="0"/>
</radialGradient></defs><ellipse cx="11" cy="13" rx="10" ry="6" fill="#fff6c8" opacity=".75"
transform="rotate(-30 11 13)"/><ellipse cx="29" cy="13" rx="10" ry="6" fill="#fff6c8" opacity=".75"
transform="rotate(30 29 13)"/><circle cx="20" cy="22" r="16" fill="url(#tg)"/><circle cx="20" cy="22" r="6"
fill="#fffdf2"/></svg>"""


def day_screen(title, sub, kind):
    return (f'<figure class="art day day-{kind}"><div class="day-t">{title}</div>'
            f'<div class="day-s">{sub}</div></figure>')


def art(name):
    if name == "controller":
        return CONTROLLER
    if name == "first-day":
        return day_screen("Dawn of<br>The First Day", "-72 Hours Remain-", "first")
    if name == "cover":
        return ""  # The booklet's own cover (cover()) stands in for the text one
    raise SystemExit(f"booklet: no art named {name!r}")


NOTES = {"A": 4, "▼": 3, "▶": 2, "◀": 1, "▲": 0}


def staff(tokens):
    """A tune written on the ocarina's staff: A on the lowest line, C▲ on the highest"""
    w = 70 + 56 * len(tokens)
    lines = "".join(f'<line x1="10" x2="{w - 10}" y1="{20 + 18 * i}" y2="{20 + 18 * i}"/>' for i in range(5))
    notes = []
    for i, t in enumerate(tokens):
        arrow = "A" if t == "A" else t[-1]
        y = 20 + 18 * NOTES[arrow]
        x = 60 + 56 * i
        fill, ink = BTN["A"] if arrow == "A" else BTN["C"]
        notes.append(f'<circle cx="{x}" cy="{y}" r="13" fill="{fill}"/><text x="{x}" y="{y + 5}" fill="{ink}">'
                     f'{"A" if arrow == "A" else arrow}</text>')
    return (f'<figure class="art staff"><svg viewBox="0 0 {w} 112" role="img" aria-label="{" ".join(tokens)}">'
            f'<g class="st">{lines}</g><g class="nt">{"".join(notes)}</g></svg></figure>')


# ---------------------------------------------------------------------------------------------------------- Markdown

def slug(text, seen):
    """GitHub's anchor for a heading (tools/check_doc_refs.py's rules), made unique as GitHub does"""
    s = re.sub(r"<[^>]+>", "", text).strip().lower()
    s = re.sub(r"[^\w\- ]", "", s).replace(" ", "-")
    n = seen.get(s, 0)
    seen[s] = n + 1
    return s if n == 0 else f"{s}-{n}"


SMALL = {"a", "an", "and", "of", "the", "to", "in", "on", "at", "for", "or"}


def title_case(text):
    """THE BOOKLET'S TITLE as The Booklet's Title (and, of, the and their like small but first)"""
    words = text.split(" ")
    return " ".join(w.lower() if i and w.lower() in SMALL else w[:1].upper() + w[1:].lower()
                    for i, w in enumerate(words))


def chapter_id(name):
    return "contents" if name == "README.md" else "c" + name[:2].lstrip("0")


class Inline:
    def __init__(self, chapter):
        self.chapter = chapter

    def link(self, url):
        if re.match(r"https?://", url):
            return url
        path, _, anchor = url.partition("#")
        cid = chapter_id(path) if path else self.chapter
        return f"#{cid}-{anchor}" if anchor else f"#{cid}"

    def __call__(self, text):
        codes = []

        def keep(m):
            codes.append(m.group(1))
            return f"\x00{len(codes) - 1}\x00"

        text = re.sub(r"`([^`]+)`", keep, text)
        text = html.escape(text, quote=False)
        text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)",
                      lambda m: f'<a href="{html.escape(self.link(m.group(2)))}">{m.group(1)}</a>', text)
        text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
        text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", text)
        text = buttons(text)

        def code(m):
            c = codes[int(m.group(1))]
            if c in ("PRE CHANGED", "POST CHANGED"):
                side = "pre" if c.startswith("PRE") else "post"
                return f'<span class="side side-{side}">{c.title()}</span>'
            return f"<code>{html.escape(c)}</code>"

        return re.sub(r"\x00(\d+)\x00", code, text)


def buttons(text):
    """The buttons named in running text, drawn in their colours as the booklets did"""
    parts = re.split(r"(<[^>]+>)", text)
    for i, p in enumerate(parts):
        if p.startswith("<"):
            continue
        p = re.sub(r"\+Control Pad ([▲▼◀▶])", lambda m: pad(m.group(1)) + " +Control Pad", p)
        p = re.sub(r"\bC([▲▼◀▶])", lambda m: cbtn(m.group(1)), p)
        p = re.sub(r"\b([ABLRZ]) Button", lambda m: key(m.group(1)) + " Button", p)
        p = re.sub(r"\bC Buttons?\b", lambda m: key("C") + m.group(0)[1:], p)
        p = re.sub(r"\bSTART\b", key("START"), p)
        parts[i] = p
    return "".join(parts)


MARKER = re.compile(r"^<!--\s*manual:\s*(.*?)\s*-->$")
NAV = re.compile(r"^\[◀ .*\]\(.*\)|^\[◀|· \[Contents\]\(README\.md\)")


def blocks(text):
    """The chapter's lines as blocks: (kind, data), in order"""
    lines = text.splitlines()
    out = []
    i = 0
    while i < len(lines):
        line = lines[i]
        s = line.strip()
        if not s or NAV.search(s):
            i += 1
            continue
        m = MARKER.match(s)
        if m:
            out.append(("marker", m.group(1)))
            i += 1
            continue
        if s.startswith("<div") or s == "</div>":
            i += 1
            continue
        if s.startswith("```"):
            body = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                body.append(lines[i])
                i += 1
            out.append(("pre", "\n".join(body)))
            i += 1
            continue
        m = re.match(r"^(#{1,3}) (.*)$", line)
        if m:
            out.append(("h" + str(len(m.group(1))), m.group(2).strip()))
            i += 1
            continue
        if s == "---":
            out.append(("hr", None))
            i += 1
            continue
        if s.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(lines[i].strip())
                i += 1
            cells = [[c.strip() for c in r.strip("|").split(" | ")] for r in rows
                     if not re.match(r"^\|[\s\-|:]+\|$", r)]
            out.append(("table", cells))
            continue
        if s.startswith(">"):
            body = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                body.append(re.sub(r"^\s*>\s?", "", lines[i]))
                i += 1
            out.append(("quote", "\n".join(body)))
            continue
        m = re.match(r"^(\d+)\. (.*)$", line) or re.match(r"^(-) (.*)$", line)
        if m:
            ordered = m.group(1) != "-"
            items = []
            while i < len(lines):
                m = re.match(r"^(\d+)\. (.*)$", lines[i]) if ordered else re.match(r"^- (.*)$", lines[i])
                if m:
                    items.append(m.groups()[-1])
                    i += 1
                elif items and lines[i].startswith("  ") and lines[i].strip():
                    items[-1] += " " + lines[i].strip()
                    i += 1
                else:
                    break
            out.append(("ol" if ordered else "ul", items))
            continue
        para = [s]
        i += 1
        while i < len(lines):
            n = lines[i].strip()
            if (not n or n.startswith(("#", "|", ">", "```", "<!--", "♦")) or n == "---"
                    or re.match(r"^\d+\. |^- ", n)):
                break
            para.append(n)
            i += 1
        out.append(("p", " ".join(para)))
    return out


class Chapter:
    def __init__(self, name, renders):
        self.name = name
        self.cid = chapter_id(name)
        self.inline = Inline(self.cid)
        self.renders = renders
        self.seen = {}
        self.num, self.title = "", ""

    def anchor(self, text):
        return f"{self.cid}-{slug(text, self.seen)}"

    def build(self, text):
        bl = blocks(text)
        out = []
        pending = []  # markers waiting for the next heading
        art_next = None
        open_entry = open_section = False
        i = 0

        def close_entry():
            nonlocal open_entry
            if open_entry:
                out.append("</div></article>")
                open_entry = False

        def close_section():
            nonlocal open_section
            close_entry()
            if open_section:
                out.append("</section>")
                open_section = False

        while i < len(bl):
            kind, data = bl[i]
            nxt = next((k for k, _ in bl[i + 1:] if k != "marker"), None)
            if kind == "marker":
                words = data.split()
                if words[0] == "art":
                    art_next = words[1]
                elif words[0] == "picture":
                    if nxt in ("h2", "h3") or not open_entry:
                        pending.append(data)  # The heading after it carries it
                    else:
                        out.append(self.picture(words[1]))
                elif words[0] in ("item", "blade"):
                    pending.append(data)
                i += 1
                continue
            if art_next and kind in ("pre", "p"):
                out.append(art(art_next))
                art_next = None
                i += 1
                continue
            if kind == "h1":
                m = re.match(r"^(\d+) · (.*)$", data)
                self.num, self.title = (m.group(1), m.group(2)) if m else ("", data)
                i += 1
                continue
            if kind == "h2":
                close_section()
                aid = self.anchor(data)
                out.append(f'<section class="sec"><h2 id="{aid}"><span>{self.inline(data)}</span></h2>')
                open_section = True
                pics = self.take(pending)
                out.extend(pics)
                pending = []
                i += 1
                continue
            if kind == "h3":
                close_entry()
                aid = self.anchor(data)
                icons, pics = self.icons(pending), self.take(pending)
                pending = []
                cls, shown = "entry", data
                if data.startswith("BOSS: "):
                    cls, shown = "entry boss", data[len("BOSS: "):]  # Its tab says BOSS FILE
                head = f'<header class="eh">{icons}<h3 id="{aid}">{self.inline(shown)}</h3></header>'
                out.append(f'<article class="{cls}">{head}<div class="eb">{"".join(pics)}')
                open_entry = True
                i += 1
                continue
            if kind == "hr" and (nxt in (None, "h2") or not any(k not in ("marker", "hr") for k, _ in bl[:i]
                                                                 if k != "h1")):
                i += 1  # A rule the page's own bands already draw: before a section, or first or last
                continue
            out.append(self.block(kind, data))
            i += 1
        close_section()
        body = "\n".join(out)
        return body

    def icons(self, markers):
        out = []
        for mk in markers:
            words = mk.split()
            if words[0] in ("item", "blade"):
                px = module_icon(words[0], words[1])
                if px:
                    out.append(f'<img class="icon" src="{icon_uri(px)}" alt="" width="64" height="64">')
        return "".join(out)

    def take(self, markers):
        pics = [self.picture(mk.split()[1]) for mk in markers if mk.split()[0] == "picture"]
        if len(pics) > 1:
            row = "".join(p.replace('class="pic"', 'class="pic row"') for p in pics)
            return [f'<div class="pics">{row}</div>']
        return pics

    def picture(self, name):
        if name not in PICTURES:
            raise SystemExit(f"booklet: {self.name}: no picture named {name!r} (PICTURES)")
        uri = self.renders.get(name)
        if not uri:
            return ""
        return f'<figure class="pic"><img src="{uri}" alt=""></figure>'

    def block(self, kind, data):
        il = self.inline
        if kind == "p":
            if data.startswith("♦"):
                return f'<p class="dia">{il(data[1:].strip())}</p>'
            if data == "**LINK'S OBJECTIVES**":
                return '<p class="obj-h">Link\'s Objectives</p>'
            return f"<p>{il(data)}</p>"
        if kind == "hr":
            return '<hr class="rule">'
        if kind == "pre":
            toks = data.split()
            if toks and all(re.fullmatch(r"C[▲▼◀▶]|A", t) for t in toks):
                return staff(toks)
            return f'<pre class="plate">{html.escape(data)}</pre>'
        if kind in ("ol", "ul"):
            tag = kind
            items = "".join(f"<li>{il(x)}</li>" for x in data)
            return f'<{tag} class="list">{items}</{tag}>'
        if kind == "table":
            head, *rows = data
            th = "".join(f"<th>{il(c)}</th>" for c in head)
            trs = "".join("<tr>" + "".join(f"<td>{il(c)}</td>" for c in r) + "</tr>" for r in rows)
            cls = "tbl stack" if len(head) > 2 else "tbl"
            return (f'<div class="scroll"><table class="{cls}"><thead><tr>{th}</tr></thead><tbody>{trs}</tbody>'
                    '</table></div>')
        if kind == "quote":
            text = " ".join(data.split("\n"))
            m = re.match(r"^\*\*([^*]+?):?\*\*:?\s*(.*)$", text)
            label, rest = (m.group(1).rstrip(":"), m.group(2)) if m else ("", text)
            kinds = {"TATL'S TIP": "tip", "NOTE": "note", "WARNING": "warn", "NOW BEING BUILT!": "build"}
            k = kinds.get(label.upper(), "box")
            badge = TATL if k == "tip" else ""
            shown = "Tatl's Tip" if k == "tip" else title_case(label)
            lab = f'<span class="bl">{badge}{html.escape(shown)}</span>' if label else ""
            return f'<aside class="call call-{k}">{lab}<p>{il(rest)}</p></aside>'
        raise SystemExit(f"booklet: unknown block {kind}")


# -------------------------------------------------------------------------------------------------------------- Page

CSS = r"""
:root{color-scheme:light;--paper:#f6eedb;--paper2:#efe2c4;--ink:#24170f;--red:#9e1b20;--deep:#3a1530;--gold:#d8a31d;
--gold2:#f3d36b;--blue:#2f5fd0;--green:#2b9a48;--yellow:#f2c41a;--line:#cdb98e}
*{box-sizing:border-box;min-width:0}
html{scroll-padding-top:64px}
body{margin:0;background:#2a0f22;color:var(--ink);font:16.5px/1.6 "Libre Franklin",Arial,Helvetica,sans-serif;
overflow-x:clip}
a{color:var(--red);font-weight:600}
img{max-width:100%}
.cover{background:radial-gradient(120% 90% at 50% 30%,#5a1f4a 0,#2a0f22 60%,#12060f 100%);color:#fff7e0;
text-align:center;padding:48px 16px 40px;position:relative;overflow:hidden}
.cover:before{content:"";position:absolute;inset:0;background-image:radial-gradient(1.5px 1.5px at 20% 30%,#fff8 50%,
transparent 51%),radial-gradient(1px 1px at 70% 20%,#fff9 50%,transparent 51%),radial-gradient(1.5px 1.5px at 85% 60%,
#fff7 50%,transparent 51%),radial-gradient(1px 1px at 10% 75%,#fff8 50%,transparent 51%),radial-gradient(1px 1px at 45%
85%,#fff6 50%,transparent 51%);pointer-events:none}
.cover h1{font:900 clamp(38px,7vw,76px)/1 "Cinzel","Trajan Pro",Georgia,serif;margin:0;color:var(--gold2);
text-shadow:0 3px 0 #7a1015,0 6px 18px #000a;letter-spacing:.02em}
.cover .sub{font:800 clamp(15px,2.2vw,20px)/1.3 "Archivo Black",Impact,sans-serif;letter-spacing:.06em;margin:18px 0 0;
color:#fff}
.cover .sub2{font-size:15px;margin:10px auto 0;max-width:34em;color:#f3e6c8}
.cover-art img{width:min(300px,70vw);height:auto;filter:drop-shadow(0 0 30px #ffd85a88) drop-shadow(0 10px 14px
#000c);margin:14px 0 0}
.strip{display:flex;justify-content:center;gap:10px;margin-top:22px;flex-wrap:wrap}
.strip img{width:48px;height:48px;image-rendering:pixelated;background:#0005;border:2px solid #d8a31d88;
border-radius:8px;
padding:4px}
.toc{position:sticky;top:0;z-index:5;background:var(--red);border-bottom:3px solid var(--gold);display:flex;gap:4px;
padding:8px 12px;white-space:nowrap}
.toc a{flex:none;color:#fff;text-decoration:none;font:800 13px/1 "Archivo Black",Impact,sans-serif;padding:8px 10px;
border-radius:4px;letter-spacing:.03em}
.toc a:hover,.toc a:focus{background:#0003;outline:2px solid var(--gold2)}
.scroll{overflow-x:auto}
.book{max-width:1060px;margin:0 auto;padding:28px 12px 60px}
.page{background:var(--paper);background-image:linear-gradient(90deg,#0000 0 34px,#9e1b2018 34px 36px,#0000 36px);
border-radius:6px;box-shadow:0 14px 40px #0008,inset 0 0 80px #b9975a33;margin:0 0 34px;position:relative;
overflow:hidden}
.opener{display:grid;grid-template-columns:auto minmax(0,1fr);gap:18px;align-items:center;padding:26px 28px 22px 52px;
background:linear-gradient(180deg,var(--deep),#5a1f3e);color:#fff3d6;border-bottom:6px solid var(--gold)}
.num{width:86px;height:86px;border-radius:50%;background:radial-gradient(circle at 35% 30%,#d43a40,var(--red) 60%,
#5e0d12);border:4px solid var(--gold2);display:grid;place-items:center;font:900 46px/1 "Cinzel",Georgia,serif;
color:#fff;box-shadow:0 4px 0 #0006}
.opener h1{margin:0;font:900 clamp(28px,4.6vw,46px)/1.05 "Cinzel",Georgia,serif;color:var(--gold2)}
.opener .kicker{font:800 13px/1 "Archivo Black",Impact,sans-serif;letter-spacing:.12em;color:#f0c9a8;margin:0 0 6px}
.content{padding:20px 30px 30px 54px}
.sec{margin:22px 0 0}
.sec h2{margin:0 0 14px;font:400 clamp(20px,2.6vw,26px)/1.1 "Archivo Black",Impact,sans-serif;color:#fff;
background:var(--red);padding:10px 16px 9px;border-left:10px solid var(--gold);transform:skewX(-6deg);
box-shadow:4px 4px 0 var(--deep)}
.sec h2 span{display:inline-block;transform:skewX(6deg)}
.entry{background:#fffaf0;border:2px solid var(--line);border-radius:10px;padding:0 18px 8px;margin:18px 0;
box-shadow:0 3px 0 #d8c59a;overflow:hidden}
.entry.boss{background:#fff;border-color:var(--deep);box-shadow:6px 6px 0 var(--deep)}
.eh{display:flex;align-items:center;gap:12px;margin:0 -18px 12px;padding:10px 18px;background:linear-gradient(90deg,
var(--paper2),#fffaf0);border-bottom:2px solid var(--line)}
.boss .eh{background:linear-gradient(90deg,var(--deep),#6b2747);border-color:var(--gold)}
.boss .eh h3{color:var(--gold2)}
.boss .eh:before{content:"BOSS FILE";font:900 11px/1 "Archivo Black",Impact,sans-serif;color:var(--deep);
background:var(--gold2);padding:6px 8px;border-radius:3px;letter-spacing:.1em;flex:none}
.eh h3{margin:0;font:400 clamp(17px,2.1vw,21px)/1.15 "Archivo Black",Impact,sans-serif;color:var(--red)}
.icon{width:56px;height:56px;image-rendering:pixelated;background:radial-gradient(circle,#3a2a4a,#1d1426);
border-radius:10px;border:2px solid var(--gold);padding:4px;flex:none}
.eb:after{content:"";display:block;clear:both}
.pic{float:right;margin:0 0 10px 18px;width:min(230px,40%);text-align:center}
.pics{display:flex;justify-content:center;gap:8px;margin:0 0 8px}.pic.row{float:none;margin:0;width:min(190px,32%)}
.pic img{display:inline-block;max-width:100%;max-height:300px;width:auto;height:auto;
filter:drop-shadow(0 8px 6px #0004)}
p{margin:0 0 12px;max-width:72ch}
.dia{padding-left:22px;position:relative}
.dia:before{content:"\25C6";position:absolute;left:2px;color:var(--red)}
.side{display:inline-block;font:900 11px/1 "Archivo Black",Impact,sans-serif;letter-spacing:.08em;padding:5px 9px 4px;
border-radius:3px;text-transform:uppercase;vertical-align:2px}
.side-pre{background:#3a1530;color:#f2d6ff}.side-pre:before{content:"\263E  "}
.side-post{background:#f2c41a;color:#3a2600}.side-post:before{content:"\2600  "}
.list{margin:0 0 14px;padding-left:0;list-style:none;counter-reset:n;max-width:76ch}
.list li{position:relative;padding:2px 0 8px 40px}
ol.list li:before{counter-increment:n;content:counter(n);position:absolute;left:0;top:1px;width:28px;height:28px;
border-radius:50%;background:var(--red);color:#fff;font:900 14px/28px "Archivo Black",Impact,sans-serif;
text-align:center;box-shadow:0 2px 0 var(--deep)}
ul.list li:before{content:"\25C6";position:absolute;left:12px;color:var(--red)}
.obj-h{margin:18px 0 10px;display:inline-block;font:900 15px/1 "Archivo Black",Impact,sans-serif;letter-spacing:.08em;
text-transform:uppercase;background:var(--gold2);color:var(--deep);padding:8px 14px;border:2px solid var(--deep);
border-radius:4px;box-shadow:3px 3px 0 var(--deep)}
.tbl{border-collapse:collapse;width:100%;margin:6px 0 16px;font-size:15px;background:#fff}
.tbl th{background:var(--deep);color:var(--gold2);text-align:left;font:800 13px/1.2 "Archivo Black",Impact,sans-serif;
letter-spacing:.04em;padding:9px 10px}
.tbl td{padding:8px 10px;border-bottom:1px solid #e4d6b4;vertical-align:top}
.tbl tbody tr:nth-child(even){background:#fbf4e4}
.call{position:relative;border-radius:10px;padding:14px 16px 4px;margin:14px 0 16px;border:2px solid}
.call .bl{display:inline-flex;align-items:center;gap:6px;font:900 13px/1 "Archivo Black",Impact,sans-serif;
letter-spacing:.06em;text-transform:uppercase;margin:0 0 8px}
.call-tip{background:#fff7cf;border-color:#e0b628;box-shadow:inset 0 0 0 4px #fffbe8}
.call-tip .bl{color:#7a5a00}
.tatl{width:30px;height:30px}
.call-note{background:#e8f0ff;border-color:#7d9be0}.call-note .bl{color:#1d3f99}
.call-warn{background:#ffe9e6;border-color:#d0464c}.call-warn .bl{color:#a1161d}
.call-warn .bl:before{content:"!";display:inline-grid;place-items:center;width:20px;height:20px;background:#d0464c;
color:#fff;border-radius:50%}
.call-build{background:repeating-linear-gradient(-45deg,#ffd64a 0 14px,#2a2a2a 14px 28px);border-color:#2a2a2a;
padding:6px}
.call-build .bl,.call-build p{background:#fffbe6;margin:0;padding:8px 12px}
.call-build .bl{display:flex;border-bottom:2px solid #2a2a2a}
.call-box{background:#fff;border-color:var(--red);border-style:dashed}
.k{display:inline-grid;place-items:center;min-width:1.55em;height:1.55em;padding:0 .3em;border-radius:999px;
font:900 .72em/1 "Archivo Black",Impact,sans-serif;vertical-align:.1em;margin-right:1px;box-shadow:inset 0 -2px 0 #0003}
.k-a{background:#2f5fd0;color:#fff}.k-b{background:#2b9a48;color:#fff}.k-c{background:#f2c41a;color:#3a2a00}
.k-start{background:#d3262e;color:#fff;border-radius:6px;font-size:.6em}
.k-l,.k-r,.k-z{background:#55565c;color:#fff;border-radius:5px}
.k-pad{background:#2c2c31;color:#fff;border-radius:3px}
code{background:#efe2c4;padding:1px 5px;border-radius:3px;font-size:.92em}
.plate{background:#1d1426;color:#f3d36b;padding:16px;border-radius:8px;overflow-x:auto;font-size:13px;line-height:1.3}
.rule{border:0;height:14px;margin:18px 0;background:radial-gradient(circle,var(--red) 3px,transparent 4px)
center/28px 14px
repeat-x}
.art{margin:10px 0 18px}
.controller svg{width:100%;height:auto;display:block;background:#fffaf0;border:2px solid var(--line);border-radius:12px}
.controller .ld{fill:none;stroke:#2a1a10;stroke-width:1.5}
.controller figcaption,.staff figcaption{text-align:center;font-style:italic;font-size:14px;margin-top:6px}
.staff svg{width:min(100%,520px);display:block;margin:0 auto;background:#1d1426;border-radius:10px;padding:6px}
.staff .st line{stroke:#c9b37a;stroke-width:2}
.staff .nt text{font:900 14px "Archivo Black",Impact,sans-serif;text-anchor:middle}
.day{background:#000;color:#fff;text-align:center;padding:34px 16px;border-radius:8px;border:3px solid #222}
.day-t{font:700 clamp(26px,4.5vw,40px)/1.15 "Cinzel",Georgia,serif;letter-spacing:.03em}
.day-s{font:600 clamp(16px,2.4vw,20px)/1 "Cinzel",Georgia,serif;margin-top:14px;color:#d9d9d9}
.folio{display:flex;justify-content:space-between;gap:12px;padding:10px 30px 12px 54px;border-top:2px solid var(--line);
font:800 12px/1 "Archivo Black",Impact,sans-serif;letter-spacing:.08em;color:#8a6b3e;text-transform:uppercase}
.contents .tbl td:first-child{font:900 20px/1 "Cinzel",Georgia,serif;color:var(--red);width:2.2em;text-align:center}
.fine{font-size:13.5px;color:#5a4630}
@media(max-width:700px){.content{padding:14px 14px 20px 22px}.opener{padding:18px 14px 16px 22px;gap:12px}
.num{width:60px;height:60px;font-size:32px}.page{background-image:none}.folio{padding:10px 14px}
.pic{width:44%}.entry{padding:0 12px 6px}.eh{margin:0 -12px 12px;padding:10px 12px}}
@media(max-width:600px){table{font-size:13px}.stack thead{display:none}.stack tr{display:grid;padding-block:10px}
.stack td{display:flow-root;border:0;padding:3px 0;padding-inline-start:8em;text-align:start}
.stack td::before{content:attr(data-l);float:inline-start;width:7.5em;margin-inline-start:-8em;white-space:normal;
font-weight:700}.stack td:empty{display:none}}
@media print{body{background:#fff}.toc{display:none}.book{max-width:none;padding:0}
.page{box-shadow:none;border-radius:0;
break-before:page;margin:0}.entry,.call,.tbl,.art,.pic{break-inside:avoid}.cover{min-height:100vh}
@page{margin:14mm 12mm;@bottom-center{content:counter(page);font:700 10pt Georgia,serif;color:#9e1b20}}}
@media(prefers-reduced-motion:no-preference){.toc a{transition:background .15s}}
"""

FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" '
         'href="https://fonts.gstatic.com" crossorigin><link rel="stylesheet" href="https://fonts.googleapis.com/css2?'
         'family=Archivo+Black&family=Cinzel:wght@700;900&family=Libre+Franklin:ital,wght@0,400;0,600;0,800;1,400'
         '&display=swap">')

STACK_JS = """<script>{const f=()=>{for(const c of document.querySelectorAll('.stack td:not([data-l])')){let i=0,p=c;
while(p=p.previousElementSibling)i+=p.colSpan;c.dataset.l=c.closest('table').rows[0].cells[i]?.textContent||''}};
f()}</script>"""


def guide_title():
    """The mod's name, as the guide's README.md has it in its first heading ("# Name"), or a plain one"""
    for line in (GUIDE / "README.md").read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return "Majora's Mask"


def cover(title, renders, strip):
    icons = "".join(f'<img src="{u}" alt="">' for u in strip)
    art = renders.get("cover")  # A PICTURES line named "cover", when the mod has one
    img = f'<div class="cover-art"><img src="{art}" alt=""></div>' if art else ""
    return f"""<header class="cover" id="top">
<h1>{html.escape(title)}</h1>
{img}
<p class="sub">Instruction Booklet &amp; Complete Player's Guide</p>
<p class="sub2">A fan-made adventure for the N64 version of <em>Majora's Mask</em> (US)</p>
<div class="strip">{icons}</div></header>"""


def build(no_renders=False):
    renders = {}
    if not no_renders:
        for name in PICTURES:
            renders[name] = render_picture(name)
    # The cover's strip: the mod's pouch items that have an icon of their own (src/mod_items.def's order), eight at most
    strip = []
    for item in re.findall(r"^MOD_ITEM\((ITEM_MOD_\w+),", (MOD / "src/mod_items.def").read_text(), re.M):
        px = module_icon("item", item)
        if px is not None and len(strip) < 8:
            strip.append(icon_uri(px))
    title = guide_title()
    pages, toc = [], []
    for name in CHAPTERS:
        text = (GUIDE / name).read_text(encoding="utf-8")
        ch = Chapter(name, renders)
        body = ch.build(text)
        if name == "README.md":
            pages.append(f'<div class="page contents" id="contents"><div class="opener"><div class="num">✦</div><div>'
                         f'<p class="kicker">Welcome</p><h1>Contents</h1></div></div>'
                         f'<div class="content">{body}</div></div>')
            continue
        toc.append(f'<a href="#{ch.cid}">{ch.num} · {html.escape(title_case(ch.title))}</a>')
        pages.append(f'<div class="page" id="{ch.cid}"><div class="opener"><div class="num">{ch.num}</div><div>'
                     f'<p class="kicker">Chapter {ch.num}</p><h1>{html.escape(title_case(ch.title))}</h1></div></div>'
                     f'<div class="content">{body}</div>'
                     f'<div class="folio"><span>{html.escape(title)}</span><span>{ch.num} · '
                     f'{html.escape(title_case(ch.title))}</span></div></div>')
    search = (f"An N64-style instruction booklet and player's guide for {title}, a fan-made Majora's Mask mod, laid out "
              "like a 90s game magazine: chapter openers, item icons, boss files, a Controller diagram and a "
              "walkthrough. Read it chapter by chapter or print it.")
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}: the instruction booklet</title>
<meta name="claude:search" content="{html.escape(search)}">
<!-- Built by tools/booklet.py from docs/guide/: edit those, never this page. -->
{FONTS}<style>{CSS}</style></head><body>
{cover(title, renders, strip)}
<nav class="toc scroll" aria-label="Chapters"><a href="#contents">Contents</a>{"".join(toc)}</nav>
<main class="book">{"".join(pages)}</main>
{STACK_JS}</body></html>
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("out", nargs="?", default=str(MOD / "out" / "manual.html"))
    ap.add_argument("--no-renders", action="store_true", help="leave out the model renders (a quick build)")
    args = ap.parse_args()
    page = build(args.no_renders)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    print(f"booklet: {out} ({len(page) // 1024} KB)")


if __name__ == "__main__":
    main()
