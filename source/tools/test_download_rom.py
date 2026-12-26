#!/usr/bin/env python3
"""
tools/download_rom.py's own test (docs/github-build.md, "The secrets"): a link is never printed, nor any part of it,
whatever goes wrong, on made-up links and with no network (the fetch is replaced by one that fails each way a real
one can). The secrets' links are the user's: GitHub masks a secret's exact text in the logs, but not a link rewritten
(a Dropbox link's dl=0 made dl=1), so the script never prints what it fetched.

- a link that isn't a web link (no scheme, another scheme, a space in it) refused before anything is fetched, saying
  so, the link's token nowhere in the output, nothing written;
- each way the fetch can fail (an HTTP status, the network's words, urllib's own errors whose text holds the link, a
  ValueError or any other exception carrying it, a broken .zip) told by its kind, never with the link;
- no link set: --optional a notice and exit 0, else exit 1.

Usage: test_download_rom.py
"""

import contextlib
import http.client
import io
import os
import subprocess
import sys
import tempfile
import urllib.error
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "download_rom.py"
sys.path.insert(0, str(HERE))
import download_rom  # noqa: E402

TOKEN = "FAKETOKEN123xyz"
LINKS = {
    "no scheme": f"www.dropbox.com/s/{TOKEN}/oot.z64?dl=0",
    "another scheme": f"ftp://files.example.com/{TOKEN}/oot.z64",
    "a space in it": f"https://www.dropbox.com/s/{TOKEN} x/oot.z64?dl=0",
    "a control character": f"https://www.dropbox.com/s/{TOKEN}\x01/oot.z64",
}
WEB = f"https://www.dropbox.com/s/{TOKEN}/oot.z64?dl=0"
SECRETS = ("ROM_URL", "OOT_ROM_URL", "SM64_ROM_URL")
FAILS = []


def check(cond, what):
    if not cond:
        FAILS.append(what)
        print(f"error: {what}", file=sys.stderr)


def run(env_link, *args):
    """download_rom.py run as CI runs it (a fresh interpreter, -I), its secret set to env_link: (exit, output)"""
    env = {k: v for k, v in os.environ.items() if k not in SECRETS}
    if env_link is not None:
        env["OOT_ROM_URL"] = env_link
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "oot-rom"
        p = subprocess.run([sys.executable, "-I", str(SCRIPT), "--kind", "oot", *args, str(out)], env=env,
                           capture_output=True, text=True, timeout=60)
        return p.returncode, p.stdout + p.stderr, out.exists()


def in_process(fetch):
    """download_rom.download on WEB with urlopen replaced by fetch: (exit code, output)"""
    real = download_rom.urllib.request.urlopen
    download_rom.urllib.request.urlopen = fetch
    buf = io.StringIO()
    code = 0
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            download_rom.download(WEB, "OOT_ROM_URL")
    except SystemExit as e:
        code = e.code
    except Exception as e:  # noqa: BLE001 - one the script let through: a failure, its text unprinted
        code, buf = None, io.StringIO(f"uncaught {type(e).__name__}")
    finally:
        download_rom.urllib.request.urlopen = real
    return code, buf.getvalue()


def raising(exc):
    def fetch(request, timeout=None):
        raise exc
    return fetch


class Response:
    def __init__(self, data):
        self.data = data

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self):
        return self.data


def main():
    # Not a web link: refused before any fetch, the link nowhere
    for what, link in LINKS.items():
        code, text, wrote = run(link, "--optional")
        check(code == 1 and "isn't a web link" in text and TOKEN not in text and "Traceback" not in text and not wrote,
              f"a link with {what}: refused, never printed (exit {code}, {'the token printed' if TOKEN in text else ''}"
              f"{', a traceback' if 'Traceback' in text else ''}{', a file written' if wrote else ''})")
    # No link set
    code, text, wrote = run(None, "--optional")
    check(code == 0 and "notice:" in text and not wrote, f"no link with --optional: a notice, exit 0 (exit {code})")
    code, text, wrote = run(None)
    check(code == 1 and "not set" in text and not wrote, f"no link without --optional: exit 1 (exit {code})")
    # Each way the fetch fails, the link's text in the exception: told by its kind only
    direct = download_rom.direct_link(WEB)
    cases = [
        ("an HTTP status", urllib.error.HTTPError(direct, 404, f"Not Found: {direct}", None, None), "HTTP 404"),
        ("the network's words", urllib.error.URLError(OSError(-2, "Name or service not known")),
         "Name or service not known"),
        ("the network's words holding the link", urllib.error.URLError(OSError(5, f"refused {direct}")), "OSError"),
        ("urllib's reason as words", urllib.error.URLError(f"unknown url type: {direct}"), "URLError"),
        ("urllib's ValueError", ValueError(f"unknown url type: {direct!r}"), "ValueError"),
        ("http.client's InvalidURL", http.client.InvalidURL(f"URL can't contain control characters. {direct!r}"),
         "InvalidURL"),
        ("a timeout", TimeoutError(), "TimeoutError"),
        ("a read cut short", http.client.IncompleteRead(b"\x80\x37", 100), "IncompleteRead"),
        ("anything else", RuntimeError(direct), "RuntimeError"),
    ]
    for what, exc, says in cases:
        code, text = in_process(raising(exc))
        check(code == 1 and says in text and TOKEN not in text, f"the fetch failing with {what}: told as {says!r}, "
              f"the link never printed (exit {code}{', the token printed' if TOKEN in text else ''})")
    # A .zip that isn't one
    code, text = in_process(lambda request, timeout=None: Response(b"PK\x03\x04" + b"\0" * 64))
    check(code == 1 and "can't be read" in text and TOKEN not in text, f"a broken .zip: refused (exit {code})")
    if FAILS:
        sys.exit(f"{len(FAILS)} of download_rom.py's tests failed")
    print(f"== download_rom.py: {len(LINKS)} links that aren't web links refused, {len(cases) + 1} failed fetches "
          "told by their kind, no link printed")


if __name__ == "__main__":
    main()
