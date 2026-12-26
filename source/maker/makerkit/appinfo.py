"""
The editor's own calls (maker/web/editor/README.md, "Adding to it"): what the editor asks makerkit in its worker
beyond api.py's check, build and place. A module of makerkit's lists its app calls in APP_CALLS, and the editor calls
one as kit.call("appinfo.info"): the worker runs info(S), S its state (S.manifest the runtime's Runtime, S.plain the
maker's ROM as .z64 bytes or None, S.bps runtime.bps). Answers are JSON-able (and bytes).
"""

from .formats import FORMAT

APP_CALLS = ("info",)


def info(S):
    """Which runtime the editor's makerkit writes for, and the project format it reads and writes"""
    m = S.manifest
    return {"runtime": m.m["id"], "parts": list(m.parts), "format": FORMAT, "rom": S.plain is not None,
            "runtime_patch": len(S.bps) if S.bps is not None else 0}
