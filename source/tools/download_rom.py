#!/usr/bin/env python3
"""
Downloads a ROM for the GitHub build from a share link, and says what it is.

Usage: download_rom.py [--kind mm|oot|sm64] [--optional] <output file>

The link is read from the environment: ROM_URL for your Majora's Mask ROM (--kind mm, the default), OOT_ROM_URL for
your Ocarina of Time ROM (--kind oot), SM64_ROM_URL for your Super Mario 64 ROM (--kind sm64): the build-patch
workflow's secrets (docs/github-build.md, "The secrets"). It is never printed, so it stays out of the build logs.

Understands Google Drive and Dropbox share links as well as direct download links, and unpacks .zip files. What came
down is identified by tools/fillkit.py (the patcher's own identify: the sha1 of its .z64 form, else its header's game,
region and revision) and printed by name and version, never a byte:
- Majora's Mask: any ROM whose header says Majora's Mask is kept (the build's tools/prepare_rom.py checks it is the US
  one); another game is refused with what it is.
- Ocarina of Time and Super Mario 64: only the exact US 1.0 and US dumps the mod's pieces are read from (fillkit's
  KNOWN_ROMS) are kept, as the build checks each piece's program against them (tools/foreign.py verify); another
  version is refused with what it is and what the mod needs.

--optional: with no link set, writes nothing and exits 0 with a notice (the OoT and Mario 64 ROMs: a build without
them makes the same patch, its pieces of those games unfilled and unchecked). A link that's set but fails, or gives
the wrong game, still exits 1, and writes nothing.

The link is never printed, nor any part of it: a link that isn't a web link (https://..., no spaces) is refused before
anything is fetched, and every failure of the fetch is told by its kind (an HTTP status, the network's own words when
they hold nothing of the link), never by the exception's text or a traceback, which would carry the link rewritten
(a Dropbox link's dl=0 made dl=1, which GitHub's masking of the secret wouldn't hide). tools/test_download_rom.py
tries each way on made-up links, with no network.
"""

import argparse
import io
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fillkit  # noqa: E402 - the patcher's identify: the mod's one way of telling a ROM

ROM_EXTENSIONS = (".z64", ".n64", ".v64")
N64_MAGICS = (b"\x80\x37\x12\x40", b"\x37\x80\x40\x12", b"\x40\x12\x37\x80")
# Each kind's secret
SECRETS = {"mm": "ROM_URL", "oot": "OOT_ROM_URL", "sm64": "SM64_ROM_URL"}
# A link this script fetches: a web link and nothing else, with no space or control character (urllib raises on any
# other with the link in its message)
WEB_LINK = re.compile(r"https?://[^\s\x00-\x1f\x7f]+", re.I)


def fail(message):
    print(f"error: {message}", file=sys.stderr)
    sys.exit(1)


def direct_link(url):
    # Google Drive: https://drive.google.com/file/d/<id>/view?usp=sharing or ...open?id=<id>
    match = re.search(r"drive\.google\.com/(?:file/d/|open\?id=|uc\?(?:.*&)?id=)([\w-]+)", url)
    if match:
        # confirm=t skips the "too large to scan for viruses" page
        return f"https://drive.usercontent.google.com/download?id={match.group(1)}&export=download&confirm=t"

    # Dropbox: dl=0 shows a web page, dl=1 downloads the file
    if "dropbox.com" in url:
        if re.search(r"[?&]dl=0", url):
            return re.sub(r"([?&])dl=0", r"\1dl=1", url)
        if not re.search(r"[?&]dl=1", url):
            return url + ("&" if "?" in url else "?") + "dl=1"

    return url


def link_pieces(*links):
    """The parts of the links a message mustn't hold: each whole, and its host, path and query (any of 4 characters or
    more)"""
    pieces = set()
    for link in links:
        pieces.add(link)
        parts = urllib.parse.urlsplit(link)
        pieces |= {parts.netloc, parts.path, parts.query, parts.path + "?" + parts.query}
    return {p for p in pieces if len(p) >= 4}


def safe_words(why, pieces):
    """What a failure was, in words that hold nothing of the link: an OSError's own words (the network's: "Name or
    service not known", "Connection refused") or a URLError's reason given as words, else the exception's kind"""
    words = why if isinstance(why, str) else why.strerror if isinstance(why, OSError) else None
    if not isinstance(words, str) or not words or any(p in words for p in pieces):
        return type(why).__name__ if isinstance(why, BaseException) else "URLError"
    return words


def download(url, secret):
    """The ROM's bytes from the link (a .zip's one ROM unpacked); fails with a message that never names the link"""
    if not WEB_LINK.fullmatch(url):
        fail(f"the {secret} link isn't a web link: it must start with https:// and hold no spaces (a Google Drive or "
             "Dropbox share link, or a direct download link).")
    link = direct_link(url)
    pieces = link_pieces(url, link)
    try:
        request = urllib.request.Request(link, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(request, timeout=300) as response:
            data = response.read()
    except urllib.error.HTTPError as e:
        fail(f"the download failed (HTTP {e.code}). Check that the link in {secret} is shared with 'anyone with the "
             "link'.")
    except urllib.error.URLError as e:
        fail(f"the {secret} download failed ({safe_words(e.reason, pieces)}).")
    except Exception as e:  # noqa: BLE001 - any other failure, told by its kind: its text may hold the link
        fail(f"the {secret} download failed ({safe_words(e, pieces)}).")

    if data[:2] == b"PK":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                roms = [name for name in archive.namelist() if name.lower().endswith(ROM_EXTENSIONS)]
                if len(roms) != 1:
                    fail(f"the .zip file {secret} links to should contain exactly one .z64, .n64 or .v64 ROM.")
                data = archive.read(roms[0])
        except (zipfile.BadZipFile, OSError, RuntimeError, ValueError) as e:
            fail(f"the .zip file {secret} links to can't be read ({type(e).__name__}).")
        print("Unpacked the ROM from the .zip file")

    if data[:4] not in N64_MAGICS:
        if data.lstrip()[:1] == b"<":
            fail(
                f"the {secret} link opened a web page instead of the ROM. Make sure the file is shared with "
                "'anyone with the link', and use a Google Drive or Dropbox share link."
            )
        fail(f"the {secret} download is not an N64 ROM (.7z and .rar archives are not supported, use .zip or the ROM "
             "itself).")
    return data


def check_kind(data, kind, secret):
    """What the download is (fillkit.identify), refused when it isn't the game (and, for OoT and Mario 64, the exact
    dump) this kind needs: a line naming what it is"""
    info = fillkit.identify(data, f"the {secret} download")
    want = f"{fillkit.GAME_NAMES[kind]} ({fillkit.NEEDED[kind]})"
    if info.game != kind or info.mod:
        fail(f"{info.describe()}; {secret} should link to your {want} ROM.")
    if kind != "mm" and not info.exact:
        dump = [sha for sha, (game, _v) in fillkit.KNOWN_ROMS.items() if game == kind][0]
        fail(f"{info.describe()}. The mod's pieces of {fillkit.GAME_NAMES[kind]} are read from {want}: the build "
             f"checks each piece against that dump (sha1 {dump}), so {secret} should link to it.")
    return info


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--kind", choices=sorted(SECRETS), default="mm", help="which ROM: its secret names its link")
    p.add_argument("--optional", action="store_true", help="no link set: a notice, nothing written, exit 0")
    p.add_argument("out", help="the file to write")
    args = p.parse_args()

    secret = SECRETS[args.kind]
    url = os.environ.get(secret, "").strip()
    if not url:
        if args.optional:
            print(f"notice: the {secret} secret is not set: this build has no {fillkit.GAME_NAMES[args.kind]} ROM. "
                  "The patch is the same; its pieces of that game aren't filled or checked in this run, and the play "
                  "test plays without them (docs/github-build.md, \"The secrets\").")
            return
        fail(
            f"the {secret} secret is not set. Add it under Settings > Secrets and variables > Actions "
            "(see docs/github-build.md)."
        )

    data = download(url, secret)
    info = check_kind(data, args.kind, secret)
    Path(args.out).write_bytes(data)
    order = "" if info.order == "z64" else ", " + fillkit.ORDER_NAMES[info.order]
    exact = ", the exact dump" if info.exact else ""
    print(f"Downloaded {info.label()} ({len(data) // (1024 * 1024)} MB{order}{exact})")


if __name__ == "__main__":
    main()
