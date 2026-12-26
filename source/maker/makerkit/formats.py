"""
The project file's format and its versions: "format": "maker-N", N counting up as the format changes. makerkit reads its
own format (FORMAT) and every older one it has a way from: MIGRATIONS holds, for each older format, the function that
makes one of its projects into the next format's (a dict in, a new dict out, the project's own left as it was), run
one after another before the check. A project of a newer format than this makerkit's is one clear error (the app is
older than the project), and so is one with no way from it.

A change to the format is a new FORMAT, a step here from the one before, and the schema (makerkit/schema.py, maker/
schema/) made the new format's.
"""

import copy

from .base import MakerError

PREFIX = "maker-"
FORMAT = "maker-2"

# The format each step starts from: its function makes a project of it into the next format's. maker-2 is the first
# format a project kept: the samples and the app's projects all are, so there's no step yet
MIGRATIONS = {}


def number(name):
    """The format's number (maker-2: 2), or None for a name that isn't a maker format"""
    if not isinstance(name, str) or not name.startswith(PREFIX) or not name[len(PREFIX):].isdigit():
        return None
    return int(name[len(PREFIX):])


def migrate(project):
    """The project in this makerkit's format: as it is when it's already that, else a copy taken through each step from
    its own format up"""
    have = project.get("format")
    n, top = number(have), number(FORMAT)
    if n is None:
        raise MakerError(f"the project's format is {have!r}, not one makerkit reads (this makerkit's is {FORMAT!r})",
                         key="format", code="format-unknown", path=["format"])
    if n > top:
        raise MakerError(f"the project is format {have!r}, newer than this makerkit's {FORMAT!r}: open it in a newer "
                         "version of the maker", code="format-newer", path=["format"])
    if n == top:
        return project
    out = copy.deepcopy(project)
    while n < top:
        step = MIGRATIONS.get(f"{PREFIX}{n}")
        if step is None:
            raise MakerError(f"the project is format {have!r}, and makerkit has no way from {PREFIX}{n} to "
                             f"{PREFIX}{n + 1}", code="format-old", path=["format"])
        out = step(out)
        n += 1
        out["format"] = f"{PREFIX}{n}"
    return out
