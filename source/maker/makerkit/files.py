"""
A project's files of their own (maker/README.md, "The pool"): every scene file and room file a project has is a file
of the ROM, a row of its file table (dmadata), compressed with Yaz0 when that makes it smaller, so DmaMgr reads it as
it reads the game's own files (a compressed file is read whole, so each needs a row of its own). The runtime keeps
MOD_MAKER_FILE_ROWS rows for them (mod_maker.h: a scene file and up to MOD_MAKER_ROOMS rooms' for each scene, and
MOD_MAKER_OBJECTS objects': each a hole, ootpack.py).

A file's place in VROM is given as it's added, so a scene file can name its rooms' places in its room list: the files
take VROMs from FILES_GAP past the pool's on (past anything the pool can reach, as a ROM is at most 64 MB), each 16
bytes aligned, in the order they're added. Where each one is in the ROM, and whether it's compressed, is decided as the
ROM is written (rom.place, from packed()), so a project checked and never written is never compressed.
"""

from . import yaz0
from .base import MakerError, need

ALIGN = 0x10
FILES_GAP = 0x4000000  # The files' VROMs from the pool's VROM plus this on: as far as a 64 MB ROM could take the pool


class FileTable:
    def __init__(self, runtime, pool_vrom):
        self.max = runtime.value("MOD_MAKER_FILE_ROWS")
        self.first = pool_vrom + FILES_GAP
        self.vrom = self.first
        self.files = []  # [(vromStart, vromEnd, bytes, what)], in the order they were added
        self.holes = set()  # The vromStart of each that's a hole: kept as it is, for a patcher to fill in place

    def add(self, data, what, hole=False):
        """`data` as a file of its own (zeros pad it to 16 bytes): its (vromStart, vromEnd). A `hole` is zeros now, or
        has some in it, and is filled in the ROM later (ootpack.py): it's never compressed"""
        need(len(self.files) < self.max, f"{what}: a project has at most {self.max} files (its scenes', its rooms' and "
                                         "its objects')")
        data = bytes(data) + bytes(-len(data) % ALIGN)
        need(data, f"internal: {what} is empty")
        start = self.vrom
        self.vrom += len(data)
        self.files.append((start, self.vrom, data, what))
        if hole:
            self.holes.add(start)
        return start, self.vrom

    def size(self):
        """The files' size, uncompressed"""
        return self.vrom - self.first

    def packed(self, compress=True):
        """Each file as it goes into the ROM: [(vromStart, vromEnd, its bytes there, compressed)], Yaz0 where that's
        smaller (each 16-byte aligned in the ROM, so a compressed file is kept only when it's at least 16 bytes less)"""
        out = []
        for start, end, data, what in self.files:
            packed, small = data, False
            if compress and start not in self.holes:
                try:
                    z = yaz0.compress(data)
                except MakerError:
                    z = None  # (zlib wrote something Yaz0 can't say: the file goes in as it is)
                if z is not None and len(z) + (-len(z) % ALIGN) < len(data):
                    packed, small = z, True
            out.append((start, end, packed, small))
        return out
