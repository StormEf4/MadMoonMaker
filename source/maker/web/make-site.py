#!/usr/bin/env python3
"""
MadMoonMaker's website (maker/FINISH.md, "Part 4, site"; maker/README.md, "The site"): make-page.py's folder (the
build page as build.html, the editor, makerkit.zip, the runtime's patch and manifest, the samples, version.json), and
around it the site's own pages, made from maker/site/:

    index.html        the front page (site/front.html in site/page.html's frame, the frame of every page)
    manual/           the maker's manual: each site/manual/*.md a page, by the small Markdown reader below, in the order
                      of the contents (site/manual/index.md's numbered list of the pages), every page in it
    licenses/         every part of the site made by others: what it does here, its version (read from the repository,
                      never typed twice), its license and its source
    404.html          the page for an address that isn't there (its look in the page: it finds the site's root itself)
    site.css, site.js the site's look (on the editor's own theme.css) and its pictures (the editor's art registry)
    icon.svg          the site's mark
    .nojekyll         GitHub Pages serves the folder as it is

    python3 maker/web/make-site.py [--out maker/out] [--dist maker/web/dist-site]

Every link is relative, so the folder works at https://<user>.github.io/MadMoonMaker/ and served from any folder. The
emulator (emulator/) and the player's page (play/) are the play part's (FINISH.md, "Part 2"), written by make-page.py
once that part is in: the site links to them by those paths. Nothing from a ROM goes in. The folder is written again
from nothing each time; maker/web/dist-site/ (the default) is git-ignored.

The Markdown reader is the manual's alone (the standard library has none): ATX headings (each with an id), paragraphs,
lists (- or 1., nested by indenting), > quotes (a tip), ``` code, | tables |, ---, and inline `code`, **strong**,
*emphasis*, [links](page.md#a-heading) (a page of the manual's is its .html; a link to a page or a heading that isn't
there stops the build; [words](site:editor/) is a page of the rest of the site, there once it's written, but for the
play part's folders), [[Key]] for a key to press, and ![words](art:name) for one of the editor's own pictures
(editor/src/*/art.js); a paragraph of nothing but pictures is a row of them, each with its words under it.
"""

import argparse
import html
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAKER = HERE.parent
SITE = MAKER / "site"
EDITOR = HERE / "editor"

# The play part's folders: the site links to them, and they're in the build once that part is (FINISH.md, "Part 2")
PLAY_PART = ("play/", "emulator/")

# The emulator's versions: the play part pins them (emulator.py); once it's in, they're checked against its own
EMULATOR = {"emulatorjs": "4.2.3", "core": "4.2.3"}

# The site's mark: the editor's own (editor/icon.svg, its tab's picture too): a moon rising over a stair of blocks,
# gold on the night, in fixed colours (a picture file reads no variables: they're theme.css's --night, --gold and
# --night-ink)
MARK = (EDITOR / "icon.svg").read_text().strip()

# The front page's room, from above, as the editor's plan draws one (editor/src/rooms/plan.js's walls, stone floors): # wall,
# 0 1 2 floors by height (low to high), s stairs (up to the right), p pit, w water; and what's in it, each one of the
# editor's pictures at its cell: (picture, column, row). The switch is connected to the door: a line, as the maker shows
STAGE = (
    "#####D######",
    "#0000000112#",
    "#00pp000122#",
    "#00pp00s122#",
    "#ww00000011#",
    "#www0000000#",
    "############",
)
STAGE_THINGS = (("door:door", 5, 0), ("torch", 1, 1), ("block", 6, 2), ("chest", 10, 2), ("enemy:keese", 8, 3),
                ("switch", 3, 4), ("start", 5, 5), ("pot", 9, 5))
STAGE_WIRE = ((3, 4), (5, 0))


def fail(why):
    sys.exit(f"make-site: {why}")


def fill(template, what, **values):
    """A template's {{name}}s, each given (one pass: what a value holds is never read again)"""
    def one(m):
        if m.group(1) not in values:
            fail(f"{what}: {{{{{m.group(1)}}}}} has no value")
        return str(values[m.group(1)])
    return re.sub(r"\{\{(\w+)\}\}", one, template)


def esc(s):
    return html.escape(s, quote=True)


# ---------------------------------------------------------------------------------------------------------------------
# The Markdown reader

def slug(text):
    """A heading's id: its words, lower case, apostrophes dropped, the rest of what isn't a letter or digit a -"""
    s = html.unescape(re.sub(r"<[^>]+>", "", text)).lower().replace("'", "").replace("\u2019", "")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-") or "part"


class Page:
    """One page of the manual: its source, and as it's read its title, headings (ids) and links out"""

    def __init__(self, path):
        self.path = path
        self.name = path.stem
        self.text = path.read_text()
        self.title = None
        self.ids = []
        self.sections = []   # [(id, words)] of its ## headings, for the contents
        self.links = []      # [(page name, anchor or None, as written)]
        self.site_links = []  # [a path in the site, outside the manual (site:path)]
        self.first = ""      # its first paragraph's words, the page's description
        self.html = ""


class Reader:
    LIST = re.compile(r"^( *)([-*]|\d+\.) +(.*)$")

    def __init__(self, page, names):
        self.page = page
        self.names = names  # the manual's pages, by name
        self.stash = []

    # Inline: code first (nothing inside it is read), then the escaped words' marks
    def keep(self, out):
        self.stash.append(out)
        return f"\x00{len(self.stash) - 1}\x00"

    def href(self, url):
        if url.startswith("site:"):  # a page of the site's own, outside the manual (checked once the site's written)
            self.page.site_links.append(url[5:])
            return "../" + url[5:]
        if re.match(r"^[a-z]+:", url):
            if not url.startswith(("https://", "http://", "mailto:")):
                fail(f"{self.page.path.name}: a link to {url}")
            return url
        m = re.match(r"^([\w-]+)\.md(?:#([\w-]+))?$", url)
        if m:
            if m.group(1) not in self.names:
                fail(f"{self.page.path.name}: a link to {url}, a page the manual hasn't")
            self.page.links.append((m.group(1), m.group(2), url))
            return f"{m.group(1)}.html" + (f"#{m.group(2)}" if m.group(2) else "")
        m = re.match(r"^#([\w-]+)$", url)
        if m:
            self.page.links.append((self.page.name, m.group(1), url))
            return url
        fail(f"{self.page.path.name}: a link to {url}: a page of the manual's is page.md, the rest of the site's "
             "site:path (site:editor/), and anywhere else https://")

    def inline(self, s):
        s = re.sub(r"`([^`]+)`", lambda m: self.keep(f"<code>{html.escape(m.group(1), quote=False)}</code>"), s)
        s = html.escape(s, quote=False)
        s = re.sub(r"\[\[([^\[\]]+)\]\]", lambda m: self.keep(f"<kbd>{m.group(1)}</kbd>"), s)
        s = re.sub(r"!\[([^\]]*)\]\(art:([\w:-]+)\)", lambda m: self.keep(self.art(m.group(2), m.group(1))), s)
        if "![" in s:
            fail(f"{self.page.path.name}: a picture that isn't one of the editor's (![words](art:name)): {s[:60]}")
        s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)",
                   lambda m: self.keep(f'<a href="{esc(self.href(html.unescape(m.group(2))))}">'
                                       f"{self.marks(m.group(1))}</a>"), s)
        s = self.marks(s)
        while "\x00" in s:
            s = re.sub(r"\x00(\d+)\x00", lambda m: self.stash[int(m.group(1))], s)
        return s

    @staticmethod
    def marks(s):
        s = re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", r"<strong>\1</strong>", s)
        s = re.sub(r"(?<![\w*])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![\w*])", r"<em>\1</em>", s)
        return s

    @staticmethod
    def art(name, words):
        label = f' role="img" aria-label="{esc(html.unescape(words))}"' if words else ' aria-hidden="true"'
        return f'<span class="art" data-art="{esc(name)}"{label}></span>'

    # Blocks
    def heading(self, level, words):
        inner = self.inline(words)
        base = slug(inner)
        hid, n = base, 2
        while hid in self.page.ids:
            hid, n = f"{base}-{n}", n + 1
        self.page.ids.append(hid)
        if level == 1:
            if self.page.title is not None:
                fail(f"{self.page.path.name}: two titles (# headings)")
            self.page.title = re.sub(r"<[^>]+>", "", inner).strip()
            return f"<h1>{inner}</h1>"
        if level == 2:
            self.page.sections.append((hid, html.unescape(re.sub(r"<[^>]+>", "", inner)).strip()))
        return f'<h{level} id="{hid}">{inner}</h{level}>'

    def paragraph(self, lines):
        words = " ".join(x.strip() for x in lines)
        pics = re.findall(r"!\[([^\]]*)\]\(art:([\w:-]+)\)", words)
        if pics and not re.sub(r"!\[[^\]]*\]\(art:[\w:-]+\)", "", words).strip():
            figs = "".join(f"<figure>{self.art(n, '')}<figcaption>{self.inline(w)}</figcaption></figure>"
                           for w, n in pics)
            return f'<div class="pics">{figs}</div>'
        out = self.inline(words)
        if not self.page.first:
            self.page.first = html.unescape(re.sub(r"<[^>]+>", "", out)).strip()
        return f"<p>{out}</p>"

    def table(self, lines):
        rows = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in lines]
        if len(rows) < 2 or not all(re.match(r"^:?-+:?$", c) for c in rows[1]):
            fail(f"{self.page.path.name}: a table needs its header's --- line: {lines[0][:60]}")
        head = "".join(f"<th>{self.inline(c)}</th>" for c in rows[0])
        body = "".join("<tr>" + "".join(f"<td>{self.inline(c)}</td>" for c in r) + "</tr>" for r in rows[2:])
        return f'<div class="table-wrap"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'

    def list_(self, lines, i):
        """A list from lines[i], its items at lines[i]'s indent; nested lists are indented further. (html, next i)"""
        first = self.LIST.match(lines[i])
        indent, ordered = len(first.group(1)), first.group(2)[0].isdigit()
        items = []
        while i < len(lines):
            m = self.LIST.match(lines[i])
            if not m or len(m.group(1)) != indent or m.group(2)[0].isdigit() != ordered:
                break
            words, nested = [m.group(3)], []
            i += 1
            while i < len(lines):
                line = lines[i]
                if not line.strip():
                    j = i
                    while j < len(lines) and not lines[j].strip():
                        j += 1
                    if j < len(lines) and len(lines[j]) - len(lines[j].lstrip()) > indent:
                        i = j  # (a blank line inside the item)
                        continue
                    break
                mm = self.LIST.match(line)
                if mm and len(mm.group(1)) <= indent:
                    break
                if mm:
                    out, i = self.list_(lines, i)
                    nested.append(out)
                    continue
                words.append(line.strip())
                i += 1
            items.append(self.inline(" ".join(words)) + "".join(nested))
            # a blank line between two items of this list keeps the list going
            j = i
            while j < len(lines) and not lines[j].strip():
                j += 1
            m = self.LIST.match(lines[j]) if j < len(lines) else None
            if m and len(m.group(1)) == indent and m.group(2)[0].isdigit() == ordered:
                i = j
        tag = "ol" if ordered else "ul"
        return f"<{tag}>" + "".join(f"<li>{x}</li>" for x in items) + f"</{tag}>", i

    def blocks(self, lines):
        out, i = [], 0
        while i < len(lines):
            line = lines[i]
            if not line.strip():
                i += 1
            elif line.startswith("```"):
                j = i + 1
                while j < len(lines) and not lines[j].startswith("```"):
                    j += 1
                if j == len(lines):
                    fail(f"{self.page.path.name}: a ``` block that doesn't end")
                out.append("<pre><code>" + esc("\n".join(lines[i + 1:j])) + "</code></pre>")
                i = j + 1
            elif re.match(r"^#{1,4} ", line):
                m = re.match(r"^(#{1,4}) +(.*?) *#*$", line)
                out.append(self.heading(len(m.group(1)), m.group(2)))
                i += 1
            elif re.match(r"^-{3,} *$", line):
                out.append("<hr>")
                i += 1
            elif line.startswith(">"):
                j = i
                while j < len(lines) and lines[j].startswith(">"):
                    j += 1
                inner = [re.sub(r"^> ?", "", x) for x in lines[i:j]]
                out.append("<blockquote>" + self.blocks(inner) + "</blockquote>")
                i = j
            elif line.startswith("|"):
                j = i
                while j < len(lines) and lines[j].startswith("|"):
                    j += 1
                out.append(self.table(lines[i:j]))
                i = j
            elif self.LIST.match(line):
                block, i = self.list_(lines, i)
                out.append(block)
            else:
                j = i
                while j < len(lines) and lines[j].strip() and not re.match(r"^(#{1,4} |```|>|\||-{3,} *$)", lines[j]) \
                        and not self.LIST.match(lines[j]):
                    j += 1
                out.append(self.paragraph(lines[i:j]))
                i = j
        return "\n".join(out)

    def read(self):
        self.page.html = self.blocks(self.page.text.split("\n"))
        if not self.page.title:
            fail(f"{self.page.path.name}: no title (a # heading)")


# ---------------------------------------------------------------------------------------------------------------------
# The pages

def frame(root, title, body, kind, version, head, description, manual=False):
    return fill((SITE / "page.html").read_text(), "page.html", root=root, title=esc(title), body=body, kind=kind,
                version=esc(version), head=head, description=esc(description), mark=MARK,
                here_manual=' aria-current="page"' if manual else "")


def links_head(root):
    return (f'<link rel="stylesheet" href="{root}editor/src/ui/theme.css">\n'
            f'<link rel="stylesheet" href="{root}site.css">\n'
            f'<script type="module" src="{root}site.js"></script>')


def stage():
    """The front page's room (STAGE) as an SVG on a grid of cells, and its things as the editor's pictures"""
    w, h = len(STAGE[0]), len(STAGE)
    ramp = {"0": "#85775f", "1": "#a5946f", "2": "#cdb983"}
    level = {"0": 0, "1": 1, "2": 2, "s": 0.5, "w": 0}
    parts = [f'<svg viewBox="0 0 {w} {h}" preserveAspectRatio="none" aria-hidden="true" '
             'xmlns="http://www.w3.org/2000/svg"><defs><pattern id="hatch" width="0.25" height="0.25" '
             'patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="0.25" height="0.25" '
             'fill="#050607"/><rect width="0.08" height="0.25" fill="rgba(196,72,66,0.6)"/></pattern>'
             '<pattern id="solid" width="0.3" height="0.3" patternUnits="userSpaceOnUse" '
             'patternTransform="rotate(-45)"><rect width="0.3" height="0.3" fill="#182a22"/><rect width="0.06" '
             'height="0.3" fill="#263d32"/></pattern></defs>']
    for z, row in enumerate(STAGE):
        for x, c in enumerate(row):
            if c in "#D":
                fill_ = "url(#solid)"
            elif c == "p":
                fill_ = "url(#hatch)"
            elif c == "s":
                fill_ = "#94846a"
            else:
                fill_ = ramp.get(c, ramp["0"])
            parts.append(f'<rect x="{x}" y="{z}" width="1.02" height="1.02" fill="{fill_}"/>')
            if c == "w":
                parts.append(f'<rect x="{x}" y="{z}" width="1.02" height="1.02" fill="rgba(48,124,222,0.52)"/>'
                             f'<path d="M{x + 0.15} {z + 0.55}q0.17 -0.12 0.35 0t0.35 0" fill="none" '
                             'stroke="rgba(176,214,255,0.8)" stroke-width="0.05" stroke-linecap="round"/>')
            if c == "s":
                parts.append("".join(f'<path d="M{x + 0.3 + k * 0.22} {z + 0.25}l0.16 0.25-0.16 0.25" fill="none" '
                                     'stroke="rgba(255,255,255,0.85)" stroke-width="0.06" stroke-linecap="round" '
                                     'stroke-linejoin="round"/>' for k in range(2)))
    # the grid, the cliffs between floors of two heights, and the room's walls
    for x in range(1, w):
        parts.append(f'<path d="M{x} 1V{h - 1}" stroke="rgba(44,32,14,0.42)" stroke-width="0.035"/>')
    for z in range(1, h):
        parts.append(f'<path d="M1 {z}H{w - 1}" stroke="rgba(44,32,14,0.42)" stroke-width="0.035"/>')
    for z, row in enumerate(STAGE):
        for x, c in enumerate(row):
            if c not in level:
                continue
            for dx, dz in ((1, 0), (0, 1)):
                o = STAGE[z + dz][x + dx] if z + dz < h and x + dx < w else "#"
                if o in level and level[o] != level[c] and "s" not in (o, c):
                    d = f"M{x + 1} {z}V{z + 1}" if dx else f"M{x} {z + 1}H{x + 1}"
                    parts.append(f'<path d="{d}" stroke="rgba(28,20,8,0.9)" stroke-width="0.09"/>')
                if (o in "#D") != (c in "#D") and o in "#D":
                    d = f"M{x + 1} {z}V{z + 1}" if dx else f"M{x} {z + 1}H{x + 1}"
                    parts.append(f'<path d="{d}" stroke="#e6dfc4" stroke-width="0.07" stroke-linecap="square"/>')
            for dx, dz in ((-1, 0), (0, -1)):
                if STAGE[z + dz][x + dx] in "#D":
                    d = f"M{x} {z}V{z + 1}" if dx else f"M{x} {z}H{x + 1}"
                    parts.append(f'<path d="{d}" stroke="#e6dfc4" stroke-width="0.07" stroke-linecap="square"/>')
    # the connection: from the switch to the door, the editor's line (its ink under, its colour over, an arrow)
    (ax, az), (bx, bz) = [(x + 0.5, z + 0.5) for x, z in STAGE_WIRE]
    cx, cz = (ax + bx) / 2 - 0.9, (az + bz) / 2 + 0.2
    curve = f"M{ax} {az}Q{cx} {cz} {bx} {bz + 0.5}"
    parts.append(f'<path d="{curve}" fill="none" stroke="#0d1014" stroke-width="0.17" stroke-linecap="round"/>'
                 f'<path d="{curve}" fill="none" stroke="#ffd75e" stroke-width="0.09" stroke-linecap="round"/>'
                 f'<path d="M{bx} {bz + 0.42}l-0.2 0.3h0.4z" fill="#ffd75e" stroke="#0d1014" stroke-width="0.04" '
                 'stroke-linejoin="round"/>')
    parts.append("</svg>")
    for name, x, z in STAGE_THINGS:
        parts.append(f'<span class="art" data-art="{name}" style="left: {100 * x / w:.4f}%; top: {100 * z / h:.4f}%">'
                     "</span>")
    return "".join(parts)


def read_manual():
    pages = {p.stem: Page(p) for p in sorted((SITE / "manual").glob("*.md"))}
    if "index" not in pages:
        fail("the manual has no index.md (its contents)")
    names = set(pages)
    for page in pages.values():
        Reader(page, names).read()
    # the order: the contents, index.md's numbered list of the pages ("1. [Its title](page.md): ...")
    order = ["index"]
    for name in re.findall(r"^\d+\. \[[^\]]+\]\(([\w-]+)\.md\)", pages["index"].text, re.M):
        if name in order:
            fail(f"the manual's contents (index.md) list {name}.md twice")
        order.append(name)
    left = names - set(order)
    if left:
        fail(f"the manual's contents (index.md) don't list {', '.join(sorted(left))}")
    for page in pages.values():
        for name, anchor, url in page.links:
            if anchor and anchor not in pages[name].ids:
                fail(f"{page.path.name}: a link to {url}: {name}.md has no heading with that id "
                     f"({', '.join(pages[name].ids)})")
    return [pages[n] for n in order]


def manual_page(pages, k, version):
    page = pages[k]
    toc = []
    for i, p in enumerate(pages):
        here = ' aria-current="page"' if i == k else ""
        sub = ""
        if i == k and p.sections and i:
            sub = "<ol>" + "".join(f'<li><a href="#{hid}">{esc(words)}</a></li>' for hid, words in p.sections) + "</ol>"
        toc.append(f'<li><a href="{p.name}.html"{here}>{esc(p.title)}</a>{sub}</li>')
    nav = []
    if k > 0:
        back = pages[k - 1]
        nav.append(f'<a class="sooner" href="{back.name}.html"><small>Back</small>{esc(back.title)}</a>')
    if k + 1 < len(pages):
        nav.append(f'<a class="later" href="{pages[k + 1].name}.html"><small>Next</small>{esc(pages[k + 1].title)}</a>')
    body = (f'<div class="manual"><nav class="toc" aria-label="the manual"><details open><summary>The manual: every '
            f'page</summary><h2>The manual</h2><ol>{"".join(toc)}</ol></details></nav>'
            f'<article class="doc">\n{page.html}\n<nav class="next" aria-label="the next page">{"".join(nav)}</nav>'
            f"</article></div>")
    title = "MadMoonMaker's manual" if k == 0 else f"{page.title}: MadMoonMaker's manual"
    return frame("../", title, body, "manual-page", version, links_head("../"), page.first[:200], manual=True)


# ---------------------------------------------------------------------------------------------------------------------
# The licenses: each part's version read from where the repository pins it

def vendored():
    """editor/vendor/README.md's table: {package: version}"""
    out = {}
    for line in (EDITOR / "vendor" / "README.md").read_text().split("\n"):
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 5 and re.match(r"^\d+\.\d+\.\d+$", cells[2]):
            out[cells[1]] = cells[2]
    for name in ("preact", "htm", "three", "@fontsource/almendra", "@fontsource/alegreya-sans"):
        if name not in out:
            fail(f"the editor's vendor/README.md names no version of {name}")
    return out


def pyodide_version():
    found = re.search(r'const PYODIDE_VERSION = "([\d.]+)";', (EDITOR / "src" / "kit" / "worker.js").read_text())
    page = re.search(r'const PYODIDE_VERSION = "([\d.]+)";', (HERE / "build.html").read_text())
    if not found or not page:
        fail("no PYODIDE_VERSION in the editor's worker.js or the build page")
    if found.group(1) != page.group(1):
        fail(f"the editor's Pyodide ({found.group(1)}) isn't the build page's ({page.group(1)})")
    return found.group(1)


def emulator_versions():
    pins = HERE / "emulator.py"
    if pins.is_file():
        text = pins.read_text()
        for what, v in EMULATOR.items():
            if v not in text:
                fail(f"the licenses' {what} {v} isn't emulator.py's: put its version in EMULATOR")
    return EMULATOR


def licenses_page(dist, version):
    lib = vendored()
    py = pyodide_version()
    emu = emulator_versions()
    there = dist / "emulator"
    emu_files = sorted(f.name for f in there.iterdir() if f.is_file() and re.search(r"licen[cs]e|copying|sources",
                                                                                    f.name, re.I)) \
        if there.is_dir() else []
    emu_here = ("Its license and the versions' sources, beside it: " +
                ", ".join(f'<a href="../emulator/{esc(n)}">{esc(n)}</a>' for n in emu_files) + "."
                if emu_files else 'Its license and sources are beside it, in <a href="../emulator/">emulator/</a>.')
    rows = [
        ("Pyodide", py, "MPL-2.0", "https://www.mozilla.org/en-US/MPL/2.0/", "https://github.com/pyodide/pyodide",
         "Python in your browser: it runs MadMoonMaker's builder in the maker and the build page. It's fetched from "
         "cdn.jsdelivr.net (its file's hash checked) when the maker starts, not copied into this site."),
        ("Python", f"the one Pyodide {py} brings", "PSF-2.0", "https://docs.python.org/3/license.html",
         "https://github.com/python/cpython", "The language MadMoonMaker's builder is written in, inside Pyodide."),
        ("Preact", lib["preact"], "MIT", "../editor/vendor/LICENSE-preact", "https://github.com/preactjs/preact",
         "Draws the maker's screens."),
        ("htm", lib["htm"], "Apache-2.0", "../editor/vendor/LICENSE-htm", "https://github.com/developit/htm",
         "Lets the maker's screens be written as plain HTML, with no build step."),
        ("three.js", lib["three"], "MIT", "../editor/vendor/LICENSE-three", "https://github.com/mrdoob/three.js",
         "The 3D view of your rooms."),
        ("Almendra", f"{lib['@fontsource/almendra']} (Fontsource's build)", "OFL-1.1",
         "../editor/vendor/LICENSE-almendra", "https://github.com/google/fonts/tree/main/ofl/almendra",
         "The storybook face of the titles, in the maker and on this site. Its files are served from this site, never "
         "fetched from elsewhere."),
        ("Alegreya Sans", f"{lib['@fontsource/alegreya-sans']} (Fontsource's build)", "OFL-1.1",
         "../editor/vendor/LICENSE-alegreya-sans", "https://github.com/huertatipografica/Alegreya-Sans",
         "The face of everything but the titles, in the maker and on this site. Its files are served from this site, "
         "never fetched from elsewhere."),
        ("EmulatorJS", emu["emulatorjs"], "GPL-3.0", "https://www.gnu.org/licenses/gpl-3.0.html",
         "https://github.com/EmulatorJS/EmulatorJS",
         "Plays the game in your browser, in the maker and on the player's page. Its one change here: it doesn't "
         "check online for a newer version. " + emu_here),
        ("mupen64plus-next", f"EmulatorJS's build, {emu['core']}", "GPL-2.0",
         "https://www.gnu.org/licenses/gpl-2.0.html", "https://github.com/EmulatorJS/mupen64plus-libretro-nx",
         "The N64 emulator inside EmulatorJS (a libretro core), as EmulatorJS builds it."),
    ]
    trs = "".join(
        f"<tr><td>{esc(name)}<small>{esc(ver)}</small></td><td>{does}</td><td><a href=\"{esc(lic_url)}\">{esc(lic)}"
        f"</a></td><td><a href=\"{esc(src)}\">{esc(src.replace('https://', ''))}</a></td></tr>"
        for name, ver, lic, lic_url, src, does in rows)
    body = f"""<div class="plain">
<h1>Licenses</h1>
<p>MadMoonMaker {esc(version)} is built with free software made by others. Each part, the version this site has, what
it does here, its license and where its source is:</p>
<div class="table-wrap"><table class="parts"><thead><tr><th>Part</th><th>What it does here</th><th>License</th>
<th>Source</th></tr></thead><tbody>{trs}</tbody></table></div>
<h2>MadMoonMaker itself</h2>
<p>MadMoonMaker is a fan-made tool. It isn't made, endorsed or supported by Nintendo, and it doesn't come with any
game: to make or play a dungeon you need your own copy of Majora's Mask, the US version for the N64. Your copy stays
on your computer. What MadMoonMaker makes and what you share is a patch, a game file of your dungeon alone, which a
player puts on their own copy.</p>
<p>Its pictures and sounds are its own: drawn for it, and played by your browser as notes, with nothing taken from any
game.</p>
</div>"""
    return frame("../", "Licenses: MadMoonMaker", body, "licenses-page", version, links_head("../"),
                 "The free software MadMoonMaker is built with: each part's version, license and source.")


# ---------------------------------------------------------------------------------------------------------------------

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", default=str(MAKER / "out"), help="the runtime's out folder (runtime.bps, runtime.json)")
    p.add_argument("--dist", default=str(HERE / "dist-site"), help="the site's folder, written from nothing")
    a = p.parse_args()
    dist = Path(a.dist)
    subprocess.run([sys.executable, str(HERE / "make-page.py"), "--out", a.out, "--dist", str(dist)], check=True)
    about = json.loads((HERE / "version.json").read_text())
    if about.get("name") != "MadMoonMaker" or not re.match(r"^\d+\.\d+\.\d+$", str(about.get("version"))):
        fail("version.json is {\"name\": \"MadMoonMaker\", \"version\": \"X.Y.Z\"}")
    version = about["version"]
    for name in ("index.html", "manual", "licenses", "404.html", "site.css", "site.js", "icon.svg"):
        if (dist / name).exists():
            fail(f"make-page.py wrote {name}, the site's own")

    lanes = sorted(f.relative_to(EDITOR / "src").as_posix() for f in (EDITOR / "src").glob("*/art.js")
                   if f.parent.name != "ui")
    shutil.copyfile(SITE / "site.css", dist / "site.css")
    (dist / "site.js").write_text(fill((SITE / "site.js").read_text(), "site.js", art_modules=json.dumps(lanes)))
    (dist / "icon.svg").write_text(MARK + "\n")
    (dist / ".nojekyll").write_text("")

    front = fill((SITE / "front.html").read_text(), "front.html", version=esc(version), stage=stage())
    (dist / "index.html").write_text(frame(
        "", "MadMoonMaker: make your own dungeon", front, "front-page", version, links_head(""),
        "MadMoonMaker: make your own dungeons for a classic N64 adventure, in your browser, with no coding, and play "
        "them on your own copy of the game."))

    pages = read_manual()
    (dist / "manual").mkdir()
    for k, page in enumerate(pages):
        (dist / "manual" / f"{page.name}.html").write_text(manual_page(pages, k, version))

    (dist / "licenses").mkdir()
    (dist / "licenses" / "index.html").write_text(licenses_page(dist, version))

    # (the look in the page itself, but for the faces: their files are relative to theme.css, so the page's script
    # links theme.css from the site's root once it has found it, and the faces come with it)
    theme = re.sub(r"@font-face\s*\{[^}]*\}\s*", "", (EDITOR / "src" / "ui" / "theme.css").read_text())
    style = "<style>\n" + theme + "\n" + (SITE / "site.css").read_text() + "\n</style>"
    lost = fill((SITE / "404.html").read_text(), "404.html", mark=MARK)
    (dist / "404.html").write_text(frame("", "No page here: MadMoonMaker", lost, "lost-page", version, style,
                                         "There's no page at this address."))

    missing = [f for f in PLAY_PART if not (dist / f).is_dir()]
    for page in pages:
        for target in page.site_links:
            if not (dist / target).exists() and not any(target.startswith(f) for f in missing):
                fail(f"{page.path.name}: a link to site:{target}, which the site hasn't")
    print(f"make-site: {dist}: MadMoonMaker {version}: the front page, the manual's {len(pages)} pages, the licenses, "
          f"404.html; the editor's pictures from {', '.join(lanes)}" +
          (f"; not yet in it: {', '.join(missing)} (the play part's)" if missing else ""))


if __name__ == "__main__":
    main()
