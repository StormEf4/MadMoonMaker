#!/usr/bin/env python3
"""
tools/stale_objects.py on a tiny decomp the test makes (no ROM): a header's change takes the objects of the C files that
include it, directly or through another header, and no other; with no record yet, a header newer than an object does.

Usage: test_stale_objects.py
"""

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stale_objects  # noqa: E402

FILES = {
    "include/a.h": '#include "b.h"\n', "include/b.h": "#define B 1\n", "src/own.h": "#define OWN 1\n",
    "src/one.c": '#include "a.h"\n', "src/two.c": '# include "own.h"\n', "src/none.c": "int none;\n",
    "src/gone.c": '#include "not_there.h"\n',
}


def names(decomp):
    return [obj.stem for obj, _ in stale_objects.stale(decomp)[0]]


def main():
    with tempfile.TemporaryDirectory() as d:
        decomp = Path(d)
        for name, text in FILES.items():
            (decomp / name).parent.mkdir(parents=True, exist_ok=True)
            (decomp / name).write_text(text)
            os.utime(decomp / name, (1000, 1000))
        objects = {n: decomp / "build/n64-us/src" / f"{n}.o" for n in ("one", "two", "none", "gone")}

        def compiled(at):
            for obj in objects.values():
                obj.parent.mkdir(parents=True, exist_ok=True)
                obj.write_bytes(b"")
                os.utime(obj, (at, at))

        def run():
            sys.argv = ["stale_objects.py", str(decomp)]
            assert stale_objects.main() == 0

        # No record yet: by their times
        compiled(2000)
        assert names(decomp) == [], names(decomp)
        os.utime(decomp / "include/b.h", (3000, 3000))
        assert names(decomp) == ["one"], names(decomp)
        run()
        assert not objects["one"].exists() and objects["two"].exists() and objects["none"].exists()
        # With one: by what they hold, whatever their times
        compiled(2000)
        os.utime(decomp / "src/own.h", (4000, 4000))
        assert names(decomp) == [], names(decomp)
        (decomp / "src/own.h").write_text("#define OWN 2\n")
        os.utime(decomp / "src/own.h", (1000, 1000))
        assert names(decomp) == ["two"], names(decomp)
        run()
        assert not objects["two"].exists() and objects["one"].exists()
        compiled(2000)
        assert names(decomp) == [], names(decomp)
        # A file that includes a new one that wasn't there
        (decomp / "src/not_there.h").write_text("int there;\n")
        assert names(decomp) == ["gone"], names(decomp)
    print("Stale objects: a changed header takes the objects that include it, and no other")


if __name__ == "__main__":
    main()
