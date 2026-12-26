"""
makerkit's errors and warnings (every module's), each with the place in the project it's about.

A check reports every problem it can find in one pass. Each is a diagnostic:
  {"level": "error" or "warning", "code": a stable short name, "path": the JSON Pointer (RFC 6901) of the project value
   it's about ("/scenes/0/rooms/2/put/1/actor"), "message": plain words for the project's author}
What reads the project says where it's reading: `at(*keys)` adds keys to the path while a block runs, and `guard(*keys)`
does that and also catches the block's error, keeps it, and goes on after the block (a bad room doesn't hide another
room's problems). `need(cond, text, key=...)` raises an error about the value at the path plus `key`; `warn(text,
key=...)` keeps a warning there. A guard's `topic` ("room", "door", a put's kind...) names its problems' codes: the
topic and the key ("room.box"), unless a need gives its own code ("flag-unknown").

    with guard("scenes", 0, "rooms", 2, topic="room"):
        need(isinstance(box, list), "its box is [x0, z0, x1, z1]", key="box")

A new module (a room's writer, a part) reports through these, and its errors and warnings are the app's like every
other's. The report being written is the module's own state while a check runs (`checking()`); outside one, need
still raises and warn keeps its text in WARNINGS.
"""

BACK = "back"  # Of a thing hung on a wall, the way to the wall: makerkit's own (rooms.py says it to things.py)
WARNINGS = []  # Every warning's text, as it was before diagnostics (kept for the app's older code)


class MakerError(Exception):
    """What makerkit can't write: a project that asks for something the runtime can't do, or a ROM that isn't the
    runtime's. Its text is for the project's author (the app shows it as it is); `path` the JSON Pointer of the value
    it's about, `code` its stable short name; `diagnostics` (set as a check that found it gives up) every problem the
    check found, this one among them"""

    def __init__(self, text, key=None, code=None, path=None):
        super().__init__(text)
        report = _REPORT
        self.path = pointer(path) if path is not None else report.pointer(key) if report else pointer(_keys(key))
        self.code = code or (report.code(key) if report else _code(None, key))
        self.diagnostics = []


class Quiet(MakerError):
    """A block that can't go on because of a problem already kept (a door into a room that couldn't be read): a guard
    stops it without a second error"""


class Report:
    """One check's diagnostics, and the path of what's being read"""

    def __init__(self):
        self.stack = []  # [(keys, topic)]: each at() or guard() inside the one before
        self.diagnostics = []

    def keys(self, key=None):
        out = []
        for keys, _ in self.stack:
            out += keys
        return out + _keys(key)

    def pointer(self, key=None):
        return pointer(self.keys(key))

    def code(self, key=None):
        topic = next((t for _, t in reversed(self.stack) if t), None)
        return _code(topic, key)

    def add(self, level, code, path, message):
        d = {"level": level, "code": code, "path": path, "message": message}
        if d not in self.diagnostics:
            self.diagnostics.append(d)
        return d

    @property
    def errors(self):
        return [d for d in self.diagnostics if d["level"] == "error"]

    @property
    def warnings(self):
        return [d for d in self.diagnostics if d["level"] == "warning"]


_REPORT = None


def report():
    """The report being written (None outside a check)"""
    return _REPORT


class checking:
    """`with checking() as rep:` a check's report, the one need, warn, at and guard write to while it runs"""

    def __init__(self, rep=None):
        self.rep = rep or Report()

    def __enter__(self):
        global _REPORT
        self.before, _REPORT = _REPORT, self.rep
        return self.rep

    def __exit__(self, *exc):
        global _REPORT
        _REPORT = self.before
        return False


class at:
    """`with at("rooms", 2):` the keys added to the path while the block runs (its topic, if given, names its codes)"""

    def __init__(self, *keys, topic=None, path=None):
        self.keys, self.topic, self.path = [k for k in keys if k is not None], topic, path
        self.failed = False

    def __enter__(self):
        if _REPORT is not None:
            # (`path`, a whole list of keys from the project's top, in place of the path so far)
            self.saved = _REPORT.stack
            if self.path is not None:
                _REPORT.stack = []
            _REPORT.stack = _REPORT.stack + [((self.path or []) + self.keys, self.topic)]
        return self

    def __exit__(self, kind, err, tb):
        if _REPORT is not None:
            _REPORT.stack = self.saved
        return False


class guard(at):
    """`with guard("rooms", 2, topic="room") as g:` as at(), and an error inside the block is kept (g.failed) and the
    check goes on after it. Outside a check it's at(): the error goes on up"""

    def __exit__(self, kind, err, tb):
        path = _REPORT.pointer() if _REPORT is not None else None
        super().__exit__(kind, err, tb)
        if kind is None or _REPORT is None:
            return False
        if issubclass(kind, MakerError):
            self.failed = True
            if not isinstance(err, Quiet):
                _REPORT.add("error", err.code, err.path, str(err))
            return True
        if issubclass(kind, UNREADABLE):
            # A value of the wrong kind that the code read before checking it (a word where a number goes): one error
            # where it is, as the check's own would be
            self.failed = True
            what = f"{err.args[0]!r} is missing" if kind is KeyError and err.args else str(err)
            _REPORT.add("error", _code(self.topic, "unreadable"), path, f"a value here isn't one makerkit can read "
                                                                         f"({what})")
            return True
        return False


# What reading a value of the wrong kind raises before a check of its own can say so (int("big"), a list's [3])
UNREADABLE = (ValueError, TypeError, KeyError, IndexError, AttributeError)


def need(cond, text, key=None, code=None):
    """`text` an error, unless `cond`: about the value at the path, plus `key` (a key or a list of them)"""
    if not cond:
        raise MakerError(text, key=key, code=code)


def warn(text, key=None, code=None):
    """A warning for the project's author, about the value at the path plus `key`: kept in the check's report (and its
    text in WARNINGS)"""
    WARNINGS.append(text)
    if _REPORT is not None:
        _REPORT.add("warning", code or _REPORT.code(key), _REPORT.pointer(key), text)


def error(text, key=None, code=None, path=None):
    """An error kept without stopping (what a check finds that its code can go on past); outside a check, raised"""
    e = MakerError(text, key=key, code=code, path=path)
    if _REPORT is None:
        raise e
    _REPORT.add("error", e.code, e.path, text)


def pointer(keys):
    """The JSON Pointer (RFC 6901) of a list of keys"""
    if isinstance(keys, str):
        return keys
    return "".join("/" + str(k).replace("~", "~0").replace("/", "~1") for k in keys)


def _keys(key):
    if key is None:
        return []
    return list(key) if isinstance(key, (list, tuple)) else [key]


def _code(topic, key):
    last = next((k for k in reversed(_keys(key)) if isinstance(k, str)), None)
    if topic and last:
        return f"{topic}.{last}"
    return topic or last or "project"


def u16(v):
    return int(v) & 0xFFFF


def s16(v, what="a number", key=None):
    v = int(round(v))
    if not -0x8000 <= v <= 0x7FFF:
        raise MakerError(f"{what} {v} doesn't fit the game's 16 bits (-32768 to 32767)", key=key)
    return v
