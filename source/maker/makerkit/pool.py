"""
The pool (mod_maker.h): everything of a project but its scene and room files in one file of the ROM, uncompressed,
read by the runtime a piece at a time. Its header (0x200 bytes, format 3) names the places of the maker's scenes'
files (their VROMs: each a file of its own, files.py) and each part of the pool as a span of it: the text bank and the
tables of records. Every span starts on 16 bytes.
"""

import struct

from .base import MakerError, need

HEADER_SIZE = 0x200
MAGIC = 0x4D4B5233  # "MKR3", mod_maker.h's MOD_MAKER_MAGIC
FORMAT = 3  # mod_maker.h's MOD_MAKER_FORMAT: 3, the scenes' and rooms' files are files of their own


class Pool:
    def __init__(self, runtime):
        self.runtime = runtime
        self.data = bytearray(HEADER_SIZE)
        self.scenes = {}   # the maker's scene number -> ((vromStart, vromEnd) of its file, titleTextId, drawConfig, on)
        self.tables = {}   # table id -> (offset, count, size)
        self.text = (0, 0)
        self.text_count = 0
        self.start = 0
        self.test_start = 0  # A test build's start (the header's testStart): never in a shared build
        self.begin = 0       # How a new file begins (the header's begin): MOD_MAKER_BEGIN_*

    def add(self, blob, align=16):
        """`blob` put at the end of the pool: its offset"""
        while len(self.data) % align:
            self.data.append(0)
        at = len(self.data)
        self.data += blob
        return at

    def table(self, table_id, records, size):
        """A table of records, each `size` bytes (the runtime's own record size, runtime.json's)"""
        need(table_id not in self.tables, f"internal: table {table_id} written twice")
        need(len(records) <= 0xFFFF, "more than 65535 records in one table")
        for r in records:
            need(len(r) == size, f"internal: a record of table {table_id} is {len(r)} bytes, not {size}")
        at = self.add(b"".join(records)) if records else 0
        self.tables[table_id] = (at, len(records), size)

    def bytes(self):
        """The pool, its header written over its first 0x200 bytes"""
        rt = self.runtime
        need(rt.value("MOD_MAKER_FORMAT") == FORMAT, f"the runtime reads a pool of format {rt.value('MOD_MAKER_FORMAT')}, "
                                                     f"this makerkit writes {FORMAT}: build the runtime again")
        while len(self.data) % 16:
            self.data.append(0)
        head = bytearray(struct.pack(">IHHII", MAGIC, FORMAT, 0, rt.id, len(self.data)))
        for n in range(rt.value("MOD_MAKER_SCENE_SLOTS")):
            vroms, title, draw, on = self.scenes.get(n, ((0, 0), 0, 0, 0))
            head += struct.pack(">IIHBB4x", vroms[0], vroms[1], title, draw, on)
        head += struct.pack(">IIHHHBB", self.text[0], self.text[1], self.text_count, self.start, self.test_start, 0,
                            self.begin)
        for t in range(rt.value("MOD_MAKER_TABLES")):
            at, count, size = self.tables.get(t, (0, 0, 0))
            head += struct.pack(">IHH", at, count, size)
        need(len(head) <= HEADER_SIZE, "internal: the pool's header is too big")
        head += bytes(HEADER_SIZE - len(head))
        self.data[:HEADER_SIZE] = head
        return bytes(self.data)
