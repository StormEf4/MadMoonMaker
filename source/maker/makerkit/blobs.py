"""
The blob table (MOD_MAKER_TABLE_BLOBS, mod_maker.h): variable-sized data a record points into (an item's icon, a
texture), every part's. It's one span of the pool, written as a table of 16-byte records (its count the span's size
over 16), so a blob's place is its offset from the table's start, 16-byte aligned: what a record names. The runtime
reads one with ModMaker_BlobRom (src/mod_maker_item.h), checked against the table's end.

    from ..blobs import blob
    offset = blob(ctx, data)

Identical blobs are written once.
"""

from .base import need

ALIGN = 16


def blob(ctx, data):
    """`data` (bytes) in the project's blob table: its offset from the table's start"""
    tid = ctx.value("MOD_MAKER_TABLE_BLOBS")
    if tid not in ctx.tables:
        ctx.tables[tid] = (ALIGN, [])
    size, rows = ctx.tables[tid]
    need(size == ALIGN, "internal: the blob table's records are 16 bytes")
    data = bytes(data)
    seen = ctx.__dict__.setdefault("_blobs", {})
    if data in seen:
        return seen[data]
    off = len(rows) * ALIGN
    padded = data + bytes(-len(data) % ALIGN)
    rows.extend(padded[i:i + ALIGN] for i in range(0, len(padded), ALIGN))
    need(len(rows) <= 0xFFFF, "the project's blobs (its icons and textures) are more than a megabyte")
    seen[data] = off
    return off
