#!/usr/bin/env python3
"""
The docs' references check: every pointer into a doc names a section that's there, and every link between the docs
leads somewhere.

A code comment, a script's message, a template or a doc sends its reader to a section by name: a doc's path, a comma
and the heading in quotes (the play test's section of how-it-works.md, say). When a doc's sections move or are renamed,
those pointers go stale without a word. This check reads every text file of the repo (but the ROM's folder and git's)
and finds:
- every such reference: a path ending in `.md` (under docs/, a doc's bare name in or after a docs path, CLAUDE.md,
  README.md, or a markdown link to one) followed by `, "`, `'s "`, ` ("` or ` "` and a quoted phrase, the phrase
  allowed to run onto the next line of a comment (or, in code, of a string broken across lines); more quoted phrases
  joined to it by a comma, `and` or `or` name sections of the same file. Each phrase
  must be a heading of that file (backticks and emphasis left out), or the start of one: a phrase that names where a
  section's heading begins counts, ended at a word's end;
- every relative markdown link in the repo's markdown files (`[text](target)`, and a reference-style
  `[name]: target`): its file must exist, and an anchor (`#...`) into a markdown file must be one of its headings'
  anchors as GitHub makes them (lower case, punctuation left out, spaces to hyphens, a repeat given `-1`, `-2`...), or
  an `id`/`name` an HTML tag in it gives.
Code blocks and inline code in markdown are skipped for links, never for references (a reference in backticks still
points somewhere). A path that names no file of the repo is no doc's reference and is left alone.

Usage: check_doc_refs.py [repo dir]   (the mod's checkout: the directory above tools/ by default)
"""

import os
import re
import sys
from pathlib import Path

SKIP_DIRS = {".git", "rom", "decomp", "node_modules", "__pycache__", "build"}
TEXT_SUFFIXES = {".md", ".c", ".h", ".in", ".py", ".sh", ".def", ".inc", ".s", ".yml", ".yaml", ".json", ".txt",
                 ".bat", ".cfg", ".toml", ".ld", ".mk", ""}

# A doc's path, then how a section is named after it
REF_START = re.compile(r"(?:\]\((?P<link>[^)#\s]+\.md)(?:#[^)\s]*)?\)|(?<![\w.-])(?P<path>(?:[\w.-]+/)*[\w-]+\.md))"
                       r"(?P<sep>,|'s| \(| (?=\"))")
# What carries a comment onto its next line: whitespace, then a comment's marker
CONTINUATION = re.compile(r"[ \t]*(?://+|/\*+|\*+(?!\*)|#+|;+|REM\b|::|--)?[ \t]*")
# Joins another quoted phrase to the last one (after the spaces, or a comment's line break): a comma, "and", "or"
JOIN = re.compile(r",(?:[ \t]*(?:and|or)\b)?|(?:and|or)\b")
# A string literal broken across lines in C or Python: its end, the next line's start
LITERAL_BREAK = re.compile(r'"[ \t]*\n[ \t]*[fr]?"')
MAX_PHRASE = 160


def skip_gap(text, i, code=False):
    """Skips spaces from i, and one line break with the next line's comment marker (in code, a string literal broken
    there too); returns the new index."""
    n = len(text)
    while i < n and text[i] in " \t":
        i += 1
    if i < n and text[i] == "\n":
        i = CONTINUATION.match(text, i + 1).end()
    elif code:
        m = LITERAL_BREAK.match(text, i)
        if m:
            i = m.end()
    return i


def read_phrase(text, i, code=False):
    """Reads a quoted phrase starting at text[i] (a quote, or in code an escaped one); returns (phrase, end) or
    None."""
    escaped = code and text.startswith('\\"', i)
    if escaped:
        i += 2
    elif i < len(text) and text[i] == '"':
        i += 1
    else:
        return None
    out = []
    start = i
    while i < len(text) and i - start < MAX_PHRASE:
        c = text[i]
        if escaped and c == "\\" and text.startswith('\\"', i):
            return "".join(out), i + 2
        if c == '"':
            m = LITERAL_BREAK.match(text, i) if escaped else None
            if not m:
                return "".join(out), i + 1
            i = m.end()
            continue
        if c == "\n":
            i = CONTINUATION.match(text, i + 1).end()
            if out and out[-1] != " ":
                out.append(" ")
            continue
        out.append(c)
        i += 1
    return None


def norm_heading(text):
    """A heading's or phrase's words as they're compared: links to their text, no backticks, emphasis or escapes."""
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = text.replace("`", "").replace("**", "").replace("\\", "")
    text = re.sub(r"(?<!\w)[*_]([^*_]+)[*_](?!\w)", r"\1", text)
    return " ".join(text.split())


def strip_fences(lines):
    """Yields (line number, line, in a fenced code block)."""
    fence = None
    for no, line in enumerate(lines, 1):
        m = re.match(r"\s*(```+|~~~+)", line)
        if m:
            mark = m.group(1)[:3]
            if fence is None:
                fence = mark
                yield no, line, True
                continue
            if mark == fence:
                fence = None
                yield no, line, True
                continue
        yield no, line, fence is not None


def github_slug(heading, seen):
    text = norm_heading(heading).strip().lower()
    slug = re.sub(r"[^\w\- ]", "", text).replace(" ", "-")
    count = seen.get(slug, 0)
    seen[slug] = count + 1
    return slug if count == 0 else f"{slug}-{count}"


class Doc:
    def __init__(self, path):
        self.path = path
        self.headings = []
        self.anchors = set()
        seen = {}
        text = path.read_text(encoding="utf-8", errors="replace")
        for _, line, fenced in strip_fences(text.splitlines()):
            if fenced:
                continue
            m = re.match(r" {0,3}#{1,6}\s+(.*?)\s*#*\s*$", line)
            if m:
                self.headings.append(norm_heading(m.group(1)))
                self.anchors.add(github_slug(m.group(1), seen))
        for m in re.finditer(r"<[a-zA-Z][^>]*\b(?:id|name)\s*=\s*[\"']([^\"']+)[\"']", text):
            self.anchors.add(m.group(1))

    def has_section(self, phrase):
        phrase = norm_heading(phrase).rstrip(".,;:")
        if not phrase:
            return False
        for heading in self.headings:
            if heading == phrase:
                return True
            if heading.startswith(phrase) and not (heading[len(phrase)].isalnum() and phrase[-1].isalnum()):
                return True
        return False


class Checker:
    def __init__(self, root):
        self.root = root
        self.docs = {}
        self.errors = []
        self.refs = 0
        self.links = 0

    def doc(self, path):
        path = path.resolve()
        if path not in self.docs:
            self.docs[path] = Doc(path) if path.is_file() else None
        return self.docs[path]

    def rel(self, path):
        return os.path.relpath(path, self.root)

    def resolve_doc(self, name, source):
        """The file a reference's path names, or None when it names no file of the repo."""
        if "/" in name:
            candidates = [self.root / name, source.parent / name]
        else:
            candidates = [source.parent / name, self.root / "docs" / name, self.root / name]
        for c in candidates:
            if c.is_file():
                return c.resolve()
        return None

    def check_refs(self, path, text):
        for m in REF_START.finditer(text):
            name = m.group("link") or m.group("path")
            target = self.resolve_doc(name, path)
            if target is None:
                continue
            code = path.suffix != ".md"
            got = read_phrase(text, skip_gap(text, m.end(), code), code)
            line = text.count("\n", 0, m.start()) + 1
            while got is not None:
                phrase, end = got
                self.refs += 1
                doc = self.doc(target)
                if not doc.has_section(phrase):
                    self.errors.append(f"{self.rel(path)}:{line}: {name}, \"{phrase}\": no heading of "
                                       f"{self.rel(target)} is or begins with it")
                j = JOIN.match(text, skip_gap(text, end, code))
                if not j:
                    break
                got = read_phrase(text, skip_gap(text, j.end(), code), code)

    def check_links(self, path, text):
        lines = text.splitlines()
        for no, line, fenced in strip_fences(lines):
            if fenced:
                continue
            bare = re.sub(r"(`+).*?\1", "", line)
            targets = [m.group(1) for m in re.finditer(r"\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)", bare)]
            ref_def = re.match(r" {0,3}\[[^\]]+\]:\s*<?(\S+?)>?(?:\s|$)", bare)
            if ref_def:
                targets.append(ref_def.group(1))
            for target in targets:
                if re.match(r"[a-zA-Z][\w+.-]*:", target) or target.startswith("//"):
                    continue
                self.links += 1
                file_part, _, anchor = target.partition("#")
                if file_part:
                    dest = (path.parent / file_part).resolve()
                    if not dest.exists():
                        self.errors.append(f"{self.rel(path)}:{no}: link to {target}: no file {self.rel(dest)}")
                        continue
                else:
                    dest = path.resolve()
                if anchor and dest.suffix == ".md":
                    doc = self.doc(dest)
                    if anchor not in doc.anchors:
                        self.errors.append(f"{self.rel(path)}:{no}: link to {target}: {self.rel(dest)} has no "
                                           f"heading with the anchor #{anchor}")

    def run(self):
        for dirpath, dirnames, filenames in os.walk(self.root):
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".") or d == ".github")
            for name in sorted(filenames):
                path = Path(dirpath) / name
                if path.suffix not in TEXT_SUFFIXES or path.resolve() == Path(__file__).resolve():
                    continue
                try:
                    text = path.read_text(encoding="utf-8")
                except (UnicodeDecodeError, OSError):
                    continue
                self.check_refs(path, text)
                if path.suffix == ".md":
                    self.check_links(path, text)
        return self.errors


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent).resolve()
    checker = Checker(root)
    errors = checker.run()
    for e in errors:
        print(f"error: {e}", file=sys.stderr)
    if errors:
        print(f"{len(errors)} broken of {checker.refs} section references and {checker.links} links between the "
              "docs: point each at its section's heading as it is now (or the doc's heading back)", file=sys.stderr)
        sys.exit(1)
    print(f"check_doc_refs: {checker.refs} section references and {checker.links} links, all found")


if __name__ == "__main__":
    main()
