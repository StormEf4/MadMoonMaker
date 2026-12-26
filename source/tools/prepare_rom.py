#!/usr/bin/env python3
"""
Checks that a ROM is Majora's Mask (US 1.0) and writes it in .z64 byte order.

Accepts .z64 (big-endian), .v64 (byte-swapped) and .n64 (word-swapped) dumps, compressed (the retail cartridge)
or already decompressed.

Usage: prepare_rom.py <input rom> <output .z64>
Exit code 0 on success, 1 with a plain-English message otherwise.
"""

import array
import hashlib
import sys
from pathlib import Path

# MD5 of the US 1.0 ROM in .z64 byte order
ACCEPTED_MD5 = {
    "2a0a8acb61538235bc1094d297fb6556": "retail",
    "f46493eaa0628827dbd6ad3ecd8d65d6": "decompressed",
}

Z64_MAGIC = b"\x80\x37\x12\x40"
V64_MAGIC = b"\x37\x80\x40\x12"
N64_MAGIC = b"\x40\x12\x37\x80"


def fail(message):
    print(f"error: {message}", file=sys.stderr)
    sys.exit(1)


def to_z64(data):
    magic = data[:4]
    if magic == Z64_MAGIC:
        return data
    if magic == V64_MAGIC:
        swapped = array.array("H", data)
    elif magic == N64_MAGIC:
        swapped = array.array("I", data)
    else:
        fail("this file is not an N64 ROM.")
    swapped.byteswap()
    return swapped.tobytes()


def main():
    if len(sys.argv) != 3:
        fail("usage: prepare_rom.py <input rom> <output .z64>")

    src = Path(sys.argv[1])
    if not src.is_file():
        fail(f"can't find the ROM file '{src}'.")

    data = src.read_bytes()
    if len(data) < 0x40 or len(data) % 4 != 0:
        fail("this file is not an N64 ROM.")

    data = to_z64(data)
    title = data[0x20:0x34].decode("ascii", "replace").strip()
    region = chr(data[0x3E])
    md5 = hashlib.md5(data).hexdigest()

    if md5 not in ACCEPTED_MD5:
        if "ZELDA MAJORA" in title.upper():
            if region != "E":
                fail(
                    "this is Majora's Mask, but not the North American (US) version. "
                    "The mod needs the US 1.0 ROM."
                )
            fail(
                "this is the US Majora's Mask, but not an unmodified 1.0 dump "
                "(it may be a different revision, a hack or a bad dump). The mod needs the original US 1.0 ROM."
            )
        fail(f"this ROM is '{title}', not Majora's Mask (US).")

    Path(sys.argv[2]).write_bytes(data)
    print(f"ROM OK: Majora's Mask US 1.0 ({ACCEPTED_MD5[md5]})")


if __name__ == "__main__":
    main()
